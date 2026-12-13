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

        # 场景 D：第三幕全偏题货架 + 无免费刷新但余钱充裕 → 终局爆发期建议花钱刷一次（一/二幕应省刷新到三幕）
        res_d = self.engine.evaluate_shop(
            shop_items=[{"kind": "material", "id": "aether-lens", "name": "以太透镜"}],
            my_hero_id="gyrocopter",
            ally_hero_ids=["gyrocopter"],
            difficulty="buffoon",
            current_gold=2400,
            free_rerolls=0,
            reroll_cost=100,
            act=3,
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
        # v2.0 降噪逻辑：只标高价值商品 + 刷新按钮，跳过/低分杂件不打标签，画面清爽！
        self.assertGreaterEqual(len(payload["markers"]), 2)
        self.assertLessEqual(len(payload["markers"]), 4)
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
        self.assertGreaterEqual(len(hud_payload["markers"]), 1)
        self.assertLessEqual(len(hud_payload["markers"]), 2)
        self.assertTrue(any(m["style"] == "star_gold" for m in hud_payload["markers"]))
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
        # v2.0 核心理念：常规核心大件置顶，古董装作为可选补充放下方！
        self.assertEqual(trees[0].get("category"), "standard", "常规核心大件树应置顶展示")
        # 固定推荐树不再随商店乱跳：只要求已命中的核心装在固定树中亮起金色追溯高亮！
        self.assertTrue(any(t["has_shop_hit"] and t["category"] == "standard" for t in trees), f"固定核心合成树未高亮当前商店在售件: {trees}")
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

        # 强袭胸甲差钱时应标精确缺口金额与「可钉住」提示（v2.0 拒绝笼统的「差钱/跳过」）
        pl = build_hud_payload_from_scan({"shop_items": items, "shop_signals": {}, "shop_eval": ev})
        ac_mk = [m for m in pl["markers"] if m["box"] == items[3]["box"]][0]
        self.assertTrue("差" in ac_mk["label"] and "钉住" in ac_mk["label"], f"应标出精确差额与可钉住: {ac_mk}")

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

    def test_17_inventory_detection_skip_owned_and_left_antique_hud(self) -> None:
        """验证装备栏双通道检测(GSI含_dc与魔晶 + 底部装备栏图标扫描)、已有装备不标记、以及左侧常驻最适配古董面板渲染。"""
        from advisor.gsi import parse_gsi_payload
        from advisor.hud_overlay import LeftAntiqueHud, render_left_antique_canvas
        from advisor.knowledge import EXTRA_BASE_MATERIALS, EXTRA_SHOP_ITEMS

        # 1) GSI 自定义 _dc 后缀 + 已吸收阿哈利姆魔晶检测 + owned_counts
        known_m = set(self.data["materials"].keys()) | set(EXTRA_SHOP_ITEMS.keys()) | set(EXTRA_BASE_MATERIALS.keys())
        known_aq = {a["slug"] for a in self.data["antiques"]}
        parsed = parse_gsi_payload(
            payload={
                "hero": {"name": "npc_dota_hero_sniper", "level": 18, "aghanims_shard": True},
                "items": {
                    "slot0": {"name": "item_ballista_dc"},
                    "slot1": {"name": "item_greater_crit"},
                    "slot2": {"name": "item_satanic"},
                },
            },
            known_hero_ids=set(self.data["heroes"].keys()),
            known_material_ids=known_m,
            known_antique_slugs=known_aq,
        )
        self.assertIn("ballista", parsed["owned_antiques"])
        self.assertIn("daedalus", parsed["owned_materials"])
        self.assertIn("satanic", parsed["owned_materials"])
        self.assertIn("aghanims-shard", parsed["owned_materials"])
        self.assertTrue(parsed["has_items_snapshot"])

        # 2) 商店中刷出已拥有的装备（阿哈利姆魔晶、撒旦之邪力、弩炮、代达罗斯之殇）必须标为 already_owned 且 HUD 零标记！
        shop_items = [
            {"slot_label": "货位1", "kind": "extra_item", "id": "aghanims-shard", "name": "阿哈利姆魔晶", "box": [220, 260, 68, 50]},
            {"slot_label": "货位2", "kind": "extra_item", "id": "satanic", "name": "撒旦之邪力", "box": [1730, 440, 68, 50]},
            {"slot_label": "货位3", "kind": "antique", "id": "ballista", "name": "弩炮", "box": [860, 260, 68, 50]},
            {"slot_label": "货位4", "kind": "material", "id": "blade-of-alacrity", "name": "欢欣之刃", "box": [1320, 390, 68, 50]},
        ]
        ev = self.engine.evaluate_shop(
            shop_items=shop_items,
            my_hero_id="sniper",
            ally_hero_ids=["sniper", "shredder", "lina", "crystal_maiden"],
            difficulty="buffoon",
            current_gold=4600,
            act=2,
            owned_materials=["aghanims-shard", "satanic", "ballista", "daedalus"],
        )
        by_id = {it["id"]: it for it in ev["items"]}
        for owned_id in ("aghanims-shard", "satanic", "ballista"):
            self.assertTrue(by_id[owned_id]["already_owned"], f"已拥有的 {owned_id} 必须标记为 already_owned")
            self.assertEqual(by_id[owned_id]["action_code"], "already_owned")
        self.assertFalse(by_id["blade-of-alacrity"]["already_owned"])

        pl = build_hud_payload_from_scan({"shop_items": shop_items, "shop_signals": {}, "shop_eval": ev})
        self.assertIsNotNone(pl)
        # 4 件商品里前 3 件已有，HUD 应只为未拥有的第 4 件画标记！
        self.assertEqual(len(pl["markers"]), 1, f"已拥有的 3 件装备绝不能在商店 HUD 上打标: {pl['markers']}")
        self.assertEqual(pl["markers"][0]["box"], [1320, 390, 68, 50])

        # 3) 底部装备栏视觉图标检测：在 1280x720 画面底部槽位贴入真实官方图标验证自动识别
        H, W = 720, 1280
        syn = np.full((H, W, 3), (18, 22, 30), dtype=np.uint8)
        items_dir = self.client.item_icon_dir
        daed_p = items_dir / "extra_item__daedalus.png"
        bal_p = items_dir / "antique__ballista.png"
        if daed_p.exists() and bal_p.exists():
            ic1 = cv2.imdecode(np.fromfile(str(daed_p), dtype=np.uint8), cv2.IMREAD_COLOR)
            ic2 = cv2.imdecode(np.fromfile(str(bal_p), dtype=np.uint8), cv2.IMREAD_COLOR)
            # slot[0,0] 与 slot[0,1] 精确坐标
            x0, x1 = int(W * 0.574), int(W * 0.608)
            y0, y1 = int(H * 0.870), int(H * 0.919)
            syn[y0:y1, x0:x1] = cv2.resize(ic1, (x1 - x0, y1 - y0))
            x2, x3 = int(W * 0.610), int(W * 0.644)
            syn[y0:y1, x2:x3] = cv2.resize(ic2, (x3 - x2, y1 - y0))
            self.recognizer._load_templates()
            inv_hits = self.recognizer._detect_inventory_items(syn)
            hit_ids = {h["id"] for h in inv_hits}
            self.assertIn("daedalus", hit_ids, f"底部装备栏未检出代达罗斯之殇: {inv_hits}")
            self.assertIn("ballista", hit_ids, f"底部装备栏未检出弩炮: {inv_hits}")

        # 4) 左侧常驻「最适配古董」面板数据构建 + 离屏渲染 + Win32 窗体校验
        pdata = self.engine.build_left_antique_panel(
            my_hero_id="sniper",
            ally_hero_ids=["sniper", "shredder", "lina", "crystal_maiden"],
            difficulty="buffoon",
            owned_materials=["ballista", "daedalus", "sange", "desolator"],
            act=2,
        )
        self.assertGreaterEqual(len(pdata["antiques"]), 3)
        self.assertEqual(pdata["owned_count"], 4)
        self.assertTrue(any(a["slug"] == "ballista" and a["owned"] for a in pdata["antiques"]))
        left_img = render_left_antique_canvas(pdata, screen_h=1440)
        self.assertEqual(left_img.mode, "RGBA")
        self.assertGreater(int((np.array(left_img)[:, :, 3] > 200).sum()), 35000)

        lhud = LeftAntiqueHud()
        lhud.set_enabled(True, panel_data=pdata)
        lhud.set_enabled(False)
        lhud.stop()

    def test_18_auto_exit_on_dota2_close(self) -> None:
        """验证退出 Dota 2 自动关闭机制：未启动游戏前不误退，检测到游戏运行后再退出时自动触发安全退出。"""
        import threading
        import time
        from app import Dota2AutoExitWatcher, is_dota2_running

        # 校验 Win32 进程快照函数无报错返回 bool
        self.assertIsInstance(is_dota2_running(), bool)

        # 模拟生命周期：未启动(False, False) -> 游戏中(True, True) -> 已退出(False, False)
        seq = iter([False, False, True, True, False, False, False])
        exited = threading.Event()
        w = Dota2AutoExitWatcher(
            on_exit=exited.set,
            check_fn=lambda: next(seq, False),
            poll_interval=0.03,
            miss_threshold=2,
        )
        w.start()
        self.assertTrue(exited.wait(timeout=2.0), "检测到 Dota 2 退出后应自动触发关闭回调")
        self.assertTrue(w.seen_dota)
        w.stop()

        # 模拟从未启动过 Dota 2：绝不应误关闭
        exited2 = threading.Event()
        w2 = Dota2AutoExitWatcher(
            on_exit=exited2.set,
            check_fn=lambda: False,
            poll_interval=0.03,
            miss_threshold=2,
        )
        w2.start()
        time.sleep(0.15)
        self.assertFalse(exited2.is_set(), "未启动过 Dota 2 时绝不能误关闭助手")
        w2.stop()

    def test_19_special_builds_pregame_and_recommendation_sync(self) -> None:
        """验证迷乱图鉴特殊配装库接入开局前抉择，并联动提升核心纪念品、核心古董、核心大件、左侧古董面板与商店合成树推荐。"""
        from advisor.knowledge import SPECIAL_BUILDS

        # 1) 覆盖 19 位迷乱图鉴热门英雄且每条配装的纪念品 ID 均可解析到中文名
        self.assertGreaterEqual(len(SPECIAL_BUILDS), 19)
        sv_ids_valid = {s["id"] for s in self.data["souvenirs"]}
        aq_slugs_valid = {a["slug"] for a in self.data["antiques"]}
        for hid, blist in SPECIAL_BUILDS.items():
            self.assertIn(hid, self.data["heroes"], f"未知英雄: {hid}")
            for b in blist:
                for sid in b.get("core_souvenirs") or []:
                    self.assertIn(sid, sv_ids_valid, f"无效纪念品 ID: {sid} in {b['id']}")
                for asl in b.get("core_antiques") or []:
                    self.assertIn(asl, aq_slugs_valid, f"无效古董 slug: {asl} in {b['id']}")

        # 2) 巨魔战将锁定「0CD 呼啦圈」特殊配装后：流派切冷却、法术棱镜/阿哈利姆神杖/奥约麦酒得分显著拉高
        res_base = self.engine.analyze(
            my_hero_id="troll_warlord",
            ally_hero_ids=["troll_warlord", "axe", "lina", "crystal_maiden"],
            difficulty="buffoon",
        )
        self.assertGreaterEqual(len(res_base["special_builds"]["options"]), 2)
        self.assertEqual(res_base["special_builds"]["selected_id"], "")

        res_sb = self.engine.analyze(
            my_hero_id="troll_warlord",
            ally_hero_ids=["troll_warlord", "axe", "lina", "crystal_maiden"],
            difficulty="buffoon",
            special_build_id="troll_0cd_axes",
        )
        self.assertEqual(res_sb["special_builds"]["selected_id"], "troll_0cd_axes")
        self.assertEqual(res_sb["routes"]["selected"], "cooldown")
        top_aq_slugs = [a["slug"] for a in res_sb["antiques_plan"]["recommended"][:3]]
        self.assertIn("spell-prism", top_aq_slugs, f"锁定 0CD 飞斧巨魔后法术棱镜应冲进前3古董: {top_aq_slugs}")

        # 3) 商店与左侧古董面板联动校验（阿哈利姆神杖应标「套路必买」，左侧古董面板显示套路标签）
        sev = self.engine.evaluate_shop(
            shop_items=[
                {"slot_label": "1", "kind": "extra_item", "id": "ultimate-scepter", "name": "阿哈利姆神杖", "price": 4200},
                {"slot_label": "2", "kind": "antique", "id": "spell-prism", "name": "法术棱镜", "price": 3200},
            ],
            my_hero_id="troll_warlord",
            ally_hero_ids=["troll_warlord"],
            difficulty="buffoon",
            current_gold=5500,
            act=2,
            special_build_id="troll_0cd_axes",
        )
        scep = next(it for it in sev["items"] if it["id"] == "ultimate-scepter")
        self.assertEqual(scep["item_badge"], "套路必买")
        self.assertGreaterEqual(scep["score"], 90.0)

        pdata = self.engine.build_left_antique_panel(
            my_hero_id="troll_warlord",
            special_build_id="troll_0cd_axes",
        )
        self.assertEqual(pdata["route_short"], "冷却融王")
        self.assertIn("spell-prism", [a["slug"] for a in pdata["antiques"][:3]])

    def test_20_three_million_match_strategy_rules(self) -> None:
        """验证 BV1YJCiz7EKX 三百万局数据策略全面生效：分阶段刷新纪律、强化升级器必买、分幕特惠校准、高胜率异常纪念品、防货架污染与300万局铁律手册。"""
        # 1) 分阶段付费刷新纪律：一幕与二幕严控付费刷新（返回 hold_save），免费刷新照常使用，三幕放开付费刷新（reroll_yes）
        for act_early in (1, 2):
            ev_early = self.engine.evaluate_shop(
                shop_items=[{"kind": "material", "id": "aether-lens", "name": "以太透镜"}],
                my_hero_id="gyrocopter",
                ally_hero_ids=["gyrocopter"],
                difficulty="buffoon",
                current_gold=2200,
                free_rerolls=0,
                reroll_cost=100,
                act=act_early,
            )
            self.assertEqual(
                ev_early["reroll_decision"]["decision"],
                "hold_save",
                f"第 {act_early} 幕偏题货架不应建议付费刷新: {ev_early['reroll_decision']}",
            )
        ev_act3 = self.engine.evaluate_shop(
            shop_items=[{"kind": "material", "id": "aether-lens", "name": "以太透镜"}],
            my_hero_id="gyrocopter",
            ally_hero_ids=["gyrocopter"],
            difficulty="buffoon",
            current_gold=2400,
            free_rerolls=0,
            reroll_cost=100,
            act=3,
        )
        self.assertEqual(ev_act3["reroll_decision"]["decision"], "reroll_yes")

        # 2) 强化升级器（跳过掉 8% 胜率）→ 商店必买 S+
        ev_upg = self.engine.evaluate_shop(
            shop_items=[
                {"kind": "augment", "id": "item_dark_carnival_socket_tool_upgrade", "name": "强化升级器", "price": 600},
            ],
            my_hero_id="gyrocopter",
            ally_hero_ids=["gyrocopter"],
            difficulty="buffoon",
            current_gold=2000,
            act=2,
        )
        upg_it = ev_upg["items"][0]
        self.assertGreaterEqual(upg_it["score"], 92.0)
        self.assertEqual(upg_it["action_code"], "must_buy")
        self.assertIn("-8%", upg_it["item_badge"])

        # 3) 限时特惠分幕校准：一幕常规特惠（如洞察烟斗）明显低于三幕，而一幕魔晶依然保持高分必买
        ev_lto1 = self.engine.evaluate_shop(
            shop_items=[
                {"kind": "extra_item", "id": "pipe-of-insight", "name": "洞察烟斗", "price": 2900},
                {"kind": "extra_item", "id": "aghanims-shard", "name": "阿哈利姆魔晶", "price": 1400},
            ],
            my_hero_id="gyrocopter",
            ally_hero_ids=["gyrocopter", "shredder", "lina", "crystal_maiden"],
            difficulty="clown",
            current_gold=3500,
            act=1,
            lives_left=2,
        )
        ev_lto3 = self.engine.evaluate_shop(
            shop_items=[
                {"kind": "extra_item", "id": "pipe-of-insight", "name": "洞察烟斗", "price": 2900},
            ],
            my_hero_id="gyrocopter",
            ally_hero_ids=["gyrocopter", "shredder", "lina", "crystal_maiden"],
            difficulty="clown",
            current_gold=3500,
            act=3,
            lives_left=2,
        )
        self.assertLess(ev_lto1["items"][0]["score"], ev_lto3["items"][0]["score"] - 12.0, "一幕常规特惠应显著低于三幕")
        self.assertGreaterEqual(ev_lto1["items"][1]["score"], 80.0, "一幕魔晶应维持高分推荐")

        # 4) 300万局数据异常神件纪念品：伐木机+巫毒杖(+25%)、斧王/军团+瑞格沃的背甲(+18%)、火枪+训练瞄准镜(97.0k)
        ev_timber = self.engine.evaluate_choices(
            candidates=[{"slot_label": "左卡", "kind": "souvenir", "id": "item_dark_carnival_relic_death_ward", "name": "巫毒杖"}],
            my_hero_id="shredder",
            ally_hero_ids=["shredder", "largo", "legion_commander", "muerta"],
            difficulty="jester",
        )
        self.assertGreaterEqual(ev_timber["choices"][0]["score"], 82.0)
        self.assertTrue(any("+25%" in r for r in ev_timber["choices"][0]["reasons"]))

        ev_axe = self.engine.evaluate_choices(
            candidates=[{"slot_label": "左卡", "kind": "souvenir", "id": "item_dark_carnival_relic_bristleback", "name": "瑞格沃的背甲"}],
            my_hero_id="axe",
            ally_hero_ids=["axe", "largo", "shredder", "muerta"],
            difficulty="jester",
        )
        self.assertGreaterEqual(ev_axe["choices"][0]["score"], 82.0)
        self.assertTrue(any("+18%" in r for r in ev_axe["choices"][0]["reasons"]))

        ev_sniper = self.engine.evaluate_choices(
            candidates=[{"slot_label": "左卡", "kind": "souvenir", "id": "item_dark_carnival_relic_training_scope", "name": "训练瞄准镜"}],
            my_hero_id="sniper",
            ally_hero_ids=["sniper", "largo", "legion_commander", "shredder"],
            difficulty="jester",
        )
        self.assertGreaterEqual(ev_sniper["choices"][0]["score"], 90.0)
        self.assertTrue(any("97.0k" in r for r in ev_sniper["choices"][0]["reasons"]))

        # 5) 防货架污染：手头已有多个未成型散件时，新开第 3+ 个无关大件散件应触发防污染降权；补齐手头半成品则触发「锁池×4」加分
        ev_clean = self.engine.evaluate_shop(
            shop_items=[{"kind": "material", "id": "mithril-hammer", "name": "秘银锤"}],
            my_hero_id="gyrocopter",
            ally_hero_ids=["gyrocopter"],
            difficulty="buffoon",
            current_gold=2600,
            act=2,
            owned_materials=[],
        )
        ev_flood = self.engine.evaluate_shop(
            shop_items=[{"kind": "material", "id": "mithril-hammer", "name": "秘银锤"}],
            my_hero_id="gyrocopter",
            ally_hero_ids=["gyrocopter"],
            difficulty="buffoon",
            current_gold=2600,
            act=2,
            owned_materials=["band-of-elvenskin", "ring-of-health", "cloak"],
        )
        self.assertLess(ev_flood["items"][0]["score"], ev_clean["items"][0]["score"], "同时囤多件未成型散件时开新坑应触发防货架污染降权")
        self.assertTrue(any("防货架污染" in r for r in ev_flood["items"][0]["reasons"]))

        # 6) analyze() 返回完整 300 万局铁律手册（economy_rules / npc_take / npc_skip / stage_warnings / meta_comp）
        an = self.engine.analyze("shredder", ["largo", "legion_commander", "shredder", "muerta"], difficulty="jester")
        pb = an.get("playbook") or {}
        self.assertGreaterEqual(len(pb.get("economy_rules") or []), 5)
        self.assertGreaterEqual(len(pb.get("npc_take") or []), 4)
        self.assertGreaterEqual(len(pb.get("npc_skip") or []), 3)
        self.assertIn("act2", pb.get("stage_warnings") or {})

    def test_21_all_20_heroes_3m_meta_and_synergies(self) -> None:
        """验证全 20 位活跃英雄 300 万局专属策略库完整性、实时双纪念品组合触发、专属高胜率装与钉住建议、以及绝配队友提示。"""
        from advisor.hero_meta import HERO_META_3M
        from advisor.knowledge import EXTRA_SHOP_ITEMS

        self.assertEqual(len(HERO_META_3M), 20)
        sv_ids = {s["id"] for s in self.data["souvenirs"]}
        valid_items = set(EXTRA_SHOP_ITEMS.keys()) | set(self.data["materials"].keys()) | {a["slug"] for a in self.data["antiques"]}
        for hid, hm in HERO_META_3M.items():
            self.assertIn(hid, self.data["heroes"])
            self.assertEqual(len(hm["top_souvenirs"]), 5, f"{hid} 应有 5 个开局最高胜率纪念品")
            self.assertGreaterEqual(len(hm["top_pairs"]), 2)
            self.assertEqual(len(hm["top_items"]), 6)
            for s in hm["top_souvenirs"]:
                self.assertIn(s["id"], sv_ids)
            for p in hm["top_pairs"]:
                self.assertIn(p["s1"], sv_ids)
                self.assertIn(p["s2"], sv_ids)
            for it in hm["top_items"]:
                self.assertIn(it["id"], valid_items)

        # 1) 实时双纪念品神级组合：琼英碧灵已持有美杜莎宝石时，三选一刷出幽冥行者披风触发 91% 胜率 S+ 强推！
        p0 = HERO_META_3M["muerta"]["top_pairs"][0]
        ev_pair = self.engine.evaluate_choices(
            candidates=[{"slot_label": "左卡", "kind": "souvenir", "id": p0["s2"], "name": "pair_target"}],
            my_hero_id="muerta",
            ally_hero_ids=["muerta", "largo", "legion_commander", "shredder"],
            difficulty="jester",
            owned_souvenirs=[p0["s1"]],
        )
        self.assertGreaterEqual(ev_pair["choices"][0]["score"], 95.0)
        self.assertTrue(any("神级双件" in r and "91%" in r for r in ev_pair["choices"][0]["reasons"]))

        # 2) 开局最高胜率纪念品加权：冰女 Top1 (+32.1%) 与 玛西 Top1 (+33.9%) 均达 S 级
        cm_top1 = HERO_META_3M["crystal_maiden"]["top_souvenirs"][0]["id"]
        ev_cm = self.engine.evaluate_choices(
            candidates=[{"slot_label": "中卡", "kind": "souvenir", "id": cm_top1, "name": "cm_top1"}],
            my_hero_id="crystal_maiden",
            ally_hero_ids=["crystal_maiden", "largo"],
            difficulty="jester",
        )
        self.assertGreaterEqual(ev_cm["choices"][0]["score"], 82.0)
        self.assertTrue(any("300万局开局Top1" in r for r in ev_cm["choices"][0]["reasons"]))

        # 3) 本英雄高胜率神装 + 专属钉住(Pin)推荐：飞机差钱买不起 A杖(4200金) 时明确推荐钉住 (+12.0%)；琼英买帕拉斯玛(82%胜率) S+ 必买
        ev_pin = self.engine.evaluate_shop(
            shop_items=[{"kind": "extra_item", "id": "ultimate-scepter", "name": "阿哈利姆神杖", "price": 4200}],
            my_hero_id="gyrocopter",
            ally_hero_ids=["gyrocopter", "largo"],
            difficulty="jester",
            current_gold=1800,
            act=2,
        )
        self.assertIn("推荐钉住", ev_pin["items"][0]["action_tag"])
        self.assertIn("+12.0%", ev_pin["items"][0]["action_tag"])

        ev_parasma = self.engine.evaluate_shop(
            shop_items=[{"kind": "extra_item", "id": "parasma", "name": "帕拉斯玛（圣斧）", "price": 5975}],
            my_hero_id="muerta",
            ally_hero_ids=["muerta", "largo"],
            difficulty="jester",
            current_gold=7000,
            act=3,
        )
        self.assertGreaterEqual(ev_parasma["items"][0]["score"], 90.0)
        self.assertTrue(any("82%" in r for r in ev_parasma["items"][0]["reasons"]))

        # 4) analyze() 返回完整中文 hero_meta 与绝配队友提示（飞机 + 朗戈 +16.5%）
        an_gyro = self.engine.analyze("gyrocopter", ["gyrocopter", "largo", "venomancer", "mirana"], difficulty="jester")
        self.assertIsNotNone(an_gyro.get("hero_meta"))
        self.assertEqual(an_gyro["hero_meta"]["win_rate"], "48%")
        self.assertTrue(any("绝配队友" in n and "+16.5%" in n for n in an_gyro["squad_analysis"]["tactical_notes"]))

    def test_22_new_heroes_bex_dawnbreaker_and_patch_dec10(self) -> None:
        """验证 2026-12-10 新英雄（贝格至友 Bex & Bogg、破晓辰星 Dawnbreaker）、31 英雄图鉴、4 件新古董、本地头像端点与 GSI 映射。"""
        from advisor.gsi import parse_gsi_payload
        from advisor.knowledge import EXTRA_BASE_MATERIALS, EXTRA_SHOP_ITEMS

        # 1) 全量 31 英雄 + 186 纪念品 + 31 古董 + 600+ 强化
        self.assertEqual(len(self.data["heroes"]), 31)
        self.assertGreaterEqual(len(self.data["souvenirs"]), 186)
        self.assertGreaterEqual(len(self.data["antiques"]), 31)
        self.assertGreaterEqual(len(self.data["augments"]), 600)
        for hid in ("bex", "dawnbreaker"):
            self.assertIn(hid, self.data["heroes"])
            self.assertTrue((self.client.portrait_dir / f"{hid}.png").exists(), f"缺少新英雄头像: {hid}")
            self.assertTrue((self.client.icon_dir / f"{hid}.png").exists(), f"缺少新英雄小图标: {hid}")

        # 2) 4 件新古董图标与配方完整性
        aq_slugs = {a["slug"] for a in self.data["antiques"]}
        for new_aq in ("apex", "arcanists-armor", "vermillion-robe", "vindicators-axe"):
            self.assertIn(new_aq, aq_slugs)
            self.assertTrue((self.client.item_icon_dir / f"antique__{new_aq}.png").exists(), f"缺少新古董图标: {new_aq}")

        # 3) 贝格至友 & 破晓辰星完整构筑分析 + 局前特殊配装联动 + 商店评价 + 左侧古董面板
        an_bex = self.engine.analyze(
            my_hero_id="bex",
            ally_hero_ids=["bex", "dawnbreaker", "largo", "muerta"],
            difficulty="puppet_king",
            special_build_id="bex_endless_howling_mass",
        )
        self.assertEqual(an_bex["my_hero"]["name_zh"], "贝格至友")
        self.assertEqual(an_bex["special_builds"]["selected_id"], "bex_endless_howling_mass")
        self.assertGreaterEqual(len(an_bex["special_builds"]["options"]), 2)
        self.assertTrue(any(s["id"] == "item_dark_carnival_relic_engorgers_orb" for s in an_bex["core_souvenirs"][:5]))

        an_db = self.engine.analyze(
            my_hero_id="dawnbreaker",
            ally_hero_ids=["dawnbreaker", "bex", "largo", "muerta"],
            difficulty="puppet_king",
            special_build_id="db_pulsar_8_hammers",
        )
        self.assertEqual(an_db["my_hero"]["name_zh"], "破晓辰星")
        self.assertEqual(an_db["special_builds"]["selected_id"], "db_pulsar_8_hammers")
        self.assertTrue(any(s["id"] == "item_dark_carnival_relic_pulsar_explosion" for s in an_db["core_souvenirs"][:5]))
        self.assertTrue(any(a["slug"] == "vermillion-robe" for a in an_db["antiques_plan"]["recommended"][:5]))

        # 4) GSI 解析新英雄与新古董
        known_m = set(self.data["materials"].keys()) | set(EXTRA_SHOP_ITEMS.keys()) | set(EXTRA_BASE_MATERIALS.keys())
        parsed_bex = parse_gsi_payload(
            payload={
                "hero": {"name": "npc_dota_hero_bex", "level": 14},
                "items": {
                    "slot0": {"name": "item_dc_arcanists_armor"},
                    "slot1": {"name": "item_dc_apex"},
                    "slot2": {"name": "item_devastator"},
                },
            },
            known_hero_ids=set(self.data["heroes"].keys()),
            known_material_ids=known_m,
            known_antique_slugs=aq_slugs,
        )
        self.assertEqual(parsed_bex["hero_id"], "bex")
        self.assertIn("arcanists-armor", parsed_bex["owned_antiques"])
        self.assertIn("apex", parsed_bex["owned_antiques"])
        self.assertIn("parasma", parsed_bex["owned_materials"])

        # 5) Flask 本地头像路由返回 200
        hub = EventHub()
        state = {"last_share_summary": "", "last_scan": None, "last_analysis": None, "current_context": {}}
        app = create_app(self.client, self.engine, self.recognizer, hub, overlay_mode=False, state=state)
        tc = app.test_client()
        for p in ("/api/portraits/portrait/bex.png", "/api/portraits/portrait/dawnbreaker.png"):
            resp = tc.get(p)
            self.assertEqual(resp.status_code, 200)
            self.assertGreater(len(resp.data), 500)

    def test_23_v2_core_build_clean_shop_and_scene_separation(self) -> None:
        """验证 v2.0 四大重构：全31英雄四位一体构筑档案、常规核心优先于古董、商店清晰分组与降噪HUD、左侧道中构筑面板渲染。"""
        # 1) 全 31 位英雄均具备完整「核心常规装 + 纪念品 + 强化 + 四阶段道中路线」
        for hid in self.data["heroes"].keys():
            a = self.engine.analyze(hid, [hid], difficulty="jester", act=2)
            hp = a.get("hero_build_profile")
            self.assertIsNotNone(hp, f"{hid} 缺少 hero_build_profile")
            self.assertGreaterEqual(len(hp["core_items"]), 4, f"{hid} 核心常规装不足")
            self.assertTrue(hp["core_souvenirs"]["exclusive"] or hp["core_souvenirs"]["shared"], f"{hid} 缺少核心纪念品")
            self.assertTrue(hp["core_augments"]["skills"], f"{hid} 缺少核心技能强化")
            plan = hp["mid_run_plan"]
            for stage_k in ("act1", "act2", "act3", "boss"):
                self.assertTrue(plan.get(stage_k), f"{hid} 缺少 {stage_k} 道中路线")

        # 2) 商店清晰分组（shop_groups）+ 预算透明（budget_summary）+ 降噪 HUD 不标「跳过」杂件
        shop_items = [
            {"slot_label": "货位1", "kind": "extra_item", "id": "black-king-bar", "name": "黑皇杖", "price": 2000, "box": [200, 200, 80, 60]},
            {"slot_label": "货位2", "kind": "material", "id": "ring-of-regen", "name": "回复戒指", "price": 200, "box": [320, 200, 80, 60]},
            {"slot_label": "货位3", "kind": "extra_item", "id": "daedalus", "name": "代达罗斯之殇", "price": 4500, "box": [440, 200, 80, 60]},
        ]
        sev = self.engine.evaluate_shop(
            shop_items=shop_items,
            my_hero_id="sniper",
            ally_hero_ids=["sniper", "axe", "crystal_maiden", "kunkka"],
            difficulty="jester",
            current_gold=3000,
            act=2,
        )
        self.assertIn("shop_groups", sev)
        self.assertIn("budget_summary", sev)
        self.assertEqual(sev["budget_summary"]["buyback_reserve"], sev["strict_buyback"])
        pl = build_hud_payload_from_scan({"shop_items": shop_items, "shop_signals": {}, "shop_eval": sev})
        self.assertIsNotNone(pl)
        self.assertIn("[🛒 商店", pl["banner"]["title"])
        self.assertFalse(any(m["style"] == "muted_skip" for m in pl["markers"]), "商店原位不应再贴杂乱的跳过标")

        # 3) 左侧常驻「道中构筑面板」成功渲染（含核心装 + 纪念品 + 强化 + 道中要点）
        from advisor.hud_overlay import render_left_antique_canvas
        lp = self.engine.build_left_antique_panel("dawnbreaker", ["dawnbreaker"], act=2)
        self.assertTrue(lp.get("core_items"))
        self.assertTrue(lp.get("mid_run_tip"))
        img_left = render_left_antique_canvas(lp, screen_h=1080)
        self.assertEqual(img_left.mode, "RGBA")
        self.assertGreater(img_left.height, 260)

        # 4) 右侧核心合成树锁定不随商店货架刷新而乱跳！
        shelf_a = [{"slot_label": "货位1", "kind": "extra_item", "id": "shivas-guard", "name": "希瓦的守护", "price": 4500, "box": [200, 200, 80, 60]}]
        shelf_b = [{"slot_label": "货位1", "kind": "extra_item", "id": "bloodstone", "name": "血精石", "price": 4400, "box": [200, 200, 80, 60]}]
        sev_a = self.engine.evaluate_shop(shop_items=shelf_a, my_hero_id="sniper", ally_hero_ids=["sniper"], current_gold=3000, act=2)
        sev_b = self.engine.evaluate_shop(shop_items=shelf_b, my_hero_id="sniper", ally_hero_ids=["sniper"], current_gold=3000, act=2)
        ids_a = [t["id"] for t in sev_a["crafting_trees"]]
        ids_b = [t["id"] for t in sev_b["crafting_trees"]]
        self.assertEqual(ids_a, ids_b, f"右侧推荐核心装不应随商店货架变化而乱跳: {ids_a} vs {ids_b}")

        # 5) 深度强化认知：强化升级器/增幅器/复制器高分，邪异-移速避坑，物理核-智力安全可接
        aug_cands = [
            {"slot_label": "左卡", "kind": "augment", "id": "item_dark_carnival_socket_tool_upgrade", "name": "强化升级器"},
            {"slot_label": "中卡", "kind": "augment", "id": "item_dark_carnival_affix_eldritch_move_speed", "name": "邪异 · 移动速度"},
            {"slot_label": "右卡", "kind": "augment", "id": "item_dark_carnival_affix_eldritch_intellect", "name": "邪异 · 智力"},
        ]
        cev = self.engine.evaluate_choices(candidates=aug_cands, my_hero_id="sniper", ally_hero_ids=["sniper"], difficulty="jester", act=2)
        by_id = {c["id"]: c for c in cev["choices"]}
        self.assertGreaterEqual(by_id["item_dark_carnival_socket_tool_upgrade"]["score"], 92.0)
        self.assertLessEqual(by_id["item_dark_carnival_affix_eldritch_move_speed"]["score"], 35.0, "-移速邪异必须判为避坑")
        self.assertGreaterEqual(by_id["item_dark_carnival_affix_eldritch_intellect"]["score"], 72.0, "物理核-智力邪异应判为安全可接")

    def test_24_first_souvenir_route_lock(self) -> None:
        """验证首件纪念品定路线：选完第1件纪念品后，后续核心装备、右侧固定树、强化、协同纪念品、左侧面板全围绕其构筑。"""
        # 1) 狙击手拿「训练瞄准镜」→ 锁定「大招暗杀流」（玲珑心核心）
        a_scope = self.engine.analyze("sniper", ["sniper"], owned_souvenirs=["item_dark_carnival_relic_training_scope"])
        hp_scope = a_scope["hero_build_profile"]
        self.assertIsNotNone(hp_scope["active_souvenir_route"])
        self.assertEqual(hp_scope["active_souvenir_route"]["route_name"], "大招暗杀流")
        self.assertEqual(hp_scope["core_items"][0]["id"], "octarine-core")
        sev_scope = self.engine.evaluate_shop(
            shop_items=[{"slot_label": "货位1", "kind": "extra_item", "id": "octarine-core", "name": "玲珑心", "price": 3000}],
            my_hero_id="sniper", ally_hero_ids=["sniper"],
            owned_souvenirs=["item_dark_carnival_relic_training_scope"], current_gold=4000, act=2,
        )
        self.assertEqual(sev_scope["crafting_trees"][0]["id"], "octarine-core")

        # 2) 同英雄狙击手拿「弹鼓」→ 锁定「极速平A机枪流」（雷锤/大炮核心）
        a_drum = self.engine.analyze("sniper", ["sniper"], owned_souvenirs=["item_dark_carnival_relic_drum_magazine"])
        hp_drum = a_drum["hero_build_profile"]
        self.assertEqual(hp_drum["active_souvenir_route"]["route_name"], "极速平A机枪流")
        self.assertEqual(hp_drum["core_items"][0]["id"], "mjollnir")
        sev_drum = self.engine.evaluate_shop(
            shop_items=[{"slot_label": "货位1", "kind": "extra_item", "id": "mjollnir", "name": "雷神之锤", "price": 3000}],
            my_hero_id="sniper", ally_hero_ids=["sniper"],
            owned_souvenirs=["item_dark_carnival_relic_drum_magazine"], current_gold=4000, act=2,
        )
        self.assertEqual(sev_drum["crafting_trees"][0]["id"], "mjollnir")

        # 3) 巨魔拿「戏法短斧」→ 锁定「0CD呼啦圈飞斧流」（玲珑心核心）
        a_troll = self.engine.analyze("troll_warlord", ["troll_warlord"], owned_souvenirs=["item_dark_carnival_relic_trick_hatchets"])
        self.assertEqual(a_troll["hero_build_profile"]["active_souvenir_route"]["route_name"], "0CD呼啦圈飞斧流")
        self.assertEqual(a_troll["hero_build_profile"]["core_items"][0]["id"], "octarine-core")

        # 4) 左侧常驻面板同步展示已定路线名，且开局未选时提供快捷首件列表
        lp = self.engine.build_left_antique_panel("sniper", ["sniper"], owned_souvenirs=["item_dark_carnival_relic_training_scope"])
        self.assertEqual(lp["route_short"], "大招暗杀流")
        self.assertGreaterEqual(len(hp_scope["starter_souvenirs"]), 4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
