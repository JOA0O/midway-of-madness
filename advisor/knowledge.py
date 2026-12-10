"""Dota 2 迷乱奇境（Midway of Madness）PvE 领域知识库。

包含：
- 6 档难度阶梯与机制缩放（小丑 → 戏子 → 弄臣 → 滑稽艺人 → 傀儡之王 → 疯狂）
- 3 阶段 7 大首领机制、基础属性、站位打法与针对提示
- 5 套构筑流派（自动 / 物理弹幕 / 法术清屏 / 冷却控场 / 生存续航）与标签权重映射
- 4 人小队 PvE 职能诊断维度（承伤 / 清波 / 打王 / 续航）
- 29 位可选英雄的中英文官方名与常见中文俗称别名表（用于高鲁棒 OCR 识别）
"""

from __future__ import annotations

from typing import Any, Dict, List

# ------------------------------------------------------------------
# 难度阶梯（与游戏 7.42a 迷乱奇境完全对齐）
# ------------------------------------------------------------------
DIFFICULTIES: List[Dict[str, Any]] = [
    {
        "id": "clown",
        "tier": 1,
        "name_zh": "1 · 小丑 (Clown)",
        "short_zh": "小丑",
        "mob_atk": "+0%",
        "mob_hp": "+0%",
        "boss_bonus": "+0% / +0%",
        "buyback_gold": 500,
        "survival_weight": 0.90,
        "eldritch_active": False,
        "note": "开荒入门难度，击败第三阶段傀儡之王科里奥克奇即可通关。",
        "tips": [
            "开荒期优先熟悉房间走位、奇观支线和科里奥克奇的聚光圈与救人箱机制。",
            "输出优先成型即可平推，但后排仍需拿 1–2 件护甲/血量/吸血防暴毙。",
        ],
    },
    {
        "id": "jester",
        "tier": 2,
        "name_zh": "2 · 戏子 (Jester)",
        "short_zh": "戏子",
        "mob_atk": "+6%",
        "mob_hp": "+9%",
        "boss_bonus": "+0% / +0%",
        "buyback_gold": 600,
        "survival_weight": 1.05,
        "eldritch_active": False,
        "note": "技能冷却跨关保留，神龛仅恢复部分生命，续航与蓝量管理开始变得关键。",
        "tips": [
            "房间清完前留好关键大招冷却，避免带着全黑技能进首领房。",
            "神龛回复削弱，队伍里最好配 1 名治疗/护盾/回蓝位，或尽早拿吸血与续航纪念品。",
        ],
    },
    {
        "id": "fool",
        "tier": 3,
        "name_zh": "3 · 弄臣 (Fool)",
        "short_zh": "弄臣",
        "mob_atk": "+12%",
        "mob_hp": "+18%",
        "boss_bonus": "+0% / +0%",
        "buyback_gold": 700,
        "survival_weight": 1.18,
        "eldritch_active": True,
        "note": "商店强化、门奖和克兰皮纪念品开始出现「邪异词缀」，高收益伴随高风险。",
        "tips": [
            "邪异词缀能带来质变倍率，但留意负面代价（扣血上限/受击增伤），脆皮勿无脑叠负面。",
            "第二阶段后清怪节奏加快，尽早规划 1 件核心古董的散件合成路线。",
        ],
    },
    {
        "id": "buffoon",
        "tier": 4,
        "name_zh": "4 · 滑稽艺人 (Buffoon)",
        "short_zh": "滑稽艺人",
        "mob_atk": "+18%",
        "mob_hp": "+27%",
        "boss_bonus": "+0% / +0%",
        "buyback_gold": 800,
        "survival_weight": 1.32,
        "eldritch_active": True,
        "note": "前两阶段首领血量降至 50% 时可变为邪异形态，科里奥克奇可在同场变身！",
        "tips": [
            "一、二阶段首领半血进入邪异后会暴涨威胁，提前留好 BKB/位移/减伤与爆发一波压死。",
            "买命涨至 800 金，复活次数归零触发发条诅咒（每次死亡扣 30% 最大生命），务必保命。",
        ],
    },
    {
        "id": "puppet_king",
        "tier": 5,
        "name_zh": "5 · 傀儡之王 (Puppet King)",
        "short_zh": "傀儡之王",
        "mob_atk": "+24%",
        "mob_hp": "+36%",
        "boss_bonus": "+0% / +0%",
        "buyback_gold": 800,
        "survival_weight": 1.48,
        "eldritch_active": True,
        "note": "常规最高档奖励难度，怪群伤害与血量大幅膨胀，考验 4 人分工与古董成型速度。",
        "tips": [
            "前排必须配足护甲/魔抗/减伤，后排必须有解控或位移防邪异首领秒杀。",
            "打王单点伤害要足够快，避免终局科里奥克奇拖入多轮黑暗聚光与连续救人箱。",
        ],
    },
    {
        "id": "madness",
        "tier": 6,
        "name_zh": "6+ · 疯狂无尽 (Madness)",
        "short_zh": "疯狂",
        "mob_atk": "+26%+",
        "mob_hp": "+39%+",
        "boss_bonus": "+2% / +3% 每层",
        "buyback_gold": 800,
        "survival_weight": 1.65,
        "eldritch_active": True,
        "note": "每通关一次永久抬高下局层数（首领同步获得普攻/血量缩放），极致构筑与生存缺一不可。",
        "tips": [
            "极高容错刚需：减伤 + 无敌/魔免 + 百分比/成长型无限叠层机制（如叠攻、叠力量、无限技能循环）。",
            "核心古董（三叉戟、巨人之戒、牛头人角、强袭/魔免类）与邪异上限词条优先级拉满。",
        ],
    },
]

DIFFICULTY_BY_ID: Dict[str, Dict[str, Any]] = {d["id"]: d for d in DIFFICULTIES}


# ------------------------------------------------------------------
# 流派路线定义（与 Deadlock 助手流派切换栏逻辑完全一致）
# ------------------------------------------------------------------
ROUTES: Dict[str, Dict[str, Any]] = {
    "auto": {
        "name_zh": "自动推荐流派",
        "blurb_zh": "结合当前英雄官方推荐路径、4 人小队职能缺口与所选难度动态选择最优构筑方向。",
        "souvenir_tags": {},
        "antique_roles": {},
        "augment_tags": {},
    },
    "attack": {
        "name_zh": "物理平A / 弹幕输出",
        "blurb_zh": "围绕攻速、攻击力、分裂/多重弹道与普攻特效，兼顾物理吸血，极速融化首领与精英。",
        "souvenir_tags": {"Attack": 2.2, "Damage": 1.8, "Crit": 1.6, "Range": 1.4, "Survival": 0.9, "Economy": 0.7},
        "antique_roles": {"weapon": 2.5, "mobility": 1.4, "defense": 1.1, "utility": 0.9, "hybrid": 1.3, "support": 0.5, "caster": 0.4, "spell": 0.4},
        "augment_tags": {"Attack": 2.2, "Damage": 1.8, "Proc": 1.5, "Survival": 0.8},
    },
    "spell": {
        "name_zh": "法术爆发 / 全屏清波",
        "blurb_zh": "主堆技能增强、施法范围、回蓝与连锁法术触发，瞬间蒸发小怪波次与首领召唤物。",
        "souvenir_tags": {"Spell": 2.3, "Damage": 1.7, "Area": 1.8, "Cooldown": 1.5, "Mana": 1.3, "Survival": 0.8},
        "antique_roles": {"caster": 2.5, "spell": 2.5, "support": 1.5, "utility": 1.3, "mobility": 1.2, "hybrid": 1.4, "defense": 0.9, "weapon": 0.4},
        "augment_tags": {"Spell": 2.3, "Damage": 1.7, "Cooldown": 1.5, "Area": 1.5, "Mana": 1.2},
    },
    "cooldown": {
        "name_zh": "冷却连发 / 控场循环",
        "blurb_zh": "极致压缩冷却与充能时间、叠加控制/聚怪与技能触发，实现无缝技能循环与团队控场。",
        "souvenir_tags": {"Cooldown": 2.4, "Control": 1.9, "Spell": 1.6, "Mobility": 1.3, "Mana": 1.2, "Utility": 1.3},
        "antique_roles": {"caster": 2.2, "utility": 2.2, "support": 1.9, "mobility": 1.6, "spell": 1.9, "hybrid": 1.3, "defense": 1.0, "weapon": 0.5},
        "augment_tags": {"Cooldown": 2.5, "Control": 1.9, "Spell": 1.5, "Utility": 1.3, "Mobility": 1.2},
    },
    "survival": {
        "name_zh": "前排承伤 / 团队续航",
        "blurb_zh": "强化护甲、减伤、治疗/护盾与拉怪容错，稳住高难邪异首领与救人箱节奏，保后排无忧输出。",
        "souvenir_tags": {"Survival": 2.4, "Healing": 2.0, "Defense": 2.0, "Control": 1.5, "Utility": 1.4, "Cooldown": 1.1},
        "antique_roles": {"defense": 2.6, "support": 2.1, "mobility": 1.7, "utility": 1.5, "hybrid": 1.2, "caster": 0.8, "spell": 0.8, "weapon": 0.6},
        "augment_tags": {"Survival": 2.4, "Defense": 2.0, "Healing": 1.9, "Control": 1.4, "Cooldown": 1.1},
    },
}

# 将 midwaymadness.org 英雄页面的 recommendedPaths 映射到本引擎 4 条核心流派
PATH_TO_ROUTE: Dict[str, str] = {
    "attack": "attack",
    "physical": "attack",
    "spells": "spell",
    "spell": "spell",
    "magic": "spell",
    "power": "spell",
    "cooldown": "cooldown",
    "control": "cooldown",
    "utility": "cooldown",
    "mobility": "cooldown",
    "survival": "survival",
    "defense": "survival",
    "support": "survival",
    "tank": "survival",
    "healing": "survival",
}


# ------------------------------------------------------------------
# 4 人小队 PvE 职能维度
# ------------------------------------------------------------------
ROLE_META: Dict[str, Dict[str, str]] = {
    "frontline": {"name_zh": "承伤前排", "short": "前排", "desc": "接怪聚怪、吃首领技能、开路与稳住救人节奏"},
    "wave": {"name_zh": "清波 AOE", "short": "清波", "desc": "快速削薄怪群、处理召唤物与高频范围压制"},
    "boss": {"name_zh": "打王单点", "short": "打王", "desc": "高额单体持续/爆发输出，快速压过首领邪异半血阈值"},
    "support": {"name_zh": "续航辅助", "short": "续航", "desc": "团队治疗、护盾、回蓝、加速或减伤，大幅降低减员率"},
}


