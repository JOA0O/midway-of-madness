"""Dota 2 迷乱奇境 PvE 构筑与三选一实时决策助手 — 端到端核心测试。"""

from __future__ import annotations

import io
import sys
import unittest
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from advisor.api_client import MidwayDataClient
from advisor.engine import MidwayAdvisorEngine
from advisor.hud_overlay import TransparentHudOverlay, build_hud_payload_from_scan, render_hud_canvas
from advisor.vision import MidwayScreenRecognizer
from app import EventHub, create_app


def _load_zh_font(size: int = 24):
    for p in (
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
    ):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


class TestMidwayAdvisor(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = MidwayDataClient()
        cls.data = cls.client.get_data()
        cls.portraits_info = cls.client.ensure_portraits()
        cls.engine = MidwayAdvisorEngine(cls.client)
        cls.recognizer = MidwayScreenRecognizer(cls.client)
        cls.recognizer._load_templates()

    def test_01_data_completeness(self) -> None:
        self.assertGreaterEqual(len(self.data["heroes"]), 29)
        self.assertGreaterEqual(len(self.data["souvenirs"]), 170)
        self.assertGreaterEqual(len(self.data["antiques"]), 25)
        self.assertGreaterEqual(len(self.data["materials"]), 100)
        self.assertGreaterEqual(len(self.data["augments"]), 450)
        self.assertGreaterEqual(self.portraits_info["portraits_ready"], 25)
        self.assertIn("gyrocopter", self.data["heroes"])
        self.assertIn("crystal_maiden", self.data["heroes"])
        self.assertIn("windrunner", self.data["heroes"])

    def test_02_squad_analysis_and_material_tracking(self) -> None:
        res = self.engine.analyze(
            my_hero_id="gyrocopter",
            ally_hero_ids=["shredder", "gyrocopter", "lina", "crystal_maiden"],
            difficulty="buffoon",
            route="auto",
            owned_materials=["dragon-lance"],
        )
        self.assertEqual(res["my_hero"]["id"], "gyrocopter")
        self.assertEqual(len(res["squad"]), 4)
        self.assertEqual(res["squad_analysis"]["grade"], "S")
        self.assertEqual(len(res["phases"]), 4)
        self.assertGreaterEqual(len(res["core_souvenirs"]), 6)
        self.assertGreaterEqual(len(res["antiques_plan"]["recommended"]), 4)
        # 确认勾选 dragon-lance 后，弩炮（Ballista）等包含它的古董完成度 > 0
        has_partial = any(aq["completion_pct"] > 0 for aq in res["antiques_plan"]["recommended"])
        self.assertTrue(has_partial, "勾选已持有散件后应计算出古董合成进度 > 0")
        self.assertIn("科里奥克奇", res["share_summary"])

    def test_03_three_pick_realtime_evaluation(self) -> None:
        # 拿飞机专属纪念品 vs 一个通用散件 vs 一个非主池强化做三选一打分
        gyro_svs = [s for s in self.data["souvenirs"] if s.get("only_hero") == "gyrocopter"]
        self.assertTrue(gyro_svs)
        gyro_sv = gyro_svs[0]

        other_sv = next(s for s in self.data["souvenirs"] if s.get("pool_type") == "universal_flex" and "gyrocopter" not in (s.get("main_heroes") or []))
        aug_gyro = next(a for a in self.data["augments"] if a.get("hero_id") == "gyrocopter")

        ev = self.engine.evaluate_choices(
            candidates=[
                {"slot_label": "左卡", "kind": "souvenir", "id": other_sv["id"], "name": other_sv["name_zh"]},
                {"slot_label": "中卡", "kind": "souvenir", "id": gyro_sv["id"], "name": gyro_sv["name_zh"]},
                {"slot_label": "右卡", "kind": "augment", "id": aug_gyro["id"], "name": aug_gyro["name"]},
            ],
            my_hero_id="gyrocopter",
            ally_hero_ids=["shredder", "gyrocopter", "lina", "crystal_maiden"],
            difficulty="puppet_king",
            route="auto",
        )
        self.assertEqual(len(ev["choices"]), 3)
        self.assertEqual(sum(1 for c in ev["choices"] if c["is_best"]), 1)
        # 飞机专属纪念品得分应高于普通灵活池纪念品
        self.assertGreater(ev["choices"][1]["score"], ev["choices"][0]["score"])

    def test_04_vision_squad_portrait_and_ocr_synthetic(self) -> None:
        """合成一张 1280x720 暗色 Dota 2 模拟截屏：顶栏贴 4 张官方英雄头像 + 居中渲染 3 张三选一卡片标题，验证双通道识别！"""
        W, H = 1280, 720
        canvas = np.full((H, W, 3), (18, 22, 30), dtype=np.uint8)

        # 顶栏贴 4 位英雄的真实 Valve 头像
        squad_ids = ["shredder", "gyrocopter", "lina", "crystal_maiden"]
        for i, hid in enumerate(squad_ids):
            p_path = self.client.portrait_dir / f"{hid}.png"
            tpl = cv2.imread(str(p_path), cv2.IMREAD_COLOR)
            self.assertIsNotNone(tpl)
            resized = cv2.resize(tpl, (96, 54), interpolation=cv2.INTER_AREA)
            x0 = 40 + i * 116
            y0 = 14
            canvas[y0:y0 + 54, x0:x0 + 96] = resized

        # 中央区域绘制 3 张三选一卡片（真实中文纪念品/古董名称），测试 Windows OCR 识别
        gyro_svs = [s for s in self.data["souvenirs"] if s.get("only_hero") == "gyrocopter"]
        card_titles = [
            gyro_svs[0]["name_zh"],
            "弩炮",
            "三叉戟",
        ]
        pil = Image.fromarray(cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(pil)
        font = _load_zh_font(28)
        for i, title in enumerate(card_titles):
            cx = 160 + i * 340
            cy = 260
            draw.rounded_rectangle([cx, cy, cx + 280, cy + 160], radius=12, fill=(32, 38, 54), outline=(220, 176, 84), width=2)
            draw.text((cx + 26, cy + 56), title, fill=(248, 244, 232), font=font)

        bgr_syn = cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)
        scan = self.recognizer.recognize(bgr_syn)
        found_heroes = {h["hero_id"] for h in scan["squad"]}
        found_cards = {c["name"] for c in scan["pick_cards"]}

        # 验证顶栏 4 位英雄至少命中 3 位以上，三选一卡片至少命中 2 张以上
        self.assertGreaterEqual(len(found_heroes & set(squad_ids)), 3, f"英雄识别不足: {found_heroes}")
        self.assertGreaterEqual(len(found_cards), 2, f"三选一卡片识别不足: {found_cards}")

    def test_05_flask_api_endpoints(self) -> None:
        hub = EventHub()
        state = {"last_share_summary": "", "last_scan": None, "last_analysis": None, "current_context": {}}
        app = create_app(self.client, self.engine, self.recognizer, hub, overlay_mode=False, state=state)
        tc = app.test_client()

        r1 = tc.get("/api/bootstrap")
        self.assertEqual(r1.status_code, 200)
        bdata = r1.get_json()
        self.assertGreaterEqual(len(bdata["heroes"]), 29)
        self.assertEqual(len(bdata["difficulties"]), 6)

        r2 = tc.post("/api/analyze", json={
            "my_hero_id": "crystal_maiden",
            "ally_hero_ids": ["shredder", "gyrocopter", "lina", "crystal_maiden"],
            "difficulty": "jester",
            "route": "auto",
        })
        self.assertEqual(r2.status_code, 200)
        self.assertTrue(r2.get_json()["ok"])

        r3 = tc.get("/api/search-catalog?q=弩炮&hero_id=gyrocopter")
        self.assertEqual(r3.status_code, 200)
        items = r3.get_json()["items"]
        self.assertTrue(any("弩炮" in it["name"] for it in items))

        r4 = tc.post("/api/evaluate-shop", json={
            "my_hero_id": "gyrocopter",
            "ally_hero_ids": ["shredder", "gyrocopter", "lina", "crystal_maiden"],
            "difficulty": "buffoon",
            "current_gold": 1800,
            "free_rerolls": 0,
            "reroll_cost": 100,
            "act": 2,
            "shop_items": [
                {"kind": "material", "id": "broadsword", "name": "阔剑"},
                {"kind": "material", "id": "band-of-elvenskin", "name": "精灵布带"},
                {"kind": "material", "id": "aether-lens", "name": "以太透镜"},
            ],
        })
        self.assertEqual(r4.status_code, 200)
        self.assertTrue(r4.get_json()["ok"])
        self.assertIn("reroll_decision", r4.get_json()["shop"])

    def test_06_shop_value_and_reroll_decisions(self) -> None:
        # 场景 A：货架刷出飞机高性价比核心散件 + 钱够守住买命线 → 建议先买不急刷
        res_a = self.engine.evaluate_shop(
            shop_items=[
                {"kind": "material", "id": "broadsword", "name": "阔剑"},
                {"kind": "material", "id": "band-of-elvenskin", "name": "精灵布带"},
                {"kind": "antique", "id": "enchanted-quiver", "name": "魔力箭袋"},
            ],
            my_hero_id="gyrocopter",
            ally_hero_ids=["shredder", "gyrocopter", "lina", "crystal_maiden"],
            difficulty="clown",
            current_gold=1800,
            free_rerolls=0,
            reroll_cost=100,
            act=1,
        )
        self.assertIn(res_a["reroll_decision"]["decision"], ("buy_first", "buy_then_free_reroll"))
        self.assertTrue(len(res_a["recommended_buy_names"]) >= 1)
        # 阔剑/精灵布带应递归识别出可合成 弩炮
        targets_all = [t["name_zh"] for it in res_a["items"] for t in it["craft_targets"]]
        self.assertIn("弩炮", targets_all)

        # 场景 B：滑稽艺人难度(买命800金)且金币只有 650 金 + 全偏题散件 → 严禁刷新保买命
        res_b = self.engine.evaluate_shop(
            shop_items=[
                {"kind": "material", "id": "aether-lens", "name": "以太透镜"},
                {"kind": "material", "id": "cloak", "name": "抗魔斗篷"},
            ],
            my_hero_id="gyrocopter",
            ally_hero_ids=["shredder", "gyrocopter", "lina", "crystal_maiden"],
            difficulty="buffoon",
            current_gold=650,
            free_rerolls=0,
            reroll_cost=100,
            act=2,
        )
        self.assertEqual(res_b["reroll_decision"]["decision"], "hold_buyback")

        # 场景 C：全偏题货架 + 有免费刷新 → 立刻白嫖免费刷新
        res_c = self.engine.evaluate_shop(
            shop_items=[{"kind": "material", "id": "aether-lens", "name": "以太透镜"}],
            my_hero_id="gyrocopter",
            ally_hero_ids=["gyrocopter"],
            difficulty="buffoon",
            current_gold=2200,
            free_rerolls=1,
            reroll_cost=100,
            act=2,
        )
        self.assertEqual(res_c["reroll_decision"]["decision"], "reroll_free")

        # 场景 D：全偏题货架 + 无免费刷新但余钱充裕 → 建议花钱刷一次
        res_d = self.engine.evaluate_shop(
            shop_items=[{"kind": "material", "id": "aether-lens", "name": "以太透镜"}],
            my_hero_id="gyrocopter",
            ally_hero_ids=["gyrocopter"],
            difficulty="buffoon",
            current_gold=2400,
            free_rerolls=0,
            reroll_cost=100,
            act=2,
        )
        self.assertEqual(res_d["reroll_decision"]["decision"], "reroll_yes")

    def test_07_pregame_exchange_and_skill_order(self) -> None:
        res = self.engine.analyze(
            my_hero_id="gyrocopter",
            ally_hero_ids=["shredder", "gyrocopter", "lina", "crystal_maiden"],
            difficulty="buffoon",
            route="auto",
            cog_budget=150,
            spent_points=0,
        )
        ex = res["exchange_plan"]
        self.assertGreaterEqual(len(ex["steps"]), 10)
        # 150 齿轮精确对应前 6 点 (20+22+24+26+28+30 = 150)
        self.assertEqual(ex["affordable_points"], 6)
        self.assertEqual(ex["used_cogs"], 150)
        # 校验所有推荐节点严格满足前置依赖
        nodes_by_id = {n["id"]: n for n in self.data["upgrades"]["nodes"]}
        unlocked = set()
        for st in ex["steps"]:
            node = nodes_by_id[st["node_id"]]
            for prereq in node.get("prereqIds") or []:
                self.assertIn(prereq, unlocked, f"节点 {st['name']} 缺少前置 {prereq}")
            unlocked.add(st["node_id"])

        sk = res["skill_order_plan"]
        self.assertEqual(len(sk["levels"]), 18)
        self.assertEqual(sk["primary"]["slot"], "E")
        self.assertIn("高射火炮", sk["formula"])

    def test_08_vision_shop_screen_ocr(self) -> None:
        """合成一张 1280x720 暗色 Dota 2 商店截屏，验证自动识别为商店货架 + 提取金币与免费刷新！"""
        W, H = 1280, 720
        canvas = np.full((H, W, 3), (18, 22, 30), dtype=np.uint8)
        pil = Image.fromarray(cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(pil)
        font_lg = _load_zh_font(28)
        font_sm = _load_zh_font(22)

        draw.text((60, 42), "迷乱商店  限时特惠", fill=(242, 200, 96), font=font_lg)
        draw.text((880, 42), "金币: 1650", fill=(242, 210, 96), font=font_lg)
        draw.text((880, 90), "免费刷新", fill=(90, 232, 162), font=font_sm)

        shelf = ["魔力箭袋", "精灵布带", "以太透镜", "力量腰带"]
        for i, title in enumerate(shelf):
            cx = 80 + i * 280
            cy = 240
            draw.rounded_rectangle([cx, cy, cx + 230, cy + 140], radius=10, fill=(30, 36, 52), outline=(210, 172, 82), width=2)
            draw.text((cx + 24, cy + 48), title, fill=(248, 244, 232), font=font_lg)

        bgr_syn = cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)
        scan = self.recognizer.recognize(bgr_syn)
        self.assertEqual(scan["scan_type"], "shop", f"未判定为商店界面: {scan}")
        self.assertGreaterEqual(scan["total_shop_items"], 3, f"商店货架识别不足: {scan['shop_items']}")
        self.assertEqual(scan["shop_signals"]["detected_gold"], 1650)
        self.assertTrue(scan["shop_signals"]["detected_free_reroll"])
        self.assertIsNotNone(scan["shop_signals"]["reroll_box"])

    def test_09_transparent_hud_star_overlay_and_win32(self) -> None:
        """验证商店/三选一结果转换为原位星标 HUD 清单、32位 RGBA 发光五星绘制与真实 Win32 透明穿透窗刷新。"""
        fake_scan = {
            "shop_items": [
                {"slot_label": "货位1", "kind": "antique", "id": "enchanted-quiver", "name": "魔力箭袋", "box": [120, 260, 210, 120]},
                {"slot_label": "货位2", "kind": "material", "id": "broadsword", "name": "阔剑", "box": [380, 260, 210, 120]},
                {"slot_label": "货位3", "kind": "material", "id": "aether-lens", "name": "以太透镜", "box": [640, 260, 210, 120]},
            ],
            "shop_signals": {"reroll_box": [920, 120, 140, 42]},
        }
        fake_scan["shop_eval"] = self.engine.evaluate_shop(
            shop_items=fake_scan["shop_items"],
            my_hero_id="gyrocopter",
            ally_hero_ids=["shredder", "gyrocopter", "lina", "crystal_maiden"],
            difficulty="clown",
            current_gold=3500,
            free_rerolls=1,
            reroll_cost=100,
            act=1,
        )
        payload = build_hud_payload_from_scan(fake_scan)
        self.assertIsNotNone(payload)
        # 3 件货架商品 + 1 个刷新按钮原位徽章 = 4 个原位标记
        self.assertEqual(len(payload["markers"]), 4)
        self.assertTrue(any(m["style"] in ("star_gold", "star_green") for m in payload["markers"]))

        # 验证 32-bit RGBA 渲染包含完全透明底与不透明星标像素
        img = render_hud_canvas(1280, 720, payload["markers"], payload["banner"])
        self.assertEqual(img.mode, "RGBA")
        arr = np.array(img)
        self.assertEqual(int(arr[0, 0, 3]), 0, "背景像素应完全透明")
        self.assertGreater(int((arr[:, :, 3] > 200).sum()), 2500, "应包含清晰的星标与徽章像素")
        self.assertTrue(payload["watch_close"])
        self.assertGreaterEqual(len(payload["anchor_boxes"]), 3)

        # 实测 Win32 透明穿透窗口创建 + UpdateLayeredWindow 渲染 + 隐藏 + 清理
        hud = TransparentHudOverlay()
        hud.start()
        self.assertGreater(hud._hwnd, 0, "Win32 透明穿透 HUD 窗口创建失败")
        hud.show_overlay(0, 0, 1280, 720, payload["markers"], payload["banner"], duration_sec=0.5, anchor_boxes=payload["anchor_boxes"], watch_close=False)
        import time
        time.sleep(0.15)
        self.assertTrue(hud.visible)

        # 验证关商店自动监测逻辑：仅 1/4 锚点变化（悬停/单买）时不关闭；全部 4/4 锚点突变（关商店）连续 2 次立刻自动关闭！
        from unittest.mock import patch
        base_patch = np.full((12, 12, 3), 24.0, dtype=np.float32)
        changed_patch = np.full((12, 12, 3), 180.0, dtype=np.float32)
        hud._watch_active = True
        hud._watch_pts = [(100, 100), (300, 100), (500, 100), (700, 100)]
        hud._watch_baselines = [base_patch] * 4
        hud._watch_ready_at = 0.0
        hud._watch_last_check = 0.0
        hud._watch_diff_streak = 0

        # 仅 1 个点变化（玩家鼠标悬停在某装备上）→ 保持显示
        with patch("advisor.hud_overlay._sample_patch", side_effect=[changed_patch, base_patch, base_patch, base_patch]):
            hud._poll_auto_close(10.0)
        self.assertTrue(hud.visible)

        # 全部 4 个点突变（关闭商店回到地图）连续 2 帧 → 自动隐藏！
        with patch("advisor.hud_overlay._sample_patch", return_value=changed_patch):
            hud._poll_auto_close(10.3)
            self.assertTrue(hud.visible)  # 第 1 帧防抖
            hud._poll_auto_close(10.6)
        self.assertFalse(hud.visible, "关闭商店后 2 帧内应自动隐藏星标层")

        hud.stop()

    def test_10_gsi_payload_and_api(self) -> None:
        """验证官方 Valve Dota 2 GSI 报文解析（英雄、金币、9格物品映射、阶段推断）与 /api/gsi 端点联动。"""
        hub = EventHub()
        state = {"port": 17421, "last_share_summary": "", "last_scan": None, "last_analysis": None, "current_context": {}, "gsi_live": None}
        app = create_app(self.client, self.engine, self.recognizer, hub, overlay_mode=False, state=state)
        tc = app.test_client()

        gsi_sample = {
            "map": {"game_state": "DOTA_GAMERULES_STATE_GAME_IN_PROGRESS", "clock_time": 780},
            "player": {"gold": 1720, "gold_reliable": 1000, "gold_unreliable": 720},
            "hero": {"name": "npc_dota_hero_gyrocopter", "level": 10, "alive": True, "health_percent": 92, "mana_percent": 80, "ability_points": 1},
            "items": {
                "slot0": {"name": "item_broadsword"},
                "slot1": {"name": "item_boots_of_elves"},
                "slot2": {"name": "item_dragon_lance"},
                "slot3": {"name": "empty"},
            },
            "abilities": {"ability0": {"name": "gyrocopter_rocket_barrage", "level": 3, "can_cast": True}},
        }
        r = tc.post("/api/gsi", json=gsi_sample)
        self.assertEqual(r.status_code, 200)
        live = state["gsi_live"]
        self.assertEqual(live["hero_id"], "gyrocopter")
        self.assertEqual(live["gold"], 1720)
        self.assertEqual(live["inferred_stage"], "act2")
        self.assertIn("broadsword", live["owned_materials"])
        self.assertIn("band-of-elvenskin", live["owned_materials"])
        self.assertIn("dragon-lance", live["owned_materials"])
        self.assertEqual(state["current_context"]["current_gold"], 1720)

    def test_11_icon_only_shop_detection_and_hover_microscan(self) -> None:
        """验证完全无文字的纯图标 Dota 2 商店截屏识别 + 鼠标悬停 520x380 极速微扫。"""
        W, H = 1280, 720
        canvas = np.full((H, W, 3), (18, 22, 30), dtype=np.uint8)

        # 纯贴 4 个 Valve 官方装备图标（完全不写任何文字！）
        targets = [
            ("antique__enchanted-quiver.png", "enchanted-quiver"),
            ("material__broadsword.png", "broadsword"),
            ("material__band-of-elvenskin.png", "band-of-elvenskin"),
            ("material__aether-lens.png", "aether-lens"),
        ]
        for i, (fname, _) in enumerate(targets):
            p = self.client.item_icon_dir / fname
            self.assertTrue(p.exists(), f"缺少缓存装备图标: {p}")
            ico = cv2.imread(str(p), cv2.IMREAD_COLOR)
            ico_r = cv2.resize(ico, (88, 64), interpolation=cv2.INTER_AREA)
            x0, y0 = 200 + i * 210, 260
            canvas[y0:y0 + 64, x0:x0 + 88] = ico_r

        scan = self.recognizer.recognize(canvas)
        self.assertEqual(scan["scan_type"], "shop", f"纯图标商店未被识别为 shop: {scan}")
        found_ids = {it["id"] for it in scan["shop_items"]}
        self.assertGreaterEqual(len(found_ids & {t[1] for t in targets}), 3, f"纯图标商店识别不足: {found_ids}")

        # 局部鼠标悬停微扫测试（仅裁第一个图标周围 520x380）
        crop = canvas[120:500, 20:540]
        hres = self.recognizer.recognize_hover(crop)
        self.assertTrue(hres["found"], f"悬停微扫未命中: {hres}")
        self.assertIn(hres["item"]["id"], {"enchanted-quiver", "broadsword"})

    def test_12_gradual_route_convergence_and_situation_feedback(self) -> None:
        """验证流派从 0 件纪念品（探索期）→ 1 件（初现方向）→ 3 件（核心定型）渐进收束，以及残命/玻璃大炮局势反向调权。"""
        # 找 3 件纯法术标签纪念品（莉娜可用）
        spell_svs = [
            s for s in self.data["souvenirs"]
            if ("Spell" in (s.get("tags") or []))
            and (s.get("only_hero") in (None, "lina"))
            and ("Attack" not in (s.get("tags") or []))
        ][:3]
        self.assertEqual(len(spell_svs), 3)

        # 0 件纪念品 → 探索期 (lock_pct == 0)
        a0 = self.engine.analyze("lina", ["shredder", "lina"], difficulty="buffoon", route="auto", owned_souvenirs=[])
        self.assertEqual(a0["convergence"]["stage"], "open")
        self.assertEqual(a0["convergence"]["lock_pct"], 0)

        # 拿第 1 件法术纪念品 → 初现方向 (leaning)
        a1 = self.engine.analyze("lina", ["shredder", "lina"], difficulty="buffoon", route="auto", owned_souvenirs=[spell_svs[0]["id"]])
        self.assertEqual(a1["convergence"]["stage"], "leaning")
        self.assertGreater(a1["convergence"]["lock_pct"], 30)

        # 拿满 3 件法术纪念品 → 核心定型 (locked) 且锁定法术流
        a3 = self.engine.analyze("lina", ["shredder", "lina"], difficulty="buffoon", route="auto", owned_souvenirs=[s["id"] for s in spell_svs])
        self.assertEqual(a3["convergence"]["stage"], "locked")
        self.assertGreaterEqual(a3["convergence"]["lock_pct"], 85)
        self.assertEqual(a3["routes"]["selected"], "spell")

        # 实时局势判断：0 命 + 500 金（滑稽艺人买命需 800 金）+ 全输出 0 保命 → 触发高危警报并显著抬高生存纪念品评分
        surv_sv = next(s for s in self.data["souvenirs"] if "Survival" in (s.get("tags") or []) and s.get("only_hero") is None)
        ev_safe = self.engine.evaluate_choices(
            candidates=[{"slot_label": "左卡", "kind": "souvenir", "id": surv_sv["id"], "name": surv_sv["name_zh"]}],
            my_hero_id="lina", ally_hero_ids=["lina"], difficulty="buffoon",
            act=2, current_gold=2200, lives_left=2, owned_souvenirs=[],
        )
        ev_danger = self.engine.evaluate_choices(
            candidates=[{"slot_label": "左卡", "kind": "souvenir", "id": surv_sv["id"], "name": surv_sv["name_zh"]}],
            my_hero_id="lina", ally_hero_ids=["lina"], difficulty="buffoon",
            act=2, current_gold=500, lives_left=0, owned_souvenirs=[spell_svs[0]["id"], spell_svs[1]["id"]],
        )
        self.assertEqual(ev_danger["situation"]["tone"], "warn")
        self.assertEqual(ev_danger["situation"]["metrics"]["buyback_danger"], "critical")
        self.assertGreater(ev_danger["choices"][0]["score"], ev_safe["choices"][0]["score"] + 10.0)

        # 验证 2K (2560x1440) 高分屏自适应放大绘制星标面积显著大于 720p
        img_720 = render_hud_canvas(1280, 720, [{"box": [200, 220, 180, 110], "style": "star_gold", "label": "★ 必买"}], {"tone": "gold", "title": "先买魔力箭袋"})
        img_2k = render_hud_canvas(2560, 1440, [{"box": [400, 440, 360, 220], "style": "star_gold", "label": "★ 必买"}], {"tone": "gold", "title": "先买魔力箭袋"})
        px_720 = int((np.array(img_720)[:, :, 3] > 200).sum())
        px_2k = int((np.array(img_2k)[:, :, 3] > 200).sum())
        self.assertGreater(px_2k, px_720 * 1.5, "2K 屏幕应按分辨率自适应放大星标与描边")

    def test_13_extra_shop_items_comma_gold_and_duplicate_rows(self) -> None:
        """验证逗号金币(5,592)+刷新商店 118、常规特惠装(圣化护腕/洞察烟斗/阿哈利姆魔晶)评分与同列双散件保留。"""
        # 1) 引擎对 extra_item 打分 + 残命局势保命加成
        sev = self.engine.evaluate_shop(
            shop_items=[
                {"kind": "extra_item", "id": "aghanims-shard", "name": "阿哈利姆魔晶"},
                {"kind": "extra_item", "id": "pipe-of-insight", "name": "洞察烟斗"},
                {"kind": "extra_item", "id": "holy-locket", "name": "圣化护腕"},
            ],
            my_hero_id="hoodwink",
            ally_hero_ids=["hoodwink", "shredder", "gyrocopter", "crystal_maiden"],
            difficulty="buffoon",
            current_gold=2802,
            free_rerolls=0,
            reroll_cost=118,
            act=2,
            lives_left=0,
        )
        self.assertEqual(len(sev["items"]), 3)
        shard_ev = sev["items"][0]
        pipe_ev = sev["items"][1]
        self.assertGreaterEqual(shard_ev["score"], 82.0)
        self.assertGreaterEqual(pipe_ev["score"], 80.0, "0命局势下洞察烟斗应获得保命加权")

        # 2) 视觉 OCR 测试：逗号金币 5,592 + 刷新商店 118 + 同列上下两把「秘银锤」均保留
        W, H = 1280, 720
        canvas = np.full((H, W, 3), (18, 22, 30), dtype=np.uint8)
        pil = Image.fromarray(cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(pil)
        font_lg = _load_zh_font(24)
        draw.text((120, 42), "商店  限时特惠", fill=(242, 200, 96), font=font_lg)
        draw.text((220, 220), "秘银锤", fill=(248, 244, 232), font=font_lg)
        draw.text((220, 360), "秘银锤", fill=(248, 244, 232), font=font_lg)
        draw.text((860, 260), "洞察烟斗", fill=(248, 244, 232), font=font_lg)
        draw.text((540, 595), "5,592", fill=(248, 212, 86), font=font_lg)
        draw.text((660, 595), "刷新商店 118", fill=(240, 240, 240), font=font_lg)

        bgr_syn = cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)
        scan = self.recognizer.recognize(bgr_syn)
        self.assertEqual(scan["scan_type"], "shop")
        self.assertEqual(scan["shop_signals"]["detected_gold"], 5592)
        self.assertEqual(scan["shop_signals"]["detected_reroll_cost"], 118)
        self.assertIsNotNone(scan["shop_signals"]["reroll_box"])
        hammers = [it for it in scan["shop_items"] if it["id"] == "mithril-hammer"]
        self.assertEqual(len(hammers), 2, f"同列两把秘银锤应均被保留: {scan['shop_items']}")
        self.assertTrue(any(it["id"] == "pipe-of-insight" for it in scan["shop_items"]))

    def test_14_non_shop_souvenir_and_skill_augment_3pick(self) -> None:
        """复现真实 2560x1440 对局日志：纪念品三选一含刷新按钮不被误判成商店、过滤正文噪声、扩展整卡框，以及两行技能强化三选一识别。"""
        # 场景 A：真实 2560x1440 纪念品三选一布局（含底部「刷新」按钮 + 正文含「商店」与「暗杀 · 伤害」噪声）
        W, H = 2560, 1440
        canvas = np.full((H, W, 3), (18, 22, 30), dtype=np.uint8)
        pil = Image.fromarray(cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(pil)
        f_title = _load_zh_font(22)
        f_body = _load_zh_font(18)

        # 三张纪念品卡标题精准位于实机坐标 (x≈1025, 1456, 1860; y=543)
        cards_spec = [
            (1025, "加特林核心", "每次攻击获得额外商店金币效果"),
            (1456, "凤凰余烬", "暗杀 · 伤害 额外提升"),
            (1860, "斯莱拉克之心", "生命恢复与护甲大幅提升"),
        ]
        for tx, title, body in cards_spec:
            draw.rounded_rectangle([tx - 120, 410, tx + 210, 810], radius=12, fill=(32, 36, 48), outline=(180, 148, 80), width=2)
            draw.text((tx, 543), title, fill=(248, 244, 232), font=f_title)
            draw.text((tx - 60, 715), body, fill=(200, 206, 218), font=f_body)
        # 底部刷新按钮（曾导致 is_shop_ui 被误判为 True！）
        draw.text((1440, 920), "刷新 100", fill=(240, 220, 150), font=f_title)

        bgr_sv = cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)
        scan_sv = self.recognizer.recognize(bgr_sv)
        self.assertNotEqual(scan_sv["scan_type"], "shop", f"纪念品三选一绝不能被误判为商店: {scan_sv}")
        self.assertEqual(scan_sv["total_shop_items"], 0)
        self.assertEqual(scan_sv["total_cards"], 3, f"应仅保留 3 张纪念品主卡并过滤正文噪声: {scan_sv['pick_cards']}")
        # 校验极窄 93x18 标题框已自动扩展为完整卡片框，且 HUD 标记显式使用 layout='card'
        for c in scan_sv["pick_cards"]:
            self.assertGreaterEqual(c["box"][2], 240, f"卡片框宽度未展开: {c}")
            self.assertGreaterEqual(c["box"][3], 320, f"卡片框高度未展开: {c}")
        scan_sv["choice_eval"] = self.engine.evaluate_choices(
            candidates=scan_sv["pick_cards"],
            my_hero_id="snapfire",
            ally_hero_ids=["snapfire", "gyrocopter", "lina", "crystal_maiden"],
            difficulty="clown",
        )
        hud_payload = build_hud_payload_from_scan(scan_sv)
        self.assertIsNotNone(hud_payload)
        self.assertEqual(len(hud_payload["markers"]), 3)
        self.assertTrue(all(m.get("layout") == "card" for m in hud_payload["markers"]))

        # 场景 B：两行排版技能强化三选一（电炎绝手：霹雳铁手 / 龙炎饼干 / 蜥蜴绝吻）
        canvas2 = np.full((1440, 2560, 3), (18, 22, 30), dtype=np.uint8)
        pil2 = Image.fromarray(cv2.cvtColor(canvas2, cv2.COLOR_BGR2RGB))
        draw2 = ImageDraw.Draw(pil2)
        aug_cards = [
            (1030, "霹雳铁手", "每次射击基础伤害: +16", "攻击伤害: +4%"),
            (1455, "龙炎饼干", "COOLDOWN: -8%", "MANA COST: -4%"),
            (1880, "蜥蜴绝吻", "火焰区域持续时间: +1.25", "冲击半径: +30"),
        ]
        for tx, skill_nm, line1, line2 in aug_cards:
            draw2.rounded_rectangle([tx - 110, 420, tx + 210, 780], radius=12, fill=(30, 38, 42), outline=(92, 186, 120), width=2)
            draw2.text((tx, 540), skill_nm, fill=(240, 248, 240), font=f_title)
            draw2.text((tx - 45, 610), line1, fill=(220, 232, 220), font=f_body)
            draw2.text((tx - 45, 645), line2, fill=(220, 232, 220), font=f_body)
            draw2.text((tx + 15, 710), "普通", fill=(110, 232, 130), font=f_body)

        bgr_aug = cv2.cvtColor(np.array(pil2), cv2.COLOR_RGB2BGR)
        scan_aug = self.recognizer.recognize(bgr_aug)
        self.assertNotEqual(scan_aug["scan_type"], "shop")
        self.assertGreaterEqual(scan_aug["total_cards"], 3, f"两行技能强化三选一未全识别: {scan_aug['pick_cards']}")
        names = [c["name"] for c in scan_aug["pick_cards"]]
        self.assertTrue(any("霹雳铁手" in n for n in names), f"未命中霹雳铁手: {names}")
        self.assertTrue(any("龙炎饼干" in n and "冷却" in n for n in names), f"未命中龙炎饼干冷却: {names}")
        self.assertTrue(any("蜥蜴绝吻" in n and "持续" in n for n in names), f"未命中蜥蜴绝吻持续: {names}")

    def test_15_shop_crafting_tree_hud_and_upgrade_pack(self) -> None:
        """验证商店右侧空白区核心古董多级合成树构建与渲染（高亮本店件在树中的位置），以及随机「稀有纪念品强化」卡评分。"""
        shop_items = [
            {"slot_label": "货位1", "kind": "material", "id": "blade-of-alacrity", "name": "欢欣之刃", "box": [1323, 397, 68, 50]},
            {"slot_label": "货位2", "kind": "material", "id": "belt-of-strength", "name": "力量腰带", "box": [1323, 494, 68, 50]},
            {"slot_label": "货位3", "kind": "material", "id": "mithril-hammer", "name": "秘银锤", "box": [515, 396, 68, 50]},
        ]
        sev = self.engine.evaluate_shop(
            shop_items=shop_items,
            my_hero_id="gyrocopter",
            ally_hero_ids=["gyrocopter", "shredder", "lina", "crystal_maiden"],
            difficulty="clown",
            current_gold=2600,
            free_rerolls=0,
            reroll_cost=100,
            act=1,
            owned_materials=["broadsword"],
        )
        trees = sev.get("crafting_trees") or []
        self.assertGreaterEqual(len(trees), 4, "应同时生成古董装与常规核心装共 4 棵合成树")
        cats = {t.get("category") for t in trees}
        self.assertEqual(cats, {"antique", "standard"}, f"合成树应同时包含古董装与常规核心装: {cats}")
        # 古董核心树永远置顶，且冲古董散件带有明确 rush_badge 标识
        self.assertEqual(trees[0].get("category"), "antique", "古董核心树应置顶展示")
        self.assertTrue(any(t["has_shop_hit"] and t["category"] == "antique" for t in trees), f"古董合成树未高亮当前商店在售件: {trees}")
        self.assertTrue(any(t["has_shop_hit"] and t["category"] == "standard" for t in trees), f"常规核心合成树未高亮当前商店在售件: {trees}")
        self.assertTrue(sev.get("tree_strategy_line"), "应输出 1 行局势+攻略策略摘要")
        self.assertTrue(
            any(it.get("is_antique_rush") and ("古董" in (it.get("rush_badge") or "") or "缺口" in (it.get("rush_badge") or "")) for it in sev["items"]),
            f"冲古董散件应显式标注 rush_badge: {sev['items']}",
        )

        # 验证 0 命残血局势下合成树策略条切换为保命局并推高常规保命大件
        sev_warn = self.engine.evaluate_shop(
            shop_items=shop_items,
            my_hero_id="gyrocopter",
            ally_hero_ids=["gyrocopter", "shredder", "lina", "crystal_maiden"],
            difficulty="buffoon",
            current_gold=2600,
            act=2,
            lives_left=0,
        )
        self.assertIn("保命", sev_warn.get("tree_strategy_line", ""))

        fake_scan = {"shop_items": shop_items, "shop_signals": {}, "shop_eval": sev}
        payload = build_hud_payload_from_scan(fake_scan)
        self.assertIsNotNone(payload)
        self.assertIsNotNone(payload.get("tree_panel"))
        self.assertTrue(
            any(("古董" in m["label"] or "缺口" in m["label"]) for m in payload["markers"]),
            f"商店 HUD 标星应清晰标出冲古董散件: {payload['markers']}",
        )

        # 验证右侧空白区 (x > 83%) 实际绘制出了合成树像素
        img = render_hud_canvas(2560, 1440, payload["markers"], payload["banner"], tree_panel=payload["tree_panel"])
        arr = np.array(img)
        right_panel_alpha = arr[130:1140, 2130:2545, 3]
        self.assertGreater(int((right_panel_alpha > 180).sum()), 30000, "右侧空白区应完整绘制核心装备合成树面板")

        # 验证「稀有纪念品强化」卡评分随已持有纪念品数量合理变化
        ev0 = self.engine.evaluate_choices(
            candidates=[{"slot_label": "右卡", "kind": "souvenir_upgrade_pack", "id": "pack_rare", "name": "稀有纪念品强化"}],
            my_hero_id="snapfire", ally_hero_ids=["snapfire"], owned_souvenirs=[],
        )
        svs = [s["id"] for s in self.data["souvenirs"][:2]]
        ev2 = self.engine.evaluate_choices(
            candidates=[{"slot_label": "右卡", "kind": "souvenir_upgrade_pack", "id": "pack_rare", "name": "稀有纪念品强化"}],
            my_hero_id="snapfire", ally_hero_ids=["snapfire"], owned_souvenirs=svs,
        )
        self.assertGreater(ev2["choices"][0]["score"], ev0["choices"][0]["score"])

    def test_16_standard_reverse_index_owned_dedup_and_discount(self) -> None:
        """验证常规核心装反向配方打通（如已有食人魔之斧→秘银锤标「缺口→黑皇杖」）、已拥有成品去重、父子不重复扣钱、折扣加分与GSI常规装映射。"""
        # 1) 已有魔力箭袋 + 食人魔之斧：秘银锤应反查到黑皇杖缺口，魔力箭袋不应重复占位合成树，魔龙枪+欢欣之刃不重复扣钱
        items = [
            {"slot_label": "1", "kind": "material", "id": "dragon-lance", "name": "魔龙枪", "box": [630, 252, 82, 60]},
            {"slot_label": "2", "kind": "material", "id": "blade-of-alacrity", "name": "欢欣之刃", "box": [515, 396, 68, 50]},
            {"slot_label": "3", "kind": "material", "id": "mithril-hammer", "name": "秘银锤", "box": [919, 396, 68, 50]},
            {"slot_label": "4", "kind": "extra_item", "id": "assault-cuirass", "name": "强袭胸甲", "box": [1734, 448, 63, 46]},
        ]
        ev = self.engine.evaluate_shop(
            shop_items=items,
            my_hero_id="gyrocopter",
            ally_hero_ids=["gyrocopter", "shredder", "lina", "crystal_maiden"],
            difficulty="buffoon",
            current_gold=3800,
            act=2,
            owned_materials=["enchanted-quiver", "ogre-axe"],
        )
        hammer_ev = next(it for it in ev["items"] if it["id"] == "mithril-hammer")
        self.assertGreaterEqual(hammer_ev["score"], 80.0, f"已有食人魔之斧时秘银锤应高分指向黑皇杖: {hammer_ev}")
        self.assertIn("黑皇杖", hammer_ev.get("item_badge", ""))
        self.assertNotIn("enchanted-quiver", [t["id"] for t in ev["crafting_trees"]], "已拥有的古董不应重复作为目标合成树")
        # 魔龙枪与欢欣之刃为父子关系，不应在同一轮 recommended_buy_names 中重复扣款
        self.assertFalse("魔龙枪" in ev["recommended_buy_names"] and "欢欣之刃" in ev["recommended_buy_names"])

        # 强袭胸甲差钱时应标「破甲差钱」而非「跳过」
        pl = build_hud_payload_from_scan({"shop_items": items, "shop_signals": {}, "shop_eval": ev})
        ac_mk = pl["markers"][3]
        self.assertIn("差钱", ac_mk["label"])

        # 2) 折扣实价加分测试
        ev_full = self.engine.evaluate_shop(
            shop_items=[{"kind": "extra_item", "id": "aghanims-shard", "name": "阿哈利姆魔晶", "price": 1400}],
            my_hero_id="gyrocopter", ally_hero_ids=["gyrocopter"], current_gold=2000, act=1,
        )
        ev_disc = self.engine.evaluate_shop(
            shop_items=[{"kind": "extra_item", "id": "aghanims-shard", "name": "阿哈利姆魔晶", "price": 1106, "is_discounted": True}],
            my_hero_id="gyrocopter", ally_hero_ids=["gyrocopter"], current_gold=2000, act=1,
        )
        self.assertGreater(ev_disc["items"][0]["score"], ev_full["items"][0]["score"])

        # 3) GSI 常规核心装别名映射（item_greater_crit -> daedalus, item_assault -> assault-cuirass, item_black_king_bar -> black-king-bar）
        from advisor.gsi import parse_gsi_payload
        from advisor.knowledge import EXTRA_BASE_MATERIALS, EXTRA_SHOP_ITEMS
        known_m = set(self.data["materials"].keys()) | set(EXTRA_SHOP_ITEMS.keys()) | set(EXTRA_BASE_MATERIALS.keys())
        parsed = parse_gsi_payload(
            payload={
                "hero": {"name": "npc_dota_hero_gyrocopter", "level": 12},
                "items": {
                    "slot0": {"name": "item_black_king_bar"},
                    "slot1": {"name": "item_greater_crit"},
                    "slot2": {"name": "item_assault"},
                },
            },
            known_hero_ids=set(self.data["heroes"].keys()),
            known_material_ids=known_m,
            known_antique_slugs={a["slug"] for a in self.data["antiques"]},
        )
        for expect_id in ("black-king-bar", "daedalus", "assault-cuirass"):
            self.assertIn(expect_id, parsed["owned_materials"])

    def test_17_damage_meter_plugin_and_floating_dps_hud(self) -> None:
        """验证实时伤害统计插件：GSI 伤害/承伤/治疗/小队排行、CombatLog 技能拆解、波次分段、Flask 接口、以及独立悬浮 DPS 条渲染与自动避让。"""
        from advisor.damage_meter import DamageMeterTracker, format_compact_num
        from advisor.hud_overlay import FloatingDpsHud, render_dps_hud_canvas

        hero_names = {hid: h.get("name_zh", hid) for hid, h in self.data["heroes"].items()}
        tracker = DamageMeterTracker(hero_name_map=hero_names)

        # 1) GSI 伤害增量 + 掉血承伤 + 回血治疗 + 小队成员排行
        tracker.ingest_gsi({
            "match_id": "midway_test_01",
            "clock_time": 60,
            "hero_id": "gyrocopter",
            "player_name": "玩家A",
            "hero_damage": 10000,
            "kills": 20, "deaths": 0, "assists": 5, "gpm": 720,
            "health": 1600, "max_health": 1600, "alive": True,
            "all_players": [
                {"slot": "player0", "hero_id": "gyrocopter", "name": "玩家A", "hero_damage": 10000, "kills": 20, "deaths": 0, "assists": 5, "gpm": 720},
                {"slot": "player1", "hero_id": "lina", "name": "队友B", "hero_damage": 8000, "kills": 14, "deaths": 1, "assists": 8, "gpm": 650},
            ],
        })
        tracker.ingest_gsi({
            "match_id": "midway_test_01",
            "clock_time": 62,
            "hero_id": "gyrocopter",
            "player_name": "玩家A",
            "hero_damage": 16000,
            "kills": 28, "deaths": 0, "assists": 6, "gpm": 780,
            "health": 1150, "max_health": 1600, "alive": True,  # 掉血 450 -> 承伤 +450
            "all_players": [
                {"slot": "player0", "hero_id": "gyrocopter", "name": "玩家A", "hero_damage": 16000, "kills": 28, "deaths": 0, "assists": 6, "gpm": 780},
                {"slot": "player1", "hero_id": "lina", "name": "队友B", "hero_damage": 11000, "kills": 19, "deaths": 1, "assists": 10, "gpm": 670},
            ],
        })
        tracker.ingest_gsi({
            "match_id": "midway_test_01",
            "clock_time": 64,
            "hero_id": "gyrocopter",
            "player_name": "玩家A",
            "hero_damage": 22000,
            "kills": 35, "deaths": 0, "assists": 8, "gpm": 810,
            "health": 1480, "max_health": 1600, "alive": True,  # 回血 330 -> 治疗 +330
            "all_players": [
                {"slot": "player0", "hero_id": "gyrocopter", "name": "玩家A", "hero_damage": 22000, "kills": 35, "deaths": 0, "assists": 8, "gpm": 810},
                {"slot": "player1", "hero_id": "lina", "name": "队友B", "hero_damage": 15000, "kills": 24, "deaths": 1, "assists": 12, "gpm": 700},
            ],
        })

        snap = tracker.get_snapshot()
        self.assertEqual(snap["total_damage"], 22000)
        self.assertEqual(snap["damage_taken"], 450)
        self.assertEqual(snap["healing_done"], 330)
        self.assertGreater(snap["live_dps"], 2000.0)
        self.assertGreaterEqual(snap["peak_dps"], snap["live_dps"])
        self.assertEqual(len(snap["players"]), 2)
        self.assertEqual(snap["players"][0]["hero_id"], "gyrocopter")
        self.assertGreater(snap["players"][0]["share_pct"], 50.0)
        self.assertEqual(format_compact_num(185200), "185.2k")

        # 2) CombatLog 中/英文日志行解析（拆解具体技能/普攻伤害）
        ok_en = tracker.ingest_combatlog_line(
            "[12:34.56] npc_dota_hero_gyrocopter hits npc_dota_boss with gyrocopter_flak_cannon for 1250 damage"
        )
        ok_zh = tracker.ingest_combatlog_line(
            "[12:36.10] 矮人直升机 使用 火箭弹幕 对 傀儡之王 造成 860 点伤害"
        )
        self.assertTrue(ok_en and ok_zh)
        snap2 = tracker.get_snapshot()
        self.assertGreaterEqual(len(snap2["skills"]), 2)
        self.assertTrue(any("flak_cannon" in s["name"] for s in snap2["skills"]), f"未解析英文技能: {snap2['skills']}")
        self.assertTrue(any("火箭弹幕" in s["name"] for s in snap2["skills"]), f"未解析中文技能: {snap2['skills']}")

        # 3) 波次分段与一键复制战报
        snap_rd = tracker.start_new_round(label="第1关 Boss")
        self.assertEqual(len(snap_rd["rounds"]), 1)
        self.assertEqual(snap_rd["rounds"][0]["label"], "第1关 Boss")
        report = tracker.build_chat_report()
        self.assertIn("迷乱奇境伤害战报", report)
        self.assertIn("矮人直升机", report)

        # 4) 演示会话 + 独立悬浮 DPS 条离屏渲染校验
        demo_snap = tracker.load_demo_session()
        self.assertGreater(demo_snap["total_damage"], 100000)
        self.assertGreaterEqual(len(demo_snap["players"]), 4)
        self.assertGreaterEqual(len(demo_snap["skills"]), 3)
        hud_img = render_dps_hud_canvas(demo_snap, screen_h=1440)
        self.assertEqual(hud_img.mode, "RGBA")
        self.assertGreater(hud_img.size[0], 300)
        self.assertGreater(hud_img.size[1], 240)
        arr = np.array(hud_img)
        self.assertGreater(int((arr[:, :, 3] > 200).sum()), 35000, "悬浮伤害统计条应绘制非空面板像素")

        # 5) FloatingDpsHud Win32 分层窗口创建 + 与商店 HUD 自动避让
        dps_hud = FloatingDpsHud()
        dps_hud.set_enabled(True, demo_snap)
        dps_hud.set_yielded(True)   # 商店树可见时自动隐藏避让
        self.assertFalse(dps_hud.visible)
        dps_hud.set_yielded(False)  # 商店树隐藏后自动恢复
        dps_hud.stop()

        # 6) Flask 伤害统计接口联动校验
        hub = EventHub()
        state = {"last_share_summary": "", "last_scan": None, "last_analysis": None, "current_context": {}}
        app = create_app(
            self.client, self.engine, self.recognizer, hub,
            overlay_mode=False, state=state, damage_meter=tracker,
        )
        tc = app.test_client()
        r_demo = tc.post("/api/damage/demo")
        self.assertEqual(r_demo.status_code, 200)
        self.assertTrue(r_demo.get_json()["ok"])
        r_get = tc.get("/api/damage")
        self.assertEqual(r_get.status_code, 200)
        self.assertGreater(r_get.get_json()["damage"]["total_damage"], 0)
        r_rnd = tc.post("/api/damage/new-round", json={"label": "测波次"})
        self.assertEqual(r_rnd.status_code, 200)
        r_rep = tc.post("/api/damage/copy-report")
        self.assertEqual(r_rep.status_code, 200)
        self.assertIn("迷乱奇境伤害战报", r_rep.get_json()["report"])
        r_reset = tc.post("/api/damage/reset")
        self.assertEqual(r_reset.status_code, 200)
        self.assertEqual(r_reset.get_json()["damage"]["total_damage"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
