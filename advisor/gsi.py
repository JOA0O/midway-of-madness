"""Dota 2 官方 Game State Integration (GSI) 实时接收解析与安全配置安装器。

参考开源方案：antonpup/Dota2GSI、Kiyogitpy/Dota2Gsi。
- 使用 Valve 官方文档化 `gamestate_integration_*.cfg` HTTP POST 推送机制，零内存读取、零 DLL 注入，100% VAC 安全。
- 自动同步：
  1. 当前操控英雄（`npc_dota_hero_gyrocopter` -> `gyrocopter`）
  2. 实时精确金币（`player.gold`，精准参与商店性价比与买命安全线计算）
  3. 背包/物品栏全部 9 格已持有装备（自动映射到古董散件 ID，实时更新合成进度）
  4. 当前英雄等级（1–30）与技能等级（高亮当前等级最该点的技能）
  5. 当前对局阶段推断（开局前 / 一阶段 / 二阶段 / 三阶段）
"""

from __future__ import annotations

import re
import time
import winreg
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

GSI_CFG_FILENAME = "gamestate_integration_midway_advisor.cfg"


def _strip_prefix(name: str, prefix: str) -> str:
    s = str(name or "").strip().lower()
    if s.startswith(prefix):
        return s[len(prefix):]
    return s


def _normalize_item_key(raw_item_name: str, known_material_ids: Set[str], known_antique_slugs: Set[str]) -> Optional[str]:
    """将 Valve GSI 物品名（如 item_band_of_elvenskin / item_dragon_lance）映射到图鉴材料/古董 ID。"""
    s = _strip_prefix(raw_item_name, "item_")
    if not s or s == "empty":
        return None
    dashed = s.replace("_", "-")
    if dashed in known_material_ids or dashed in known_antique_slugs:
        return dashed
    # 处理部分等级后缀（如 item_dagon_2 -> dagon-level-2, item_necronomicon_3 -> necronomicon-level-3）
    m_lv = re.match(r"^(dagon|necronomicon)_(\d)$", s)
    if m_lv:
        cand = f"{m_lv.group(1)}-level-{m_lv.group(2)}"
        if cand in known_material_ids:
            return cand
    if s == "dagon" and "dagon-level-1" in known_material_ids:
        return "dagon-level-1"
    if s == "necronomicon" and "necronomicon-level-1" in known_material_ids:
        return "necronomicon-level-1"
    # 处理常见别名差异（覆盖全部古董散件 + 常规 Dota 2 核心大件的 Valve 内部命名）
    alias_map = {
        "helm_of_iron_will": "helm-of-iron-will",
        "ring_of_health": "ring-of-health",
        "boots": "boots-of-speed",
        "sobi_mask": "sages-mask",
        "fluffy_hat": "fluffy-hat",
        "mantle": "mantle-of-intelligence",
        "robe": "robe-of-the-magi",
        "gloves": "gloves-of-haste",
        "ogre_axe": "ogre-axe",
        "staff_of_wizardry": "staff-of-wizardry",
        "blade_of_alacrity": "blade-of-alacrity",
        "belt_of_strength": "belt-of-strength",
        "boots_of_elves": "band-of-elvenskin",
        "talisman_of_evasion": "talisman-of-evasion",
        "ultimate_orb": "ultimate-orb",
        "mystic_staff": "mystic-staff",
        "relic": "sacred-relic",
        "mithril_hammer": "mithril-hammer",
        "lifesteal": "morbid-mask",
        "ring_of_protection": "ring-of-protection",
        "wind_lace": "wind-lace",
        "greater_crit": "daedalus",
        "assault": "assault-cuirass",
        "skadi": "eye-of-skadi",
        "heart": "heart-of-tarrasque",
        "refresher": "refresher-orb",
        "gungir": "gleipnir",
        "pipe": "pipe-of-insight",
        "sphere": "linkens-sphere",
        "sheepstick": "scythe-of-vyse",
        "vladmir": "vladmirs-offering",
        "ghost": "ghost-scepter",
        "manta": "manta-style",
        "orchid": "orchid-malevolence",
        "cyclone": "euls-scepter",
        "eagle": "eaglesong",
        "black_king_bar": "black-king-bar",
        "satanic": "satanic",
        "octarine_core": "octarine-core",
        "shivas_guard": "shivas-guard",
        "bloodstone": "bloodstone",
        "mjollnir": "mjollnir",
        "maelstrom": "maelstrom",
        "butterfly": "butterfly",
        "monkey_king_bar": "monkey-king-bar",
        "radiance": "radiance",
        "eternal_shroud": "eternal-shroud",
        "crimson_guard": "crimson-guard",
        "aeon_disk": "aeon-disk",
        "lotus_orb": "lotus-orb",
        "guardian_greaves": "guardian-greaves",
        "hurricane_pike": "hurricane-pike",
        "bloodthorn": "bloodthorn",
        "revenants_brooch": "revenants-brooch",
        "wind_waker": "wind-waker",
        "ethereal_blade": "ethereal-blade",
        "rod_of_atos": "rod-of-atos",
        "demon_edge": "demon-edge",
        "platemail": "platemail",
        "javelin": "javelin",
        "blitz_knuckles": "blitz-knuckles",
        "soul_booster": "soul-booster",
        "tiara_of_selemene": "tiara-of-selemene",
        "oblivion_staff": "oblivion-staff",
        "aghanims_shard": "aghanims-shard",
    }
    mapped = alias_map.get(s)
    if mapped and (mapped in known_material_ids or mapped in known_antique_slugs):
        return mapped
    return None