# ------------------------------------------------------------------
# 3 阶段 7 大首领图鉴（与游戏 7.42a 同步）
# ------------------------------------------------------------------
BOSSES: List[Dict[str, Any]] = [
    {
        "id": "maelrawn_construct",
        "act": 1,
        "act_label": "第一阶段首领",
        "name_zh": "麦尔朗造物（潮汐猎人）",
        "archetype": "近战控场",
        "hp": "15,000",
        "armor": 4,
        "mr": "30%",
        "positioning": "分散站位，留出横移躲招的空间，别让全队吃同一发大范围控制。",
        "counter_tip": "📊300万局数据：潮汐双控+减速，阵亡率是双噬魂鬼的 2 倍且金币少 5%！魔免/位移/移速装极关键，前排拉背向。",
        "favors_tags": ["Mobility", "Survival", "Control"],
    },
    {
        "id": "clockwork_savior",
        "act": 1,
        "act_label": "第一阶段首领",
        "name_zh": "机械救世主（帕格纳）",
        "archetype": "守卫施法型",
        "hp": "12,500",
        "armor": 4,
        "mr": "30%",
        "positioning": "分开角度输出，盯紧幽冥守卫位置并优先拆掉，预留拉断生命汲取的退路。",
        "counter_tip": "📊300万局数据：帕格纳几乎纯魔伤且瞬间爆发极高，护甲坦克在这里基本没用！远程先拆守卫，小队配合拉断吸取。",
        "favors_tags": ["Attack", "Range", "Survival"],
    },
    {
        "id": "twin_lifestealers",
        "act": 1,
        "act_label": "第一阶段首领",
        "name_zh": "噬魂鬼双首领",
        "archetype": "双近战猎手",
        "hp": "8,500 / 只",
        "armor": 4,
        "mr": "35%",
        "positioning": "任意一只进入狂暴立刻拉开拉扯；一只钻入队友体内后，其余人马上远离被感染队友。",
        "counter_tip": "📊300万局数据：一幕最简单且人均金币最高的首领！几乎纯物理伤害、爆发低，一名高护甲前排（如斧王）即可轻松抗住。",
        "favors_tags": ["Mobility", "Survival", "Control"],
    },
    {
        "id": "etherean_construct",
        "act": 2,
        "act_label": "第二阶段首领",
        "name_zh": "埃斯瑞安构装体（巫妖）",
        "archetype": "冰系弹道与区域封锁",
        "hp": "35,000",
        "armor": 11,
        "mr": "30%",
        "positioning": "与队友和冰柱保持间距防连环霜冻弹射，横向躲弹道并预留回切路径。",
        "counter_tip": "📊300万局数据：二幕最致命首领（通过率仅 91%），超高魔法伤害！进二幕王前可临时买便宜魔抗装，打完故意丢在竞技场地上，避免污染下间商店货池！",
        "favors_tags": ["Mobility", "Survival", "Range"],
    },
    {
        "id": "rogue_replica",
        "act": 2,
        "act_label": "第二阶段首领",
        "name_zh": "流浪复制体（斯温）",
        "archetype": "顺劈与环绕盾",
        "hp": "33,000",
        "armor": 11,
        "mr": "30%",
        "positioning": "斯温面向队伍时立刻侧向横移避开顺劈扇面，位移技能务必留给强化挥砍。",
        "counter_tip": "📊300万局数据：二幕最容易且奖励最好的首领！几乎纯物理、小怪不凶，躲开风暴之拳眩晕与正面顺劈即可稳过。",
        "favors_tags": ["Mobility", "Survival", "Defense"],
    },
    {
        "id": "elemental_mimic",
        "act": 2,
        "act_label": "第二阶段首领",
        "name_zh": "元素拟态机（变体精灵）",
        "archetype": "位移与模仿队友招式",
        "hp": "30,000",
        "armor": 11,
        "mr": "30%",
        "positioning": "及时报出被模仿的队友技能；避开波浪形态穿行路径，看到变体攻击落点立刻撤离。",
        "counter_tip": "以高魔伤为主（与巫妖同为全场首次需要魔抗的节点）；持续追踪型输出最省心，避开波浪与模仿高爆。",
        "favors_tags": ["Mobility", "Damage", "Survival"],
    },
    {
        "id": "coriokchi",
        "act": 3,
        "act_label": "第三阶段终局首领",
        "name_zh": "傀儡之王科里奥克奇",
        "archetype": "高魔伤/纯粹爆发与救人箱（65 甲！）",
        "hp": "150,000",
        "armor": 65,
        "mr": "35%",
        "positioning": "远离贴脸（弹跳球随距离散开更好躲）；地暗停手进移动聚光圈；奇迹之轮（直线车轮）已改物理伤害且不再从底部施放，留吹风/风之杖或退至圈外无弹道侧翼！",
        "counter_tip": "📊300万局+12/10更新：15万血/65高甲，2026-12-10补丁后首领魔抗随难度提高且车轮改物理伤害+聚光灯对召唤物2倍伤；全队仍需稳健单体混伤/破甲并集火救棺材队友。",
        "favors_tags": ["Damage", "Survival", "Mobility", "Spell"],
    },
]


# ------------------------------------------------------------------
# 29 位英雄中英文官方名 + 社区常见俗称（OCR 识别词典补充）
# ------------------------------------------------------------------
HERO_ALIASES: Dict[str, List[str]] = {
    "largo": ["朗戈", "largo", "青蛙", "乐师"],
    "legion_commander": ["军团指挥官", "军团", "legion commander", "legioncommander", "lc"],
    "shredder": ["伐木机", "锯木机", "timbersaw", "shredder"],
    "gyrocopter": ["矮人直升机", "直升机", "飞机", "gyrocopter", "gyro"],
    "venomancer": ["剧毒术士", "剧毒", "venomancer", "veno"],
    "sniper": ["狙击手", "火枪", "火枪手", "传说哥", "sniper"],
    "muerta": ["琼英碧灵", "奶绿", "琼英", "muerta"],
    "dark_seer": ["黑暗贤者", "黑贤", "兔子", "dark seer", "darkseer", "ds"],
    "lina": ["莉娜", "火女", "秀逗魔导士", "lina"],
    "hoodwink": ["森海飞霞", "小松鼠", "松鼠", "hoodwink"],
    "troll_warlord": ["巨魔战将", "巨魔", "troll warlord", "trollwarlord"],
    "axe": ["斧王", "axe"],
    "kunkka": ["昆卡", "船长", "海军上将", "kunkka"],
    "mirana": ["米拉娜", "白虎", "月之女祭司", "mirana", "pom"],
    "marci": ["玛西", "马西", "marci"],
    "crystal_maiden": ["水晶室女", "冰女", "crystal maiden", "crystalmaiden", "cm"],
    "kez": ["凯", "鸟人", "kez"],
    "techies": ["工程师", "炸弹人", "地精工程师", "techies"],
    "void_spirit": ["虚无之灵", "紫猫", "虚灵", "void spirit", "voidspirit"],
    "snapfire": ["电炎绝手", "老奶奶", "奶奶", "电炎", "snapfire"],
    "invoker": ["祈求者", "卡尔", "召唤师", "invoker"],
    "arc_warden": ["天穹守望者", "电狗", "弧光守望者", "arc warden", "arcwarden"],
    "dazzle": ["戴泽", "暗影牧师", "暗牧", "dazzle"],
    "mars": ["玛尔斯", "战神", "mars"],
    "oracle": ["神谕者", "神谕", "oracle"],
    "keeper_of_the_light": ["光之守卫", "光法", "keeper of the light", "kotl"],
    "ursa": ["熊战士", "拍拍熊", "拍拍", "ursa"],
    "windrunner": ["风行者", "风行", "windranger", "windrunner", "wr"],
    "spirit_breaker": ["裂魂人", "白牛", "spirit breaker", "spiritbreaker", "sb"],
    "dawnbreaker": ["破晓辰星", "破晓", "锤妹", "大锤", "dawnbreaker", "db"],
    "bex": ["贝格至友", "贝格", "小贝", "波格", "舒格斯", "bex", "bex & bogg", "bogg"],
}

# 古董角色中文标签（完整覆盖 7.42a 全部 6 种 role）
ANTIQUE_ROLE_ZH: Dict[str, str] = {
    "weapon": "物理输出",
    "caster": "法术施法",
    "spell": "法术增强",
    "defense": "生存减伤",
    "mobility": "机动位移",
    "support": "团队辅助",
    "utility": "功能效用",
    "hybrid": "全能混伤",
}

# 标签中文映射（纪念品 / 强化词条通用）
TAG_ZH: Dict[str, str] = {
    "Attack": "普攻",
    "Damage": "伤害",
    "Spell": "法术",
    "Cooldown": "冷却",
    "Survival": "生存",
    "Defense": "防御",
    "Healing": "治疗",
    "Control": "控制",
    "Mobility": "机动",
    "Area": "范围",
    "Mana": "回蓝",
    "Economy": "经济",
    "Utility": "功能",
    "Crit": "暴击",
    "Range": "射程",
    "Proc": "触发",
    "Summon": "召唤",
    "Aura": "光环",
    "Eldritch": "邪异",
}

# 奇异交易所 8 条分支的精确权重与里程碑说明（完全匹配 data['upgrades']['branches'] 的真实 ID）
EXCHANGE_BRANCH_HINTS: Dict[str, Dict[str, Any]] = {
    "shop": {
        "name_zh": "商店",
        "priority_routes": ["attack", "spell", "cooldown", "survival"],
        "tip": "开荒第一性价比：前 3 点即加 50 初始金币与刷新降价，第 4/5 步解锁「额外限时特惠」与「免费刷新」，极大降低商店刷件成本。",
    },
    "resources": {
        "name_zh": "相关资源",
        "priority_routes": ["survival", "attack", "spell", "cooldown"],
        "tip": "保命核心线：第 4 步仅需累计 6 点（150 齿轮）即可拿到「额外初始复活 +1 命」，全难度防团灭最高性价比里程碑！",
    },
    "power": {
        "name_zh": "强化",
        "priority_routes": ["attack", "spell", "cooldown"],
        "tip": "前期稳强度：前 3 点直接加主属性/全属性，第 4 步解锁「初始强化卷轴 +1」，开局第一房立刻起飞。",
    },
    "discounts": {
        "name_zh": "折扣",
        "priority_routes": ["attack", "spell", "cooldown", "survival"],
        "tip": "中后期省金线：商店折扣叠加 + 第 4 步「复活降价 -15%」（4+ 难度买命从 800 金降至 680 金），长局必点。",
    },
    "fortune": {
        "name_zh": "运气",
        "priority_routes": ["spell", "attack", "cooldown"],
        "tip": "上限赌狗线：第 4 步提高传说强化出现概率，第 8 步额外强化商品，适合已经站稳前排后冲高难无尽。",
    },
    "survival": {
        "name_zh": "生存",
        "priority_routes": ["survival"],
        "tip": "4+ 难度前排与脆皮防暴毙线：前 3 点仅 3 点即拿魔抗 + 移速 + 护甲，性价比极高。",
    },
    "attack": {
        "name_zh": "进攻",
        "priority_routes": ["attack"],
        "tip": "物理核专属输出线：前 4 步给攻速/攻击力/80 射程，终极第 8 步「8% 常驻物理吸血」直接质变。",
    },
    "spells": {
        "name_zh": "技能",
        "priority_routes": ["spell", "cooldown"],
        "tip": "法师与冷却核专属线：第 4 步给 5% 常驻冷却缩减，第 6 步 +50 作用范围，终极第 8 步「8% 技能吸血」。",
    },
}

