"""Dota 2 迷乱奇境双通道智能截屏识别引擎（名称 OCR + Valve 官方头像融合 + 三选一卡片实时识别）。

继承自 Deadlock 助手的双通道视觉架构，并针对 Dota 2 迷乱奇境 PvE 实战痛点全面升级：
1. **三选一卡片实时 OCR 通道（核心实战场景）**：
   - 在 30 秒倒计时三选一（纪念品 / 技能强化 / 邪异词条 / 纪念品强化 / 古董与散件）弹出时按 `]`；
   - 通过 Windows 原生中英文 OCR 识别卡片标题并匹配全量图鉴（176 纪念品 + 228 纪念品强化 + 578 强化词条 + 27 古董 + 108 材料），自动按左/中/右排布返回候选列表，供决策引擎秒出 S/A/B/C 打分与「优先选它」推荐！
2. **4 人小队阵容双通道融合识别（抗至宝/身心/饰品 Mod）**：
   - **名称 OCR 通道**：识别选人界面、加载页或左侧/顶部小队栏中的中英文英雄名称；
   - **头像匹配通道**：OpenCV 两阶段（FFT 粗扫 + Alpha 掩码精校）匹配 Valve 官方横幅头像（16:9）与小图标（1:1）；
   - **融合策略**：同槽位名称优先于头像（防止至宝/身心皮肤导致头像误认），双命中升级为 `名+图` 最高置信度。
3. **首领血条识别**：若截屏顶部出现首领名称（如「傀儡之王科里奥克奇」「麦尔朗造物」等），同步自动高亮当前首领机制。
"""

from __future__ import annotations

import base64
import ctypes
import difflib
import io
import json
import os
import re
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageGrab

from .api_client import MidwayDataClient
from .knowledge import BOSSES, EXTRA_SHOP_ITEMS, HERO_ALIASES

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

from .paths import OCR_SCRIPT_PATH as OCR_SCRIPT


class _RECT(ctypes.Structure):
    _fields_ = [
        ("left", ctypes.c_long),
        ("top", ctypes.c_long),
        ("right", ctypes.c_long),
        ("bottom", ctypes.c_long),
    ]


class _POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


def get_cursor_pos() -> Tuple[int, int]:
    pt = _POINT()
    try:
        ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
        return int(pt.x), int(pt.y)
    except Exception:
        return 0, 0