def parse_gsi_payload(
    payload: Dict[str, Any],
    known_hero_ids: Set[str],
    known_material_ids: Set[str],
    known_antique_slugs: Set[str],
) -> Dict[str, Any]:
    """解析 Valve Dota 2 GSI JSON 报文，输出干净的迷乱奇境实时上下文。"""
    map_info = payload.get("map") or {}
    player_info = payload.get("player") or {}
    hero_info = payload.get("hero") or {}
    items_info = payload.get("items") or {}
    abilities_info = payload.get("abilities") or {}

    game_state = str(map_info.get("game_state") or "")
    clock_time = int(map_info.get("clock_time") or 0)

    # 英雄 ID 映射与实时血量/蓝量（用于伤害统计插件的实时承伤与回血追踪）
    raw_hero = str(hero_info.get("name") or "")
    hid_cand = _strip_prefix(raw_hero, "npc_dota_hero_")
    hero_id = hid_cand if hid_cand in known_hero_ids else None
    hero_level = int(hero_info.get("level") or 0)
    alive = bool(hero_info.get("alive", True))
    hp_pct = int(hero_info.get("health_percent") or 100)
    mana_pct = int(hero_info.get("mana_percent") or 100)
    health = int(hero_info.get("health") or 0)
    max_health = int(hero_info.get("max_health") or 0)
    ability_points = int(hero_info.get("ability_points") or 0)

    # 实时精确金币与战绩/伤害数据
    match_id = str(map_info.get("matchid") or "")
    gold = player_info.get("gold")
    if gold is None:
        g_rel = player_info.get("gold_reliable")
        g_unrel = player_info.get("gold_unreliable")
        if g_rel is not None or g_unrel is not None:
            gold = int(g_rel or 0) + int(g_unrel or 0)
    gold_val = int(gold) if gold is not None else None
    deaths = int(player_info.get("deaths") or 0)
    kills = int(player_info.get("kills") or 0)
    assists = int(player_info.get("assists") or 0)
    last_hits = int(player_info.get("last_hits") or 0)
    gpm = int(player_info.get("gpm") or 0)
    xpm = int(player_info.get("xpm") or 0)
    net_worth = int(player_info.get("net_worth") or 0)
    hero_damage = int(
        player_info.get("hero_damage")
        or player_info.get("total_damage")
        or player_info.get("damage")
        or 0
    )
    player_name = str(player_info.get("name") or "")
    est_lives_left = max(0, 2 - deaths)

    # 解析多玩家数据（当 GSI 包含 allplayers 或 player.team2/team3 时提取 4 人小队伤害与击杀）
    all_players_out: List[Dict[str, Any]] = []
    raw_all_p = payload.get("allplayers")
    if isinstance(raw_all_p, dict):
        for pkey, pv in raw_all_p.items():
            if not isinstance(pv, dict):
                continue
            pname = str(pv.get("name") or pkey)
            pdmg = int(pv.get("hero_damage") or pv.get("total_damage") or pv.get("damage") or 0)
            all_players_out.append({
                "slot": str(pkey),
                "name": pname,
                "hero_id": _strip_prefix(str(pv.get("hero_name") or ""), "npc_dota_hero_") or None,
                "damage": pdmg,
                "kills": int(pv.get("kills") or 0),
                "deaths": int(pv.get("deaths") or 0),
                "assists": int(pv.get("assists") or 0),
                "gpm": int(pv.get("gpm") or 0),
                "is_self": bool(player_name and pname == player_name),
            })
    elif isinstance(player_info.get("team2"), dict):
        for pkey, pv in player_info["team2"].items():
            if not isinstance(pv, dict):
                continue
            pname = str(pv.get("name") or pkey)
            pdmg = int(pv.get("hero_damage") or pv.get("total_damage") or pv.get("damage") or 0)
            all_players_out.append({
                "slot": str(pkey),
                "name": pname,
                "hero_id": None,
                "damage": pdmg,
                "kills": int(pv.get("kills") or 0),
                "deaths": int(pv.get("deaths") or 0),
                "assists": int(pv.get("assists") or 0),
                "gpm": int(pv.get("gpm") or 0),
                "is_self": bool(player_name and pname == player_name),
            })

    # 扫描 6 格主物品栏 + 3 格背包 + 中立/古董槽 + 储藏处
    owned_materials: List[str] = []
    owned_antiques: List[str] = []
    raw_item_names: List[str] = []
    for slot_key, slot_val in items_info.items():
        if not isinstance(slot_val, dict):
            continue
        iname = str(slot_val.get("name") or "")
        if not iname or iname == "empty":
            continue
        raw_item_names.append(iname)
        mapped = _normalize_item_key(iname, known_material_ids, known_antique_slugs)
        if mapped:
            if mapped in known_material_ids and mapped not in owned_materials:
                owned_materials.append(mapped)
            if mapped in known_antique_slugs and mapped not in owned_antiques:
                owned_antiques.append(mapped)

    # 技能当前等级统计
    ability_levels: List[Dict[str, Any]] = []
    for ak in sorted(abilities_info.keys()):
        av = abilities_info.get(ak)
        if isinstance(av, dict) and av.get("name"):
            ability_levels.append({
                "key": ak,
                "name": str(av.get("name")),
                "level": int(av.get("level") or 0),
                "can_cast": bool(av.get("can_cast", False)),
            })

    # 自动推断当前游戏阶段（开局前 / 一阶段 / 二阶段 / 终局王）
    in_pregame = game_state in (
        "DOTA_GAMERULES_STATE_HERO_SELECTION",
        "DOTA_GAMERULES_STATE_STRATEGY_TIME",
        "DOTA_GAMERULES_STATE_PRE_GAME",
        "DOTA_GAMERULES_STATE_WAIT_FOR_PLAYERS_TO_LOAD",
    )
    if in_pregame or (hero_level == 0 and clock_time <= 0):
        inferred_stage = "pregame"
        inferred_act = 1
    elif hero_level >= 15 or clock_time >= 1320:
        inferred_stage = "act3"
        inferred_act = 3
    elif hero_level >= 9 or clock_time >= 660:
        inferred_stage = "act2"
        inferred_act = 2
    else:
        inferred_stage = "act1"
        inferred_act = 1

    return {
        "connected": True,
        "updated_at": int(time.time()),
        "match_id": match_id,
        "game_state": game_state,
        "clock_time": clock_time,
        "hero_id": hero_id,
        "hero_raw": raw_hero,
        "hero_level": hero_level,
        "ability_points": ability_points,
        "alive": alive,
        "hp_pct": hp_pct,
        "mana_pct": mana_pct,
        "health": health,
        "max_health": max_health,
        "gold": gold_val,
        "deaths": deaths,
        "kills": kills,
        "assists": assists,
        "last_hits": last_hits,
        "gpm": gpm,
        "xpm": xpm,
        "net_worth": net_worth,
        "hero_damage": hero_damage,
        "player_name": player_name,
        "all_players": all_players_out,
        "estimated_lives_left": est_lives_left,
        "owned_materials": owned_materials,
        "owned_antiques": owned_antiques,
        "raw_items": raw_item_names,
        "ability_levels": ability_levels,
        "inferred_stage": inferred_stage,
        "inferred_act": inferred_act,
    }