# 奇异交易所具体节点效果的优先级加权（用于计算精确到每一步的开局前推荐加点顺序）
EXCHANGE_EFFECT_WEIGHT: Dict[str, float] = {
    "starting_life": 42.0,                      # 额外初始复活 +1命（神级里程碑）
    "shop_free_reroll": 34.0,                   # 免费刷新 +1次
    "starting_enchantment_scroll": 32.0,        # 初始强化 +1
    "limited_time_offer_slot": 26.0,            # 额外限时特惠位
    "life_cost": 26.0,                          # 复活降价 -15%
    "starting_gold": 25.0,                      # 初始金币
    "cooldown_reduction": 28.0,                 # 冷却缩减
    "bonus_lifesteal": 30.0,                    # 物理吸血
    "bonus_spell_lifesteal": 30.0,              # 技能吸血
    "max_health_per_level": 23.0,               # 每级生命
    "bonus_primary_stat": 22.0,                 # 主属性
    "bonus_all_stat": 21.0,                     # 全属性
    "bonus_armor": 22.0,                        # 护甲
    "bonus_magic_resistance": 20.0,             # 魔抗
    "bonus_movement_speed": 21.0,               # 移速（躲 Boss 技能神属性）
    "shop_reroll_cost": 19.0,                   # 刷新降价
    "shop_discount_amount": 20.0,               # 商店折扣
    "bonus_attack_damage": 22.0,                # 攻击力
    "bonus_attack_speed": 23.0,                 # 攻速
    "bonus_attack_range": 24.0,                 # 攻距
    "bonus_spell_amp": 23.0,                    # 技能增强
    "bonus_cast_range": 20.0,                   # 施法距离
    "bonus_aoe": 24.0,                          # 作用范围
    "max_mana_per_level": 18.0,                 # 每级魔法
    "potion_effectiveness": 16.0,               # 强效药水
    "legendary_augment_chance": 24.0,           # 传说强化概率
    "starting_enchantment_scroll_upgrade": 22.0,
    "shop_item_slot": 24.0,
    "max_life_starting_life": 28.0,
}

# 常规核心装合成用到的补充基础件（不在古董 108 散件表内，供常规核心装合成树递归展开）
EXTRA_BASE_MATERIALS: Dict[str, Dict[str, Any]] = {
    "demon-edge": {"name_zh": "恶魔刀锋", "name_en": "Demon Edge", "cost": 2200},
    "platemail": {"name_zh": "板甲", "name_en": "Platemail", "cost": 1400},
    "eaglesong": {"name_zh": "鹰歌弓", "name_en": "Eaglesong", "cost": 2800},
    "javelin": {"name_zh": "标枪", "name_en": "Javelin", "cost": 900},
    "blitz-knuckles": {"name_zh": "闪电指套", "name_en": "Blitz Knuckles", "cost": 1000},
    "tiara-of-selemene": {"name_zh": "赛莉蒙妮之冕", "name_en": "Tiara of Selemene", "cost": 1700},
    "soul-booster": {
        "name_zh": "镇魂石",
        "name_en": "Soul Booster",
        "cost": 3000,
        "ingredients": ["point-booster", "vitality-booster", "energy-booster"],
    },
    "oblivion-staff": {
        "name_zh": "空明杖",
        "name_en": "Oblivion Staff",
        "cost": 1625,
        "ingredients": ["quarterstaff", "robe-of-the-magi", "sages-mask"],
    },
}

