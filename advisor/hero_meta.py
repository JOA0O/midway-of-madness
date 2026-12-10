"""全 20 位活跃英雄 3,000,000 局（BV1YJCiz7EKX / thewondercow）实证数据策略库。

包含每位英雄的：
- 总体胜率 (win_rate)
- 开局 Top 5 最高胜率纪念品及追逐强化方向 (top_souvenirs)
- Top 3 神级双纪念品组合与峰值伤害 (top_pairs)
- Top 4 最高胜率强化词条 (top_augments)
- Top 6 最高胜率商店核心装与「钉住(Pin) vs 跳过」胜率差 (top_items)
- 最佳 / 最差 3 名队友胜率差 (best_allies / worst_allies)
- 本英雄专属 NPC 必拿 / 避坑清单 (npc_take / npc_skip)
"""

from __future__ import annotations

from typing import Any, Dict

HERO_META_3M: Dict[str, Dict[str, Any]] = {
  "axe": {
    "win_rate": "47%",
    "top_souvenirs": [
      {
        "id": "item_dark_carnival_relic_shadow_wave",
        "wr": "63%",
        "delta": 16.8,
        "chase": "Any"
      },
      {
        "id": "item_dark_carnival_relic_raging_rotor",
        "wr": "58%",
        "delta": 11.2,
        "chase": "One Man Army"
      },
      {
        "id": "item_dark_carnival_relic_veil_of_avernus",
        "wr": "56%",
        "delta": 8.9,
        "chase": "Culling Blade"
      },
      {
        "id": "item_dark_carnival_relic_nishai_totem",
        "wr": "54%",
        "delta": 7.2,
        "chase": "Berserkers Call"
      },
      {
        "id": "item_dark_carnival_relic_kraken_shell",
        "wr": "53%",
        "delta": 6.8,
        "chase": "Counter Helix"
      }
    ],
    "top_pairs": [
      {
        "s1": "item_dark_carnival_relic_kraken_shell",
        "s2": "item_dark_carnival_relic_veil_of_avernus",
        "wr": "77%",
        "peak_dmg": "910k"
      },
      {
        "s1": "item_dark_carnival_relic_juxtapose",
        "s2": "item_dark_carnival_relic_raging_rotor",
        "wr": "76%",
        "peak_dmg": "992k"
      },
      {
        "s1": "item_dark_carnival_relic_bristleback",
        "s2": "item_dark_carnival_relic_kraken_shell",
        "wr": "76%",
        "peak_dmg": "936k"
      }
    ],
    "top_augments": [
      {
        "name": "Frenzy Duration",
        "source": "Raging Rotor",
        "wr": "71%"
      },
      {
        "name": "Level",
        "source": "Counter Helix",
        "wr": "67%"
      },
      {
        "name": "Damage Reduction",
        "source": "Counter Helix",
        "wr": "63%"
      },
      {
        "name": "Active Duration",
        "source": "Red Mist War Drum",
        "wr": "62%"
      }
    ],
    "top_items": [
      {
        "id": "armlet",
        "wr": "61%",
        "pass_wr": "44%",
        "pin_delta": 4.1
      },
      {
        "id": "yasha",
        "wr": "62%",
        "pass_wr": "47%",
        "pin_delta": 0.0
      },
      {
        "id": "assault-cuirass",
        "wr": "59%",
        "pass_wr": "45%",
        "pin_delta": 0.6
      },
      {
        "id": "pipe-of-insight",
        "wr": "61%",
        "pass_wr": "47%",
        "pin_delta": 8.6
      },
      {
        "id": "sange",
        "wr": "57%",
        "pass_wr": "46%",
        "pin_delta": -4.6
      },
      {
        "id": "shivas-guard",
        "wr": "57%",
        "pass_wr": "46%",
        "pin_delta": 3.4
      }
    ],
    "best_allies": [
      {
        "hero_id": "largo",
        "delta": 17.8
      },
      {
        "hero_id": "mirana",
        "delta": 7.1
      },
      {
        "hero_id": "legion_commander",
        "delta": 5.0
      }
    ],
    "worst_allies": [
      {
        "hero_id": "snapfire",
        "delta": -9.0
      },
      {
        "hero_id": "kez",
        "delta": -8.4
      },
      {
        "hero_id": "void_spirit",
        "delta": -6.5
      }
    ],
    "npc_take": [
      "Bashy 选金币 +9.9",
      "Crumpy 纪念品强化 +7.6",
      "Doozy +1道具充能 +7.2",
      "Eggmund 拿蛋 +6.8",
      "Doozy 强化增幅 +6.5",
      "Fortuna 稳拿300金 +5.1"
    ],
    "npc_skip": [
      "Asmodeal 卖命换坚毅 -14.6",
      "Tubby 缩小 -8.6",
      "Bashy 玻璃大炮 -7.2",
      "Keeno 冷却 -5.8"
    ]
  },
  "crystal_maiden": {
    "win_rate": "41%",
    "top_souvenirs": [
      {
        "id": "item_dark_carnival_relic_strygwyrs_tooth",
        "wr": "74%",
        "delta": 32.1,
        "chase": "Frostbite"
      },
      {
        "id": "item_dark_carnival_relic_tether",
        "wr": "58%",
        "delta": 16.2,
        "chase": "Glacial Guard"
      },
      {
        "id": "item_dark_carnival_relic_arcane_bolt",
        "wr": "54%",
        "delta": 12.3,
        "chase": "Crystal Nova"
      },
      {
        "id": "item_dark_carnival_relic_gorgons_gem",
        "wr": "53%",
        "delta": 11.6,
        "chase": "Frostbite"
      },
      {
        "id": "item_dark_carnival_relic_deploy_turrets",
        "wr": "52%",
        "delta": 10.5,
        "chase": "Any"
      }
    ],
    "top_pairs": [
      {
        "s1": "item_dark_carnival_relic_arctic_coat",
        "s2": "item_dark_carnival_relic_deploy_turrets",
        "wr": "69%",
        "peak_dmg": "1.4M"
      },
      {
        "s1": "item_dark_carnival_relic_arcane_bolt",
        "s2": "item_dark_carnival_relic_arctic_coat",
        "wr": "61%",
        "peak_dmg": "1.1M"
      },
      {
        "s1": "item_dark_carnival_relic_arcane_bolt",
        "s2": "item_dark_carnival_relic_chilling_cane",
        "wr": "60%",
        "peak_dmg": "903k"
      }
    ],
    "top_augments": [
      {
        "name": "Level",
        "source": "Crystal Nova",
        "wr": "59%"
      },
      {
        "name": "Mana Damage",
        "source": "Chilling Cane",
        "wr": "55%"
      },
      {
        "name": "Damage",
        "source": "Freezing Field",
        "wr": "52%"
      },
      {
        "name": "Level",
        "source": "Frostbite",
        "wr": "52%"
      }
    ],
    "top_items": [
      {
        "id": "spell-prism",
        "wr": "64%",
        "pass_wr": "44%",
        "pin_delta": 0.0
      },
      {
        "id": "ancient-janggo",
        "wr": "52%",
        "pass_wr": "38%",
        "pin_delta": 0.0
      },
      {
        "id": "veil-of-discord",
        "wr": "54%",
        "pass_wr": "40%",
        "pin_delta": 10.6
      },
      {
        "id": "timeless-relic",
        "wr": "62%",
        "pass_wr": "51%",
        "pin_delta": 0.0
      },
      {
        "id": "sange",
        "wr": "52%",
        "pass_wr": "42%",
        "pin_delta": 0.0
      },
      {
        "id": "wand-of-the-brine",
        "wr": "60%",
        "pass_wr": "50%",
        "pin_delta": 0.0
      }
    ],
    "best_allies": [
      {
        "hero_id": "largo",
        "delta": 20.5
      },
      {
        "hero_id": "venomancer",
        "delta": 9.4
      },
      {
        "hero_id": "muerta",
        "delta": 5.2
      }
    ],
    "worst_allies": [
      {
        "hero_id": "lina",
        "delta": -4.3
      },
      {
        "hero_id": "kunkka",
        "delta": -3.7
      },
      {
        "hero_id": "troll_warlord",
        "delta": -3.6
      }
    ],
    "npc_take": [
      "Fortuna 赌100-1000金 +24.8",
      "Ditto 复制 +8.2",
      "Keeno 选金币 +8.1",
      "Doozy 强化增幅 +5.7",
      "Tubby 缩小 +5.2",
      "Pogo 强化升级器 +4.8"
    ],
    "npc_skip": [
      "Fortuna 稳拿300金 -18.5",
      "Asmodeal 卖命换折扣 -12.0",
      "Asmodeal 卖命换坚毅 -9.3",
      "Keeno 冷却 -9.2",
      "Recycleseus 拆装备 -6.9"
    ]
  },
  "dark_seer": {
    "win_rate": "47%",
    "top_souvenirs": [
      {
        "id": "item_dark_carnival_relic_pocket_mirror",
        "wr": "63%",
        "delta": 14.2,
        "chase": "Normal Punch"
      },
      {
        "id": "item_dark_carnival_relic_healing_ward",
        "wr": "60%",
        "delta": 11.7,
        "chase": "Vacuum"
      },
      {
        "id": "item_dark_carnival_relic_frostbite_skull",
        "wr": "59%",
        "delta": 10.6,
        "chase": "Aggrandize"
      },
      {
        "id": "item_dark_carnival_relic_deploy_turrets",
        "wr": "55%",
        "delta": 6.5,
        "chase": "Any"
      },
      {
        "id": "item_dark_carnival_relic_nishai_totem",
        "wr": "53%",
        "delta": 4.9,
        "chase": "Normal Punch"
      }
    ],
    "top_pairs": [
      {
        "s1": "item_dark_carnival_relic_pocket_mirror",
        "s2": "item_dark_carnival_relic_trample_hooves",
        "wr": "78%",
        "peak_dmg": "1.5M"
      },
      {
        "s1": "item_dark_carnival_relic_damathryx_belt",
        "s2": "item_dark_carnival_relic_pocket_mirror",
        "wr": "74%",
        "peak_dmg": "1.8M"
      },
      {
        "s1": "item_dark_carnival_relic_deploy_turrets",
        "s2": "item_dark_carnival_relic_pocket_mirror",
        "wr": "72%",
        "peak_dmg": "1.8M"
      }
    ],
    "top_augments": [
      {
        "name": "Level",
        "source": "Wall Of Replica",
        "wr": "69%"
      },
      {
        "name": "Duration",
        "source": "Pocket Mirror",
        "wr": "67%"
      },
      {
        "name": "Max Damage",
        "source": "Normal Punch",
        "wr": "63%"
      },
      {
        "name": "Max Stun Knockback Distance",
        "source": "Normal Punch",
        "wr": "63%"
      }
    ],
    "top_items": [
      {
        "id": "euls-scepter",
        "wr": "63%",
        "pass_wr": "50%",
        "pin_delta": 0.0
      },
      {
        "id": "ancient-janggo",
        "wr": "56%",
        "pass_wr": "45%",
        "pin_delta": 0.0
      },
      {
        "id": "shivas-guard",
        "wr": "57%",
        "pass_wr": "46%",
        "pin_delta": 5.9
      },
      {
        "id": "wand-of-the-brine",
        "wr": "65%",
        "pass_wr": "57%",
        "pin_delta": 0.0
      },
      {
        "id": "wind-waker",
        "wr": "65%",
        "pass_wr": "56%",
        "pin_delta": 0.0
      },
      {
        "id": "sange",
        "wr": "56%",
        "pass_wr": "48%",
        "pin_delta": 0.0
      }
    ],
    "best_allies": [
      {
        "hero_id": "largo",
        "delta": 9.9
      },
      {
        "hero_id": "muerta",
        "delta": 7.8
      },
      {
        "hero_id": "shredder",
        "delta": 2.7
      }
    ],
    "worst_allies": [
      {
        "hero_id": "crystal_maiden",
        "delta": -7.5
      },
      {
        "hero_id": "techies",
        "delta": -5.7
      },
      {
        "hero_id": "axe",
        "delta": -4.5
      }
    ],
    "npc_take": [
      "Fortuna 稳拿300金 +13.9",
      "Pogo 强化升级器 +9.8",
      "Eggmund 拿蛋 +7.4",
      "Ditto 复制 +6.4",
      "Keeno 选金币 +4.9",
      "Shifty 填满槽位 +4.5"
    ],
    "npc_skip": [
      "Pogo 随机强化 -8.9",
      "Splashy 30换 -6.3",
      "Zappy 选金币 -5.7",
      "Asmodeal 卖命换坚毅 -5.5",
      "Keeno 范围 -4.0"
    ]
  },
  "gyrocopter": {
    "win_rate": "48%",
    "top_souvenirs": [
      {
        "id": "item_dark_carnival_relic_gummy_vitamin",
        "wr": "56%",
        "delta": 6.2,
        "chase": "Call Down"
      },
      {
        "id": "item_dark_carnival_relic_jaw_of_the_vile",
        "wr": "56%",
        "delta": 6.2,
        "chase": "Side Gunner"
      },
      {
        "id": "item_dark_carnival_relic_curiosity",
        "wr": "54%",
        "delta": 5.1,
        "chase": "Call Down"
      },
      {
        "id": "item_dark_carnival_relic_napalm_array",
        "wr": "54%",
        "delta": 4.8,
        "chase": "Side Gunner"
      },
      {
        "id": "item_dark_carnival_relic_kazurai_katana",
        "wr": "54%",
        "delta": 4.4,
        "chase": "Side Gunner"
      }
    ],
    "top_pairs": [
      {
        "s1": "item_dark_carnival_relic_goblins_greed",
        "s2": "item_dark_carnival_relic_jaw_of_the_vile",
        "wr": "80%",
        "peak_dmg": "1.2M"
      },
      {
        "s1": "item_dark_carnival_relic_mark",
        "s2": "item_dark_carnival_relic_moon_glaive",
        "wr": "75%",
        "peak_dmg": "1.6M"
      },
      {
        "s1": "item_dark_carnival_relic_eldwurms_heart",
        "s2": "item_dark_carnival_relic_strygwyrs_tooth",
        "wr": "74%",
        "peak_dmg": "1.7M"
      }
    ],
    "top_augments": [
      {
        "name": "Num Sidegunners",
        "source": "Side Gunner",
        "wr": "83%"
      },
      {
        "name": "Count",
        "source": "Wingmans Badge",
        "wr": "74%"
      },
      {
        "name": "Damage",
        "source": "Napalm Array",
        "wr": "73%"
      },
      {
        "name": "Sidegunner Fire Rate",
        "source": "Side Gunner",
        "wr": "72%"
      }
    ],
    "top_items": [
      {
        "id": "daedalus",
        "wr": "64%",
        "pass_wr": "35%",
        "pin_delta": 0.0
      },
      {
        "id": "mjollnir",
        "wr": "58%",
        "pass_wr": "42%",
        "pin_delta": 0.0
      },
      {
        "id": "dragon-lance",
        "wr": "59%",
        "pass_wr": "43%",
        "pin_delta": 4.9
      },
      {
        "id": "ultimate-scepter",
        "wr": "70%",
        "pass_wr": "55%",
        "pin_delta": 12.0
      },
      {
        "id": "crystalys",
        "wr": "59%",
        "pass_wr": "44%",
        "pin_delta": 6.4
      },
      {
        "id": "butterfly",
        "wr": "70%",
        "pass_wr": "58%",
        "pin_delta": 0.0
      }
    ],
    "best_allies": [
      {
        "hero_id": "largo",
        "delta": 16.5
      },
      {
        "hero_id": "venomancer",
        "delta": 6.7
      },
      {
        "hero_id": "mirana",
        "delta": 5.6
      }
    ],
    "worst_allies": [
      {
        "hero_id": "crystal_maiden",
        "delta": -6.9
      },
      {
        "hero_id": "snapfire",
        "delta": -4.7
      },
      {
        "hero_id": "lina",
        "delta": -3.6
      }
    ],
    "npc_take": [
      "Rubick 阿哈利姆之书 +12.6",
      "Keeno 选金币 +9.6",
      "Fortuna 赌100-1000金 +9.6",
      "Crumpy 纪念品强化 +6.9",
      "Doozy 强化增幅 +5.7",
      "Pogo 强化升级器 +5.2"
    ],
    "npc_skip": [
      "Keeno 范围 -11.0",
      "Asmodeal 卖命换坚毅 -10.7",
      "Asmodeal 卖命换折扣 -8.9",
      "Recycleseus 拆装备 -4.7",
      "Keeno 冷却 -4.6"
    ]
  },
  "hoodwink": {
    "win_rate": "46%",
    "top_souvenirs": [
      {
        "id": "item_dark_carnival_relic_side_gunner",
        "wr": "64%",
        "delta": 14.9,
        "chase": "Any"
      },
      {
        "id": "item_dark_carnival_relic_seed_repeater",
        "wr": "56%",
        "delta": 7.1,
        "chase": "Scurry"
      },
      {
        "id": "item_dark_carnival_relic_frostbite_skull",
        "wr": "55%",
        "delta": 6.7,
        "chase": "Acorn Shot"
      },
      {
        "id": "item_dark_carnival_relic_conifer_caltrops",
        "wr": "55%",
        "delta": 6.4,
        "chase": "Decoy"
      },
      {
        "id": "item_dark_carnival_relic_arcane_bolt",
        "wr": "53%",
        "delta": 4.1,
        "chase": "Mistwoods Wayfarer"
      }
    ],
    "top_pairs": [
      {
        "s1": "item_dark_carnival_relic_blade_dance",
        "s2": "item_dark_carnival_relic_conifer_caltrops",
        "wr": "82%",
        "peak_dmg": "1.4M"
      },
      {
        "s1": "item_dark_carnival_relic_goblins_greed",
        "s2": "item_dark_carnival_relic_seed_repeater",
        "wr": "79%",
        "peak_dmg": "1.5M"
      },
      {
        "s1": "item_dark_carnival_relic_eldwurms_heart",
        "s2": "item_dark_carnival_relic_seed_repeater",
        "wr": "76%",
        "peak_dmg": "1.6M"
      }
    ],
    "top_augments": [
      {
        "name": "Distance",
        "source": "Conifer Caltrops",
        "wr": "74%"
      },
      {
        "name": "Level",
        "source": "Bushwhack",
        "wr": "67%"
      },
      {
        "name": "Chance",
        "source": "Seed Repeater",
        "wr": "67%"
      },
      {
        "name": "Level",
        "source": "Scurry",
        "wr": "65%"
      }
    ],
    "top_items": [
      {
        "id": "mjollnir",
        "wr": "59%",
        "pass_wr": "33%",
        "pin_delta": 0.0
      },
      {
        "id": "daedalus",
        "wr": "62%",
        "pass_wr": "39%",
        "pin_delta": 0.0
      },
      {
        "id": "dragon-lance",
        "wr": "60%",
        "pass_wr": "39%",
        "pin_delta": 8.1
      },
      {
        "id": "crystalys",
        "wr": "58%",
        "pass_wr": "40%",
        "pin_delta": 10.6
      },
      {
        "id": "hurricane-pike",
        "wr": "64%",
        "pass_wr": "49%",
        "pin_delta": 0.0
      },
      {
        "id": "maelstrom",
        "wr": "59%",
        "pass_wr": "43%",
        "pin_delta": 16.9
      }
    ],
    "best_allies": [
      {
        "hero_id": "largo",
        "delta": 15.1
      },
      {
        "hero_id": "void_spirit",
        "delta": 4.2
      },
      {
        "hero_id": "venomancer",
        "delta": 3.3
      }
    ],
    "worst_allies": [
      {
        "hero_id": "crystal_maiden",
        "delta": -9.1
      },
      {
        "hero_id": "techies",
        "delta": -4.7
      },
      {
        "hero_id": "kunkka",
        "delta": -2.6
      }
    ],
    "npc_take": [
      "Eggmund 拿蛋 +15.7",
      "Ditto 复制 +7.2",
      "Crumpy 纪念品强化 +7.0",
      "Splashy 选金币 +6.7",
      "Pogo 强化升级器 +5.2",
      "Doozy 强化增幅 +4.6"
    ],
    "npc_skip": [
      "Asmodeal 卖命换金 -10.8",
      "Splashy 10换 -7.5",
      "Asmodeal 卖命换坚毅 -7.0",
      "Keeno 范围 -5.5",
      "Zappy 技伤 -4.9"
    ]
  },
  "kez": {
    "win_rate": "43%",
    "top_souvenirs": [
      {
        "id": "item_dark_carnival_relic_old_pebble",
        "wr": "65%",
        "delta": 20.1,
        "chase": "Falcon Rush"
      },
      {
        "id": "item_dark_carnival_relic_blade_dance",
        "wr": "59%",
        "delta": 14.0,
        "chase": "Shodo Sai"
      },
      {
        "id": "item_dark_carnival_relic_clasureme_cloak",
        "wr": "53%",
        "delta": 7.5,
        "chase": "Falcon Rush"
      },
      {
        "id": "item_dark_carnival_relic_spectral_prowlers",
        "wr": "52%",
        "delta": 7.3,
        "chase": "Any"
      },
      {
        "id": "item_dark_carnival_relic_nishai_totem",
        "wr": "52%",
        "delta": 6.5,
        "chase": "Any"
      }
    ],
    "top_pairs": [
      {
        "s1": "item_dark_carnival_relic_blade_dance",
        "s2": "item_dark_carnival_relic_jaw_of_the_vile",
        "wr": "73%",
        "peak_dmg": "885k"
      },
      {
        "s1": "item_dark_carnival_relic_blade_dance",
        "s2": "item_dark_carnival_relic_resonant_uchigatana",
        "wr": "71%",
        "peak_dmg": "919k"
      },
      {
        "s1": "item_dark_carnival_relic_kraws_old_faithful",
        "s2": "item_dark_carnival_relic_resonant_uchigatana",
        "wr": "63%",
        "peak_dmg": "1.2M"
      }
    ],
    "top_augments": [
      {
        "name": "Cast Range Speed",
        "source": "Grappling Claw",
        "wr": "60%"
      },
      {
        "name": "Falcon Rush Level",
        "source": "Echo Slash",
        "wr": "60%"
      },
      {
        "name": "Ravens Veil Cooldown and Mana",
        "source": "Raptor Dance",
        "wr": "59%"
      },
      {
        "name": "Katana Echo Damage",
        "source": "Echo Slash",
        "wr": "59%"
      }
    ],
    "top_items": [
      {
        "id": "armlet",
        "wr": "67%",
        "pass_wr": "43%",
        "pin_delta": 0.0
      },
      {
        "id": "daedalus",
        "wr": "62%",
        "pass_wr": "42%",
        "pin_delta": 3.2
      },
      {
        "id": "sange",
        "wr": "66%",
        "pass_wr": "48%",
        "pin_delta": 0.0
      },
      {
        "id": "bfury",
        "wr": "58%",
        "pass_wr": "41%",
        "pin_delta": 0.0
      },
      {
        "id": "crystalys",
        "wr": "57%",
        "pass_wr": "41%",
        "pin_delta": -8.4
      },
      {
        "id": "watchers-gaze",
        "wr": "65%",
        "pass_wr": "55%",
        "pin_delta": -16.9
      }
    ],
    "best_allies": [
      {
        "hero_id": "legion_commander",
        "delta": 7.0
      },
      {
        "hero_id": "dark_seer",
        "delta": 5.6
      },
      {
        "hero_id": "hoodwink",
        "delta": 4.9
      }
    ],
    "worst_allies": [
      {
        "hero_id": "muerta",
        "delta": -7.1
      },
      {
        "hero_id": "axe",
        "delta": -6.9
      },
      {
        "hero_id": "sniper",
        "delta": -2.4
      }
    ],
    "npc_take": [
      "Shifty 填满槽位 +21.2",
      "Ditto 复制 +15.0",
      "Bashy 玻璃大炮 +14.7",
      "Doozy 强化增幅 +13.7",
      "Keeno 选金币 +12.8",
      "Recycleseus 拆装备 +12.6"
    ],
    "npc_skip": [
      "Bashy 选金币 -13.7",
      "Asmodeal 卖命换坚毅 -11.2",
      "Tubby 缩小 -7.9",
      "Keeno 冷却 -7.9",
      "Doozy +1充能 -4.9"
    ]
  },
  "kunkka": {
    "win_rate": "44%",
    "top_souvenirs": [
      {
        "id": "item_dark_carnival_relic_captains_wheel",
        "wr": "60%",
        "delta": 13.6,
        "chase": "Tidal Wave"
      },
      {
        "id": "item_dark_carnival_relic_curiosity",
        "wr": "54%",
        "delta": 7.1,
        "chase": "X Marks The Spot"
      },
      {
        "id": "item_dark_carnival_relic_bone_guard",
        "wr": "51%",
        "delta": 5.0,
        "chase": "Any"
      },
      {
        "id": "item_dark_carnival_relic_sea_legs",
        "wr": "50%",
        "delta": 3.9,
        "chase": "Tidal Wave"
      },
      {
        "id": "item_dark_carnival_relic_veil_of_avernus",
        "wr": "49%",
        "delta": 2.9,
        "chase": "Admirals Rum"
      }
    ],
    "top_pairs": [
      {
        "s1": "item_dark_carnival_relic_claddish_cutlass",
        "s2": "item_dark_carnival_relic_sea_legs",
        "wr": "73%",
        "peak_dmg": "1.0M"
      },
      {
        "s1": "item_dark_carnival_relic_caustic_finale",
        "s2": "item_dark_carnival_relic_nishai_totem",
        "wr": "72%",
        "peak_dmg": "1.7M"
      },
      {
        "s1": "item_dark_carnival_relic_captains_wheel",
        "s2": "item_dark_carnival_relic_strygwyrs_tooth",
        "wr": "70%",
        "peak_dmg": "1.6M"
      }
    ],
    "top_augments": [
      {
        "name": "Duration",
        "source": "Captains Wheel",
        "wr": "82%"
      },
      {
        "name": "Fleet Count",
        "source": "Ghostship",
        "wr": "74%"
      },
      {
        "name": "Level",
        "source": "Torrent",
        "wr": "68%"
      },
      {
        "name": "Cannon Ball Damage Pct",
        "source": "Ghostship",
        "wr": "66%"
      }
    ],
    "top_items": [
      {
        "id": "spell-prism",
        "wr": "81%",
        "pass_wr": "55%",
        "pin_delta": 0.0
      },
      {
        "id": "wind-waker",
        "wr": "73%",
        "pass_wr": "57%",
        "pin_delta": 0.0
      },
      {
        "id": "daedalus",
        "wr": "52%",
        "pass_wr": "38%",
        "pin_delta": -3.0
      },
      {
        "id": "penta-edged-sword",
        "wr": "68%",
        "pass_wr": "55%",
        "pin_delta": 0.0
      },
      {
        "id": "euls-scepter",
        "wr": "61%",
        "pass_wr": "48%",
        "pin_delta": 0.0
      },
      {
        "id": "octarine-core",
        "wr": "65%",
        "pass_wr": "52%",
        "pin_delta": -7.9
      }
    ],
    "best_allies": [
      {
        "hero_id": "largo",
        "delta": 22.1
      },
      {
        "hero_id": "venomancer",
        "delta": 10.7
      },
      {
        "hero_id": "mirana",
        "delta": 10.4
      }
    ],
    "worst_allies": [
      {
        "hero_id": "crystal_maiden",
        "delta": -8.3
      },
      {
        "hero_id": "techies",
        "delta": -5.4
      },
      {
        "hero_id": "snapfire",
        "delta": -3.4
      }
    ],
    "npc_take": [
      "Fortuna 赌100-1000金 +12.3",
      "Doozy 强化增幅 +10.4",
      "Eggmund 拿蛋 +8.8",
      "Pogo 强化升级器 +8.7",
      "Ditto 复制 +7.2",
      "Splashy 选金币 +6.1"
    ],
    "npc_skip": [
      "Asmodeal 卖命换坚毅 -14.8",
      "Asmodeal 卖命换金 -13.0",
      "Splashy 10换 -10.8",
      "Fortuna 稳拿300金 -9.0",
      "Pogo 随机强化 -7.1"
    ]
  },
  "largo": {
    "win_rate": "61%",
    "top_souvenirs": [
      {
        "id": "item_dark_carnival_relic_wisp_spirits",
        "wr": "78%",
        "delta": 16.6,
        "chase": "Song Double Time"
      },
      {
        "id": "item_dark_carnival_relic_curiosity",
        "wr": "75%",
        "delta": 13.4,
        "chase": "Frogstomp"
      },
      {
        "id": "item_dark_carnival_relic_veil_of_avernus",
        "wr": "74%",
        "delta": 12.6,
        "chase": "Song Double Time"
      },
      {
        "id": "item_dark_carnival_relic_old_pebble",
        "wr": "74%",
        "delta": 12.1,
        "chase": "Song Good Vibrations"
      },
      {
        "id": "item_dark_carnival_relic_shadow_wave",
        "wr": "74%",
        "delta": 12.0,
        "chase": "Song Fight Song"
      }
    ],
    "top_pairs": [
      {
        "s1": "item_dark_carnival_relic_purification",
        "s2": "item_dark_carnival_relic_stomping_metronome",
        "wr": "79%",
        "peak_dmg": "1.0M"
      },
      {
        "s1": "item_dark_carnival_relic_shadow_wave",
        "s2": "item_dark_carnival_relic_stomping_metronome",
        "wr": "74%",
        "peak_dmg": "1.0M"
      },
      {
        "s1": "item_dark_carnival_relic_stomping_metronome",
        "s2": "item_dark_carnival_relic_swan_song_score",
        "wr": "74%",
        "peak_dmg": "1.2M"
      }
    ],
    "top_augments": [
      {
        "name": "Level",
        "source": "Croak Of Genius",
        "wr": "82%"
      },
      {
        "name": "Frogstomp Damage Pct",
        "source": "Stomping Metronome",
        "wr": "80%"
      },
      {
        "name": "Radius",
        "source": "Frogstomp",
        "wr": "73%"
      },
      {
        "name": "Cooldown and Mana",
        "source": "Frogstomp",
        "wr": "72%"
      }
    ],
    "top_items": [
      {
        "id": "sange",
        "wr": "73%",
        "pass_wr": "54%",
        "pin_delta": -8.8
      },
      {
        "id": "kaya",
        "wr": "71%",
        "pass_wr": "53%",
        "pin_delta": -7.9
      },
      {
        "id": "mekansm",
        "wr": "72%",
        "pass_wr": "56%",
        "pin_delta": -6.2
      },
      {
        "id": "shivas-guard",
        "wr": "74%",
        "pass_wr": "63%",
        "pin_delta": 0.0
      },
      {
        "id": "arcane-boots",
        "wr": "66%",
        "pass_wr": "57%",
        "pin_delta": -1.5
      },
      {
        "id": "wand-of-the-brine",
        "wr": "76%",
        "pass_wr": "68%",
        "pin_delta": 0.0
      }
    ],
    "best_allies": [
      {
        "hero_id": "kunkka",
        "delta": 7.2
      },
      {
        "hero_id": "shredder",
        "delta": 4.8
      },
      {
        "hero_id": "gyrocopter",
        "delta": 4.2
      }
    ],
    "worst_allies": [
      {
        "hero_id": "venomancer",
        "delta": -4.5
      },
      {
        "hero_id": "sniper",
        "delta": -4.0
      },
      {
        "hero_id": "troll_warlord",
        "delta": -3.5
      }
    ],
    "npc_take": [
      "Eggmund 拿蛋 +13.0",
      "Doozy 强化增幅 +12.5",
      "Shifty 填满槽位 +12.5",
      "Bashy 玻璃大炮 +11.7",
      "Splashy 选金币 +9.8",
      "Recycleseus 拆装备 +8.6"
    ],
    "npc_skip": [
      "Splashy 10换 -12.4",
      "Bashy 选金币 -11.7",
      "Zappy 魔抗 -11.1",
      "Pogo 随机强化 -4.5"
    ]
  },
  "legion_commander": {
    "win_rate": "50%",
    "top_souvenirs": [
      {
        "id": "item_dark_carnival_relic_stonehall_gauntlet",
        "wr": "56%",
        "delta": 10.2,
        "chase": "Overwhelming Odds"
      },
      {
        "id": "item_dark_carnival_relic_clasureme_cloak",
        "wr": "55%",
        "delta": 9.6,
        "chase": "Gladiators Unite"
      },
      {
        "id": "item_dark_carnival_relic_bronze_legion_emblem",
        "wr": "51%",
        "delta": 5.3,
        "chase": "Outfight Them"
      },
      {
        "id": "item_dark_carnival_relic_shadow_wave",
        "wr": "50%",
        "delta": 4.4,
        "chase": "Outfight Them"
      },
      {
        "id": "item_dark_carnival_relic_holy_persuasion",
        "wr": "49%",
        "delta": 3.5,
        "chase": "Outfight Them"
      }
    ],
    "top_pairs": [
      {
        "s1": "item_dark_carnival_relic_spectral_prowlers",
        "s2": "item_dark_carnival_relic_stonehall_gauntlet",
        "wr": "83%",
        "peak_dmg": "884k"
      },
      {
        "s1": "item_dark_carnival_relic_blade_dance",
        "s2": "item_dark_carnival_relic_counter_helix",
        "wr": "82%",
        "peak_dmg": "998k"
      },
      {
        "s1": "item_dark_carnival_relic_counter_helix",
        "s2": "item_dark_carnival_relic_kraken_shell",
        "wr": "77%",
        "peak_dmg": "888k"
      }
    ],
    "top_augments": [
      {
        "name": "Strikes",
        "source": "Bronze Legion Emblem",
        "wr": "74%"
      },
      {
        "name": "Chance",
        "source": "Stonehall Gauntlet",
        "wr": "74%"
      },
      {
        "name": "Level",
        "source": "Gladiators Unite",
        "wr": "73%"
      },
      {
        "name": "Radius",
        "source": "Press The Attack",
        "wr": "69%"
      }
    ],
    "top_items": [
      {
        "id": "assault-cuirass",
        "wr": "62%",
        "pass_wr": "41%",
        "pin_delta": -11.8
      },
      {
        "id": "slippers-of-the-abyss",
        "wr": "60%",
        "pass_wr": "38%",
        "pin_delta": 0.0
      },
      {
        "id": "penta-edged-sword",
        "wr": "76%",
        "pass_wr": "57%",
        "pin_delta": 0.0
      },
      {
        "id": "daedalus",
        "wr": "63%",
        "pass_wr": "44%",
        "pin_delta": -4.6
      },
      {
        "id": "armlet",
        "wr": "59%",
        "pass_wr": "41%",
        "pin_delta": -8.1
      },
      {
        "id": "bfury",
        "wr": "55%",
        "pass_wr": "40%",
        "pin_delta": 4.9
      }
    ],
    "best_allies": [
      {
        "hero_id": "venomancer",
        "delta": 5.9
      },
      {
        "hero_id": "shredder",
        "delta": 5.4
      },
      {
        "hero_id": "troll_warlord",
        "delta": 4.1
      }
    ],
    "worst_allies": [
      {
        "hero_id": "snapfire",
        "delta": -12.5
      },
      {
        "hero_id": "techies",
        "delta": -11.9
      },
      {
        "hero_id": "kez",
        "delta": -11.6
      }
    ],
    "npc_take": [
      "Fortuna 赌100-1000金 +12.8",
      "Zappy 魔抗 +8.4",
      "Bashy 选金币 +8.3",
      "Ditto 复制 +7.0",
      "Pogo 强化升级器 +6.9",
      "Doozy 强化增幅 +6.7"
    ],
    "npc_skip": [
      "Asmodeal 卖命换坚毅 -15.1",
      "Keeno 范围 -12.2",
      "Zappy 技伤 -8.7",
      "Fortuna 稳拿300金 -7.7",
      "Tubby 缩小 -7.5"
    ]
  },
  "lina": {
    "win_rate": "45%",
    "top_souvenirs": [
      {
        "id": "item_dark_carnival_relic_side_gunner",
        "wr": "55%",
        "delta": 9.5,
        "chase": "Fiery Soul"
      },
      {
        "id": "item_dark_carnival_relic_gorgons_gem",
        "wr": "55%",
        "delta": 8.9,
        "chase": "Any"
      },
      {
        "id": "item_dark_carnival_relic_splintered_bolt",
        "wr": "55%",
        "delta": 8.9,
        "chase": "Flame Cloak"
      },
      {
        "id": "item_dark_carnival_relic_arcane_bolt",
        "wr": "54%",
        "delta": 8.0,
        "chase": "Flame Cloak"
      },
      {
        "id": "item_dark_carnival_relic_strygwyrs_tooth",
        "wr": "54%",
        "delta": 7.8,
        "chase": "Laguna Blade"
      }
    ],
    "top_pairs": [
      {
        "s1": "item_dark_carnival_relic_frostbite_skull",
        "s2": "item_dark_carnival_relic_gorgons_gem",
        "wr": "79%",
        "peak_dmg": "977k"
      },
      {
        "s1": "item_dark_carnival_relic_arcane_bolt",
        "s2": "item_dark_carnival_relic_frostbite_skull",
        "wr": "76%",
        "peak_dmg": "998k"
      },
      {
        "s1": "item_dark_carnival_relic_arcane_bolt",
        "s2": "item_dark_carnival_relic_eldwurms_heart",
        "wr": "73%",
        "peak_dmg": "959k"
      }
    ],
    "top_augments": [
      {
        "name": "Damage",
        "source": "Splintered Bolt",
        "wr": "77%"
      },
      {
        "name": "Level",
        "source": "Laguna Blade",
        "wr": "71%"
      },
      {
        "name": "Mana Leech",
        "source": "Gorgons Gem",
        "wr": "70%"
      },
      {
        "name": "Fireballs",
        "source": "Brightest Core",
        "wr": "61%"
      }
    ],
    "top_items": [
      {
        "id": "parasma",
        "wr": "70%",
        "pass_wr": "42%",
        "pin_delta": -17.8
      },
      {
        "id": "hurricane-pike",
        "wr": "62%",
        "pass_wr": "37%",
        "pin_delta": -7.3
      },
      {
        "id": "slippers-of-the-abyss",
        "wr": "59%",
        "pass_wr": "34%",
        "pin_delta": 0.0
      },
      {
        "id": "mjollnir",
        "wr": "57%",
        "pass_wr": "34%",
        "pin_delta": -5.3
      },
      {
        "id": "daedalus",
        "wr": "62%",
        "pass_wr": "39%",
        "pin_delta": -5.0
      },
      {
        "id": "witch-blade",
        "wr": "60%",
        "pass_wr": "39%",
        "pin_delta": -12.4
      }
    ],
    "best_allies": [
      {
        "hero_id": "largo",
        "delta": 19.1
      },
      {
        "hero_id": "venomancer",
        "delta": 6.3
      },
      {
        "hero_id": "marci",
        "delta": 5.7
      }
    ],
    "worst_allies": [
      {
        "hero_id": "crystal_maiden",
        "delta": -8.5
      },
      {
        "hero_id": "techies",
        "delta": -7.6
      },
      {
        "hero_id": "snapfire",
        "delta": -6.6
      }
    ],
    "npc_take": [
      "Fortuna 赌100-1000金 +12.7",
      "Splashy 选金币 +11.6",
      "Eggmund 拿蛋 +10.6",
      "Bashy 玻璃大炮 +8.7",
      "Pogo 强化升级器 +8.1",
      "Keeno 选金币 +7.0"
    ],
    "npc_skip": [
      "Splashy 30换 -14.4",
      "Asmodeal 卖命换折扣 -12.7",
      "Keeno 范围 -11.7",
      "Asmodeal 卖命换坚毅 -8.8",
      "Fortuna 稳拿300金 -8.6"
    ]
  },
  "marci": {
    "win_rate": "46%",
    "top_souvenirs": [
      {
        "id": "item_dark_carnival_relic_spectral_prowlers",
        "wr": "82%",
        "delta": 33.9,
        "chase": "Bodyguard"
      },
      {
        "id": "item_dark_carnival_relic_veil_of_avernus",
        "wr": "70%",
        "delta": 21.5,
        "chase": "Unleash"
      },
      {
        "id": "item_dark_carnival_relic_kazurai_katana",
        "wr": "61%",
        "delta": 12.6,
        "chase": "Bodyguard"
      },
      {
        "id": "item_dark_carnival_relic_gummy_vitamin",
        "wr": "59%",
        "delta": 10.3,
        "chase": "Unleash"
      },
      {
        "id": "item_dark_carnival_relic_tempest_wraps",
        "wr": "56%",
        "delta": 8.0,
        "chase": "Unleash"
      }
    ],
    "top_pairs": [
      {
        "s1": "item_dark_carnival_relic_royal_escort_sash",
        "s2": "item_dark_carnival_relic_tempest_wraps",
        "wr": "78%",
        "peak_dmg": "1.0M"
      },
      {
        "s1": "item_dark_carnival_relic_springstep_boots",
        "s2": "item_dark_carnival_relic_tempest_wraps",
        "wr": "76%",
        "peak_dmg": "1.1M"
      },
      {
        "s1": "item_dark_carnival_relic_royal_escort_sash",
        "s2": "item_dark_carnival_relic_springstep_boots",
        "wr": "57%",
        "peak_dmg": "832k"
      }
    ],
    "top_augments": [
      {
        "name": "Cooldown and Mana",
        "source": "Companion Run",
        "wr": "62%"
      },
      {
        "name": "Bonus Damage",
        "source": "Bodyguard",
        "wr": "61%"
      },
      {
        "name": "Duration Charges Per Flurry",
        "source": "Unleash",
        "wr": "60%"
      },
      {
        "name": "Cooldown and Mana",
        "source": "Unleash",
        "wr": "60%"
      }
    ],
    "top_items": [
      {
        "id": "daedalus",
        "wr": "67%",
        "pass_wr": "37%",
        "pin_delta": 0.0
      },
      {
        "id": "armlet",
        "wr": "57%",
        "pass_wr": "44%",
        "pin_delta": 0.0
      },
      {
        "id": "mjollnir",
        "wr": "62%",
        "pass_wr": "50%",
        "pin_delta": 0.0
      },
      {
        "id": "crystalys",
        "wr": "60%",
        "pass_wr": "48%",
        "pin_delta": 4.3
      },
      {
        "id": "sange",
        "wr": "62%",
        "pass_wr": "50%",
        "pin_delta": 0.0
      },
      {
        "id": "aghanims-shard",
        "wr": "58%",
        "pass_wr": "50%",
        "pin_delta": 0.0
      }
    ],
    "best_allies": [
      {
        "hero_id": "legion_commander",
        "delta": 7.6
      },
      {
        "hero_id": "gyrocopter",
        "delta": 3.9
      },
      {
        "hero_id": "lina",
        "delta": 3.2
      }
    ],
    "worst_allies": [
      {
        "hero_id": "crystal_maiden",
        "delta": -7.9
      },
      {
        "hero_id": "kunkka",
        "delta": -4.8
      },
      {
        "hero_id": "axe",
        "delta": -4.6
      }
    ],
    "npc_take": [
      "Doozy 强化增幅 +12.1",
      "Bashy 玻璃大炮 +12.1",
      "Pogo 强化升级器 +11.1",
      "Shifty 填满槽位 +10.8",
      "Ditto 复制 +10.5",
      "Tubby 选金币 +9.2"
    ],
    "npc_skip": [
      "Asmodeal 卖命换金 -13.1",
      "Asmodeal 卖命换坚毅 -9.7",
      "Tubby 变大 -8.2",
      "Pogo 随机强化 -6.4",
      "Bashy 选金币 -6.1"
    ]
  },
  "mirana": {
    "win_rate": "50%",
    "top_souvenirs": [
      {
        "id": "item_dark_carnival_relic_lightning_hands",
        "wr": "68%",
        "delta": 14.5,
        "chase": "Leap"
      },
      {
        "id": "item_dark_carnival_relic_jaw_of_the_vile",
        "wr": "62%",
        "delta": 8.1,
        "chase": "Starfall"
      },
      {
        "id": "item_dark_carnival_relic_eldwurms_heart",
        "wr": "59%",
        "delta": 5.5,
        "chase": "Leap"
      },
      {
        "id": "item_dark_carnival_relic_fire_remnant",
        "wr": "59%",
        "delta": 5.0,
        "chase": "Starfall"
      },
      {
        "id": "item_dark_carnival_relic_moonstrider_saddle",
        "wr": "59%",
        "delta": 5.0,
        "chase": "Leap"
      }
    ],
    "top_pairs": [
      {
        "s1": "item_dark_carnival_relic_starcallers_sight",
        "s2": "item_dark_carnival_relic_sunburst_quiver",
        "wr": "60%",
        "peak_dmg": "1.6M"
      },
      {
        "s1": "item_dark_carnival_relic_moonstrider_saddle",
        "s2": "item_dark_carnival_relic_sunburst_quiver",
        "wr": "60%",
        "peak_dmg": "723k"
      }
    ],
    "top_augments": [
      {
        "name": "Level",
        "source": "Arrow",
        "wr": "73%"
      },
      {
        "name": "Max Attack Speed / Damage",
        "source": "Solar Flare",
        "wr": "67%"
      },
      {
        "name": "Radius",
        "source": "Starfall",
        "wr": "66%"
      },
      {
        "name": "Damage",
        "source": "Starfall",
        "wr": "65%"
      }
    ],
    "top_items": [
      {
        "id": "sange",
        "wr": "72%",
        "pass_wr": "57%",
        "pin_delta": 0.0
      },
      {
        "id": "yasha",
        "wr": "68%",
        "pass_wr": "56%",
        "pin_delta": 0.0
      },
      {
        "id": "crystalys",
        "wr": "68%",
        "pass_wr": "57%",
        "pin_delta": 3.2
      },
      {
        "id": "dragon-lance",
        "wr": "65%",
        "pass_wr": "55%",
        "pin_delta": -5.2
      },
      {
        "id": "wraith-band",
        "wr": "66%",
        "pass_wr": "56%",
        "pin_delta": 0.0
      },
      {
        "id": "octarine-core",
        "wr": "71%",
        "pass_wr": "62%",
        "pin_delta": 0.0
      }
    ],
    "best_allies": [
      {
        "hero_id": "legion_commander",
        "delta": 9.7
      },
      {
        "hero_id": "kunkka",
        "delta": 2.9
      },
      {
        "hero_id": "sniper",
        "delta": 2.9
      }
    ],
    "worst_allies": [
      {
        "hero_id": "lina",
        "delta": -2.7
      },
      {
        "hero_id": "axe",
        "delta": -0.1
      },
      {
        "hero_id": "gyrocopter",
        "delta": 1.1
      }
    ],
    "npc_take": [
      "Eggmund 拿蛋 +25.9",
      "Asmodeal 卖命换折扣 +14.5",
      "Ditto 复制 +14.4",
      "Zappy 技伤 +13.7",
      "Shifty 填满槽位 +13.2",
      "Crumpy 纪念品强化 +12.1"
    ],
    "npc_skip": [
      "Asmodeal 卖命换金 -21.3",
      "Zappy 选金币 -14.0",
      "Smitty 调强化 -12.8",
      "Tubby 变大 -11.6",
      "Asmodeal 卖命换坚毅 -10.5"
    ]
  },
  "muerta": {
    "win_rate": "51%",
    "top_souvenirs": [
      {
        "id": "item_dark_carnival_relic_supernova",
        "wr": "67%",
        "delta": 16.5,
        "chase": "Gunslinger"
      },
      {
        "id": "item_dark_carnival_relic_holy_persuasion",
        "wr": "62%",
        "delta": 11.8,
        "chase": "Supernatural"
      },
      {
        "id": "item_dark_carnival_relic_lightning_hands",
        "wr": "61%",
        "delta": 10.8,
        "chase": "Spectral Blast"
      },
      {
        "id": "item_dark_carnival_relic_frostbite_skull",
        "wr": "60%",
        "delta": 10.2,
        "chase": "Gunslinger"
      },
      {
        "id": "item_dark_carnival_relic_wild_raptors",
        "wr": "60%",
        "delta": 9.9,
        "chase": "Gunslinger"
      }
    ],
    "top_pairs": [
      {
        "s1": "item_dark_carnival_relic_gorgons_gem",
        "s2": "item_dark_carnival_relic_veilwalkers_shroud",
        "wr": "91%",
        "peak_dmg": "1.2M"
      },
      {
        "s1": "item_dark_carnival_relic_jaw_of_the_vile",
        "s2": "item_dark_carnival_relic_lightning_hands",
        "wr": "88%",
        "peak_dmg": "1.2M"
      },
      {
        "s1": "item_dark_carnival_relic_jaw_of_the_vile",
        "s2": "item_dark_carnival_relic_veilwalkers_shroud",
        "wr": "77%",
        "peak_dmg": "1.6M"
      }
    ],
    "top_augments": [
      {
        "name": "Level",
        "source": "Gunslinger",
        "wr": "72%"
      },
      {
        "name": "Extension",
        "source": "Veilwalkers Shroud",
        "wr": "72%"
      },
      {
        "name": "Ricochet Radius Expansion",
        "source": "Dead Shot",
        "wr": "68%"
      },
      {
        "name": "Cooldown and Mana",
        "source": "Pierce The Veil",
        "wr": "67%"
      }
    ],
    "top_items": [
      {
        "id": "daedalus",
        "wr": "71%",
        "pass_wr": "25%",
        "pin_delta": -7.4
      },
      {
        "id": "mjollnir",
        "wr": "67%",
        "pass_wr": "26%",
        "pin_delta": -5.5
      },
      {
        "id": "crystalys",
        "wr": "64%",
        "pass_wr": "29%",
        "pin_delta": -8.9
      },
      {
        "id": "dragon-lance",
        "wr": "62%",
        "pass_wr": "28%",
        "pin_delta": -11.3
      },
      {
        "id": "parasma",
        "wr": "82%",
        "pass_wr": "56%",
        "pin_delta": -5.5
      },
      {
        "id": "hurricane-pike",
        "wr": "61%",
        "pass_wr": "39%",
        "pin_delta": 0.0
      }
    ],
    "best_allies": [
      {
        "hero_id": "largo",
        "delta": 13.1
      },
      {
        "hero_id": "legion_commander",
        "delta": 7.7
      },
      {
        "hero_id": "dark_seer",
        "delta": 6.0
      }
    ],
    "worst_allies": [
      {
        "hero_id": "snapfire",
        "delta": -14.1
      },
      {
        "hero_id": "techies",
        "delta": -12.3
      },
      {
        "hero_id": "kez",
        "delta": -12.1
      }
    ],
    "npc_take": [
      "Splashy 选金币 +12.0",
      "Bashy 玻璃大炮 +11.2",
      "Pogo 强化升级器 +11.2",
      "Doozy 强化增幅 +10.9",
      "Ditto 复制 +9.3",
      "Recycleseus 拆装备 +8.0"
    ],
    "npc_skip": [
      "Keeno 范围 -21.0",
      "Splashy 10换 -18.7",
      "Bashy 选金币 -9.6",
      "Tubby 变大 -9.6",
      "Pogo 随机强化 -9.1"
    ]
  },
  "shredder": {
    "win_rate": "48%",
    "top_souvenirs": [
      {
        "id": "item_dark_carnival_relic_death_ward",
        "wr": "66%",
        "delta": 16.3,
        "chase": "Exposure Therapy"
      },
      {
        "id": "item_dark_carnival_relic_veil_of_avernus",
        "wr": "63%",
        "delta": 12.8,
        "chase": "Reactive Armor"
      },
      {
        "id": "item_dark_carnival_relic_bristleback",
        "wr": "60%",
        "delta": 10.3,
        "chase": "Whirling Death"
      },
      {
        "id": "item_dark_carnival_relic_clasureme_cloak",
        "wr": "60%",
        "delta": 9.5,
        "chase": "Flamethrower"
      },
      {
        "id": "item_dark_carnival_relic_stormcrafters_armor",
        "wr": "59%",
        "delta": 8.4,
        "chase": "Any"
      }
    ],
    "top_pairs": [
      {
        "s1": "item_dark_carnival_relic_shadow_wave",
        "s2": "item_dark_carnival_relic_warped_saw",
        "wr": "74%",
        "peak_dmg": "917k"
      },
      {
        "s1": "item_dark_carnival_relic_old_pebble",
        "s2": "item_dark_carnival_relic_veil_of_avernus",
        "wr": "71%",
        "peak_dmg": "795k"
      },
      {
        "s1": "item_dark_carnival_relic_bristleback",
        "s2": "item_dark_carnival_relic_death_ward",
        "wr": "70%",
        "peak_dmg": "1.2M"
      }
    ],
    "top_augments": [
      {
        "name": "Damage",
        "source": "Chakram",
        "wr": "62%"
      },
      {
        "name": "Level",
        "source": "Whirling Death",
        "wr": "61%"
      },
      {
        "name": "Level",
        "source": "Reactive Armor",
        "wr": "61%"
      },
      {
        "name": "Duration",
        "source": "Flamethrower",
        "wr": "60%"
      }
    ],
    "top_items": [
      {
        "id": "sange",
        "wr": "60%",
        "pass_wr": "42%",
        "pin_delta": -6.6
      },
      {
        "id": "kaya",
        "wr": "60%",
        "pass_wr": "43%",
        "pin_delta": -10.5
      },
      {
        "id": "shivas-guard",
        "wr": "60%",
        "pass_wr": "47%",
        "pin_delta": -3.2
      },
      {
        "id": "timeless-relic",
        "wr": "76%",
        "pass_wr": "64%",
        "pin_delta": 0.0
      },
      {
        "id": "arcane-boots",
        "wr": "54%",
        "pass_wr": "43%",
        "pin_delta": -5.9
      },
      {
        "id": "mekansm",
        "wr": "58%",
        "pass_wr": "48%",
        "pin_delta": 0.5
      }
    ],
    "best_allies": [
      {
        "hero_id": "largo",
        "delta": 16.2
      },
      {
        "hero_id": "venomancer",
        "delta": 8.2
      },
      {
        "hero_id": "mirana",
        "delta": 6.6
      }
    ],
    "worst_allies": [
      {
        "hero_id": "crystal_maiden",
        "delta": -6.8
      },
      {
        "hero_id": "kunkka",
        "delta": -6.7
      },
      {
        "hero_id": "kez",
        "delta": -5.9
      }
    ],
    "npc_take": [
      "Fortuna 赌100-1000金 +10.8",
      "Keeno 选金币 +10.6",
      "Bashy 选金币 +10.1",
      "Doozy 强化增幅 +5.6",
      "Zappy 技伤 +5.3",
      "Crumpy 纪念品强化 +4.6"
    ],
    "npc_skip": [
      "Asmodeal 卖命换坚毅 -16.5",
      "Keeno 冷却 -11.4",
      "Bashy 玻璃大炮 -8.8",
      "Fortuna 稳拿300金 -7.8",
      "Asmodeal 卖命换金 -7.0"
    ]
  },
  "snapfire": {
    "win_rate": "43%",
    "top_souvenirs": [
      {
        "id": "item_dark_carnival_relic_side_gunner",
        "wr": "58%",
        "delta": 15.2,
        "chase": "Lil Shredder"
      },
      {
        "id": "item_dark_carnival_relic_deploy_turrets",
        "wr": "53%",
        "delta": 10.4,
        "chase": "Firesnap Cookie"
      },
      {
        "id": "item_dark_carnival_relic_spread_shooter",
        "wr": "49%",
        "delta": 6.0,
        "chase": "Boomstick"
      },
      {
        "id": "item_dark_carnival_relic_trample_hooves",
        "wr": "48%",
        "delta": 4.7,
        "chase": "Mortimer Kisses"
      },
      {
        "id": "item_dark_carnival_relic_strygwyrs_tooth",
        "wr": "47%",
        "delta": 4.5,
        "chase": "Scatterblast"
      }
    ],
    "top_pairs": [
      {
        "s1": "item_dark_carnival_relic_dragon_shells",
        "s2": "item_dark_carnival_relic_sugarsnaps",
        "wr": "58%",
        "peak_dmg": "636k"
      },
      {
        "s1": "item_dark_carnival_relic_moon_glaive",
        "s2": "item_dark_carnival_relic_spread_shooter",
        "wr": "55%",
        "peak_dmg": "1.6M"
      },
      {
        "s1": "item_dark_carnival_relic_dragon_shells",
        "s2": "item_dark_carnival_relic_spread_shooter",
        "wr": "53%",
        "peak_dmg": "1.2M"
      }
    ],
    "top_augments": [
      {
        "name": "Level",
        "source": "Lil Shredder",
        "wr": "65%"
      },
      {
        "name": "Extra Targets",
        "source": "Spread Shooter",
        "wr": "60%"
      },
      {
        "name": "Projectile Count",
        "source": "Mortimer Kisses",
        "wr": "59%"
      },
      {
        "name": "Cooldown and Mana",
        "source": "Lil Shredder",
        "wr": "59%"
      }
    ],
    "top_items": [
      {
        "id": "daedalus",
        "wr": "60%",
        "pass_wr": "26%",
        "pin_delta": 0.0
      },
      {
        "id": "mjollnir",
        "wr": "55%",
        "pass_wr": "34%",
        "pin_delta": 0.0
      },
      {
        "id": "crystalys",
        "wr": "55%",
        "pass_wr": "40%",
        "pin_delta": -6.1
      },
      {
        "id": "sange",
        "wr": "59%",
        "pass_wr": "45%",
        "pin_delta": 0.0
      },
      {
        "id": "watchers-gaze",
        "wr": "70%",
        "pass_wr": "58%",
        "pin_delta": -10.2
      },
      {
        "id": "dragon-lance",
        "wr": "52%",
        "pass_wr": "42%",
        "pin_delta": 3.1
      }
    ],
    "best_allies": [
      {
        "hero_id": "shredder",
        "delta": 8.3
      },
      {
        "hero_id": "hoodwink",
        "delta": 7.9
      },
      {
        "hero_id": "dark_seer",
        "delta": 6.2
      }
    ],
    "worst_allies": [
      {
        "hero_id": "muerta",
        "delta": -6.8
      },
      {
        "hero_id": "axe",
        "delta": -5.2
      },
      {
        "hero_id": "lina",
        "delta": -3.6
      }
    ],
    "npc_take": [
      "Eggmund 拿蛋 +23.1",
      "Ditto 复制 +19.7",
      "Zappy 魔抗 +13.2",
      "Bashy 玻璃大炮 +11.7",
      "Doozy 强化增幅 +11.6",
      "Crumpy 纪念品强化 +8.6"
    ],
    "npc_skip": [
      "Asmodeal 卖命换坚毅 -9.3",
      "Bashy 选金币 -9.3",
      "Pogo 随机强化 -8.2",
      "Zappy 技伤 -6.4",
      "Splashy 30换 -5.6"
    ]
  },
  "sniper": {
    "win_rate": "50%",
    "top_souvenirs": [
      {
        "id": "item_dark_carnival_relic_tailwind",
        "wr": "64%",
        "delta": 14.3,
        "chase": "Concussive Grenade"
      },
      {
        "id": "item_dark_carnival_relic_clasureme_cloak",
        "wr": "60%",
        "delta": 10.5,
        "chase": "Keen Scope"
      },
      {
        "id": "item_dark_carnival_relic_gatling_core",
        "wr": "58%",
        "delta": 8.4,
        "chase": "Concussive Grenade"
      },
      {
        "id": "item_dark_carnival_relic_training_scope",
        "wr": "57%",
        "delta": 7.5,
        "chase": "Concussive Grenade"
      },
      {
        "id": "item_dark_carnival_relic_jaw_of_the_vile",
        "wr": "55%",
        "delta": 5.5,
        "chase": "Concussive Grenade"
      }
    ],
    "top_pairs": [
      {
        "s1": "item_dark_carnival_relic_gatling_core",
        "s2": "item_dark_carnival_relic_side_gunner",
        "wr": "78%",
        "peak_dmg": "1.4M"
      },
      {
        "s1": "item_dark_carnival_relic_healing_hammer",
        "s2": "item_dark_carnival_relic_training_scope",
        "wr": "76%",
        "peak_dmg": "1.3M"
      },
      {
        "s1": "item_dark_carnival_relic_gatling_core",
        "s2": "item_dark_carnival_relic_jaw_of_the_vile",
        "wr": "74%",
        "peak_dmg": "1.8M"
      }
    ],
    "top_augments": [
      {
        "name": "Captain Agility Gain",
        "source": "Training Scope",
        "wr": "81%"
      },
      {
        "name": "Level",
        "source": "Assassinate",
        "wr": "68%"
      },
      {
        "name": "Level",
        "source": "Take Aim",
        "wr": "64%"
      },
      {
        "name": "Radius Slow Duration",
        "source": "Concussive Grenade",
        "wr": "61%"
      }
    ],
    "top_items": [
      {
        "id": "hurricane-pike",
        "wr": "64%",
        "pass_wr": "26%",
        "pin_delta": 0.0
      },
      {
        "id": "slippers-of-the-abyss",
        "wr": "70%",
        "pass_wr": "44%",
        "pin_delta": 0.0
      },
      {
        "id": "daedalus",
        "wr": "67%",
        "pass_wr": "41%",
        "pin_delta": 0.0
      },
      {
        "id": "mjollnir",
        "wr": "59%",
        "pass_wr": "38%",
        "pin_delta": 0.0
      },
      {
        "id": "dragon-lance",
        "wr": "58%",
        "pass_wr": "37%",
        "pin_delta": 10.8
      },
      {
        "id": "crystalys",
        "wr": "61%",
        "pass_wr": "43%",
        "pin_delta": 0.8
      }
    ],
    "best_allies": [
      {
        "hero_id": "largo",
        "delta": 8.1
      },
      {
        "hero_id": "mirana",
        "delta": 7.2
      },
      {
        "hero_id": "legion_commander",
        "delta": 6.9
      }
    ],
    "worst_allies": [
      {
        "hero_id": "techies",
        "delta": -7.4
      },
      {
        "hero_id": "kez",
        "delta": -6.7
      },
      {
        "hero_id": "snapfire",
        "delta": -6.6
      }
    ],
    "npc_take": [
      "Pogo 强化升级器 +13.3",
      "Doozy 强化增幅 +10.9",
      "Eggmund 拿蛋 +10.6",
      "Ditto 复制 +9.3",
      "Eggmund 搏一搏 +8.8",
      "Keeno 选金币 +7.0"
    ],
    "npc_skip": [
      "Pogo 随机强化 -12.2",
      "Keeno 范围 -10.3",
      "Tubby 变大 -10.1",
      "Zappy 技伤 -9.7",
      "Asmodeal 卖命换金 -7.4"
    ]
  },
  "techies": {
    "win_rate": "42%",
    "top_souvenirs": [
      {
        "id": "item_dark_carnival_relic_froglings",
        "wr": "69%",
        "delta": 26.2,
        "chase": "Land Mines"
      },
      {
        "id": "item_dark_carnival_relic_curiosity",
        "wr": "65%",
        "delta": 22.1,
        "chase": "Sticky Bomb"
      },
      {
        "id": "item_dark_carnival_relic_wisp_spirits",
        "wr": "62%",
        "delta": 19.3,
        "chase": "Reactive Tazer"
      },
      {
        "id": "item_dark_carnival_relic_spare_coil",
        "wr": "49%",
        "delta": 6.5,
        "chase": "Reactive Tazer"
      },
      {
        "id": "item_dark_carnival_relic_death_ward",
        "wr": "49%",
        "delta": 6.0,
        "chase": "Sticky Bomb"
      }
    ],
    "top_pairs": [
      {
        "s1": "item_dark_carnival_relic_bombastic_ordnance",
        "s2": "item_dark_carnival_relic_death_ward",
        "wr": "60%",
        "peak_dmg": "781k"
      },
      {
        "s1": "item_dark_carnival_relic_bombastic_ordnance",
        "s2": "item_dark_carnival_relic_cluster_charge",
        "wr": "47%",
        "peak_dmg": "738k"
      },
      {
        "s1": "item_dark_carnival_relic_bombastic_ordnance",
        "s2": "item_dark_carnival_relic_medic_spring",
        "wr": "45%",
        "peak_dmg": "717k"
      }
    ],
    "top_augments": [
      {
        "name": "Eldritch Spell Amplification",
        "source": "Any",
        "wr": "59%"
      },
      {
        "name": "Charges & Mana Cost",
        "source": "Land Mines",
        "wr": "59%"
      },
      {
        "name": "Damage",
        "source": "Land Mines",
        "wr": "55%"
      },
      {
        "name": "Duration",
        "source": "Reactive Tazer",
        "wr": "55%"
      }
    ],
    "top_items": [
      {
        "id": "ancient-janggo",
        "wr": "58%",
        "pass_wr": "40%",
        "pin_delta": 0.0
      },
      {
        "id": "yasha",
        "wr": "59%",
        "pass_wr": "42%",
        "pin_delta": 0.0
      },
      {
        "id": "mekansm",
        "wr": "56%",
        "pass_wr": "39%",
        "pin_delta": 0.0
      },
      {
        "id": "veil-of-discord",
        "wr": "58%",
        "pass_wr": "42%",
        "pin_delta": 0.0
      },
      {
        "id": "aether-lens",
        "wr": "53%",
        "pass_wr": "38%",
        "pin_delta": 4.3
      },
      {
        "id": "sange",
        "wr": "57%",
        "pass_wr": "44%",
        "pin_delta": 0.0
      }
    ],
    "best_allies": [
      {
        "hero_id": "legion_commander",
        "delta": 6.3
      },
      {
        "hero_id": "gyrocopter",
        "delta": 5.8
      },
      {
        "hero_id": "shredder",
        "delta": 3.0
      }
    ],
    "worst_allies": [
      {
        "hero_id": "muerta",
        "delta": -4.8
      },
      {
        "hero_id": "lina",
        "delta": -4.4
      },
      {
        "hero_id": "kunkka",
        "delta": -1.6
      }
    ],
    "npc_take": [
      "Splashy 选金币 +17.8",
      "Eggmund 拿蛋 +15.3",
      "Shifty 填满槽位 +14.7",
      "Pogo 强化升级器 +14.4",
      "Bashy 玻璃大炮 +10.4",
      "Keeno 冷却 +10.4"
    ],
    "npc_skip": [
      "Pogo 随机强化 -15.0",
      "Splashy 30换 -14.0",
      "Splashy 10换 -13.4",
      "Tubby 缩小 -11.0",
      "Bashy 选金币 -10.1"
    ]
  },
  "troll_warlord": {
    "win_rate": "48%",
    "top_souvenirs": [
      {
        "id": "item_dark_carnival_relic_strygwyrs_tooth",
        "wr": "67%",
        "delta": 18.8,
        "chase": "Fervor"
      },
      {
        "id": "item_dark_carnival_relic_kraken_shell",
        "wr": "64%",
        "delta": 16.1,
        "chase": "Fervor"
      },
      {
        "id": "item_dark_carnival_relic_clasureme_cloak",
        "wr": "63%",
        "delta": 15.3,
        "chase": "Battle Trance"
      },
      {
        "id": "item_dark_carnival_relic_bristleback",
        "wr": "62%",
        "delta": 14.2,
        "chase": "Fervor"
      },
      {
        "id": "item_dark_carnival_relic_spectral_prowlers",
        "wr": "58%",
        "delta": 10.2,
        "chase": "Switch Stance"
      }
    ],
    "top_pairs": [
      {
        "s1": "item_dark_carnival_relic_berserkers_blood",
        "s2": "item_dark_carnival_relic_rage_band",
        "wr": "77%",
        "peak_dmg": "952k"
      },
      {
        "s1": "item_dark_carnival_relic_blade_dance",
        "s2": "item_dark_carnival_relic_rage_band",
        "wr": "73%",
        "peak_dmg": "1.1M"
      },
      {
        "s1": "item_dark_carnival_relic_jaw_of_the_vile",
        "s2": "item_dark_carnival_relic_rage_band",
        "wr": "67%",
        "peak_dmg": "929k"
      }
    ],
    "top_augments": [
      {
        "name": "Max Stacks",
        "source": "Fervor",
        "wr": "70%"
      },
      {
        "name": "Level",
        "source": "Fervor",
        "wr": "63%"
      },
      {
        "name": "Armor Per Interval",
        "source": "Switch Stance",
        "wr": "60%"
      },
      {
        "name": "Level",
        "source": "Berserkers Rage",
        "wr": "60%"
      }
    ],
    "top_items": [
      {
        "id": "daedalus",
        "wr": "69%",
        "pass_wr": "38%",
        "pin_delta": 0.0
      },
      {
        "id": "crystalys",
        "wr": "62%",
        "pass_wr": "42%",
        "pin_delta": 8.5
      },
      {
        "id": "dragon-lance",
        "wr": "68%",
        "pass_wr": "51%",
        "pin_delta": 0.0
      },
      {
        "id": "mjollnir",
        "wr": "60%",
        "pass_wr": "45%",
        "pin_delta": 0.0
      },
      {
        "id": "sange",
        "wr": "64%",
        "pass_wr": "49%",
        "pin_delta": 0.0
      },
      {
        "id": "armlet",
        "wr": "61%",
        "pass_wr": "47%",
        "pin_delta": 0.0
      }
    ],
    "best_allies": [
      {
        "hero_id": "largo",
        "delta": 10.1
      },
      {
        "hero_id": "legion_commander",
        "delta": 10.0
      },
      {
        "hero_id": "gyrocopter",
        "delta": 3.9
      }
    ],
    "worst_allies": [
      {
        "hero_id": "crystal_maiden",
        "delta": -9.7
      },
      {
        "hero_id": "muerta",
        "delta": -3.9
      },
      {
        "hero_id": "sniper",
        "delta": -2.4
      }
    ],
    "npc_take": [
      "Fortuna 赌100-1000金 +12.6",
      "Asmodeal 卖命换折扣 +12.2",
      "Pogo 强化升级器 +10.6",
      "Zappy 魔抗 +8.1",
      "Keeno 选金币 +7.9",
      "Bashy 玻璃大炮 +7.0"
    ],
    "npc_skip": [
      "Keeno 范围 -15.3",
      "Smitty 调强化 -12.3",
      "Tubby 缩小 -9.5",
      "Pogo 随机强化 -9.0",
      "Asmodeal 卖命换坚毅 -8.0"
    ]
  },
  "venomancer": {
    "win_rate": "52%",
    "top_souvenirs": [
      {
        "id": "item_dark_carnival_relic_supernova",
        "wr": "81%",
        "delta": 28.8,
        "chase": "Noxious Plague"
      },
      {
        "id": "item_dark_carnival_relic_purification",
        "wr": "74%",
        "delta": 21.5,
        "chase": "Snakekiss"
      },
      {
        "id": "item_dark_carnival_relic_deploy_turrets",
        "wr": "68%",
        "delta": 16.0,
        "chase": "Noxious Plague"
      },
      {
        "id": "item_dark_carnival_relic_lightning_hands",
        "wr": "68%",
        "delta": 15.6,
        "chase": "Snakekiss"
      },
      {
        "id": "item_dark_carnival_relic_froglings",
        "wr": "67%",
        "delta": 14.2,
        "chase": "Snakekiss"
      }
    ],
    "top_pairs": [
      {
        "s1": "item_dark_carnival_relic_caustic_finale",
        "s2": "item_dark_carnival_relic_spiteblood_gland",
        "wr": "77%",
        "peak_dmg": "1.5M"
      },
      {
        "s1": "item_dark_carnival_relic_miasma_fang",
        "s2": "item_dark_carnival_relic_serpent_locket",
        "wr": "73%",
        "peak_dmg": "1.1M"
      },
      {
        "s1": "item_dark_carnival_relic_fatal_bonds",
        "s2": "item_dark_carnival_relic_nesting_urn",
        "wr": "64%",
        "peak_dmg": "1.2M"
      }
    ],
    "top_augments": [
      {
        "name": "Level",
        "source": "Venomous Gale",
        "wr": "69%"
      },
      {
        "name": "Level",
        "source": "Snakekiss",
        "wr": "68%"
      },
      {
        "name": "Level",
        "source": "Plague Ward",
        "wr": "68%"
      },
      {
        "name": "Impact Damage",
        "source": "Noxious Plague",
        "wr": "65%"
      }
    ],
    "top_items": [
      {
        "id": "parasma",
        "wr": "70%",
        "pass_wr": "46%",
        "pin_delta": 0.0
      },
      {
        "id": "ancient-janggo",
        "wr": "68%",
        "pass_wr": "48%",
        "pin_delta": 0.0
      },
      {
        "id": "euls-scepter",
        "wr": "66%",
        "pass_wr": "56%",
        "pin_delta": 0.0
      },
      {
        "id": "force-staff",
        "wr": "63%",
        "pass_wr": "54%",
        "pin_delta": 0.0
      },
      {
        "id": "wind-waker",
        "wr": "73%",
        "pass_wr": "63%",
        "pin_delta": 0.0
      },
      {
        "id": "ultimate-scepter",
        "wr": "69%",
        "pass_wr": "60%",
        "pin_delta": -1.8
      }
    ],
    "best_allies": [
      {
        "hero_id": "legion_commander",
        "delta": 9.2
      },
      {
        "hero_id": "shredder",
        "delta": 5.8
      },
      {
        "hero_id": "kunkka",
        "delta": 4.7
      }
    ],
    "worst_allies": [
      {
        "hero_id": "muerta",
        "delta": -4.6
      },
      {
        "hero_id": "dark_seer",
        "delta": -4.6
      },
      {
        "hero_id": "troll_warlord",
        "delta": -3.8
      }
    ],
    "npc_take": [
      "Splashy 选金币 +13.5",
      "Pogo 强化升级器 +12.8",
      "Smitty 调强化 +12.3",
      "Shifty 填满槽位 +11.5",
      "Tubby 缩小 +11.5",
      "Asmodeal 卖命换折扣 +10.9"
    ],
    "npc_skip": [
      "Asmodeal 卖命换坚毅 -14.0",
      "Splashy 30换 -13.0",
      "Pogo 随机强化 -10.8",
      "Tubby 变大 -9.9",
      "Zappy 魔抗 -6.1"
    ]
  },
  "void_spirit": {
    "win_rate": "42%",
    "top_souvenirs": [
      {
        "id": "item_dark_carnival_relic_trample_hooves",
        "wr": "65%",
        "delta": 16.9,
        "chase": "Any"
      },
      {
        "id": "item_dark_carnival_relic_stormcrafters_armor",
        "wr": "60%",
        "delta": 11.5,
        "chase": "Astral Step"
      },
      {
        "id": "item_dark_carnival_relic_supernova",
        "wr": "59%",
        "delta": 10.3,
        "chase": "Aether Remnant"
      },
      {
        "id": "item_dark_carnival_relic_nishai_totem",
        "wr": "57%",
        "delta": 8.6,
        "chase": "Resonant Pulse"
      },
      {
        "id": "item_dark_carnival_relic_lightning_hands",
        "wr": "56%",
        "delta": 7.5,
        "chase": "Dissimilate"
      }
    ],
    "top_pairs": [
      {
        "s1": "item_dark_carnival_relic_aether_echoes",
        "s2": "item_dark_carnival_relic_dimensional_blade",
        "wr": "71%",
        "peak_dmg": "1.2M"
      },
      {
        "s1": "item_dark_carnival_relic_dimensional_blade",
        "s2": "item_dark_carnival_relic_reverberating_gloves",
        "wr": "56%",
        "peak_dmg": "1.1M"
      },
      {
        "s1": "item_dark_carnival_relic_caustic_finale",
        "s2": "item_dark_carnival_relic_dimensional_blade",
        "wr": "49%",
        "peak_dmg": "1.0M"
      }
    ],
    "top_augments": [
      {
        "name": "Level",
        "source": "Resonant Pulse",
        "wr": "69%"
      },
      {
        "name": "Level",
        "source": "Dissimilate",
        "wr": "64%"
      },
      {
        "name": "Impact Damage",
        "source": "Aether Remnant",
        "wr": "61%"
      },
      {
        "name": "Pop Damage & Slow",
        "source": "Astral Step",
        "wr": "61%"
      }
    ],
    "top_items": [
      {
        "id": "daedalus",
        "wr": "70%",
        "pass_wr": "40%",
        "pin_delta": 0.0
      },
      {
        "id": "parasma",
        "wr": "67%",
        "pass_wr": "48%",
        "pin_delta": 0.0
      },
      {
        "id": "sange",
        "wr": "62%",
        "pass_wr": "47%",
        "pin_delta": 0.0
      },
      {
        "id": "crystalys",
        "wr": "62%",
        "pass_wr": "48%",
        "pin_delta": 0.0
      },
      {
        "id": "yasha",
        "wr": "60%",
        "pass_wr": "46%",
        "pin_delta": 0.0
      },
      {
        "id": "bracer",
        "wr": "61%",
        "pass_wr": "48%",
        "pin_delta": 0.0
      }
    ],
    "best_allies": [
      {
        "hero_id": "legion_commander",
        "delta": 9.5
      },
      {
        "hero_id": "hoodwink",
        "delta": 4.5
      },
      {
        "hero_id": "kunkka",
        "delta": 2.9
      }
    ],
    "worst_allies": [
      {
        "hero_id": "axe",
        "delta": -8.5
      },
      {
        "hero_id": "crystal_maiden",
        "delta": -5.1
      },
      {
        "hero_id": "lina",
        "delta": -2.0
      }
    ],
    "npc_take": [
      "Splashy 选金币 +16.7",
      "Eggmund 拿蛋 +11.1",
      "Doozy 强化增幅 +9.8",
      "Doozy +1道具充能 +8.2",
      "Crumpy 纪念品强化 +7.3",
      "Recycleseus 拆装备 +5.4"
    ],
    "npc_skip": [
      "Asmodeal 卖命换坚毅 -18.1",
      "Splashy 30换 -16.8"
    ]
  }
}
