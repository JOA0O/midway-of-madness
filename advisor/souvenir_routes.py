# -*- coding: utf-8 -*-
"""
首件纪念品定路线引擎（First-Souvenir Route Lock · v2.2）
=======================================================
核心机制：每局 R0 选完第 1 件纪念品后，立刻锁定对应的构筑路线；
后续全部【核心常规装备】【右侧固定合成树】【必叠技能强化】【协同纪念品】【道中四阶段指引】
全部围绕该路线自动联动构筑！
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

# 精选高频首件纪念品 -> 专属构筑路线（key 为官方纪念品 ID）
SOUVENIR_BUILD_ROUTES: Dict[str, Dict[str, Any]] = {
    # ==================== 狙击手 Sniper ====================
    "item_dark_carnival_relic_training_scope": {
        "route_name": "大招暗杀流",
        "route_key": "spell",
        "archetype": "围绕「训练瞄准镜」构筑：1级学暗杀，穿刺击杀队长永久叠敏捷/伤害/减前摇，后期一枪蒸发精英与Boss！",
        "core_items": [
            ("octarine-core", "大幅压低暗杀CD，高频穿刺叠层"),
            ("kaya-and-sange", "放大暗杀法伤+补生存抗性"),
            ("hurricane-pike", "拉开超远狙击身位+保命"),
            ("wind-waker", "终局弹幕无敌保命神装"),
            ("refresher-orb", "双倍暗杀连发，秒杀高危目标"),
        ],
        "optional_antiques": ["spell-prism", "timeless-relic"],
        "synergy_souvenirs": ["阿格隆的幸运胫骨", "巫毒杖", "基恩信标", "恶兽颚骨"],
        "skill_augments": ["暗杀 · 伤害", "暗杀 · 冷却时间", "暗杀 · 额外技能等级", "瞄准 · 攻击距离"],
        "general_augment_tip": "单孔升满「暗杀·伤害」至传说→迪托/复制器100%复制→塞进4孔玲珑心/法术棱镜配强化增幅器！",
        "mid_run_plan": {
            "act1": "R0 拿训练瞄准镜直接1级学大！每关优先用暗杀补刀队长叠层（每关上限5层），商店先攒钱买玲珑心/飓风散件。",
            "act2": "R7 优先成型玲珑心+散慧对剑；所有升级器/复制器全砸「暗杀·伤害」与「暗杀·冷却」，饰品追阿格隆的幸运胫骨（连发暗杀）。",
            "act3": "补风之杖/刷新球，R12-13杜兹必买强化增幅器插进高孔大件，留足买命金。",
            "boss": "暗杀为高额魔法伤害，天然克制科里奥克奇 65 护甲！站最外圈放冷枪，奇迹之轮直接风之杖躲避。",
        },
    },
    "item_dark_carnival_relic_drum_magazine": {
        "route_name": "极速平A机枪流",
        "route_key": "attack",
        "archetype": "围绕「弹鼓」构筑：开瞄准越射越快，靠极限攻速触发雷锤闪电与暴击融化全屏！",
        "core_items": [
            ("mjollnir", "极限攻速狂触连环闪电，专破65甲"),
            ("daedalus", "高攻速下暴击收益拉满"),
            ("hurricane-pike", "拉开安全输出距离+保命位移"),
            ("satanic", "高攻速瞬间吸满血，站撸资本"),
            ("wind-waker", "终局弹幕保命神装"),
        ],
        "optional_antiques": ["ballista", "elven-tunic"],
        "synergy_souvenirs": ["夜银战刃", "侧翼机枪手", "恶兽颚骨", "加特林核心"],
        "skill_augments": ["瞄准 · 持续时间", "爆头 · 伤害", "爆头 · 触发概率", "瞄准 · 攻击距离"],
        "general_augment_tip": "单孔升满「爆头·伤害」或「瞄准·持续时间」→复制→塞强化增幅器；大炮/雷锤配「装备基础属性」！",
        "mid_run_plan": {
            "act1": "R0 拿弹鼓，先找好安全输出线再开瞄准扫射；R1-R3 优先买漩涡/魔龙枪散件，别乱刷店。",
            "act2": "R7 成型雷神之锤+代达罗斯；共享饰品必抢夜银战刃(弹射清杂)+恶兽颚骨(吸血)+侧翼机枪手。",
            "act3": "补撒旦+风之杖，杜兹买强化增幅器；留足买命金进终局。",
            "boss": "等 Boss 技能交完站稳开瞄准倾泻，奇迹之轮立刻停火吹风或飓风拉开，切忌贪输出站桩吃弹幕。",
        },
    },
    "item_dark_carnival_relic_flak_bombs": {
        "route_name": "榴弹霰弹爆破流",
        "route_key": "spell",
        "archetype": "围绕「高爆炮弹」构筑：霰弹击杀连锁爆炸晕眩清屏，控场+法伤双绝！",
        "core_items": [
            ("octarine-core", "高频霰弹充能与大招循环"),
            ("shivas-guard", "减魔抗+减速放大霰弹爆炸伤害"),
            ("kaya-and-sange", "法强+血量抗性"),
            ("wind-waker", "保命位移躲Boss技能"),
            ("mjollnir", "补单体持续输出"),
        ],
        "optional_antiques": ["spell-prism", "timeless-relic"],
        "synergy_souvenirs": ["王者巨钳", "奥特米尔狱链", "阿格隆的幸运胫骨", "霜灼颅骨"],
        "skill_augments": ["霰弹 · 伤害", "霰弹 · 半径", "霰弹 · 充能恢复时间", "暗杀 · 伤害"],
        "general_augment_tip": "单孔升满「霰弹·伤害」→复制→塞强化增幅器，配合王者巨钳/奥特米尔狱链怪潮一炸一片！",
        "mid_run_plan": {
            "act1": "R0 拿高爆炮弹，全程覆盖霰弹，小怪死后连环炸晕极易无伤拿3星。",
            "act2": "成型玲珑心+希瓦；饰品追王者巨钳、霜灼颅骨、奥特米尔狱链。",
            "act3": "补风之杖+散慧对剑，杜兹买强化增幅器。",
            "boss": "霰弹与法伤无视 65 甲，持续铺地减速并靠风之杖躲奇迹之轮。",
        },
    },
    # ==================== 斧王 Axe ====================
    "item_dark_carnival_relic_raging_rotor": {
        "route_name": "狂转反击陀螺流",
        "route_key": "tank",
        "archetype": "围绕「狂转旋翼」构筑：高护甲+高魔抗冲进怪堆无限触发反击螺旋，纯伤清场无视护甲！",
        "core_items": [
            ("crimson-guard", "怪潮格挡神装，越聚越硬"),
            ("shivas-guard", "高护甲+范围减速魔伤"),
            ("heart-of-tarrasque", "巨额血量+续航，站桩底气"),
            ("eternal-shroud", "法术吸血+高魔抗，防法系秒杀"),
            ("black-king-bar", "防控保命"),
        ],
        "optional_antiques": ["arcanists-armor", "giants-ring"],
        "synergy_souvenirs": ["瑞格沃的背甲", "尼沙伊图腾", "亚巴顿之纱", "暗影牧师祭袍"],
        "skill_augments": ["反击螺旋 · 伤害", "狂战士之吼 · 额外护甲", "狂战士之吼 · 半径", "淘汰之刃"],
        "general_augment_tip": "「反击螺旋·伤害」是绝对核心！单孔升传说→复制器翻倍→塞进高孔肉装配强化增幅器！",
        "mid_run_plan": {
            "act1": "R0 拿狂转旋翼，前排聚怪转圈清场极快；先出先锋盾/刃甲过渡。",
            "act2": "R7 成型赤红甲+希瓦+永世法衣；共享饰品见瑞格沃的背甲、尼沙伊图腾、亚巴顿之纱无脑拿。",
            "act3": "补恐鳌之心+BKB，杜兹买增幅器，扎皮拿 15% 魔抗。",
            "boss": "反击螺旋为纯粹伤害，无视科里奥克奇 65 甲！注意转轮阶段切勿硬吃满额，及时帮拆棺救人。",
        },
    },
    "item_dark_carnival_relic_bloody_stew": {
        "route_name": "鲜血炖汤团队奶坦流",
        "route_key": "support",
        "archetype": "围绕「鲜血炖汤」构筑：全队高额持续回血+减CD嘲讽，把野排变成不死战车！",
        "core_items": [
            ("guardian-greaves", "团队大奶+自驱散"),
            ("pipe-of-insight", "全队魔抗盾，极克终局弹幕"),
            ("crimson-guard", "全队物理格挡"),
            ("octarine-core", "高频吼与炖汤循环"),
            ("shivas-guard", "补护甲与减速"),
        ],
        "optional_antiques": ["arcanists-armor", "spell-prism"],
        "synergy_souvenirs": ["暗影牧师祭袍", "全知者头环", "亚巴顿之纱", "瑞格沃的背甲"],
        "skill_augments": ["狂战士之吼 · 冷却时间", "狂战士之吼 · 额外护甲", "战斗饥渴 · 吸血", "反击螺旋 · 伤害"],
        "general_augment_tip": "配「全知者头环」可把鲜血炖汤奶量转为范围魔伤！增幅器放进卫士胫甲/玲珑心。",
        "mid_run_plan": {
            "act1": "R0 拿鲜血炖汤，保队友0死亡拿满+10%金币奖励。",
            "act2": "成型卫士胫甲+赤红甲/玲珑心；饰品优先暗影牧师祭袍、全知者头环、亚巴顿之纱。",
            "act3": "补洞察烟斗+希瓦，杜兹买增幅器。",
            "boss": "贴紧队友开烟斗+炖汤抬血，帮拆棺材并抗住杂兵。",
        },
    },
    # ==================== 水晶室女 Crystal Maiden ====================
    "item_dark_carnival_relic_arctic_coat": {
        "route_name": "移动极寒领域流",
        "route_key": "spell",
        "archetype": "围绕「极地大衣」构筑：开大期间自由移动走位躲弹幕，全屏冰雨洗地秒怪打王！",
        "core_items": [
            ("black-king-bar", "开大期间绝对防打断，核心保命"),
            ("octarine-core", "大幅缩短极寒领域CD+法术吸血"),
            ("shivas-guard", "高护甲+减魔抗，移动开大直接冲阵"),
            ("wind-waker", "高移速+无敌兜底"),
            ("aghanims-shard", "限时特惠必买，极大幅强化生存"),
        ],
        "optional_antiques": ["spell-prism", "timeless-relic"],
        "synergy_souvenirs": ["阿格隆的幸运胫骨", "蛇发女妖宝石", "奥特米尔狱链", "霜灼颅骨"],
        "skill_augments": ["极寒领域 · 伤害", "极寒领域 · 冷却时间", "极寒领域 · 额外技能等级", "奥术光环 · 魔法恢复"],
        "general_augment_tip": "单孔升满「极寒领域·伤害」→复制→塞强化增幅器！拿蛇发女妖宝石直接化身蓝盾法坦！",
        "mid_run_plan": {
            "act1": "R0 拿极地大衣，限时特惠出魔晶必买，先攒钱出玲珑心/BKB散件。",
            "act2": "成型黑皇杖+玲珑心；共享饰品见蛇发女妖宝石、阿格隆的幸运胫骨、奥特米尔狱链直接锁。",
            "act3": "补希瓦+风之杖/刷新球，杜兹买强化增幅器。",
            "boss": "开 BKB+移动极寒领域绕着 Boss 走位输出，魔伤轻松打穿 65 甲，完全不吃站桩风险。",
        },
    },
    "item_dark_carnival_relic_frosty_locket": {
        "route_name": "冰霜新星高频法核流",
        "route_key": "cooldown",
        "archetype": "围绕「霜寒挂坠」构筑：极速循环冰霜新星与冰封禁制，高频触发信标/法杖/狱链清场！",
        "core_items": [
            ("octarine-core", "核心减CD引擎，无限连发新星"),
            ("kaya-and-sange", "放大冰霜魔伤+生存"),
            ("shivas-guard", "补护甲+魔伤加深"),
            ("wind-waker", "无敌保命躲弹幕"),
            ("black-king-bar", "防连控"),
        ],
        "optional_antiques": ["spell-prism", "timeless-relic"],
        "synergy_souvenirs": ["阿格隆的幸运胫骨", "传人法杖", "基恩信标", "蛇发女妖宝石"],
        "skill_augments": ["冰霜新星 · 伤害", "冰霜新星 · 冷却时间", "冰霜新星 · 半径", "极寒领域 · 伤害"],
        "general_augment_tip": "单孔升满「冰霜新星·伤害」→复制→塞4孔玲珑心配强化增幅器！",
        "mid_run_plan": {
            "act1": "R0 拿霜寒挂坠，高频新星减速清杂极稳，给全队提供无限蓝量。",
            "act2": "成型玲珑心+散慧对剑；饰品优先阿格隆的幸运胫骨、传人法杖、基恩信标。",
            "act3": "补希瓦+风之杖，杜兹买强化增幅器。",
            "boss": "远距离高频轰新星打穿 65 甲，奇迹之轮开风之杖滞空。",
        },
    },
    # ==================== 矮人直升机 Gyrocopter ====================
    "item_dark_carnival_relic_napalm_array": {
        "route_name": "燃油法伤炮台流",
        "route_key": "spell",
        "archetype": "围绕「凝固汽油弹阵」构筑：高频施法叠满燃油灼烧+信标炮台，无视 65 护甲融化终局王！",
        "core_items": [
            ("octarine-core", "高频火箭弹幕与召唤飞弹叠燃油"),
            ("shivas-guard", "减魔抗+护甲，大幅放大燃油魔伤"),
            ("kaya-and-sange", "法强+血量抗性"),
            ("aghanims-shard", "低价神装，火箭弹幕伤害质变"),
            ("wind-waker", "终局弹幕无敌保命"),
        ],
        "optional_antiques": ["spell-prism", "timeless-relic"],
        "synergy_souvenirs": ["基恩信标", "奥林匹斯护手", "霜灼颅骨", "阿格隆的幸运胫骨"],
        "skill_augments": ["火箭弹幕 · 伤害", "召唤飞弹 · 伤害", "召唤飞弹 · 打击次数", "火箭弹幕 · 冷却时间"],
        "general_augment_tip": "单孔升满「火箭弹幕·伤害」或「召唤飞弹·伤害」→复制→塞进玲珑心配强化增幅器！",
        "mid_run_plan": {
            "act1": "R0 拿凝固汽油弹阵，R1-R3 限时特惠见阿哈利姆魔晶必买！",
            "act2": "成型玲珑心+希瓦；共享饰品必抢基恩信标(高频施法狂下炮台)+霜灼颅骨。",
            "act3": "补散慧对剑+风之杖，杜兹买强化增幅器，扎皮拿 8% 法伤或 15% 魔抗。",
            "boss": "全魔伤构筑直接打穿 65 护甲科里奥克奇，绕圈开弹幕+飞弹轻松融化。",
        },
    },
    "item_dark_carnival_relic_wingmans_badge": {
        "route_name": "僚机高射火炮流",
        "route_key": "attack",
        "archetype": "围绕「僚机徽章」构筑：双倍火炮+攻速暴击雷锤洗地，站撸吸血清屏极快！",
        "core_items": [
            ("satanic", "开火炮瞬间吸满血，最强站撸保命"),
            ("daedalus", "火炮多目标暴击清场爆炸"),
            ("mjollnir", "高频闪电破 65 护甲 Boss"),
            ("black-king-bar", "冲阵开火炮防控"),
            ("butterfly", "攻速+闪避拉满"),
        ],
        "optional_antiques": ["ballista", "paladin-sword"],
        "synergy_souvenirs": ["恶兽颚骨", "夜银战刃", "侧翼机枪手", "奥林匹斯护手"],
        "skill_augments": ["高射火炮 · 额外目标数", "高射火炮 · 冷却时间", "高射火炮 · 额外技能等级", "火箭弹幕 · 伤害"],
        "general_augment_tip": "单孔升满「高射火炮」强化→复制→塞强化增幅器；大炮/雷锤配「装备基础属性」！",
        "mid_run_plan": {
            "act1": "R0 拿僚机徽章(34%胜局第一！)，前期买漩涡/吸血面具过渡。",
            "act2": "R7 成型撒旦+雷神之锤/代达罗斯；饰品优先恶兽颚骨+夜银战刃。",
            "act3": "补 BKB/蝴蝶，杜兹买强化增幅器，留足买命金。",
            "boss": "雷锤闪电+高射火炮持续输出，血线危险立刻开撒旦吸满。",
        },
    },
    # ==================== 森海飞霞 Hoodwink ====================
    "item_dark_carnival_relic_conifer_caltrops": {
        "route_name": "松针蒺藜跑图流",
        "route_key": "cooldown",
        "archetype": "围绕「松针蒺藜」构筑（57%胜局绝对统治！）：开密林奔走边跑边生树撒钉，零风险风筝通关！",
        "core_items": [
            ("octarine-core", "无缝密林奔走+高频爆栗"),
            ("mjollnir", "爆栗弹射狂触闪电破65甲"),
            ("wind-waker", "极限移速+吹风躲弹幕，几乎零阵亡"),
            ("daedalus", "爆栗继承暴击补爆发"),
            ("aghanims-shard", "诱饵+额外伤害"),
        ],
        "optional_antiques": ["spell-prism", "ballista"],
        "synergy_souvenirs": ["践踏之爪", "爆破靴", "基恩信标", "阿格隆的幸运胫骨"],
        "skill_augments": ["爆栗出击 · 弹射次数", "爆栗出击 · 额外伤害", "爆栗出击 · 冷却时间", "密林奔走"],
        "general_augment_tip": "单孔升满「爆栗出击·弹射次数/伤害」→复制→塞玲珑心配增幅器；全程跑动绝不站桩！",
        "mid_run_plan": {
            "act1": "R0 拿松针蒺藜，全程开奔走绕怪潮放蒺藜+爆栗，前期无伤拿星。",
            "act2": "成型雷神之锤+玲珑心；共享饰品必抢践踏之爪、爆破靴(跑动减魔抗)、基恩信标。",
            "act3": "补风之杖+代达罗斯，杜兹买强化增幅器。",
            "boss": "全游最稳风筝终局王！绕场奔走铺松针+甩爆栗，奇迹之轮直接风之杖或加速贴边。",
        },
    },
    "item_dark_carnival_relic_seed_repeater": {
        "route_name": "爆栗连发弹射流",
        "route_key": "attack",
        "archetype": "围绕「种子连发器」构筑：爆栗多重连发配雷锤大炮，瞬间蒸发怪潮与Boss！",
        "core_items": [
            ("mjollnir", "多重爆栗疯狂触发连环闪电"),
            ("daedalus", "爆栗继承超高暴击伤害"),
            ("octarine-core", "缩短爆栗CD"),
            ("wind-waker", "保命位移"),
            ("hurricane-pike", "拉开安全射程"),
        ],
        "optional_antiques": ["ballista", "elven-tunic"],
        "synergy_souvenirs": ["奥林匹斯护手", "夜银战刃", "基恩信标", "恶兽颚骨"],
        "skill_augments": ["爆栗出击 · 弹射次数", "爆栗出击 · 额外伤害", "爆栗出击 · 冷却时间", "一箭穿心 · 伤害"],
        "general_augment_tip": "「爆栗出击·弹射次数」单孔升传说+复制器翻倍+增幅器，伤害直接几何级爆炸！",
        "mid_run_plan": {
            "act1": "R0 拿种子连发器，R1-R3 速出漩涡，爆栗清杂无压力。",
            "act2": "R7 成型雷神之锤+代达罗斯；强化全砸爆栗弹射与伤害。",
            "act3": "补玲珑心+风之杖，杜兹买强化增幅器。",
            "boss": "远距离连发爆栗触发雷锤破 65 甲，高机动躲弹幕。",
        },
    },
    # ==================== 昆卡 Kunkka ====================
    "item_dark_carnival_relic_captains_wheel": {
        "route_name": "无限幽灵船法坦流",
        "route_key": "cooldown",
        "archetype": "围绕「船长舵轮」构筑（42%胜局第一！）：无限幽灵船全队40%减伤+高频洪流控场！",
        "core_items": [
            ("octarine-core", "无限开船灵魂装"),
            ("refresher-orb", "双幽灵船+双洪流连控"),
            ("shivas-guard", "高护甲+魔伤加深"),
            ("black-king-bar", "稳定进场开船"),
            ("eternal-shroud", "魔抗+挨打回蓝永动"),
        ],
        "optional_antiques": ["spell-prism", "arcanists-armor"],
        "synergy_souvenirs": ["阿格隆的幸运胫骨", "尼沙伊图腾", "瑞格沃的背甲", "亚巴顿之纱"],
        "skill_augments": ["幽灵船 · 冷却时间", "幽灵船 · 伤害", "洪流 · 伤害", "洪流 · 冷却时间"],
        "general_augment_tip": "单孔升满「幽灵船·冷却/伤害」→复制→塞玲珑心配强化增幅器！配幸运胫骨连发开船直接通关！",
        "mid_run_plan": {
            "act1": "R0 拿船长舵轮，每波都给队友挂兰姆酒减伤稳拿3星。",
            "act2": "R7 成型玲珑心+希瓦/永世法衣；共享饰品必抢阿格隆的幸运胫骨+尼沙伊图腾。",
            "act3": "补刷新球+BKB，杜兹买强化增幅器。",
            "boss": "全队常驻幽灵船 40% 延迟减伤，魔伤持续轰穿 65 甲 Boss！",
        },
    },
    "item_dark_carnival_relic_claddish_cutlass": {
        "route_name": "水刀一刀清屏流",
        "route_key": "attack",
        "archetype": "围绕「克拉狄什弯刀」构筑：堆极限攻击与暴击，一发潮汐使者水刀蒸发整屏怪潮！",
        "core_items": [
            ("daedalus", "水刀暴击绝对核心，必出！"),
            ("satanic", "一刀溅射吸满血"),
            ("assault-cuirass", "护甲+减甲+攻速"),
            ("black-king-bar", "近战砍刀防连控"),
            ("octarine-core", "缩减水刀与幽灵船CD"),
        ],
        "optional_antiques": ["vindicators-axe", "paladin-sword"],
        "synergy_souvenirs": ["阿兹约格之镰", "老石子", "恶兽颚骨", "尤涅若的武士刀"],
        "skill_augments": ["潮汐使者 · 伤害", "潮汐使者 · 冷却时间", "潮汐使者 · 溅射范围", "幽灵船 · 伤害"],
        "general_augment_tip": "单孔升满「潮汐使者·伤害」→复制→塞进大炮/强袭配强化增幅器与装备基础属性！",
        "mid_run_plan": {
            "act1": "R0 拿克拉狄什弯刀，早拿老石子叠加基础攻击，攒钱直奔水晶剑/大炮。",
            "act2": "R7 成型代达罗斯+撒旦；饰品追阿兹约格之镰、恶兽颚骨。",
            "act3": "补强袭胸甲(减甲打王)+BKB，杜兹买强化增幅器。",
            "boss": "靠强袭减甲+水刀暴击打穿 Boss，幽灵船减伤保自己近身不死。",
        },
    },
    # ==================== 巨魔战将 Troll Warlord ====================
    "item_dark_carnival_relic_trick_hatchets": {
        "route_name": "0CD呼啦圈飞斧流",
        "route_key": "cooldown",
        "archetype": "围绕「戏法短斧」构筑（B站热门轮椅套路！）：堆满减CD实现近战/远程飞斧无缝呼啦圈清屏！",
        "core_items": [
            ("octarine-core", "0CD呼啦圈核心引擎！"),
            ("shivas-guard", "高护甲+减魔抗，贴身转圈极硬"),
            ("kaya-and-sange", "放大飞斧法伤+抗性"),
            ("black-king-bar", "转圈防被控"),
            ("bloodstone", "飞斧持续法术吸血不死"),
        ],
        "optional_antiques": ["spell-prism", "arcanists-armor"],
        "synergy_souvenirs": ["阿格隆的幸运胫骨", "基恩信标", "霜灼颅骨", "亚巴顿之纱"],
        "skill_augments": ["旋风飞斧 · 冷却时间", "旋风飞斧 · 伤害", "旋风飞斧 · 额外技能等级", "战斗专注 · 冷却时间"],
        "general_augment_tip": "单孔升满「旋风飞斧·冷却时间/伤害」→复制→塞玲珑心配强化增幅器，达成0CD无限转斧！",
        "mid_run_plan": {
            "act1": "R0 拿戏法短斧，直接走减CD法伤飞斧路线（别按传统物理出装！）。",
            "act2": "R7 优先成型玲珑心+希瓦/血精石；强化全砸旋风飞斧冷却与伤害，憨包必拿+9%减CD。",
            "act3": "补 BKB/散慧对剑，杜兹买强化增幅器。",
            "boss": "飞斧高魔伤无视 65 护甲，近战飞斧自带致盲+战斗专注锁血极稳！",
        },
    },
    "item_dark_carnival_relic_berserkers_kit": {
        "route_name": "近战狂战站撸流",
        "route_key": "attack",
        "archetype": "围绕「狂战士套件」构筑：极限攻速+吸血+破甲，大招锁血正面硬刚一切Boss！",
        "core_items": [
            ("black-king-bar", "近战贴脸防风筝连控"),
            ("satanic", "双保险吸血站撸"),
            ("assault-cuirass", "减甲+护甲+攻速，破65甲刚需"),
            ("daedalus", "极限攻速暴击爆发"),
            ("mjollnir", "高频闪电清杂+破甲"),
        ],
        "optional_antiques": ["vindicators-axe", "paladin-sword"],
        "synergy_souvenirs": ["尤涅若的武士刀", "阿兹约格之镰", "恶兽颚骨", "无翼太刀"],
        "skill_augments": ["战斗专注 · 冷却时间", "战斗专注 · 持续时间", "狂战士之怒", "热血战魂"],
        "general_augment_tip": "单孔升满「战斗专注·冷却/持续时间」→复制→塞强化增幅器；配无翼太刀叠流血打穿Boss！",
        "mid_run_plan": {
            "act1": "R0 拿狂战士套件，近战高攻速稳清前排，省钱等R7核心大件。",
            "act2": "R7 成型 BKB+撒旦/强袭；共享饰品必拿阿兹约格之镰(清杂)+尤涅若的武士刀+恶兽颚骨。",
            "act3": "补代达罗斯/雷锤，杜兹买强化增幅器。",
            "boss": "强袭减甲+雷锤+无翼太刀破 65 甲，危急时刻开战斗专注锁血硬吃。",
        },
    },
    # ==================== 莉娜 Lina ====================
    "item_dark_carnival_relic_splintered_bolt": {
        "route_name": "分裂神灭斩法核流",
        "route_key": "spell",
        "archetype": "围绕「分裂雷击」构筑（36%胜局第一！）：神灭斩一发分裂清屏+秒杀Boss，极速减CD永动！",
        "core_items": [
            ("octarine-core", "大幅压低神灭斩CD"),
            ("bloodstone", "一发神灭斩直接回满血"),
            ("shivas-guard", "减魔抗+护甲"),
            ("black-king-bar", "防打断暴毙"),
            ("wind-waker", "高移速+无敌躲弹幕"),
        ],
        "optional_antiques": ["spell-prism", "timeless-relic"],
        "synergy_souvenirs": ["阿格隆的幸运胫骨", "蛇发女妖宝石", "基恩信标", "奥特米尔狱链"],
        "skill_augments": ["神灭斩 · 伤害", "神灭斩 · 冷却时间", "神灭斩 · 额外技能等级", "龙破斩 · 伤害"],
        "general_augment_tip": "「神灭斩·伤害」是全游最炸裂的单孔复制目标！升传说→复制→塞进6孔血精石/4孔玲珑心配增幅器！",
        "mid_run_plan": {
            "act1": "R0 拿分裂雷击，靠龙破斩与神灭斩快速清怪攒钱。",
            "act2": "R7 成型玲珑心+血精石；共享饰品见阿格隆的幸运胫骨、蛇发女妖宝石必锁。",
            "act3": "补 BKB/风之杖/魔晶，杜兹买强化增幅器。",
            "boss": "神灭斩纯粹/高魔伤专克 65 甲科里奥克奇，保持满层炽魂走位轰炸！",
        },
    },
    "item_dark_carnival_relic_smoldering_soul": {
        "route_name": "炽魂双修平A流",
        "route_key": "attack",
        "archetype": "围绕「余烬之魂」构筑：满层炽魂极限攻速+法物混合输出，机枪扫射融化Boss！",
        "core_items": [
            ("mjollnir", "满层炽魂疯狂触发闪电破65甲"),
            ("daedalus", "高攻速暴击爆发"),
            ("satanic", "站撸吸血保命"),
            ("black-king-bar", "防控制秒杀"),
            ("hurricane-pike", "拉开安全射程"),
        ],
        "optional_antiques": ["ballista", "elven-tunic"],
        "synergy_souvenirs": ["侧翼机枪手", "奥林匹斯护手", "夜银战刃", "恶兽颚骨"],
        "skill_augments": ["炽魂 · 攻击速度", "炽魂 · 额外技能等级", "龙破斩 · 冷却时间", "神灭斩 · 伤害"],
        "general_augment_tip": "单孔叠「炽魂」或「神灭斩」配强化增幅器，大炮/雷锤插装备基础属性！",
        "mid_run_plan": {
            "act1": "R0 拿余烬之魂，先出漩涡过渡，全程保持炽魂层数不断。",
            "act2": "R7 成型雷神之锤+代达罗斯；饰品必拿侧翼机枪手+奥林匹斯护手+恶兽颚骨。",
            "act3": "补撒旦+BKB，杜兹买强化增幅器。",
            "boss": "利用满层炽魂超高移速边走边A，雷锤闪电轻松打穿 65 甲。",
        },
    },
    # ==================== 电炎绝手 Snapfire ====================
    "item_dark_carnival_relic_spread_shooter": {
        "route_name": "散弹霹雳铁手流",
        "route_key": "attack",
        "archetype": "围绕「散弹发射器」构筑（52%胜局统治！）：贴脸散弹+霹雳铁手多发连射暴击洗地！",
        "core_items": [
            ("daedalus", "铁手多发连射暴击爆炸"),
            ("mjollnir", "高频触发闪电清杂破65甲"),
            ("hurricane-pike", "补射程+保命拉扯"),
            ("black-king-bar", "防被打断"),
            ("satanic", "高攻速瞬间满血"),
        ],
        "optional_antiques": ["ballista", "elven-tunic"],
        "synergy_souvenirs": ["夜银战刃", "侧翼机枪手", "恶兽颚骨", "阿格隆的幸运胫骨"],
        "skill_augments": ["霹雳铁手 · 攻击次数", "霹雳铁手 · 每发基础伤害", "霹雳铁手 · 冷却时间", "电光石火"],
        "general_augment_tip": "单孔升满「霹雳铁手·攻击次数/基础伤害」→复制→塞强化增幅器，一轮铁手直接秒精英！",
        "mid_run_plan": {
            "act1": "R0 拿散弹发射器，R1-R3 速出漩涡，清怪速度第一梯队。",
            "act2": "R7 成型代达罗斯+雷神之锤；强化全砸霹雳铁手，饰品抢夜银战刃+侧翼机枪手。",
            "act3": "补 BKB/撒旦/风之杖，杜兹买强化增幅器。",
            "boss": "中距离铁手+散弹倾泻，用饼干跳或飓风长戟躲 Boss 弹幕。",
        },
    },
    "item_dark_carnival_relic_dragon_shells": {
        "route_name": "1级龙焰大招轰炸流",
        "route_key": "spell",
        "archetype": "围绕「龙焰弹」构筑：1级学蜥蜴绝吻，高频超远距法伤轰炸，安逸打穿65甲Boss！",
        "core_items": [
            ("octarine-core", "大幅缩减大招与技能CD"),
            ("shivas-guard", "减魔抗+减速放大岩浆伤害"),
            ("kaya-and-sange", "法强+血量抗性"),
            ("wind-waker", "保命躲弹幕"),
            ("black-king-bar", "开大防打断"),
        ],
        "optional_antiques": ["spell-prism", "timeless-relic"],
        "synergy_souvenirs": ["阿格隆的幸运胫骨", "巫毒杖", "基恩信标", "霜灼颅骨"],
        "skill_augments": ["蜥蜴绝吻 · 伤害", "蜥蜴绝吻 · 冷却时间", "蜥蜴绝吻 · 弹数", "龙炎饼干 · 伤害"],
        "general_augment_tip": "单孔升满「蜥蜴绝吻·伤害/弹数」→复制→塞4孔玲珑心配增幅器！",
        "mid_run_plan": {
            "act1": "R0 拿龙焰弹直接1级学大，超远距洗地稳拿3星。",
            "act2": "成型玲珑心+希瓦；饰品追阿格隆的幸运胫骨+巫毒杖+霜灼颅骨。",
            "act3": "补 BKB/风之杖/散慧对剑，杜兹买强化增幅器。",
            "boss": "纯魔伤远距轰炸无视 65 甲，注意开大前留好安全身位。",
        },
    },
    # ==================== 虚无之灵 Void Spirit ====================
    "item_dark_carnival_relic_dimensional_blade": {
        "route_name": "无限太虚无敌法刺流",
        "route_key": "cooldown",
        "archetype": "围绕「次元之刃」构筑：双CD无限太虚之径+异化无敌帧，疯魔难度最强兜底单核！",
        "core_items": [
            ("octarine-core", "核心减CD装，无缝无敌循环"),
            ("kaya-and-sange", "法强+抗性+回蓝"),
            ("shivas-guard", "护甲+减魔抗+减速"),
            ("bloodstone", "法术吸血瞬间回满"),
            ("wind-waker", "衔接异化无敌，实现零受击"),
        ],
        "optional_antiques": ["spell-prism", "princes-knife"],
        "synergy_souvenirs": ["尼沙伊图腾", "王者巨钳", "阿格隆的幸运胫骨", "基恩信标"],
        "skill_augments": ["太虚之径 · 充能恢复时间", "太虚之径 · 虚无印记伤害", "异化 · 伤害", "异化 · 冷却时间"],
        "general_augment_tip": "单孔升满「太虚之径」或「异化」冷却/伤害→复制→塞进6孔血精石/8孔亲王短刀配增幅器！",
        "mid_run_plan": {
            "act1": "R0 拿次元之刃，高机动清怪攒钱，不乱刷店。",
            "act2": "R7 成型玲珑心+血精石/散慧对剑；饰品必抢尼沙伊图腾+王者巨钳+幸运胫骨，憨包拿9%减CD。",
            "act3": "补希瓦+风之杖，杜兹买强化增幅器。",
            "boss": "太虚之径+异化+风之杖全程无敌帧躲转轮弹幕，魔伤轻松融化科里奥克奇！",
        },
    },
    "item_dark_carnival_relic_aether_echoes": {
        "route_name": "以太回响1级大招流",
        "route_key": "cooldown",
        "archetype": "围绕「以太回响」构筑：1级学太虚之径，高频穿梭+残阴连锁清场！",
        "core_items": [
            ("octarine-core", "太虚之径与异化永动"),
            ("bloodstone", "高频法术吸血"),
            ("shivas-guard", "补护甲+魔伤加深"),
            ("kaya-and-sange", "法强+生存"),
            ("wind-waker", "无缝无敌保命"),
        ],
        "optional_antiques": ["spell-prism", "princes-knife"],
        "synergy_souvenirs": ["阿格隆的幸运胫骨", "尼沙伊图腾", "王者巨钳", "基恩信标"],
        "skill_augments": ["太虚之径 · 充能恢复时间", "太虚之径 · 虚无印记伤害", "残阴 · 伤害", "异化 · 冷却时间"],
        "general_augment_tip": "单孔升满「太虚之径·充能/伤害」→复制→塞高孔装备配强化增幅器！",
        "mid_run_plan": {
            "act1": "R0 拿以太回响直接1级学大，前期穿梭清杂效率极高。",
            "act2": "R7 成型玲珑心+血精石；饰品抢幸运胫骨+尼沙伊图腾+王者巨钳。",
            "act3": "补希瓦+风之杖，杜兹买强化增幅器。",
            "boss": "靠高机动与无敌帧躲掉全部 Boss 弹幕，稳定单人兜底通关。",
        },
    },
    # ==================== 破晓辰星 Dawnbreaker ====================
    "item_dark_carnival_relic_gleaming_hammer": {
        "route_name": "天光大招光环流",
        "route_key": "cooldown",
        "archetype": "围绕「闪光重锤」构筑：1级学大招+锤子留地持续发大招光环，能奶能打能控！",
        "core_items": [
            ("octarine-core", "高频丢锤子铺大招光环+缩减大招CD"),
            ("shivas-guard", "高护甲+范围魔伤减速"),
            ("eternal-shroud", "魔抗+挨打回蓝永动"),
            ("black-king-bar", "防打断星破天惊与进场"),
            ("assault-cuirass", "护甲+减甲帮全队打Boss"),
        ],
        "optional_antiques": ["arcanists-armor", "spell-prism"],
        "synergy_souvenirs": ["瑞格沃的背甲", "尼沙伊图腾", "亚巴顿之纱", "全知者头环"],
        "skill_augments": ["天光现世", "上界重锤 · 战锤伤害", "上界重锤 · 冷却时间", "星破天惊 · 挥击"],
        "general_augment_tip": "单孔升满「天光现世」脉冲或「上界重锤」伤害/CD→复制→塞玲珑心配强化增幅器！",
        "mid_run_plan": {
            "act1": "R0 拿闪光重锤直接1级学大！锤子丢怪堆不召回，持续10秒脉冲奶人+烧怪。",
            "act2": "R7 成型玲珑心+希瓦/永世法衣；饰品追瑞格沃的背甲、尼沙伊图腾、全知者头环。",
            "act3": "补 BKB/强袭胸甲，杜兹买强化增幅器，扎皮拿15%魔抗。",
            "boss": "锤子丢 Boss 脚下持续奶近战队友并打魔伤，大招随时飞救濒死队友。",
        },
    },
    "item_dark_carnival_relic_solar_battery": {
        "route_name": "太阳能连击爆发流",
        "route_key": "attack",
        "archetype": "围绕「太阳能电池」构筑：主动开启5秒+100攻速全额熠熠生辉暴击奶，站撸输出拉满！",
        "core_items": [
            ("assault-cuirass", "攻速+护甲+减甲，极致放大连击"),
            ("black-king-bar", "开启电池期间防控制"),
            ("satanic", "双倍吸血站撸不倒"),
            ("daedalus", "高频暴击爆发"),
            ("abyssal-blade", "近战控场+格挡"),
        ],
        "optional_antiques": ["vindicators-axe", "paladin-sword"],
        "synergy_souvenirs": ["阿兹约格之镰", "恶兽颚骨", "瑞格沃的背甲", "老石子"],
        "skill_augments": ["熠熠生辉 · 额外伤害", "熠熠生辉 · 治疗", "星破天惊 · 挥击", "星破天惊 · 冷却时间"],
        "general_augment_tip": "单孔升满「熠熠生辉」或「星破天惊」伤害→复制→塞进大炮/强袭配强化增幅器！",
        "mid_run_plan": {
            "act1": "R0 拿太阳能电池，每波开主动连击暴击回血，轻松单刷精英。",
            "act2": "R7 成型强袭+BKB+撒旦；共享饰品必拿阿兹约格之镰+恶兽颚骨。",
            "act3": "补代达罗斯/深渊之刃，杜兹买强化增幅器。",
            "boss": "开 BKB+太阳能电池贴脸疯狂暴击奶全队，强袭减甲速破 65 甲！",
        },
    },
    # ==================== 通用定型共享纪念品路线 ====================
    "item_dark_carnival_relic_gorgons_gem": {
        "route_name": "蓝盾法坦流（蛇发宝石）",
        "route_key": "spell",
        "archetype": "围绕「蛇发女妖宝石」构筑：蓝量变全伤护盾+15%法术吸蓝，高蓝量法核直接化身不死法坦！",
        "core_items": [
            ("octarine-core", "巨额蓝量上限+减CD=超厚护盾"),
            ("shivas-guard", "高护甲+高智力蓝量，蓝盾极耐打"),
            ("bloodstone", "大蓝量+回复续航"),
            ("scythe-of-vyse", "最高智力回蓝大件，大幅增厚蓝盾"),
            ("wind-waker", "高智力+无敌保命"),
        ],
        "optional_antiques": ["spell-prism", "timeless-relic"],
        "synergy_souvenirs": ["阿格隆的幸运胫骨", "传人法杖", "基恩信标", "霜灼颅骨"],
        "skill_augments": ["冷却时间", "伤害", "额外技能等级"],
        "general_augment_tip": "堆智力/魔法上限=堆护盾！绝不拿「邪异·魔法值/智力」负面，增幅器插进玲珑心/血精石！",
        "mid_run_plan": {
            "act1": "拿蛇发女妖宝石后，所有装备优先挑加智力/魔法上限的件（注意力量英雄慎走此路）。",
            "act2": "R7 成型玲珑心+希瓦/血精石，蓝盾厚度堪比坦克，技能不断吸蓝几乎不掉血。",
            "act3": "补羊刀/风之杖，杜兹买强化增幅器。",
            "boss": "高魔伤+超厚蓝盾稳吃失误，奇迹之轮仍需风之杖躲避防空蓝。",
        },
    },
}


def get_starter_souvenir_options(hero_id: str, data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """返回本英雄 R0 开局第 1 件纪念品的快捷选项（4 件专属 + 3 件热门定型共享）。"""
    svs = data.get("souvenirs") or []
    excl = [s for s in svs if s.get("only_hero") == hero_id]
    # 补充 3 件本英雄池中最高泛用/定型共享纪念品
    hot_shared_ids = [
        "item_dark_carnival_relic_aggrons_lucky_tibia",
        "item_dark_carnival_relic_gorgons_gem",
        "item_dark_carnival_relic_deploy_turrets",
        "item_dark_carnival_relic_moon_glaive",
        "item_dark_carnival_relic_bristleback",
        "item_dark_carnival_relic_nishai_totem",
    ]
    sv_by_id = {s["id"]: s for s in svs}
    shared_opts = []
    for sid in hot_shared_ids:
        s = sv_by_id.get(sid)
        if not s:
            continue
        if hero_id in (s.get("main_heroes") or []) or hero_id in (s.get("flex_heroes") or []):
            shared_opts.append(s)
        if len(shared_opts) >= 3:
            break

    out: List[Dict[str, Any]] = []
    for s in excl + shared_opts:
        rt = SOUVENIR_BUILD_ROUTES.get(s["id"])
        route_hint = rt["route_name"] if rt else _infer_short_route_name(s)
        out.append({
            "id": s["id"],
            "name_zh": s["name_zh"],
            "icon_url": s.get("icon_url", ""),
            "is_exclusive": bool(s.get("only_hero") == hero_id),
            "route_hint": route_hint,
            "summary": s.get("summary", ""),
        })
    return out


def _infer_short_route_name(sv: Dict[str, Any]) -> str:
    tags = set(sv.get("tags") or [])
    if "Cooldown" in tags or "Spell" in tags:
        return f"{sv['name_zh'][:4]}法核流"
    if "Attack" in tags:
        return f"{sv['name_zh'][:4]}平A流"
    if "Survival" in tags or "Defense" in tags:
        return f"{sv['name_zh'][:4]}坦度流"
    if "Summon" in tags:
        return f"{sv['name_zh'][:4]}召唤流"
    return f"{sv['name_zh'][:4]}专精流"


def resolve_souvenir_route_override(
    hero_id: str,
    anchor_souvenir_id: str,
    data: Dict[str, Any],
    base_profile: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    """根据本局第 1 件纪念品（anchor_souvenir_id），生成完整路线覆写配置。
    若命中 30+ 精选路线表则使用精准手工配置；否则根据纪念品标签/技能关联智能推导出专属路线！
    """
    if not anchor_souvenir_id:
        return None
    sv_by_id = {s["id"]: s for s in (data.get("souvenirs") or [])}
    sv = sv_by_id.get(anchor_souvenir_id)
    if not sv:
        return None

    # 1) 命中精选首件路线表
    curated = SOUVENIR_BUILD_ROUTES.get(anchor_souvenir_id)
    if curated:
        return {
            "anchor_souvenir_id": anchor_souvenir_id,
            "anchor_souvenir_name": sv["name_zh"],
            "anchor_souvenir_icon": sv.get("icon_url", ""),
            "route_name": curated["route_name"],
            "route_key": curated["route_key"],
            "archetype": curated["archetype"],
            "core_items": list(curated["core_items"]),
            "optional_antiques": list(curated.get("optional_antiques") or []),
            "synergy_souvenirs": list(curated.get("synergy_souvenirs") or []),
            "skill_augments": list(curated.get("skill_augments") or []),
            "general_augment_tip": curated.get("general_augment_tip", ""),
            "mid_run_plan": dict(curated.get("mid_run_plan") or {}),
            "is_curated": True,
        }

    # 2) 全 186 件纪念品智能推导兜底：读取标签 + 关联技能名，动态围绕该纪念品生成路线
    tags = set(sv.get("tags") or [])
    desc = f"{sv.get('summary', '')} {sv.get('description', '')}"
    hero_augs = [a for a in (data.get("augments") or []) if a.get("hero_id") == hero_id]
    # 找出描述中明确提到的英雄技能，优先把该技能的强化顶到最前
    matched_skill_names: List[str] = []
    for ag in hero_augs:
        sk_prefix = ag["name"].split("·")[0].strip()
        if len(sk_prefix) >= 2 and sk_prefix in desc:
            if ag["name"] not in matched_skill_names:
                matched_skill_names.append(ag["name"])
        if len(matched_skill_names) >= 3:
            break

    if "Spell" in tags or "Cooldown" in tags:
        r_key = "spell" if "Spell" in tags else "cooldown"
        dyn_items = [
            ("octarine-core", f"高频触发「{sv['name_zh']}」核心减CD装"),
            ("shivas-guard", "护甲+减魔抗+减速，放大法伤"),
            ("kaya-and-sange", "法强+血量抗性"),
            ("wind-waker", "终局弹幕无敌保命"),
            ("black-king-bar", "防控保命"),
        ]
        dyn_synergy = ["阿格隆的幸运胫骨", "基恩信标", "霜灼颅骨", "蛇发女妖宝石"]
    elif "Attack" in tags:
        r_key = "attack"
        dyn_items = [
            ("mjollnir", f"配合「{sv['name_zh']}」高频闪电破65甲"),
            ("daedalus", "高额暴击打穿Boss"),
            ("satanic", "站撸吸血回满"),
            ("black-king-bar", "防控输出保障"),
            ("assault-cuirass", "攻速+护甲+减甲"),
        ]
        dyn_synergy = ["恶兽颚骨", "夜银战刃", "侧翼机枪手", "奥林匹斯护手"]
    elif "Survival" in tags or "Defense" in tags:
        r_key = "tank"
        dyn_items = [
            ("crimson-guard", "前排格挡核心"),
            ("shivas-guard", "高护甲+减速"),
            ("eternal-shroud", "魔抗+续航"),
            ("heart-of-tarrasque", "巨额血量扛伤"),
            ("black-king-bar", "防控保命"),
        ]
        dyn_synergy = ["瑞格沃的背甲", "尼沙伊图腾", "亚巴顿之纱", "暗影牧师祭袍"]
    else:
        r_key = "auto"
        dyn_items = list(base_profile.get("core_items") or [])
        dyn_synergy = ["阿格隆的幸运胫骨", "恶兽颚骨", "基恩信标"]

    # 如果本英雄已有匹配的专属技能强化，拼上原有主力强化
    base_skills = list((base_profile.get("core_augments") or {}).get("skills") or [])
    final_skills = matched_skill_names + [s for s in base_skills if s not in matched_skill_names]

    r_name = _infer_short_route_name(sv)
    return {
        "anchor_souvenir_id": anchor_souvenir_id,
        "anchor_souvenir_name": sv["name_zh"],
        "anchor_souvenir_icon": sv.get("icon_url", ""),
        "route_name": r_name,
        "route_key": r_key,
        "archetype": f"围绕首件纪念品「{sv['name_zh']}」构筑：{sv.get('summary', '')}",
        "core_items": dyn_items,
        "optional_antiques": list(base_profile.get("optional_antiques") or []),
        "synergy_souvenirs": dyn_synergy,
        "skill_augments": final_skills[:4],
        "general_augment_tip": f"优先强化「{sv['name_zh']}」本体与关联主力技能，单孔升传说→复制→塞高孔装备配强化增幅器！",
        "mid_run_plan": dict(base_profile.get("mid_run_plan") or {}),
        "is_curated": False,
    }