# 迷乱奇境商店常见常规 Dota 2 成品/散件补充库（含完整合成配方，用于常规核心装合成树与商店打分）
EXTRA_SHOP_ITEMS: Dict[str, Dict[str, Any]] = {
    "aghanims-shard": {"name_zh": "阿哈利姆魔晶", "name_en": "Aghanim's Shard", "cost": 1400, "role": "hybrid", "score_base": 84.0, "tip": "迷乱奇境核心质变装，打折到 1120 金性价比极高！"},
    "octarine-core": {"name_zh": "玲珑心", "name_en": "Octarine Core", "cost": 4800, "role": "cooldown", "score_base": 84.0, "core_tree": True, "ingredients": ["soul-booster", "tiara-of-selemene"], "tip": "全技能冷却缩减+蓝血上限，法系/冷却流核心神器"},
    "mekansm": {"name_zh": "梅肯斯姆", "name_en": "Mekansm", "cost": 1775, "role": "defense", "score_base": 70.0, "ingredients": ["headdress", "chainmail"], "tip": "团队瞬间群体回血+护甲光环，高难/缺续航队实用"},
    "headdress": {"name_zh": "恢复头巾", "name_en": "Headdress", "cost": 425, "role": "defense", "score_base": 62.0, "tip": "425 金廉价团队回血光环，前期稳血过渡性价比不错"},
    "guardian-greaves": {"name_zh": "卫士胫甲", "name_en": "Guardian Greaves", "cost": 4950, "role": "defense", "score_base": 80.0, "core_tree": True, "ingredients": ["arcane-boots", "mekansm", "cloak"], "tip": "驱散+群奶+群回蓝，辅助/前排高难神装"},
    "black-king-bar": {"name_zh": "黑皇杖", "name_en": "Black King Bar", "cost": 4050, "role": "defense", "score_base": 86.0, "core_tree": True, "ingredients": ["ogre-axe", "mithril-hammer"], "tip": "减益免疫防邪异首领连环控制秒杀，高难保命王牌"},
    "daedalus": {"name_zh": "代达罗斯之殇", "name_en": "Daedalus", "cost": 5100, "role": "weapon", "score_base": 86.0, "core_tree": True, "ingredients": ["crystalys", "demon-edge"], "tip": "顶级物理暴击倍率，平A弹幕流后期伤害质变"},
    "assault-cuirass": {"name_zh": "强袭胸甲", "name_en": "Assault Cuirass", "cost": 5125, "role": "weapon", "score_base": 85.0, "core_tree": True, "ingredients": ["platemail", "hyperstone", "chainmail"], "tip": "团队加甲加攻速 + 敌方减甲，极克 65 护甲科里奥克奇！"},
    "eye-of-skadi": {"name_zh": "斯嘉蒂之眼", "name_en": "Eye of Skadi", "cost": 5300, "role": "weapon", "score_base": 79.0, "core_tree": True, "ingredients": ["ultimate-orb", "ultimate-orb", "point-booster"], "tip": "全属性撑血+攻击减速，兼顾输出与防暴毙"},
    "satanic": {"name_zh": "撒旦之邪力", "name_en": "Satanic", "cost": 5050, "role": "weapon", "score_base": 85.0, "core_tree": True, "ingredients": ["reaver", "claymore", "morbid-mask"], "tip": "驱散+爆发吸血，物理大核高难站撸保命核心"},
    "heart-of-tarrasque": {"name_zh": "恐鳌之心", "name_en": "Heart of Tarrasque", "cost": 5200, "role": "defense", "score_base": 80.0, "core_tree": True, "ingredients": ["reaver", "vitality-booster"], "tip": "巨额血量上限与脱战回血，前排承伤终极肉装"},
    "shivas-guard": {"name_zh": "希瓦的守护", "name_en": "Shiva's Guard", "cost": 5175, "role": "caster", "score_base": 83.0, "core_tree": True, "ingredients": ["platemail", "veil-of-discord"], "tip": "高额护甲+范围法伤增幅+减攻速，前排法师通用神装"},
    "bloodstone": {"name_zh": "血精石", "name_en": "Bloodstone", "cost": 4400, "role": "caster", "score_base": 84.0, "core_tree": True, "ingredients": ["voodoo-mask", "soul-booster"], "tip": "技能范围加成+爆发法术吸血，法核站撸保命神器"},
    "refresher-orb": {"name_zh": "刷新球", "name_en": "Refresher Orb", "cost": 5000, "role": "cooldown", "score_base": 85.0, "core_tree": True, "ingredients": ["perseverance", "perseverance"], "tip": "双倍大招一波融化首领，长 CD 大招英雄质变装"},
    "mjollnir": {"name_zh": "雷神之锤", "name_en": "Mjollnir", "cost": 5500, "role": "weapon", "score_base": 84.0, "core_tree": True, "ingredients": ["maelstrom", "hyperstone"], "tip": "高频闪电链清波极快且魔法伤害无视科里奥克奇 65 护甲"},
    "gleipnir": {"name_zh": "缚灵索", "name_en": "Gleipnir", "cost": 5450, "role": "caster", "score_base": 80.0, "core_tree": True, "ingredients": ["maelstrom", "rod-of-atos"], "tip": "范围缠绕控群+闪电清波，兼顾控制与 AOE"},
    "butterfly": {"name_zh": "蝴蝶", "name_en": "Butterfly", "cost": 5450, "role": "weapon", "score_base": 80.0, "core_tree": True, "ingredients": ["eaglesong", "talisman-of-evasion", "quarterstaff"], "tip": "高敏捷攻速与闪避，敏捷物理核攻防一体"},
    "monkey-king-bar": {"name_zh": "金箍棒", "name_en": "Monkey King Bar", "cost": 4700, "role": "weapon", "score_base": 80.0, "core_tree": True, "ingredients": ["demon-edge", "javelin", "blitz-knuckles"], "tip": "克敌机先+魔法特效触发，打高护甲/闪避首领稳定输出"},
    "radiance": {"name_zh": "辉耀", "name_en": "Radiance", "cost": 4700, "role": "defense", "score_base": 77.0, "core_tree": True, "ingredients": ["sacred-relic", "talisman-of-evasion"], "tip": "持续灼烧清杂+范围致盲，前排承伤清波神器"},
    "eternal-shroud": {"name_zh": "永世法衣", "name_en": "Eternal Shroud", "cost": 3600, "role": "defense", "score_base": 79.0, "core_tree": True, "ingredients": ["cloak", "ogre-axe", "ring-of-health"], "tip": "高魔抗+受击回蓝，专克帕格纳/巫妖/科里奥克奇法伤"},
    "pipe-of-insight": {"name_zh": "洞察烟斗", "name_en": "Pipe of Insight", "cost": 3725, "role": "defense", "score_base": 79.0, "core_tree": True, "ingredients": ["headdress", "cloak"], "tip": "全队魔法护盾，高难防首领全屏法爆团灭"},
    "crimson-guard": {"name_zh": "赤红甲", "name_en": "Crimson Guard", "cost": 3725, "role": "defense", "score_base": 77.0, "core_tree": True, "ingredients": ["vanguard", "helm-of-iron-will"], "tip": "团队物理格挡，扛小怪群与双噬魂鬼/斯温极稳"},
    "linkens-sphere": {"name_zh": "林肯法球", "name_en": "Linken's Sphere", "cost": 4800, "role": "defense", "score_base": 74.0, "ingredients": ["perseverance", "ultimate-orb"], "tip": "挡致命单体指向控制，兼顾全属性与双回"},
    "scythe-of-vyse": {"name_zh": "邪恶镰刀", "name_en": "Scythe of Vyse", "cost": 5200, "role": "cooldown", "score_base": 78.0, "core_tree": True, "ingredients": ["mystic-staff", "tiara-of-selemene"], "tip": "高额回蓝+硬控精英怪，法师稳定控场"},
    "moon-shard": {"name_zh": "银月之晶", "name_en": "Moon Shard", "cost": 4000, "role": "weapon", "score_base": 77.0, "ingredients": ["hyperstone", "hyperstone"], "tip": "超高攻速可吞服不占格子，物理大核后期提升"},
    "kaya-and-sange": {"name_zh": "散慧对剑", "name_en": "Kaya and Sange", "cost": 4000, "role": "caster", "score_base": 82.0, "core_tree": True, "ingredients": ["kaya", "sange"], "tip": "法伤+回蓝+坦度抗性一体，法师万金油"},
    "sange-and-yasha": {"name_zh": "散夜对剑", "name_en": "Sange and Yasha", "cost": 4000, "role": "weapon", "score_base": 80.0, "core_tree": True, "ingredients": ["sange", "yasha"], "tip": "移速攻速+状态抗性+吸血增强，全能战士装"},
    "yasha-and-kaya": {"name_zh": "慧夜对剑", "name_en": "Yasha and Kaya", "cost": 4000, "role": "caster", "score_base": 80.0, "core_tree": True, "ingredients": ["yasha", "kaya"], "tip": "施法加速+移速+技能增强，连招法师顺手"},
    "holy-locket": {"name_zh": "圣化护腕", "name_en": "Holy Locket", "cost": 2250, "role": "defense", "score_base": 74.0, "ingredients": ["headdress", "energy-booster"], "tip": "增强治疗与续航充能，辅助/奶妈队高难救场性价比高"},
    "solar-crest": {"name_zh": "炎阳纹章", "name_en": "Solar Crest", "cost": 2575, "role": "defense", "score_base": 74.0, "ingredients": ["pavise", "chainmail", "wind-lace"], "tip": "高额护盾+攻速护甲增益，辅助保核或自身防暴毙好用"},
    "veil-of-discord": {"name_zh": "纷争面纱", "name_en": "Veil of Discord", "cost": 1725, "role": "caster", "score_base": 72.0, "ingredients": ["helm-of-iron-will", "crown"], "tip": "低价护甲回血+范围法伤易伤，前期法师过渡很赚"},
    "aeon-disk": {"name_zh": "永恒之盘", "name_en": "Aeon Disk", "cost": 3000, "role": "defense", "score_base": 82.0, "core_tree": True, "ingredients": ["vitality-booster", "energy-booster"], "tip": "防首领一击秒杀的终极免死护盾，0 命残血局保命神装"},
    "lotus-orb": {"name_zh": "莲花宝珠", "name_en": "Lotus Orb", "cost": 3850, "role": "defense", "score_base": 77.0, "core_tree": True, "ingredients": ["perseverance", "platemail", "energy-booster"], "tip": "高护甲回蓝+强力弱驱散，防控制与反制指向技能"},
    "heavens-halberd": {"name_zh": "天堂之戟", "name_en": "Heaven's Halberd", "cost": 3550, "role": "defense", "score_base": 72.0, "ingredients": ["sange", "talisman-of-evasion"], "tip": "闪避+吸血增强+缴械精英物理怪，前排稳血实用"},
    "glimmer-cape": {"name_zh": "微光披风", "name_en": "Glimmer Cape", "cost": 2150, "role": "defense", "score_base": 74.0, "ingredients": ["shadow-amulet", "shawl"], "tip": "低价高魔抗+魔法护盾，辅助救残血队友性价比极高"},
    "force-staff": {"name_zh": "原力法杖", "name_en": "Force Staff", "cost": 2200, "role": "defense", "score_base": 76.0, "ingredients": ["staff-of-wizardry", "fluffy-hat"], "tip": "关键位移躲首领地板技，高难保命拉扯神器"},
    "vladmirs-offering": {"name_zh": "弗拉迪米尔的祭品", "name_en": "Vladmir's Offering", "cost": 2200, "role": "defense", "score_base": 75.0, "ingredients": ["morbid-mask", "ring-of-protection", "sages-mask"], "tip": "全队物理吸血+攻击力+护甲回蓝光环，物理队必出 1 件"},
    "ethereal-blade": {"name_zh": "虚灵之刃", "name_en": "Ethereal Blade", "cost": 5375, "role": "caster", "score_base": 81.0, "core_tree": True, "ingredients": ["aether-lens", "ghost-scepter"], "tip": "施法距离+回蓝+法伤增幅，爆发法师后期毕业件"},
    "rod-of-atos": {"name_zh": "阿托斯之棍", "name_en": "Rod of Atos", "cost": 2250, "role": "caster", "score_base": 68.0, "ingredients": ["staff-of-wizardry", "vitality-booster"], "tip": "血量与稳定缠绕控制，前期法师过渡并可转缚灵索"},
    "dagon": {"name_zh": "达贡之神力", "name_en": "Dagon", "cost": 2850, "role": "caster", "score_base": 73.0, "ingredients": ["point-booster", "crown", "wizard-hat"], "tip": "自带技能吸血+瞬间单体爆发，法核续航秒精英好用"},
    "ghost-scepter": {"name_zh": "幽魂权杖", "name_en": "Ghost Scepter", "cost": 1500, "role": "defense", "score_base": 68.0, "tip": "低价物理免疫保命，防菜刀小怪/双噬魂鬼贴脸秒杀"},
    "arcane-boots": {"name_zh": "奥术鞋", "name_en": "Arcane Boots", "cost": 1400, "role": "cooldown", "score_base": 72.0, "ingredients": ["boots-of-speed", "ring-of-protection"], "tip": "团队回蓝续航，缺蓝法师与辅助前期核心过渡鞋"},
    "power-treads": {"name_zh": "动力鞋", "name_en": "Power Treads", "cost": 1400, "role": "weapon", "score_base": 72.0, "ingredients": ["boots-of-speed", "gloves-of-haste", "belt-of-strength"], "tip": "高攻速+切属性撑血，物理输出最稳前期鞋"},
    "phase-boots": {"name_zh": "相位鞋", "name_en": "Phase Boots", "cost": 1500, "role": "weapon", "score_base": 71.0, "ingredients": ["boots-of-speed", "chainmail", "blades-of-attack"], "tip": "高移速穿怪+护甲攻击力，近战走位躲技能极顺手"},
    "maelstrom": {"name_zh": "漩涡", "name_en": "Maelstrom", "cost": 2950, "role": "weapon", "score_base": 79.0, "ingredients": ["mithril-hammer", "gloves-of-haste", "javelin"], "tip": "高性价比闪电链清波核心，无视高护甲且可升雷神之锤/缚灵索"},
    "manta-style": {"name_zh": "幻影斧", "name_en": "Manta Style", "cost": 4650, "role": "weapon", "score_base": 82.0, "core_tree": True, "ingredients": ["yasha", "ultimate-orb"], "tip": "弱驱散解负面+分身躲致命技能，敏捷物理核高难保命输出一体"},
    "orchid-malevolence": {"name_zh": "紫怨", "name_en": "Orchid Malevolence", "cost": 3275, "role": "weapon", "score_base": 76.0, "ingredients": ["oblivion-staff", "oblivion-staff"], "tip": "高攻速回蓝+增伤沉默，可升级血棘融化首领"},
    "bloodthorn": {"name_zh": "血棘", "name_en": "Bloodthorn", "cost": 6625, "role": "weapon", "score_base": 86.0, "core_tree": True, "ingredients": ["orchid-malevolence", "hyperstone"], "tip": "全队必中魔伤增幅，对 65 甲科里奥克奇爆发极高"},
    "hurricane-pike": {"name_zh": "飓风长戟", "name_en": "Hurricane Pike", "cost": 4450, "role": "weapon", "score_base": 83.0, "core_tree": True, "ingredients": ["dragon-lance", "force-staff"], "tip": "射程+撑血+关键位移躲地板技，远程物理核毕业装"},
    "diffusal-blade": {"name_zh": "净魂之刃", "name_en": "Diffusal Blade", "cost": 2500, "role": "weapon", "score_base": 70.0, "ingredients": ["blade-of-alacrity", "robe-of-the-magi"], "tip": "廉价高敏捷与法球伤害，前期物理平滑过渡"},
    "nullifier": {"name_zh": "否决坠饰", "name_en": "Nullifier", "cost": 4375, "role": "weapon", "score_base": 74.0, "ingredients": ["sacred-relic", "helm-of-iron-will"], "tip": "高攻击与护甲，持续驱散精英怪增益"},
    "revenants-brooch": {"name_zh": "英灵胸针", "name_en": "Revenant's Brooch", "cost": 3300, "role": "caster", "score_base": 82.0, "core_tree": True, "ingredients": ["crystalys", "voodoo-mask"], "tip": "普攻转魔法暴击+技能吸血，专克 65 护甲终局王"},
    "abyssal-blade": {"name_zh": "深渊之刃", "name_en": "Abyssal Blade", "cost": 6250, "role": "defense", "score_base": 76.0, "ingredients": ["vanguard", "mithril-hammer"], "tip": "高血量格挡+无视魔免晕眩打断精英首领"},
    "blade-mail": {"name_zh": "刃甲", "name_en": "Blade Mail", "cost": 2100, "role": "defense", "score_base": 73.0, "ingredients": ["broadsword", "chainmail"], "tip": "高性价比护甲与反伤，前排抗伤补输出实用"},
    "euls-scepter": {"name_zh": "Eul的神圣法杖", "name_en": "Eul's Scepter of Divinity", "cost": 2600, "role": "cooldown", "score_base": 75.0, "ingredients": ["staff-of-wizardry", "wind-lace", "void-stone"], "tip": "移速回蓝+吹风驱散躲秒杀技能，法师保命神装"},
    "wind-waker": {"name_zh": "风之杖", "name_en": "Wind Waker", "cost": 6800, "role": "cooldown", "score_base": 84.0, "core_tree": True, "ingredients": ["euls-scepter", "mystic-staff"], "tip": "移动吹风救自己与队友，高难防团灭终极保命装"},
    "ultimate-scepter": {"name_zh": "阿哈利姆神杖", "name_en": "Aghanim's Scepter", "cost": 4200, "role": "cooldown", "score_base": 83.0, "core_tree": True, "ingredients": ["point-booster", "ogre-axe", "blade-of-alacrity", "staff-of-wizardry"], "tip": "解锁英雄终极技能形态，0CD飞斧巨魔/水上乐园船长/无限大招凯等特殊配装核心"},
    "armlet": {"name_zh": "莫尔迪基安的臂章", "name_en": "Armlet of Mordiggian", "cost": 2500, "role": "weapon", "score_base": 78.0, "ingredients": ["helm-of-iron-will", "gloves-of-haste", "blades-of-attack"], "tip": "300万局近战神装！斧王(61%)/凯(67%)/军团(59%)/巨魔(61%)/玛西(57%)高胜率性价比之王"},
    "parasma": {"name_zh": "帕拉斯玛（圣斧）", "name_en": "Parasma", "cost": 5975, "role": "caster", "score_base": 85.0, "core_tree": True, "ingredients": ["witch-blade", "mystic-staff"], "tip": "300万局魔伤打王毕业装！降魔抗专克科里奥克奇，琼英碧灵买后胜率高达 82%（剧毒70%/火女70%/紫猫67%）"},
    "witch-blade": {"name_zh": "巫师之刃", "name_en": "Witch Blade", "cost": 2775, "role": "caster", "score_base": 77.0, "ingredients": ["blitz-knuckles", "chainmail", "robe-of-the-magi"], "tip": "高攻速+护甲+智力持续魔伤，平滑直通帕拉斯玛"},
    "ancient-janggo": {"name_zh": "韧鼓", "name_en": "Drum of Endurance", "cost": 1650, "role": "support", "score_base": 75.0, "ingredients": ["robe-of-the-magi", "wind-lace"], "tip": "300万局法系/辅助高性价比光环装（剧毒68%/炸弹58%/黑贤56%/冰女52%）"},
    "bfury": {"name_zh": "狂战斧", "name_en": "Battle Fury", "cost": 4100, "role": "weapon", "score_base": 77.0, "ingredients": ["broadsword", "claymore"], "tip": "近战分裂清波+回蓝回血，凯(58%)与军团(55%，可钉住+4.9%)清怪核心"},
}

