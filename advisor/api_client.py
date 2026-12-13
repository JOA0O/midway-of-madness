"""Dota 2 迷乱奇境（Midway of Madness）公开结构化数据拉取与本地缓存客户端。

数据源：
- `midwaymadness.org` 7.42a 客户端解包数据（29 英雄、176 纪念品、228 纪念品强化、27 古董与 108 散件合成表、578 强化词条、64 节点奇异交易所）
- Valve Steamstatic 官方英雄头像与小图标（用于本地 OpenCV 模板匹配与前端展示）

所有数据均持久化缓存在 `data/cache/` 与 `data/portraits/`，首次初始化后支持毫秒级离线启动。
"""

from __future__ import annotations

import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

from .paths import APP_DIR as ROOT_DIR, get_data_dir

DATA_DIR = get_data_dir()
CACHE_DIR = DATA_DIR / "cache"
PORTRAITS_DIR = DATA_DIR / "portraits"

BASE_URL = "https://midwaymadness.org"
CDN_BASE = "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/"

# 统一 slug -> Valve 内部 hero_id 映射（处理 timbersaw -> shredder、windranger -> windrunner 等命名差异）
SLUG_TO_HERO_ID: Dict[str, str] = {
    "timbersaw": "shredder",
    "windranger": "windrunner",
}


def _slug_to_id(slug: str) -> str:
    if slug in SLUG_TO_HERO_ID:
        return SLUG_TO_HERO_ID[slug]
    return slug.replace("-", "_")


