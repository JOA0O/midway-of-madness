"""Windows 原生 32 位透明鼠标穿透极简原位星标 HUD（零注入、VAC 安全、关商店自动消失）。

核心升级：
1. **极简灵动美学**：
   - 必买/首选件：发光金星 ★ + 极细四角 L 形瞄准角标 + 单行精简胶囊（如 `★ 必买 → 弩炮`）；
   - 高性价比推荐件：发光翡翠星 ★ + 极简短标；
   - 跳过件：仅极淡小微标，不画大框干扰视线；
   - 顶部结论条：单行半透明磨砂「灵动岛」药丸，极低高度不遮血条。
2. **关商店 / 选完卡自动关闭**：
   - 监听 `ESC` 键（`GetAsyncKeyState(VK_ESCAPE)`）瞬间隐藏；
   - 轻量多锚点视觉监测（每 250ms 采样 4 个 44×44 小块，CPU 占用 <0.5%）：
     - 在商店内悬停/单次购买只会变动 1–2 个小块，星标稳定不闪烁；
     - 一旦关闭商店或选完三选一切回地图画面，≥75% 锚点连续 2 帧突变（MAD > 24），**约 0.45 秒自动收起**！
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import math
import queue
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageGrab

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
kernel32 = ctypes.windll.kernel32

WS_POPUP = 0x80000000
WS_EX_TOPMOST = 0x00000008
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_LAYERED = 0x00080000
WS_EX_NOACTIVATE = 0x08000000

SW_HIDE = 0
SW_SHOWNOACTIVATE = 4

HWND_TOPMOST = -1
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_NOACTIVATE = 0x0010

ULW_ALPHA = 0x00000002
AC_SRC_OVER = 0x00
AC_SRC_ALPHA = 0x01
DIB_RGB_COLORS = 0
BI_RGB = 0

PM_REMOVE = 0x0001
WM_DESTROY = 0x0002
VK_ESCAPE = 0x1B


class _POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class _SIZE(ctypes.Structure):
    _fields_ = [("cx", ctypes.c_long), ("cy", ctypes.c_long)]


class _BLENDFUNCTION(ctypes.Structure):
    _fields_ = [
        ("BlendOp", ctypes.c_byte),
        ("BlendFlags", ctypes.c_byte),
        ("SourceConstantAlpha", ctypes.c_byte),
        ("AlphaFormat", ctypes.c_byte),
    ]


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wt.DWORD),
        ("biWidth", wt.LONG),
        ("biHeight", wt.LONG),
        ("biPlanes", wt.WORD),
        ("biBitCount", wt.WORD),
        ("biCompression", wt.DWORD),
        ("biSizeImage", wt.DWORD),
        ("biXPelsPerMeter", wt.LONG),
        ("biYPelsPerMeter", wt.LONG),
        ("biClrUsed", wt.DWORD),
        ("biClrImportant", wt.DWORD),
    ]


class _BITMAPINFO(ctypes.Structure):
    _fields_ = [
        ("bmiHeader", _BITMAPINFOHEADER),
        ("bmiColors", wt.DWORD * 3),
    ]


WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)


class _WNDCLASSEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wt.UINT),
        ("style", wt.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wt.HINSTANCE),
        ("hIcon", wt.HICON),
        ("hCursor", wt.HICON),
        ("hbrBackground", wt.HBRUSH),
        ("lpszMenuName", wt.LPCWSTR),
        ("lpszClassName", wt.LPCWSTR),
        ("hIconSm", wt.HICON),
    ]


user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.DefWindowProcW.restype = ctypes.c_ssize_t
user32.CreateWindowExW.argtypes = [
    wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID,
]
user32.CreateWindowExW.restype = wt.HWND
user32.UpdateLayeredWindow.argtypes = [
    wt.HWND, wt.HDC, ctypes.POINTER(_POINT), ctypes.POINTER(_SIZE),
    wt.HDC, ctypes.POINTER(_POINT), wt.COLORREF,
    ctypes.POINTER(_BLENDFUNCTION), wt.DWORD,
]
user32.UpdateLayeredWindow.restype = wt.BOOL
gdi32.CreateDIBSection.argtypes = [
    wt.HDC, ctypes.POINTER(_BITMAPINFO), wt.UINT,
    ctypes.POINTER(ctypes.c_void_p), wt.HANDLE, wt.DWORD,
]
gdi32.CreateDIBSection.restype = wt.HBITMAP
gdi32.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]
gdi32.SelectObject.restype = wt.HGDIOBJ
gdi32.DeleteObject.argtypes = [wt.HGDIOBJ]
gdi32.DeleteDC.argtypes = [wt.HDC]
user32.GetDC.argtypes = [wt.HWND]
user32.GetDC.restype = wt.HDC
user32.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
gdi32.CreateCompatibleDC.argtypes = [wt.HDC]
gdi32.CreateCompatibleDC.restype = wt.HDC
kernel32.GetModuleHandleW.argtypes = [wt.LPCWSTR]
kernel32.GetModuleHandleW.restype = wt.HMODULE


# ------------------------------------------------------------------
# 极简发光星标 & 灵动岛胶囊绘制
# ------------------------------------------------------------------
from .paths import SEED_DATA_DIR, get_data_dir

_FONT_CACHE: Dict[Tuple[int, bool], ImageFont.FreeTypeFont] = {}
_TREE_ICON_CACHE: Dict[Tuple[str, int, int], Optional[Image.Image]] = {}
_ITEM_ICON_DIR = get_data_dir() / "portraits" / "items"
_SEED_ITEM_ICON_DIR = SEED_DATA_DIR / "portraits" / "items"


def _get_tree_icon(kind: str, item_id: str, w: int, h: int) -> Optional[Image.Image]:
    """从本地缓存快速读取装备缩略图（供核心装备合成树节点内嵌展示，缓存后耗时 <0.1ms）。"""
    ck = (f"{kind}__{item_id}", w, h)
    if ck in _TREE_ICON_CACHE:
        return _TREE_ICON_CACHE[ck]
    names = (
        f"{kind}__{item_id}.png",
        f"antique__{item_id}.png",
        f"material__{item_id}.png",
        f"extra_item__{item_id}.png",
    )
    candidates = [
        *(_ITEM_ICON_DIR / n for n in names),
        *(_SEED_ITEM_ICON_DIR / n for n in names),
    ]
    img_out: Optional[Image.Image] = None
    for p in candidates:
        if p.exists():
            try:
                im = Image.open(p).convert("RGBA").resize((w, h), Image.Resampling.LANCZOS)
                img_out = im
                break
            except Exception:
                pass
    _TREE_ICON_CACHE[ck] = img_out
    return img_out


def _draw_crafting_tree_panel(
    canvas: Image.Image,
    draw: ImageDraw.ImageDraw,
    width: int,
    height: int,
    tree_panel: Dict[str, Any],
    ui_scale: float,
) -> None:
    """在商店/选装备界面的右侧空白区（x: 83.4%..99.2%, y: 9.2%..79.5%）绘制核心古董多级合成树。"""
    trees = tree_panel.get("trees") or []
    if not trees or width < 1000:
        return

    s = ui_scale
    px0 = int(round(width * 0.834))
    px1 = width - max(8, int(round(width * 0.007)))
    pw = px1 - px0
    if pw < int(round(190 * s)):
        return
    py0 = int(round(height * 0.092))
    max_y1 = int(round(height * 0.795))

    pad_x = int(round(10 * s))
    pad_y = int(round(9 * s))
    strategy_line = str(tree_panel.get("strategy_line") or "").strip()
    header_h = int(round((66 if strategy_line else 46) * s))
    root_h = int(round(31 * s))
    l1_h = int(round(24 * s))
    l2_h = int(round(21 * s))
    gap_y = int(round(4 * s))
    tree_gap = int(round(8 * s))

    # 预计算每棵树的高度，自动裁剪在 max_y1 以内，绝不遮挡右下角「全部拿走/储藏处」
    visible_trees: List[Tuple[Dict[str, Any], int]] = []
    cur_h = pad_y + header_h + int(round(6 * s))
    for tr in trees:
        th = root_h
        for ch in tr.get("children") or []:
            th += gap_y + l1_h
            for sub in ch.get("children") or []:
                th += gap_y + l2_h
        extra = (tree_gap if visible_trees else 0) + th
        if py0 + cur_h + extra + pad_y <= max_y1:
            visible_trees.append((tr, th))
            cur_h += extra
        elif not visible_trees:
            # 即使屏幕较矮也至少保留第一棵核心树（收起第2层）
            t_trim = {**tr, "children": [{**ch, "children": []} for ch in (tr.get("children") or [])]}
            th2 = root_h + len(t_trim["children"]) * (gap_y + l1_h)
            visible_trees.append((t_trim, th2))
            cur_h += th2
            break

    if not visible_trees:
        return

    panel_h = min(max_y1 - py0, cur_h + pad_y)
    py1 = py0 + panel_h

    # 外影 + 半透明深色磨砂玻璃面板 + 细金描边
    draw.rounded_rectangle([px0 - 3, py0 - 3, px1 + 3, py1 + 3], radius=14, fill=(4, 6, 10, 190))
    draw.rounded_rectangle(
        [px0, py0, px1, py1],
        radius=12,
        fill=(12, 16, 24, 224),
        outline=(232, 194, 92, 185),
        width=max(2, int(round(1.8 * s))),
    )

    inner_x0 = px0 + pad_x
    inner_x1 = px1 - pad_x
    f_hdr = _get_font(int(round(14 * s)), bold=True)
    f_sub = _get_font(int(round(11 * s)), bold=False)
    f_root = _get_font(int(round(13 * s)), bold=True)
    f_node = _get_font(int(round(12 * s)), bold=True)
    f_l2 = _get_font(int(round(11 * s)), bold=False)
    f_tag = _get_font(int(round(10 * s)), bold=True)

    # 标题栏
    hdr_y = py0 + pad_y
    _draw_glowing_star(
        canvas,
        cx=inner_x0 + int(round(9 * s)),
        cy=hdr_y + int(round(10 * s)),
        radius=8.0 * s,
        fill_rgba=(255, 220, 74, 255),
        glow_rgba=(255, 192, 28, 220),
    )
    title_str = str(tree_panel.get("title") or "核心装备合成树")
    draw.text((inner_x0 + int(round(22 * s)), hdr_y + int(round(1 * s))), title_str, fill=(255, 240, 188, 255), font=f_hdr)

    # 局势 + 攻略 1 行推荐条（残命保命 / 65甲破甲 / 攻略主冲古董）
    if strategy_line:
        st_y = hdr_y + int(round(22 * s))
        st_h = int(round(19 * s))
        is_warn = (tree_panel.get("strategy_tone") == "warn")
        s_bg = (58, 16, 20, 232) if is_warn else (34, 28, 10, 224)
        s_bd = (255, 102, 102, 220) if is_warn else (242, 198, 78, 190)
        s_fg = (255, 218, 218, 255) if is_warn else (255, 236, 174, 255)
        draw.rounded_rectangle([inner_x0, st_y, inner_x1, st_y + st_h], radius=4, fill=s_bg, outline=s_bd, width=1)
        disp_st = strategy_line
        stb = draw.textbbox((0, 0), disp_st, font=f_tag)
        max_st_w = (inner_x1 - inner_x0) - int(round(10 * s))
        while len(disp_st) > 6 and (stb[2] - stb[0]) > max_st_w:
            disp_st = disp_st[:-1]
            stb = draw.textbbox((0, 0), disp_st + "…", font=f_tag)
        if disp_st != strategy_line:
            disp_st += "…"
        stb = draw.textbbox((0, 0), disp_st, font=f_tag)
        draw.text((inner_x0 + int(round(5 * s)), st_y + (st_h - (stb[3] - stb[1])) // 2 - stb[1]), disp_st, fill=s_fg, font=f_tag)
        leg_y = st_y + st_h + int(round(4 * s))
    else:
        leg_y = hdr_y + int(round(24 * s))

    # 图例：冲古董/本店 · 已有 · 缺件
    lx = inner_x0
    for dot_col, leg_txt in (
        ((255, 214, 74, 255), "冲古董/本店"),
        ((72, 232, 160, 255), "已有"),
        ((120, 134, 158, 220), "缺件"),
    ):
        r_dot = max(3, int(round(3.5 * s)))
        cy_d = leg_y + int(round(7 * s))
        draw.ellipse([lx, cy_d - r_dot, lx + r_dot * 2, cy_d + r_dot], fill=dot_col)
        draw.text((lx + r_dot * 2 + int(round(4 * s)), leg_y), leg_txt, fill=(198, 208, 224, 235), font=f_sub)
        tb = draw.textbbox((0, 0), leg_txt, font=f_sub)
        lx += r_dot * 2 + (tb[2] - tb[0]) + int(round(14 * s))

    div_y = py0 + pad_y + header_h - int(round(2 * s))
    draw.line([(inner_x0, div_y), (inner_x1, div_y)], fill=(232, 194, 92, 85), width=1)

    status_palette = {
        "shop_best": ((48, 32, 6, 245), (255, 222, 82, 255), (255, 248, 206, 255), "★ 本店", (255, 222, 82, 255)),
        "in_shop": ((22, 38, 24, 238), (112, 240, 162, 248), (226, 255, 238, 255), "★ 本店", (112, 240, 162, 255)),
        "owned": ((12, 36, 28, 228), (66, 204, 146, 215), (192, 246, 222, 255), "√ 已有", (76, 226, 162, 255)),
        "missing": ((22, 27, 38, 210), (74, 86, 110, 155), (168, 178, 196, 230), "", (134, 146, 168, 215)),
    }

    def _draw_node_box(
        x0: int,
        y0: int,
        x1: int,
        y1: int,
        kind: str,
        item_id: str,
        name: str,
        status: str,
        right_txt: str,
        font_main: ImageFont.ImageFont,
        is_root: bool = False,
        grade: str = "",
        category_zh: str = "",
        accent_gold: bool = False,
    ) -> None:
        bg, bd, fg, _, r_col = status_palette.get(status, status_palette["missing"])
        is_std = (category_zh == "常规")
        if is_root and status == "missing":
            if accent_gold:
                bg = (28, 24, 16, 232) if not is_std else (16, 28, 38, 232)
                bd = (242, 196, 78, 238) if not is_std else (106, 206, 255, 235)
                fg = (255, 244, 212, 255) if not is_std else (228, 246, 255, 255)
                r_col = (255, 216, 92, 255)
            else:
                bg = (24, 28, 40, 225)
                bd = (112, 132, 166, 185) if not is_std else (86, 152, 196, 185)
                fg = (228, 234, 246, 255)
                r_col = (172, 184, 206, 225)

        bw_line = max(2, int(round(2.0 * s))) if (status in ("shop_best", "in_shop") or accent_gold) else 1
        draw.rounded_rectangle([x0, y0, x1, y1], radius=int(round(6 * s)), fill=bg, outline=bd, width=bw_line)
        if is_root and (accent_gold or status in ("shop_best", "in_shop")):
            bar_col = (102, 208, 255, 255) if (is_std and status not in ("shop_best", "in_shop")) else (255, 216, 74, 255)
            draw.rounded_rectangle([x0, y0 + 2, x0 + max(3, int(round(3.5 * s))), y1 - 2], radius=2, fill=bar_col)

        nh = y1 - y0
        cur_x = x0 + int(round((8 if is_root else 6) * s))
        ico_h = max(14, int(round(nh * 0.68)))
        ico_w = int(round(ico_h * 1.36))
        ico = _get_tree_icon(kind, item_id, ico_w, ico_h)
        if ico is not None:
            iy = y0 + (nh - ico_h) // 2
            canvas.alpha_composite(ico, dest=(cur_x, iy))
            draw.rectangle([cur_x, iy, cur_x + ico_w, iy + ico_h], outline=bd, width=1)
            cur_x += ico_w + int(round(6 * s))

        # 根节点分类+等级小徽章（如「古董」金标 / 「常规」天蓝标）
        if is_root and (category_zh or grade):
            badge_txt = f"{category_zh}" if category_zh else grade
            g_col = (106, 208, 255, 255) if is_std else (255, 212, 74, 255)
            gtb = draw.textbbox((0, 0), badge_txt, font=f_tag)
            gw = (gtb[2] - gtb[0]) + int(round(8 * s))
            gh = (gtb[3] - gtb[1]) + int(round(4 * s))
            gy = y0 + (nh - gh) // 2
            draw.rounded_rectangle([cur_x, gy, cur_x + gw, gy + gh], radius=3, fill=(14, 18, 26, 232), outline=g_col, width=1)
            draw.text((cur_x + int(round(4 * s)) - gtb[0], gy + int(round(2 * s)) - gtb[1]), badge_txt, fill=g_col, font=f_tag)
            cur_x += gw + int(round(5 * s))

        # 右侧状态/价格标签
        right_w = 0
        if right_txt:
            rtb = draw.textbbox((0, 0), right_txt, font=f_tag)
            rw, rh = rtb[2] - rtb[0], rtb[3] - rtb[1]
            right_w = rw + int(round(10 * s))
            rx = x1 - rw - int(round(6 * s))
            ry = y0 + (nh - rh) // 2 - rtb[1]
            draw.text((rx, ry), right_txt, fill=r_col, font=f_tag)

        # 名称文本（超宽自动截断加省略号）
        max_name_w = max(24, (x1 - right_w - int(round(4 * s))) - cur_x)
        disp = name
        ntb = draw.textbbox((0, 0), disp, font=font_main)
        while len(disp) > 2 and (ntb[2] - ntb[0]) > max_name_w:
            disp = disp[:-1]
            ntb = draw.textbbox((0, 0), disp + "…", font=font_main)
        if disp != name:
            disp += "…"
        ntb = draw.textbbox((0, 0), disp, font=font_main)
        ny = y0 + (nh - (ntb[3] - ntb[1])) // 2 - ntb[1]
        draw.text((cur_x, ny), disp, fill=fg, font=font_main)

    # 逐棵绘制核心古董树 + 发光金色追溯枝干
    y = div_y + int(round(8 * s))
    indent = int(round(20 * s))
    trunk_off = int(round(10 * s))
    line_w_norm = max(1, int(round(1.5 * s)))
    line_w_gold = max(2, int(round(2.5 * s)))
    col_branch_norm = (92, 108, 138, 175)
    col_branch_gold = (255, 214, 78, 250)

    for tr, _ in visible_trees:
        root_y0 = y
        root_y1 = y + root_h
        r_status = tr.get("status", "missing")
        is_antique_tree = (tr.get("category") != "standard")
        has_hit = bool(tr.get("has_shop_hit"))
        strat_tag = str(tr.get("strategy_tag") or "")
        if r_status in ("shop_best", "in_shop"):
            r_tag = "★ 本店成品"
        elif tr.get("shop_hit_count", 0) > 0:
            r_tag = (f"{strat_tag}·含{tr['shop_hit_count']}件" if strat_tag else f"含{tr['shop_hit_count']}本店件")
        elif strat_tag:
            r_tag = strat_tag
        elif tr.get("owned_l1", 0) > 0:
            r_tag = f"已有{tr['owned_l1']}/{tr['total_l1']}"
        else:
            r_tag = f"{tr.get('cost', 0)}金" if tr.get("cost") else ""

        _draw_node_box(
            inner_x0, root_y0, inner_x1, root_y1,
            kind=tr.get("kind", "antique"), item_id=tr["id"], name=tr["name_zh"],
            status=r_status, right_txt=r_tag, font_main=f_root,
            is_root=True, grade=tr.get("grade", "A"),
            category_zh=tr.get("category_zh", "古董"), accent_gold=has_hit,
        )
        y = root_y1

        l1_list = tr.get("children") or []
        if l1_list:
            trunk1_x = inner_x0 + trunk_off
            l1_x0 = inner_x0 + indent
            l1_centers: List[Tuple[int, bool]] = []
            # 先算一遍绘制，顺手记录中心点画枝干
            y_cursor = y
            l1_layouts: List[Tuple[Dict[str, Any], int, int, List[Tuple[Dict[str, Any], int, int]]]] = []
            for ch in l1_list:
                cy0 = y_cursor + gap_y
                cy1 = cy0 + l1_h
                y_cursor = cy1
                l2_layouts = []
                for sub in ch.get("children") or []:
                    sy0 = y_cursor + gap_y
                    sy1 = sy0 + l2_h
                    y_cursor = sy1
                    l2_layouts.append((sub, sy0, sy1))
                l1_layouts.append((ch, cy0, cy1, l2_layouts))
                l1_centers.append(((cy0 + cy1) // 2, bool(ch.get("has_shop_hit"))))

            # 先画主干暗线，再叠加金色高亮追溯路径
            last_c1 = l1_centers[-1][0]
            draw.line([(trunk1_x, root_y1), (trunk1_x, last_c1)], fill=col_branch_norm, width=line_w_norm)
            for c1_y, _ in l1_centers:
                draw.line([(trunk1_x, c1_y), (l1_x0, c1_y)], fill=col_branch_norm, width=line_w_norm)
            gold_c1s = [c1_y for c1_y, is_g in l1_centers if is_g]
            if gold_c1s:
                draw.line([(trunk1_x, root_y1), (trunk1_x, max(gold_c1s))], fill=col_branch_gold, width=line_w_gold)
                for c1_y in gold_c1s:
                    draw.line([(trunk1_x, c1_y), (l1_x0, c1_y)], fill=col_branch_gold, width=line_w_gold)

            # 绘制 L1 与 L2 节点（古董树里的本店散件用「★ 冲古董」金标醒目强调！）
            for ch, cy0, cy1, l2_layouts in l1_layouts:
                st1 = ch.get("status", "missing")
                cnt1 = int(ch.get("count", 1))
                nm1 = f"{ch['name_zh']} ×{cnt1}" if cnt1 > 1 else ch["name_zh"]
                if st1 == "shop_best":
                    rt1 = "★ 冲古董" if is_antique_tree else "★ 必买"
                elif st1 == "in_shop":
                    rt1 = "★ 冲古董" if is_antique_tree else "★ 本店"
                elif st1 == "owned":
                    rt1 = "√ 已有"
                else:
                    rt1 = f"{ch.get('cost', 0)}金" if ch.get("cost") else ""
                _draw_node_box(
                    l1_x0, cy0, inner_x1, cy1,
                    kind=ch.get("kind", "material"), item_id=ch["id"], name=nm1,
                    status="shop_best" if (is_antique_tree and st1 in ("shop_best", "in_shop")) else st1,
                    right_txt=rt1, font_main=f_node,
                    accent_gold=bool(ch.get("has_shop_hit")),
                )

                if l2_layouts:
                    trunk2_x = l1_x0 + trunk_off
                    l2_x0 = l1_x0 + indent
                    l2_centers = [((sy0 + sy1) // 2, bool(sub.get("has_shop_hit"))) for sub, sy0, sy1 in l2_layouts]
                    draw.line([(trunk2_x, cy1), (trunk2_x, l2_centers[-1][0])], fill=col_branch_norm, width=line_w_norm)
                    for c2_y, _ in l2_centers:
                        draw.line([(trunk2_x, c2_y), (l2_x0, c2_y)], fill=col_branch_norm, width=line_w_norm)
                    gold_c2s = [c2_y for c2_y, is_g in l2_centers if is_g]
                    if gold_c2s:
                        draw.line([(trunk2_x, cy1), (trunk2_x, max(gold_c2s))], fill=col_branch_gold, width=line_w_gold)
                        for c2_y in gold_c2s:
                            draw.line([(trunk2_x, c2_y), (l2_x0, c2_y)], fill=col_branch_gold, width=line_w_gold)

                    for sub, sy0, sy1 in l2_layouts:
                        st2 = sub.get("status", "missing")
                        cnt2 = int(sub.get("count", 1))
                        nm2 = f"{sub['name_zh']} ×{cnt2}" if cnt2 > 1 else sub["name_zh"]
                        if st2 == "shop_best":
                            rt2 = "★ 冲古董" if is_antique_tree else "★ 必买"
                        elif st2 == "in_shop":
                            rt2 = "★ 冲古董" if is_antique_tree else "★ 本店"
                        elif st2 == "owned":
                            rt2 = "√ 已有"
                        else:
                            rt2 = f"{sub.get('cost', 0)}金" if sub.get("cost") else ""
                        _draw_node_box(
                            l2_x0, sy0, inner_x1, sy1,
                            kind=sub.get("kind", "material"), item_id=sub["id"], name=nm2,
                            status="shop_best" if (is_antique_tree and st2 in ("shop_best", "in_shop")) else st2,
                            right_txt=rt2, font_main=f_l2,
                        )
            y = y_cursor

        y += tree_gap


def _get_font(size: int, bold: bool = True) -> ImageFont.ImageFont:
    key = (size, bold)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    paths = (
        [r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf"]
        if bold
        else [r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf"]
    )
    for p in paths:
        if Path(p).exists():
            try:
                f = ImageFont.truetype(p, size)
                _FONT_CACHE[key] = f
                return f
            except Exception:
                pass
    return ImageFont.load_default()


def _star_points(cx: float, cy: float, r_outer: float, r_inner: float, n: int = 5) -> List[Tuple[float, float]]:
    pts: List[Tuple[float, float]] = []
    start = -math.pi / 2.0
    step = math.pi / float(n)
    for i in range(n * 2):
        r = r_outer if (i % 2 == 0) else r_inner
        ang = start + i * step
        pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    return pts


def _draw_glowing_star(
    base_img: Image.Image,
    cx: float,
    cy: float,
    radius: float,
    fill_rgba: Tuple[int, int, int, int],
    glow_rgba: Tuple[int, int, int, int],
    outline_rgba: Tuple[int, int, int, int] = (255, 255, 240, 255),
) -> None:
    """绘制高对比度发光 5 角星（带深黑描边底环 + 强外发光，在亮暗复杂游戏画面上均一眼可见）。"""
    pad = int(radius * 2.4) + 12
    size = pad * 2
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    # 强外发光层
    d.polygon(_star_points(pad, pad, radius * 1.32, radius * 0.62), fill=glow_rgba)
    layer = layer.filter(ImageFilter.GaussianBlur(radius=max(5.0, radius * 0.42)))

    # 2x 超采样清晰星体 + 高对比黑边托底
    s2 = size * 2
    sharp = Image.new("RGBA", (s2, s2), (0, 0, 0, 0))
    d2 = ImageDraw.Draw(sharp)
    # 深黑高对比底层圆环，确保在浅色粒子/雪地/技能光效上也绝对醒目
    r_bg = radius * 1.18 * 2.0
    d2.ellipse([pad * 2 - r_bg, pad * 2 - r_bg, pad * 2 + r_bg, pad * 2 + r_bg], fill=(10, 12, 18, 225), outline=fill_rgba, width=5)

    pts2 = _star_points(pad * 2, pad * 2, radius * 2.0, radius * 0.86)
    d2.polygon(pts2, fill=fill_rgba)
    d2.line(pts2 + [pts2[0]], fill=outline_rgba, width=5, joint="curve")
    d2.polygon(_star_points(pad * 2, pad * 2, radius * 0.72, radius * 0.34), fill=(255, 255, 248, 210))
    sharp = sharp.resize((size, size), Image.Resampling.LANCZOS)

    layer = Image.alpha_composite(layer, sharp)
    base_img.alpha_composite(layer, dest=(int(round(cx - pad)), int(round(cy - pad))))


def _draw_corner_brackets(
    draw: ImageDraw.ImageDraw,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    color: Tuple[int, int, int, int],
    arm: int = 18,
    width: int = 4,
) -> None:
    """高对比电竞四角 L 形瞄准角标。"""
    arm = max(10, min(arm, (x1 - x0) // 3, (y1 - y0) // 3))
    draw.line([(x0, y0 + arm), (x0, y0), (x0 + arm, y0)], fill=color, width=width)
    draw.line([(x1 - arm, y0), (x1, y0), (x1, y0 + arm)], fill=color, width=width)
    draw.line([(x0, y1 - arm), (x0, y1), (x0 + arm, y1)], fill=color, width=width)
    draw.line([(x1 - arm, y1), (x1, y1), (x1, y1 - arm)], fill=color, width=width)


def _draw_beacon_pill(
    draw: ImageDraw.ImageDraw,
    center_x: int,
    bottom_y: int,
    text: str,
    bg_rgba: Tuple[int, int, int, int],
    border_rgba: Tuple[int, int, int, int],
    text_rgba: Tuple[int, int, int, int],
    font_size: int = 18,
    pointer_down: bool = True,
    max_w: int = 1920,
    max_h: int = 1080,
) -> Tuple[int, int, int, int]:
    """绘制高对比度浮标胶囊（可选向下指向三角形箭头，一眼锁定目标装备/卡片）。"""
    font = _get_font(font_size, bold=True)
    tb = draw.textbbox((0, 0), text, font=font)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    pad_x, pad_y = int(font_size * 0.75), int(font_size * 0.36)
    bw, bh = tw + pad_x * 2, th + pad_y * 2 + 2
    arrow_h = 9 if pointer_down else 0

    x0 = max(8, min(max_w - bw - 8, center_x - bw // 2))
    y0 = max(8, min(max_h - bh - arrow_h - 8, bottom_y - bh - arrow_h))
    x1, y1 = x0 + bw, y0 + bh

    # 黑色高对比外影边
    draw.rounded_rectangle([x0 - 2, y0 - 2, x1 + 2, y1 + 2], radius=bh // 2 + 2, fill=(4, 6, 10, 215))
    draw.rounded_rectangle([x0, y0, x1, y1], radius=bh // 2, fill=bg_rgba, outline=border_rgba, width=3)
    draw.text((x0 + pad_x - tb[0], y0 + pad_y - tb[1]), text, fill=text_rgba, font=font)

    if pointer_down and (y1 + arrow_h) < max_h - 4:
        ax = max(x0 + 16, min(x1 - 16, center_x))
        tri = [(ax - 8, y1 - 1), (ax + 8, y1 - 1), (ax, y1 + arrow_h)]
        draw.polygon(tri, fill=border_rgba)
    return x0, y0, x1, y1


def render_hud_canvas(
    width: int,
    height: int,
    markers: List[Dict[str, Any]],
    banner: Optional[Dict[str, Any]] = None,
    tree_panel: Optional[Dict[str, Any]] = None,
) -> Image.Image:
    """渲染高对比度、自适应 1080p/2K/4K 尺寸的 32-bit RGBA 星标覆盖画布。"""
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    glow_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow_layer)

    # 2K / 4K 高分屏自动放大星标与字体，保证任何分辨率下都一眼醒目
    ui_scale = max(1.0, min(2.0, float(height) / 1080.0))

    styles = {
        "star_gold": {
            "star": True,
            "star_r": 26.0 * ui_scale,
            "star_fill": (255, 220, 72, 255),
            "star_glow": (255, 192, 24, 245),
            "frame_border": (255, 222, 84, 255),
            "frame_glow": (255, 190, 28, 190),
            "frame_fill": (255, 212, 68, 36),
            "frame_w": int(round(4 * ui_scale)),
            "pill_bg": (28, 19, 4, 246),
            "pill_border": (255, 222, 84, 255),
            "pill_text": (255, 248, 208, 255),
            "font_size": int(round(19 * ui_scale)),
            "pointer": True,
        },
        "star_green": {
            "star": True,
            "star_r": 21.0 * ui_scale,
            "star_fill": (72, 248, 174, 255),
            "star_glow": (36, 226, 148, 230),
            "frame_border": (68, 242, 168, 248),
            "frame_glow": (36, 216, 142, 155),
            "frame_fill": (52, 220, 152, 26),
            "frame_w": int(round(3 * ui_scale)),
            "pill_bg": (8, 32, 22, 242),
            "pill_border": (72, 242, 170, 255),
            "pill_text": (218, 255, 238, 255),
            "font_size": int(round(16 * ui_scale)),
            "pointer": True,
        },
        "info_blue": {
            "star": False,
            "star_r": 0.0,
            "frame_border": (108, 192, 255, 215),
            "frame_glow": (70, 156, 255, 95),
            "frame_fill": (77, 166, 255, 14),
            "frame_w": int(round(2 * ui_scale)),
            "pill_bg": (12, 22, 38, 228),
            "pill_border": (108, 192, 255, 235),
            "pill_text": (214, 236, 255, 255),
            "font_size": int(round(14 * ui_scale)),
            "pointer": False,
        },
        "warn_red": {
            "star": False,
            "star_r": 0.0,
            "frame_border": (255, 92, 92, 248),
            "frame_glow": (245, 64, 64, 170),
            "frame_fill": (245, 68, 68, 34),
            "frame_w": int(round(3 * ui_scale)),
            "pill_bg": (52, 10, 14, 244),
            "pill_border": (255, 98, 98, 255),
            "pill_text": (255, 222, 222, 255),
            "font_size": int(round(16 * ui_scale)),
            "pointer": True,
        },
        "muted_skip": {
            "star": False,
            "star_r": 0.0,
            "frame_border": (110, 120, 140, 145),
            "frame_glow": (0, 0, 0, 0),
            # 轻微压暗跳过件，让标星推荐件产生强烈视觉反差！
            "frame_fill": (6, 8, 14, 108),
            "frame_w": 1,
            "pill_bg": (16, 19, 28, 205),
            "pill_border": (110, 122, 146, 150),
            "pill_text": (172, 184, 202, 225),
            "font_size": int(round(13 * ui_scale)),
            "pointer": False,
        },
    }

    # Pass 1：强发光外光环底（商店紧凑小图标使用贴边薄光环，防止溢到邻近卡片）
    for mk in markers:
        box = mk.get("box")
        if not box or len(box) != 4:
            continue
        st = styles.get(mk.get("style", "info_blue"), styles["info_blue"])
        if st["frame_glow"][3] <= 0:
            continue
        x, y, w, h = [int(v) for v in box]
        is_compact = (mk.get("layout") == "shop_icon") or (w < int(130 * ui_scale) and h < int(100 * ui_scale))
        pad = int(round((4 if st["star"] else 2) * ui_scale)) if is_compact else int(round((10 if st["star"] else 6) * ui_scale))
        x0, y0 = max(3, x - pad), max(3, y - pad)
        x1, y1 = min(width - 3, x + w + pad), min(height - 3, y + h + pad)
        gw = int(round((7 if is_compact else 11) * ui_scale))
        gdraw.rounded_rectangle([x0, y0, x1, y1], radius=8 if is_compact else 14, outline=st["frame_glow"], width=gw)

    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=6.5 * ui_scale))
    canvas = Image.alpha_composite(canvas, glow_layer)
    draw = ImageDraw.Draw(canvas)

    # Pass 2：高对比双层边框 + 精准防遮挡浮标 + 发光五星
    for mk in markers:
        box = mk.get("box")
        if not box or len(box) != 4:
            continue
        style_key = mk.get("style", "info_blue")
        st = styles.get(style_key, styles["info_blue"])
        x, y, w, h = [int(v) for v in box]
        layout = mk.get("layout") or ("shop_icon" if (w < int(130 * ui_scale) and h < int(100 * ui_scale)) else "card")
        is_compact = (layout == "shop_icon")
        pad = int(round((4 if st["star"] else 2) * ui_scale)) if is_compact else int(round((10 if st["star"] else 6) * ui_scale))
        x0, y0 = max(4, x - pad), max(4, y - pad)
        x1, y1 = min(width - 4, x + w + pad), min(height - 4, y + h + pad)
        rad = 7 if is_compact else 12
        fw = max(2, int(round((3 if st["star"] else 2) * ui_scale))) if is_compact else st["frame_w"]
        if style_key == "muted_skip":
            fw = 1

        # 深黑外托边，防止边框融进浅色游戏 UI
        if fw >= 2 and style_key != "muted_skip":
            draw.rounded_rectangle([x0 - 2, y0 - 2, x1 + 2, y1 + 2], radius=rad + 2, outline=(6, 8, 12, 220), width=fw + 2)

        # 大卡片模式（三选一纪念品/技能强化）调轻内部填充透明度，确保玩家能清楚看清卡面说明文字
        fill_rgba = st["frame_fill"]
        if not is_compact and fill_rgba[3] > 28:
            fill_rgba = (fill_rgba[0], fill_rgba[1], fill_rgba[2], 32 if style_key == "muted_skip" else 18)

        draw.rounded_rectangle(
            [x0, y0, x1, y1],
            radius=rad,
            fill=fill_rgba,
            outline=st["frame_border"],
            width=fw,
        )

        # 好装备四边加粗高亮 L 角标增强锁定感
        if st["star"]:
            _draw_corner_brackets(
                draw,
                x0 - (2 if is_compact else 4),
                y0 - (2 if is_compact else 4),
                x1 + (2 if is_compact else 4),
                y1 + (2 if is_compact else 4),
                (255, 255, 240, 250),
                arm=int(round((11 if is_compact else 18) * ui_scale)),
                width=int(round((3 if is_compact else 4) * ui_scale)),
            )

        label = str(mk.get("label") or "")
        if label:
            if is_compact:
                # 商店紧凑图标模式：短徽章紧贴在图标下缘（不往上飘遮住上一张卡片的价格/标题！）
                # 跳过件仅压暗图标本身，保留极小灰标，让金星/绿星推荐件产生强烈视觉反差
                fs = int(round((13 if st["star"] else 11) * ui_scale))
                cx_box = (x0 + x1) // 2
                pill_bottom = min(height - 6, y1 + int(round(14 * ui_scale)))
                _draw_beacon_pill(
                    draw,
                    center_x=cx_box,
                    bottom_y=pill_bottom,
                    text=label,
                    bg_rgba=st["pill_bg"],
                    border_rgba=st["pill_border"],
                    text_rgba=st["pill_text"],
                    font_size=fs,
                    pointer_down=False,
                    max_w=width,
                    max_h=height,
                )
            elif layout == "reroll_btn":
                # 刷新按钮位于商店最底部中央：把结论胶囊贴在按钮右侧，避免遮挡上方卡片与按钮文字
                fs = int(round(15 * ui_scale))
                f_tmp = _get_font(fs, bold=True)
                tb_tmp = draw.textbbox((0, 0), label, font=f_tmp)
                est_w = (tb_tmp[2] - tb_tmp[0]) + int(fs * 1.5)
                est_h = (tb_tmp[3] - tb_tmp[1]) + int(fs * 0.72) + 2
                _draw_beacon_pill(
                    draw,
                    center_x=min(width - est_w // 2 - 12, x1 + est_w // 2 + int(round(10 * ui_scale))),
                    bottom_y=(y0 + y1) // 2 + est_h // 2,
                    text=label,
                    bg_rgba=st["pill_bg"],
                    border_rgba=st["pill_border"],
                    text_rgba=st["pill_text"],
                    font_size=fs,
                    pointer_down=False,
                    max_w=width,
                    max_h=height,
                )
            else:
                # 三选一大卡/小队头像模式：清晰浮标胶囊 + 向下指向箭头
                cx_box = (x0 + x1) // 2
                top_space = y0 > int(54 * ui_scale)
                _draw_beacon_pill(
                    draw,
                    center_x=cx_box,
                    bottom_y=y0 - 6 if top_space else y1 + int(42 * ui_scale),
                    text=label,
                    bg_rgba=st["pill_bg"],
                    border_rgba=st["pill_border"],
                    text_rgba=st["pill_text"],
                    font_size=st["font_size"],
                    pointer_down=st["pointer"] and top_space,
                    max_w=width,
                    max_h=height,
                )

        if st["star"]:
            star_r = (14.5 if style_key == "star_gold" else 12.0) * ui_scale if is_compact else (21.0 if style_key == "star_gold" else 17.5) * ui_scale
            _draw_glowing_star(
                canvas,
                cx=x0 + (1 if is_compact else 2),
                cy=y0 + (1 if is_compact else 2),
                radius=star_r,
                fill_rgba=st["star_fill"],
                glow_rgba=st["star_glow"],
            )

    # Pass 3：顶部高对比单行灵动岛浮条
    if banner and banner.get("title"):
        tone = banner.get("tone", "gold")
        b_colors = {
            "good": ((10, 36, 26, 242), (72, 242, 170, 255), (222, 255, 242, 255)),
            "gold": ((30, 21, 5, 244), (255, 220, 82, 255), (255, 248, 210, 255)),
            "mid": ((32, 22, 6, 244), (255, 206, 78, 255), (255, 244, 202, 255)),
            "warn": ((54, 12, 16, 246), (255, 96, 96, 255), (255, 224, 224, 255)),
        }.get(tone, ((18, 22, 34, 240), (242, 198, 86, 248), (252, 246, 228, 255)))

        title_txt = str(banner["title"])
        f_title = _get_font(int(round(18 * ui_scale)), bold=True)
        tb = draw.textbbox((0, 0), title_txt, font=f_title)
        tw, th = tb[2] - tb[0], tb[3] - tb[1]
        bw = min(width - 40, tw + int(round(68 * ui_scale)))
        bh = th + int(round(20 * ui_scale))
        bx0 = (width - bw) // 2
        by0 = max(14, int(height * 0.055))

        draw.rounded_rectangle([bx0 - 3, by0 - 3, bx0 + bw + 3, by0 + bh + 3], radius=bh // 2 + 3, fill=(4, 6, 10, 210))
        draw.rounded_rectangle([bx0, by0, bx0 + bw, by0 + bh], radius=bh // 2, fill=b_colors[0], outline=b_colors[1], width=3)
        draw.text((bx0 + int(round(46 * ui_scale)), by0 + (bh - th) // 2 - tb[1]), title_txt, fill=b_colors[2], font=f_title)
        _draw_glowing_star(
            canvas,
            cx=bx0 + int(round(24 * ui_scale)),
            cy=by0 + bh / 2.0,
            radius=12.0 * ui_scale,
            fill_rgba=(255, 220, 74, 255),
            glow_rgba=(255, 192, 28, 230),
        )

    # Pass 4：右侧空白区核心装备多级合成树（选装备 / 商店时清晰展示每件装备在核心古董树里的位置）
    if tree_panel and tree_panel.get("trees"):
        _draw_crafting_tree_panel(canvas, draw, width, height, tree_panel, ui_scale)

    return canvas


def build_hud_payload_from_scan(scan: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """将 recognize() + choice_eval / shop_eval 结果转换为极简原位星标清单、核心装备合成树与自动关闭锚点。"""
    markers: List[Dict[str, Any]] = []
    anchor_boxes: List[List[int]] = []
    banner: Optional[Dict[str, Any]] = None
    tree_panel: Optional[Dict[str, Any]] = None
    watch_close = False

    # 1) 商店货架原位极简星标（铁律：不要的装备绝不标记！只标「立刻买」金星 + 「极品差钱可钉住」蓝标）
    shop_eval = scan.get("shop_eval")
    shop_raw = scan.get("shop_items") or []
    if shop_eval and shop_raw:
        watch_close = True
        raw_by_slot = {it.get("slot_label"): it for it in shop_raw}
        cur_gold = int(shop_eval.get("current_gold") or 0)
        strict_bb = int(shop_eval.get("strict_buyback") or 0)
        rec_buy_names = set(shop_eval.get("recommended_buy_names") or [])

        for idx, ev_item in enumerate(shop_eval.get("items") or []):
            raw_it = raw_by_slot.get(ev_item.get("slot_label")) or (shop_raw[idx] if idx < len(shop_raw) else None)
            if not raw_it or not raw_it.get("box"):
                continue
            anchor_boxes.append(raw_it["box"])
            # 已拥有装备不打任何标记
            if ev_item.get("already_owned") or ev_item.get("action_code") == "already_owned":
                continue

            code = ev_item.get("action_code", "skip")
            sc_val = float(ev_item.get("score", 0.0))
            price_v = int(ev_item.get("price") or 0)
            targets = ev_item.get("craft_targets") or []
            t_str = f"→{targets[0]['name_zh'][:4]}" if targets else ""
            is_aq = bool(ev_item.get("is_antique_rush")) or ev_item.get("kind") == "antique"
            item_badge = str(ev_item.get("item_badge") or "")
            kind_it = str(ev_item.get("kind") or "")
            in_rec_buys = ev_item.get("name_zh") in rec_buy_names

            # 绝对洁癖：只标真正要买的（must_buy / 推荐买清单）或顶级核心差钱可钉住（score>=78），其余一律不标！
            if code == "must_buy" or (code == "good_buy" and in_rec_buys and sc_val >= 72.0):
                if kind_it == "souvenir":
                    label = "★ 买·特惠饰品"
                elif kind_it == "augment":
                    clean_b = item_badge.replace("★ ", "").strip()
                    label = f"★ 买·{clean_b[:6]}" if clean_b else "★ 买·核心强化"
                elif is_aq:
                    label = f"★ 买·古董{t_str}" if t_str else "★ 买·古董"
                elif targets:
                    label = f"★ 买·合{t_str}"
                else:
                    label = f"★ 买·{ev_item.get('name_zh', '')[:4]}"
                style = "star_gold" if (code == "must_buy" and not is_aq) else "star_green"
                markers.append({"box": raw_it["box"], "style": style, "label": label, "layout": "shop_icon"})
            elif code == "cant_afford" and sc_val >= 78.0 and not is_aq:
                diff_g = max(1, price_v - cur_gold)
                markers.append({"box": raw_it["box"], "style": "info_blue", "label": f"📌 钉住(差{diff_g})", "layout": "shop_icon"})
            # 其他所有不买的装备（skip / optional / 破买命线 / 普通差钱 / 低分古董）彻底不标！

        vd = shop_eval.get("reroll_decision") or {}
        reroll_box = (scan.get("shop_signals") or {}).get("reroll_box")
        if reroll_box:
            anchor_boxes.append(reroll_box)
            dec = vd.get("decision", "")
            # 刷新按钮也只在「应该刷」时提示，不该刷时不贴灰框！
            if dec in ("reroll_free", "buy_then_free_reroll"):
                markers.append({"box": reroll_box, "style": "star_green", "label": "★ 免费刷", "layout": "reroll_btn"})
            elif dec == "reroll_yes":
                markers.append({"box": reroll_box, "style": "star_gold", "label": "★ 建议刷", "layout": "reroll_btn"})

        dec = vd.get("decision", "")
        buy_short = "、".join((shop_eval.get("recommended_buy_names") or [])[:2])
        if dec in ("buy_first", "buy_then_free_reroll") and buy_short:
            tail = " → 再免费刷" if dec == "buy_then_free_reroll" else " ｜ 不刷新"
            b_title = f"[🛒 商店 · {cur_gold}金] 立刻买：{buy_short}{tail}"
        elif dec == "reroll_free":
            b_title = f"[🛒 商店 · {cur_gold}金] 无必买件 → 立刻免费刷"
        elif dec == "reroll_yes":
            b_title = f"[🛒 商店 · {cur_gold}金] 无必买件 → 可花 {shop_eval['reroll_cost']} 金刷 1 次"
        elif dec == "hold_buyback":
            b_title = f"[🛒 商店 · {cur_gold}金] 留 {strict_bb} 金买命 · 本轮不买不刷"
        else:
            b_title = f"[🛒 商店 · {cur_gold}金] 本轮无必买 · 存钱不刷"

        sit = shop_eval.get("situation") or {}
        sit_prefix = "⚠残命 " if sit.get("tone") == "warn" else ""
        banner = {"tone": "warn" if sit.get("tone") == "warn" else vd.get("tone", "gold"), "title": f"{sit_prefix}{b_title}"}

        ctrees = shop_eval.get("crafting_trees") or []
        if ctrees:
            hero_nm = shop_eval.get("my_hero_name") or ""
            route_short = (shop_eval.get("active_route_zh") or "").split("/")[0].strip()
            tree_panel = {
                "title": f"固定核心出装 · {hero_nm}" + (f"({route_short})" if route_short else ""),
                "strategy_line": shop_eval.get("tree_strategy_line") or "",
                "strategy_tone": sit.get("tone", "good"),
                "trees": ctrees,
            }

    # 2) 三选一卡片原位极简星标（铁律：只标首选「★ 选它」，仅分差<=6且A级以上才给极简备选，不选的卡绝不贴灰框！）
    elif scan.get("choice_eval") and (scan.get("pick_cards") or []):
        watch_close = True
        ch_eval = scan["choice_eval"]
        raw_cards = scan["pick_cards"]
        scene_t = str(scan.get("scene_type") or "")
        if scene_t == "souvenir_pick" or any(c.get("kind") in ("souvenir", "souvenir_augment", "souvenir_upgrade_pack") for c in raw_cards):
            mode_badge = "[🎖 选纪念品] "
        else:
            mode_badge = "[⚡ 选强化] "

        choices_list = ch_eval.get("choices") or []
        best_score = max((float(c.get("score", 0.0)) for c in choices_list), default=0.0)
        for idx, ch in enumerate(choices_list):
            raw_c = raw_cards[idx] if idx < len(raw_cards) else None
            if not raw_c or not raw_c.get("box"):
                continue
            anchor_boxes.append(raw_c["box"])
            grade = ch.get("grade", "B")
            sc = int(round(ch.get("score", 50)))
            if ch.get("is_best"):
                markers.append({"box": raw_c["box"], "style": "star_gold", "label": f"★ 选它 · {grade}({sc})", "layout": "card"})
            elif grade in ("S", "A") and (best_score - float(ch.get("score", 0.0))) <= 6.0:
                markers.append({"box": raw_c["box"], "style": "star_green", "label": f"备选 · {grade}({sc})", "layout": "card"})
            # 其余不选的卡彻底不标！

        conv = ch_eval.get("convergence") or {}
        sit = ch_eval.get("situation") or {}
        stage_tag = f"({conv.get('stage_zh', '')}) " if conv.get("stage_zh") else ""
        sit_tag = f" · {sit['status_tag']}" if sit.get("tone") in ("warn", "mid") else ""
        banner = {
            "tone": "warn" if sit.get("tone") == "warn" else "gold",
            "title": f"{mode_badge}{stage_tag}直接选：{ch_eval.get('recommended_slot', '')} · {ch_eval.get('recommended_name', '')}{sit_tag}",
        }
        ctrees = ch_eval.get("crafting_trees") or []
        if ctrees:
            hero_nm = ch_eval.get("my_hero_name") or ""
            tree_panel = {
                "title": f"固定核心出装 · {hero_nm}",
                "strategy_line": ch_eval.get("tree_strategy_line") or "",
                "strategy_tone": sit.get("tone", "good"),
                "trees": ctrees,
            }

    # 3) 小队英雄原位标识
    elif scan.get("squad"):
        for h in scan["squad"]:
            if not h.get("box"):
                continue
            markers.append({"box": h["box"], "style": "star_green", "label": h["name_zh"], "layout": "shop_icon"})
        banner = {
            "tone": "good",
            "title": f"已识 {len(scan['squad'])} 名小队英雄（按 [ 看开局加点）",
        }

    if not markers and not banner:
        return None
    return {
        "markers": markers,
        "banner": banner,
        "tree_panel": tree_panel,
        "anchor_boxes": anchor_boxes[:5],
        "watch_close": watch_close,
    }


# ------------------------------------------------------------------
# 视觉锚点辅助（关商店 / 选完卡自动检测）
# ------------------------------------------------------------------
def _sample_patch(cx: int, cy: int, half: int = 20) -> Optional[np.ndarray]:
    """极快抓取屏幕上一个 40x40 小块并缩到 12x12 RGB（耗时 < 4ms）。"""
    try:
        x0, y0 = max(0, cx - half), max(0, cy - half)
        img = ImageGrab.grab(bbox=(x0, y0, x0 + half * 2, y0 + half * 2), all_screens=True)
        arr = np.array(img.convert("RGB").resize((12, 12), Image.Resampling.BILINEAR), dtype=np.float32)
        return arr
    except Exception:
        return None


def _compute_anchors(origin_x: int, origin_y: int, boxes: List[List[int]]) -> List[Tuple[int, int]]:
    """根据识别框生成互不重叠的屏幕监测锚点（优先取卡片/货架内部文字居中点）。"""
    pts: List[Tuple[int, int]] = []
    for b in boxes:
        if len(b) != 4:
            continue
        cx = int(origin_x + b[0] + b[2] / 2.0)
        cy = int(origin_y + b[1] + b[3] / 2.0)
        if all(abs(cx - px) > 36 or abs(cy - py) > 36 for px, py in pts):
            pts.append((cx, cy))
        if len(pts) >= 4:
            break
    return pts


# ------------------------------------------------------------------
# Win32 原生透明穿透 HUD 控制器（含关商店自动关闭监听）
# ------------------------------------------------------------------
class TransparentHudOverlay:
    """独立线程管理的 Win32 32-bit 透明穿透 HUD 窗口控制器。"""

    CLASS_NAME = "D2MidwayTransparentHudOverlay"

    def __init__(self) -> None:
        self._cmd_q: queue.Queue = queue.Queue()
        self._stop_evt = threading.Event()
        self._ready_evt = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._hwnd: int = 0
        self._visible: bool = False
        self._enabled: bool = True
        self._auto_hide_at: float = 0.0
        self._wndproc_ref = None

        # 关商店 / 选完卡自动消失监测状态
        self._watch_active: bool = False
        self._watch_pts: List[Tuple[int, int]] = []
        self._watch_baselines: List[Optional[np.ndarray]] = []
        self._watch_ready_at: float = 0.0
        self._watch_last_check: float = 0.0
        self._watch_diff_streak: int = 0
        # 鼠标悬停微标移开自动关闭锚点 (cx, cy, radius)
        self._hover_anchor: Optional[Tuple[int, int, int]] = None

    @property
    def enabled(self) -> bool:
        return self._enabled

    def set_enabled(self, flag: bool) -> bool:
        self._enabled = bool(flag)
        if not self._enabled:
            self.hide()
        return self._enabled

    @property
    def visible(self) -> bool:
        return self._visible

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        self._ready_evt.wait(timeout=3.0)

    def stop(self) -> None:
        self._stop_evt.set()
        self._cmd_q.put(("quit", None))

    def show_overlay(
        self,
        origin_x: int,
        origin_y: int,
        width: int,
        height: int,
        markers: List[Dict[str, Any]],
        banner: Optional[Dict[str, Any]] = None,
        duration_sec: float = 18.0,
        anchor_boxes: Optional[List[List[int]]] = None,
        watch_close: bool = False,
        tree_panel: Optional[Dict[str, Any]] = None,
    ) -> None:
        if not self._enabled:
            return
        self.start()
        img = render_hud_canvas(width, height, markers, banner, tree_panel=tree_panel)
        pts = _compute_anchors(origin_x, origin_y, anchor_boxes or []) if watch_close else []
        self._cmd_q.put(("show", (int(origin_x), int(origin_y), img, float(duration_sec), pts, bool(watch_close))))

    def hide(self) -> None:
        if not self._hwnd:
            return
        self._visible = False
        self._auto_hide_at = 0.0
        self._watch_active = False
        self._cmd_q.put(("hide", None))

    def show_hover_tooltip(
        self,
        cursor_x: int,
        cursor_y: int,
        title: str,
        subtitle: str = "",
        style: str = "star_gold",
        duration_sec: float = 6.5,
    ) -> None:
        """在鼠标指针旁弹出极简透明星标微提示，鼠标移开 >95px 自动消失（BazaarHoverWiki 风格）。"""
        if not self._enabled:
            return
        self.start()
        sw = int(user32.GetSystemMetrics(0) or 1920)
        sh = int(user32.GetSystemMetrics(1) or 1080)
        w, h = 360, 108
        ox = min(sw - w - 10, max(10, cursor_x + 20))
        oy = min(sh - h - 10, max(10, cursor_y - 46))

        canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(canvas)
        pal = {
            "star_gold": ((26, 20, 8, 236), (255, 214, 86, 245), (255, 242, 196, 255), True, (255, 214, 78, 255), (255, 194, 42, 215)),
            "star_green": ((10, 30, 24, 234), (74, 228, 164, 240), (210, 255, 236, 255), True, (74, 236, 168, 255), (42, 216, 142, 200)),
            "warn_red": ((44, 14, 18, 236), (245, 102, 102, 240), (255, 214, 214, 255), False, (0, 0, 0, 0), (0, 0, 0, 0)),
            "muted_skip": ((18, 22, 32, 226), (118, 130, 152, 180), (190, 200, 218, 240), False, (0, 0, 0, 0), (0, 0, 0, 0)),
        }.get(style, ((18, 24, 38, 232), (96, 178, 255, 220), (218, 236, 255, 255), False, (0, 0, 0, 0), (0, 0, 0, 0)))

        f1 = _get_font(15, bold=True)
        f2 = _get_font(12, bold=False)
        tb1 = draw.textbbox((0, 0), title, font=f1)
        tb2 = draw.textbbox((0, 0), subtitle, font=f2) if subtitle else (0, 0, 0, 0)
        left_pad = 42 if pal[3] else 14
        bw = min(w - 16, max(tb1[2] - tb1[0], tb2[2] - tb2[0]) + left_pad + 18)
        bh = (tb1[3] - tb1[1]) + ((tb2[3] - tb2[1] + 7) if subtitle else 0) + 20
        x0, y0 = 12, 18
        draw.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=11, fill=pal[0], outline=pal[1], width=2)
        draw.text((x0 + left_pad, y0 + 9 - tb1[1]), title, fill=pal[2], font=f1)
        if subtitle:
            draw.text((x0 + left_pad, y0 + 15 + (tb1[3] - tb1[1]) - tb2[1]), subtitle, fill=(198, 212, 232, 238), font=f2)
        if pal[3]:
            _draw_glowing_star(canvas, cx=x0 + 20, cy=y0 + bh / 2.0, radius=12.5, fill_rgba=pal[4], glow_rgba=pal[5])

        self._cmd_q.put(("show_hover", (ox, oy, canvas, float(duration_sec), (int(cursor_x), int(cursor_y), 95))))

    def _clear_internal(self) -> None:
        if self._hwnd:
            user32.ShowWindow(self._hwnd, SW_HIDE)
        self._visible = False
        self._auto_hide_at = 0.0
        self._watch_active = False
        self._watch_pts = []
        self._watch_baselines = []
        self._watch_diff_streak = 0
        self._hover_anchor = None

    def _poll_auto_close(self, now: float) -> None:
        """检测 ESC、鼠标移离悬停微标、或关闭商店/选完三选一后画面突变，自动隐去星标层。"""
        if not self._visible:
            return

        # 0) 鼠标悬停微标：鼠标移离 > radius 像素立刻隐去
        if self._hover_anchor is not None and now >= self._watch_ready_at:
            hx, hy, rad = self._hover_anchor
            pt = _POINT()
            if user32.GetCursorPos(ctypes.byref(pt)):
                if math.hypot(pt.x - hx, pt.y - hy) > rad:
                    self._clear_internal()
                    return

        # 1) 按 ESC 立刻关闭星标（Dota 2 关闭商店/弹窗最常用按键）
        if self._watch_active and (now >= self._watch_ready_at) and bool(user32.GetAsyncKeyState(VK_ESCAPE) & 0x8000):
            self._clear_internal()
            return

        # 2) 多锚点视觉变化检测（每 250ms 采样 2–4 个小块）
        if not self._watch_active or not self._watch_pts or now < self._watch_ready_at:
            return

        # 首次到达就绪时刻：采集当前画面作为基准（含透明角标后稳定画面）
        if not self._watch_baselines:
            self._watch_baselines = [_sample_patch(cx, cy) for cx, cy in self._watch_pts]
            self._watch_last_check = now
            self._watch_diff_streak = 0
            return

        if (now - self._watch_last_check) < 0.25:
            return
        self._watch_last_check = now

        valid = 0
        changed = 0
        for (cx, cy), base in zip(self._watch_pts, self._watch_baselines):
            if base is None:
                continue
            cur = _sample_patch(cx, cy)
            if cur is None:
                continue
            valid += 1
            mad = float(np.mean(np.abs(cur - base)))
            if mad >= 23.0:
                changed += 1

        # 仅当 >=75% 锚点同时突变（商店/三选一面板整体消失）并持续 2 次检测，才自动关闭，防止单件悬停误关
        if valid >= 2 and changed >= max(2, int(math.ceil(valid * 0.75))):
            self._watch_diff_streak += 1
            if self._watch_diff_streak >= 2:
                self._clear_internal()
        elif valid == 1 and changed == 1:
            self._watch_diff_streak += 1
            if self._watch_diff_streak >= 3:
                self._clear_internal()
        else:
            self._watch_diff_streak = 0

    def _run_loop(self) -> None:
        hinst = kernel32.GetModuleHandleW(None)

        def _wnd_proc(hwnd, msg, wparam, lparam):
            if msg == WM_DESTROY:
                return 0
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        self._wndproc_ref = WNDPROC(_wnd_proc)
        wc = _WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(_WNDCLASSEXW)
        wc.lpfnWndProc = self._wndproc_ref
        wc.hInstance = hinst
        wc.lpszClassName = self.CLASS_NAME
        user32.RegisterClassExW(ctypes.byref(wc))

        ex_style = WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
        hwnd = user32.CreateWindowExW(
            ex_style, self.CLASS_NAME, "D2MidwayHudOverlay",
            WS_POPUP, 0, 0, 100, 100, None, None, hinst, None,
        )
        self._hwnd = int(hwnd or 0)
        self._ready_evt.set()
        if not self._hwnd:
            return

        msg = wt.MSG()
        while not self._stop_evt.is_set():
            while user32.PeekMessageW(ctypes.byref(msg), self._hwnd, 0, 0, PM_REMOVE):
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))

            try:
                while True:
                    cmd, payload = self._cmd_q.get_nowait()
                    if cmd == "quit":
                        self._stop_evt.set()
                        break
                    elif cmd == "hide":
                        self._clear_internal()
                    elif cmd == "show":
                        ox, oy, pil_rgba, dur, pts, watch_close = payload
                        self._apply_rgba_surface(ox, oy, pil_rgba)
                        user32.ShowWindow(self._hwnd, SW_SHOWNOACTIVATE)
                        user32.SetWindowPos(
                            self._hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                            SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
                        )
                        now_m = time.monotonic()
                        self._visible = True
                        self._auto_hide_at = (now_m + dur) if dur > 0 else 0.0
                        self._watch_active = bool(watch_close)
                        self._watch_pts = pts
                        self._watch_baselines = []
                        self._watch_ready_at = now_m + 0.16
                        self._watch_diff_streak = 0
                        self._hover_anchor = None
                    elif cmd == "show_hover":
                        ox, oy, pil_rgba, dur, hover_anchor = payload
                        self._apply_rgba_surface(ox, oy, pil_rgba)
                        user32.ShowWindow(self._hwnd, SW_SHOWNOACTIVATE)
                        user32.SetWindowPos(
                            self._hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                            SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
                        )
                        now_m = time.monotonic()
                        self._visible = True
                        self._auto_hide_at = (now_m + dur) if dur > 0 else 0.0
                        self._watch_active = True
                        self._watch_pts = []
                        self._watch_baselines = []
                        self._watch_ready_at = now_m + 0.12
                        self._hover_anchor = hover_anchor
            except queue.Empty:
                pass

            now_m = time.monotonic()
            if self._visible and self._auto_hide_at > 0 and now_m >= self._auto_hide_at:
                self._clear_internal()
            else:
                self._poll_auto_close(now_m)

            time.sleep(0.025)

        if self._hwnd:
            user32.DestroyWindow(self._hwnd)
            self._hwnd = 0

    def _apply_rgba_surface(self, ox: int, oy: int, pil_rgba: Image.Image) -> None:
        rgba = np.array(pil_rgba.convert("RGBA"), dtype=np.uint8)
        h, w = rgba.shape[:2]

        alpha = rgba[:, :, 3].astype(np.uint16)
        bgra = np.empty((h, w, 4), dtype=np.uint8)
        bgra[:, :, 0] = ((rgba[:, :, 2].astype(np.uint16) * alpha) // 255).astype(np.uint8)
        bgra[:, :, 1] = ((rgba[:, :, 1].astype(np.uint16) * alpha) // 255).astype(np.uint8)
        bgra[:, :, 2] = ((rgba[:, :, 0].astype(np.uint16) * alpha) // 255).astype(np.uint8)
        bgra[:, :, 3] = rgba[:, :, 3]

        bmi = _BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = w
        bmi.bmiHeader.biHeight = -h
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = BI_RGB

        screen_dc = user32.GetDC(None)
        mem_dc = gdi32.CreateCompatibleDC(screen_dc)
        bits_ptr = ctypes.c_void_p()
        hbmp = gdi32.CreateDIBSection(screen_dc, ctypes.byref(bmi), DIB_RGB_COLORS, ctypes.byref(bits_ptr), None, 0)
        if not hbmp or not bits_ptr.value:
            gdi32.DeleteDC(mem_dc)
            user32.ReleaseDC(None, screen_dc)
            return

        old_obj = gdi32.SelectObject(mem_dc, hbmp)
        try:
            raw_bytes = bgra.tobytes()
            ctypes.memmove(bits_ptr.value, raw_bytes, len(raw_bytes))
            pt_dst = _POINT(ox, oy)
            pt_src = _POINT(0, 0)
            sz = _SIZE(w, h)
            blend = _BLENDFUNCTION(AC_SRC_OVER, 0, 255, AC_SRC_ALPHA)
            user32.UpdateLayeredWindow(
                self._hwnd, screen_dc, ctypes.byref(pt_dst), ctypes.byref(sz),
                mem_dc, ctypes.byref(pt_src), 0, ctypes.byref(blend), ULW_ALPHA,
            )
        finally:
            gdi32.SelectObject(mem_dc, old_obj)
            gdi32.DeleteObject(hbmp)
            gdi32.DeleteDC(mem_dc)
            user32.ReleaseDC(None, screen_dc)


# ------------------------------------------------------------------
# 左侧常驻「最适配古董」透明穿透面板（一直展示在屏幕左中空白区，右侧留给合成树）
# ------------------------------------------------------------------
def render_left_antique_canvas(panel_data: Dict[str, Any], screen_h: int = 1080) -> Image.Image:
    """绘制屏幕左侧常驻「道中核心构筑清单」面板（32-bit RGBA）：
    强调通关三支柱（核心常规装 + 核心饰品 + 核心强化）与当前道中口诀，古董降为可选补充！
    """
    s = max(0.95, min(1.55, float(screen_h) / 1080.0))
    core_items = (panel_data.get("core_items") or [])[:4]
    antiques = (panel_data.get("antiques") or [])[:2]
    sv_cfg = panel_data.get("core_souvenirs") or {}
    sv_excl = (sv_cfg.get("exclusive") or [])[:2]
    sv_shared = (sv_cfg.get("shared") or [])[:2]
    aug_cfg = panel_data.get("core_augments") or {}
    aug_skills = (aug_cfg.get("skills") or [])[:3]
    mid_tip = str(panel_data.get("mid_run_tip") or "")
    act_num = int(panel_data.get("act") or 1)

    pw = int(round(268 * s))
    pad_x = int(round(9 * s))
    pad_y = int(round(8 * s))
    hdr_h = int(round(28 * s))
    sec_title_h = int(round(18 * s))
    item_row_h = int(round(32 * s))
    item_gap = int(round(4 * s))

    n_items = max(1, len(core_items))
    items_block_h = sec_title_h + n_items * item_row_h + max(0, n_items - 1) * item_gap
    sv_block_h = sec_title_h + int(round(34 * s))
    aug_block_h = sec_title_h + int(round(36 * s))
    aq_block_h = int(round(22 * s)) if antiques else 0
    tip_block_h = int(round(34 * s)) if mid_tip else int(round(20 * s))
    ph = pad_y * 2 + hdr_h + items_block_h + sv_block_h + aug_block_h + aq_block_h + tip_block_h + int(round(20 * s))

    canvas = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    sit_warn = str(panel_data.get("situation_tone") or "") == "warn"
    border_col = (248, 118, 108, 215) if sit_warn else (238, 196, 88, 205)
    draw.rounded_rectangle(
        [2, 2, pw - 2, ph - 2],
        radius=int(round(10 * s)),
        fill=(10, 14, 22, 224),
        outline=border_col,
        width=max(2, int(round(1.6 * s))),
    )

    f_hdr = _get_font(int(round(12 * s)), bold=True)
    f_sec = _get_font(int(round(10 * s)), bold=True)
    f_name = _get_font(int(round(11 * s)), bold=True)
    f_tag = _get_font(int(round(9 * s)), bold=True)
    f_sub = _get_font(int(round(9.5 * s)), bold=False)

    ix0, ix1 = pad_x, pw - pad_x
    iw = ix1 - ix0

    def _fit_text(text: str, font: Any, max_w: int) -> str:
        t = str(text or "")
        while len(t) > 2:
            tb = draw.textbbox((0, 0), t, font=font)
            if (tb[2] - tb[0]) <= max_w:
                return t
            t = t[:-1]
        return t

    # 顶栏：★ 英雄名·已定路线（若已选首件纪念品则直接显示路线名！） + 右侧第几幕/已检装
    y = pad_y
    hero_nm = str(panel_data.get("hero_name") or "未选英雄")
    sv_rt = panel_data.get("active_souvenir_route") or {}
    rt_nm = str(sv_rt.get("route_name") or "")
    hdr_txt = f"★ {hero_nm}·{rt_nm}" if rt_nm else f"★ 道中构筑·{hero_nm}"
    owned_cnt = int(panel_data.get("owned_count") or 0)
    inv_txt = f"第{act_num}幕·{owned_cnt}装" if owned_cnt > 0 else f"第{act_num}幕"
    itb = draw.textbbox((0, 0), inv_txt, font=f_tag)
    inv_w = (itb[2] - itb[0]) + int(round(10 * s))
    inv_h = (itb[3] - itb[1]) + int(round(6 * s))
    inv_fill = (18, 56, 42, 232) if owned_cnt > 0 else (30, 40, 62, 220)
    inv_fg = (128, 248, 192, 255) if owned_cnt > 0 else (184, 206, 240, 240)
    draw.rounded_rectangle([ix1 - inv_w, y + 1, ix1, y + 1 + inv_h], radius=int(round(4 * s)), fill=inv_fill)
    draw.text((ix1 - inv_w + int(round(5 * s)), y + 1 + (inv_h - (itb[3] - itb[1])) // 2 - itb[1]), inv_txt, fill=inv_fg, font=f_tag)

    max_hw = max(40, iw - inv_w - int(round(6 * s)))
    draw.text((ix0, y + int(round(2 * s))), _fit_text(hdr_txt, f_hdr, max_hw), fill=(255, 224, 118, 255), font=f_hdr)
    draw.line([(ix0, y + hdr_h - int(round(4 * s))), (ix1, y + hdr_h - int(round(4 * s)))], fill=(238, 196, 88, 90), width=1)
    y += hdr_h

    # 1) 核心常规装备（通关刚需）
    draw.text((ix0, y), "① 核心装备（常规大件优先）", fill=(118, 204, 255, 245), font=f_sec)
    y += sec_title_h
    icon_w, icon_h = int(round(26 * s)), int(round(20 * s))
    if not core_items:
        draw.text((ix0, y + int(round(6 * s))), "选英雄或按 ] 识屏自动展示", fill=(168, 182, 206, 220), font=f_sub)
        y += item_row_h
    else:
        for it in core_items:
            r0, r1 = y, y + item_row_h
            is_own = bool(it.get("owned"))
            ing_own = int(it.get("ingredients_owned") or 0)
            ing_tot = int(it.get("ingredients_total") or 0)
            c_bg = (16, 42, 34, 225) if is_own else ((36, 28, 14, 225) if ing_own > 0 else (18, 24, 36, 215))
            c_out = (72, 226, 158, 200) if is_own else ((255, 204, 74, 210) if ing_own > 0 else (76, 98, 134, 150))
            draw.rounded_rectangle([ix0, r0, ix1, r1], radius=int(round(5 * s)), fill=c_bg, outline=c_out, width=1)

            ic_x = ix0 + int(round(5 * s))
            ic_y = r0 + (item_row_h - icon_h) // 2
            ic_img = _get_tree_icon("extra_item", str(it.get("id") or ""), icon_w, icon_h)
            if ic_img is not None:
                canvas.paste(ic_img, (ic_x, ic_y), ic_img)
            else:
                draw.rounded_rectangle([ic_x, ic_y, ic_x + icon_w, ic_y + icon_h], radius=3, fill=(32, 40, 58, 220), outline=c_out, width=1)

            if is_own:
                st_txt, st_bg, st_fg = "√已有", (20, 74, 52, 240), (146, 255, 204, 255)
            elif ing_own > 0 and ing_tot > 0:
                st_txt, st_bg, st_fg = f"{ing_own}/{ing_tot}件", (78, 54, 12, 245), (255, 226, 118, 255)
            else:
                st_txt, st_bg, st_fg = "核心", (24, 42, 68, 235), (156, 214, 255, 255)
            stb = draw.textbbox((0, 0), st_txt, font=f_tag)
            st_w = (stb[2] - stb[0]) + int(round(8 * s))
            st_h = (stb[3] - stb[1]) + int(round(4 * s))
            st_x = ix1 - st_w - int(round(4 * s))
            st_y = r0 + (item_row_h - st_h) // 2
            draw.rounded_rectangle([st_x, st_y, st_x + st_w, st_y + st_h], radius=int(round(4 * s)), fill=st_bg)
            draw.text((st_x + int(round(4 * s)), st_y + (st_h - (stb[3] - stb[1])) // 2 - stb[1]), st_txt, fill=st_fg, font=f_tag)

            tx = ic_x + icon_w + int(round(5 * s))
            max_nw = max(32, st_x - tx - int(round(4 * s)))
            nm_col = (148, 248, 200, 255) if is_own else (246, 244, 236, 255)
            draw.text((tx, r0 + int(round(3 * s))), _fit_text(it.get("name_zh", ""), f_name, max_nw), fill=nm_col, font=f_name)
            rsn = _fit_text(it.get("reason", ""), f_sub, max_nw)
            draw.text((tx, r0 + int(round(17 * s))), rsn, fill=(166, 182, 208, 228), font=f_sub)
            y += item_row_h + item_gap

    y += int(round(3 * s))
    # 2) 核心饰品/纪念品
    draw.text((ix0, y), "② 核心纪念品（专属 + 共享S/A）", fill=(255, 214, 102, 245), font=f_sec)
    y += sec_title_h
    ex_names = " / ".join(("√" if x.get("owned") else "") + str(x.get("name_zh", "")) for x in sv_excl) or "按流派选专属"
    sh_names = " / ".join(("√" if x.get("owned") else "") + str(x.get("name_zh", "")) for x in sv_shared) or "阿格隆的幸运胫骨"
    draw.text((ix0 + 2, y), _fit_text(f"专: {ex_names}", f_sub, iw - 4), fill=(255, 236, 172, 248), font=f_sub)
    draw.text((ix0 + 2, y + int(round(15 * s))), _fit_text(f"享: {sh_names}", f_sub, iw - 4), fill=(198, 216, 242, 238), font=f_sub)
    y += int(round(34 * s))

    # 3) 核心强化（技能强化 + 增幅/升级/复制）
    draw.text((ix0, y), "③ 核心强化（单孔升级→复制→增幅）", fill=(198, 152, 255, 248), font=f_sec)
    y += sec_title_h
    sk_names = " · ".join(str(x.get("name", "")).split("·")[0].strip() + ("·" + str(x.get("name", "")).split("·")[1].strip()[:4] if "·" in str(x.get("name", "")) else "") for x in aug_skills) or "主力输出技能伤害/CD"
    draw.text((ix0 + 2, y), _fit_text(f"技: {sk_names}", f_sub, iw - 4), fill=(230, 214, 255, 245), font=f_sub)
    draw.text((ix0 + 2, y + int(round(15 * s))), _fit_text("通: 强化增幅器(必) · 升级器(必) · 复制器", f_sub, iw - 4), fill=(154, 236, 198, 240), font=f_sub)
    y += int(round(36 * s))

    # 4) 顺手古董（明确标可选）
    if antiques:
        aq_line = " / ".join(
            ("√" if a.get("owned") else "") + str(a.get("name_zh", ""))
            for a in antiques
        )
        draw.text((ix0, y), _fit_text(f"🏺 古董(可选): {aq_line}", f_sub, iw), fill=(176, 186, 206, 220), font=f_sub)
        y += aq_block_h

    # 5) 底部：当前幕道中要点
    draw.line([(ix0, y + 1), (ix1, y + 1)], fill=(120, 140, 176, 85), width=1)
    y += int(round(5 * s))
    if mid_tip:
        # 拆两行显示本幕道中口诀
        tip_prefix = f"第{act_num}幕: {mid_tip}"
        line1 = _fit_text(tip_prefix, f_sub, iw)
        rest = tip_prefix[len(line1):].strip()
        draw.text((ix0, y), line1, fill=(144, 232, 198, 242), font=f_sub)
        if rest:
            draw.text((ix0, y + int(round(14 * s))), _fit_text(rest, f_sub, iw), fill=(144, 232, 198, 228), font=f_sub)
    else:
        draw.text((ix0, y), "GSI / ] 识屏自动同步装备栏", fill=(142, 156, 180, 215), font=f_sub)

    return canvas


class LeftAntiqueHud:
    """独立线程管理的左侧常驻「最适配古董」透明鼠标穿透小窗（一直展示在左中空白区，与右侧合成树对称）。"""

    CLASS_NAME = "D2MidwayLeftAntiqueHud"

    def __init__(self) -> None:
        self._cmd_q: queue.Queue = queue.Queue()
        self._stop_evt = threading.Event()
        self._ready_evt = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._hwnd: int = 0
        self._enabled: bool = True
        self._visible: bool = False
        self._wndproc_ref = None
        self._last_data: Optional[Dict[str, Any]] = None

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def visible(self) -> bool:
        return self._visible

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        self._ready_evt.wait(timeout=3.0)

    def stop(self) -> None:
        self._stop_evt.set()
        self._cmd_q.put(("quit", None))

    def set_enabled(self, flag: bool, panel_data: Optional[Dict[str, Any]] = None) -> bool:
        self._enabled = bool(flag)
        if panel_data is not None:
            self._last_data = panel_data
        if self._enabled:
            self.start()
            if self._last_data is not None:
                self.refresh(self._last_data)
        else:
            self.hide()
        return self._enabled

    def refresh(self, panel_data: Dict[str, Any]) -> None:
        self._last_data = panel_data
        if not self._enabled:
            return
        self.start()
        sw = int(user32.GetSystemMetrics(0) or 1920)
        sh = int(user32.GetSystemMetrics(1) or 1080)
        img = render_left_antique_canvas(panel_data, screen_h=sh)
        ox = max(6, int(round(sw * 0.005)))
        # 紧贴左侧中段空白区（任务列表下方 y>=34%，左下小地图帘幕上方 y<=72%）
        max_oy = max(12, int(round(sh * 0.72)) - img.height)
        oy = min(max_oy, max(int(round(sh * 0.345)), int(round(sh * 0.355))))
        self._cmd_q.put(("show", (ox, oy, img)))

    def hide(self) -> None:
        if not self._hwnd:
            return
        self._visible = False
        self._cmd_q.put(("hide", None))

    def _run_loop(self) -> None:
        hinst = kernel32.GetModuleHandleW(None)

        def _wnd_proc(hwnd, msg, wparam, lparam):
            if msg == WM_DESTROY:
                return 0
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        self._wndproc_ref = WNDPROC(_wnd_proc)
        wc = _WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(_WNDCLASSEXW)
        wc.lpfnWndProc = self._wndproc_ref
        wc.hInstance = hinst
        wc.lpszClassName = self.CLASS_NAME
        user32.RegisterClassExW(ctypes.byref(wc))

        ex_style = WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
        hwnd = user32.CreateWindowExW(
            ex_style, self.CLASS_NAME, "D2MidwayLeftAntiqueHud",
            WS_POPUP, 0, 0, 100, 100, None, None, hinst, None,
        )
        self._hwnd = int(hwnd or 0)
        self._ready_evt.set()
        if not self._hwnd:
            return

        msg = wt.MSG()
        while not self._stop_evt.is_set():
            while user32.PeekMessageW(ctypes.byref(msg), self._hwnd, 0, 0, PM_REMOVE):
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))

            latest_show = None
            hide_req = False
            try:
                while True:
                    cmd, payload = self._cmd_q.get_nowait()
                    if cmd == "quit":
                        self._stop_evt.set()
                        break
                    elif cmd == "hide":
                        hide_req = True
                        latest_show = None
                    elif cmd == "show":
                        latest_show = payload
                        hide_req = False
            except queue.Empty:
                pass

            if hide_req:
                user32.ShowWindow(self._hwnd, SW_HIDE)
                self._visible = False
            elif latest_show is not None:
                ox, oy, pil_rgba = latest_show
                self._apply_rgba_surface(ox, oy, pil_rgba)
                user32.ShowWindow(self._hwnd, SW_SHOWNOACTIVATE)
                user32.SetWindowPos(
                    self._hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                    SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
                )
                self._visible = True

            time.sleep(0.04)

        if self._hwnd:
            user32.DestroyWindow(self._hwnd)
            self._hwnd = 0

    def _apply_rgba_surface(self, ox: int, oy: int, pil_rgba: Image.Image) -> None:
        rgba = np.array(pil_rgba.convert("RGBA"), dtype=np.uint8)
        h, w = rgba.shape[:2]
        alpha = rgba[:, :, 3].astype(np.uint16)
        bgra = np.empty((h, w, 4), dtype=np.uint8)
        bgra[:, :, 0] = ((rgba[:, :, 2].astype(np.uint16) * alpha) // 255).astype(np.uint8)
        bgra[:, :, 1] = ((rgba[:, :, 1].astype(np.uint16) * alpha) // 255).astype(np.uint8)
        bgra[:, :, 2] = ((rgba[:, :, 0].astype(np.uint16) * alpha) // 255).astype(np.uint8)
        bgra[:, :, 3] = rgba[:, :, 3]

        bmi = _BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = w
        bmi.bmiHeader.biHeight = -h
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = BI_RGB

        screen_dc = user32.GetDC(None)
        mem_dc = gdi32.CreateCompatibleDC(screen_dc)
        bits_ptr = ctypes.c_void_p()
        hbmp = gdi32.CreateDIBSection(screen_dc, ctypes.byref(bmi), DIB_RGB_COLORS, ctypes.byref(bits_ptr), None, 0)
        if not hbmp or not bits_ptr.value:
            gdi32.DeleteDC(mem_dc)
            user32.ReleaseDC(None, screen_dc)
            return
        old_obj = gdi32.SelectObject(mem_dc, hbmp)
        try:
            raw_bytes = bgra.tobytes()
            ctypes.memmove(bits_ptr.value, raw_bytes, len(raw_bytes))
            pt_dst = _POINT(ox, oy)
            pt_src = _POINT(0, 0)
            sz = _SIZE(w, h)
            blend = _BLENDFUNCTION(AC_SRC_OVER, 0, 255, AC_SRC_ALPHA)
            user32.UpdateLayeredWindow(
                self._hwnd, screen_dc, ctypes.byref(pt_dst), ctypes.byref(sz),
                mem_dc, ctypes.byref(pt_src), 0, ctypes.byref(blend), ULW_ALPHA,
            )
        finally:
            gdi32.SelectObject(mem_dc, old_obj)
            gdi32.DeleteObject(hbmp)
            gdi32.DeleteDC(mem_dc)
            user32.ReleaseDC(None, screen_dc)