# 热门英雄开局技能加点专家覆盖（slot 优先级：主升, 副升, 1级过渡；其余英雄自动根据流派与招牌词条推导）
HERO_SKILL_ORDER_OVERRIDES: Dict[str, Dict[str, Any]] = {
    "gyrocopter": {"primary": "E", "secondary": "Q", "value_one": "W", "tip": "1 级点 Q 清首波，随后主 E 高射火炮配合普攻/弹幕清屏，副 Q 火箭弹幕（拿到火箭炮架质变），W 留 1 级控精英，有 R 点 R。"},
    "crystal_maiden": {"primary": "Q", "secondary": "E", "value_one": "W", "tip": "主 Q 冰霜新星打全屏清波与套盾，副 E 奥术光环保障全队蓝量不断档，W 冰封禁制 1 级控场/奶队友，有 R 点 R。"},
    "shredder": {"primary": "E", "secondary": "Q", "value_one": "W", "tip": "1 级点 E 活性护甲直接站住前排，主 E 副 Q 死亡旋风近身绞肉，W 锯链 1 级位移拉怪，6 级点出 R 锯齿飞轮清波质变。"},
    "lina": {"primary": "Q", "secondary": "E", "value_one": "W", "tip": "主 Q 龙破斩清波且可配合专属无敌躲技能，副 E 炽魂叠攻速移速打首领，W 光击阵 1 级打断控场，有 R 神灭斩必点。"},
    "legion_commander": {"primary": "W", "secondary": "E", "value_one": "Q", "tip": "主 W 强攻（强力驱散+攻速回血/灼烧），副 E 勇气之霎站撸续航，Q 压倒性优势 1 级清杂加速，有 R 决斗必点叠攻击力。"},
    "dark_seer": {"primary": "W", "secondary": "E", "value_one": "Q", "tip": "主 W 离子外壳铺地清波核心，副 E 奔腾拉扯救队友加回血，Q 真空 1 级聚怪，有 R 复制之墙必点。"},
    "hoodwink": {"primary": "Q", "secondary": "W", "value_one": "E", "tip": "主 Q 爆栗出击弹射清波，副 W 野地奇袭稳定群控，E 密林奔走 1 级机动种树，有 R 一箭穿心必点刷冷却叠法强。"},
    "kunkka": {"primary": "W", "secondary": "Q", "value_one": "E", "tip": "主 W 潮汐使者双充能水刀清屏，副 Q 洪流衔接控制，E 标记 1 级保命回拉，有 R 幽灵船必点拿团队朗姆酒减伤。"},
    "largo": {"primary": "E", "secondary": "Q", "value_one": "W", "tip": "围绕 R 两栖狂想曲踩拍切治疗与增益，前期主 E/Q 保续航与功能，有 R 必点并优先抢两栖狂想曲额外等级词条。"},
    "sniper": {"primary": "Q", "secondary": "E", "value_one": "W", "tip": "1 级点 Q 榴弹减速清小怪，主 Q/E 瞄准稳住安全射程，副 W 爆头压首领血线，注意尾刀队长叠经济与输出。"},
    "venomancer": {"primary": "E", "secondary": "W", "value_one": "Q", "tip": "主 E 瘟疫守卫铺场自动打怪且卡位，副 W 毒刺持续挂伤，Q 瘴气 1 级减速开团，有 R 必点清精英。"},
    "troll_warlord": {"primary": "E", "secondary": "W", "value_one": "Q", "tip": "主 E 热血战魂狂叠攻速融化首领，副 W 旋风飞斧清波兼致盲保命，Q 切换形态 1 级够用，有 R 战斗专注保命防秒。"},
    "muerta": {"primary": "E", "secondary": "Q", "value_one": "W", "tip": "主 E 神枪在手双重射击打爆清波与单点，副 Q 弹跳子弹补伤害，W 唤魂 1 级控场减速，有 R 越界无视护甲融化 65 甲科里奥克奇！"},
    "axe": {"primary": "E", "secondary": "Q", "value_one": "W", "tip": "主 E 反击螺旋贴脸转清怪核心，副 Q 狂战士之吼强嘲讽加高额护甲扛首领，W 1 级提速，有 R 淘汰之刃收割。"},
    "dawnbreaker": {"primary": "Q", "secondary": "E", "value_one": "W", "tip": "主 Q 星破天惊三连锤清波兼眩晕（必出魔晶免控自由移动），副 E 熠熠生辉稳定暴击奶队友，W 上界重锤 1 级位移拉扯，有 R 天光现世必点（拿脉冲星/闪光重锤 1 级即可学 R！）。"},
    "bex": {"primary": "Q", "secondary": "E", "value_one": "W", "tip": "主 Q 寰宇魔物缠绕+召唤魔物叠疯狂值（魔晶死亡分裂），副 E 舒格斯尖啸持续法爆（开大期间变全向 AOE！），W 邪异之握 1 级群拉减速，有 R 神嚎之沌必点（拿鲸吞宝珠 1 级可学 R 滚球滚雪球！）。"},
}