# ------------------------------------------------------------------
# Steam / Dota 2 路径自动探测与官方 GSI 配置文件一键写入
# ------------------------------------------------------------------
def _find_steam_libraries() -> List[Path]:
    libs: List[Path] = []
    steam_root: Optional[Path] = None
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam")
        val, _ = winreg.QueryValueEx(key, "SteamPath")
        if val:
            steam_root = Path(str(val))
            libs.append(steam_root)
    except Exception:
        pass

    # 解析 libraryfolders.vdf 获取其他盘符的 Steam 库
    if steam_root:
        vdf = steam_root / "steamapps" / "libraryfolders.vdf"
        if vdf.exists():
            try:
                txt = vdf.read_text(encoding="utf-8", errors="ignore")
                for m in re.finditer(r'"path"\s+"([^"]+)"', txt):
                    p = Path(m.group(1).replace("\\\\", "\\"))
                    if p not in libs:
                        libs.append(p)
            except Exception:
                pass

    # 常见默认盘符兜底
    for drv in ("C", "D", "E", "F"):
        for sub in (f"{drv}:\\Steam", f"{drv}:\\SteamLibrary", f"{drv}:\\Program Files (x86)\\Steam"):
            p = Path(sub)
            if p.exists() and p not in libs:
                libs.append(p)
    return libs