def capture_around_cursor(box_w: int = 520, box_h: int = 380) -> Tuple[np.ndarray, Dict[str, Any]]:
    """仅截取鼠标指针周围局部区域（用于 BazaarHoverWiki 式 0.2 秒极速悬停微扫）。"""
    cx, cy = get_cursor_pos()
    user32 = ctypes.windll.user32
    sw = int(user32.GetSystemMetrics(0) or 1920)
    sh = int(user32.GetSystemMetrics(1) or 1080)
    x0 = max(0, min(sw - box_w, cx - box_w // 2))
    y0 = max(0, min(sh - box_h, cy - box_h // 2))
    x1 = min(sw, x0 + box_w)
    y1 = min(sh, y0 + box_h)

    pil_img = ImageGrab.grab(bbox=(x0, y0, x1, y1), all_screens=True)
    rgb = np.array(pil_img.convert("RGB"))
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    meta = {
        "source": "cursor_crop",
        "origin_x": int(x0),
        "origin_y": int(y0),
        "cursor_x": int(cx),
        "cursor_y": int(cy),
        "width": int(bgr.shape[1]),
        "height": int(bgr.shape[0]),
        "captured_at": int(time.time()),
    }
    return bgr, meta


def capture_game_screen() -> Tuple[np.ndarray, Dict[str, Any]]:
    """截取 Dota 2 游戏客户区（排除 Windows 隐形阴影/标题栏偏移）；未找到则截取主屏幕。"""
    bbox = None
    source = "fullscreen"

    try:
        user32 = ctypes.windll.user32
        hwnd = 0
        for title in ("Dota 2", "DOTA 2", "dota2"):
            hwnd = user32.FindWindowW(None, title)
            if hwnd:
                break
        if hwnd and user32.IsWindowVisible(hwnd) and not user32.IsIconic(hwnd):
            crect = _RECT()
            pt = _POINT(0, 0)
            if user32.GetClientRect(hwnd, ctypes.byref(crect)) and user32.ClientToScreen(hwnd, ctypes.byref(pt)):
                cw = int(crect.right - crect.left)
                ch = int(crect.bottom - crect.top)
                if cw >= 640 and ch >= 400:
                    bbox = (int(pt.x), int(pt.y), int(pt.x + cw), int(pt.y + ch))
                    source = "dota2_client"
    except Exception:
        bbox = None

    origin_x, origin_y = 0, 0
    if bbox is not None:
        origin_x, origin_y = int(bbox[0]), int(bbox[1])
        pil_img = ImageGrab.grab(bbox=bbox, all_screens=True)
    else:
        pil_img = ImageGrab.grab()

    rgb = np.array(pil_img.convert("RGB"))
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    meta = {
        "source": source,
        "origin_x": origin_x,
        "origin_y": origin_y,
        "width": int(bgr.shape[1]),
        "height": int(bgr.shape[0]),
        "captured_at": int(time.time()),
    }
    return bgr, meta


def load_image_bytes(raw_bytes: bytes) -> np.ndarray:
    """将上传/粘贴的图片字节解码为 BGR numpy 数组。"""
    arr = np.frombuffer(raw_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        pil_img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
        img = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
    return img


def _norm_text(s: str) -> str:
    """去除空格与常见标点并转小写，适配 Windows OCR 中文插空格特性。"""
    return re.sub(r"[\s·•—–\-_'\".,:;!?()（）\[\]{}|/\\&+：，。、]+", "", s or "").lower()


def _run_windows_ocr(bgr: np.ndarray, upscale: float = 1.0) -> List[Dict[str, Any]]:
    """调用 Windows.Media.Ocr 提取文字及原图坐标系下的 bounding box。"""
    if not OCR_SCRIPT.exists():
        return []

    h, w = bgr.shape[:2]
    scale = upscale
    # 仅对小尺寸裁剪图放大；标准 720p/1080p/2K/4K 游戏截屏保持 1:1 原生像素可避免卡片边框误判并加速 OCR
    if max(h, w) < 900 and scale <= 1.02:
        scale = min(1.8, 1280.0 / float(max(1, max(h, w))))
    if max(h, w) * scale > 3200:
        scale = 3200.0 / float(max(h, w))
    if scale < 1.0:
        scale = 1.0

    if scale > 1.02:
        proc = cv2.resize(bgr, (int(round(w * scale)), int(round(h * scale))), interpolation=cv2.INTER_CUBIC)
    else:
        proc = bgr

    # Dota 2 迷乱奇境 UI 为暗底亮字，反相为白底黑字可显著提升 Windows OCR 召回率
    gray = cv2.cvtColor(proc, cv2.COLOR_BGR2GRAY)
    if float(np.median(gray)) < 130.0:
        proc = cv2.cvtColor(255 - gray, cv2.COLOR_GRAY2BGR)

    tmp_dir = tempfile.mkdtemp(prefix="d2mm_ocr_")
    img_path = Path(tmp_dir) / "frame.png"
    out_path = Path(tmp_dir) / "out.json"
    try:
        cv2.imwrite(str(img_path), proc)
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(OCR_SCRIPT),
                "-ImagePath",
                str(img_path),
                "-OutPath",
                str(out_path),
            ],
            capture_output=True,
            timeout=14,
            creationflags=creationflags,
        )
        if not out_path.exists():
            return []
        raw_txt = out_path.read_text(encoding="utf-8").strip()
        if not raw_txt:
            return []
        data = json.loads(raw_txt)
        if isinstance(data, dict):
            data = [data]
        if not isinstance(data, list):
            return []

        out: List[Dict[str, Any]] = []
        for rec in data:
            if not isinstance(rec, dict) or not rec.get("text"):
                continue
            words_mapped = []
            for wd in rec.get("words") or []:
                words_mapped.append({
                    "text": wd.get("text", ""),
                    "x": float(wd.get("x", 0)) / scale,
                    "y": float(wd.get("y", 0)) / scale,
                    "w": float(wd.get("w", 0)) / scale,
                    "h": float(wd.get("h", 0)) / scale,
                })
            out.append({
                "lang": rec.get("lang", ""),
                "text": str(rec.get("text", "")),
                "x": float(rec.get("x", 0)) / scale,
                "y": float(rec.get("y", 0)) / scale,
                "w": float(rec.get("w", 0)) / scale,
                "h": float(rec.get("h", 0)) / scale,
                "words": words_mapped,
            })
        return out
    except Exception:
        return []
    finally:
        for p in (img_path, out_path):
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
        try:
            os.rmdir(tmp_dir)
        except Exception:
            pass


class MidwayScreenRecognizer:
    """Dota 2 迷乱奇境双通道识别器：4 人小队阵容（名+图融合） + 三选一卡片 OCR + 首领识别。"""

    def __init__(self, client: MidwayDataClient) -> None:
        self.client = client
        self._portrait_templates: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
        self._icon_templates: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
        self._item_templates: Dict[str, Tuple[np.ndarray, np.ndarray, str, str, str]] = {}  # key -> (bgr, mask, kind, item_id, name_zh)
        self._inventory_templates: List[Tuple[np.ndarray, np.ndarray, str, str, str]] = []  # (bgr, gray, kind, item_id, name_zh) 全量190装备用于底部装备栏检测
        self._resized_cache: Dict[Tuple[str, int, int, str], Tuple[np.ndarray, np.ndarray]] = {}
        self._hero_lexicon: List[Tuple[str, str, bool]] = []      # (norm_alias, hero_id, is_short)
        self._choice_lexicon: List[Tuple[str, str, str, str]] = []  # (norm_alias, kind, item_id, display_name)
        self._skill_prefix_map: Dict[str, List[Dict[str, Any]]] = {}  # norm_prefix -> list of hero_skill / eldritch augments
        self._boss_lexicon: List[Tuple[str, str]] = []            # (norm_alias, boss_id)
        self._loaded = False

    def _load_templates(self) -> None:
        if self._loaded and self._hero_lexicon:
            return
        self.client.ensure_portraits()
        self.client.ensure_item_icons()
        data = self.client.get_data()

        # 1. 加载 Valve 官方英雄横幅头像（16:9）与小图标（1:1）
        for hid in data["heroes"]:
            p_path = self.client.portrait_dir / f"{hid}.png"
            if p_path.exists():
                parsed = self._prepare_template(p_path, crop=(0.06, 0.90, 0.08, 0.92))
                if parsed is not None:
                    self._portrait_templates[hid] = parsed
            i_path = self.client.icon_dir / f"{hid}.png"
            if i_path.exists():
                parsed_i = self._prepare_template(i_path, crop=(0.05, 0.95, 0.05, 0.95))
                if parsed_i is not None:
                    self._icon_templates[hid] = parsed_i

        # 1b. 加载全部 Valve 官方装备/古董/常规核心装图标（88x64，用于无文字商店定位与底部 6+3 装备栏实时检测）
        aq_name_map = {a["slug"]: a["name_zh"] for a in data.get("antiques") or []}
        mat_name_map = {mid: m["name_zh"] for mid, m in (data.get("materials") or {}).items()}
        inv_seen_ids: Dict[str, Tuple[int, np.ndarray, np.ndarray, str, str, str]] = {}
        kind_prio = {"antique": 0, "extra_item": 1, "material": 2}
        for icon_path in self.client.item_icon_dir.glob("*.png"):
            stem = icon_path.stem
            if "__" not in stem:
                continue
            kind, item_id = stem.split("__", 1)
            if kind == "antique" and item_id in aq_name_map:
                disp = aq_name_map[item_id]
            elif kind == "material" and item_id in mat_name_map:
                disp = mat_name_map[item_id]
            elif kind == "extra_item" and item_id in EXTRA_SHOP_ITEMS:
                disp = EXTRA_SHOP_ITEMS[item_id]["name_zh"]
            else:
                continue

            # 供底部装备栏匹配的完整原始图标（包含 27 古董 + 108 散件 + 55 常规核心大件）
            raw_bgr = cv2.imdecode(np.fromfile(str(icon_path), dtype=np.uint8), cv2.IMREAD_COLOR)
            if raw_bgr is not None and raw_bgr.size > 0:
                raw_gray = cv2.cvtColor(raw_bgr, cv2.COLOR_BGR2GRAY)
                pr = kind_prio.get(kind, 9)
                if item_id not in inv_seen_ids or pr < inv_seen_ids[item_id][0]:
                    inv_seen_ids[item_id] = (pr, raw_bgr, raw_gray, kind, item_id, disp)

            # 供无文字商店图标匹配（保持原有 antique/material 精简集避免干扰商店定位）
            if kind == "material" and item_id in aq_name_map:
                continue
            if kind in ("antique", "material"):
                parsed_it = self._prepare_template(icon_path, crop=(0.08, 0.92, 0.08, 0.92))
                if parsed_it is not None:
                    self._item_templates[stem] = (parsed_it[0], parsed_it[1], kind, item_id, disp)

        self._inventory_templates = [
            (bgr_i, gray_i, k_i, id_i, nm_i)
            for _, bgr_i, gray_i, k_i, id_i, nm_i in inv_seen_ids.values()
        ]

        # 2. 构建 29 位英雄中英文名称词典
        hero_lex: List[Tuple[str, str, bool]] = []
        seen_h = set()
        for hid, h in data["heroes"].items():
            cands = [h.get("name_zh", ""), h.get("name_en", ""), hid.replace("_", " ")]
            cands.extend(HERO_ALIASES.get(hid, []))
            for raw in cands:
                norm = _norm_text(raw)
                if not norm or (norm, hid) in seen_h:
                    continue
                seen_h.add((norm, hid))
                is_cjk = any("\u4e00" <= ch <= "\u9fff" for ch in norm)
                is_short = (len(norm) <= 1) if is_cjk else (len(norm) <= 3)
                hero_lex.append((norm, hid, is_short))
        hero_lex.sort(key=lambda x: len(x[0]), reverse=True)
        self._hero_lexicon = hero_lex

        # 3. 构建全量三选一候选词典（纪念品 + 纪念品强化 + 技能/邪异/塔罗强化 + 古董 + 材料）
        choice_lex: List[Tuple[str, str, str, str]] = []
        seen_c = set()

        def _add_choice(raw_text: str, kind: str, cid: str, display: str) -> None:
            norm = _norm_text(raw_text)
            if not norm or len(norm) < 2:
                return
            is_cjk = any("\u4e00" <= ch <= "\u9fff" for ch in norm)
            if not is_cjk and len(norm) < 4:
                return
            key = (norm, kind, cid)
            if key in seen_c:
                return
            seen_c.add(key)
            choice_lex.append((norm, kind, cid, display))

        # 3a. 纪念品（176）
        for s in data.get("souvenirs") or []:
            sid = s["id"]
            disp = s["name_zh"]
            _add_choice(s.get("name_zh", ""), "souvenir", sid, disp)
            if s.get("name_en"):
                _add_choice(s["name_en"], "souvenir", sid, disp)

        # 3b. 纪念品强化（228）+ 泛用随机纪念品强化卡（游戏内三选一常出现「稀有纪念品强化」等卡）
        for said, sa in (data.get("souvenir_augments") or {}).items():
            nm = sa.get("name", "")
            _add_choice(nm, "souvenir_augment", said, nm)
        for pack_id, pack_zh in (
            ("pack_common", "普通纪念品强化"),
            ("pack_uncommon", "罕见纪念品强化"),
            ("pack_rare", "稀有纪念品强化"),
            ("pack_epic", "史诗纪念品强化"),
            ("pack_legendary", "传说纪念品强化"),
        ):
            _add_choice(pack_zh, "souvenir_upgrade_pack", pack_id, pack_zh)

        # 3c. 技能/邪异/镶孔/奇遇/塔罗强化（578）+ 构建「技能名/邪异前缀 → 词条组」索引（适配游戏内两行排版）
        skill_prefix_map: Dict[str, List[Dict[str, Any]]] = {}
        for ag in data.get("augments") or []:
            aid = ag["id"]
            nm = ag.get("name", "")
            _add_choice(nm, "augment", aid, nm)
            for al in ag.get("aliases") or []:
                _add_choice(al, "augment", aid, nm)
            if "·" in nm and ag.get("category") in ("hero_skill", "eldritch"):
                pref_raw, suff_raw = nm.split("·", 1)
                pref_norm = _norm_text(pref_raw)
                if len(pref_norm) >= 2:
                    skill_prefix_map.setdefault(pref_norm, []).append({
                        "id": aid,
                        "name": nm,
                        "suffix_norm": _norm_text(suff_raw),
                        "desc_norm": _norm_text(ag.get("description") or ""),
                        "hero_id": ag.get("hero_id"),
                        "category": ag.get("category"),
                    })
        self._skill_prefix_map = skill_prefix_map

        # 3d. 古董（27）
        for aq in data.get("antiques") or []:
            asl = aq["slug"]
            disp = aq["name_zh"]
            _add_choice(aq.get("name_zh", ""), "antique", asl, disp)
            _add_choice(aq.get("name_en", ""), "antique", asl, disp)
            for al in aq.get("aliases") or []:
                _add_choice(al, "antique", asl, disp)

        # 3e. 散件材料（108）
        for mid, mat in (data.get("materials") or {}).items():
            disp = mat["name_zh"]
            _add_choice(mat.get("name_zh", ""), "material", mid, disp)
            _add_choice(mat.get("name_en", ""), "material", mid, disp)
            for al in mat.get("aliases") or []:
                _add_choice(al, "material", mid, disp)

        # 3f. 迷乱商店常见常规 Dota 2 成品/特惠装补充词库
        for ex_id, ex_it in EXTRA_SHOP_ITEMS.items():
            disp = ex_it["name_zh"]
            _add_choice(ex_it.get("name_zh", ""), "extra_item", ex_id, disp)
            _add_choice(ex_it.get("name_en", ""), "extra_item", ex_id, disp)

        choice_lex.sort(key=lambda x: len(x[0]), reverse=True)
        self._choice_lexicon = choice_lex

        # 4. 首领名称词典
        boss_lex: List[Tuple[str, str]] = []
        for b in BOSSES:
            nm = b["name_zh"]
            main_part = nm.split("（")[0]
            for cand in (nm, main_part):
                n = _norm_text(cand)
                if len(n) >= 3:
                    boss_lex.append((n, b["id"]))
        boss_lex.sort(key=lambda x: len(x[0]), reverse=True)
        self._boss_lexicon = boss_lex

        self._loaded = True

    @staticmethod
    def _prepare_template(
        path: Path,
        crop: Tuple[float, float, float, float],
    ) -> Optional[Tuple[np.ndarray, np.ndarray]]:
        raw = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
        if raw is None:
            return None
        if raw.ndim == 2:
            bgr = cv2.cvtColor(raw, cv2.COLOR_GRAY2BGR)
            alpha = np.full(raw.shape[:2], 255, dtype=np.uint8)
        elif raw.shape[2] == 4:
            bgr = raw[:, :, :3]
            alpha = raw[:, :, 3]
        else:
            bgr = raw[:, :, :3]
            alpha = np.full(raw.shape[:2], 255, dtype=np.uint8)

        h, w = bgr.shape[:2]
        y0, y1 = int(h * crop[0]), int(h * crop[1])
        x0, x1 = int(w * crop[2]), int(w * crop[3])
        bgr = bgr[y0:y1, x0:x1]
        alpha = alpha[y0:y1, x0:x1]
        mask = np.where(alpha >= 110, 255, 0).astype(np.uint8)
        if np.count_nonzero(mask) < mask.size * 0.20:
            mask = np.full(mask.shape, 255, dtype=np.uint8)
        return bgr, mask

    def _get_resized(
        self,
        bank: str,
        hid: str,
        tpl_bgr: np.ndarray,
        tpl_mask: np.ndarray,
        th: int,
        tw: int,
    ) -> Tuple[np.ndarray, np.ndarray]:
        ck = (hid, th, tw, bank)
        cached = self._resized_cache.get(ck)
        if cached is not None:
            return cached
        t = cv2.resize(tpl_bgr, (tw, th), interpolation=cv2.INTER_AREA)
        m = cv2.resize(tpl_mask, (tw, th), interpolation=cv2.INTER_NEAREST)
        t_clean = t.copy()
        t_clean[m < 128] = (28, 30, 36)
        self._resized_cache[ck] = (t_clean, m)
        return t_clean, m

    def _match_one_fast(
        self,
        bank: str,
        hid: str,
        roi: np.ndarray,
        tpl_bgr: np.ndarray,
        tpl_mask: np.ndarray,
        th: int,
        tw: int,
    ) -> Tuple[float, int, int]:
        if th >= roi.shape[0] or tw >= roi.shape[1] or th < 10 or tw < 10:
            return -1.0, 0, 0
        t_clean, m = self._get_resized(bank, hid, tpl_bgr, tpl_mask, th, tw)
        res = cv2.matchTemplate(roi, t_clean, cv2.TM_CCOEFF_NORMED)
        _, coarse_val, _, max_loc = cv2.minMaxLoc(res)
        if coarse_val < 0.36:
            return float(coarse_val), int(max_loc[0]), int(max_loc[1])

        x, y = int(max_loc[0]), int(max_loc[1])
        pad = 3
        px0 = max(0, x - pad)
        py0 = max(0, y - pad)
        px1 = min(roi.shape[1], x + tw + pad)
        py1 = min(roi.shape[0], y + th + pad)
        patch = roi[py0:py1, px0:px1]
        if patch.shape[0] < th or patch.shape[1] < tw:
            return float(coarse_val), x, y
        if float(patch.std()) < 14.0:
            return -1.0, x, y

        m3 = cv2.merge([m, m, m])
        try:
            r2 = cv2.matchTemplate(patch, t_clean, cv2.TM_CCOEFF_NORMED, mask=m3)
            r2 = np.nan_to_num(r2, nan=-1.0, posinf=-1.0, neginf=-1.0)
            r2 = np.clip(r2, -1.0, 1.0)
            _, fine_val, _, fine_loc = cv2.minMaxLoc(r2)
            return float(fine_val), px0 + int(fine_loc[0]), py0 + int(fine_loc[1])
        except Exception:
            return float(coarse_val), x, y

    def _scan_roi(
        self,
        roi_bgr: np.ndarray,
        templates: Dict[str, Tuple[np.ndarray, np.ndarray]],
        heights_px: List[int],
        aspect: float,
        min_score: float,
        bank: str,
        max_slots: int = 4,
    ) -> List[Tuple[float, str, int, int, int, int]]:
        roi_h, roi_w = roi_bgr.shape[:2]
        per_scale: Dict[int, List[Tuple[float, str, int, int, int, int]]] = {}
        best_scale = heights_px[0]
        best_total = -1.0

        for th in heights_px:
            tw = max(12, int(round(th * aspect)))
            if th >= roi_h - 2 or tw >= roi_w - 2:
                continue
            hits: List[Tuple[float, str, int, int, int, int]] = []
            for hid, (tbgr, tmask) in templates.items():
                score, x, y = self._match_one_fast(bank, hid, roi_bgr, tbgr, tmask, th, tw)
                if score >= min_score:
                    hits.append((score, hid, x, y, tw, th))
            per_scale[th] = hits
            chosen = self._select_unique_heroes(hits, max_slots=max_slots)
            tot = sum(c[0] for c in chosen)
            if tot > best_total:
                best_total = tot
                best_scale = th

        idx = heights_px.index(best_scale) if best_scale in heights_px else 0
        neighbors = {best_scale}
        if idx > 0:
            neighbors.add(heights_px[idx - 1])
        if idx + 1 < len(heights_px):
            neighbors.add(heights_px[idx + 1])

        merged: List[Tuple[float, str, int, int, int, int]] = []
        for sc in neighbors:
            merged.extend(per_scale.get(sc, []))
        return self._select_unique_heroes(merged, max_slots=max_slots)

    @staticmethod
    def _select_unique_heroes(
        candidates: List[Tuple[float, str, int, int, int, int]],
        max_slots: int = 4,
    ) -> List[Tuple[float, str, int, int, int, int]]:
        sorted_c = sorted(candidates, key=lambda x: x[0], reverse=True)
        used = set()
        chosen: List[Tuple[float, str, int, int, int, int]] = []
        for cand in sorted_c:
            score, hid, x, y, w, h = cand
            if hid in used:
                continue
            cx, cy = x + w / 2.0, y + h / 2.0
            overlap = False
            for _, _, ox, oy, ow, oh in chosen:
                if abs(cx - (ox + ow / 2.0)) < max(w, ow) * 0.62 and abs(cy - (oy + oh / 2.0)) < max(h, oh) * 0.68:
                    overlap = True
                    break
            if overlap:
                continue
            used.add(hid)
            chosen.append(cand)
            if len(chosen) >= max_slots:
                break
        return chosen

    # ------------------------------------------------------------------
    # OCR 匹配（英雄名 + 三选一卡片 + 首领名）
    # ------------------------------------------------------------------
    def _match_text_to_hero(self, raw_text: str) -> Optional[Tuple[str, float, str]]:
        norm = _norm_text(raw_text)
        if not norm:
            return None

        for alias, hid, _ in self._hero_lexicon:
            if norm == alias:
                return hid, 0.98, alias

        for alias, hid, is_short in self._hero_lexicon:
            if is_short:
                continue
            if alias in norm:
                return hid, 0.93, alias

        if len(norm) >= 2:
            best: Optional[Tuple[str, float, str]] = None
            for alias, hid, is_short in self._hero_lexicon:
                if is_short or abs(len(alias) - len(norm)) > max(2, len(alias) // 2):
                    continue
                ratio = difflib.SequenceMatcher(None, norm, alias).ratio()
                if ratio >= 0.80:
                    conf = round(min(0.91, ratio), 3)
                    if best is None or conf > best[1]:
                        best = (hid, conf, alias)
            return best
        return None

    def _match_text_to_choice(self, raw_text: str) -> Optional[Tuple[str, str, str, float]]:
        """把 OCR 文本匹配为三选一图鉴条目，返回 (kind, item_id, display_name, confidence)。"""
        norm = _norm_text(raw_text)
        if not norm or len(norm) < 2:
            return None

        # 1. 精确整段匹配
        for alias, kind, cid, disp in self._choice_lexicon:
            if norm == alias:
                return kind, cid, disp, 0.99

        # 2. 长名称精确子串匹配（限制 alias 长度 >=3 中文或 >=5 英文，避免短词误触发）
        for alias, kind, cid, disp in self._choice_lexicon:
            is_cjk = any("\u4e00" <= ch <= "\u9fff" for ch in alias)
            min_len = 3 if is_cjk else 5
            if len(alias) >= min_len and alias in norm:
                return kind, cid, disp, 0.94

        # 3. 容错模糊匹配（容忍 OCR 漏/错 1 字，如 4-6 字中文纪念品/装备错 1 字 ratio=0.75~0.80）
        if len(norm) >= 3:
            best: Optional[Tuple[str, str, str, float]] = None
            norm_is_cjk = all("\u4e00" <= ch <= "\u9fff" for ch in norm)
            for alias, kind, cid, disp in self._choice_lexicon:
                if len(alias) < 3 or abs(len(alias) - len(norm)) > max(2, len(alias) // 3):
                    continue
                ratio = difflib.SequenceMatcher(None, norm, alias).ratio()
                is_cjk_mid = norm_is_cjk and (4 <= len(alias) <= 6) and abs(len(norm) - len(alias)) <= 1
                min_ratio = 0.75 if is_cjk_mid else 0.82
                if ratio >= min_ratio:
                    conf = round(min(0.91, ratio), 3)
                    if best is None or conf > best[3]:
                        best = (kind, cid, disp, conf)
            return best
        return None

    def _match_text_to_boss(self, raw_text: str) -> Optional[str]:
        norm = _norm_text(raw_text)
        if len(norm) < 3:
            return None
        for alias, bid in self._boss_lexicon:
            if alias in norm:
                return bid
        return None

    def _detect_by_ocr(self, bgr: np.ndarray) -> Dict[str, Any]:
        H, W = bgr.shape[:2]
        ocr_lines = _run_windows_ocr(bgr, upscale=1.0)
        if not ocr_lines:
            return {
                "heroes": [],
                "choices": [],
                "boss_id": None,
                "shop_signals": {"is_shop_ui": False, "detected_gold": None, "detected_reroll_cost": None, "detected_free_reroll": False},
            }

        hero_hits: Dict[str, Dict[str, Any]] = {}
        choice_cands: List[Dict[str, Any]] = []
        detected_boss: Optional[str] = None
        strong_shop_hits = 0
        weak_shop_hits = 0
        pick_ui_hits = 0
        detected_free_reroll = False
        detected_reroll_cost: Optional[int] = None
        detected_gold: Optional[int] = None
        gold_candidates: List[Tuple[int, int]] = []  # (priority, gold_val)
        reroll_box: Optional[List[int]] = None
        all_segments: List[Dict[str, Any]] = []

        # 强商店标志词（不会出现在选纪念品/技能强化三选一界面）
        strong_shop_keywords = (
            "刷新商店", "限时特惠", "迷乱商店", "总计:", "总计：",
            "limitedtimeoffer", "limitedoffer", "rerollshop", "购买生命", "额外生命",
        )
        weak_shop_keywords = ("特惠", "特价", "货位", "shop")
        # 强三选一标志词（选纪念品/选强化/选奖励界面独有，命中即锁定为选卡场景，绝不混成商店！）
        pick_ui_keywords = (
            "选择纪念品", "选择一件纪念品", "选择饰品", "选择强化", "选择一项强化",
            "选择升级", "选择奖励", "跳过奖励", "选择塔罗", "选取纪念品", "选取强化",
            "chooseasouvenir", "chooseanaugment", "chooseareward", "pickasouvenir",
            "pickanaugment", "selectasouvenir", "selectanaugment", "skipreward", "rerollrewards",
        )

        def _scan_shop_meta(text: str, xn: float, yn: float, box: Optional[List[int]] = None) -> None:
            nonlocal strong_shop_hits, weak_shop_hits, pick_ui_hits, detected_free_reroll, detected_reroll_cost, detected_gold, reroll_box
            # Windows OCR 会在中文单字间插空格，且游戏金币常带千位逗号（如 5,592 / 2,802），先统一清洗
            compact = re.sub(r"[\s,，]+", "", text or "").lower()
            if any(k in compact for k in pick_ui_keywords):
                pick_ui_hits += 1
            if any(k in compact for k in strong_shop_keywords):
                strong_shop_hits += 1
            elif any(k in compact for k in weak_shop_keywords):
                weak_shop_hits += 1
            if "免费刷新" in compact or "freereroll" in compact or ("免费" in compact and "刷新" in compact):
                detected_free_reroll = True
                if box and (reroll_box is None or box[2] > reroll_box[2]):
                    reroll_box = box
            if "刷新" in compact or "reroll" in compact:
                if box and (reroll_box is None or (box[2] > reroll_box[2] and box[2] < W * 0.22)):
                    reroll_box = box
                if detected_reroll_cost is None:
                    m_rc = re.search(r"(\d{2,3})", compact)
                    if m_rc:
                        val = int(m_rc.group(1))
                        if 20 <= val <= 500:
                            detected_reroll_cost = val
            # 提取金币候选（按位置与标签可信度打分，绝不把商店价格/冷却/血量误当金币！）
            if not any(bad in compact for bad in ("刷新", "reroll", "总计", "折扣", "买命", "生命", "出售", "%", "+")):
                m_g = re.search(r"(?:金币|gold|余额)[:：]?(\d{1,5})", compact)
                if m_g:
                    val = int(m_g.group(1))
                    if 0 <= val <= 50000:
                        gold_candidates.append((100, val))
                elif xn >= 0.85 and yn >= 0.90:
                    # Dota 2 原生 HUD 右下角精确金币栏
                    m_num = re.fullmatch(r"(\d{1,5})", compact)
                    if m_num:
                        val = int(m_num.group(1))
                        if 0 <= val <= 50000:
                            gold_candidates.append((85, val))
                elif 0.42 <= xn <= 0.56 and 0.80 <= yn <= 0.88:
                    # 迷乱商店底部中央金币栏
                    m_num = re.fullmatch(r"(\d{1,5})", compact)
                    if m_num:
                        val = int(m_num.group(1))
                        if 0 <= val <= 50000:
                            gold_candidates.append((65, val))

        def _check_segment(text: str, x: float, y: float, w: float, h: float) -> None:
            nonlocal detected_boss
            cx = x + w / 2.0
            cy = y + h / 2.0
            xn = cx / float(max(1, W))
            yn = cy / float(max(1, H))
            all_segments.append({
                "text": text.strip(),
                "norm": _norm_text(text),
                "x": x, "y": y, "w": w, "h": h,
                "xn": xn, "yn": yn,
            })

            _scan_shop_meta(text, xn, yn, box=[int(round(x)), int(round(y)), int(round(w)), int(round(h))])

            # 1) 检查首领名称（通常在屏幕顶部或中上部）
            if detected_boss is None and yn < 0.35:
                bid = self._match_text_to_boss(text)
                if bid:
                    detected_boss = bid

            # 2) 检查三选一卡片 / 商店装备标题（屏蔽顶部系统条、底部玩家背包/技能栏，以及超过 18 字的长描述句子）
            norm_seg = _norm_text(text)
            if 0.06 <= yn <= 0.82 and len(norm_seg) <= 18:
                cm = self._match_text_to_choice(text)
                if cm:
                    kind, cid, disp, conf = cm
                    choice_cands.append({
                        "kind": kind,
                        "id": cid,
                        "name": disp,
                        "confidence": conf,
                        "x_norm": xn,
                        "y_norm": yn,
                        "screen_box": [int(round(x)), int(round(y)), int(round(w)), int(round(h))],
                        "ocr_text": text.strip(),
                        "source": "ocr",
                    })

            # 3) 检查英雄名称
            hm = self._match_text_to_hero(text)
            if hm:
                hid, conf, alias = hm
                prev = hero_hits.get(hid)
                if prev is None or conf > prev["confidence"]:
                    hero_hits[hid] = {
                        "hero_id": hid,
                        "confidence": conf,
                        "x_norm": xn,
                        "y_norm": yn,
                        "screen_box": [int(round(x)), int(round(y)), int(round(w)), int(round(h))],
                        "ocr_text": text.strip(),
                        "matched_alias": alias,
                    }

        # 按水平距离拆分同行文字，避免并排卡片/商店货位标题被拼成一整行
        for line in ocr_lines:
            _scan_shop_meta(
                line["text"],
                (line["x"] + line["w"] / 2.0) / float(max(1, W)),
                (line["y"] + line["h"] / 2.0) / float(max(1, H)),
                box=[int(round(line["x"])), int(round(line["y"])), int(round(line["w"])), int(round(line["h"]))],
            )
            words = line.get("words") or []
            if words:
                clusters: List[List[Dict[str, Any]]] = []
                for wd in sorted(words, key=lambda item: item["x"]):
                    if not clusters:
                        clusters.append([wd])
                        continue
                    prev_w = clusters[-1][-1]
                    gap = wd["x"] - (prev_w["x"] + prev_w["w"])
                    avg_h = max(10.0, (prev_w["h"] + wd["h"]) / 2.0)
                    if gap <= avg_h * 1.9:
                        clusters[-1].append(wd)
                    else:
                        clusters.append([wd])

                for cl in clusters:
                    cl_text = " ".join(w["text"] for w in cl)
                    x0 = min(w["x"] for w in cl)
                    y0 = min(w["y"] for w in cl)
                    x1 = max(w["x"] + w["w"] for w in cl)
                    y1 = max(w["y"] + w["h"] for w in cl)
                    _check_segment(cl_text, x0, y0, x1 - x0, y1 - y0)

                for wd in words:
                    if len(wd["text"]) >= 2:
                        _check_segment(wd["text"], wd["x"], wd["y"], wd["w"], wd["h"])
            else:
                if line["w"] < W * 0.45:
                    _check_segment(line["text"], line["x"], line["y"], line["w"], line["h"])

        # 非商店场景补充识别「两行排版」技能强化 / 邪异三选一卡片：
        # 游戏内技能强化卡第 1 行为技能名（如「霹雳铁手」「电光石火」「爆栗出击」），下方 1-3 行为数值词条（如「冷却时间/COOLDOWN」「伤害」「作用范围」）
        if strong_shop_hits == 0 and self._skill_prefix_map:
            en_to_zh = (
                ("cooldown", "冷却时间"),
                ("manacost", "魔法消耗"),
                ("mana", "魔法消耗"),
                ("damage", "伤害"),
                ("radius", "半径范围"),
                ("aoe", "作用范围"),
                ("level", "额外技能等级"),
                ("duration", "持续时间"),
                ("lifesteal", "吸血"),
                ("armor", "护甲"),
                ("speed", "速度"),
                ("charge", "充能"),
                ("bounce", "弹射次数"),
                ("range", "距离"),
            )
            for seg in all_segments:
                sn = seg["norm"]
                if not sn or not (0.16 <= seg["yn"] <= 0.58):
                    continue
                group = self._skill_prefix_map.get(sn)
                if not group:
                    continue
                # 避免在已命中的纪念品同位置重复添加
                if any(abs(seg["xn"] - c["x_norm"]) < 0.055 and abs(seg["yn"] - c["y_norm"]) < 0.045 for c in choice_cands):
                    continue
                # 收集该技能名正下方的属性描述文本
                below_texts = []
                for sub in all_segments:
                    if abs(sub["xn"] - seg["xn"]) < 0.085 and 0.008 <= (sub["yn"] - seg["yn"]) <= 0.22:
                        below_texts.append(sub["norm"])
                if not below_texts:
                    continue
                joined = "".join(below_texts)
                for en_k, zh_v in en_to_zh:
                    if en_k in joined:
                        joined += zh_v
                # 必须包含数值/属性关键词信号，避免把普通对话或技能栏误当强化卡
                if not any(k in joined for k in ("伤害", "冷却", "魔法", "范围", "半径", "等级", "持续", "次数", "速度", "护甲", "吸血", "充能", "生命", "治疗", "减速", "距离", "普通", "罕见", "稀有", "史诗", "传说")):
                    continue
                best_ag = None
                best_sc = -1.0
                for ag in group:
                    suff = ag["suffix_norm"]
                    desc_n = ag["desc_norm"]
                    sc = 0.0
                    if suff and suff in joined:
                        sc += 8.0
                    # 按中文双字词与单字重叠计分
                    for i_ch in range(max(0, len(suff) - 1)):
                        bi = suff[i_ch:i_ch + 2]
                        if len(bi) == 2 and bi in joined:
                            sc += 2.5
                    for ch in set(suff):
                        if "\u4e00" <= ch <= "\u9fff" and ch in joined:
                            sc += 0.4
                    for i_ch in range(max(0, len(desc_n) - 1)):
                        bi = desc_n[i_ch:i_ch + 2]
                        if len(bi) == 2 and bi in joined and all("\u4e00" <= c <= "\u9fff" for c in bi):
                            sc += 0.35
                    if sc > best_sc:
                        best_sc = sc
                        best_ag = ag
                if best_ag is not None and best_sc >= 1.2:
                    choice_cands.append({
                        "kind": "augment",
                        "id": best_ag["id"],
                        "name": best_ag["name"],
                        "confidence": round(min(0.95, 0.80 + min(0.15, best_sc * 0.015)), 3),
                        "x_norm": seg["xn"],
                        "y_norm": seg["yn"],
                        "screen_box": [int(round(seg["x"])), int(round(seg["y"])), int(round(seg["w"])), int(round(seg["h"]))],
                        "ocr_text": seg["text"],
                        "source": "ocr",
                    })

        # 空间位置去重（允许商店同一列上下出现 2 件相同散件，如双秘银锤），并按从上到下、从左到右排序
        raw_choices = sorted(choice_cands, key=lambda c: (c["confidence"], len(c["ocr_text"])), reverse=True)
        unique_choices: List[Dict[str, Any]] = []
        for ch in raw_choices:
            dup = False
            for ex in unique_choices:
                if abs(ch["x_norm"] - ex["x_norm"]) < 0.055 and abs(ch["y_norm"] - ex["y_norm"]) < 0.045:
                    dup = True
                    break
            if not dup:
                unique_choices.append(ch)
        unique_choices.sort(key=lambda c: (round(c["y_norm"] * 4) / 4.0, round(c["x_norm"], 2)))

        # 过滤落在卡片/货架描述内部的英雄名误命中
        filtered_heroes: List[Dict[str, Any]] = []
        for hh in hero_hits.values():
            inside_card = False
            if len(unique_choices) >= 2:
                for ch in unique_choices:
                    if abs(hh["x_norm"] - ch["x_norm"]) < 0.10 and 0.0 <= (hh["y_norm"] - ch["y_norm"]) < 0.20:
                        inside_card = True
                        break
            if not inside_card:
                filtered_heroes.append(hh)

        mat_cnt = sum(1 for c in unique_choices if c["kind"] in ("material", "extra_item", "antique"))
        sv_cnt = sum(1 for c in unique_choices if c["kind"] in ("souvenir", "souvenir_augment", "souvenir_upgrade_pack"))
        aug_cnt = sum(1 for c in unique_choices if c["kind"] == "augment")
        # 四态互斥场景分类器（彻底杜绝选饰品/选强化与商店混为一谈）：
        # 1) 强三选一标题词命中且无强商店标识 → 必为 souvenir_pick / augment_pick
        # 2) 强商店标识命中（限时特惠/刷新商店/总计）且无三选一标题 → 必为 shop
        # 3) 出现纪念品(sv_cnt>=1)或强化卡(aug_cnt>=2)且无强商店标识 → 锁定为选卡场景（绝不混入商店）
        # 4) 仅当无纪念品/强化卡干扰，且有商店弱特征+散件或多散件时才判为 shop
        if pick_ui_hits >= 1 and strong_shop_hits == 0:
            is_shop_ui = False
            ocr_scene_type = "souvenir_pick" if sv_cnt >= aug_cnt else "augment_pick"
        elif strong_shop_hits >= 1 and pick_ui_hits == 0:
            is_shop_ui = True
            ocr_scene_type = "shop"
        elif sv_cnt >= 1 and strong_shop_hits == 0 and (mat_cnt == 0 or sv_cnt >= mat_cnt):
            is_shop_ui = False
            ocr_scene_type = "souvenir_pick"
        elif aug_cnt >= 2 and strong_shop_hits == 0 and mat_cnt <= 1:
            is_shop_ui = False
            ocr_scene_type = "augment_pick"
        elif (strong_shop_hits >= 1 and (mat_cnt >= 1 or len(unique_choices) >= 1)) or (
            weak_shop_hits >= 1 and mat_cnt >= 1 and sv_cnt == 0 and aug_cnt == 0
        ) or (mat_cnt >= 2 and sv_cnt == 0 and aug_cnt == 0):
            is_shop_ui = True
            ocr_scene_type = "shop"
        else:
            is_shop_ui = False
            if sv_cnt >= 1:
                ocr_scene_type = "souvenir_pick"
            elif aug_cnt >= 1:
                ocr_scene_type = "augment_pick"
            else:
                ocr_scene_type = "other"

        mid_band_texts = [
            f"{s['text']}@{int(round(s['x']))},{int(round(s['y']))}"
            for s in all_segments
            if 0.28 <= s["yn"] <= 0.50 and len(s["norm"]) >= 2
        ][:12]

        if gold_candidates:
            gold_candidates.sort(key=lambda kv: kv[0], reverse=True)
            detected_gold = gold_candidates[0][1]

        return {
            "heroes": filtered_heroes,
            "choices": unique_choices[:12] if is_shop_ui else unique_choices[:6],
            "boss_id": detected_boss,
            "debug_mid_ocr": mid_band_texts,
            "ocr_segments": all_segments,
            "shop_signals": {
                "is_shop_ui": is_shop_ui,
                "ocr_scene_type": ocr_scene_type,
                "pick_ui_hits": pick_ui_hits,
                "strong_shop_hits": strong_shop_hits,
                "detected_gold": detected_gold,
                "detected_reroll_cost": detected_reroll_cost,
                "detected_free_reroll": detected_free_reroll,
                "reroll_box": reroll_box,
            },
        }

    # ------------------------------------------------------------------
    # 头像模板匹配通道（顶栏 + 左侧小队栏）
    # ------------------------------------------------------------------
    def _detect_heroes_by_portrait(self, bgr: np.ndarray, min_score: float) -> List[Dict[str, Any]]:
        H, W = bgr.shape[:2]
        all_hits: List[Dict[str, Any]] = []

        # 区域 1：顶部左上角 4 人英雄栏（仅扫 x: 2%..40%, y: 0..9.5%，避开商店顶部标题框误认）
        top_x0 = int(round(W * 0.02))
        top_x1 = min(W, max(top_x0 + 160, int(round(W * 0.40))))
        top_h = max(44, int(round(H * 0.095)))
        top_band = bgr[0:top_h, top_x0:top_x1]
        top_scale = 88.0 / float(top_h)
        top_canon = cv2.resize(
            top_band,
            (max(120, int(round(top_band.shape[1] * top_scale))), 88),
            interpolation=cv2.INTER_AREA,
        )
        top_slots = self._scan_roi(
            top_canon,
            self._portrait_templates,
            heights_px=[24, 32, 42, 52, 64],
            aspect=1.78,
            min_score=max(0.60, min_score),
            bank="portrait",
            max_slots=4,
        )
        for score, hid, x, y, w, h in top_slots:
            sx = top_x0 + int(round(x / top_scale))
            sy = int(round(y / top_scale))
            sw, sh = int(round(w / top_scale)), int(round(h / top_scale))
            all_hits.append({
                "hero_id": hid,
                "confidence": round(score, 3),
                "x_norm": (sx + sw / 2.0) / float(max(1, W)),
                "y_norm": (sy + sh / 2.0) / float(max(1, H)),
                "screen_box": [sx, sy, sw, sh],
            })

        # 区域 2：左侧 4 人 PvE 小队状态栏（x: 0..20%, y: 4%..68%）
        if len(all_hits) < 3:
            lx0, lx1 = 0, max(120, int(round(W * 0.22)))
            ly0, ly1 = int(round(H * 0.04)), int(round(H * 0.68))
            left_roi = bgr[ly0:ly1, lx0:lx1]
            left_scale = 240.0 / float(max(1, left_roi.shape[1]))
            left_canon = cv2.resize(
                left_roi,
                (240, max(120, int(round(left_roi.shape[0] * left_scale)))),
                interpolation=cv2.INTER_AREA,
            )
            left_slots = self._scan_roi(
                left_canon,
                self._portrait_templates,
                heights_px=[24, 30, 38, 46],
                aspect=1.78,
                min_score=max(0.56, min_score),
                bank="portrait",
                max_slots=4,
            )
            # 若横幅头像不够，尝试 1:1 英雄小图标匹配
            if len(left_slots) < 2 and self._icon_templates:
                icon_slots = self._scan_roi(
                    left_canon,
                    self._icon_templates,
                    heights_px=[22, 28, 36, 44],
                    aspect=1.0,
                    min_score=max(0.62, min_score),
                    bank="icon",
                    max_slots=4,
                )
                if len(icon_slots) > len(left_slots):
                    left_slots = icon_slots

            for score, hid, x, y, w, h in left_slots:
                sx = int(round(lx0 + x / left_scale))
                sy = int(round(ly0 + y / left_scale))
                sw, sh = int(round(w / left_scale)), int(round(h / left_scale))
                all_hits.append({
                    "hero_id": hid,
                    "confidence": round(score, 3),
                    "x_norm": (sx + sw / 2.0) / float(max(1, W)),
                    "y_norm": (sy + sh / 2.0) / float(max(1, H)),
                    "screen_box": [sx, sy, sw, sh],
                })

        # 去重保留每个 hero_id 最高分
        best_by_hid: Dict[str, Dict[str, Any]] = {}
        for h in all_hits:
            prev = best_by_hid.get(h["hero_id"])
            if prev is None or h["confidence"] > prev["confidence"]:
                best_by_hid[h["hero_id"]] = h
        return sorted(best_by_hid.values(), key=lambda x: x["confidence"], reverse=True)[:4]

    # ------------------------------------------------------------------
    # 商店装备官方图标两阶段精准匹配（比例自适应 1080p/2K/4K + 全分辨率复核零误匹配）
    # ------------------------------------------------------------------
    def _detect_shop_items_by_icon(
        self,
        bgr: np.ndarray,
        min_score: float = 0.82,
        exclude_bottom_hud: bool = True,
        max_items: int = 8,
    ) -> List[Dict[str, Any]]:
        if not self._item_templates:
            return []
        H, W = bgr.shape[:2]
        # 屏蔽顶部英雄栏与底部玩家 6 格物品栏（y: 8%..78%）
        y0 = int(H * 0.08) if exclude_bottom_hud else 0
        y1 = int(H * 0.78) if exclude_bottom_hud else H
        roi = bgr[y0:y1, :]
        rh, rw = roi.shape[:2]
        if rh < 36 or rw < 36:
            return []

        # Step 1：240px 灰度 + 4 线程并行极速粗扫（OpenCV C++ 释放 GIL，2560x1440 耗时 <0.5s！）
        canon_h = 240.0 if exclude_bottom_hud else min(240.0, float(rh))
        scale = min(1.0, canon_h / float(max(1, rh)))
        canon_bgr = cv2.resize(roi, (max(36, int(round(rw * scale))), max(36, int(round(rh * scale)))), interpolation=cv2.INTER_AREA)
        canon_gray = cv2.cvtColor(canon_bgr, cv2.COLOR_BGR2GRAY)
        ch, cw = canon_gray.shape[:2]

        # 在 240px 高度上：11..26px 对应 2560x1440 上的 46..109px、1920x1080 上的 35..82px、1280x720 上的 23..55px
        cand_heights = [11, 14, 18, 24] if exclude_bottom_hud else [18, 26, 36]
        coarse_floor = max(0.64, min_score - 0.16)
        items_list = list(self._item_templates.items())

        def _scan_scale(th: int) -> List[Tuple[float, str, str, str, str, int, int, int, int]]:
            tw = max(12, int(round(th * 1.375)))
            if th >= ch - 2 or tw >= cw - 2:
                return []
            local_hits: List[Tuple[float, str, str, str, str, int, int, int, int]] = []
            for stem, (tbgr, tmask, kind, item_id, disp) in items_list:
                t_clean, _ = self._get_resized("item", stem, tbgr, tmask, th, tw)
                t_gray = cv2.cvtColor(t_clean, cv2.COLOR_BGR2GRAY)
                res = cv2.matchTemplate(canon_gray, t_gray, cv2.TM_CCOEFF_NORMED)
                _, cscore, _, max_loc = cv2.minMaxLoc(res)
                if cscore >= coarse_floor:
                    mx, my = int(max_loc[0]), int(max_loc[1])
                    local_hits.append((float(cscore), stem, kind, item_id, disp, mx, my, tw, th))
            return local_hits

        coarse_cands: List[Tuple[float, str, str, str, str, int, int, int, int]] = []
        with ThreadPoolExecutor(max_workers=min(4, len(cand_heights))) as pool:
            for part in pool.map(_scan_scale, cand_heights):
                coarse_cands.extend(part)

        # Step 2：在原始全分辨率 bgr 上做像素级精校 + RGB 颜色一致性校验（彻底杜绝随机误匹配！）
        coarse_cands.sort(key=lambda x: x[0], reverse=True)
        verified: List[Tuple[float, str, str, str, int, int, int, int]] = []
        seen_stem_pos = set()

        for cscore, stem, kind, item_id, disp, mx, my, tw, th in coarse_cands[:60]:
            sx = int(round(mx / scale))
            sy = int(round(y0 + my / scale))
            sw = max(20, int(round(tw / scale)))
            sh = max(16, int(round(th / scale)))
            grid_key = (stem, sx // 16, sy // 16)
            if grid_key in seen_stem_pos:
                continue
            seen_stem_pos.add(grid_key)

            pad = max(6, int(round(sh * 0.14)))
            px0, py0 = max(0, sx - pad), max(0, sy - pad)
            px1, py1 = min(W, sx + sw + pad), min(H, sy + sh + pad)
            patch = bgr[py0:py1, px0:px1]
            if patch.shape[0] < sh or patch.shape[1] < sw:
                continue

            tbgr = self._item_templates[stem][0]
            best_fine = -1.0
            best_box = [sx, sy, sw, sh]
            # 在原图上微调 ±10% 尺度锁定精确像素边框
            for mult in (0.92, 1.0, 1.08):
                nw = max(18, int(round(sw * mult)))
                nh = max(14, int(round(sh * mult)))
                if nh > patch.shape[0] or nw > patch.shape[1]:
                    continue
                ntpl = cv2.resize(tbgr, (nw, nh), interpolation=cv2.INTER_AREA)
                r2 = cv2.matchTemplate(patch, ntpl, cv2.TM_CCOEFF_NORMED)
                _, fval, _, floc = cv2.minMaxLoc(r2)
                if fval > best_fine:
                    fx, fy = px0 + int(floc[0]), py0 + int(floc[1])
                    matched_crop = bgr[fy:fy + nh, fx:fx + nw]
                    if matched_crop.shape[:2] == ntpl.shape[:2] and float(matched_crop.std()) >= 16.0:
                        # 颜色均值一致性硬门槛：真实 Valve 装备图标与原图色差极小，随机地形/技能光效直接淘汰
                        col_diff = float(np.mean(np.abs(matched_crop.mean(axis=(0, 1)) - ntpl.mean(axis=(0, 1)))))
                        if col_diff <= 30.0:
                            best_fine = float(fval)
                            best_box = [fx, fy, nw, nh]

            if best_fine >= min_score:
                verified.append((best_fine, kind, item_id, disp, best_box[0], best_box[1], best_box[2], best_box[3]))

        # 空间去重（每个位置保留最高分，同一 item_id 只留最高分）
        verified.sort(key=lambda x: x[0], reverse=True)
        chosen: List[Dict[str, Any]] = []
        used_keys = set()
        for score, kind, item_id, disp, sx, sy, sw, sh in verified:
            key = (kind, item_id)
            if key in used_keys:
                continue
            cx, cy = sx + sw / 2.0, sy + sh / 2.0
            overlap = False
            for ex in chosen:
                ebx = ex["screen_box"]
                if abs(cx - (ebx[0] + ebx[2] / 2.0)) < max(sw, ebx[2]) * 0.6 and abs(cy - (ebx[1] + ebx[3] / 2.0)) < max(sh, ebx[3]) * 0.6:
                    overlap = True
                    break
            if overlap:
                continue
            used_keys.add(key)
            chosen.append({
                "kind": kind,
                "id": item_id,
                "name": disp,
                "confidence": round(score, 3),
                "x_norm": cx / float(max(1, W)),
                "y_norm": cy / float(max(1, H)),
                "screen_box": [sx, sy, sw, sh],
                "ocr_text": "",
                "source": "icon",
            })
            if len(chosen) >= max_items:
                break

        chosen.sort(key=lambda c: (round(c["y_norm"] * 4) / 4.0, round(c["x_norm"], 2)))
        return chosen

    # ------------------------------------------------------------------
    # 鼠标悬停极速微扫（BazaarHoverWiki 思路：局部 520x380 区域 0.2s 识别）
    # ------------------------------------------------------------------
    def recognize_hover(self, bgr: np.ndarray) -> Dict[str, Any]:
        """对鼠标周围小裁剪图执行极速 OCR + 图标匹配，返回鼠标下最核心的单个图鉴条目。"""
        t0 = time.perf_counter()
        self._load_templates()
        with ThreadPoolExecutor(max_workers=2) as pool:
            f_ocr = pool.submit(self._detect_by_ocr, bgr)
            f_ico = pool.submit(self._detect_shop_items_by_icon, bgr, 0.80, False, 3)
            ocr_res = f_ocr.result()
            ico_hits = f_ico.result()

        candidates: List[Dict[str, Any]] = []
        for ch in ocr_res.get("choices") or []:
            candidates.append({**ch, "source": "ocr"})
        for ih in ico_hits:
            if not any(c["kind"] == ih["kind"] and c["id"] == ih["id"] for c in candidates):
                candidates.append(ih)

        # 优先取离鼠标裁剪区中心 (0.5, 0.5) 最近且置信度最高的条目
        candidates.sort(
            key=lambda c: (
                c["confidence"] - 0.35 * (abs(c["x_norm"] - 0.5) + abs(c["y_norm"] - 0.5))
            ),
            reverse=True,
        )
        best = candidates[0] if candidates else None
        return {
            "found": best is not None,
            "item": best,
            "all_matches": candidates[:3],
            "elapsed_ms": int(round((time.perf_counter() - t0) * 1000)),
        }

    # ------------------------------------------------------------------
    # 通道 4：底部 Dota 2 装备栏（6 主槽 + 3 背包槽 + 魔晶灯）视觉图标检测
    # ------------------------------------------------------------------
    def _detect_inventory_items(self, bgr: np.ndarray) -> List[Dict[str, Any]]:
        """扫描屏幕底部的 6 格主装备栏、3 格灰显背包槽及阿哈利姆魔晶亮灯状态，确定玩家已拥有的装备。"""
        if not self._inventory_templates:
            return []
        H, W = bgr.shape[:2]
        if W < 640 or H < 400:
            return []
        # 仅在 16:9 / 16:10 常规宽高比下按 HUD 比例定位（避免非标准截图误匹配）
        aspect = float(W) / float(H)
        if aspect < 1.45 or aspect > 2.2:
            return []

        tw = max(14, int(round(W * 0.0315)))
        th = max(12, int(round(H * 0.042)))
        pad_x = max(3, int(round(W * 0.0032)))
        pad_y = max(3, int(round(H * 0.0055)))

        # 经 2560x1440 / 1920x1080 实机校验的 6 主槽 + 3 背包槽坐标
        xs = [(0.574, 0.608), (0.610, 0.644), (0.646, 0.680)]
        ys = [(0.870, 0.919), (0.921, 0.970), (0.971, 0.998)]
        detected: List[Dict[str, Any]] = []

        # 预缩双尺度模板核心裁剪（兼容不同分辨率/槽边框厚度，同时避开左下附魔图标与右下蓝耗数字）
        resized_main = []
        resized_bp = []
        scales_main = [(tw, th), (max(16, int(round(W * 0.0342))), max(13, int(round(H * 0.047))))]
        for tbgr, tgray, kind, iid, nm in self._inventory_templates:
            subs = []
            for sw_i, sh_i in scales_main:
                t_rs = cv2.resize(tbgr, (sw_i, sh_i), interpolation=cv2.INTER_AREA)
                y0_s, y1_s = max(1, int(sh_i * 0.06)), max(8, int(sh_i * 0.76))
                x0_s, x1_s = max(1, int(sw_i * 0.14)), max(8, int(sw_i * 0.86))
                subs.append(t_rs[y0_s:y1_s, x0_s:x1_s])
            resized_main.append((subs, kind, iid, nm))
            g_rs = cv2.resize(tgray, (tw, th), interpolation=cv2.INTER_AREA)
            resized_bp.append((g_rs, kind, iid, nm))
        sub_x0, sub_x1 = max(1, int(tw * 0.14)), max(8, int(tw * 0.86))

        for r_i, (y0p, y1p) in enumerate(ys):
            is_bp = (r_i == 2)
            for c_i, (x0p, x1p) in enumerate(xs):
                sx0 = int(W * x0p)
                sy0 = int(H * y0p)
                sx1 = int(W * x1p)
                sy1 = int(H * y1p)
                rx0, rx1 = max(0, sx0 - pad_x), min(W, sx1 + pad_x)
                ry0, ry1 = max(0, sy0 - (2 if is_bp else pad_y)), min(H, sy1 + (0 if is_bp else pad_y))
                roi = bgr[ry0:ry1, rx0:rx1]
                if roi.size == 0:
                    continue
                # 空装备槽为暗灰纯色底，标准差极低（< 18）直接跳过
                if float(np.std(roi)) < 18.0:
                    continue
                slot_idx = r_i * 3 + c_i
                best_sc = -1.0
                second_sc = -1.0
                best_hit: Optional[Tuple[str, str, str]] = None

                if not is_bp:
                    for subs, kind, iid, nm in resized_main:
                        sc_item = -1.0
                        for t_sub in subs:
                            if t_sub.shape[0] >= roi.shape[0] or t_sub.shape[1] >= roi.shape[1]:
                                continue
                            s_cur = float(cv2.matchTemplate(roi, t_sub, cv2.TM_CCOEFF_NORMED).max())
                            if s_cur > sc_item:
                                sc_item = s_cur
                        if sc_item > best_sc:
                            if best_hit and best_hit[1] != iid:
                                second_sc = best_sc
                            best_sc = sc_item
                            best_hit = (kind, iid, nm)
                        elif best_hit and iid != best_hit[1] and sc_item > second_sc:
                            second_sc = sc_item
                    if best_hit and (best_sc >= 0.76 or (best_sc >= 0.71 and (best_sc - second_sc) >= 0.06)):
                        detected.append({
                            "slot": f"slot{slot_idx}",
                            "kind": best_hit[0],
                            "id": best_hit[1],
                            "name": best_hit[2],
                            "confidence": round(best_sc, 3),
                            "box": [sx0, sy0, sx1 - sx0, sy1 - sy0],
                        })
                else:
                    roi_g = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
                    th_c = max(6, min(th, roi_g.shape[0] - 3))
                    if th_c < 7:
                        continue
                    for g_rs, kind, iid, nm in resized_bp:
                        t_sub = g_rs[1:th_c, sub_x0:sub_x1]
                        if t_sub.shape[0] >= roi_g.shape[0] or t_sub.shape[1] >= roi_g.shape[1]:
                            continue
                        sc = float(cv2.matchTemplate(roi_g, t_sub, cv2.TM_CCOEFF_NORMED).max())
                        if sc > best_sc:
                            if best_hit and best_hit[1] != iid:
                                second_sc = best_sc
                            best_sc = sc
                            best_hit = (kind, iid, nm)
                        elif best_hit and iid != best_hit[1] and sc > second_sc:
                            second_sc = sc
                    if best_hit and best_sc >= 0.78 and (best_sc - second_sc) >= 0.05:
                        detected.append({
                            "slot": f"backpack{c_i}",
                            "kind": best_hit[0],
                            "id": best_hit[1],
                            "name": best_hit[2],
                            "confidence": round(best_sc, 3),
                            "box": [sx0, sy0, sx1 - sx0, sy1 - sy0],
                        })

        # 检测阿哈利姆魔晶指示灯（位于技能栏右侧、物品栏左侧 x: 54.4%~56.6%, y: 92.2%~95.4%）：亮青蓝光表示已吃魔晶
        sh_roi = bgr[int(H * 0.922):int(H * 0.954), int(W * 0.544):int(W * 0.566)]
        if sh_roi.size > 0:
            b_ch, g_ch, r_ch = sh_roi[:, :, 0], sh_roi[:, :, 1], sh_roi[:, :, 2]
            cyan_ratio = float(np.mean((b_ch > 180) & (g_ch > 140) & (r_ch < 105)))
            if cyan_ratio >= 0.085:
                detected.append({
                    "slot": "shard",
                    "kind": "extra_item",
                    "id": "aghanims-shard",
                    "name": "阿哈利姆魔晶",
                    "confidence": round(min(0.95, 0.72 + cyan_ratio), 3),
                    "box": [int(W * 0.544), int(H * 0.922), int(W * 0.022), int(H * 0.032)],
                })

        return detected

    # ------------------------------------------------------------------
    # 主入口：四通道并行（英雄头像 + 全屏 OCR + 装备图标模板 + 底部装备栏检测）融合
    # ------------------------------------------------------------------
    def recognize(self, bgr: np.ndarray, min_score: float = 0.54) -> Dict[str, Any]:
        t0 = time.perf_counter()
        self._load_templates()
        data = self.client.get_data()
        heroes_map = data["heroes"]
        H, W = bgr.shape[:2]

        with ThreadPoolExecutor(max_workers=4) as pool:
            f_portrait = pool.submit(self._detect_heroes_by_portrait, bgr, min_score)
            f_ocr = pool.submit(self._detect_by_ocr, bgr)
            f_items = pool.submit(self._detect_shop_items_by_icon, bgr, 0.82, True, 12)
            f_inv = pool.submit(self._detect_inventory_items, bgr)
            portrait_hits = f_portrait.result()
            ocr_res = f_ocr.result()
            icon_item_hits = f_items.result()
            inventory_hits = f_inv.result()

        ocr_heroes = ocr_res["heroes"]
        raw_cards = list(ocr_res["choices"])
        detected_boss = ocr_res["boss_id"]
        shop_signals = dict(ocr_res.get("shop_signals") or {})
        is_shop_ui = bool(shop_signals.get("is_shop_ui"))
        ocr_scene_type = str(shop_signals.get("ocr_scene_type") or "other")
        pick_locked = ocr_scene_type in ("souvenir_pick", "augment_pick") and int(shop_signals.get("strong_shop_hits", 0)) == 0

        # 融合「商店装备官方图标匹配」与「OCR 文字识别」：
        # 严守互斥铁律：一旦 OCR 判定为选纪念品/选强化三选一（pick_locked），绝不注入任何商店图标命中！
        if icon_item_hits and not pick_locked:
            has_pick_cards = any(
                c["kind"] in ("souvenir", "souvenir_augment", "souvenir_upgrade_pack", "augment")
                for c in ocr_res["choices"]
            )
            if is_shop_ui or (len(icon_item_hits) >= 2 and not has_pick_cards):
                is_shop_ui = True
                ocr_scene_type = "shop"
                shop_signals["is_shop_ui"] = True
                shop_signals["ocr_scene_type"] = "shop"
                matched_ocr_indices = set()
                for ih in icon_item_hits:
                    best_idx = -1
                    best_dist = 999.0
                    for idx_c, c in enumerate(raw_cards):
                        if idx_c in matched_ocr_indices:
                            continue
                        if c["kind"] == ih["kind"] and c["id"] == ih["id"]:
                            dist = abs(c["x_norm"] - ih["x_norm"]) + abs(c["y_norm"] - ih["y_norm"])
                            if dist < best_dist and dist < 0.16:
                                best_dist = dist
                                best_idx = idx_c
                    if best_idx >= 0:
                        matched_ocr_indices.add(best_idx)
                        raw_cards[best_idx]["confidence"] = max(raw_cards[best_idx]["confidence"], ih["confidence"], 0.97)
                        raw_cards[best_idx]["screen_box"] = ih["screen_box"]
                        raw_cards[best_idx]["x_norm"] = ih["x_norm"]
                        raw_cards[best_idx]["y_norm"] = ih["y_norm"]
                        raw_cards[best_idx]["source"] = "both"
                    else:
                        raw_cards.append(ih)

        # 商店模式处理：
        # 1) 仅保留商店商品（散件/常规装/古董，以及右侧限时特惠区 x >= 0.65 刷出的纪念品），清除说明文字误命中
        # 2) 纯 OCR 命中的常规成品/特惠装，按所在行把窄文字框精准投射到对应装备图标位置
        if is_shop_ui:
            filtered_shop_cards = []
            for c in raw_cards:
                if c["kind"] in ("material", "antique", "extra_item"):
                    filtered_shop_cards.append(c)
                elif c["kind"] == "souvenir" and float(c.get("x_norm", 0.0)) >= 0.65:
                    c["is_limited_offer"] = True
                    filtered_shop_cards.append(c)
            raw_cards = filtered_shop_cards
            for c in raw_cards:
                if c.get("source") == "ocr":
                    bx, by, bw, bh = c["screen_box"]
                    if bh < H * 0.024 and bx > W * 0.16:
                        if by < H * 0.15 and bx < W * 0.68:
                            icon_h = max(32, int(round(H * 0.042)))
                            icon_w = int(round(icon_h * 1.36))
                            cx = bx + bw / 2.0
                            ex = max(0, min(W - icon_w, int(round(cx - icon_w / 2.0))))
                            ey = min(H - icon_h, int(round(by + H * 0.065)))
                        else:
                            icon_h = max(28, int(round(H * 0.032)))
                            icon_w = int(round(icon_h * 1.36))
                            ex = max(0, int(round(bx - icon_w - H * 0.007)))
                            ey = max(0, int(round(by - H * 0.003)))
                        c["screen_box"] = [ex, ey, icon_w, icon_h]
                        c["x_norm"] = (ex + icon_w / 2.0) / float(max(1, W))
                        c["y_norm"] = (ey + icon_h / 2.0) / float(max(1, H))
            # 3) 从图标周围 OCR 文本提取每件商品的真实商店现价（如 -20% 折扣价 1,106 / 附魔加价 700 / 总计 1,980）
            ocr_segs = ocr_res.get("ocr_segments") or []
            for c in raw_cards:
                bx, by, bw, bh = c["screen_box"]
                icx = bx + bw / 2.0
                is_top_row = (by < H * 0.24)
                price_hits: List[Tuple[float, int]] = []
                disc_flag = False
                for seg in ocr_segs:
                    sx_s, sy_s, sw_s, sh_s = seg["x"], seg["y"], seg["w"], seg["h"]
                    scx = sx_s + sw_s / 2.0
                    if is_top_row:
                        # 顶部成品：总计价格位于图标正下方
                        if abs(scx - icx) > W * 0.068 or not (by + bh * 0.5 <= sy_s <= by + bh + H * 0.068):
                            continue
                    else:
                        # 散件与右侧限时特惠：价格位于图标右侧或略下方，折扣标位于卡右上角
                        if not (bx - W * 0.008 <= sx_s <= bx + bw + W * 0.11):
                            continue
                        if not (by - H * 0.036 <= sy_s <= by + bh + H * 0.042):
                            continue
                    compact_s = re.sub(r"[\s,，]+", "", seg["text"] or "")
                    if "折扣" in compact_s or re.search(r"-\d{2}%", compact_s):
                        disc_flag = True
                        continue
                    # 屏蔽百分比/属性加减行（如 +16 / -8% / +4%）
                    if any(sym in compact_s for sym in ("%", "+", "冷却", "伤害", "范围", "攻速", "速度")):
                        continue
                    for m_p in re.finditer(r"(?<!\d)(\d{3,4})(?!\d)", compact_s):
                        pv = int(m_p.group(1))
                        if 100 <= pv <= 9500:
                            price_hits.append((sx_s + m_p.start() * 6.0, pv))
                if price_hits:
                    price_hits.sort(key=lambda kv: kv[0])
                    # 当出现「原价 ▼ 折扣价」或「原价 ▲ 附魔价」两个数字时，取最右侧现价
                    dedup_vals: List[int] = []
                    for _, pv in price_hits:
                        if not dedup_vals or dedup_vals[-1] != pv:
                            dedup_vals.append(pv)
                    c["price"] = dedup_vals[-1]
                    if len(dedup_vals) >= 2 and dedup_vals[-1] < dedup_vals[0]:
                        disc_flag = True
                if disc_flag:
                    c["is_discounted"] = True

            raw_cards.sort(key=lambda c: (round(c["y_norm"] * 4) / 4.0, round(c["x_norm"], 2)))
            raw_cards = raw_cards[:12]
        else:
            # 非商店三选一卡片模式（纪念品 / 技能强化 / 邪异 / 塔罗）：
            # 0) 仅当已识别出多张纪念品/强化卡时，剔除误混入的散件/常规装/古董，保证三选一结果纯净
            pure_pick_cards = [
                c for c in raw_cards
                if c["kind"] in ("souvenir", "souvenir_augment", "souvenir_upgrade_pack", "augment")
            ]
            if len(pure_pick_cards) >= 2:
                raw_cards = pure_pick_cards
            # 1) 同一水平行聚类，过滤卡片正文说明里的误命中（如「暗杀·伤害」落在「训练瞄准镜」正文 y=715 处）
            if len(raw_cards) >= 2:
                rows: List[List[Dict[str, Any]]] = []
                for c in sorted(raw_cards, key=lambda item: item["y_norm"]):
                    placed = False
                    for r in rows:
                        if abs(c["y_norm"] - r[0]["y_norm"]) < 0.055:
                            r.append(c)
                            placed = True
                            break
                    if not placed:
                        rows.append([c])
                # 优先选择命中最多、且含纪念品/强化的主标题行
                rows.sort(
                    key=lambda r: (
                        len(r),
                        sum(1 for x in r if x["kind"] in ("souvenir", "souvenir_augment", "souvenir_upgrade_pack", "augment")),
                        -abs(r[0]["y_norm"] - 0.38),
                    ),
                    reverse=True,
                )
                main_row = rows[0]
                if len(main_row) >= 2:
                    row_y = sum(x["y_norm"] for x in main_row) / float(len(main_row))
                    cleaned = []
                    for c in raw_cards:
                        # 位于主标题行下方正文区且水平落在某张卡内的，直接视为正文噪声过滤掉
                        if (c["y_norm"] - row_y) > 0.06 and any(abs(c["x_norm"] - m["x_norm"]) < 0.11 for m in main_row):
                            continue
                        cleaned.append(c)
                    raw_cards = main_row if len(main_row) >= 3 else cleaned

            raw_cards.sort(key=lambda c: c["x_norm"])
            raw_cards = raw_cards[:4]

            # 2) 把极窄的卡片标题 OCR 框（如 2560x1440 下的 93x18 标题条）扩展为完整卡片外框，
            #    确保发光金星与「★ 选它」浮标稳稳落在整张卡片外围而不遮住标题与说明文字！
            if raw_cards:
                xs = sorted(c["screen_box"][0] + c["screen_box"][2] / 2.0 for c in raw_cards)
                dxs = [xs[i + 1] - xs[i] for i in range(len(xs) - 1) if (xs[i + 1] - xs[i]) > W * 0.08]
                min_dx = min(dxs) if dxs else (W * 0.165)
                for c in raw_cards:
                    bx, by, bw, bh = c["screen_box"]
                    if bh < H * 0.035 and bw < W * 0.14:
                        card_w = max(bw + 40, min(int(round(W * 0.138)), int(round(min_dx * 0.80))))
                        cx = bx + bw / 2.0
                        ex = max(8, min(W - card_w - 8, int(round(cx - card_w / 2.0))))
                        ey = max(int(round(H * 0.08)), int(round(by - H * 0.097)))
                        card_h = min(H - ey - int(round(H * 0.08)), int(round(H * 0.39)))
                        c["screen_box"] = [ex, ey, card_w, card_h]
                        c["x_norm"] = (ex + card_w / 2.0) / float(max(1, W))
                        c["y_norm"] = (ey + card_h / 2.0) / float(max(1, H))

        p_by_id = {h["hero_id"]: h for h in portrait_hits}
        fused_squad: List[Dict[str, Any]] = []
        used_ids = set()

        # Step A：名称 OCR 优先（抗至宝/身心皮肤）
        for oh in sorted(ocr_heroes, key=lambda x: x["confidence"], reverse=True):
            hid = oh["hero_id"]
            if hid in used_ids or len(fused_squad) >= 4:
                continue
            ph = p_by_id.get(hid)
            if ph:
                src = "both"
                conf = round(max(oh["confidence"], ph["confidence"], 0.96), 3)
                sbox = ph["screen_box"]
                xn, yn = ph["x_norm"], ph["y_norm"]
            else:
                src = "name"
                conf = round(oh["confidence"], 3)
                sbox = oh["screen_box"]
                xn, yn = oh["x_norm"], oh["y_norm"]
            used_ids.add(hid)
            fused_squad.append({
                "hero_id": hid,
                "confidence": conf,
                "source": src,
                "ocr_text": oh.get("ocr_text", ""),
                "x_norm": xn,
                "y_norm": yn,
                "screen_box": sbox,
            })

        # Step B：头像匹配补齐剩余小队槽位（忽略与已锁定名称冲突的皮肤误认）
        for ph in sorted(portrait_hits, key=lambda x: x["confidence"], reverse=True):
            if len(fused_squad) >= 4:
                break
            hid = ph["hero_id"]
            if hid in used_ids:
                continue
            conflict = False
            for ex in fused_squad:
                if ex["source"] == "name" and abs(ex["x_norm"] - ph["x_norm"]) < 0.07 and abs(ex["y_norm"] - ph["y_norm"]) < 0.07:
                    conflict = True
                    break
            if conflict:
                continue
            used_ids.add(hid)
            fused_squad.append({
                "hero_id": hid,
                "confidence": round(ph["confidence"], 3),
                "source": "portrait",
                "ocr_text": "",
                "x_norm": ph["x_norm"],
                "y_norm": ph["y_norm"],
                "screen_box": ph["screen_box"],
            })

        fused_squad.sort(key=lambda f: (round(f["x_norm"], 2), round(f["y_norm"], 2)))

        # 生成标注预览图
        pv_scale = min(1.0, 960.0 / float(max(1, W)))
        preview = cv2.resize(
            bgr,
            (int(round(W * pv_scale)), int(round(H * pv_scale))),
            interpolation=cv2.INTER_AREA,
        )

        source_label_zh = {"both": "名+图", "name": "名称", "portrait": "头像"}
        squad_out: List[Dict[str, Any]] = []
        for f in fused_squad:
            hid = f["hero_id"]
            info = heroes_map.get(hid, {})
            squad_out.append({
                "hero_id": hid,
                "name_zh": info.get("name_zh", hid),
                "name_en": info.get("name_en", ""),
                "confidence": f["confidence"],
                "source": f["source"],
                "source_label": source_label_zh.get(f["source"], f["source"]),
                "ocr_text": f["ocr_text"],
                "box": f["screen_box"],
                "image": info.get("portrait_url", ""),
                "icon": info.get("icon_url", ""),
            })
            sx, sy, sw, sh = f["screen_box"]
            px, py = int(round(sx * pv_scale)), int(round(sy * pv_scale))
            pw, ph = max(14, int(round(sw * pv_scale))), max(14, int(round(sh * pv_scale)))
            cv2.rectangle(preview, (px, py), (px + pw, py + ph), (120, 214, 140), 2)

        slot_names = ["左卡", "中卡", "右卡", "卡4"]
        cards_out: List[Dict[str, Any]] = []
        shop_items_out: List[Dict[str, Any]] = []

        for idx, ch in enumerate(raw_cards):
            entry = {
                "slot_label": (f"货位{idx + 1}" if is_shop_ui else (slot_names[idx] if idx < len(slot_names) else f"卡{idx + 1}")),
                "kind": ch["kind"],
                "id": ch["id"],
                "name": ch["name"],
                "confidence": ch["confidence"],
                "source": ch.get("source", "ocr"),
                "ocr_text": ch["ocr_text"],
                "box": ch["screen_box"],
            }
            if ch.get("price"):
                entry["price"] = int(ch["price"])
            if ch.get("is_discounted"):
                entry["is_discounted"] = True
            if is_shop_ui:
                shop_items_out.append(entry)
                box_color = (248, 130, 180)
            else:
                cards_out.append(entry)
                box_color = (84, 178, 226)
            sx, sy, sw, sh = ch["screen_box"]
            px, py = int(round(sx * pv_scale)), int(round(sy * pv_scale))
            pw, ph = max(16, int(round(sw * pv_scale))), max(16, int(round(sh * pv_scale)))
            cv2.rectangle(preview, (px, py), (px + pw, py + ph), box_color, 3)

        # 若识别出刷新商店按钮框，用明青色画到调试图便于核对
        rbox = shop_signals.get("reroll_box")
        if rbox and len(rbox) == 4:
            rx, ry, rw, rh = rbox
            cv2.rectangle(
                preview,
                (int(round(rx * pv_scale)), int(round(ry * pv_scale))),
                (int(round((rx + rw) * pv_scale)), int(round((ry + rh) * pv_scale))),
                (245, 220, 60),
                2,
            )

        # 用亮绿色标出底部装备栏识别到的已拥有装备
        for inv_it in inventory_hits:
            ib = inv_it.get("box")
            if ib and len(ib) == 4:
                ix, iy, iw, ih = ib
                cv2.rectangle(
                    preview,
                    (int(round(ix * pv_scale)), int(round(iy * pv_scale))),
                    (int(round((ix + iw) * pv_scale)), int(round((iy + ih) * pv_scale))),
                    (90, 240, 140),
                    2,
                )

        ok, jpg_buf = cv2.imencode(".jpg", preview, [int(cv2.IMWRITE_JPEG_QUALITY), 84])
        preview_b64 = base64.b64encode(jpg_buf.tobytes()).decode("ascii") if ok else ""

        if is_shop_ui and shop_items_out:
            scan_type = "shop"
            scene_type = "shop"
        elif len(cards_out) >= 2 and squad_out:
            scan_type = "both"
            scene_type = "souvenir_pick" if any(c["kind"] in ("souvenir", "souvenir_augment", "souvenir_upgrade_pack") for c in cards_out) else "augment_pick"
        elif len(cards_out) >= 1:
            scan_type = "pick_cards"
            scene_type = "souvenir_pick" if any(c["kind"] in ("souvenir", "souvenir_augment", "souvenir_upgrade_pack") for c in cards_out) else "augment_pick"
        elif squad_out:
            scan_type = "squad"
            scene_type = "squad"
        else:
            scan_type = "empty"
            scene_type = "empty"

        elapsed_ms = int(round((time.perf_counter() - t0) * 1000))
        return {
            "scan_type": scan_type,
            "scene_type": scene_type,
            "squad": squad_out,
            "pick_cards": cards_out,
            "shop_items": shop_items_out,
            "shop_signals": shop_signals,
            "detected_inventory": inventory_hits,
            "detected_boss": detected_boss,
            "total_heroes": len(squad_out),
            "total_cards": len(cards_out),
            "total_shop_items": len(shop_items_out),
            "debug_mid_ocr": ocr_res.get("debug_mid_ocr") or [],
            "elapsed_ms": elapsed_ms,
            "preview_base64": f"data:image/jpeg;base64,{preview_b64}" if preview_b64 else "",
        }