# ------------------------------------------------------------------
# 局前特殊配装流派库（精选自迷乱奇境图鉴 miluantujian.com 官方精选 & 高赞构筑广场）
# 选定后将自动同步至交易所推荐、商店标星、三选一加权、左侧常驻古董面板与右侧合成树！
# ------------------------------------------------------------------
SPECIAL_BUILDS: Dict[str, List[Dict[str, Any]]] = {
    "troll_warlord": [
        {
            "id": "troll_0cd_axes",
            "name": "0CD 呼啦圈 · 滚轮飞斧流",
            "tag": "冷却融王",
            "source": "迷乱图鉴 ★17赞",
            "route": "cooldown",
            "core_souvenirs": ["item_dark_carnival_relic_oyo_malt_draught", "item_dark_carnival_relic_berserkers_blood", "item_dark_carnival_relic_goblins_greed"],
            "core_antiques": ["spell-prism", "quickening-charm", "paladin-sword"],
            "core_items": ["ultimate-scepter", "wind-waker", "octarine-core"],
            "display_items": ["阿哈利姆神杖", "法术棱镜", "瑞斯图尔的奉献", "风之杖", "玲珑心"],
            "key_augments": ["飞斧冷却", "飞斧蓝耗", "飞斧伤害"],
            "decision_tip": "直奔 A杖 + 法术棱镜，强化全锁「飞斧冷却/蓝耗」堆满 0CD；飞斧次要施法绑鼠标滚轮↓，8秒融化难3木偶王。",
        },
        {
            "id": "troll_katana_helix",
            "name": "太刀反击站撸流",
            "tag": "平A暴击",
            "source": "迷乱图鉴广场",
            "route": "attack",
            "core_souvenirs": ["item_dark_carnival_relic_blade_dance", "item_dark_carnival_relic_counter_helix"],
            "core_antiques": ["paladin-sword", "penta-edged-sword", "slippers-of-the-abyss"],
            "core_items": ["satanic", "daedalus", "butterfly", "sange-and-yasha"],
            "display_items": ["撒旦之邪力", "代达罗斯之殇", "蝴蝶", "散夜对剑", "骑士剑"],
            "key_augments": ["热血战魂", "太刀", "属性和被动加成"],
            "decision_tip": "开局抓「尤涅若的武士刀」或「战斧」即可无脑转平A，前期先补吸血/魔晶稳血，后期大炮堆属性直接站撸。",
        },
    ],
    "gyrocopter": [
        {
            "id": "gyro_napalm_flak",
            "name": "燃油阵列 · 火炮烧一路",
            "tag": "火路清屏",
            "source": "迷乱图鉴官方精选",
            "route": "attack",
            "core_souvenirs": ["item_dark_carnival_relic_napalm_array", "item_dark_carnival_relic_old_pebble"],
            "core_antiques": ["ballista", "enchanted-quiver", "treads-of-ermacor"],
            "core_items": ["satanic", "ultimate-scepter", "daedalus"],
            "display_items": ["撒旦之邪力", "阿哈利姆神杖", "代达罗斯之殇", "黯灭", "魔龙枪"],
            "key_augments": ["高射火炮", "火箭弹幕", "燃油阵列", "属性和被动加成"],
            "decision_tip": "核心锁「凝固汽油弹阵」+「老石子」；火炮弹道全留火路吃攻击力倍率，装备全堆攻击力并给燃油阵列镶传说强化。",
        },
        {
            "id": "gyro_wingman_squad",
            "name": "航空大队 · 僚机冷却流",
            "tag": "召唤法核",
            "source": "迷乱图鉴 ★15赞",
            "route": "cooldown",
            "core_souvenirs": ["item_dark_carnival_relic_wingmans_badge", "item_dark_carnival_relic_aggrons_lucky_tibia", "item_dark_carnival_relic_goblins_greed"],
            "core_antiques": ["spell-prism", "timeless-relic", "treads-of-ermacor", "paladin-sword"],
            "core_items": ["octarine-core", "kaya-and-sange"],
            "display_items": ["玲珑心", "永恒遗物", "法术棱镜", "艾莫克之鞋", "散慧对剑", "骑士剑"],
            "key_augments": ["僚机", "幸运胫骨", "冷却"],
            "decision_tip": "开局拿到「僚机徽章」+「阿格隆的幸运胫骨」直接转冷却召唤流，叠满玲珑心+法术棱镜+永恒遗物铺满屏幕僚机。",
        },
        {
            "id": "gyro_keen_turrets",
            "name": "基恩信标 · 极速炮台流",
            "tag": "速刷炮台",
            "source": "迷乱图鉴 ★6赞",
            "route": "cooldown",
            "core_souvenirs": ["item_dark_carnival_relic_deploy_turrets"],
            "core_antiques": ["spell-prism", "treads-of-ermacor"],
            "core_items": ["octarine-core", "kaya-and-sange"],
            "display_items": ["法术棱镜", "艾莫克之鞋", "玲珑心", "散慧对剑", "闪烁匕首"],
            "key_augments": ["基恩信标", "冷却", "强化威能"],
            "decision_tip": "刷图最快的飞机套路！所有强化优先塞进多格子的艾莫克之鞋，再补 1000 金强化威能；务必带跳刀防被自家炮台卡住。",
        },
    ],
    "void_spirit": [
        {
            "id": "vs_princes_knife_cycle",
            "name": "亲王短刀 · 技能循环变羊流",
            "tag": "控杀循环",
            "source": "迷乱图鉴 ★27赞",
            "route": "cooldown",
            "core_souvenirs": ["item_dark_carnival_relic_reverberating_gloves", "item_dark_carnival_relic_dimensional_blade", "item_dark_carnival_relic_aether_echoes"],
            "core_antiques": ["princes-knife", "spell-prism", "trident", "treads-of-ermacor"],
            "core_items": ["octarine-core", "ultimate-scepter"],
            "display_items": ["亲王短刀", "法术棱镜", "玲珑心", "三叉戟", "艾莫克之鞋", "阿哈利姆神杖"],
            "key_augments": ["太虚之径", "异化", "属性和被动加成", "冷却"],
            "decision_tip": "广场最高赞紫猫！优先合亲王短刀（法师克星+猎鹰战刃），大招穿一条线全变羊+吃满属性被动减伤，打精英与Boss极稳。",
        },
        {
            "id": "vs_crit_attack",
            "name": "大炮被动站撸平A流",
            "tag": "物理爆发",
            "source": "迷乱图鉴广场",
            "route": "attack",
            "core_souvenirs": ["item_dark_carnival_relic_dimensional_blade"],
            "core_antiques": ["treads-of-ermacor", "trident", "princes-knife"],
            "core_items": ["daedalus", "satanic", "moon-shard"],
            "display_items": ["艾莫克之鞋", "三叉戟", "代达罗斯之殇", "撒旦之邪力", "银月之晶", "亲王短刀"],
            "key_augments": ["属性和被动加成", "强化等级"],
            "decision_tip": "附魔只找「属性和被动加成」与强化等级，给代达罗斯之殇镶 1~2 个被动加成即可站撸木偶王，异化留着躲关人。",
        },
    ],
    "marci": [
        {
            "id": "marci_courier_delivery",
            "name": "特快专递 · 宠物爹无限信使流",
            "tag": "信使清屏",
            "source": "迷乱图鉴 ★21赞",
            "route": "cooldown",
            "core_souvenirs": ["item_dark_carnival_relic_aggrons_lucky_tibia", "item_dark_carnival_relic_eldwurms_heart", "item_dark_carnival_relic_goblins_greed"],
            "core_antiques": ["spell-prism", "trickster-cloak", "treads-of-ermacor", "princes-knife"],
            "core_items": ["octarine-core", "wind-waker"],
            "display_items": ["玲珑心", "法术棱镜", "风之杖", "欺诈师斗篷", "艾莫克之鞋", "亲王短刀"],
            "key_augments": ["特快专递", "幸运胫骨", "冷却"],
            "decision_tip": "玛西版本答案！只抓减 CD（玲珑心+法术棱镜）与全部「特快专递」半径/伤害强化，频繁放信使穿 Boss 打多段爆炸伤害。",
        },
    ],
    "sniper": [
        {
            "id": "sniper_training_scope_ult",
            "name": "训练瞄准镜 · 无限大招领主杀手",
            "tag": "大招核爆",
            "source": "迷乱图鉴 ★12赞",
            "route": "cooldown",
            "core_souvenirs": ["item_dark_carnival_relic_training_scope"],
            "core_antiques": ["ballista", "slippers-of-the-abyss", "spell-prism", "treads-of-ermacor"],
            "core_items": ["ultimate-scepter", "satanic"],
            "display_items": ["阿哈利姆神杖", "弩炮", "法术棱镜", "深渊便鞋", "怪蛇之息", "撒旦之邪力"],
            "key_augments": ["训练瞄准镜", "暗杀", "冷却"],
            "decision_tip": "开局锁「训练瞄准镜」狂叠队长击杀敏捷层数+出 A杖/法术棱镜，后期大招层数叠满根本不用平A，专秒精英与领主。",
        },
        {
            "id": "sniper_100_crit_cannon",
            "name": "百分百多倍大炮平A流",
            "tag": "极限暴击",
            "source": "迷乱图鉴 ★5赞",
            "route": "attack",
            "core_souvenirs": ["item_dark_carnival_relic_gummy_vitamin", "item_dark_carnival_relic_supernova", "item_dark_carnival_relic_moon_glaive"],
            "core_antiques": ["ballista", "enchanted-quiver", "watchers-gaze"],
            "core_items": ["daedalus", "mjollnir", "satanic"],
            "display_items": ["弩炮", "代达罗斯之殇", "雷神之锤", "怪蛇之息", "撒旦之邪力"],
            "key_augments": ["属性和被动加成", "爆头", "瞄准"],
            "decision_tip": "代达罗斯之殇叠满「属性和被动加成」拉到近 100% 高倍暴击，配合弩炮击退射程与雷锤混伤，轻松轰穿 65 甲木偶王。",
        },
    ],
    "axe": [
        {
            "id": "axe_chain_dunk",
            "name": "连环跳劈 · 0耗蓝淘汰流",
            "tag": "无限跳斩",
            "source": "迷乱图鉴 ★8赞",
            "route": "cooldown",
            "core_souvenirs": ["item_dark_carnival_relic_executioners_whetstone", "item_dark_carnival_relic_aggrons_lucky_tibia"],
            "core_antiques": ["timeless-relic", "giants-ring"],
            "core_items": ["wind-waker"],
            "display_items": ["永恒遗物", "巨人之戒", "风之杖"],
            "key_augments": ["淘汰之刃", "幸运胫骨", "刷新"],
            "decision_tip": "优先把淘汰之刃堆到 5 级实现 0 耗蓝，次选刷新概率与淘汰伤害，全图想去哪劈就往哪劈；注意避开硬控防坠机。",
        },
        {
            "id": "axe_ballet_rotor",
            "name": "狂转旋翼 · 芭蕾舞王转转流",
            "tag": "永动清场",
            "source": "迷乱图鉴广场",
            "route": "survival",
            "core_souvenirs": ["item_dark_carnival_relic_raging_rotor", "item_dark_carnival_relic_nishai_totem", "item_dark_carnival_relic_oyo_malt_draught"],
            "core_antiques": ["havoc-hammer", "paladin-sword"],
            "core_items": ["ultimate-scepter", "shivas-guard", "bloodstone"],
            "display_items": ["阿哈利姆神杖", "浩劫巨锤", "希瓦的守护", "瑞斯图尔的奉献", "血精石"],
            "key_augments": ["反击螺旋", "尼沙伊图腾", "狂转旋翼"],
            "decision_tip": "开局拿「狂转旋翼」+ 补 A杖 与「尼沙伊图腾」，见 3 技能额外等级必拿；补技能吸血/回蓝/护甲即可全图快乐转圈溜肉山。",
        },
    ],
    "kunkka": [
        {
            "id": "kunkka_waterpark_wheel",
            "name": "水上乐园 · 船长舵轮洪流流",
            "tag": "全屏控爆",
            "source": "迷乱图鉴官方+高赞",
            "route": "spell",
            "core_souvenirs": ["item_dark_carnival_relic_captains_wheel", "item_dark_carnival_relic_tiny_boat", "item_dark_carnival_relic_old_pebble"],
            "core_antiques": ["spell-prism", "timeless-relic", "slippers-of-the-abyss", "paladin-sword"],
            "core_items": ["ultimate-scepter", "octarine-core"],
            "display_items": ["阿哈利姆神杖", "法术棱镜", "深渊便鞋", "永恒遗物", "玲珑心", "骑士剑"],
            "key_augments": ["洪流", "幽灵船", "冷却"],
            "decision_tip": "拿到「船长舵轮」或「小小船」即成型！核心出 A杖 + 法术棱镜/玲珑心，强化按 洪流伤害 > 洪流范围 > 幽灵船 堆满直接淹屏。",
        },
    ],
    "hoodwink": [
        {
            "id": "hoodwink_caltrops_runner",
            "name": "松针蒺藜 · 跑路减速带种树流",
            "tag": "脱手清场",
            "source": "迷乱图鉴 ★4赞",
            "route": "cooldown",
            "core_souvenirs": ["item_dark_carnival_relic_conifer_caltrops", "item_dark_carnival_relic_bandits_net", "item_dark_carnival_relic_old_pebble"],
            "core_antiques": ["spell-prism", "princes-knife", "timeless-relic", "khanda"],
            "core_items": ["octarine-core", "ultimate-scepter", "daedalus"],
            "display_items": ["法术棱镜", "玲珑心", "阿哈利姆神杖", "亲王短刀", "永恒遗物", "绝刃"],
            "key_augments": ["密林奔走", "爆栗出击", "松针蒺藜", "冷却"],
            "decision_tip": "开局锁「松针蒺藜」+ 玲珑心/法术棱镜实现无限密林奔走，只管走位铺树就能 20 秒融化 Boss，不刚需古董容错极高。",
        },
    ],
    "dark_seer": [
        {
            "id": "ds_unicycle_drift",
            "name": "独轮车 · 神秘飙车流",
            "tag": "移速碾压",
            "source": "迷乱图鉴 ★6赞",
            "route": "survival",
            "core_souvenirs": ["item_dark_carnival_relic_unicycle"],
            "core_antiques": ["giants-ring", "timeless-relic"],
            "core_items": ["bloodstone", "aghanims-shard", "kaya-and-sange", "guardian-greaves"],
            "display_items": ["巨人之戒", "血精石", "阿哈利姆魔晶", "散慧对剑", "卫士胫甲", "永恒遗物"],
            "key_augments": ["离子外壳", "奔腾", "独轮车"],
            "decision_tip": "出门抓到「独轮车」直接开启飙车模式！配巨人之戒 + 血精石 + 魔晶，靠极速拉扯和持续法术吸血无压力清场。",
        },
        {
            "id": "ds_illusion_radiance",
            "name": "袖珍镜 · 幻象冥灵书辉耀流",
            "tag": "分身清三路",
            "source": "迷乱图鉴广场",
            "route": "spell",
            "core_souvenirs": ["item_dark_carnival_relic_pocket_mirror", "item_dark_carnival_relic_nishai_totem", "item_dark_carnival_relic_supernova"],
            "core_antiques": ["book-of-the-dead", "timeless-relic", "spell-prism"],
            "core_items": ["radiance", "assault-cuirass", "octarine-core", "kaya-and-sange"],
            "display_items": ["冥灵书", "散慧对剑", "强袭胸甲", "辉耀", "玲珑心", "永恒遗物"],
            "key_augments": ["冷却", "复制之墙", "属性和被动加成"],
            "decision_tip": "分身完美继承辉耀与光环！优先合冥灵书+紫双刀+强袭/辉耀，把属性和被动加成镶给冥灵书，轻松同时清多路。",
        },
    ],
    "kez": [
        {
            "id": "kez_as_fishing",
            "name": "攻速流 · 艾莫克雷锤站撸凯",
            "tag": "极速平A",
            "source": "迷乱图鉴 ★5赞",
            "route": "attack",
            "core_souvenirs": ["item_dark_carnival_relic_kraken_shell", "item_dark_carnival_relic_side_gunner", "item_dark_carnival_relic_juxtapose"],
            "core_antiques": ["treads-of-ermacor", "vambrace"],
            "core_items": ["mjollnir", "satanic", "daedalus", "butterfly", "moon-shard"],
            "display_items": ["艾莫克之鞋", "雷神之锤", "撒旦之邪力", "代达罗斯之殇", "银月之晶", "蝴蝶"],
            "key_augments": ["攻速", "长刀", "属性和被动加成"],
            "decision_tip": "第一次购物买系带速合臂甲→艾莫克之鞋，随后直出雷锤→撒旦→大炮→蝴蝶；首件拿「钓竿」记得给每个队长挂长刀叠上千射程。",
        },
        {
            "id": "kez_infinite_ult",
            "name": "影隼护符 · 无限大招连招凯",
            "tag": "无限连招",
            "source": "迷乱图鉴广场",
            "route": "cooldown",
            "core_souvenirs": ["item_dark_carnival_relic_shadowhawks_charm", "item_dark_carnival_relic_berserkers_blood"],
            "core_antiques": ["trident", "treads-of-ermacor"],
            "core_items": ["ultimate-scepter", "satanic", "daedalus", "butterfly"],
            "display_items": ["阿哈利姆神杖", "三叉戟", "撒旦之邪力", "代达罗斯之殇", "蝴蝶"],
            "key_augments": ["猛禽之舞", "冷却", "施法速度"],
            "decision_tip": "抓「影隼护符」+「虚无之矛」直接裸 A杖，小怪关单刀 W 进场无缝 DR 循环，补三叉戟拉满连招速度。",
        },
    ],
    "shredder": [
        {
            "id": "shredder_nishai_spin",
            "name": "尼沙伊图腾 · 一转炸一片",
            "tag": "近身法爆",
            "source": "迷乱图鉴官方精选",
            "route": "spell",
            "core_souvenirs": ["item_dark_carnival_relic_nishai_totem", "item_dark_carnival_relic_frostbite_skull"],
            "core_antiques": ["timeless-relic", "paladin-sword"],
            "core_items": ["kaya-and-sange", "shivas-guard", "radiance"],
            "display_items": ["永恒遗物", "散慧对剑", "希瓦的守护", "辉耀", "奥术鞋"],
            "key_augments": ["死亡旋风", "锯链", "尼沙伊图腾", "霜灼颅骨"],
            "decision_tip": "官方推荐标杆流派！锁「尼沙伊图腾」+「霜灼颅骨」，靠死亡旋风大范围减冷却配永恒遗物+紫双刀+希瓦，一转直接炸穿全场。",
        },
        {
            "id": "shredder_curiosity_ult",
            "name": "大魔导师之杖 · 扭曲锯刃流",
            "tag": "飞轮核爆",
            "source": "迷乱图鉴广场",
            "route": "cooldown",
            "core_souvenirs": ["item_dark_carnival_relic_warped_saw", "item_dark_carnival_relic_curiosity"],
            "core_antiques": ["force-boots", "timeless-relic", "paladin-sword"],
            "core_items": ["kaya-and-sange", "ultimate-scepter", "octarine-core"],
            "display_items": ["原力鞋", "永恒遗物", "散慧对剑", "阿哈利姆神杖", "玲珑心", "骑士剑"],
            "key_augments": ["锯齿飞轮", "冷却", "法术增强"],
            "decision_tip": "第二关前拿到「大魔导师之杖」+「扭曲锯刃」直接起飞！无脑堆大招伤害与冷却，核心永恒遗物+紫双刀，其余全撑生存。",
        },
    ],
    "legion_commander": [
        {
            "id": "lc_stomp_solo",
            "name": "践踏之爪 · 逛街清怪单挑王",
            "tag": "刷图稳健",
            "source": "迷乱图鉴 ★3赞",
            "route": "survival",
            "core_souvenirs": ["item_dark_carnival_relic_trample_hooves", "item_dark_carnival_relic_bronze_legion_emblem"],
            "core_antiques": ["slippers-of-the-abyss", "paladin-sword"],
            "core_items": ["aghanims-shard", "daedalus", "satanic", "euls-scepter"],
            "display_items": ["深渊便鞋", "阿哈利姆魔晶", "代达罗斯之殇", "撒旦之邪力", "Eul的神圣法杖"],
            "key_augments": ["践踏之爪", "压倒性优势", "强化增幅"],
            "decision_tip": "军团自带单挑尾王能力，道中靠深渊便鞋 +「践踏之爪」+ 魔晶护盾轻松清场；插槽最高优先全堆践踏之爪，第3幕补大炮+撒旦即可。",
        },
        {
            "id": "lc_warhorn_buff",
            "name": "指挥官号角 · 全队千攻圣剑批发",
            "tag": "团队光环",
            "source": "迷乱图鉴广场",
            "route": "cooldown",
            "core_souvenirs": ["item_dark_carnival_relic_commanders_warhorn", "item_dark_carnival_relic_blade_dance", "item_dark_carnival_relic_bronze_legion_emblem"],
            "core_antiques": ["slippers-of-the-abyss"],
            "core_items": ["octarine-core", "ultimate-scepter", "sange-and-yasha"],
            "display_items": ["玲珑心", "深渊便鞋", "阿哈利姆神杖", "散夜对剑", "瑞斯图尔的奉献"],
            "key_augments": ["决斗", "强攻", "冷却"],
            "decision_tip": "锁「指挥官号角」给全队叠出上千点永久攻击！相位鞋穿怪、大祭品撑光环、A杖帮队友躲大招，限时特惠见到吹风必买。",
        },
    ],
    "muerta": [
        {
            "id": "muerta_tempest_facetank",
            "name": "风暴护甲 · 暴击大炮站撸奶绿",
            "tag": "无视护甲",
            "source": "迷乱图鉴 ★4赞",
            "route": "attack",
            "core_souvenirs": ["item_dark_carnival_relic_stormcrafters_armor", "item_dark_carnival_relic_jaw_of_the_vile", "item_dark_carnival_relic_frostbite_skull"],
            "core_antiques": ["slippers-of-the-abyss", "enchanted-quiver", "ballista", "treads-of-ermacor"],
            "core_items": ["daedalus", "mjollnir", "yasha-and-kaya", "moon-shard"],
            "display_items": ["深渊便鞋", "代达罗斯之殇", "雷神之锤", "慧夜对剑", "魔力箭袋", "弩炮"],
            "key_augments": ["属性和被动加成", "越界", "神枪在手"],
            "decision_tip": "主堆代达罗斯之殇被动属性，副堆大招越界；抓到「御风者护甲」或「恶兽颚骨」后直接无脑站撸，65 甲木偶王占比轻松 70%+！",
        },
    ],
    "snapfire": [
        {
            "id": "snap_spread_e",
            "name": "散弹发射器 · 单手按E挂机炮台",
            "tag": "减甲融怪",
            "source": "迷乱图鉴广场",
            "route": "attack",
            "core_souvenirs": ["item_dark_carnival_relic_spread_shooter"],
            "core_antiques": ["slippers-of-the-abyss", "treads-of-ermacor"],
            "core_items": ["daedalus", "mjollnir", "satanic", "kaya-and-sange", "octarine-core"],
            "display_items": ["深渊便鞋", "代达罗斯之殇", "雷神之锤", "撒旦之邪力", "散慧对剑", "玲珑心"],
            "key_augments": ["霹雳铁手", "威力", "属性和被动加成"],
            "decision_tip": "出门拿到「散弹发射器」立刻成型！E 技能自带巨额减甲和叠伤，多找多孔装备（大假腿/深渊便鞋）狂堆技能威力与 E 强化即可。",
        },
        {
            "id": "snap_unicycle_trample",
            "name": "独轮车碾压清怪流",
            "tag": "飙车AOE",
            "source": "迷乱图鉴广场",
            "route": "survival",
            "core_souvenirs": ["item_dark_carnival_relic_unicycle", "item_dark_carnival_relic_trample_hooves", "item_dark_carnival_relic_proximity_mine"],
            "core_antiques": ["paladin-sword", "giants-ring"],
            "core_items": ["bloodstone"],
            "display_items": ["血精石", "骑士剑", "巨人之戒"],
            "key_augments": ["独轮车", "践踏之爪", "技能吸血"],
            "decision_tip": "独轮车可吃满老奶奶被动增伤，优先拿独轮车增伤 + 血精石技能吸血，道中清怪极快（无独轮车则转散弹 E 流）。",
        },
    ],
    "crystal_maiden": [
        {
            "id": "cm_curiosity_econ",
            "name": "大魔导师 · 经济六神法术炮台",
            "tag": "经济拉满",
            "source": "迷乱图鉴 ★3赞",
            "route": "spell",
            "core_souvenirs": ["item_dark_carnival_relic_arctic_coat", "item_dark_carnival_relic_curiosity"],
            "core_antiques": ["devils-will", "book-of-the-dead", "spell-prism"],
            "core_items": ["ultimate-scepter", "euls-scepter", "arcane-boots"],
            "display_items": ["魔鬼意志", "冥灵书", "法术棱镜", "阿哈利姆神杖", "Eul的神圣法杖"],
            "key_augments": ["极寒领域", "奥术光环", "冷却"],
            "decision_tip": "交易所优先点满商店格与折扣天赋，利用 75 折速出六神并等「极地大衣」+「大魔导师之杖」，魔鬼意志+冥灵书兼顾生存与百万输出。",
        },
    ],
    "largo": [
        {
            "id": "largo_immortal_bard",
            "name": "两军交战不斩乐师 · 永动群奶",
            "tag": "团队免死",
            "source": "迷乱图鉴 ★3赞",
            "route": "survival",
            "core_souvenirs": ["item_dark_carnival_relic_stomping_metronome", "item_dark_carnival_relic_stormcrafters_armor"],
            "core_antiques": ["wand-of-the-brine"],
            "core_items": ["guardian-greaves", "kaya-and-sange", "aghanims-shard", "ultimate-scepter"],
            "display_items": ["卫士胫甲", "散慧对剑", "瑞斯图尔的奉献", "阿哈利姆魔晶", "苍洋魔杖"],
            "key_augments": ["两栖狂想曲", "踏拍节拍器", "治疗"],
            "decision_tip": "抓「踏拍节拍器」+「御风者护甲」，第三幕起全队几乎不掉血！A杖非必须，终局补「苍洋魔杖」配合安可双人同享无敌回血。",
        },
    ],
    "lina": [
        {
            "id": "lina_16_slash",
            "name": "分裂雷击 · 十六连斩速射法核",
            "tag": "极速连招",
            "source": "迷乱图鉴广场",
            "route": "cooldown",
            "core_souvenirs": ["item_dark_carnival_relic_splintered_bolt"],
            "core_antiques": ["spell-prism"],
            "core_items": ["octarine-core", "wind-waker", "yasha-and-kaya"],
            "display_items": ["法术棱镜", "玲珑心", "慧夜对剑", "风之杖"],
            "key_augments": ["神灭斩", "龙破斩", "冷却"],
            "decision_tip": "围绕「分裂雷击」+ 玲珑心/法术棱镜拉满冷却与施法速度，风之杖防玻璃大炮暴毙，高频龙破斩+神灭斩清场秒精英。",
        },
    ],
    "venomancer": [
        {
            "id": "veno_heal_carry",
            "name": "蛇纹挂坠 · 奶打双修毒奶流",
            "tag": "续航收割",
            "source": "迷乱图鉴广场",
            "route": "spell",
            "core_souvenirs": ["item_dark_carnival_relic_serpent_locket", "item_dark_carnival_relic_caustic_finale"],
            "core_antiques": ["timeless-relic", "slippers-of-the-abyss", "telescope", "trident"],
            "core_items": ["phase-boots", "aghanims-shard"],
            "display_items": ["永恒遗物", "深渊便鞋", "望远镜", "三叉戟", "怪蛇之息", "阿哈利姆魔晶"],
            "key_augments": ["瘟疫守卫", "瘴气", "冷却"],
            "decision_tip": "前期核心必买相位鞋、魔龙枪与魔晶，主挂治疗保前排；中期肉山波放大招收割，后期补永恒遗物+三叉戟+望远镜拉满射程与输出。",
        },
        {
            "id": "veno_scope_refresh",
            "name": "训练瞄准镜 · 100%+刷新狙神毒",
            "tag": "无限刷新",
            "source": "迷乱图鉴广场",
            "route": "cooldown",
            "core_souvenirs": ["item_dark_carnival_relic_training_scope"],
            "core_antiques": ["spell-prism", "timeless-relic", "khanda"],
            "core_items": ["ultimate-scepter", "force-staff"],
            "display_items": ["法术棱镜", "永恒遗物", "阿哈利姆神杖", "绝刃", "原力法杖"],
            "key_augments": ["刷新", "冷却", "蓝耗"],
            "decision_tip": "靠训练瞄准镜叠层配合法术棱镜+永恒遗物+绝刃打超高刷新率技能轰炸，注意补充回蓝装备维持循环。",
        },
    ],
    "techies": [
        {
            "id": "techies_auto_trigger",
            "name": "自动触发 · 光球/信标脱手炸弹流",
            "tag": "脱手清屏",
            "source": "迷乱图鉴广场",
            "route": "spell",
            "core_souvenirs": ["item_dark_carnival_relic_wisp_spirits", "item_dark_carnival_relic_deploy_turrets", "item_dark_carnival_relic_stormcrafters_armor"],
            "core_antiques": ["timeless-relic", "trident", "spell-prism"],
            "core_items": ["bloodstone"],
            "display_items": ["永恒遗物", "三叉戟", "法术棱镜", "血精石", "闪烁匕首"],
            "key_augments": ["光球", "活性电击", "冷却"],
            "decision_tip": "炸弹人最适配自动触发纪念品（光球 / 基恩信标 / 御风者护甲，慎拿大招纪念品）；前期 2/3 技能对点清怪，商店专买该纪念品的强化！",
        },
    ],
    "bex": [
        {
            "id": "bex_endless_howling_mass",
            "name": "鲸吞宝珠 · 无限滚球全向尖啸流",
            "tag": "滚球清屏",
            "source": "2026-12-10 新英雄",
            "route": "spell",
            "core_souvenirs": ["item_dark_carnival_relic_engorgers_orb", "item_dark_carnival_relic_curse_whistle"],
            "core_antiques": ["spell-prism", "timeless-relic", "arcanists-armor"],
            "core_items": ["aghanims-shard", "octarine-core", "shivas-guard", "wind-waker"],
            "display_items": ["阿哈利姆魔晶", "法术棱镜", "永恒遗物", "玲珑心", "希瓦的守护", "秘术师铠甲"],
            "key_augments": ["舒格斯尖啸", "神嚎之沌", "冷却"],
            "decision_tip": "开局抢「鲸吞宝珠」1 级直接学大招，击杀怪群无限延长滚球持续时间并扩大范围；大招期间全伤害护盾+全向舒格斯尖啸清屏，补魔晶掉盾自动生魔物！",
        },
        {
            "id": "bex_cosmic_bilesac_bomber",
            "name": "胆囊肿胀 · 寰宇魔物自爆召唤流",
            "tag": "自爆召唤",
            "source": "2026-12-10 新英雄",
            "route": "cooldown",
            "core_souvenirs": ["item_dark_carnival_relic_bloated_bilesac", "item_dark_carnival_relic_fertile_wraps"],
            "core_antiques": ["book-of-the-dead", "spell-prism", "trident"],
            "core_items": ["aghanims-shard", "octarine-core", "parasma"],
            "display_items": ["阿哈利姆魔晶", "冥灵书", "法术棱镜", "玲珑心", "帕拉斯玛（圣斧）"],
            "key_augments": ["寰宇魔物", "邪异之握", "冷却"],
            "decision_tip": "「胆囊肿胀」让魔物阵亡 100% 自爆 + 「丰饶裹布」邪异之握击杀 50% 再生魔物 + 魔晶死亡分裂双魔物，注意终局王聚光灯对召唤物 2 倍伤害，及时补本体法伤。",
        },
    ],
    "dawnbreaker": [
        {
            "id": "db_pulsar_8_hammers",
            "name": "脉冲星爆发 · 落地 8 锤天光清屏流",
            "tag": "全图核弹",
            "source": "2026-12-10 新英雄",
            "route": "spell",
            "core_souvenirs": ["item_dark_carnival_relic_pulsar_explosion", "item_dark_carnival_relic_gleaming_hammer"],
            "core_antiques": ["spell-prism", "timeless-relic", "vermillion-robe"],
            "core_items": ["ultimate-scepter", "aghanims-shard", "octarine-core", "shivas-guard"],
            "display_items": ["阿哈利姆神杖", "阿哈利姆魔晶", "法术棱镜", "朱红长袍", "玲珑心"],
            "key_augments": ["天光现世", "上界重锤", "冷却"],
            "decision_tip": "「脉冲星爆发」/「闪光重锤」均可 1 级学大招！天光落地朝八方狂甩 8 把重锤+直接满层辰星破晓，配 A 杖落地跟随光环与魔晶星破天惊免控，清波奶队两不误。",
        },
        {
            "id": "db_sunward_battery_brawler",
            "name": "向阳战甲 + 太阳能电池 · 奶锤站撸流",
            "tag": "前排暴击奶",
            "source": "2026-12-10 新英雄",
            "route": "survival",
            "core_souvenirs": ["item_dark_carnival_relic_sunward_armor", "item_dark_carnival_relic_solar_battery"],
            "core_antiques": ["vermillion-robe", "arcanists-armor", "penta-edged-sword", "vindicators-axe"],
            "core_items": ["aghanims-shard", "assault-cuirass", "daedalus", "satanic"],
            "display_items": ["阿哈利姆魔晶", "朱红长袍", "强袭胸甲", "代达罗斯之殇", "撒旦之邪力"],
            "key_augments": ["星破天惊", "熠熠生辉", "冷却"],
            "decision_tip": "「向阳战甲」挨打 17% 反击星破天惊且熠熠生辉变为重锤撞击，配「太阳能电池」5 秒 +100 攻速刀刀暴击奶全队，肉装朱红长袍/强袭站撸全场！",
        },
    ],
}


