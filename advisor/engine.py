"""Dota 2 迷乱奇境（Midway of Madness）PvE 阵容分析、4 阶段构筑与 30 秒三选一实时决策引擎。"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Set, Tuple

from .api_client import MidwayDataClient
from .hero_meta import HERO_META_3M
from .hero_profiles import CORE_WIN_PILLARS, resolve_hero_build_profile
from .knowledge import (
    ANTIQUE_ROLE_ZH,
    BOSSES,
    DATA_BACKED_SHOP_MUST_BUYS,
    DATA_BACKED_SOUVENIR_OUTLIERS,
    DIFFICULTIES,
    DIFFICULTY_BY_ID,
    EXCHANGE_BRANCH_HINTS,
    EXCHANGE_EFFECT_WEIGHT,
    EXTRA_BASE_MATERIALS,
    EXTRA_SHOP_ITEMS,
    HERO_SKILL_ORDER_OVERRIDES,
    PATH_TO_ROUTE,
    ROLE_META,
    ROUTES,
    SPECIAL_BUILDS,
    TAG_ZH,
    THREE_MILLION_PLAYBOOK,
)

TIER_BASE_SCORE = {"S": 24.0, "A": 18.0, "B": 12.0, "C": 6.0}
RARITY_BONUS = {"legendary": 10.0, "epic": 8.0, "rare": 6.0, "uncommon": 4.0, "common": 2.0}


def _tag_zh_list(tags: List[str]) -> List[str]:
    return [TAG_ZH.get(t, t) for t in tags]


def _score_to_grade(score: float) -> Tuple[str, str]:
    if score >= 82:
        return "S", "🔥 闭眼必拿"
    if score >= 66:
        return "A", "⭐ 高度契合"
    if score >= 48:
        return "B", "👍 稳健可用"
    return "C", "⚠ 偏弱/慎选"


class MidwayAdvisorEngine:
    """核心决策引擎：4人阵容诊断 + 流派切换 + 核心纪念品 + 古董合成追踪 + 4阶段路线 + 三选一实时打分。"""

    def __init__(self, client: MidwayDataClient) -> None:
        self.client = client

    @staticmethod
    def _resolve_special_builds(
        my_hero_id: str,
        special_build_id: str,
        data: Dict[str, Any],
    ) -> Tuple[Optional[Dict[str, Any]], List[Dict[str, Any]]]:
        """解析当前英雄的迷乱图鉴特殊配装选项与已锁定的特殊配装。"""
        raw_list = SPECIAL_BUILDS.get(my_hero_id) or []
        sv_map = {s["id"]: s for s in (data.get("souvenirs") or [])}
        aq_map = {a["slug"]: a for a in (data.get("antiques") or [])}
        selected: Optional[Dict[str, Any]] = None
        enriched: List[Dict[str, Any]] = []
        for b in raw_list:
            sv_chips = []
            for sid in b.get("core_souvenirs") or []:
                sv = sv_map.get(sid)
                if sv:
                    sv_chips.append({"id": sid, "name_zh": sv["name_zh"], "icon_url": sv.get("icon_url", "")})
            aq_chips = []
            for asl in b.get("core_antiques") or []:
                aq = aq_map.get(asl)
                if aq:
                    aq_chips.append({"slug": asl, "name_zh": aq["name_zh"], "icon_url": aq.get("icon_url", "")})
            item = {
                **b,
                "souvenir_chips": sv_chips,
                "antique_chips": aq_chips,
                "route_zh": ROUTES.get(b.get("route", "attack"), {}).get("name_zh", ""),
                "selected": bool(special_build_id and b["id"] == special_build_id),
            }
            if item["selected"]:
                selected = item
            enriched.append(item)
        return selected, enriched

    # ------------------------------------------------------------------
    # 主入口：全维度开局与局内构筑分析
    # ------------------------------------------------------------------
    def analyze(
        self,
        my_hero_id: str,
        ally_hero_ids: List[str],
        difficulty: str = "clown",
        route: str = "auto",
        owned_materials: Optional[List[str]] = None,
        owned_souvenirs: Optional[List[str]] = None,
        owned_augments: Optional[List[str]] = None,
        cog_budget: int = 200,
        spent_points: int = 0,
        act: int = 1,
        current_gold: int = 1500,
        lives_left: int = 2,
        hp_pct: int = 100,
        special_build_id: str = "",
    ) -> Dict[str, Any]:
        data = self.client.get_data()
        heroes_map = data["heroes"]
        if my_hero_id not in heroes_map:
            raise ValueError(f"未知迷乱奇境英雄 ID: {my_hero_id}")

        diff = DIFFICULTY_BY_ID.get(difficulty, DIFFICULTIES[0])
        my_hero = heroes_map[my_hero_id]
        selected_special, special_options = self._resolve_special_builds(my_hero_id, str(special_build_id or ""), data)
        eff_req_route = route
        if selected_special and (not route or route == "auto"):
            eff_req_route = str(selected_special.get("route") or "auto")

        # 规范化 4 人小队（自己必在队内、去重、最多 4 人）
        squad_ids = [my_hero_id] + [h for h in ally_hero_ids if h != my_hero_id and h in heroes_map]
        squad_ids = list(dict.fromkeys(squad_ids))[:4]
        squad_heroes = [heroes_map[h] for h in squad_ids]

        owned_mat_list = list(dict.fromkeys(owned_materials or []))
        owned_sv_list = list(dict.fromkeys(owned_souvenirs or []))
        owned_aug_list = list(dict.fromkeys(owned_augments or []))
        owned_mat_set = set(owned_mat_list)
        owned_sv_set = set(owned_sv_list)
        act = max(1, min(3, int(act)))
        lives_left = max(0, min(5, int(lives_left)))
        current_gold = max(0, int(current_gold))

        # 1. 4 人小队 PvE 职能诊断
        squad_analysis = self._analyze_squad(my_hero, squad_heroes, diff, data.get("squads") or [])

        # 2. 流派路线渐进收束（从第 1 件饰品/纪念品/强化开始逐步锁定方向；锁定特殊配装时沿用其核心流派）
        route_info = self._pick_route(
            my_hero=my_hero,
            squad_analysis=squad_analysis,
            diff=diff,
            requested_route=eff_req_route,
            owned_souvenirs=owned_sv_list,
            owned_materials=owned_mat_list,
            owned_augments=owned_aug_list,
            data=data,
        )
        active_route = route_info["selected"]
        convergence = route_info["convergence"]

        # 2.5 当前实时局势判断（经济买命风险 / 输出与保命失衡 / 65甲破甲缺口）
        situation = self._assess_situation(
            my_hero=my_hero,
            squad_analysis=squad_analysis,
            diff=diff,
            active_route=active_route,
            convergence=convergence,
            act=act,
            current_gold=current_gold,
            lives_left=lives_left,
            hp_pct=hp_pct,
            owned_souvenirs=owned_sv_list,
            owned_materials=owned_mat_list,
            owned_augments=owned_aug_list,
            data=data,
        )

        # 3. 核心纪念品评分排序（融合首件纪念品定路线 + 特殊配装 + 流派收束度 + 局势反向调权）
        hero_build_profile = resolve_hero_build_profile(
            my_hero_id, data, owned_materials=owned_materials, owned_souvenirs=owned_souvenirs
        )
        scored_souvenirs = self._score_souvenirs(
            my_hero=my_hero,
            active_route=active_route,
            diff=diff,
            squad_analysis=squad_analysis,
            owned_souvenirs=owned_sv_set,
            data=data,
            convergence=convergence,
            situation=situation,
            special_build=selected_special,
            hero_profile=hero_build_profile,
        )

        # 4. 古董合成路线与散件追踪（融合特殊配装 + 局势保命/破甲调权）
        antiques_plan = self._build_antiques_plan(
            my_hero=my_hero,
            active_route=active_route,
            diff=diff,
            squad_analysis=squad_analysis,
            owned_materials=owned_mat_set,
            data=data,
            situation=situation,
            special_build=selected_special,
        )

        # 5. 技能/邪异/塔罗强化词条优先级
        augments_plan = self._build_augments_plan(
            my_hero=my_hero,
            active_route=active_route,
            diff=diff,
            data=data,
        )

        # 6. 4 阶段局内成长与出装时间轴
        phases = self._build_phases(
            my_hero=my_hero,
            active_route=active_route,
            diff=diff,
            scored_souvenirs=scored_souvenirs,
            antiques_plan=antiques_plan,
            augments_plan=augments_plan,
            data=data,
        )

        # 7. 开局前奇异交易所逐节点齿轮加点路线 + 英雄 1–18 级开局技能加点顺序
        exchange_plan = self._build_exchange_plan(
            active_route=active_route,
            diff=diff,
            upgrades_data=data.get("upgrades") or {},
            cog_budget=cog_budget,
            spent_points=spent_points,
        )
        skill_order_plan = self._build_skill_order_plan(
            my_hero=my_hero,
            active_route=active_route,
            augments_plan=augments_plan,
        )

        # 8. 首领速查（结合难度与角色定制提示）
        boss_guide = self._build_boss_guide(my_hero, active_route, diff)

        # 9. 一键复制给队友的精简构筑摘要
        share_summary = self._build_share_summary(
            my_hero=my_hero,
            squad_heroes=squad_heroes,
            diff=diff,
            route_name=ROUTES[active_route]["name_zh"],
            scored_souvenirs=scored_souvenirs,
            antiques_plan=antiques_plan,
            augments_plan=augments_plan,
            skill_order_plan=skill_order_plan,
        )

        # 10. 预计算高性价比商店散件参考榜（供商店速查与一键模拟）
        shop_top_picks = self._build_shop_reference_picks(
            my_hero=my_hero,
            active_route=active_route,
            diff=diff,
            antiques_plan=antiques_plan,
            owned_materials=owned_mat_set,
            data=data,
        )

        return {
            "patch": data.get("patch", "7.42a"),
            "difficulty": diff,
            "my_hero": self._compact_hero(my_hero),
            "squad": [self._compact_hero(h) for h in squad_heroes],
            "squad_analysis": squad_analysis,
            "routes": route_info,
            "special_builds": {
                "selected_id": selected_special["id"] if selected_special else "",
                "selected": selected_special,
                "options": special_options,
            },
            "convergence": convergence,
            "situation": situation,
            "core_souvenirs": scored_souvenirs[:10],
            "antiques_plan": antiques_plan,
            "phases": phases,
            "augments_plan": augments_plan,
            "exchange_plan": exchange_plan,
            "skill_order_plan": skill_order_plan,
            "shop_top_picks": shop_top_picks,
            "boss_guide": boss_guide,
            "playbook": THREE_MILLION_PLAYBOOK,
            "hero_meta": self._enrich_hero_meta(my_hero_id, data),
            "hero_build_profile": hero_build_profile,
            "win_pillars": CORE_WIN_PILLARS,
            "share_summary": share_summary,
        }

    @staticmethod
    def _enrich_hero_meta(my_hero_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """解析当前英雄的 300 万局专属数据速查（中文名、图标、胜率、双件组合、高胜率装备、专属 NPC 选/跳、最佳/最差队友）。"""
        raw = HERO_META_3M.get(my_hero_id)
        if not raw:
            return None
        sv_map = {s["id"]: s for s in (data.get("souvenirs") or [])}
        aq_map = {a["slug"]: a for a in (data.get("antiques") or [])}
        mat_map = data.get("materials") or {}
        heroes_map = data.get("heroes") or {}

        def _item_zh(iid: str) -> str:
            if iid in aq_map:
                return aq_map[iid]["name_zh"]
            if iid in EXTRA_SHOP_ITEMS:
                return EXTRA_SHOP_ITEMS[iid]["name_zh"]
            if iid in mat_map:
                return mat_map[iid]["name_zh"]
            return iid

        top_svs = []
        for x in raw.get("top_souvenirs") or []:
            sv = sv_map.get(x["id"]) or {}
            top_svs.append({
                "id": x["id"],
                "name_zh": sv.get("name_zh") or x["id"],
                "icon_url": sv.get("icon_url", ""),
                "wr": x["wr"],
                "delta": x["delta"],
                "chase": x.get("chase", ""),
            })
        top_pairs = []
        for x in raw.get("top_pairs") or []:
            s1, s2 = sv_map.get(x["s1"]) or {}, sv_map.get(x["s2"]) or {}
            top_pairs.append({
                "s1_id": x["s1"],
                "s2_id": x["s2"],
                "s1_zh": s1.get("name_zh") or x["s1"],
                "s2_zh": s2.get("name_zh") or x["s2"],
                "s1_icon": s1.get("icon_url", ""),
                "s2_icon": s2.get("icon_url", ""),
                "wr": x["wr"],
                "peak_dmg": x.get("peak_dmg", ""),
            })
        top_items = []
        for x in raw.get("top_items") or []:
            top_items.append({
                "id": x["id"],
                "name_zh": _item_zh(x["id"]),
                "wr": x["wr"],
                "pass_wr": x["pass_wr"],
                "pin_delta": x.get("pin_delta", 0.0),
            })
        best_allies = []
        for x in raw.get("best_allies") or []:
            ah = heroes_map.get(x["hero_id"]) or {}
            best_allies.append({"hero_id": x["hero_id"], "name_zh": ah.get("name_zh") or x["hero_id"], "delta": x["delta"]})
        worst_allies = []
        for x in raw.get("worst_allies") or []:
            ah = heroes_map.get(x["hero_id"]) or {}
            worst_allies.append({"hero_id": x["hero_id"], "name_zh": ah.get("name_zh") or x["hero_id"], "delta": x["delta"]})

        return {
            "hero_id": my_hero_id,
            "win_rate": raw.get("win_rate", ""),
            "top_souvenirs": top_svs,
            "top_pairs": top_pairs,
            "top_augments": raw.get("top_augments") or [],
            "top_items": top_items,
            "best_allies": best_allies,
            "worst_allies": worst_allies,
            "npc_take": raw.get("npc_take") or [],
            "npc_skip": raw.get("npc_skip") or [],
        }

    @staticmethod
    def _compact_hero(h: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "id": h["id"],
            "slug": h["slug"],
            "name_zh": h["name_zh"],
            "name_en": h["name_en"],
            "tier": h.get("tier", "B"),
            "roles": h.get("roles", []),
            "roles_zh": [ROLE_META.get(r, {}).get("short", r) for r in h.get("roles", [])],
            "role_tag": h.get("role_tag", ""),
            "verdict": h.get("verdict", ""),
            "pro": h.get("pro", ""),
            "con": h.get("con", ""),
            "blurb": h.get("blurb", ""),
            "primary_attr": h.get("primary_attr", ""),
            "unlock_label": h.get("unlock_label", ""),
            "unlock_cost": h.get("unlock_cost", 0),
            "wave": h.get("wave", "launch"),
            "image": h.get("portrait_url", ""),
            "icon": h.get("icon_url", ""),
            "abilities": h.get("abilities", []),
        }

    # ------------------------------------------------------------------
    # 1. 4 人小队职能诊断
    # ------------------------------------------------------------------
    def _analyze_squad(
        self,
        my_hero: Dict[str, Any],
        squad_heroes: List[Dict[str, Any]],
        diff: Dict[str, Any],
        preset_squads: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        role_keys = ("frontline", "wave", "boss", "support")
        role_counts = {k: 0 for k in role_keys}
        role_members: Dict[str, List[str]] = {k: [] for k in role_keys}

        for h in squad_heroes:
            for r in h.get("roles") or []:
                if r in role_counts:
                    role_counts[r] += 1
                    role_members[r].append(h["name_zh"])

        missing_roles: List[Dict[str, Any]] = []
        for k in role_keys:
            if role_counts[k] == 0:
                sev = "high" if (k in ("frontline", "boss") or (k == "support" and diff["tier"] >= 2)) else "medium"
                missing_roles.append({
                    "role": k,
                    "name_zh": ROLE_META[k]["name_zh"],
                    "severity": sev,
                    "desc": ROLE_META[k]["desc"],
                    "fix": self._missing_role_fix(k, diff),
                })

        covered = sum(1 for k in role_keys if role_counts[k] > 0)
        tier_avg = sum({"S": 4, "A": 3, "B": 2, "C": 1}.get(h.get("tier", "B"), 2) for h in squad_heroes) / max(1, len(squad_heroes))

        if len(squad_heroes) == 1:
            grade = my_hero.get("tier", "A")
            verdict_text = f"单人/单核视角 · {my_hero['tier']} 级英雄"
            verdict_tone = "good" if grade in ("S", "A") else "mid"
        elif covered == 4 and tier_avg >= 2.8:
            grade = "S"
            verdict_text = "四职能齐备 · 黄金冲层阵容"
            verdict_tone = "good"
        elif covered >= 3:
            grade = "A"
            verdict_text = "阵容扎实 · 略补短板即可稳通"
            verdict_tone = "good"
        elif covered == 2:
            grade = "B"
            verdict_text = "职能偏科 · 需靠纪念品与古董补齐"
            verdict_tone = "mid"
        else:
            grade = "C"
            verdict_text = "高压脆皮/缺核阵 · 高难易翻车"
            verdict_tone = "warn"

        tactical_notes: List[str] = []
        if my_hero.get("verdict"):
            tactical_notes.append(f"【本英雄定位】{my_hero['name_zh']}（{my_hero.get('tier', 'B')} 级）：{my_hero['verdict']}")
        if my_hero.get("con"):
            tactical_notes.append(f"【避坑提醒】{my_hero['con']}")
        if diff["tier"] >= 3:
            tactical_notes.append(f"【{diff['short_zh']}难度机制】{diff['note']}")
        if role_counts["frontline"] == 0 and len(squad_heroes) >= 2:
            tactical_notes.append("【阵型预警】队内缺少专职前排，全队务必优先补 1 件护甲/吸血/位移（如原力靴、巨人之戒），拉扯清怪勿站桩。")
        if role_counts["support"] == 0 and diff["tier"] >= 2 and len(squad_heroes) >= 2:
            tactical_notes.append("【续航预警】戏子难度以上神龛回血削弱，且队内无专职辅助，请尽早拿吸血或回蓝/回血纪念品。")
        if role_counts["boss"] == 0 and len(squad_heroes) >= 2:
            tactical_notes.append("【打王预警】队内缺少高单点打王核，面对 150,000 血 / 73.5 万物理等效血量（魔抗仅 35%）的科里奥克奇易拖入多轮机制，建议优先出魔伤/破甲古董。")
        elif len(squad_heroes) >= 2:
            magic_boss_ids = {"muerta", "sniper", "lina", "invoker", "venomancer", "shredder", "dark_seer", "arc_warden", "void_spirit", "crystal_maiden"}
            if not any(h["id"] in magic_boss_ids for h in squad_heroes):
                tactical_notes.append("【300万局打王提示】科里奥克奇物理等效血量 73.5 万、魔抗仅 35%（魔伤快 3 倍），当前纯物理偏重，务必补雷锤/胸针/三叉戟等混伤装！")

        # 300万局英雄专属队友契合度提示
        hmeta_sq = HERO_META_3M.get(my_hero["id"])
        if hmeta_sq and len(squad_heroes) >= 2:
            ally_by_id = {h["id"]: h["name_zh"] for h in squad_heroes if h["id"] != my_hero["id"]}
            for ba in hmeta_sq.get("best_allies") or []:
                if ba["hero_id"] in ally_by_id and ba["delta"] >= 5.0:
                    tactical_notes.insert(0, f"【🤝 300万局绝配队友】{my_hero['name_zh']} 与「{ally_by_id[ba['hero_id']]}」同队胜率 +{ba['delta']:.1f}%！")
                    break
            for wa in hmeta_sq.get("worst_allies") or []:
                if wa["hero_id"] in ally_by_id and wa["delta"] <= -6.0:
                    tactical_notes.append(f"【⚠ 队友兼容提醒】{my_hero['name_zh']} 与「{ally_by_id[wa['hero_id']]}」同队数据偏低（{wa['delta']:.1f}%），注意分工补齐短板。")
                    break

        teammates = []
        for h in squad_heroes:
            teammates.append({
                "id": h["id"],
                "name_zh": h["name_zh"],
                "tier": h.get("tier", "B"),
                "is_me": h["id"] == my_hero["id"],
                "roles": h.get("roles", []),
                "roles_zh": [ROLE_META.get(r, {}).get("short", r) for r in h.get("roles", [])],
                "image": h.get("portrait_url", ""),
                "verdict": h.get("verdict", ""),
            })

        role_bars = [
            {
                "key": k,
                "label": ROLE_META[k]["name_zh"],
                "count": role_counts[k],
                "members": role_members[k],
                "pct": min(100, role_counts[k] * 50),
                "ok": role_counts[k] > 0,
            }
            for k in role_keys
        ]

        return {
            "grade": grade,
            "verdict_text": verdict_text,
            "verdict_tone": verdict_tone,
            "role_counts": role_counts,
            "role_bars": role_bars,
            "missing_roles": missing_roles,
            "tactical_notes": tactical_notes[:5],
            "teammates": teammates,
            "preset_squads": preset_squads[:4],
        }

    @staticmethod
    def _missing_role_fix(role: str, diff: Dict[str, Any]) -> str:
        if role == "frontline":
            return "建议队伍中偏肉英雄或自己补 1–2 件生存古董（巨人之戒/牛头人角/护甲装），接怪拉开面向。"
        if role == "wave":
            return "优先抢范围清怪纪念品与分裂/法术 AOE 强化，避免小怪滚雪球淹没场地。"
        if role == "boss":
            return "针对科里奥克奇 65 高甲，提前合成破甲/高单点古董（弩炮/三叉戟/卡兰达等）并堆单体倍率词条。"
        return f"当前为{diff['short_zh']}难度，务必通过吸血、护盾、回蓝散件或治疗类纪念品弥补续航。"

    # ------------------------------------------------------------------
    # 2. 流派路线渐进收束（从第 1 件饰品/纪念品开始，按已拿构筑证据逐步锁定）
    # ------------------------------------------------------------------
    def _pick_route(
        self,
        my_hero: Dict[str, Any],
        squad_analysis: Dict[str, Any],
        diff: Dict[str, Any],
        requested_route: str = "auto",
        owned_souvenirs: Optional[List[str]] = None,
        owned_materials: Optional[List[str]] = None,
        owned_augments: Optional[List[str]] = None,
        data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        # A) 先验分（刻意保持柔和，不在 0 件纪念品时强行锁死单一流派）
        prior = {"attack": 12.0, "spell": 12.0, "cooldown": 12.0, "survival": 12.0}
        rec_paths = my_hero.get("recommended_paths") or []
        for idx, p in enumerate(rec_paths):
            mapped = PATH_TO_ROUTE.get(str(p).lower())
            if mapped:
                prior[mapped] += max(4.0, 11.0 - idx * 3.0)

        attr = my_hero.get("primary_attr", "")
        if attr == "agi":
            prior["attack"] += 5.0
        elif attr == "int":
            prior["spell"] += 5.0
            prior["cooldown"] += 3.0
        elif attr == "str":
            prior["survival"] += 4.5

        roles = set(my_hero.get("roles") or [])
        if "frontline" in roles:
            prior["survival"] += 6.0
        if "support" in roles:
            prior["cooldown"] += 5.0
            prior["survival"] += 5.0
        if "wave" in roles:
            prior["spell"] += 4.0
        if "boss" in roles:
            prior["attack"] += 4.0

        rc = squad_analysis["role_counts"]
        if rc["frontline"] == 0 and ("frontline" in roles or attr == "str"):
            prior["survival"] += 5.0
        if rc["boss"] == 0 and ("boss" in roles or attr == "agi"):
            prior["attack"] += 4.0

        # B) 局内构筑证据累加（已拿纪念品权重最高，其次强化词条与装备散件）
        evidence = {"attack": 0.0, "spell": 0.0, "cooldown": 0.0, "survival": 0.0}
        sv_count = 0
        aug_count = 0
        mat_count = 0
        evidence_tags: List[str] = []

        if data:
            sv_map = {s["id"]: s for s in data.get("souvenirs") or []}
            for sid in owned_souvenirs or []:
                s = sv_map.get(sid)
                if not s:
                    continue
                sv_count += 1
                mult = 1.45 if (s.get("only_hero") == my_hero["id"]) else 1.0
                for rk in ("attack", "spell", "cooldown", "survival"):
                    rw = ROUTES[rk]["souvenir_tags"]
                    for t in s.get("tags") or []:
                        if rw.get(t, 0) > 0:
                            evidence[rk] += rw[t] * 7.5 * mult
                evidence_tags.append(s["name_zh"])

            aug_map = {a["id"]: a for a in data.get("augments") or []}
            for aid in owned_augments or []:
                ag = aug_map.get(aid)
                if not ag:
                    continue
                aug_count += 1
                for rk in ("attack", "spell", "cooldown", "survival"):
                    rw = ROUTES[rk]["augment_tags"]
                    for t in ag.get("tags") or []:
                        if rw.get(t, 0) > 0:
                            evidence[rk] += rw[t] * 4.5

            # 已持有装备散件通过反查古董角色提供辅助收束信号
            rev_idx = self._build_reverse_recipe_index(data)
            aq_role_map = {a["slug"]: a.get("role", "hybrid") for a in data.get("antiques") or []}
            for mid in owned_materials or []:
                links = rev_idx.get(mid) or []
                if not links and mid not in aq_role_map:
                    continue
                mat_count += 1
                roles_hit = [aq_role_map[asl] for asl, _ in links[:2] if asl in aq_role_map]
                if mid in aq_role_map:
                    roles_hit.append(aq_role_map[mid])
                for arole in roles_hit:
                    for rk in ("attack", "spell", "cooldown", "survival"):
                        w = ROUTES[rk]["antique_roles"].get(arole, 0.0)
                        if w >= 1.5:
                            evidence[rk] += w * 2.4

        # 综合得分 = 先验 + 局内证据
        scores = {rk: round(prior[rk] + evidence[rk], 2) for rk in ("attack", "spell", "cooldown", "survival")}
        recommended = max(scores.items(), key=lambda kv: kv[1])[0]
        manual_lock = requested_route in ("attack", "spell", "cooldown", "survival")
        selected = requested_route if manual_lock else recommended

        # 计算流派收束阶段与 4 流派后验概率分布
        effective_ev = sv_count + aug_count * 0.5 + min(2.0, mat_count * 0.35)
        total_sc = sum(max(1.0, v) for v in scores.values())
        probs = {rk: int(round(100.0 * max(1.0, scores[rk]) / total_sc)) for rk in ("attack", "spell", "cooldown", "survival")}
        # 修正四舍五入误差保证总和 = 100
        diff_100 = 100 - sum(probs.values())
        probs[selected] = max(1, probs[selected] + diff_100)

        short_names = {"attack": "物理", "spell": "法术", "cooldown": "冷却", "survival": "生存"}
        if manual_lock:
            conv_stage, conv_zh, lock_pct = "manual", "手动锁定", 100
            conv_summary = f"已手动锁定「{short_names[selected]}」流派"
        elif effective_ev < 0.8:
            conv_stage, conv_zh, lock_pct = "open", "探索期", 0
            conv_summary = "尚未拿首件核心饰品 · 多流派开放，遇高上限核心纪念品再定方向"
        elif effective_ev < 1.8:
            conv_stage, conv_zh, lock_pct = "leaning", "初现方向", min(60, max(38, probs[selected] + 12))
            conv_summary = f"由首件构筑向「{short_names[selected]}」倾斜（{lock_pct}%），遇超模专属仍可转阵"
        elif effective_ev < 2.9:
            conv_stage, conv_zh, lock_pct = "converging", "流派收束", min(86, max(68, probs[selected] + 22))
            conv_summary = f"已向「{short_names[selected]}」明显收束（{lock_pct}%），优先抢同流派协同件"
        else:
            conv_stage, conv_zh, lock_pct = "locked", "核心定型", min(98, max(88, probs[selected] + 28))
            conv_summary = f"「{short_names[selected]}」构筑已定型（{lock_pct}%），专注古董成品与短板补齐"

        convergence = {
            "stage": conv_stage,
            "stage_zh": conv_zh,
            "lock_pct": int(lock_pct),
            "evidence_count": sv_count + aug_count,
            "souvenir_count": sv_count,
            "material_count": mat_count,
            "summary": conv_summary,
            "evidence_names": evidence_tags[:4],
            "route_probs": [
                {"id": rk, "short": short_names[rk], "pct": probs[rk], "is_selected": rk == selected}
                for rk in sorted(("attack", "spell", "cooldown", "survival"), key=lambda k: probs[k], reverse=True)
            ],
        }

        return {
            "selected": selected,
            "recommended": recommended,
            "selected_name_zh": ROUTES[selected]["name_zh"],
            "blurb_zh": conv_summary if not manual_lock else ROUTES[selected]["blurb_zh"],
            "convergence": convergence,
            "options": [
                {
                    "id": k,
                    "name_zh": ROUTES[k]["name_zh"],
                    "short_zh": short_names[k],
                    "pct": probs[k],
                    "is_recommended": k == recommended,
                    "is_selected": k == selected,
                    "score": round(scores[k], 1),
                }
                for k in ("attack", "spell", "cooldown", "survival")
            ],
        }

    # ------------------------------------------------------------------
    # 2.5 当前实时局势判断引擎（输出 vs 保命失衡 / 残命买命危急 / 65甲破甲缺口）
    # ------------------------------------------------------------------
    def _assess_situation(
        self,
        my_hero: Dict[str, Any],
        squad_analysis: Dict[str, Any],
        diff: Dict[str, Any],
        active_route: str,
        convergence: Dict[str, Any],
        act: int,
        current_gold: int,
        lives_left: int,
        hp_pct: int,
        owned_souvenirs: List[str],
        owned_materials: List[str],
        owned_augments: List[str],
        data: Dict[str, Any],
    ) -> Dict[str, Any]:
        sv_map = {s["id"]: s for s in data.get("souvenirs") or []}
        aq_map = {a["slug"]: a for a in data.get("antiques") or []}
        buyback_gold = int(diff["buyback_gold"])

        offense_picks = 0
        defense_picks = 0
        has_armor_pierce = False

        for sid in owned_souvenirs:
            s = sv_map.get(sid)
            if not s:
                continue
            ts = set(s.get("tags") or [])
            if ts & {"Attack", "Damage", "Spell", "Crit", "Area"}:
                offense_picks += 1
            if ts & {"Survival", "Healing", "Defense", "Mobility"}:
                defense_picks += 1

        for mid in owned_materials:
            aq = aq_map.get(mid)
            if aq:
                if aq.get("role") in ("defense", "mobility", "support"):
                    defense_picks += 1
                elif aq.get("role") in ("weapon", "caster"):
                    offense_picks += 1
                if mid in ("watchers-gaze", "ballista", "trident", "khanda", "devils-will"):
                    has_armor_pierce = True
            elif mid in ("desolator", "broadsword", "crystalys", "mithril-hammer"):
                if mid == "desolator":
                    has_armor_pierce = True
            elif mid in ("vanguard", "cloak", "chainmail", "ring-of-health", "vampire-fangs", "force-staff", "glimmer-cape", "solar-crest"):
                defense_picks += 1

        # 买命危急度判定
        if lives_left == 0 and current_gold < buyback_gold:
            buyback_danger = "critical"
        elif (lives_left <= 1 or act >= 2 or diff["tier"] >= 3) and current_gold < buyback_gold:
            buyback_danger = "warn"
        else:
            buyback_danger = "safe"

        # 计算动态反向调权参数
        survival_delta = 0.0
        offense_delta = 0.0
        eldritch_penalty = 0.0
        armor_pierce_bonus = 0.0
        buyback_strict_mult = 1.0
        alerts: List[str] = []

        # 1) 残命 / 缺买命金 → 生存最高优先级，压制扣血邪异
        if buyback_danger == "critical":
            survival_delta += 22.0
            eldritch_penalty -= 18.0
            buyback_strict_mult = 1.15
            alerts.append(f"0 命且缺买命金（差 {buyback_gold - current_gold} 金），死即中发条诅咒扣 30% 血上限！")
        elif lives_left == 0:
            survival_delta += 16.0
            eldritch_penalty -= 12.0
            buyback_strict_mult = 1.05
            alerts.append("已无免费复活，保命与守住买命金为第一要务")
        elif lives_left == 1 and diff["tier"] >= 3:
            survival_delta += 9.0
            alerts.append("仅剩 1 条免费命，优先补 1 件保命/吸血")

        # 2) 输出溢出但 0 保命（经典玻璃大炮暴毙陷阱）
        glass_cannon = (offense_picks >= 2 and defense_picks == 0 and (act >= 2 or diff["tier"] >= 3))
        if glass_cannon:
            survival_delta += 16.0
            eldritch_penalty -= 10.0
            alerts.append(f"已拿 {offense_picks} 输出但 0 保命，极易被邪异首领秒杀")
        elif squad_analysis["role_counts"]["support"] == 0 and defense_picks == 0 and act >= 2:
            survival_delta += 10.0
            alerts.append("队内无专职续航，建议尽快补吸血/护盾")

        # 3) 保命够但缺输出 / 逼近终局 65 甲科里奥克奇缺破甲
        need_armor_pierce = (act >= 2 and active_route == "attack" and not has_armor_pierce)
        if need_armor_pierce:
            armor_pierce_bonus += 12.0
            offense_delta += 6.0
            alerts.append("终局王 65 护甲（物理等效 73.5 万血 / 魔抗仅 35%），物理流优先补守卫之眼/雷锤/胸针/三叉戟破甲混伤")
        elif defense_picks >= 2 and offense_picks == 0:
            offense_delta += 12.0
            alerts.append("保命已稳但输出不足，接下来全拿伤害与冷却倍率")

        # 4) 300万局防货架污染检测：统计当前持有的散件同时分散在多少件「未成型」大件配方中
        raw_owned_mats = [m for m in owned_materials if m not in aq_map and m not in EXTRA_SHOP_ITEMS]
        partial_recipes: Set[str] = set()
        if raw_owned_mats:
            raw_set = set(raw_owned_mats)
            owned_set_all = set(owned_materials)
            for aq in data.get("antiques") or []:
                sl = aq["slug"]
                if sl in owned_set_all:
                    continue
                recs = aq.get("recipes") or []
                if recs:
                    ings = {i["id"] if isinstance(i, dict) else str(i) for i in (recs[0].get("ingredients") or [])}
                    if ings & raw_set:
                        partial_recipes.add(f"aq:{sl}")
            for ex_id, ex in EXTRA_SHOP_ITEMS.items():
                if ex_id in owned_set_all or not ex.get("core_tree"):
                    continue
                ings = set(ex.get("ingredients") or [])
                if ings & raw_set:
                    partial_recipes.add(f"std:{ex_id}")
        shop_flooding_count = len(partial_recipes)
        if shop_flooding_count >= 3:
            alerts.append(f"⚠ 防货架污染：散件同时分散在 {shop_flooding_count} 件未成型大件中，会稀释高阶商店货池！专注先合完 1 件")
        elif act == 1 and current_gold >= 1600 and lives_left >= 1 and buyback_danger == "safe":
            alerts.append("📊 一幕别攒钱（首领1前花掉提战力进终王率 +12%），付费刷新留给第 3 幕末 2 店")

        # 生成一眼看懂的局势状态标签 & 当前第一优先级指令
        if buyback_danger == "critical":
            status_tag, tone = "🔴 残命缺买命金", "warn"
            priority_cmd = f"严禁乱刷 · 留 {buyback_gold} 金买命 + 抢保命"
        elif glass_cannon or (lives_left == 0 and defense_picks == 0):
            status_tag, tone = "🟡 输出够·极缺保命", "mid"
            priority_cmd = "优先补吸血 / 魔免 / 位移防暴毙"
        elif need_armor_pierce and act == 3:
            status_tag, tone = "🟡 终局缺破甲", "mid"
            priority_cmd = "优先破甲/混伤古董打 65 甲科里奥克奇"
        elif convergence["stage"] == "open":
            status_tag, tone = "🟣 探索期·等首件定调", "purple"
            priority_cmd = "首件三选一优先拿高上限专属定流派"
        elif buyback_danger == "warn":
            status_tag, tone = "🟡 钱紧·守买命线", "mid"
            priority_cmd = f"留足 {buyback_gold} 金再考虑花钱刷新商店"
        else:
            status_tag, tone = f"🟢 节奏顺畅·{convergence['stage_zh']}", "good"
            priority_cmd = f"沿「{ROUTES[active_route]['name_zh'].split('/')[0].strip()}」收束冲核心古董"

        return {
            "status_tag": status_tag,
            "tone": tone,
            "priority_cmd": priority_cmd,
            "alerts": alerts[:3],
            "metrics": {
                "lives_left": lives_left,
                "gold": current_gold,
                "buyback_gold": buyback_gold,
                "act": act,
                "hp_pct": hp_pct,
                "offense_picks": offense_picks,
                "defense_picks": defense_picks,
                "buyback_danger": buyback_danger,
                "shop_flooding_count": shop_flooding_count,
            },
            "modifiers": {
                "survival_delta": round(survival_delta, 1),
                "offense_delta": round(offense_delta, 1),
                "eldritch_penalty": round(eldritch_penalty, 1),
                "armor_pierce_bonus": round(armor_pierce_bonus, 1),
                "buyback_strict_mult": buyback_strict_mult,
            },
        }

    # ------------------------------------------------------------------
    # 3. 纪念品（Souvenirs）动态评分（融合流派渐进收束 + 实时局势调权）
    # ------------------------------------------------------------------
    def _score_souvenirs(
        self,
        my_hero: Dict[str, Any],
        active_route: str,
        diff: Dict[str, Any],
        squad_analysis: Dict[str, Any],
        owned_souvenirs: Set[str],
        data: Dict[str, Any],
        convergence: Optional[Dict[str, Any]] = None,
        situation: Optional[Dict[str, Any]] = None,
        special_build: Optional[Dict[str, Any]] = None,
        hero_profile: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        hid = my_hero["id"]
        sig_slugs = {it.get("slug") for it in (my_hero.get("signature_souvenirs") or []) if it.get("slug")}
        sb_sv_ids = set((special_build or {}).get("core_souvenirs") or [])
        sb_name = str((special_build or {}).get("name") or "")
        outlier_map = DATA_BACKED_SOUVENIR_OUTLIERS.get(hid) or {}
        hmeta = HERO_META_3M.get(hid) or {}
        meta_top_sv = {x["id"]: (idx + 1, x) for idx, x in enumerate(hmeta.get("top_souvenirs") or [])}
        sv_zh_lookup = {s["id"]: s["name_zh"] for s in (data.get("souvenirs") or [])}
        # 实时双纪念品组合触发器：已持有组合中的一件时，另一件立刻飙升为 S+ 闭眼必拿！
        pair_partner_map: Dict[str, Tuple[str, str, str]] = {}
        for pr in hmeta.get("top_pairs") or []:
            s1, s2 = pr["s1"], pr["s2"]
            if s1 in owned_souvenirs and s2 not in owned_souvenirs:
                pair_partner_map[s2] = (sv_zh_lookup.get(s1, s1), pr["wr"], pr.get("peak_dmg", ""))
            elif s2 in owned_souvenirs and s1 not in owned_souvenirs:
                pair_partner_map[s1] = (sv_zh_lookup.get(s2, s2), pr["wr"], pr.get("peak_dmg", ""))
        route_weights = ROUTES[active_route]["souvenir_tags"]
        sv_augs_by_id = data.get("souvenir_augments") or {}
        rc = squad_analysis["role_counts"]
        lock_ratio = (float((convergence or {}).get("lock_pct", 50)) / 100.0)
        mods = (situation or {}).get("modifiers") or {}
        surv_delta = float(mods.get("survival_delta", 0.0))
        off_delta = float(mods.get("offense_delta", 0.0))

        results: List[Dict[str, Any]] = []
        for s in data.get("souvenirs") or []:
            pool_type = s.get("pool_type", "flex")
            only_hero = s.get("only_hero")
            main_heroes = s.get("main_heroes") or []
            flex_heroes = s.get("flex_heroes") or []

            # 过滤其他英雄的专属纪念品
            if only_hero and only_hero != hid:
                continue

            in_main = hid in main_heroes
            in_flex = hid in flex_heroes
            is_exclusive = only_hero == hid
            is_sig = s.get("slug") in sig_slugs

            if not (is_exclusive or in_main or in_flex or pool_type == "universal_flex" or s["id"] in sb_sv_ids or s["id"] in outlier_map or s["id"] in meta_top_sv or s["id"] in pair_partner_map):
                continue

            score = 36.0
            reasons: List[str] = []

            if s["id"] in pair_partner_map:
                p_zh, p_wr, p_dmg = pair_partner_map[s["id"]]
                score += 24.0
                reasons.insert(0, f"🔥 300万局神级双件：配已持有「{p_zh}」胜率飙至 {p_wr}（峰伤 {p_dmg}）！")

            if s["id"] in meta_top_sv:
                m_rank, m_info = meta_top_sv[s["id"]]
                m_delta = float(m_info.get("delta", 0.0))
                score += min(22.0, max(7.0, 6.0 + m_delta * 0.65))
                reasons.insert(0, f"📊 300万局开局Top{m_rank}：胜率 {m_info['wr']}（+{m_delta:.1f}%）")

            if s["id"] in outlier_map:
                out_bonus, out_reason = outlier_map[s["id"]]
                # 若已在 meta_top_sv 中加过分，仅补足差额避免重复叠满
                if s["id"] not in meta_top_sv:
                    score += out_bonus
                else:
                    score += max(6.0, out_bonus * 0.4)
                reasons.insert(0, out_reason)

            if s["id"] in sb_sv_ids:
                score += 24.0
                reasons.insert(0, f"🔥 特殊配装「{sb_name[:10]}」核心纪念品")

            if is_exclusive:
                score += 28.0 if lock_ratio < 0.3 else 25.0
                reasons.append("英雄专属定调核" if lock_ratio < 0.3 else "英雄专属质变")
            elif in_main:
                score += 17.0
                reasons.append("本英雄主池核心")
            elif in_flex:
                score += 9.0
                reasons.append("适配灵活池")

            if is_sig:
                score += 15.0
                reasons.append("高胜率招牌推荐")

            # 首件纪念品定路线协同加成：一旦第 1 件纪念品已定路线，后续协同纪念品大幅加权！
            sv_rt = (hero_profile or {}).get("active_souvenir_route")
            if sv_rt:
                synergy_ids = {
                    x["id"] for x in (((hero_profile or {}).get("core_souvenirs") or {}).get("shared") or [])
                    if x.get("id")
                }
                if s["id"] in synergy_ids:
                    score += 16.0
                    reasons.insert(0, f"🔥 高度协同「{sv_rt['route_name']}」（围绕「{sv_rt['anchor_souvenir_name']}」）")

            tags = s.get("tags") or []
            # 渐进收束核心：探索期（lock_ratio=0）允许所有本英雄可行流派竞争，收束后大幅强化同流派协同！
            if lock_ratio < 0.25:
                # 探索期：取该纪念品在所有 4 条流派中的最高契合度，不提前压死其他可行路线
                best_tag_bonus = 0.0
                best_rk = active_route
                for rk in ("attack", "spell", "cooldown", "survival"):
                    tb = sum(ROUTES[rk]["souvenir_tags"].get(t, 0.0) * 4.2 for t in tags)
                    if tb > best_tag_bonus:
                        best_tag_bonus = tb
                        best_rk = rk
                score += min(18.0, best_tag_bonus)
                if best_tag_bonus >= 8.0:
                    short_r = {"attack": "物理", "spell": "法术", "cooldown": "冷却", "survival": "生存"}[best_rk]
                    reasons.append(f"可开启「{short_r}」流派")
            else:
                tag_bonus = 0.0
                matched_tags = []
                for t in tags:
                    w = route_weights.get(t, 0.0)
                    if w > 0:
                        tag_bonus += w * (4.2 + 3.0 * lock_ratio)
                        matched_tags.append(TAG_ZH.get(t, t))
                if tag_bonus > 0:
                    score += min(28.0, tag_bonus)
                    reasons.append(f"高度契合已收束流派({'/'.join(matched_tags[:2])})")
                elif lock_ratio >= 0.65 and not is_exclusive:
                    # 流派已明显收束时，非同向普通纪念品降权
                    score -= 9.0 * lock_ratio
                    reasons.append("偏离当前已收束流派")

            # 实时局势反向调权（残命/玻璃大炮强抬保命，缺输出抬伤害）
            is_surv_tag = any(t in ("Survival", "Healing", "Defense", "Mobility") for t in tags)
            is_off_tag = any(t in ("Attack", "Damage", "Spell", "Crit", "Area") for t in tags)
            if is_surv_tag:
                surv_add = (diff["survival_weight"] - 0.9) * 12.0 + surv_delta * 0.85
                if rc["support"] == 0 or rc["frontline"] == 0:
                    surv_add += 4.0
                if surv_add > 2.0:
                    score += min(22.0, surv_add)
                    if surv_delta >= 10.0:
                        reasons.insert(0, "当前局势急需保命/续航！")
                    else:
                        reasons.append(f"{diff['short_zh']}难度保命加分")
            if is_off_tag and off_delta > 0:
                score += min(12.0, off_delta * 0.8)
                reasons.append("局势补强输出")

            norm_score = min(99.0, max(18.0, round(score, 1)))
            grade, verdict_tag = _score_to_grade(norm_score)

            paired_augs = []
            for aid in s.get("augment_ids") or []:
                sa = sv_augs_by_id.get(aid)
                if sa:
                    paired_augs.append({
                        "id": aid,
                        "name": sa.get("name", ""),
                        "effect": sa.get("effect", ""),
                    })

            results.append({
                "id": s["id"],
                "slug": s["slug"],
                "name_zh": s["name_zh"],
                "name_en": s["name_en"],
                "pool_type": pool_type,
                "pool_label": "英雄专属" if is_exclusive else ("主池核心" if in_main else "通用灵活"),
                "is_exclusive": is_exclusive,
                "is_signature": is_sig,
                "owned": s["id"] in owned_souvenirs,
                "summary": s.get("summary") or s.get("description", ""),
                "description": s.get("description", ""),
                "tags": tags,
                "tags_zh": _tag_zh_list(tags),
                "icon_url": s.get("icon_url", ""),
                "score": norm_score,
                "grade": grade,
                "verdict_tag": verdict_tag,
                "reasons": reasons[:3],
                "paired_augments": paired_augs,
            })

        results.sort(key=lambda x: (x["score"], x["is_exclusive"], x["is_signature"]), reverse=True)
        return results

    # ------------------------------------------------------------------
    # 4. 古董（Antiques）合成路线与散件追踪（融合实时局势保命/破甲调权）
    # ------------------------------------------------------------------
    def _build_antiques_plan(
        self,
        my_hero: Dict[str, Any],
        active_route: str,
        diff: Dict[str, Any],
        squad_analysis: Dict[str, Any],
        owned_materials: Set[str],
        data: Dict[str, Any],
        situation: Optional[Dict[str, Any]] = None,
        special_build: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        hid = my_hero["id"]
        materials_map = data.get("materials") or {}
        role_weights = ROUTES[active_route]["antique_roles"]
        rc = squad_analysis["role_counts"]
        mods = (situation or {}).get("modifiers") or {}
        surv_delta = float(mods.get("survival_delta", 0.0))
        ap_bonus = float(mods.get("armor_pierce_bonus", 0.0))
        sb_aq_slugs = list((special_build or {}).get("core_antiques") or [])
        sb_aq_set = set(sb_aq_slugs)
        sb_name = str((special_build or {}).get("name") or "")

        scored: List[Dict[str, Any]] = []
        for aq in data.get("antiques") or []:
            hero_pools = aq.get("hero_pools") or []
            in_pool = (not hero_pools) or (hid in hero_pools) or (aq["slug"] in sb_aq_set)
            if not in_pool:
                continue

            tier = aq.get("priority_tier", "B")
            role = aq.get("role", "hybrid")
            score = 34.0 + TIER_BASE_SCORE.get(tier, 12.0) + role_weights.get(role, 0.8) * 11.0
            reasons: List[str] = [f"图鉴 {tier} 级 · {ANTIQUE_ROLE_ZH.get(role, role)}"]

            if aq["slug"] in sb_aq_set:
                rank_idx = sb_aq_slugs.index(aq["slug"])
                score += max(14.0, 24.0 - rank_idx * 3.0)
                reasons.insert(0, f"🔥 特殊配装「{sb_name[:10]}」核心古董")

            if role in ("defense", "mobility", "support") and (diff["tier"] >= 4 or surv_delta >= 9.0):
                add_s = max(6.0, surv_delta * 0.75)
                score += min(18.0, add_s)
                reasons.insert(0, "局势急需保命/机动容错！" if surv_delta >= 12.0 else f"{diff['short_zh']}难度防暴毙")
            if ap_bonus > 0 and aq["slug"] in ("watchers-gaze", "ballista", "trident", "khanda"):
                score += ap_bonus
                reasons.insert(0, "破甲/混伤专克 65 护甲终局王")
            if role in ("weapon", "hybrid") and rc["boss"] == 0:
                score += 5.0
                reasons.append("补足队伍打王单点")

            # 解析最优合成配方并结合已持有散件计算完成度
            recipes_out = []
            best_completion = 0.0
            best_remaining_cost = aq.get("item_cost", 0)
            for rec in aq.get("recipes") or []:
                ings = []
                owned_cnt = 0
                rem_cost = int(rec.get("recipeCost", 0))
                for ing_id in rec.get("ingredients") or []:
                    mat = materials_map.get(ing_id) or {}
                    is_owned = ing_id in owned_materials
                    if is_owned:
                        owned_cnt += 1
                    else:
                        rem_cost += int(mat.get("cost", 0))
                    ings.append({
                        "id": ing_id,
                        "name_zh": mat.get("name_zh", ing_id),
                        "name_en": mat.get("name_en", ""),
                        "cost": int(mat.get("cost", 0)),
                        "icon_url": mat.get("icon_url", ""),
                        "owned": is_owned,
                    })
                total_ings = max(1, len(ings))
                comp_pct = round(100.0 * owned_cnt / total_ings, 1)
                if comp_pct > best_completion or (comp_pct == best_completion and rem_cost < best_remaining_cost):
                    best_completion = comp_pct
                    best_remaining_cost = rem_cost
                recipes_out.append({
                    "ingredients": ings,
                    "recipe_cost": int(rec.get("recipeCost", 0)),
                    "total_cost": int(rec.get("totalCost", aq.get("item_cost", 0))),
                    "remaining_cost": rem_cost,
                    "completion_pct": comp_pct,
                })

            # 若已持有部分散件，显著提升合成顺位提醒
            if best_completion > 0:
                score += best_completion * 0.22
                reasons.append(f"散件已完成 {int(best_completion)}%（还差 {best_remaining_cost} 金）")

            norm_score = min(99.0, max(20.0, round(score, 1)))
            grade, verdict_tag = _score_to_grade(norm_score)

            scored.append({
                "slug": aq["slug"],
                "name_zh": aq["name_zh"],
                "name_en": aq["name_en"],
                "role": role,
                "role_zh": ANTIQUE_ROLE_ZH.get(role, role),
                "priority_tier": tier,
                "priority_note": aq.get("priority_note", ""),
                "short_summary": aq.get("short_summary", ""),
                "icon_url": aq.get("icon_url", ""),
                "item_cost": aq.get("item_cost", 0),
                "stats": aq.get("stats", []),
                "effects": aq.get("effects", []),
                "recipes": recipes_out,
                "completion_pct": best_completion,
                "remaining_cost": best_remaining_cost,
                "score": norm_score,
                "grade": grade,
                "verdict_tag": verdict_tag,
                "reasons": reasons[:3],
            })

        scored.sort(key=lambda x: (x["completion_pct"] > 0, x["score"]), reverse=True)
        top_antiques = scored[:6]

        # 汇总前 6 件推荐古董用到的全部散件（供前端一键勾选「我已捡到/买到」）
        mat_freq: Dict[str, int] = {}
        for aq in top_antiques:
            for rec in aq["recipes"][:1]:
                for ing in rec["ingredients"]:
                    mat_freq[ing["id"]] = mat_freq.get(ing["id"], 0) + 1

        trackable_materials = []
        for mid, cnt in sorted(mat_freq.items(), key=lambda kv: (-kv[1], (materials_map.get(kv[0]) or {}).get("cost", 0))):
            m = materials_map.get(mid)
            if not m:
                continue
            trackable_materials.append({
                "id": mid,
                "name_zh": m["name_zh"],
                "name_en": m["name_en"],
                "cost": m.get("cost", 0),
                "icon_url": m.get("icon_url", ""),
                "used_in_count": cnt,
                "owned": mid in owned_materials,
            })

        return {
            "recommended": top_antiques,
            "all_count": len(scored),
            "trackable_materials": trackable_materials[:16],
        }

    # ------------------------------------------------------------------
    # 5. 技能 / 邪异 / 塔罗强化词条排序
    # ------------------------------------------------------------------
    def _build_augments_plan(
        self,
        my_hero: Dict[str, Any],
        active_route: str,
        diff: Dict[str, Any],
        data: Dict[str, Any],
    ) -> Dict[str, Any]:
        hid = my_hero["id"]
        sig_aug_slug = (my_hero.get("signature_augment") or {}).get("slug", "")
        route_weights = ROUTES[active_route]["augment_tags"]

        hero_augs: List[Dict[str, Any]] = []
        general_augs: List[Dict[str, Any]] = []

        for ag in data.get("augments") or []:
            cat = ag.get("category", "")
            ag_hid = ag.get("hero_id")
            if cat == "hero_skill":
                if ag_hid != hid:
                    continue
                score = 52.0 + RARITY_BONUS.get(ag.get("rarity_tier", "common"), 3.0)
                reasons = []
                if ag.get("slug") == sig_aug_slug:
                    score += 24.0
                    reasons.append("英雄招牌必抢词条")
                if "额外技能等级" in ag.get("name", "") or "冷却" in ag.get("name", ""):
                    score += 10.0
                    reasons.append("高泛用质变倍率")
                for t in ag.get("tags") or []:
                    w = route_weights.get(t, 0.0)
                    if w > 0:
                        score += w * 4.5
                norm_score = min(99.0, round(score, 1))
                grade, verdict = _score_to_grade(norm_score)
                hero_augs.append({
                    **ag,
                    "tags_zh": _tag_zh_list(ag.get("tags") or []),
                    "score": norm_score,
                    "grade": grade,
                    "verdict_tag": verdict,
                    "reasons": reasons or [f"契合 {ROUTES[active_route]['name_zh']}"],
                })
            elif cat in ("eldritch", "item_support", "tarot", "encounter"):
                if cat == "eldritch" and not diff["eldritch_active"]:
                    continue
                score = 44.0 + RARITY_BONUS.get(ag.get("rarity_tier", "common"), 3.0)
                for t in ag.get("tags") or []:
                    score += route_weights.get(t, 0.0) * 5.0
                if cat == "eldritch":
                    score += 6.0
                norm_score = min(95.0, round(score, 1))
                grade, verdict = _score_to_grade(norm_score)
                general_augs.append({
                    **ag,
                    "tags_zh": _tag_zh_list(ag.get("tags") or []),
                    "score": norm_score,
                    "grade": grade,
                    "verdict_tag": verdict,
                })

        hero_augs.sort(key=lambda x: x["score"], reverse=True)
        general_augs.sort(key=lambda x: x["score"], reverse=True)

        return {
            "hero_skill_top": hero_augs[:8],
            "general_top": general_augs[:6],
            "abilities": my_hero.get("abilities") or [],
        }

    # ------------------------------------------------------------------
    # 6. 4 阶段成长与出装时间轴（与 Deadlock 助手 4 阶段卡片体验一致）
    # ------------------------------------------------------------------
    def _build_phases(
        self,
        my_hero: Dict[str, Any],
        active_route: str,
        diff: Dict[str, Any],
        scored_souvenirs: List[Dict[str, Any]],
        antiques_plan: Dict[str, Any],
        augments_plan: Dict[str, Any],
        data: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        top_sv = scored_souvenirs
        top_aq = antiques_plan["recommended"]
        top_mats = antiques_plan["trackable_materials"]
        top_augs = augments_plan["hero_skill_top"]

        # Phase 1: 第一阶段（Act 1 · 开局清波稳血与散件铺垫）
        p1_items = []
        for s in top_sv[:2]:
            p1_items.append({
                "kind": "souvenir",
                "badge": s["pool_label"],
                "name_zh": s["name_zh"],
                "icon_url": s["icon_url"],
                "cost_label": f"{s['grade']}级",
                "reason": s["summary"][:66],
            })
        for m in top_mats[:2]:
            p1_items.append({
                "kind": "material",
                "badge": "核心散件",
                "name_zh": m["name_zh"],
                "icon_url": m["icon_url"],
                "cost_label": f"{m['cost']}金",
                "reason": f"可合成 {m['used_in_count']} 件推荐古董，开局见到直接留着",
            })
        if top_augs:
            a0 = top_augs[0]
            p1_items.append({
                "kind": "augment",
                "badge": "技能强化",
                "name_zh": a0["name"],
                "icon_url": a0["icon_url"],
                "cost_label": f"{a0['grade']}级",
                "reason": a0["description"][:66],
            })

        # Phase 2: 第二阶段（Act 2 · 核心纪念品成型与中阶古董）
        p2_items = []
        for s in top_sv[2:4]:
            p2_items.append({
                "kind": "souvenir",
                "badge": s["pool_label"],
                "name_zh": s["name_zh"],
                "icon_url": s["icon_url"],
                "cost_label": f"{s['grade']}级",
                "reason": s["summary"][:66],
            })
        for m in top_mats[2:4]:
            p2_items.append({
                "kind": "material",
                "badge": "过渡散件",
                "name_zh": m["name_zh"],
                "icon_url": m["icon_url"],
                "cost_label": f"{m['cost']}金",
                "reason": f"合成终局古董的关键组件（{m['used_in_count']}条配方共用）",
            })
        for a in top_augs[1:3]:
            p2_items.append({
                "kind": "augment",
                "badge": "技能强化",
                "name_zh": a["name"],
                "icon_url": a["icon_url"],
                "cost_label": f"{a['grade']}级",
                "reason": a["description"][:66],
            })

        # Phase 3: 第三阶段（Act 3 · 古董合成质变冲傀儡之王）
        p3_items = []
        for aq in top_aq[:3]:
            ing_names = " + ".join(i["name_zh"] for i in (aq["recipes"][0]["ingredients"] if aq["recipes"] else []))
            p3_items.append({
                "kind": "antique",
                "badge": f"古董 · {aq['role_zh']}",
                "name_zh": aq["name_zh"],
                "icon_url": aq["icon_url"],
                "cost_label": f"{aq['item_cost']}金",
                "reason": f"配方：{ing_names}｜{aq['short_summary'][:44]}",
            })
        if len(top_sv) > 4:
            s4 = top_sv[4]
            p3_items.append({
                "kind": "souvenir",
                "badge": "补强纪念品",
                "name_zh": s4["name_zh"],
                "icon_url": s4["icon_url"],
                "cost_label": f"{s4['grade']}级",
                "reason": s4["summary"][:66],
            })

        # Phase 4: 高难对策与保命备选（邪异/救人箱/防秒杀）
        p4_items = []
        def_antiques = [aq for aq in top_aq if aq["role"] in ("defense", "utility")]
        for aq in (def_antiques[:2] or top_aq[3:5]):
            p4_items.append({
                "kind": "antique",
                "badge": f"高难对策 · {aq['role_zh']}",
                "name_zh": aq["name_zh"],
                "icon_url": aq["icon_url"],
                "cost_label": f"{aq['item_cost']}金",
                "reason": aq["priority_note"][:68] or aq["short_summary"][:68],
            })
        surv_sv = [s for s in top_sv if any(t in ("Survival", "Healing", "Defense", "Mobility") for t in s["tags"])]
        for s in surv_sv[:2]:
            p4_items.append({
                "kind": "souvenir",
                "badge": "保命纪念品",
                "name_zh": s["name_zh"],
                "icon_url": s["icon_url"],
                "cost_label": f"{s['grade']}级",
                "reason": s["summary"][:66],
            })
        for ga in augments_plan["general_top"][:2]:
            p4_items.append({
                "kind": "augment",
                "badge": ga["category_zh"],
                "name_zh": ga["name"],
                "icon_url": ga["icon_url"],
                "cost_label": f"{ga['grade']}级",
                "reason": ga["description"][:66],
            })

        return [
            {
                "id": "act1",
                "title": "第一阶段 · 开局清波",
                "subtitle": "Act 1 房间与首领（潮汐 / 帕格纳 / 双噬魂鬼）",
                "items": p1_items[:5],
            },
            {
                "id": "act2",
                "title": "第二阶段 · 核心成型",
                "subtitle": "Act 2 进阶首领（巫妖 / 斯温 / 变体精灵）",
                "items": p2_items[:5],
            },
            {
                "id": "act3",
                "title": "第三阶段 · 古董质变",
                "subtitle": "Act 3 终局首领（15万血 65护甲 · 科里奥克奇）",
                "items": p3_items[:5],
            },
            {
                "id": "high_diff",
                "title": "高难反制 · 保命备选",
                "subtitle": f"{diff['short_zh']}难度邪异变身与救人箱容错方案",
                "items": p4_items[:5],
            },
        ]

    # ------------------------------------------------------------------
    # 7. 开局前推荐加点：奇异交易所逐节点齿轮顺序 + 英雄 1–18 级技能加点
    # ------------------------------------------------------------------
    @staticmethod
    def _format_node_effect(node: Dict[str, Any]) -> str:
        val = node.get("value")
        unit = str(node.get("unit") or "")
        unit_zh = {
            "gold": " 金币",
            "percent": "%",
            "slots": " 格",
            "rerolls": " 次",
            "lives": " 条命",
            "health_per_level": " 生命/级",
            "mana_per_level": " 魔法/级",
            "attributes": " 属性",
            "augments": " 个初始强化",
            "rarity": " 阶品质",
            "luck": " 幸运",
            "multiplier": " 倍率",
            "movement_speed": " 移速",
            "armor": " 护甲",
            "damage": " 攻击力",
            "attack_speed": " 攻速",
            "range": " 距离",
            "radius": " 范围",
            "items": " 强化商品",
        }.get(unit, f" {unit}" if unit else "")
        return f"+{val}{unit_zh}" if val is not None else ""

    @classmethod
    def _build_exchange_plan(
        cls,
        active_route: str,
        diff: Dict[str, Any],
        upgrades_data: Dict[str, Any],
        cog_budget: int = 200,
        spent_points: int = 0,
    ) -> Dict[str, Any]:
        branches = upgrades_data.get("branches") or []
        nodes = upgrades_data.get("nodes") or []
        meta = upgrades_data.get("meta") or {}
        first_cogs = int(meta.get("firstPointCogs", 20))
        slope = int(meta.get("cogSlope", 2))
        cog_budget = max(0, int(cog_budget))
        spent_points = max(0, int(spent_points))

        branch_by_id = {b["id"]: b for b in branches if b.get("id")}
        nodes_by_id = {n["id"]: n for n in nodes if "id" in n}

        # 分支整体偏好分（结合流派与难度）
        branch_bonus: Dict[str, float] = {}
        ranked_branches = []
        for b in branches:
            bid = b.get("id", "")
            hint = EXCHANGE_BRANCH_HINTS.get(bid, {})
            sc = 50.0
            if active_route in (hint.get("priority_routes") or []):
                sc += 16.0
            if bid == "resources":
                sc += 26.0 + diff["tier"] * 2.5
            elif bid == "shop":
                sc += 25.0
            elif bid == "power":
                sc += 20.0
            elif bid == "discounts":
                sc += 14.0 + diff["tier"] * 2.0
            elif bid == "survival":
                sc += 10.0 + diff["tier"] * 3.5 + (14.0 if active_route == "survival" else 0.0)
            elif bid == "attack":
                sc += 22.0 if active_route == "attack" else 4.0
            elif bid == "spells":
                sc += 22.0 if active_route in ("spell", "cooldown") else 4.0
            elif bid == "fortune":
                sc += 8.0 + (6.0 if diff["tier"] >= 4 else 0.0)
            branch_bonus[bid] = sc
            ranked_branches.append({
                "id": bid,
                "name": b.get("name", bid),
                "total_cost": b.get("totalCost", 0),
                "summary": b.get("summary", ""),
                "tip": hint.get("tip") or b.get("summary", ""),
                "score": round(sc, 1),
            })
        ranked_branches.sort(key=lambda x: x["score"], reverse=True)

        # 计算逐节点前瞻价值（让通向「额外初始复活 / 免费刷新 / 初始强化 / 复活降价 / 冷却缩减」的前置 1 点节点自动优先）
        def _node_base_val(n: Dict[str, Any]) -> float:
            eff = str(n.get("effectType") or "")
            bid = str(n.get("branchId") or "")
            val = EXCHANGE_EFFECT_WEIGHT.get(eff, 16.0)
            val += (branch_bonus.get(bid, 50.0) - 50.0) * 0.45
            if eff == "starting_life":
                val += 12.0 + diff["tier"] * 3.0
            elif eff == "life_cost" and diff["tier"] >= 3:
                val += 12.0
            elif eff in ("bonus_armor", "bonus_magic_resistance", "max_health_per_level") and diff["tier"] >= 4:
                val += 9.0
            elif eff in ("bonus_attack_damage", "bonus_attack_speed", "bonus_attack_range", "bonus_lifesteal") and active_route == "attack":
                val += 12.0
            elif eff in ("bonus_spell_amp", "cooldown_reduction", "bonus_aoe", "bonus_spell_lifesteal") and active_route in ("spell", "cooldown"):
                val += 12.0
            return val

        def _chain_value(nid: int, depth: int = 3) -> float:
            n = nodes_by_id.get(nid)
            if not n:
                return 0.0
            pt = max(1, int(n.get("cost", 1)))
            own = _node_base_val(n) / (pt ** 0.72)
            if depth <= 0:
                return own
            next_best = 0.0
            for nxt in n.get("nextIds") or []:
                next_best = max(next_best, _chain_value(nxt, depth - 1))
            return own + 0.55 * next_best

        # 按严格前置依赖贪心规划前 16 步开局前加点顺序
        unlocked: Set[int] = set()
        steps_out: List[Dict[str, Any]] = []
        cum_points = 0
        cum_cogs = 0
        affordable_count = 0

        def _cogs_for_points(start_pt: int, count: int) -> int:
            total = 0
            for i in range(count):
                k = start_pt + i + 1
                total += first_cogs + slope * (k - 1)
            return total

        milestone_effects = {
            "starting_life": "🔥 必冲里程碑：全队开局多 1 条命！",
            "shop_free_reroll": "🔥 必冲里程碑：商店白嫖免费刷新！",
            "starting_enchantment_scroll": "🔥 必冲里程碑：开局自带 1 个初始强化！",
            "limited_time_offer_slot": "⭐ 商店多 1 格限时特惠货位",
            "life_cost": "⭐ 买命降价 15%，高难防发条诅咒",
            "cooldown_reduction": "⭐ 常驻 5% 技能冷却缩减",
            "bonus_attack_range": "⭐ 普攻 +80 射程，拉扯走位更安逸",
            "bonus_lifesteal": "🔥 终极里程碑：常驻 8% 物理吸血",
            "bonus_spell_lifesteal": "🔥 终极里程碑：常驻 8% 技能吸血",
            "legendary_augment_chance": "⭐ 提升传说强化刷新概率",
        }

        for step_idx in range(1, 17):
            ready = [
                n for n in nodes
                if n["id"] not in unlocked and all(p in unlocked for p in (n.get("prereqIds") or []))
            ]
            if not ready:
                break
            best_node = max(ready, key=lambda n: _chain_value(n["id"], depth=3))
            pt_cost = max(1, int(best_node.get("cost", 1)))
            step_cogs = _cogs_for_points(spent_points + cum_points, pt_cost)
            cum_points += pt_cost
            cum_cogs += step_cogs
            unlocked.add(best_node["id"])

            can_afford = cum_cogs <= cog_budget
            if can_afford:
                affordable_count += 1

            bid = best_node.get("branchId", "")
            bname = (branch_by_id.get(bid) or {}).get("name", bid)
            eff = str(best_node.get("effectType") or "")
            is_milestone = (int(best_node.get("step", 1)) in (4, 5, 8)) or (eff in milestone_effects)
            reason = milestone_effects.get(eff) or f"{bname}分支前置基石（性价比高，铺垫第 4 步核心里程碑）"

            steps_out.append({
                "order": step_idx,
                "node_id": best_node["id"],
                "branch_id": bid,
                "branch_name": bname,
                "branch_step": best_node.get("step", 1),
                "name": best_node.get("name", ""),
                "effect_label": cls._format_node_effect(best_node),
                "point_cost": pt_cost,
                "cogs_cost": step_cogs,
                "cum_points": cum_points,
                "cum_cogs": cum_cogs,
                "affordable": can_afford,
                "is_milestone": is_milestone,
                "reason": reason,
            })

        used_cogs_in_budget = max((s["cum_cogs"] for s in steps_out if s["affordable"]), default=0)
        used_pts_in_budget = max((s["cum_points"] for s in steps_out if s["affordable"]), default=0)

        return {
            "cog_budget": cog_budget,
            "spent_points": spent_points,
            "affordable_steps": affordable_count,
            "affordable_points": used_pts_in_budget,
            "used_cogs": used_cogs_in_budget,
            "remaining_cogs": max(0, cog_budget - used_cogs_in_budget),
            "steps": steps_out,
            "recommended_branches": ranked_branches[:4],
            "cog_tip": (
                f"当前预算 {cog_budget} 齿轮可立刻点亮前 {affordable_count} 步（共 {used_pts_in_budget} 点、消耗 {used_cogs_in_budget} 齿轮）；"
                "齿轮单点公式为 20 + 2×(点数-1)，建议优先冲出「相关资源 s4 额外初始复活（6 点/150 齿轮）」与「商店 s4/s5 限时特惠+免费刷新」。"
            ),
        }

    @staticmethod
    def _build_skill_order_plan(
        my_hero: Dict[str, Any],
        active_route: str,
        augments_plan: Dict[str, Any],
    ) -> Dict[str, Any]:
        """生成开局英雄 1–18 级技能加点顺序（主升 / 副升 / 1级点 / 有大点大）。"""
        hid = my_hero["id"]
        abilities = my_hero.get("abilities") or []
        by_slot: Dict[str, Dict[str, Any]] = {}
        for ab in abilities:
            sl = str(ab.get("slot") or "").upper()
            if sl in ("Q", "W", "E", "R") and sl not in by_slot:
                by_slot[sl] = ab

        override = HERO_SKILL_ORDER_OVERRIDES.get(hid)
        if override:
            primary = override["primary"]
            secondary = override["secondary"]
            value_one = override["value_one"]
            tip = override["tip"]
        else:
            # 根据官方招牌强化词条对应的技能名自动推导主升技能
            sig_aug_name = ((my_hero.get("signature_augment") or {}).get("name") or "").split("·")[0].strip()
            basic_slots = [s for s in ("Q", "W", "E") if s in by_slot] or ["Q", "W", "E"]
            primary = basic_slots[0]
            if sig_aug_name:
                for s in basic_slots:
                    if sig_aug_name and sig_aug_name in (by_slot.get(s, {}).get("name") or ""):
                        primary = s
                        break
            rem = [s for s in basic_slots if s != primary]
            secondary = rem[0] if rem else "W"
            value_one = rem[1] if len(rem) > 1 else "E"
            p_name = by_slot.get(primary, {}).get("name", primary)
            s_name = by_slot.get(secondary, {}).get("name", secondary)
            v_name = by_slot.get(value_one, {}).get("name", value_one)
            tip = (
                f"依据 {my_hero['name_zh']} 招牌词条与 {ROUTES[active_route]['name_zh']} 定位："
                f"主升 {primary}（{p_name}）快速拉高清波/核心输出，副升 {secondary}（{s_name}），{value_one}（{v_name}）前期 1 级功能过渡，6/12/18 级有 R 必点。"
            )

        # 标准 Dota 2 4/4/4/3 技能点模版（1–18 级，其中 15/16/17 留给天赋或属性）
        p, s, v = primary, secondary, value_one
        # 1 级通常点最利清首波/保命的主升或副升，2 级补副升，3 级主升 2 级，4 级点 1 级功能，5 级主升 3，6 级 R，7 级主升满
        seq = [
            (1, p), (2, s), (3, p), (4, v), (5, p), (6, "R"),
            (7, p), (8, s), (9, s), (10, "T"), (11, s), (12, "R"),
            (13, v), (14, v), (15, "T"), (16, v), (17, "A"), (18, "R"),
        ]
        levels = []
        for lv, sl in seq:
            if sl == "T":
                levels.append({"level": lv, "slot": "天赋", "name": f"{lv}级天赋", "icon_url": ""})
            elif sl == "A":
                levels.append({"level": lv, "slot": "属性", "name": "全属性强化", "icon_url": ""})
            else:
                ab = by_slot.get(sl) or {}
                levels.append({
                    "level": lv,
                    "slot": sl,
                    "name": ab.get("name", sl),
                    "icon_url": ab.get("icon_url", ""),
                })

        p_ab = by_slot.get(p) or {}
        s_ab = by_slot.get(s) or {}
        v_ab = by_slot.get(v) or {}
        r_ab = by_slot.get("R") or {}

        return {
            "formula": f"主 {p}({p_ab.get('name', p)}) › 副 {s}({s_ab.get('name', s)}) › 1级 {v}({v_ab.get('name', v)}) › 有 R({r_ab.get('name', 'R')}) 点 R",
            "primary": {"slot": p, "name": p_ab.get("name", p), "icon_url": p_ab.get("icon_url", "")},
            "secondary": {"slot": s, "name": s_ab.get("name", s), "icon_url": s_ab.get("icon_url", "")},
            "value_one": {"slot": v, "name": v_ab.get("name", v), "icon_url": v_ab.get("icon_url", "")},
            "ultimate": {"slot": "R", "name": r_ab.get("name", "大招"), "icon_url": r_ab.get("icon_url", "")},
            "tip": tip,
            "levels": levels,
        }

    # ------------------------------------------------------------------
    # 7.5 商店装备性价比评估 + 是否该刷新商店决策引擎
    # ------------------------------------------------------------------
    @staticmethod
    def _build_reverse_recipe_index(data: Dict[str, Any]) -> Dict[str, List[Tuple[str, int]]]:
        """递归展开全部 27 件古董的合成树，建立 material_id -> [(antique_slug, depth), ...] 映射。"""
        mats = data.get("materials") or {}
        rev: Dict[str, Dict[str, int]] = {}

        def _walk(item_id: str, target_antique: str, depth: int, visited: Set[str]) -> None:
            if depth > 4 or item_id in visited:
                return
            visited = visited | {item_id}
            dmap = rev.setdefault(item_id, {})
            if target_antique not in dmap or depth < dmap[target_antique]:
                dmap[target_antique] = depth
            mat = mats.get(item_id)
            if mat:
                for rec in (mat.get("recipes") or [])[:1]:
                    for sub_id in rec.get("ingredients") or []:
                        _walk(sub_id, target_antique, depth + 1, visited)

        for aq in data.get("antiques") or []:
            asl = aq["slug"]
            for rec in (aq.get("recipes") or [])[:1]:
                for ing in rec.get("ingredients") or []:
                    _walk(ing, asl, 1, set())

        return {mid: sorted(tmap.items(), key=lambda kv: kv[1]) for mid, tmap in rev.items()}

    @staticmethod
    def _build_standard_reverse_index(data: Dict[str, Any]) -> Dict[str, List[Tuple[str, int]]]:
        """递归展开全部常规核心大件（黑皇杖/撒旦/大炮/强袭/雷锤/玲珑心/刷新球等），建立 material_id -> [(extra_id, depth), ...] 映射。"""
        mats = data.get("materials") or {}
        rev: Dict[str, Dict[str, int]] = {}

        def _get_sub_ings(iid: str) -> List[str]:
            if iid in mats:
                recs = mats[iid].get("recipes") or []
                return list(recs[0].get("ingredients") or []) if recs else []
            if iid in EXTRA_SHOP_ITEMS:
                return list(EXTRA_SHOP_ITEMS[iid].get("ingredients") or [])
            if iid in EXTRA_BASE_MATERIALS:
                return list(EXTRA_BASE_MATERIALS[iid].get("ingredients") or [])
            return []

        def _walk(item_id: str, target_std: str, depth: int, visited: Set[str]) -> None:
            if depth > 3 or item_id in visited:
                return
            visited = visited | {item_id}
            dmap = rev.setdefault(item_id, {})
            if target_std not in dmap or depth < dmap[target_std]:
                dmap[target_std] = depth
            for sub_id in _get_sub_ings(item_id):
                _walk(sub_id, target_std, depth + 1, visited)

        for ex_id, ex in EXTRA_SHOP_ITEMS.items():
            if not ex.get("core_tree"):
                continue
            for ing in ex.get("ingredients") or []:
                _walk(ing, ex_id, 1, {ex_id})

        return {mid: sorted(tmap.items(), key=lambda kv: kv[1]) for mid, tmap in rev.items()}

    @staticmethod
    def _item_direct_and_sub_ingredients(item_id: str, data: Dict[str, Any]) -> Set[str]:
        """返回一个成品/中间装备包含的所有下级散件 ID 集合（用于防止同列商店同时推荐成品与其自身散件重复花钱）。"""
        mats = data.get("materials") or {}
        out: Set[str] = set()

        def _walk(iid: str, depth: int) -> None:
            if depth > 3:
                return
            subs: List[str] = []
            if iid in mats:
                recs = mats[iid].get("recipes") or []
                if recs:
                    subs = list(recs[0].get("ingredients") or [])
            elif iid in EXTRA_SHOP_ITEMS:
                subs = list(EXTRA_SHOP_ITEMS[iid].get("ingredients") or [])
            elif iid in EXTRA_BASE_MATERIALS:
                subs = list(EXTRA_BASE_MATERIALS[iid].get("ingredients") or [])
            for s in subs:
                if s not in out:
                    out.add(s)
                    _walk(s, depth + 1)

        _walk(item_id, 1)
        return out

    def _score_shop_material(
        self,
        mat_id: str,
        mat: Dict[str, Any],
        price: int,
        aq_by_slug: Dict[str, Dict[str, Any]],
        all_hero_aqs: Dict[str, Dict[str, Any]],
        rev_index: Dict[str, List[Tuple[str, int]]],
        owned_mat_set: Set[str],
        act: int,
        diff: Dict[str, Any],
        active_route: str,
        top2_slugs: Optional[Set[str]] = None,
        std_rev_index: Optional[Dict[str, List[Tuple[str, int]]]] = None,
        std_core_scores: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        links = rev_index.get(mat_id) or []
        top2 = set(top2_slugs or ())
        craft_targets: List[Dict[str, Any]] = []
        best_aq_score = 0.0
        has_partial_boost = False
        hits_top2_direct = False
        hits_top2_sub = False

        for asl, depth in links:
            if asl in owned_mat_set:
                continue
            aq = aq_by_slug.get(asl) or all_hero_aqs.get(asl)
            if not aq:
                continue
            in_top2 = asl in top2
            depth_mult = 1.0 if depth == 1 else (0.84 if depth == 2 else 0.62)
            eff_sc = aq["score"] * depth_mult
            if in_top2:
                eff_sc += 8.0 if depth == 1 else 5.0
                if depth == 1:
                    hits_top2_direct = True
                elif depth == 2:
                    hits_top2_sub = True
            if aq.get("completion_pct", 0) > 0 and mat_id not in owned_mat_set:
                eff_sc += 16.0
                has_partial_boost = True
            if eff_sc > best_aq_score:
                best_aq_score = eff_sc
            craft_targets.append({
                "slug": asl,
                "name_zh": aq["name_zh"],
                "grade": aq["grade"],
                "depth": depth,
                "completion_pct": aq.get("completion_pct", 0),
                "in_top_plan": asl in aq_by_slug,
                "in_top2": in_top2,
                "category": "antique",
            })

        craft_targets.sort(key=lambda x: (x["completion_pct"] > 0, x["in_top2"], x["in_top_plan"], -x["depth"], x["completion_pct"]), reverse=True)
        reasons: List[str] = []
        is_antique_rush = False
        rush_tier = "none"
        rush_badge = ""
        item_badge = ""

        # 同时检查是否通往高优先级的常规核心大件（如已买食人魔之斧 → 秘银锤直接合黑皇杖！）
        std_targets: List[Dict[str, Any]] = []
        if std_rev_index and std_core_scores:
            for std_id, depth in (std_rev_index.get(mat_id) or []):
                if std_id in owned_mat_set:
                    continue
                st_info = std_core_scores.get(std_id)
                if not st_info:
                    continue
                std_sc = float(st_info["score"])
                has_other_owned = bool(st_info.get("owned_l1", 0) > 0) and (mat_id not in owned_mat_set)
                # 常规核心件必须契合当前局势/攻略（>=76分）或已持有同配方其他散件
                if std_sc >= 76.0 or has_other_owned:
                    std_targets.append({
                        "slug": std_id,
                        "name_zh": st_info["name_zh"],
                        "grade": st_info["grade"],
                        "depth": depth,
                        "score": std_sc,
                        "has_other_owned": has_other_owned,
                        "strategy_tag": st_info.get("strategy_tag", "攻略核心"),
                        "category": "standard",
                    })
            std_targets.sort(key=lambda x: (x["has_other_owned"], x["score"], -x["depth"]), reverse=True)

        if craft_targets:
            top_links = [t for t in craft_targets if t["in_top_plan"]]
            base = 44.0 + min(44.0, best_aq_score * 0.46)
            if hits_top2_direct:
                base += 6.0
            elif hits_top2_sub:
                base += 4.0

            if len(top_links) >= 2:
                base += 8.0
                reasons.append(f"冲古董万金油散件：可同时合成 {len(top_links)} 件核心古董（{top_links[0]['name_zh']}/{top_links[1]['name_zh']}）")
            elif top_links:
                t0 = top_links[0]
                stage_txt = "直接冲刺" if t0["depth"] == 1 else "底层散件通往"
                reasons.append(f"{stage_txt}攻略核心 {t0['grade']} 级古董「{t0['name_zh']}」")
            else:
                reasons.append(f"可合成备选古董「{craft_targets[0]['name_zh']}」")

            if has_partial_boost:
                base += 12.0
                reasons.insert(0, "🔥 冲古董关键缺口！已持有同配方散件，买下立刻逼近成品")

            # 生成明确「冲古董」标签，供游戏内 HUD 清晰标注
            if top_links and mat_id not in owned_mat_set:
                t0 = top_links[0]
                is_antique_rush = True
                if has_partial_boost:
                    rush_tier = "rush_core"
                    rush_badge = f"缺口→{t0['name_zh']}"
                elif t0["in_top2"]:
                    rush_tier = "rush_core" if t0["depth"] == 1 else "rush_sub"
                    rush_badge = f"冲古董→{t0['name_zh']}"
                else:
                    rush_tier = "rush_sub"
                    rush_badge = f"古董→{t0['name_zh']}"
        elif std_targets:
            # 不在古董合成线，但直接通往高优先级的常规核心装（如黑皇杖 / 强袭 / 撒旦 / 雷锤 / 刷新球 / 玲珑心）
            st0 = std_targets[0]
            depth_mult = 1.0 if st0["depth"] == 1 else 0.85
            base = 38.0 + min(34.0, st0["score"] * 0.38 * depth_mult)
            if st0["has_other_owned"]:
                base += 14.0
                item_badge = f"缺口→{st0['name_zh']}"
                reasons.append(f"🔥 常规核心缺口！已持有「{st0['name_zh']}」其他散件，买下即刻成型")
            else:
                item_badge = f"合→{st0['name_zh']}"
                reasons.append(f"通往{st0['strategy_tag']}常规大件「{st0['name_zh']}」({st0['grade']}级)")
            craft_targets.append({
                "slug": st0["slug"],
                "name_zh": st0["name_zh"],
                "grade": st0["grade"],
                "depth": st0["depth"],
                "completion_pct": 50.0 if st0["has_other_owned"] else 0.0,
                "in_top_plan": True,
                "category": "standard",
            })
        else:
            # 非本英雄古董与常规核心配方散件：仅看过渡性价比
            base = 34.0
            reasons.append("不在本英雄核心古董与常规大件合成树上，仅作过渡")

        # 价格与阶段性价比修正（前期低价高复用件性价比极高，高价占格散件适当扣分）
        eff_price = max(150, int(price))
        if eff_price <= 650 and craft_targets:
            base += 8.0
            reasons.append(f"低价高性价比（仅 {eff_price} 金，前期无痛锁件）")
        elif eff_price <= 1200 and craft_targets and act <= 2:
            base += 4.0
        elif eff_price >= 2400 and not craft_targets:
            base -= 10.0
            reasons.append(f"价格偏贵（{eff_price} 金）且不入核心合成树，容易卡格子")

        if mat_id in owned_mat_set:
            base -= 14.0
            reasons.insert(0, "背包已持有该散件（除非配方需双份，否则勿重复买）")

        score = min(99.0, max(15.0, round(base, 1)))
        # 性价比每千金评价
        ratio = score / (eff_price / 1000.0 + 0.45)
        if score >= 80 and ratio >= 50:
            price_eff = "极高性价比"
        elif score >= 68:
            price_eff = "高性价比"
        elif score >= 50:
            price_eff = "性价比一般"
        else:
            price_eff = "性价比偏低"

        return {
            "score": score,
            "price_eff": price_eff,
            "craft_targets": craft_targets[:3],
            "reasons": reasons[:3],
            "is_antique_rush": is_antique_rush,
            "rush_tier": rush_tier,
            "rush_badge": rush_badge,
            "item_badge": item_badge,
        }

    def _build_shop_reference_picks(
        self,
        my_hero: Dict[str, Any],
        active_route: str,
        diff: Dict[str, Any],
        antiques_plan: Dict[str, Any],
        owned_materials: Set[str],
        data: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """列出本局商店见到最值得无脑买的高性价比散件/低价古董 Top 8。"""
        rev_index = self._build_reverse_recipe_index(data)
        aq_top = {a["slug"]: a for a in antiques_plan["recommended"]}
        mats = data.get("materials") or {}
        picks: List[Dict[str, Any]] = []
        for mid, mat in mats.items():
            cost = int(mat.get("cost", 0))
            if cost <= 0 or cost > 3200:
                continue
            if mid not in rev_index:
                continue
            scored = self._score_shop_material(
                mat_id=mid, mat=mat, price=cost,
                aq_by_slug=aq_top, all_hero_aqs=aq_top,
                rev_index=rev_index, owned_mat_set=owned_materials,
                act=1, diff=diff, active_route=active_route,
            )
            if not scored["craft_targets"]:
                continue
            grade, _ = _score_to_grade(scored["score"])
            picks.append({
                "kind": "material",
                "id": mid,
                "name_zh": mat["name_zh"],
                "price": cost,
                "icon_url": mat.get("icon_url", ""),
                "score": scored["score"],
                "grade": grade,
                "price_eff": scored["price_eff"],
                "targets_str": " / ".join(t["name_zh"] for t in scored["craft_targets"][:2]),
                "owned": mid in owned_materials,
            })
        picks.sort(key=lambda x: (not x["owned"], x["score"], -x["price"]), reverse=True)
        return picks[:8]

    def evaluate_shop(
        self,
        shop_items: List[Dict[str, Any]],
        my_hero_id: str,
        ally_hero_ids: List[str],
        difficulty: str = "clown",
        route: str = "auto",
        current_gold: int = 1500,
        free_rerolls: int = 0,
        reroll_cost: int = 100,
        act: int = 1,
        owned_materials: Optional[List[str]] = None,
        owned_souvenirs: Optional[List[str]] = None,
        owned_augments: Optional[List[str]] = None,
        lives_left: int = 2,
        hp_pct: int = 100,
        special_build_id: str = "",
    ) -> Dict[str, Any]:
        """评估当前商店货架每一件商品的性价比，并结合流派收束、特殊配装与实时局势给出「买哪些 + 是否刷店」明确结论。"""
        data = self.client.get_data()
        heroes_map = data["heroes"]
        if my_hero_id not in heroes_map:
            my_hero_id = next(iter(heroes_map))

        analysis = self.analyze(
            my_hero_id=my_hero_id,
            ally_hero_ids=ally_hero_ids,
            difficulty=difficulty,
            route=route,
            owned_materials=owned_materials,
            owned_souvenirs=owned_souvenirs,
            owned_augments=owned_augments,
            act=act,
            current_gold=current_gold,
            lives_left=lives_left,
            hp_pct=hp_pct,
            special_build_id=special_build_id,
        )
        selected_special = (analysis.get("special_builds") or {}).get("selected")
        sb_core_items = set((selected_special or {}).get("core_items") or [])
        sb_name_short = str((selected_special or {}).get("name") or "")[:10]
        hero_profile = analysis.get("hero_build_profile") or {}
        profile_core_items_ordered = [it["id"] for it in (hero_profile.get("core_items") or [])]
        profile_core_items = set(profile_core_items_ordered)
        my_hero = heroes_map[my_hero_id]
        active_route = analysis["routes"]["selected"]
        convergence = analysis["convergence"]
        situation = analysis["situation"]
        mods = situation["modifiers"]
        diff = analysis["difficulty"]
        buyback_gold = int(diff["buyback_gold"])
        current_gold = max(0, int(current_gold))
        free_rerolls = max(0, int(free_rerolls))
        reroll_cost = max(0, int(reroll_cost))
        act = max(1, min(3, int(act)))

        owned_mat_set = set(owned_materials or [])
        owned_sv_set = set(owned_souvenirs or [])
        owned_counts: Dict[str, int] = {}
        for mid_o in (owned_materials or []):
            owned_counts[mid_o] = owned_counts.get(mid_o, 0) + 1
        rev_index = self._build_reverse_recipe_index(data)
        std_rev_index = self._build_standard_reverse_index(data)
        # 仅对「尚未拥有」的推荐古董做散件打分，避免已合成古董（如已有弩炮）还继续给其散件打高分！
        aq_top = {a["slug"]: a for a in analysis["antiques_plan"]["recommended"] if a["slug"] not in owned_mat_set}
        aq_raw_map = {a["slug"]: a for a in data.get("antiques") or []}
        mat_map = data.get("materials") or {}
        aug_map = {a["id"]: a for a in data.get("augments") or []}
        sv_scored_map = {s["id"]: s for s in self._score_souvenirs(
            my_hero, active_route, diff, analysis["squad_analysis"], owned_sv_set, data,
            convergence=convergence, situation=situation, special_build=selected_special,
            hero_profile=analysis.get("hero_build_profile"),
        )}
        sv_raw_map = {s["id"]: s for s in data.get("souvenirs") or []}

        # 预计算当前局势 + 流派下的常规核心装评分与已持有子件数，用于散件反查（如已买食人魔之斧 → 秘银锤直通黑皇杖）
        std_core_scores: Dict[str, Dict[str, Any]] = {}
        role_w_map = ROUTES[active_route]["antique_roles"]
        surv_d_all = float(mods.get("survival_delta", 0.0))
        off_d_all = float(mods.get("offense_delta", 0.0))
        ap_b_all = float(mods.get("armor_pierce_bonus", 0.0))
        for ex_id, ex in EXTRA_SHOP_ITEMS.items():
            if not ex.get("core_tree") or ex_id in owned_mat_set:
                continue
            r_role = ex.get("role", "hybrid")
            sc_std = float(ex.get("score_base", 76.0)) + (role_w_map.get(r_role, 0.9) - 1.0) * 14.0
            s_tag = "攻略核心"
            if r_role == "defense" and surv_d_all >= 10.0:
                sc_std += min(18.0, surv_d_all * 0.9)
                s_tag = "残命保命"
            elif r_role in ("weapon", "caster") and off_d_all > 0:
                sc_std += min(10.0, off_d_all * 0.65)
                s_tag = "局势补伤"
            if ap_b_all > 0 and ex_id in ("assault-cuirass", "mjollnir", "monkey-king-bar", "bloodthorn", "revenants-brooch"):
                sc_std += min(14.0, ap_b_all * 0.9)
                s_tag = "破65甲"
            if ex_id in profile_core_items:
                sc_std += 14.0
                s_tag = "本英雄核心"
            if ex_id in sb_core_items:
                sc_std += 16.0
                s_tag = "套路核心"
            sc_std = min(98.0, max(38.0, round(sc_std, 1)))
            g_std, _ = _score_to_grade(sc_std)
            owned_l1_cnt = sum(1 for ing in (ex.get("ingredients") or []) if ing in owned_mat_set)
            std_core_scores[ex_id] = {
                "name_zh": ex["name_zh"],
                "score": sc_std,
                "grade": g_std,
                "owned_l1": owned_l1_cnt,
                "strategy_tag": s_tag,
            }

        # 构建全部英雄池「尚未拥有」古董的完整评分字典（不仅限于 Top 6）
        all_hero_aqs = dict(aq_top)
        for aq in data.get("antiques") or []:
            sl = aq["slug"]
            if sl in owned_mat_set:
                continue
            if sl not in all_hero_aqs and ((not aq.get("hero_pools")) or my_hero_id in aq.get("hero_pools")):
                role_w = ROUTES[active_route]["antique_roles"].get(aq.get("role", "hybrid"), 0.8)
                sc = min(90.0, 32.0 + TIER_BASE_SCORE.get(aq.get("priority_tier", "B"), 12.0) + role_w * 10.0)
                g, _ = _score_to_grade(sc)
                all_hero_aqs[sl] = {
                    "slug": sl,
                    "name_zh": aq["name_zh"],
                    "score": round(sc, 1),
                    "grade": g,
                    "completion_pct": 0.0,
                    "short_summary": aq.get("short_summary", ""),
                    "icon_url": aq.get("icon_url", ""),
                    "item_cost": aq.get("item_cost", 0),
                    "reasons": [f"英雄古董池 {aq.get('priority_tier', 'B')} 级"],
                }

        # 统计任意单件「未拥有核心古董/常规核心装」配方对某散件的最大需求数量（判断是否真的需要第 2 件）
        max_mat_req: Dict[str, int] = {}
        for aq in data.get("antiques") or []:
            sl = aq["slug"]
            if sl in owned_mat_set or sl not in all_hero_aqs:
                continue
            recs = aq.get("recipes") or []
            if recs:
                cnt_map: Dict[str, int] = {}
                for ing in recs[0].get("ingredients") or []:
                    iid = ing["id"] if isinstance(ing, dict) else str(ing)
                    cnt_map[iid] = cnt_map.get(iid, 0) + 1
                for iid, c_req in cnt_map.items():
                    if c_req > max_mat_req.get(iid, 0):
                        max_mat_req[iid] = c_req
        for ex_id, ex in EXTRA_SHOP_ITEMS.items():
            if ex_id in owned_mat_set or ex_id not in std_core_scores:
                continue
            cnt_map = {}
            for iid in ex.get("ingredients") or []:
                cnt_map[iid] = cnt_map.get(iid, 0) + 1
            for iid, c_req in cnt_map.items():
                if c_req > max_mat_req.get(iid, 0):
                    max_mat_req[iid] = c_req

        # 取前 2 件尚未拥有的核心古董作为主冲目标
        unowned_aqs = [a["slug"] for a in (analysis["antiques_plan"]["recommended"] or []) if a["slug"] not in owned_mat_set]
        top2_aq_slugs = set(unowned_aqs[:2])

        # 300万局本英雄高胜率商店装与钉住(Pin)实证数据
        hero_meta_shop = HERO_META_3M.get(my_hero_id) or {}
        meta_shop_items: Dict[str, Dict[str, Any]] = {x["id"]: x for x in (hero_meta_shop.get("top_items") or [])}

        # 300万局防货架污染与锁池引出：统计当前已有半成品散件的未成型目标大件（古董 + 常规核心）
        active_partial_targets: Set[str] = set()
        for aq_slug, aq_obj in aq_top.items():
            if float(aq_obj.get("completion_pct", 0.0)) > 0:
                active_partial_targets.add(aq_slug)
        for std_id, st_obj in std_core_scores.items():
            if int(st_obj.get("owned_l1", 0)) > 0:
                active_partial_targets.add(std_id)

        evaluated_items: List[Dict[str, Any]] = []
        for idx, raw_item in enumerate(shop_items):
            kind = str(raw_item.get("kind") or "material")
            cid = str(raw_item.get("id") or "")
            slot_label = raw_item.get("slot_label") or f"货位 {idx + 1}"
            custom_price = raw_item.get("price")
            is_discounted = bool(raw_item.get("is_discounted", False))

            price = int(custom_price) if custom_price not in (None, "", 0) else 0
            std_ref_cost = 0
            name_zh = raw_item.get("name") or cid
            icon_url = ""
            effect = ""
            score = 42.0
            price_eff = "性价比一般"
            craft_targets: List[Dict[str, Any]] = []
            reasons: List[str] = []
            kind_label = "商店商品"
            is_antique_rush = False
            rush_tier = "none"
            rush_badge = ""
            item_badge = ""

            if kind == "material":
                kind_label = "装备散件"
                mat = mat_map.get(cid)
                if mat:
                    name_zh = mat["name_zh"]
                    icon_url = mat.get("icon_url", "")
                    std_ref_cost = int(mat.get("cost", 500))
                    if price <= 0:
                        price = std_ref_cost
                    effect = f"标准价 {std_ref_cost} 金"
                    sres = self._score_shop_material(
                        mat_id=cid, mat=mat, price=price,
                        aq_by_slug=aq_top, all_hero_aqs=all_hero_aqs,
                        rev_index=rev_index, owned_mat_set=owned_mat_set,
                        act=act, diff=diff, active_route=active_route,
                        top2_slugs=top2_aq_slugs,
                        std_rev_index=std_rev_index,
                        std_core_scores=std_core_scores,
                    )
                    score = sres["score"]
                    price_eff = sres["price_eff"]
                    craft_targets = sres["craft_targets"]
                    reasons = sres["reasons"]
                    is_antique_rush = bool(sres.get("is_antique_rush"))
                    rush_tier = str(sres.get("rush_tier") or "none")
                    rush_badge = str(sres.get("rush_badge") or "")
                    item_badge = str(sres.get("item_badge") or "")
                    # 300万局锁池引出 & 防货架污染修正：
                    # - 补齐已有半成品的第二件散件 → 目标大件出现率 ×4（高优先！）
                    # - 已有 >=2 件未成型大件时，再去开第 3+ 个新散件坑 → 防货架污染降权提醒
                    if cid not in owned_mat_set and craft_targets:
                        target_slugs = {t["slug"] for t in craft_targets}
                        if target_slugs & active_partial_targets:
                            score = min(99.0, round(score + 4.0, 1))
                            reasons.insert(0, "🎯 锁池×4：凑齐双散件后目标大件出现率×4，别花钱刷/钉！")
                        elif len(active_partial_targets) >= 2:
                            score = max(18.0, round(score - 7.0, 1))
                            reasons.insert(0, f"⚠ 防货架污染：手头已有 {len(active_partial_targets)} 件未成型大件，先专注合完手上的再开新坑")

            elif kind == "antique":
                kind_label = "成品古董"
                aq = aq_top.get(cid) or all_hero_aqs.get(cid) or aq_raw_map.get(cid)
                if aq:
                    name_zh = aq["name_zh"]
                    icon_url = aq.get("icon_url", "")
                    if price <= 0:
                        price = int(aq.get("item_cost", 3000))
                    effect = aq.get("short_summary", "")
                    if cid in aq_top:
                        score = min(99.0, aq_top[cid]["score"] + (6.0 if price <= 2800 else 0.0))
                        reasons = list(aq_top[cid].get("reasons") or []) + ["商店直接成装免凑散件"]
                        price_eff = "极高性价比" if price <= 2800 else "高性价比（核心成装）"
                        is_antique_rush = True
                        rush_tier = "rush_core"
                        rush_badge = "古董成品"
                    elif cid in all_hero_aqs:
                        score = all_hero_aqs[cid]["score"]
                        reasons = list(all_hero_aqs[cid].get("reasons") or [])
                        price_eff = "高性价比" if score >= 68 else "性价比一般"
                    else:
                        score = 38.0
                        reasons = ["不在本英雄推荐古董池，价格偏高建议跳过"]
                        price_eff = "性价比偏低"

            elif kind == "augment":
                ag = aug_map.get(cid)
                if ag:
                    kind_label = f"商店{ag.get('category_zh') or '强化'}"
                    name_zh = ag["name"]
                    icon_url = ag.get("icon_url", "")
                    effect = ag.get("description", "")
                    if price <= 0:
                        price = 600 if ag.get("category") in ("eldritch", "socket_tool") else 450
                    sc, reasons, aug_badge = self._score_augment_deep(
                        ag=ag,
                        my_hero=my_hero,
                        active_route=active_route,
                        diff=diff,
                        mods=mods,
                        hero_profile=hero_profile,
                        sb_aug_kws=list((selected_special or {}).get("key_augments") or []),
                        sb_name_short=sb_name_short,
                        act=act,
                    )
                    if cid in DATA_BACKED_SHOP_MUST_BUYS:
                        mb_bonus, mb_badge, mb_reason = DATA_BACKED_SHOP_MUST_BUYS[cid]
                        sc = min(99.0, max(sc, 90.0) + min(8.0, mb_bonus * 0.4))
                        item_badge = mb_badge
                        reasons.insert(0, mb_reason)
                    elif aug_badge:
                        item_badge = aug_badge
                    score = min(99.0, max(16.0, round(sc, 1)))
                    price_eff = "极高性价比（必买强化）" if score >= 84 else ("高性价比" if score >= 70 else "一般/避坑")
                    if not reasons:
                        reasons = [f"契合 {ROUTES[active_route]['name_zh']}"]

            elif kind == "extra_item":
                kind_label = "常规特惠装"
                ex_it = EXTRA_SHOP_ITEMS.get(cid)
                if ex_it:
                    name_zh = ex_it["name_zh"]
                    std_ref_cost = int(ex_it.get("cost", 2400))
                    if price <= 0:
                        price = std_ref_cost
                    effect = ex_it.get("tip", "")
                    role = ex_it.get("role", "hybrid")
                    role_w = ROUTES[active_route]["antique_roles"].get(role, 0.9)
                    sc = float(ex_it.get("score_base", 72.0)) + (role_w - 1.0) * 10.0
                    reasons = [effect] if effect else []
                    surv_d = float(mods.get("survival_delta", 0.0))
                    off_d = float(mods.get("offense_delta", 0.0))
                    ap_b = float(mods.get("armor_pierce_bonus", 0.0))
                    if role == "defense" and surv_d >= 9.0:
                        sc += min(16.0, surv_d * 0.75)
                        reasons.insert(0, "当前局势急需保命/续航，强烈推荐！")
                        item_badge = "保命必买"
                    elif role in ("weapon", "caster") and off_d > 0:
                        sc += min(10.0, off_d * 0.6)
                    if ap_b > 0 and cid in ("assault-cuirass", "mjollnir", "monkey-king-bar", "bloodthorn", "revenants-brooch"):
                        sc += min(12.0, ap_b * 0.85)
                        reasons.insert(0, "破甲/魔伤专克终局 65 甲科里奥克奇")
                        if not item_badge:
                            item_badge = "破甲必买"
                    if cid == "aghanims-shard":
                        sc += 8.0 if act == 1 else 6.0
                        if act == 1:
                            reasons.insert(0, "📊 300万局：一幕过 1-1 后的魔晶极赚，唯一高胜率一幕特惠！")
                        if not item_badge:
                            item_badge = "魔晶质变"
                    elif act == 1 and cid not in sb_core_items and cid not in meta_shop_items and not (role == "defense" and surv_d >= 9.0):
                        # 300万局数据实证：第一幕常规限时特惠（除魔晶与本英雄实证高胜率神装外）为净负胜率，优先买核心散件锁池！
                        sc -= 11.0
                        reasons.insert(0, "📊 300万局：一幕常规限时特惠净负胜率（除魔晶），优先买散件锁池！")
                    elif act == 3:
                        # 300万局数据实证：第三幕限时特惠 +1.5%~+5% 胜率，有钱必看！
                        sc += 5.5
                        reasons.insert(0, "📊 300万局：三幕限时特惠 +1.5%~+5% 胜率，有钱必看！")
                    if cid in sb_core_items:
                        sc += 16.0
                        reasons.insert(0, f"🔥 特殊配装「{sb_name_short}」指定核心大件！")
                        item_badge = "套路必买"
                    score = min(97.0, max(28.0, round(sc, 1)))
                    price_eff = "极高性价比" if score >= 82 else ("高性价比" if score >= 68 else "性价比一般")
                    if not item_badge and score >= 80:
                        item_badge = "核心必买"

            elif kind == "souvenir":
                kind_label = "商店纪念品"
                if price <= 0:
                    price = 650
                sv = sv_scored_map.get(cid)
                raw_s = sv_raw_map.get(cid)
                if sv:
                    name_zh = sv["name_zh"]
                    icon_url = sv["icon_url"]
                    effect = sv["summary"]
                    score = min(99.0, round(sv["score"] + (6.0 if sv["score"] >= 65.0 else 0.0), 1))
                    reasons = list(sv["reasons"])
                    if sv["score"] >= 65.0:
                        reasons.insert(0, "📊 300万局：商店刷出的优质纪念品几乎必买（≥2000金进店稀有刷出）")
                        item_badge = "商店纪念品"
                    price_eff = "极高性价比" if score >= 80 else "高性价比"
                elif raw_s:
                    name_zh = raw_s["name_zh"]
                    icon_url = raw_s["icon_url"]
                    effect = raw_s.get("summary", "")
                    score = 35.0
                    reasons = ["非当前英雄主池纪念品，建议跳过"]
                    price_eff = "性价比偏低"

            # 检查装备栏/纪念品是否已经拥有该件（已经有了的就别再标记重复买！）
            already_owned = False
            if kind in ("antique", "extra_item") and cid in owned_mat_set:
                already_owned = True
            elif kind == "souvenir" and cid in owned_sv_set:
                already_owned = True
            elif kind == "material" and cid in owned_mat_set:
                # 除非某条未拥有核心配方明确需要双份该散件且当前只持有 1 份，否则视为已有不再标记
                need_cnt = max_mat_req.get(cid, 1)
                if owned_counts.get(cid, 1) >= need_cnt:
                    already_owned = True

            if already_owned:
                score = 0.0
                grade = "C"
                price_eff = "装备栏已有"
                action_tag = "√ 已有（不再标记）"
                action_code = "already_owned"
                is_antique_rush = False
                rush_tier = "none"
                rush_badge = ""
                item_badge = ""
                reasons = ["装备栏已检测到拥有此装备，自动跳过不再标记"]
                can_afford = current_gold >= price
                safe_after_buyback = (current_gold - price) >= buyback_gold
            else:
                # 300万局本英雄高胜率神装实证加成（覆盖古董/常规大件/关键半成品散件）
                meta_it_info = meta_shop_items.get(cid) if kind in ("antique", "extra_item", "material") else None
                if meta_it_info:
                    try:
                        p_wr_n = int(str(meta_it_info["wr"]).rstrip("%"))
                        pass_wr_n = int(str(meta_it_info["pass_wr"]).rstrip("%"))
                        wr_gap = max(0, p_wr_n - pass_wr_n)
                    except Exception:
                        wr_gap = 12
                    meta_boost = min(15.0, max(5.0, wr_gap * 0.38))
                    score = min(99.0, round(score + meta_boost, 1))
                    reasons.insert(0, f"📊 300万局本英雄神装：买后胜率 {meta_it_info['wr']}（跳过仅 {meta_it_info['pass_wr']}）")
                    if not item_badge and score >= 82.0:
                        item_badge = f"神装{meta_it_info['wr']}"

                # 限时折扣实惠加成：若商店实价打折（-20% 折扣等）且该件本身有用，给性价比加分！
                if not is_discounted and std_ref_cost > 0 and 0 < price <= int(std_ref_cost * 0.86):
                    is_discounted = True
                if is_discounted and score >= 56.0:
                    score = min(99.0, round(score + 5.0, 1))
                    saved = max(0, std_ref_cost - price) if std_ref_cost > price else 0
                    reasons.insert(0, f"🏷 限时折扣特惠（立省 {saved} 金）" if saved > 0 else "🏷 限时折扣特惠，性价比暴涨")

                grade, _ = _score_to_grade(score)
                can_afford = current_gold >= price
                safe_after_buyback = (current_gold - price) >= buyback_gold
                pin_delta_val = float(meta_it_info.get("pin_delta", 0.0)) if meta_it_info else 0.0

                # 购买决策标签（同时考虑性价比、买命安全线与 300 万局本英雄钉住收益）
                if score >= 80:
                    if can_afford and (safe_after_buyback or act == 1 and diff["tier"] <= 2):
                        action_tag = "🔥 必买（核心质变）"
                        action_code = "must_buy"
                    elif can_afford:
                        action_tag = "⚠ 核心件（买了会破买命线）"
                        action_code = "caution_buy"
                    else:
                        if pin_delta_val >= 4.0:
                            action_tag = f"📌 300万局推荐钉住（+{pin_delta_val:.1f}%）"
                        elif is_discounted:
                            action_tag = "📌 -20%折扣核心（可钉住）"
                        else:
                            action_tag = "🎯 差钱别乱钉·买散件引出×3"
                        action_code = "cant_afford"
                elif score >= 65:
                    if can_afford and safe_after_buyback:
                        action_tag = "⭐ 高性价比（推荐买）"
                        action_code = "good_buy"
                    elif can_afford:
                        action_tag = "🛡 留买命金暂缓"
                        action_code = "hold_buyback"
                    else:
                        action_tag = "⏭ 金币不足跳过"
                        action_code = "cant_afford"
                elif score >= 50:
                    action_tag = "👍 可选过渡（钱多再买）"
                    action_code = "optional"
                else:
                    action_tag = "⏭ 跳过（性价比低）"
                    action_code = "skip"

            evaluated_items.append({
                "slot_label": slot_label,
                "kind": kind,
                "kind_label": kind_label,
                "id": cid,
                "name_zh": name_zh,
                "icon_url": icon_url,
                "price": price,
                "effect": effect,
                "score": score,
                "grade": grade,
                "price_eff": price_eff,
                "action_tag": action_tag,
                "action_code": action_code,
                "already_owned": already_owned,
                "can_afford": can_afford,
                "safe_after_buyback": safe_after_buyback,
                "craft_targets": craft_targets,
                "is_antique_rush": is_antique_rush,
                "rush_tier": rush_tier,
                "rush_badge": rush_badge,
                "item_badge": item_badge,
                "reasons": reasons[:3],
            })

        # ------------------------------------------------------------------
        # 计算「建议先买清单」与「是否应该刷新商店」最终结论（融合实时局势与剩余复活次数）
        # ------------------------------------------------------------------
        # 若 0 条免费命或 Act 2+ 或 3+ 难度，严格守住买命安全线；仅 Act 1 低难满命可略放宽
        if lives_left <= 0 or act >= 2 or diff["tier"] >= 3:
            strict_buyback = int(round(buyback_gold * float(mods.get("buyback_strict_mult", 1.0))))
        else:
            strict_buyback = int(buyback_gold * 0.6)

        # 买货排序：核心常规装备/强化工具/特惠饰品优先于顺手古董（古董非通关必需品！）
        buyable_core = sorted(
            [it for it in evaluated_items if it["action_code"] in ("must_buy", "good_buy")],
            key=lambda x: (not bool(x.get("is_antique_rush", False)), x["score"]),
            reverse=True,
        )
        recommended_buys: List[Dict[str, Any]] = []
        chosen_ids: Set[str] = set()
        covered_sub_ids: Set[str] = set()
        sim_gold = current_gold
        for it in buyable_core:
            cid_b = it["id"]
            # 同轮货架防父子重复扣钱（如已推荐直接买「魔龙枪」，则不再把其下级件「欢欣之刃」重复算进同一轮花费）
            if cid_b in covered_sub_ids:
                continue
            it_subs = self._item_direct_and_sub_ingredients(cid_b, data)
            if it_subs & chosen_ids:
                continue
            if sim_gold - it["price"] >= strict_buyback or (it["action_code"] == "must_buy" and sim_gold >= it["price"] and act == 1):
                recommended_buys.append(it)
                chosen_ids.add(cid_b)
                covered_sub_ids |= it_subs
                sim_gold -= it["price"]

        recommended_spend = current_gold - sim_gold
        safe_surplus = sim_gold - strict_buyback

        # 生成刷新结论
        if recommended_buys:
            buy_names = "、".join(it["name_zh"] for it in recommended_buys[:3])
            if free_rerolls > 0:
                decision = "buy_then_free_reroll"
                tone = "good"
                headline = f"🟢 先买「{buy_names}」（花 {recommended_spend} 金），买完再用免费刷新！"
                detail = (
                    f"当前货架已有高性价比核心件，买完还剩 {sim_gold} 金（买命安全线 {strict_buyback} 金）；"
                    f"手头还有 {free_rerolls} 次免费刷新，买完目标件后可直接白嫖下一批货。"
                )
            elif act == 3 and safe_surplus >= reroll_cost + 600 and len(recommended_buys) < 2:
                decision = "buy_first"
                tone = "good"
                headline = f"🟢 先买「{buy_names}」（花 {recommended_spend} 金），三幕余钱充裕可刷 1 次"
                detail = f"买完核心件后余额 {sim_gold} 金，扣除买命安全线 {strict_buyback} 金仍有 {safe_surplus} 金；终局末 2 店货池最好，适合花掉攒下的便宜刷新。"
            else:
                decision = "buy_first"
                tone = "good"
                headline = f"🟢 直接买「{buy_names}」（花 {recommended_spend} 金），本轮绝不付费刷新！"
                detail = (
                    f"货架已出核心件，买完留 {sim_gold} 金（守买命线 {strict_buyback} 金）；"
                    + ("📊 300万局铁律：刷新费永不重置，把便宜刷新全留给第 3 幕最后 2 店！" if act <= 2 else "本轮先收手保经济。")
                )
        elif free_rerolls > 0:
            decision = "reroll_free"
            tone = "good"
            headline = f"🟢 货架偏弱，立刻用免费刷新（剩 {free_rerolls} 次）！"
            detail = f"当前货架没有高性价比核心件，直接使用免费刷新零成本换一批，绝不浪费免费次数。"
        elif current_gold < strict_buyback + reroll_cost:
            decision = "hold_buyback"
            tone = "warn"
            headline = f"🔴 严禁刷新！当前 {current_gold} 金逼近买命安全线（{strict_buyback} 金）"
            detail = (
                f"{diff['short_zh']}难度买命需 {buyback_gold} 金，复活归零无钱买命会触发发条诅咒（每次死扣 30% 最大生命）！"
                "本轮直接跳过离开，留钱保命。"
            )
        elif act == 1:
            decision = "hold_save"
            tone = "mid"
            headline = f"🟠 一幕严禁付费刷新（-5~6%胜率）！留便宜刷新给第 3 幕末 2 店"
            detail = (
                f"📊 300万局数据：刷新费只会涨永不重置，一幕花钱刷店净掉 5–6% 胜率且后期货池更好！"
                f"当前 {current_gold} 金建议挑低价高复用散件锁池(×3)，或直接进下关，千万别在前期浪费低价刷新。"
            )
        elif act == 2 and (len(active_partial_targets) > 0 or safe_surplus < reroll_cost + 2400):
            decision = "hold_save"
            tone = "mid"
            headline = f"🟠 二幕少付费刷新（-2~3%胜率）！把便宜刷新留到第 3 幕爆发"
            detail = (
                f"📊 300万局数据：二幕付费刷店净掉 2–3% 胜率；"
                + (
                    f"且你手上已有 {len(active_partial_targets)} 件未成型大件散件，2–3 店大概率自动出货，不必花钱硬刷！"
                    if active_partial_targets
                    else "第 3 幕倒数第二关狂爆 ~5000 金，把低价刷新留到最后 2 店收益最高。"
                )
            )
        elif safe_surplus >= reroll_cost + 450:
            decision = "reroll_yes"
            tone = "mid"
            headline = (
                f"🟡 三幕终局期！货架偏弱，立刻花 {reroll_cost} 金刷新追毕业装/升级器"
                if act == 3
                else f"🟡 余钱极充裕，可花 {reroll_cost} 金刷新 1 次"
            )
            detail = (
                f"当前货架最高分仅 {max((it['score'] for it in evaluated_items), default=0):.0f} 分且缺少核心合成件；"
                f"扣除 {strict_buyback} 金买命线与 {reroll_cost} 金刷新费后，仍有 {safe_surplus - reroll_cost} 金可立刻拿下核心大件或强化升级器。"
            )
        else:
            decision = "hold_save"
            tone = "mid"
            headline = f"🟠 不建议刷新！留着 {current_gold} 金攒大件或等下一间商店"
            detail = (
                f"货架一般，但扣掉 {strict_buyback} 金买命安全线后只剩 {max(0, safe_surplus)} 金，"
                f"花 {reroll_cost} 金刷新即使刷出好件也买不起，不如直接省下来。"
            )

        crafting_trees, tree_strategy_line = self._build_crafting_trees(
            recommended_antiques=analysis["antiques_plan"]["recommended"],
            materials_map=mat_map,
            owned_mat_set=owned_mat_set,
            present_ids={it["id"] for it in evaluated_items if it.get("kind") in ("material", "antique", "extra_item")},
            recommended_ids={it["id"] for it in evaluated_items if it.get("action_code") in ("must_buy", "good_buy")},
            active_route=active_route,
            situation=situation,
            max_trees=4,
            special_build=selected_special,
            profile_core_item_ids=profile_core_items,
            profile_core_items_ordered=profile_core_items_ordered,
        )

        # 清晰 4 分组（解决商店界面杂乱：必买核心 / 差钱可钉住 / 顺手古董(非必需) / 跳过不看）
        shop_groups: Dict[str, List[Dict[str, Any]]] = {
            "must_buy_now": [],
            "pin_or_save": [],
            "optional_antiques": [],
            "skip_or_low": [],
        }
        for it in evaluated_items:
            if it.get("already_owned"):
                continue
            code = it.get("action_code", "skip")
            is_aq = bool(it.get("is_antique_rush")) or it.get("kind") == "antique"
            if code in ("must_buy", "good_buy") and not is_aq:
                shop_groups["must_buy_now"].append(it)
            elif is_aq and code in ("must_buy", "good_buy", "caution_buy", "hold_buyback", "cant_afford") and float(it.get("score", 0)) >= 68:
                shop_groups["optional_antiques"].append(it)
            elif code in ("caution_buy", "hold_buyback", "cant_afford") and float(it.get("score", 0)) >= 72:
                shop_groups["pin_or_save"].append(it)
            else:
                shop_groups["skip_or_low"].append(it)

        spendable_gold = max(0, current_gold - strict_buyback)

        return {
            "my_hero_name": my_hero["name_zh"],
            "active_route_zh": ROUTES[active_route]["name_zh"],
            "difficulty_zh": diff["short_zh"],
            "act": act,
            "current_gold": current_gold,
            "free_rerolls": free_rerolls,
            "reroll_cost": reroll_cost,
            "buyback_gold": buyback_gold,
            "strict_buyback": strict_buyback,
            "spendable_gold": spendable_gold,
            "recommended_spend": recommended_spend,
            "gold_after_buy": sim_gold,
            "safe_surplus": safe_surplus,
            "items": evaluated_items,
            "shop_groups": shop_groups,
            "budget_summary": {
                "gold": current_gold,
                "buyback_reserve": strict_buyback,
                "spendable": spendable_gold,
                "need_buyback_guard": current_gold < strict_buyback + 300,
                "lives_left": lives_left,
            },
            "recommended_buy_names": [it["name_zh"] for it in recommended_buys],
            "crafting_trees": crafting_trees,
            "tree_strategy_line": tree_strategy_line,
            "convergence": convergence,
            "situation": situation,
            "reroll_decision": {
                "decision": decision,
                "tone": tone,
                "headline": headline,
                "detail": detail,
            },
        }

    # ------------------------------------------------------------------
    # 7b. 核心装备多级合成树构建（融合「英雄攻略 + 实时局势」，古董装置顶冲刺 + 常规核心装动态推荐）
    # ------------------------------------------------------------------
    @staticmethod
    def _build_crafting_trees(
        recommended_antiques: List[Dict[str, Any]],
        materials_map: Dict[str, Any],
        owned_mat_set: Set[str],
        present_ids: Set[str],
        recommended_ids: Set[str],
        active_route: str = "attack",
        situation: Optional[Dict[str, Any]] = None,
        max_trees: int = 4,
        special_build: Optional[Dict[str, Any]] = None,
        profile_core_item_ids: Optional[Set[str]] = None,
        profile_core_items_ordered: Optional[List[str]] = None,
    ) -> Tuple[List[Dict[str, Any]], str]:
        """生成当前英雄固定不变的最推荐核心装备多级合成树：
        按本英雄固定毕业出装顺序锁定（3 棵常规核心大件 + 1 棵最适配古董），
        绝不因商店货架刷新而乱跳顺序，仅在已完整拥有某件后顺延下一件；
        商店刷出其中任一散件时，直接在固定树中亮起金色追溯高亮！
        """
        mods = (situation or {}).get("modifiers") or {}
        surv_d = float(mods.get("survival_delta", 0.0))
        ap_b = float(mods.get("armor_pierce_bonus", 0.0))
        off_d = float(mods.get("offense_delta", 0.0))
        sit_tone = str((situation or {}).get("tone") or "good")
        role_weights = ROUTES.get(active_route, ROUTES["attack"])["antique_roles"]
        sb_core_list = list((special_build or {}).get("core_items") or [])
        sb_core_items = set(sb_core_list)
        prof_ordered = list(profile_core_items_ordered or [])
        prof_core_items = set(profile_core_item_ids or prof_ordered)
        # 构造固定优先级顺序表（特殊套路核心 > 本英雄核心常规装固定顺序）
        fixed_std_order: Dict[str, int] = {}
        for iid in sb_core_list + prof_ordered:
            if iid not in fixed_std_order:
                fixed_std_order[iid] = len(fixed_std_order)
        sb_name = str((special_build or {}).get("name") or "")

        def _node_status(nid: str) -> str:
            if nid in recommended_ids:
                return "shop_best"
            if nid in present_ids:
                return "in_shop"
            if nid in owned_mat_set:
                return "owned"
            return "missing"

        def _lookup_node_meta(nid: str) -> Tuple[str, int, List[str], str]:
            """统一查询古董散件表、常规核心装表与补充基础件表，返回 (name_zh, cost, ingredients, kind)。"""
            if nid in materials_map:
                m = materials_map[nid]
                recs = m.get("recipes") or []
                ings = list(recs[0].get("ingredients") or []) if recs else []
                return m.get("name_zh", nid), int(m.get("cost", 0)), ings, "material"
            if nid in EXTRA_SHOP_ITEMS:
                ex = EXTRA_SHOP_ITEMS[nid]
                return ex.get("name_zh", nid), int(ex.get("cost", 0)), list(ex.get("ingredients") or []), "extra_item"
            if nid in EXTRA_BASE_MATERIALS:
                bm = EXTRA_BASE_MATERIALS[nid]
                return bm.get("name_zh", nid), int(bm.get("cost", 0)), list(bm.get("ingredients") or []), "extra_item"
            return nid, 0, [], "material"

        def _group_ids(raw_ids: List[str]) -> List[Tuple[str, int]]:
            grouped: List[Tuple[str, int]] = []
            for iid in raw_ids:
                found = False
                for gi, (gid, gcnt) in enumerate(grouped):
                    if gid == iid:
                        grouped[gi] = (gid, gcnt + 1)
                        found = True
                        break
                if not found:
                    grouped.append((iid, 1))
            return grouped

        def _build_mat_node(mid: str, depth: int, count: int = 1, visited: Optional[Set[str]] = None) -> Dict[str, Any]:
            vis = set(visited or ())
            nm, cost, raw_ings, nkind = _lookup_node_meta(mid)
            st = _node_status(mid)
            children: List[Dict[str, Any]] = []
            if depth < 2 and raw_ings and mid not in vis:
                vis.add(mid)
                sub_nodes = [_build_mat_node(sid, depth + 1, cnt, vis) for sid, cnt in _group_ids(raw_ings)]
                if any(sn["has_shop_hit"] or sn["status"] != "missing" for sn in sub_nodes):
                    children = sub_nodes

            has_shop = st in ("shop_best", "in_shop") or any(ch["has_shop_hit"] for ch in children)
            hit_cnt = (1 if st in ("shop_best", "in_shop") else 0) + sum(ch["shop_hit_count"] for ch in children)
            return {
                "id": mid,
                "kind": nkind,
                "name_zh": nm,
                "cost": cost,
                "count": count,
                "status": st,
                "has_shop_hit": has_shop,
                "shop_hit_count": hit_cnt,
                "children": children,
            }

        # 1) 构建核心古董树（antique）— 自动跳过背包已拥有的成品古董，把树位留给下一件待冲古董！
        antique_trees: List[Dict[str, Any]] = []
        for idx_aq, aq in enumerate(recommended_antiques[:6]):
            slug = aq["slug"]
            if slug in owned_mat_set:
                continue
            role = aq.get("role", "hybrid")
            root_st = _node_status(slug)
            recs = aq.get("recipes") or []
            l1_children: List[Dict[str, Any]] = []
            owned_l1 = 0
            total_l1 = 0
            if recs:
                raw_ings = [ing["id"] for ing in (recs[0].get("ingredients") or [])]
                for iid, cnt in _group_ids(raw_ings):
                    node = _build_mat_node(iid, depth=1, count=cnt, visited={slug})
                    l1_children.append(node)
                    total_l1 += 1
                    if node["status"] == "owned":
                        owned_l1 += 1

            has_shop = root_st in ("shop_best", "in_shop") or any(ch["has_shop_hit"] for ch in l1_children)
            hit_cnt = (1 if root_st in ("shop_best", "in_shop") else 0) + sum(ch["shop_hit_count"] for ch in l1_children)
            comp_pct = float(aq.get("completion_pct", 0.0))
            if comp_pct > 0:
                strat_tag = "差件成型"
            elif surv_d >= 10.0 and role in ("defense", "mobility", "support"):
                strat_tag = "残命保命"
            elif ap_b > 0 and slug in ("watchers-gaze", "ballista", "trident", "khanda"):
                strat_tag = "破65甲"
            elif idx_aq < 2:
                strat_tag = "攻略首选"
            else:
                strat_tag = "核心古董"

            antique_trees.append({
                "id": slug,
                "kind": "antique",
                "category": "antique",
                "category_zh": "冲古董" if (has_shop or comp_pct > 0 or idx_aq < 2) else "古董",
                "strategy_tag": strat_tag,
                "name_zh": aq["name_zh"],
                "grade": aq.get("grade", "A"),
                "score": float(aq.get("score", 70.0)),
                "cost": int(aq.get("item_cost", 0)),
                "status": root_st,
                "owned_l1": owned_l1,
                "total_l1": total_l1,
                "completion_pct": comp_pct,
                "has_shop_hit": has_shop,
                "shop_hit_count": hit_cnt,
                "children": l1_children,
            })

        # 2) 构建常规 Dota 2 核心大件树（standard）— 跳过已拥有成品，强绑定当前局势 + 流派攻略推荐
        standard_trees: List[Dict[str, Any]] = []
        for ex_id, ex in EXTRA_SHOP_ITEMS.items():
            if ex_id in owned_mat_set:
                continue
            raw_ings = list(ex.get("ingredients") or [])
            if not raw_ings:
                continue
            if not ex.get("core_tree") and ex_id not in present_ids:
                continue
            role = ex.get("role", "hybrid")
            rw = role_weights.get(role, 0.9)
            sc = float(ex.get("score_base", 76.0)) + (rw - 1.0) * 14.0
            strat_tag = "攻略核心"
            if role == "defense" and surv_d >= 10.0:
                sc += min(18.0, surv_d * 0.9)
                strat_tag = "残命保命"
            elif role in ("weapon", "caster") and off_d > 0:
                sc += min(10.0, off_d * 0.65)
                strat_tag = "局势补伤"
            if ap_b > 0 and ex_id in ("assault-cuirass", "mjollnir", "monkey-king-bar", "bloodthorn", "revenants-brooch"):
                sc += min(14.0, ap_b * 0.9)
                strat_tag = "破65甲"
            if ex_id in prof_core_items:
                sc += 15.0
                strat_tag = "核心装"
            if ex_id in sb_core_items:
                sc += 18.0
                strat_tag = "套路核心"
            sc = min(98.0, max(38.0, round(sc, 1)))
            grade, _ = _score_to_grade(sc)

            root_st = _node_status(ex_id)
            l1_children = []
            owned_l1 = 0
            total_l1 = 0
            for iid, cnt in _group_ids(raw_ings):
                node = _build_mat_node(iid, depth=1, count=cnt, visited={ex_id})
                l1_children.append(node)
                total_l1 += 1
                if node["status"] == "owned":
                    owned_l1 += 1

            comp_pct = round(100.0 * owned_l1 / max(1, total_l1), 1)
            has_shop = root_st in ("shop_best", "in_shop") or any(ch["has_shop_hit"] for ch in l1_children)
            hit_cnt = (1 if root_st in ("shop_best", "in_shop") else 0) + sum(ch["shop_hit_count"] for ch in l1_children)
            standard_trees.append({
                "id": ex_id,
                "kind": "extra_item",
                "category": "standard",
                "category_zh": "常规",
                "strategy_tag": strat_tag,
                "name_zh": ex["name_zh"],
                "grade": grade,
                "score": sc,
                "cost": int(ex.get("cost", 0)),
                "status": root_st,
                "owned_l1": owned_l1,
                "total_l1": total_l1,
                "completion_pct": comp_pct,
                "has_shop_hit": has_shop,
                "shop_hit_count": hit_cnt,
                "children": l1_children,
            })

        def _aq_rank_fixed(t: Dict[str, Any]) -> Tuple[Any, ...]:
            # 古董顺序完全固定按攻略评分（绝不随商店货架刷新乱跳！）
            return (t["score"],)

        def _std_rank_fixed(t: Dict[str, Any]) -> Tuple[Any, ...]:
            # 常规核心大件顺序完全锁定：优先本英雄固定毕业出装顺序，其次攻略基础分（绝不按 has_shop_hit 乱跳！）
            ord_idx = fixed_std_order.get(t["id"], 999)
            return (ord_idx < 999, -ord_idx, t["score"])

        antique_trees.sort(key=_aq_rank_fixed, reverse=True)
        standard_trees.sort(key=_std_rank_fixed, reverse=True)

        # 固定布局：前 3 棵本英雄最推荐核心大件（锁定不动）+ 第 4 棵最适配可选古董（锁定不动）
        n_aq = 1 if max_trees >= 2 else 0
        n_std = max(1, max_trees - n_aq)
        top_stds = standard_trees[:n_std]
        top_aqs = antique_trees[:n_aq]
        for t in top_stds:
            t["category_zh"] = "核心装"
        for t in top_aqs:
            t["category_zh"] = "古董·可选"
        picked = top_stds + top_aqs

        # 生成 1 行清晰策略摘要（树本身锁定不变，仅残命时加醒目保命提示）
        std_names = "/".join(t["name_zh"] for t in top_stds[:2])
        aq_name = top_aqs[0]["name_zh"] if top_aqs else ""
        if sit_tone == "warn" or surv_d >= 12.0:
            strat_line = f"⚠残命保命 · 固定核心：{std_names}"
        elif sb_name:
            strat_line = f"固定毕业目标({sb_name[:8]})：{std_names}"
        else:
            strat_line = f"固定核心出装：{std_names}" + (f" · 古董(选):{aq_name}" if aq_name else "")

        return picked[:max_trees], strat_line

    def build_left_antique_panel(
        self,
        my_hero_id: str,
        ally_hero_ids: Optional[List[str]] = None,
        difficulty: str = "clown",
        route: str = "auto",
        owned_materials: Optional[List[str]] = None,
        owned_souvenirs: Optional[List[str]] = None,
        owned_augments: Optional[List[str]] = None,
        act: int = 1,
        current_gold: int = 1500,
        lives_left: int = 2,
        hp_pct: int = 100,
        max_antiques: int = 4,
        special_build_id: str = "",
    ) -> Dict[str, Any]:
        """生成屏幕左侧常驻「最适配古董」面板数据（结合当前英雄、已锁定特殊配装、实时局势与已检测装备栏进度）。"""
        data = self.client.get_data()
        heroes_map = data["heroes"]
        if my_hero_id not in heroes_map:
            my_hero_id = next(iter(heroes_map))

        analysis = self.analyze(
            my_hero_id=my_hero_id,
            ally_hero_ids=ally_hero_ids or [my_hero_id],
            difficulty=difficulty,
            route=route,
            owned_materials=owned_materials,
            owned_souvenirs=owned_souvenirs,
            owned_augments=owned_augments,
            act=act,
            current_gold=current_gold,
            lives_left=lives_left,
            hp_pct=hp_pct,
            special_build_id=special_build_id,
        )
        my_hero = heroes_map[my_hero_id]
        active_route = analysis["routes"]["selected"]
        selected_sb = (analysis.get("special_builds") or {}).get("selected")
        route_short = (
            selected_sb["tag"]
            if selected_sb and selected_sb.get("tag")
            else (ROUTES.get(active_route, {}).get("name_zh") or "").split("/")[0].strip()
        )
        owned_set = set(owned_materials or [])
        mat_map = data.get("materials") or {}
        aq_raw_map = {a["slug"]: a for a in data.get("antiques") or []}

        # 已检测到的装备中文名摘要（供玩家一眼确认装备栏已同步）
        owned_names: List[str] = []
        for oid in owned_materials or []:
            if oid in aq_raw_map:
                nm = aq_raw_map[oid]["name_zh"]
            elif oid in EXTRA_SHOP_ITEMS:
                nm = EXTRA_SHOP_ITEMS[oid]["name_zh"]
            elif oid in mat_map:
                nm = mat_map[oid]["name_zh"]
            else:
                continue
            if nm not in owned_names:
                owned_names.append(nm)

        antiques_out: List[Dict[str, Any]] = []
        for aq in (analysis["antiques_plan"]["recommended"] or [])[:max_antiques]:
            slug = aq["slug"]
            is_owned = slug in owned_set
            recs = aq.get("recipes") or []
            ings_out = []
            owned_ing_cnt = 0
            if recs:
                for ing in recs[0].get("ingredients") or []:
                    iid = ing["id"]
                    ing_owned = is_owned or (iid in owned_set)
                    if ing_owned:
                        owned_ing_cnt += 1
                    ings_out.append({
                        "id": iid,
                        "name_zh": ing.get("name_zh") or mat_map.get(iid, {}).get("name_zh") or iid,
                        "owned": ing_owned,
                    })
            total_ing = len(ings_out)
            comp_pct = 100.0 if is_owned else (round(100.0 * owned_ing_cnt / total_ing, 1) if total_ing else 0.0)
            rsn = (aq.get("reasons") or [aq.get("short_summary", "")])[0]
            antiques_out.append({
                "slug": slug,
                "name_zh": aq["name_zh"],
                "grade": aq.get("grade", "A"),
                "score": float(aq.get("score", 72.0)),
                "cost": int(aq.get("item_cost", 0)),
                "role_zh": aq.get("role_zh", ""),
                "owned": is_owned,
                "owned_ing_cnt": owned_ing_cnt,
                "total_ing": total_ing,
                "completion_pct": comp_pct,
                "reason_short": str(rsn)[:22],
                "ingredients": ings_out,
            })

        sit = analysis.get("situation") or {}
        hero_prof = analysis.get("hero_build_profile") or {}
        sv_rt = hero_prof.get("active_souvenir_route")
        if sv_rt and sv_rt.get("route_name"):
            route_short = sv_rt["route_name"]
        plan = hero_prof.get("mid_run_plan") or {}
        act_key = "act1" if act <= 1 else ("act2" if act == 2 else "act3")
        mid_run_tip = str(plan.get(act_key) or plan.get("act1") or "")
        return {
            "hero_id": my_hero_id,
            "hero_name": my_hero["name_zh"],
            "route_short": route_short,
            "active_souvenir_route": sv_rt,
            "act": act,
            "situation_tone": sit.get("tone", "good"),
            "situation_tag": sit.get("status_tag", ""),
            "owned_count": len(owned_names),
            "owned_names": owned_names[:8],
            "archetype": hero_prof.get("archetype", ""),
            "core_items": (hero_prof.get("core_items") or [])[:4],
            "core_souvenirs": hero_prof.get("core_souvenirs") or {},
            "core_augments": hero_prof.get("core_augments") or {},
            "mid_run_tip": mid_run_tip,
            "antiques": antiques_out,
        }

    # ------------------------------------------------------------------
    # 8. 首领速查（按难度动态提醒）
    # ------------------------------------------------------------------
    @staticmethod
    def _build_boss_guide(my_hero: Dict[str, Any], active_route: str, diff: Dict[str, Any]) -> List[Dict[str, Any]]:
        out = []
        for b in BOSSES:
            extra = ""
            if diff["tier"] >= 4 and b["act"] in (1, 2):
                extra = "【4+难度邪异警告】首领降至 50% 血量会进入邪异强化，提前留好魔免/位移与大招爆发压血！"
            elif b["act"] == 3 and active_route == "attack":
                extra = "【物理输出注意】科里奥克奇基础护甲高达 65！务必补破甲/法球混伤古董，并盯紧救人箱转火。"
            out.append({**b, "dynamic_tip": extra})
        return out

    # ------------------------------------------------------------------
    # 9. 一键复制的精简构筑速查文本（替代 Deadlock KLUv 构筑码）
    # ------------------------------------------------------------------
    @staticmethod
    def _build_share_summary(
        my_hero: Dict[str, Any],
        squad_heroes: List[Dict[str, Any]],
        diff: Dict[str, Any],
        route_name: str,
        scored_souvenirs: List[Dict[str, Any]],
        antiques_plan: Dict[str, Any],
        augments_plan: Dict[str, Any],
        skill_order_plan: Optional[Dict[str, Any]] = None,
    ) -> str:
        squad_str = " + ".join(h["name_zh"] for h in squad_heroes)
        sv_str = "、".join(f"{s['name_zh']}({s['grade']})" for s in scored_souvenirs[:4])
        aq_lines = []
        for aq in antiques_plan["recommended"][:3]:
            ings = "+".join(i["name_zh"] for i in (aq["recipes"][0]["ingredients"] if aq["recipes"] else []))
            aq_lines.append(f"{aq['name_zh']}[{ings}]")
        aug_str = "、".join(a["name"] for a in augments_plan["hero_skill_top"][:3])
        skill_line = f"\n开局加点：{skill_order_plan['formula']}" if skill_order_plan else ""
        return (
            f"【迷乱奇境构筑】{my_hero['name_zh']}({route_name}) | 难度:{diff['short_zh']}(买命{diff['buyback_gold']}金) | 小队:{squad_str}"
            f"{skill_line}\n"
            f"必抢纪念品：{sv_str}\n"
            f"核心古董合成：{'；'.join(aq_lines)}\n"
            f"优先技能强化：{aug_str}\n"
            f"终局要点：科里奥克奇 65 护甲，地暗停手进聚光圈，第一时间拆救人箱！"
        )

    # ------------------------------------------------------------------
    # 深度强化评估器（全面理解插槽载体/增幅摆位/单孔复制/邪异诅咒/英雄核心技能强化）
    # ------------------------------------------------------------------
    @staticmethod
    def _score_augment_deep(
        ag: Dict[str, Any],
        my_hero: Dict[str, Any],
        active_route: str,
        diff: Dict[str, Any],
        mods: Dict[str, Any],
        hero_profile: Dict[str, Any],
        sb_aug_kws: List[str],
        sb_name_short: str,
        act: int = 1,
    ) -> Tuple[float, List[str], str]:
        """返回 (score, reasons, short_badge)，覆盖全部 6 类强化词条的真实通关机制。"""
        cid = str(ag.get("id") or "")
        cat = str(ag.get("category") or "")
        nm = str(ag.get("name") or "")
        desc = str(ag.get("description") or "")
        my_hid = my_hero["id"]
        primary_attr = str(my_hero.get("primary_attr") or "")
        route_w = ROUTES[active_route]["augment_tags"]
        reasons: List[str] = []
        badge = ""

        # 1) 强化插槽工具（升级器 / 复制器 / 提取器）
        if cat == "socket_tool" or "socket_tool" in cid:
            if "upgrade" in cid or "升级器" in nm:
                return (
                    96.0,
                    ["🔥 S级必买！跳过胜率直降 8%，唯一能把主力技能强化升破 T4 传说至远古/神圣/不朽"],
                    "★ 必买·升级器",
                )
            if "duplicate" in cid or "复制器" in nm:
                return (
                    93.0,
                    ["🔥 S级单孔复制！先在装备里只留 1 颗最高阶主力技能强化再复制，100% 精准翻倍"],
                    "★ 必买·复制器",
                )
            return (
                66.0,
                ["功能工具：拆出旧过渡装里的神级强化，或拆除带致命邪异诅咒的装备"],
                "拆装工具",
            )

        # 2) 装备增幅/镶嵌强化（增幅器 / 相邻增幅器 / 基础属性 / 额外充能 / 主动技能）
        if cat == "item_support" or "affix_support_" in cid or "affix_item_" in cid:
            if "support_all" in cid or "强化增幅器" in nm:
                return (
                    94.0,
                    ["💎 57% 胜局标配！放大同装备其余全部插槽(0/15/25/35%)，务必插进 4–8 孔主力大件（别插2孔BKB）"],
                    "★ 必买·增幅器",
                )
            if "support_adjacent" in cid or "相邻插槽" in nm:
                return (
                    90.0,
                    ["⚡ 顶级增幅(+25~100%)！放大正上方与正下方 2 颗强化，必须夹在两颗主力技能强化正中间"],
                    "★ 相邻增幅",
                )
            if "item_stat_bonus" in cid or "基础属性" in nm:
                return (
                    84.0,
                    ["⭐ 32% 胜局标配！放大装备面板与被动(+25~100%)，插在大炮/强袭/希瓦/玲珑心收益极高"],
                    "★ 装备属性",
                )
            if "item_extra_charge" in cid or "额外充能" in nm:
                return (
                    82.0,
                    ["⭐ 极品功能！多 1 次充能，插在刷新球/黑皇杖/风之杖/大推推质变"],
                    "★ 额外充能",
                )
            return (
                76.0,
                ["强化装备主动效果(+25~100%)，适合插在撒旦/希瓦/黑皇杖/风之杖等高频主动装"],
                "主动强化",
            )

        # 3) 邪异诅咒（Eldritch，弄臣 D3+：负面词条，12月7日后放背包也生效！）
        if cat == "eldritch" or "eldritch_" in cid:
            eld_pen = float(mods.get("eldritch_penalty", 0.0))
            is_caster = active_route in ("spell", "cooldown", "support") or primary_attr == "int"
            is_tank = active_route == "tank" or primary_attr == "str"
            is_attack = active_route == "attack" or primary_attr == "agi"

            if "move_speed" in cid or "移动速度" in nm:
                return (
                    26.0,
                    ["🚫 避坑！-移速在 Boss 弹幕战极致命（放背包也生效，绝对别拿！）"],
                    "避坑",
                )
            if "max_health" in cid or "生命值" in nm or "all_stats" in cid:
                sc_e = 34.0 + eld_pen
                return (
                    max(18.0, sc_e),
                    ["⚠ 高危负面：扣血上限易被高难 Boss 秒杀（注意：放背包同样生效！）"],
                    "慎拿",
                )
            if "item_gold_cost" in cid or "商店商品价格" in nm:
                if act >= 3:
                    return (76.0, ["✅ 三幕后期可白嫖负面：商店已快毕业，涨价几乎无影响"], "后期可接")
                return (42.0, ["⚠ 前中期商店涨价极亏经济（放背包也生效），尽量跳过"], "前期避坑")

            # 按英雄职业精准判断可白嫖负面 vs 伤筋动骨负面
            if is_attack and any(k in cid for k in ("intellect", "max_mana", "spell_amplification")):
                return (78.0, ["✅ 物理核可放心白嫖！不吃智力/法强，用无伤负面换高倍率强化"], "安全可接")
            if is_caster and any(k in cid for k in ("agility", "attack_speed", "attack_damage")):
                return (78.0, ["✅ 法核可放心白嫖！不吃攻速/平A，用无伤负面换高倍率强化"], "安全可接")
            if is_tank and any(k in cid for k in ("intellect", "agility")):
                return (76.0, ["✅ 坦克可安全接受！不吃智敏，换取高倍率词条（注意：别选扣血/扣移速）"], "安全可接")
            if (is_attack and any(k in cid for k in ("attack_damage", "attack_speed", "agility"))) or (
                is_caster and any(k in cid for k in ("spell_amplification", "intellect", "max_mana"))
            ) or (is_tank and "strength" in cid):
                return (32.0, ["🚫 避坑！直接削弱本英雄核心输出/主属性（放背包也生效）"], "避坑")
            return (54.0 + eld_pen, ["邪异负面词条（注意：放背包也生效，请确认不伤核心属性再拿）"], "留意负面")

        # 4) 遇敌 NPC 强化（扎皮 / 憨包 / 胖墩 / 玻璃大炮 / 水花）
        if cat == "encounter" or "event_npc_" in cid:
            if "zappy" in cid or "魔抗" in nm or "法术" in nm or "技能增强" in nm:
                return (88.0, ["🔥 扎皮神级增益：+15% 魔抗克终局王 / +8% 法伤纯正面无副作用！"], "★ 必拿增益")
            if "tonko_cooldown" in cid or ("憨包" in nm and "冷却" in nm):
                return (86.0, ["⭐ 憨包 +9% 减 CD（13% 胜局），高性价比核心增益"], "★ 推荐减CD")
            if "glass_cannon" in cid or "玻璃大炮" in nm:
                if active_route == "tank" or float(mods.get("survival_delta", 0.0)) >= 10.0:
                    return (40.0, ["🚫 前排/残命严禁拿玻璃大炮（+10% 承伤极易暴毙）"], "避坑")
                return (74.0, ["远程 C 位可用（+10% 输出/承伤），注意走位防秒杀"], "高风险输出")
            if "splashy" in cid or "深潜" in nm or "水花" in nm:
                return (36.0, ["🚫 水花属性互换收益低，数据实证直接拿金币更赚！"], "拿金币更赚")
            if "grow" in cid or "长大" in nm:
                return (78.0 if active_route == "tank" else 48.0, ["+25% 血量 -25 移速：仅前排坦克拿，脆皮慎拿"], "坦克可用")
            if "shrink" in cid or "缩小" in nm:
                return (76.0 if active_route in ("attack", "spell") else 50.0, ["+65 移速 -15% 血量：远程拉扯躲弹幕好用，血少慎拿"], "移速拉扯")

        # 5) 英雄专属技能强化（核心：对齐 hero_build_profile["core_augments"]["skills"]！）
        sc = 48.0 + RARITY_BONUS.get(ag.get("rarity_tier", "common"), 3.0)
        prof_skill_names = [str(x.get("name") or "") for x in ((hero_profile.get("core_augments") or {}).get("skills") or [])]
        if ag.get("hero_id") == my_hid:
            sc += 16.0
            matched_core_skill = any(
                (sk and (sk in nm or nm in sk or (sk.split("·")[0].strip() in nm and ("·" not in sk or sk.split("·")[1].strip()[:2] in nm))))
                for sk in prof_skill_names
            )
            if matched_core_skill:
                sc += 24.0
                badge = "★ 核心技能"
                reasons.append(f"🔥 {my_hero['name_zh']}通关核心技能强化！单孔升传说→复制器翻倍→塞增幅器")
            elif ag.get("slug") == (my_hero.get("signature_augment") or {}).get("slug"):
                sc += 20.0
                badge = "★ 招牌技能"
                reasons.append(f"🔥 {my_hero['name_zh']}招牌词条，优先升级叠加")
            else:
                reasons.append(f"{my_hero['name_zh']}专属技能强化（次于主力输出技能词条）")
        elif ag.get("hero_id"):
            sc -= 26.0
            reasons.append("非当前英雄技能强化，直接跳过")

        if "额外技能等级" in nm or "冷却" in nm:
            sc += 9.0
            reasons.append("冷却/等级质变倍率，全阶段保值")
        if sb_aug_kws and any(kw in nm or kw in desc for kw in sb_aug_kws):
            sc += 16.0
            badge = "★ 套路核心"
            reasons.insert(0, f"🔥 契合特殊配装「{sb_name_short}」必叠强化")
        for t in ag.get("tags") or []:
            if route_w.get(t, 0) > 0:
                sc += route_w[t] * 4.0
        if any(t in ("Survival", "Healing", "Defense", "Mobility") for t in (ag.get("tags") or [])) and float(mods.get("survival_delta", 0.0)) >= 10.0:
            sc += min(14.0, float(mods["survival_delta"]) * 0.65)
            reasons.insert(0, "当前局势急需保命加权")

        return min(99.0, max(16.0, round(sc, 1))), reasons[:3], badge

    # ------------------------------------------------------------------
    # 30 秒三选一实时打分推荐器（融合流派渐进收束 + 实时局势反向调权）
    # ------------------------------------------------------------------
    def evaluate_choices(
        self,
        candidates: List[Dict[str, Any]],
        my_hero_id: str,
        ally_hero_ids: List[str],
        difficulty: str = "clown",
        route: str = "auto",
        owned_materials: Optional[List[str]] = None,
        owned_souvenirs: Optional[List[str]] = None,
        owned_augments: Optional[List[str]] = None,
        act: int = 1,
        current_gold: int = 1500,
        lives_left: int = 2,
        hp_pct: int = 100,
        special_build_id: str = "",
    ) -> Dict[str, Any]:
        data = self.client.get_data()
        heroes_map = data["heroes"]
        if my_hero_id not in heroes_map:
            my_hero_id = next(iter(heroes_map))

        analysis = self.analyze(
            my_hero_id=my_hero_id,
            ally_hero_ids=ally_hero_ids,
            difficulty=difficulty,
            route=route,
            owned_materials=owned_materials,
            owned_souvenirs=owned_souvenirs,
            owned_augments=owned_augments,
            act=act,
            current_gold=current_gold,
            lives_left=lives_left,
            hp_pct=hp_pct,
            special_build_id=special_build_id,
        )
        selected_special = (analysis.get("special_builds") or {}).get("selected")
        sb_aug_kws = list((selected_special or {}).get("key_augments") or [])
        sb_name_short = str((selected_special or {}).get("name") or "")[:10]
        my_hero = heroes_map[my_hero_id]
        active_route = analysis["routes"]["selected"]
        convergence = analysis["convergence"]
        situation = analysis["situation"]
        mods = situation["modifiers"]
        diff = analysis["difficulty"]
        owned_sv_set = set(owned_souvenirs or [])
        owned_mat_set = set(owned_materials or [])

        # 建立快速索引
        sv_scored_map = {s["id"]: s for s in self._score_souvenirs(
            my_hero, active_route, diff, analysis["squad_analysis"], owned_sv_set, data,
            convergence=convergence, situation=situation, special_build=selected_special,
            hero_profile=analysis.get("hero_build_profile"),
        )}
        sv_raw_map = {s["id"]: s for s in data.get("souvenirs") or []}
        sa_map = data.get("souvenir_augments") or {}
        aug_map = {a["id"]: a for a in data.get("augments") or []}
        aq_scored_map = {a["slug"]: a for a in analysis["antiques_plan"]["recommended"]}
        aq_raw_map = {a["slug"]: a for a in data.get("antiques") or []}
        mat_map = data.get("materials") or {}
        top_aq_ings: Dict[str, List[Dict[str, Any]]] = {}
        for aq in analysis["antiques_plan"]["recommended"][:5]:
            for rec in aq["recipes"][:1]:
                for ing in rec["ingredients"]:
                    top_aq_ings.setdefault(ing["id"], []).append(aq)

        evaluated: List[Dict[str, Any]] = []
        for idx, cand in enumerate(candidates):
            kind = str(cand.get("kind") or "")
            cid = str(cand.get("id") or "")
            slot_label = cand.get("slot_label") or f"选项 {idx + 1}"

            entry: Dict[str, Any] = {
                "slot_label": slot_label,
                "kind": kind,
                "id": cid,
                "name_zh": cand.get("name") or cid,
                "kind_label": kind,
                "icon_url": "",
                "effect": "",
                "score": 45.0,
                "grade": "B",
                "verdict_tag": "👍 稳健可用",
                "reasons": [],
                "tags_zh": [],
                "ocr_confidence": cand.get("confidence", 1.0),
            }

            if kind == "souvenir":
                entry["kind_label"] = "纪念品"
                scored = sv_scored_map.get(cid)
                raw_s = sv_raw_map.get(cid)
                if scored:
                    entry["name_zh"] = scored["name_zh"]
                    entry["icon_url"] = scored["icon_url"]
                    entry["effect"] = scored["summary"]
                    entry["score"] = scored["score"]
                    entry["reasons"] = list(scored["reasons"])
                    entry["tags_zh"] = scored["tags_zh"]
                    if cid in owned_sv_set:
                        entry["score"] = max(25.0, entry["score"] - 18.0)
                        entry["reasons"].insert(0, "已持有同类纪念品，注意边际收益")
                elif raw_s:
                    entry["name_zh"] = raw_s["name_zh"]
                    entry["icon_url"] = raw_s["icon_url"]
                    entry["effect"] = raw_s.get("summary") or raw_s.get("description", "")
                    entry["score"] = 36.0
                    entry["reasons"] = ["非当前英雄主池/专属纪念品，通用收益偏低"]
                    entry["tags_zh"] = _tag_zh_list(raw_s.get("tags") or [])

            elif kind == "souvenir_upgrade_pack":
                entry["kind_label"] = "随机纪念品强化"
                pack_bonus = {
                    "pack_legendary": 84.0,
                    "pack_epic": 76.0,
                    "pack_rare": 68.0,
                    "pack_uncommon": 58.0,
                    "pack_common": 50.0,
                }.get(cid, 64.0)
                if len(owned_sv_set) >= 2:
                    entry["score"] = min(94.0, pack_bonus + 8.0)
                    entry["reasons"] = [f"已持有 {len(owned_sv_set)} 件纪念品，随机高阶强化收益稳定"]
                elif len(owned_sv_set) == 1:
                    entry["score"] = pack_bonus
                    entry["reasons"] = ["可定向强化当前已持有纪念品，若另两张新纪念品一般可拿"]
                else:
                    entry["score"] = max(35.0, pack_bonus - 14.0)
                    entry["reasons"] = ["尚未持有核心纪念品，前期优先拿新纪念品定流派"]

            elif kind == "souvenir_augment":
                entry["kind_label"] = "纪念品强化"
                sa = sa_map.get(cid)
                if sa:
                    target_sv_id = sa.get("targetSouvenirId", "")
                    target_sv = sv_raw_map.get(target_sv_id) or {}
                    entry["name_zh"] = sa.get("name", cid)
                    entry["icon_url"] = target_sv.get("icon_url", "")
                    entry["effect"] = sa.get("effect", "")
                    base = 52.0
                    reasons = []
                    if target_sv_id in owned_sv_set:
                        base += 34.0
                        reasons.append(f"直接强化已持有纪念品「{target_sv.get('name_zh', '')}」")
                    elif target_sv_id in sv_scored_map and sv_scored_map[target_sv_id]["score"] >= 75:
                        base += 20.0
                        reasons.append(f"强化本英雄核心纪念品「{target_sv.get('name_zh', '')}」")
                    else:
                        reasons.append("需搭配对应纪念品才能生效")
                    entry["score"] = min(98.0, base)
                    entry["reasons"] = reasons

            elif kind == "augment":
                ag = aug_map.get(cid)
                if ag:
                    entry["kind_label"] = ag.get("category_zh") or "强化词条"
                    entry["name_zh"] = ag["name"]
                    entry["icon_url"] = ag.get("icon_url", "")
                    entry["effect"] = ag.get("description", "")
                    entry["tags_zh"] = _tag_zh_list(ag.get("tags") or [])
                    sc, reasons, _ = self._score_augment_deep(
                        ag=ag,
                        my_hero=my_hero,
                        active_route=active_route,
                        diff=diff,
                        mods=mods,
                        hero_profile=analysis.get("hero_build_profile") or {},
                        sb_aug_kws=sb_aug_kws,
                        sb_name_short=sb_name_short,
                        act=act,
                    )
                    entry["score"] = sc
                    entry["reasons"] = reasons or [f"契合 {ROUTES[active_route]['name_zh']}"]

            elif kind == "antique":
                entry["kind_label"] = "古董成品"
                scored_aq = aq_scored_map.get(cid)
                raw_aq = aq_raw_map.get(cid)
                if scored_aq:
                    entry["name_zh"] = scored_aq["name_zh"]
                    entry["icon_url"] = scored_aq["icon_url"]
                    entry["effect"] = scored_aq["short_summary"]
                    entry["score"] = scored_aq["score"]
                    entry["reasons"] = list(scored_aq["reasons"])
                elif raw_aq:
                    entry["name_zh"] = raw_aq["name_zh"]
                    entry["icon_url"] = raw_aq["icon_url"]
                    entry["effect"] = raw_aq["short_summary"]
                    entry["score"] = 44.0
                    entry["reasons"] = ["不在本英雄首选古董池，视局势决定"]

            elif kind == "extra_item":
                entry["kind_label"] = "商店特惠装"
                ex_it = EXTRA_SHOP_ITEMS.get(cid)
                if ex_it:
                    entry["name_zh"] = ex_it["name_zh"]
                    entry["effect"] = ex_it.get("tip", "")
                    role_w = ROUTES[active_route]["antique_roles"].get(ex_it.get("role", "hybrid"), 0.9)
                    sc = float(ex_it.get("score_base", 72.0)) + (role_w - 1.0) * 10.0
                    entry["score"] = min(96.0, max(30.0, round(sc, 1)))
                    entry["reasons"] = [ex_it.get("tip", "常规强力成品")]

            elif kind == "material":
                entry["kind_label"] = "古董散件"
                mat = mat_map.get(cid)
                if mat:
                    entry["name_zh"] = mat["name_zh"]
                    entry["icon_url"] = mat.get("icon_url", "")
                    entry["effect"] = f"散件价格 {mat.get('cost', 0)} 金"
                    used_aqs = top_aq_ings.get(cid) or []
                    if used_aqs:
                        aq_names = "、".join(a["name_zh"] for a in used_aqs[:2])
                        sc = 68.0 + min(22.0, len(used_aqs) * 8.0)
                        if any(a["completion_pct"] > 0 for a in used_aqs) and cid not in owned_mat_set:
                            sc += 10.0
                            entry["reasons"] = [f"直接补齐半成品古董「{aq_names}」的缺口散件！"]
                        else:
                            entry["reasons"] = [f"本英雄核心古董「{aq_names}」必需合成组件"]
                        entry["score"] = min(96.0, sc)
                    else:
                        entry["score"] = 40.0
                        entry["reasons"] = ["非当前首选古董配方散件，可作属性过渡"]

            grade, verdict_tag = _score_to_grade(entry["score"])
            entry["grade"] = grade
            entry["verdict_tag"] = verdict_tag
            evaluated.append(entry)

        # 标记最高分项为推荐首选，但同时保留原始左/中/右顺序便于玩家对照屏幕直接点选
        best_idx = max(range(len(evaluated)), key=lambda i: evaluated[i]["score"]) if evaluated else -1
        for i, item in enumerate(evaluated):
            item["is_best"] = (i == best_idx and item["score"] >= 45.0)

        best_item = evaluated[best_idx] if best_idx >= 0 else None
        has_equip_choice = any(it.get("kind") in ("antique", "material", "extra_item") for it in evaluated)
        if has_equip_choice:
            hp_ch = analysis.get("hero_build_profile") or {}
            hp_core_ord = [it["id"] for it in (hp_ch.get("core_items") or [])]
            crafting_trees, tree_strategy_line = self._build_crafting_trees(
                recommended_antiques=analysis["antiques_plan"]["recommended"],
                materials_map=mat_map,
                owned_mat_set=owned_mat_set,
                present_ids={it["id"] for it in evaluated if it.get("kind") in ("antique", "material", "extra_item")},
                recommended_ids={it["id"] for it in evaluated if it.get("is_best") and it.get("kind") in ("antique", "material", "extra_item")},
                active_route=active_route,
                situation=situation,
                max_trees=4,
                special_build=selected_special,
                profile_core_item_ids=set(hp_core_ord),
                profile_core_items_ordered=hp_core_ord,
            )
        else:
            crafting_trees, tree_strategy_line = [], ""
        return {
            "my_hero_name": my_hero["name_zh"],
            "active_route_zh": ROUTES[active_route]["name_zh"],
            "difficulty_zh": diff["short_zh"],
            "convergence": convergence,
            "situation": situation,
            "recommended_slot": best_item["slot_label"] if best_item else "",
            "recommended_name": best_item["name_zh"] if best_item else "",
            "choices": evaluated,
            "crafting_trees": crafting_trees,
            "tree_strategy_line": tree_strategy_line,
        }

    # ------------------------------------------------------------------
    # 图鉴快速搜索（供手动三选一对比器使用）
    # ------------------------------------------------------------------
    def search_catalog(self, query: str, my_hero_id: Optional[str] = None, limit: int = 24) -> List[Dict[str, Any]]:
        data = self.client.get_data()
        q = (query or "").strip().lower()
        out: List[Dict[str, Any]] = []

        def _match(*texts: str) -> bool:
            if not q:
                return True
            return any(q in (t or "").lower() for t in texts)

        # 1. 纪念品
        for s in data.get("souvenirs") or []:
            if s.get("only_hero") and my_hero_id and s["only_hero"] != my_hero_id:
                continue
            if _match(s["name_zh"], s["name_en"], s.get("summary", "")):
                out.append({
                    "kind": "souvenir",
                    "kind_label": "纪念品",
                    "id": s["id"],
                    "name": s["name_zh"],
                    "sub": s.get("summary", "")[:48],
                    "icon_url": s.get("icon_url", ""),
                    "prio": 0 if (my_hero_id and (s.get("only_hero") == my_hero_id or my_hero_id in (s.get("main_heroes") or []))) else 2,
                })

        # 2. 英雄技能 & 通用强化
        for ag in data.get("augments") or []:
            if ag.get("hero_id") and my_hero_id and ag["hero_id"] != my_hero_id:
                continue
            if _match(ag["name"], ag.get("description", ""), " ".join(ag.get("aliases") or [])):
                out.append({
                    "kind": "augment",
                    "kind_label": ag.get("category_zh") or "强化词条",
                    "id": ag["id"],
                    "name": ag["name"],
                    "sub": ag.get("description", "")[:48],
                    "icon_url": ag.get("icon_url", ""),
                    "prio": 1 if (my_hero_id and ag.get("hero_id") == my_hero_id) else 3,
                })

        # 3. 古董
        for aq in data.get("antiques") or []:
            if _match(aq["name_zh"], aq["name_en"], aq.get("short_summary", "")):
                out.append({
                    "kind": "antique",
                    "kind_label": "古董",
                    "id": aq["slug"],
                    "name": aq["name_zh"],
                    "sub": aq.get("short_summary", "")[:48],
                    "icon_url": aq.get("icon_url", ""),
                    "prio": 1 if (my_hero_id and my_hero_id in (aq.get("hero_pools") or [])) else 3,
                })

        # 4. 纪念品强化
        sv_map = {s["id"]: s for s in data.get("souvenirs") or []}
        for said, sa in (data.get("souvenir_augments") or {}).items():
            if _match(sa.get("name", ""), sa.get("effect", "")):
                tsv = sv_map.get(sa.get("targetSouvenirId", "")) or {}
                out.append({
                    "kind": "souvenir_augment",
                    "kind_label": "纪念品强化",
                    "id": said,
                    "name": sa.get("name", said),
                    "sub": sa.get("effect", "")[:48],
                    "icon_url": tsv.get("icon_url", ""),
                    "prio": 2,
                })

        # 5. 散件材料
        for mid, mat in (data.get("materials") or {}).items():
            if _match(mat["name_zh"], mat["name_en"]):
                out.append({
                    "kind": "material",
                    "kind_label": "散件",
                    "id": mid,
                    "name": mat["name_zh"],
                    "sub": f"{mat.get('cost', 0)} 金",
                    "icon_url": mat.get("icon_url", ""),
                    "prio": 4,
                })

        # 6. 商店常见常规成品装
        for ex_id, ex_it in EXTRA_SHOP_ITEMS.items():
            if _match(ex_it["name_zh"], ex_it["name_en"], ex_it.get("tip", "")):
                out.append({
                    "kind": "extra_item",
                    "kind_label": "特惠装",
                    "id": ex_id,
                    "name": ex_it["name_zh"],
                    "sub": f"{ex_it.get('cost', 0)} 金 · {ex_it.get('tip', '')[:32]}",
                    "icon_url": "",
                    "prio": 3,
                })

        out.sort(key=lambda x: (x["prio"], len(x["name"])))
        return out[:limit]
