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
        "counter_tip": "魔免/位移/移速装非常好用；后排站远输出，前排把朝向拉离队友。",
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
        "counter_tip": "高耗蓝法师小心守卫反伤！物理远程优先拆守卫，吸血/魔抗可显著稳血。",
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
        "counter_tip": "高护甲、风筝减速与位移（推推/原力靴）极克双近战；避免贴脸硬吃狂暴。",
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
        "counter_tip": "绝对不要扎堆！高移速/位移与魔抗装（魔免/永恒之盘类保命）大幅降低暴毙率。",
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
        "counter_tip": "前排侧身拉头，千万别站成一条直线吃顺劈！护甲与无敌帧/位移是生存关键。",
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
        "counter_tip": "持续追踪型输出（炮台、毒、自动弹幕）最省心；躲开瞬间高爆落点防减员。",
        "favors_tags": ["Mobility", "Damage", "Survival"],
    },
    {
        "id": "coriokchi",
        "act": 3,
        "act_label": "第三阶段终局首领",
        "name_zh": "傀儡之王科里奥克奇",
        "archetype": "场地机制与救人箱（65 护甲！）",
        "hp": "150,000",
        "armor": 65,
        "mr": "35%",
        "positioning": "场地明亮时分散站位；地面变暗立刻停手进聚光圈；队友被关立刻报点并集火打破救人箱！",
        "counter_tip": "终局首领高达 65 护甲！物理队务必带减甲/破甲或混伤古董（如黯灭/弩炮/三叉戟），全队预留救人箱转火能力与保命装。",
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
}