def find_dota2_gsi_dir() -> Optional[Path]:
    """自动查找本地 Dota 2 的 `cfg/gamestate_integration` 目录。"""
    for lib in _find_steam_libraries():
        dota_cfg = lib / "steamapps" / "common" / "dota 2 beta" / "game" / "dota" / "cfg"
        if dota_cfg.exists():
            return dota_cfg / "gamestate_integration"
    return None


def build_gsi_cfg_content(port: int = 17421) -> str:
    return (
        '"Dota 2 Midway of Madness Advisor"\n'
        "{\n"
        f'    "uri"           "http://127.0.0.1:{int(port)}/api/gsi"\n'
        '    "timeout"       "5.0"\n'
        '    "buffer"        "0.2"\n'
        '    "throttle"      "0.35"\n'
        '    "heartbeat"     "15.0"\n'
        '    "data"\n'
        "    {\n"
        '        "provider"      "1"\n'
        '        "map"           "1"\n'
        '        "player"        "1"\n'
        '        "hero"          "1"\n'
        '        "abilities"     "1"\n'
        '        "items"         "1"\n'
        '        "allplayers"    "1"\n'
        "    }\n"
        "}\n"
    )


def get_gsi_install_status(port: int = 17421) -> Dict[str, Any]:
    gsi_dir = find_dota2_gsi_dir()
    if gsi_dir is None:
        return {
            "dota_found": False,
            "installed": False,
            "cfg_path": "",
            "port": port,
        }
    cfg_path = gsi_dir / GSI_CFG_FILENAME
    installed = cfg_path.exists()
    port_match = False
    if installed:
        try:
            port_match = f"127.0.0.1:{int(port)}/api/gsi" in cfg_path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            pass
    return {
        "dota_found": True,
        "installed": installed,
        "port_match": port_match,
        "cfg_path": str(cfg_path),
        "port": port,
    }


def install_gsi_config(port: int = 17421) -> Tuple[bool, str, str]:
    """一键写入 Valve 官方 GSI 配置文件（需在 Dota 2 重启后生效；已有配置则刷新端口）。"""
    gsi_dir = find_dota2_gsi_dir()
    if gsi_dir is None:
        return False, "未自动检测到 Dota 2 安装目录，请确认 Steam 库路径", ""
    try:
        gsi_dir.mkdir(parents=True, exist_ok=True)
        cfg_path = gsi_dir / GSI_CFG_FILENAME
        cfg_path.write_text(build_gsi_cfg_content(port), encoding="utf-8")
        return True, f"已安装官方 GSI 配置到 {cfg_path}（重启 Dota 2 后自动生效）", str(cfg_path)
    except Exception as exc:
        return False, f"写入 GSI 配置失败: {exc}", ""