# ------------------------------------------------------------------
# 3,000,000 局（2.2万录像 / 1700万商店交易）数据实证策略常量
# 源自 BV1YJCiz7EKX《【刀塔大调查】分析了三百万把数据，这里告诉你迷乱奇境怎么玩》
# ------------------------------------------------------------------
DATA_BACKED_SOUVENIR_OUTLIERS: Dict[str, Dict[str, tuple[float, str]]] = {
    "shredder": {
        "item_dark_carnival_relic_death_ward": (
            28.0,
            "📊 300万局断档神件：伐木机拿巫毒杖进终王率暴涨 +25%（超 2/3 玩家漏拿）！",
        ),
    },
    "axe": {
        "item_dark_carnival_relic_bristleback": (
            24.0,
            "📊 300万局实证：斧王拿瑞格沃的背甲进终王率 +18%！",
        ),
    },
    "legion_commander": {
        "item_dark_carnival_relic_bristleback": (
            24.0,
            "📊 300万局实证：军团拿瑞格沃的背甲进终王率 +18%！",
        ),
    },
    "sniper": {
        "item_dark_carnival_relic_training_scope": (
            22.0,
            "📊 300万局实证：带训练瞄准镜对终王均伤 97.0k 全场第1（没拿仅 55.4k）！",
        ),
    },
}