def _extract_bootstrap_json(html: str) -> Dict[str, Any]:
    m = re.search(r'<script[^>]*id="mm-bootstrap-data"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        raise ValueError("页面中未找到 mm-bootstrap-data 数据块")
    return json.loads(m.group(1))


class MidwayDataClient:
    """拉取并缓存迷乱奇境全部结构化游戏资产与 Valve 官方英雄头像。"""

    CACHE_TTL_SECONDS = 7 * 24 * 3600  # 7 天自动过期，亦可手动强制刷新

    def __init__(self, cache_dir: Optional[Path] = None, portraits_dir: Optional[Path] = None) -> None:
        self.cache_dir = Path(cache_dir) if cache_dir else CACHE_DIR
        self.portraits_dir = Path(portraits_dir) if portraits_dir else PORTRAITS_DIR
        self.portrait_dir = self.portraits_dir / "portrait"
        self.icon_dir = self.portraits_dir / "icon"
        self.item_icon_dir = self.portraits_dir / "items"

        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.portrait_dir.mkdir(parents=True, exist_ok=True)
        self.icon_dir.mkdir(parents=True, exist_ok=True)
        self.item_icon_dir.mkdir(parents=True, exist_ok=True)

        self._session = requests.Session()
        self._session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) MidwayAdvisor/1.0",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        })
        self._lock = threading.Lock()
        self._data: Optional[Dict[str, Any]] = None

    @property
    def cache_file(self) -> Path:
        return self.cache_dir / "midway_data.json"

    def _fetch_bootstrap(self, path: str, timeout: int = 18) -> Dict[str, Any]:
        url = f"{BASE_URL}{path}"
        resp = self._session.get(url, timeout=timeout)
        resp.raise_for_status()
        # 站点若未在 Content-Type 里声明 charset，requests 会回退到 ISO-8859-1，
        # 导致整份图鉴中文全变乱码（脜脴脙...）。这里强制按 UTF-8 解析。
        if "charset" not in (resp.headers.get("content-type") or "").lower():
            resp.encoding = "utf-8"
        return _extract_bootstrap_json(resp.text)

    @staticmethod
    def _decode_augments(raw_aug: Dict[str, Any]) -> List[Dict[str, Any]]:
        cols = raw_aug.get("columns") or []
        words = raw_aug.get("words") or []
        rows = raw_aug.get("rows") or []
        cdn = raw_aug.get("cdnBase") or CDN_BASE
        cat_labels = raw_aug.get("categoryLabels") or {}

        decoded: List[Dict[str, Any]] = []
        for row in rows:
            item: Dict[str, Any] = {}
            for i, col in enumerate(cols):
                val = row[i] if i < len(row) else None
                if isinstance(val, int) and col not in ("placeholderOnly",):
                    val = words[val] if 0 <= val < len(words) else val
                item[col] = val

            if item.get("placeholderOnly"):
                continue

            icon_key = item.get("iconKey") or ""
            icon_url = f"{cdn}{icon_key}" if icon_key and not str(icon_key).startswith("http") else icon_key
            cat = str(item.get("category") or "")
            decoded.append({
                "id": str(item.get("id") or ""),
                "slug": str(item.get("slug") or ""),
                "category": cat,
                "category_zh": cat_labels.get(cat, cat),
                "name": str(item.get("name") or ""),
                "hero_id": item.get("heroId") or None,
                "ability_name": item.get("abilityName") or "",
                "description": str(item.get("description") or ""),
                "tags": list(item.get("tags") or []),
                "rarity_tier": str(item.get("rarityTier") or "common"),
                "tier_values": list(item.get("tierValues") or []),
                "values": str(item.get("values") or ""),
                "icon_url": icon_url,
                "source": item.get("source") or "",
                "aliases": list(item.get("searchAliases") or []),
                "note": item.get("note") or "",
            })
        return decoded

    def _fetch_hero_detail(self, slug: str) -> Optional[Dict[str, Any]]:
        try:
            bs = self._fetch_bootstrap(f"/zh/heroes/{slug}", timeout=16)
            return bs.get("hero")
        except Exception:
            return None

    def _download_all_data(self) -> Dict[str, Any]:
        # 1. 并发拉取 5 个主索引页
        page_paths = {
            "best_heroes": "/zh/best-heroes",
            "souvenirs": "/zh/souvenirs",
            "antiques": "/zh/antiques",
            "augments": "/zh/augments",
            "upgrades": "/zh/upgrade-planner",
        }
        raw: Dict[str, Any] = {}
        with ThreadPoolExecutor(max_workers=5) as pool:
            futs = {pool.submit(self._fetch_bootstrap, p): k for k, p in page_paths.items()}
            for fut in as_completed(futs):
                k = futs[fut]
                raw[k] = fut.result()

        bh = raw["best_heroes"]
        hero_slugs = [h["slug"] for h in (bh.get("heroes") or []) if h.get("slug")]

        # 2. 并发拉取全部 29 位英雄详情（技能、推荐流派路径、主属性、解锁门槛）
        hero_details: Dict[str, Dict[str, Any]] = {}
        with ThreadPoolExecutor(max_workers=10) as pool:
            futs = {pool.submit(self._fetch_hero_detail, sl): sl for sl in hero_slugs}
            for fut in as_completed(futs):
                sl = futs[fut]
                detail = fut.result()
                if detail:
                    hero_details[sl] = detail

        # 3. 合并构建标准化 heroes 字典（以 Valve hero_id 为主键）
        heroes_map: Dict[str, Dict[str, Any]] = {}
        for h in bh.get("heroes") or []:
            slug = h["slug"]
            det = hero_details.get(slug) or {}
            hid = det.get("id") or _slug_to_id(slug)
            name_en = slug.replace("-", " ").title()
            portrait_url = det.get("portraitUrl") or h.get("portrait") or f"{CDN_BASE}heroes/{hid}.png"
            icon_url = det.get("iconUrl") or f"{CDN_BASE}heroes/icons/{hid}.png"

            abilities_clean = []
            for ab in det.get("abilities") or []:
                abilities_clean.append({
                    "id": ab.get("id", ""),
                    "name": ab.get("name", ""),
                    "slot": ab.get("slot", ""),
                    "icon_url": ab.get("iconUrl", ""),
                    "description": ab.get("description", ""),
                    "mode_notes": ab.get("modeNotes", ""),
                })

            heroes_map[hid] = {
                "id": hid,
                "slug": slug,
                "name_zh": h.get("name") or det.get("name") or name_en,
                "name_en": name_en,
                "tier": h.get("tier", "B"),
                "roles": list(h.get("roles") or []),
                "wave": h.get("wave", "launch"),
                "chip": h.get("chip", ""),
                "verdict": h.get("verdict", ""),
                "pro": h.get("pro", ""),
                "con": h.get("con", ""),
                "evidence": h.get("evidence", ""),
                "signature_souvenirs": list(h.get("items") or []),
                "signature_augment": h.get("augment") or None,
                "primary_attr": det.get("primaryAttr", ""),
                "unlock_tier": det.get("unlockTier", h.get("wave", "")),
                "unlock_label": det.get("unlockLabel", ""),
                "unlock_cost": det.get("unlockCost", 0),
                "chapter": det.get("chapter", 1),
                "role_tag": det.get("roleTag", ""),
                "blurb": det.get("blurb", ""),
                "recommended_paths": list(det.get("recommendedPaths") or []),
                "abilities": abilities_clean,
                "portrait_url": portrait_url,
                "icon_url": icon_url,
            }

        # 4. 标准化纪念品 & 纪念品强化
        sv_block = raw["souvenirs"].get("souvenirs") or {}
        souvenirs_list: List[Dict[str, Any]] = []
        for s in sv_block.get("items") or []:
            raw_name = str(s.get("name") or "")
            # 提取中文名与英文名，如 "武者之爪 (Adept's Talon)"
            m_name = re.match(r"^(.*?)\s*\(([^()]+)\)\s*$", raw_name)
            name_zh = m_name.group(1).strip() if m_name else raw_name
            name_en = m_name.group(2).strip() if m_name else ""
            souvenirs_list.append({
                "id": s.get("id", ""),
                "slug": s.get("slug", ""),
                "name": raw_name,
                "name_zh": name_zh,
                "name_en": name_en,
                "summary": s.get("summary", ""),
                "description": s.get("description", ""),
                "cooldown": s.get("cooldown"),
                "main_heroes": list(s.get("mainHeroes") or []),
                "flex_heroes": list(s.get("flexHeroes") or []),
                "only_hero": s.get("onlyHero"),
                "chapter": s.get("chapter", 1),
                "tags": list(s.get("tags") or []),
                "augment_ids": list(s.get("augmentIds") or []),
                "pool_type": s.get("poolType", "flex"),
                "primary_category": s.get("primaryCategory", ""),
                "icon_url": s.get("iconUrl", ""),
                "hero_icon_url": s.get("heroIconUrl", ""),
            })

        souvenir_augments = (raw["souvenirs"].get("souvenirAugments") or {}).get("byId") or {}

        # 5. 标准化古董 & 散件材料
        aq_raw = raw["antiques"]
        antiques_list: List[Dict[str, Any]] = []
        search_aliases = aq_raw.get("searchAliases") or {}
        for a in aq_raw.get("items") or []:
            sl = a.get("slug", "")
            antiques_list.append({
                "slug": sl,
                "name_en": a.get("name", ""),
                "name_zh": a.get("nameZh") or a.get("name", ""),
                "role": a.get("role", "hybrid"),
                "short_summary": a.get("shortSummary", ""),
                "icon_url": a.get("iconUrl", ""),
                "item_cost": a.get("itemCost", 0),
                "stats": list(a.get("stats") or []),
                "effects": list(a.get("effects") or []),
                "mana_cost": a.get("manaCost"),
                "notes": list(a.get("notes") or []),
                "hero_pools": list(a.get("heroPools") or []),
                "priority_tier": a.get("priorityTier", "B"),
                "priority_note": a.get("priorityNote", ""),
                "recipes": list(a.get("recipes") or []),
                "pool": a.get("pool", ""),
                "upgrades_into": list(a.get("upgradesInto") or []),
                "aliases": list(search_aliases.get(sl) or []),
            })

        materials_map: Dict[str, Dict[str, Any]] = {}
        for mat in aq_raw.get("materials") or []:
            mid = mat.get("id", "")
            if not mid:
                continue
            materials_map[mid] = {
                "id": mid,
                "name_en": mat.get("name", ""),
                "name_zh": mat.get("nameZh") or mat.get("name", ""),
                "aliases": list(mat.get("aliases") or []),
                "icon_url": mat.get("iconUrl", ""),
                "cost": mat.get("cost", 0),
                "channel": mat.get("channel", ""),
                "recipes": list(mat.get("recipes") or []),
            }

        # 6. 解码全部 578 条强化词条
        augments_list = self._decode_augments(raw["augments"].get("augments") or {})

        # 7. 奇异交易所升级规划数据
        upgrades_data = raw["upgrades"].get("upgrades") or {}

        # 8. 预设开荒阵容（统一转 hero_id）
        squads_clean = []
        for sq in bh.get("squads") or []:
            members = []
            for mem in sq.get("members") or []:
                mslug = mem.get("slug", "")
                mhid = _slug_to_id(mslug)
                members.append({
                    "hero_id": mhid,
                    "slug": mslug,
                    "role": mem.get("role", ""),
                    "name_zh": (heroes_map.get(mhid) or {}).get("name_zh", mslug),
                })
            squads_clean.append({
                "name": sq.get("name", ""),
                "badge": sq.get("badge", ""),
                "note": sq.get("note", ""),
                "members": members,
            })

        return {
            "patch": "7.42a · 暗黑狂欢 Act II",
            "fetched_at": int(time.time()),
            "recipe_icon_url": aq_raw.get("recipeIconUrl") or f"{CDN_BASE}items/recipe.png",
            "heroes": heroes_map,
            "squads": squads_clean,
            "souvenirs": souvenirs_list,
            "souvenir_augments": souvenir_augments,
            "antiques": antiques_list,
            "materials": materials_map,
            "augments": augments_list,
            "upgrades": upgrades_data,
        }

    def get_data(self, force_refresh: bool = False) -> Dict[str, Any]:
        with self._lock:
            if self._data is not None and not force_refresh:
                return self._data

            if not force_refresh and self.cache_file.exists():
                try:
                    cached = json.loads(self.cache_file.read_text(encoding="utf-8"))
                    age = time.time() - float(cached.get("fetched_at", 0))
                    if cached.get("heroes") and age < self.CACHE_TTL_SECONDS:
                        self._data = cached
                        return self._data
                except Exception:
                    pass

            try:
                fresh = self._download_all_data()
                self.cache_file.write_text(
                    json.dumps(fresh, ensure_ascii=False),
                    encoding="utf-8",
                )
                self._data = fresh
                return self._data
            except Exception as exc:
                # 若网络不可用，优雅降级使用过期缓存
                if self.cache_file.exists():
                    self._data = json.loads(self.cache_file.read_text(encoding="utf-8"))
                    return self._data
                raise RuntimeError(f"拉取迷乱奇境数据失败且无本地缓存: {exc}") from exc

    def ensure_portraits(self, force: bool = False) -> Dict[str, int]:
        """下载并缓存全部 29 位英雄的 Valve 官方横幅头像与小图标（用于 OpenCV 模板匹配）。"""
        data = self.get_data()
        heroes = data["heroes"]
        tasks = []
        for hid, h in heroes.items():
            p_path = self.portrait_dir / f"{hid}.png"
            i_path = self.icon_dir / f"{hid}.png"
            if force or not p_path.exists():
                if str(h.get("portrait_url") or "").startswith("http"):
                    tasks.append((h["portrait_url"], p_path))
            if force or not i_path.exists():
                if str(h.get("icon_url") or "").startswith("http"):
                    tasks.append((h["icon_url"], i_path))

        downloaded = 0
        failed = 0

        def _dl(url: str, dst: Path) -> bool:
            try:
                r = self._session.get(url, timeout=12)
                if r.status_code == 200 and len(r.content) > 200:
                    dst.write_bytes(r.content)
                    return True
            except Exception:
                pass
            return False

        if tasks:
            with ThreadPoolExecutor(max_workers=10) as pool:
                futs = [pool.submit(_dl, u, p) for u, p in tasks]
                for f in as_completed(futs):
                    if f.result():
                        downloaded += 1
                    else:
                        failed += 1

        return {
            "total_heroes": len(heroes),
            "portraits_ready": len(list(self.portrait_dir.glob("*.png"))),
            "icons_ready": len(list(self.icon_dir.glob("*.png"))),
            "downloaded": downloaded,
            "failed": failed,
        }

    def ensure_item_icons(self, force: bool = False) -> Dict[str, int]:
        """下载并缓存全部 27 件古董 + 108 件商店散件的 Valve 官方图标（用于无文字商店图标匹配）。"""
        data = self.get_data()
        tasks: List[tuple] = []
        seen = set()

        for aq in data.get("antiques") or []:
            sl = aq.get("slug", "")
            url = aq.get("icon_url", "")
            if sl and url and ("antique", sl) not in seen:
                seen.add(("antique", sl))
                dst = self.item_icon_dir / f"antique__{sl}.png"
                if force or not dst.exists():
                    tasks.append((url, dst))

        for mid, mat in (data.get("materials") or {}).items():
            url = mat.get("icon_url", "")
            if mid and url and ("material", mid) not in seen:
                seen.add(("material", mid))
                dst = self.item_icon_dir / f"material__{mid}.png"
                if force or not dst.exists():
                    tasks.append((url, dst))

        # 同步缓存常规 Dota 2 核心大件与基础件官方图标（供右侧核心装备合成树展示）
        extra_valve_icons = {
            "octarine-core": "octarine_core", "mekansm": "mekansm", "headdress": "headdress",
            "guardian-greaves": "guardian_greaves", "black-king-bar": "black_king_bar",
            "daedalus": "greater_crit", "assault-cuirass": "assault", "eye-of-skadi": "skadi",
            "satanic": "satanic", "heart-of-tarrasque": "heart", "shivas-guard": "shivas_guard",
            "bloodstone": "bloodstone", "refresher-orb": "refresher", "mjollnir": "mjollnir",
            "gleipnir": "gungir", "butterfly": "butterfly", "monkey-king-bar": "monkey_king_bar",
            "radiance": "radiance", "eternal-shroud": "eternal_shroud", "pipe-of-insight": "pipe",
            "crimson-guard": "crimson_guard", "linkens-sphere": "sphere", "scythe-of-vyse": "sheepstick",
            "moon-shard": "moon_shard", "holy-locket": "holy_locket", "veil-of-discord": "veil_of_discord",
            "aeon-disk": "aeon_disk", "lotus-orb": "lotus_orb", "heavens-halberd": "heavens_halberd",
            "vladmirs-offering": "vladmir", "ethereal-blade": "ethereal_blade", "rod-of-atos": "rod_of_atos",
            "ghost-scepter": "ghost", "arcane-boots": "arcane_boots", "maelstrom": "maelstrom",
            "manta-style": "manta", "orchid-malevolence": "orchid", "bloodthorn": "bloodthorn",
            "hurricane-pike": "hurricane_pike", "diffusal-blade": "diffusal_blade", "nullifier": "nullifier",
            "revenants-brooch": "revenants_brooch", "abyssal-blade": "abyssal_blade",
            "blade-mail": "blade_mail", "euls-scepter": "cyclone", "wind-waker": "wind_waker",
            "demon-edge": "demon_edge", "platemail": "platemail", "eaglesong": "eagle",
            "javelin": "javelin", "blitz-knuckles": "blitz_knuckles", "tiara-of-selemene": "tiara_of_selemene",
            "soul-booster": "soul_booster", "oblivion-staff": "oblivion_staff", "aghanims-shard": "aghanims_shard",
        }
        for slug, vn in extra_valve_icons.items():
            if ("extra_item", slug) not in seen:
                seen.add(("extra_item", slug))
                dst = self.item_icon_dir / f"extra_item__{slug}.png"
                if force or not dst.exists():
                    tasks.append((f"{CDN_BASE}items/{vn}.png", dst))

        downloaded = 0
        failed = 0

        def _dl(url: str, dst: Path) -> bool:
            try:
                r = self._session.get(url, timeout=10)
                if r.status_code == 200 and len(r.content) > 120:
                    dst.write_bytes(r.content)
                    return True
            except Exception:
                pass
            return False

        if tasks:
            with ThreadPoolExecutor(max_workers=14) as pool:
                futs = [pool.submit(_dl, u, p) for u, p in tasks]
                for f in as_completed(futs):
                    if f.result():
                        downloaded += 1
                    else:
                        failed += 1

        return {
            "total_icons": len(seen),
            "ready": len(list(self.item_icon_dir.glob("*.png"))),
            "downloaded": downloaded,
            "failed": failed,
        }