DATA_BACKED_SHOP_MUST_BUYS: Dict[str, tuple[float, str, str]] = {
    "item_dark_carnival_socket_tool_upgrade": (
        28.0,
        "必买-8%胜率",
        "📊 300万局铁律：商店跳过「强化升级器」胜率直接 -8%，见必买！",
    ),
}

THREE_MILLION_PLAYBOOK: Dict[str, Any] = {
    "title": "300 万局数据铁律（BV1YJCiz7EKX）",
    "economy_rules": [
        {
            "tag": "一幕别攒钱",
            "tone": "good",
            "text": "首领 1 前花光提战力，进终王率 +12%；但【付费刷新】全留到第 3 幕最后 2 店（倒数第 2 关狂爆 ~5000 金），一幕付费刷 -5~6% 胜率、二幕 -2~3%！",
        },
        {
            "tag": "买散件锁池",
            "tone": "gold",
            "text": "跳过商品下店必不出现；持 1 件散件使目标大件出现率 ×3（2 店 40% / 3 店 >50%），持 2 件 ×4！但【一次只冲 1 件】，同时囤 2–3 件未成型大件散件会污染货池！",
        },
        {
            "tag": "少钉住(Pin)",
            "tone": "warn",
            "text": "高频钉住少拿 -5% 稀有强化 / -8% 传说强化 / -12% 折扣；仅后期或遇 -20% 折扣/高稀有强化时钉住，平时买它最便宜散件引出即可。",
        },
        {
            "tag": "特惠与升级器",
            "tone": "good",
            "text": "商店「强化升级器」不买直接 -8% 胜率，见必买！限时特惠：一幕常规装净负胜率（仅过 1-1 后的魔晶极赚），二幕 2-3 慎买，三幕特惠 +1.5%~+5% 胜率必看！",
        },
        {
            "tag": "加时别贪怪",
            "tone": "warn",
            "text": "金币与经验 100% 全队共享；号角响进加时后金币暴跌，死一次亏 500–1000 金绝对不值得刷！若你握有全队最后一条命，拖进加时哪怕瞬间团灭也算全队过关！",
        },
        {
            "tag": "12/10 补丁变化",
            "tone": "gold",
            "text": "刷新起步价改为 75 金（每打完一个首领 +75 金）；基础技能强化整体加强、纪念品强化削弱；老滑头改为 2 关归还装备；终王车轮改物理伤害且不再从底部施放。",
        },
    ],
    "npc_take": [
        {"name": "福尔图娜（随机金币）", "delta": "+5.7%", "note": "全游收益最高 NPC"},
        {"name": "蛋哥（蛋）", "delta": "+5.7%", "note": "仅次于福尔图娜的顶级增益"},
        {"name": "闪电哥（魔抗）", "delta": "+2.4%", "note": "二/三幕防巫妖与终王神技"},
        {"name": "杜西（强化增幅器）", "delta": "+1.2%", "note": "稳健正收益"},
    ],
    "npc_skip": [
        {"name": "阿斯莫迪尔（卖命换 800 金）", "delta": "-0.5%~-12.1%", "note": "全队多人接直接暴毙，坚决拒绝"},
        {"name": "铁匠 Smitty / 诡诈 Shifty", "delta": "-2%~-3%", "note": "出现太晚且太随机，弊大于利"},
        {"name": "基诺强化 / 水花哥奖励", "delta": "负收益", "note": "不如直接拿金币；任务 NPC 最多抵 3 死（>4 死必亏），精英人均 ~150 金"},
    ],
    "meta_comp": {
        "headline": "70.1% 真实胜率铁三角：朗戈 + 军团指挥官 + 伐木机 + 1 单体魔伤打王核（琼英碧灵 93.6k / 瞄准镜火枪 97.0k）",
        "notes": [
            "被严重低估：斧王（控制变量后全游最强纯坦）；伐木机必拿「巫毒杖」(+25%)，斧王/军团必拿「瑞格沃的背甲」(+18%)。",
            "被高估：森海飞霞、虚无之灵（高胜率靠高玩/高祝福撑起）；工程师与电炎绝手回归垫底。",
            "打终王铁律：科里奥克奇 73.5 万物理等效血量 vs 仅 35% 魔抗，全队必须保 1–2 名单体魔伤核进 3-4！",
        ],
    },
    "stage_warnings": {
        "act1": [
            "1-3「宇宙花园」起出现首批眩晕怪，死亡率开始抬升；一幕商店【花光提战力(+12%)】，但【绝不付费刷新(-5~6%)】！",
            "一幕限时特惠除过 1-1 后的「阿哈利姆魔晶」外净负胜率；双噬魂鬼最简单且金币最高，帕格纳纯魔伤护甲无效。",
        ],
        "act2": [
            "2-1「疯狂增殖」全游非 Boss 最低存活率：大怪 1→3→12 裂变+宇宙水母 200 DPS，前排绕圈风筝勿跳怪堆，AOE 分批交！",
            "2-2「丝织毁灭」最高翻车率：育母蛛后拉人入怪群 30% 致死！2-3「亡灵海民」近战杀手交远程点杀；2-4 巫妖仅 91% 通过，战前可买廉价魔抗装打完丢地上不污染货池！",
        ],
        "act3": [
            "3-1「马戏团雄狮」猛冲 43% 致死（仅 2.5 秒躲避、减伤后每跳 350–400 AOE 团灭全队）！3-2「时间行者」时间领域 400 DPS（站满 2000 伤+60% 减攻速）切忌站撸！",
            "3-3 倒数第二关狂爆 ~5000 金，把攒了一整局的便宜刷新全砸进最后 2 店追毕业装/强化升级器/特惠装！",
        ],
    },
}



