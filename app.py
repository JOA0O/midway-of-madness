"""Dota 2 迷乱奇境（Midway of Madness）PvE 构筑与三选一实时决策助手 — 主程序入口。

运行方式：
- 默认（桌面置顶悬浮窗 + 本地副屏网页）：`python app.py`
- 仅副屏网页模式（无悬浮窗）：`python app.py --web-only`
- 自定义端口：`python app.py --port 17421`
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import queue
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path
from typing import Any, Dict, List, Optional

from advisor.paths import APP_DIR as ROOT_DIR, WEB_DIR, get_data_dir, seed_bundled_data

DATA_DIR = get_data_dir()
seed_bundled_data(DATA_DIR)

# 当通过桌面快捷方式使用 pythonw.exe 或无控制台 EXE 启动时，sys.stdout / sys.stderr 为 None，
# 重定向至本地日志文件避免 Flask/Werkzeug 日志写入报错。
if sys.stdout is None or sys.stderr is None:
    _log_dir = DATA_DIR
    _log_dir.mkdir(parents=True, exist_ok=True)
    _log_fp = open(_log_dir / "app.log", "a", encoding="utf-8", buffering=1)
    if sys.stdout is None:
        sys.stdout = _log_fp
    if sys.stderr is None:
        sys.stderr = _log_fp

from flask import Flask, Response, jsonify, request, send_from_directory

from advisor.api_client import MidwayDataClient
from advisor.engine import MidwayAdvisorEngine
from advisor.gsi import get_gsi_install_status, install_gsi_config, parse_gsi_payload
from advisor.hud_overlay import LeftAntiqueHud, TransparentHudOverlay, build_hud_payload_from_scan
from advisor.knowledge import DIFFICULTIES, EXTRA_BASE_MATERIALS, EXTRA_SHOP_ITEMS, ROLE_META, ROUTES
from advisor.overlay import (
    GlobalHotkeyListener,
    OverlayWindowController,
    copy_to_clipboard,
    launch_overlay,
    play_cue,
)
from advisor.vision import MidwayScreenRecognizer, capture_around_cursor, capture_game_screen, load_image_bytes

TIER_ORDER = {"S": 0, "A": 1, "B": 2, "C": 3}


class EventHub:
    """将全局热键触发的截屏结果与提示实时推送给悬浮窗及副屏网页（SSE）。"""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._clients: List[queue.Queue] = []

    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=32)
        with self._lock:
            self._clients.append(q)
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self._lock:
            if q in self._clients:
                self._clients.remove(q)

    def publish(self, event_name: str, data: Any) -> None:
        payload = json.dumps(data, ensure_ascii=False)
        with self._lock:
            dead = []
            for q in self._clients:
                try:
                    q.put_nowait((event_name, payload))
                except queue.Full:
                    dead.append(q)
            for q in dead:
                self._clients.remove(q)


def create_app(
    client: MidwayDataClient,
    engine: MidwayAdvisorEngine,
    recognizer: MidwayScreenRecognizer,
    hub: EventHub,
    overlay_mode: bool,
    state: Dict[str, Any],
    hud: Optional[TransparentHudOverlay] = None,
    left_hud: Optional[LeftAntiqueHud] = None,
) -> Flask:
    app = Flask(__name__, static_folder=str(WEB_DIR), static_url_path="")

    def _sync_left_antique_hud(force_hero_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """根据最新英雄/局势/已检测装备栏，实时刷新屏幕左侧常驻「最适配古董」面板。"""
        cur_ctx = state.get("current_context") or {}
        hid = force_hero_id or cur_ctx.get("my_hero_id")
        if not hid:
            return None
        try:
            panel_data = engine.build_left_antique_panel(
                my_hero_id=hid,
                ally_hero_ids=cur_ctx.get("ally_hero_ids") or [hid],
                difficulty=cur_ctx.get("difficulty") or "clown",
                route=cur_ctx.get("route") or "auto",
                owned_materials=cur_ctx.get("owned_materials") or [],
                owned_souvenirs=cur_ctx.get("owned_souvenirs") or [],
                owned_augments=cur_ctx.get("owned_augments") or [],
                act=int(cur_ctx.get("act") or 1),
                current_gold=int(cur_ctx.get("current_gold") or 1500),
                lives_left=int(cur_ctx.get("lives_left", 2)),
                hp_pct=int(cur_ctx.get("hp_pct") or 100),
                max_antiques=4,
                special_build_id=str(cur_ctx.get("special_build_id") or ""),
            )
            state["left_antique_panel"] = panel_data
            if left_hud is not None and left_hud.enabled:
                left_hud.refresh(panel_data)
            return panel_data
        except Exception:
            return None

    state["sync_left_antique_hud"] = _sync_left_antique_hud

    @app.get("/")
    def index():
        return send_from_directory(WEB_DIR, "index.html")

    @app.get("/api/portraits/<path:subpath>")
    def api_local_portrait(subpath: str):
        return send_from_directory(client.portraits_dir, subpath)

    @app.get("/api/bootstrap")
    def api_bootstrap():
        data = client.get_data()
        heroes = sorted(
            [
                {
                    "id": h["id"],
                    "slug": h["slug"],
                    "name_zh": h["name_zh"],
                    "name_en": h["name_en"],
                    "tier": h.get("tier", "B"),
                    "roles": h.get("roles", []),
                    "roles_zh": [ROLE_META.get(r, {}).get("short", r) for r in h.get("roles", [])],
                    "wave": h.get("wave", "launch"),
                    "unlock_label": h.get("unlock_label", ""),
                    "unlock_cost": h.get("unlock_cost", 0),
                    "image": h.get("portrait_url", ""),
                    "icon": h.get("icon_url", ""),
                }
                for h in data["heroes"].values()
            ],
            key=lambda x: (x["wave"] == "upcoming", TIER_ORDER.get(x["tier"], 9), x["name_zh"]),
        )
        return jsonify({
            "patch": data.get("patch", "7.42a"),
            "counts": {
                "heroes": len(heroes),
                "souvenirs": len(data.get("souvenirs") or []),
                "antiques": len(data.get("antiques") or []),
                "augments": len(data.get("augments") or []),
            },
            "heroes": heroes,
            "difficulties": DIFFICULTIES,
            "routes": [
                {"id": k, "name_zh": v["name_zh"], "blurb_zh": v["blurb_zh"]}
                for k, v in ROUTES.items()
            ],
            "preset_squads": data.get("squads") or [],
            "overlay_mode": overlay_mode,
            "hud_enabled": bool(hud.enabled) if hud else False,
            "left_hud_enabled": bool(left_hud.enabled) if left_hud else False,
            "hud_duration": int(state.get("hud_duration", 18)),
            "gsi_status": get_gsi_install_status(int(state.get("port", 17421))),
            "gsi_live": state.get("gsi_live"),
            "hotkeys": {
                "scan": "] / Alt+S",
                "hover": "' / Alt+H",
                "left_hud": "; / Alt+A",
                "toggle": "[ / Alt+D",
                "copy": "\\ / Alt+C",
                "opacity": "= / Alt+O",
                "clear_hud": "- / Alt+X",
            },
        })

    # ------------------------------------------------------------------
    # Dota 2 官方 Game State Integration (GSI) 接收与一键安装
    # ------------------------------------------------------------------
    @app.post("/api/gsi")
    def api_gsi_receive():
        payload = request.get_json(silent=True) or {}
        data = client.get_data()
        parsed = parse_gsi_payload(
            payload=payload,
            known_hero_ids=set(data["heroes"].keys()),
            known_material_ids=set((data.get("materials") or {}).keys()) | set(EXTRA_SHOP_ITEMS.keys()) | set(EXTRA_BASE_MATERIALS.keys()),
            known_antique_slugs={a["slug"] for a in (data.get("antiques") or [])},
        )
        prev = state.get("gsi_live") or {}
        state["gsi_live"] = parsed

        # 回到 Dota 2 主菜单（无对局状态且无英雄）时自动收起游戏内悬浮层，清空上一局视觉缓存
        if not parsed.get("game_state") and not parsed.get("hero_id"):
            state["visual_owned_materials"] = []
            if hud is not None and hud.visible:
                hud.hide()
            if left_hud is not None and left_hud.visible:
                left_hud.hide()
            return jsonify({"ok": True})

        # 实时同步当前英雄、精确金币、背包散件/成品古董/常规核心装、剩余复活次数与关卡阶段到上下文
        cur_ctx = dict(state.get("current_context") or {})
        prev_hero = cur_ctx.get("my_hero_id")
        if parsed["hero_id"]:
            cur_ctx["my_hero_id"] = parsed["hero_id"]
            if prev_hero and prev_hero != parsed["hero_id"]:
                state["visual_owned_materials"] = []
                cur_ctx["special_build_id"] = ""
        if parsed["gold"] is not None:
            cur_ctx["current_gold"] = parsed["gold"]

        owned_counts = parsed.get("owned_counts") or {}
        if owned_counts:
            gsi_owned: List[str] = []
            for k_it, c_it in owned_counts.items():
                gsi_owned.extend([k_it] * max(1, int(c_it)))
        else:
            gsi_owned = list(dict.fromkeys((parsed["owned_materials"] or []) + (parsed["owned_antiques"] or [])))

        if parsed.get("has_items_snapshot") or gsi_owned:
            # 将 GSI 装备栏与最近一次视觉扫描到的装备栏合并（以各物品最大件数合并，既不丢自定义古董也能同步新买件）
            vis_owned = list(state.get("visual_owned_materials") or [])
            merged_cnt: Dict[str, int] = {}
            for m_id in gsi_owned:
                merged_cnt[m_id] = merged_cnt.get(m_id, 0) + 1
            vis_cnt: Dict[str, int] = {}
            for m_id in vis_owned:
                vis_cnt[m_id] = vis_cnt.get(m_id, 0) + 1
            for m_id, vc in vis_cnt.items():
                if vc > merged_cnt.get(m_id, 0):
                    merged_cnt[m_id] = vc
            merged_list: List[str] = []
            for m_id, mc in merged_cnt.items():
                merged_list.extend([m_id] * mc)
            cur_ctx["owned_materials"] = merged_list

        cur_ctx["act"] = parsed["inferred_act"]
        cur_ctx["lives_left"] = parsed.get("estimated_lives_left", 2)
        cur_ctx["hp_pct"] = parsed.get("hp_pct", 100)
        state["current_context"] = cur_ctx

        # 仅在核心状态变化时通过 SSE 推送给前端并刷新左侧常驻适配古董面板
        sig_keys = ("hero_id", "hero_level", "gold", "owned_materials", "owned_antiques", "inferred_stage", "ability_points", "estimated_lives_left")
        if any(parsed.get(k) != prev.get(k) for k in sig_keys):
            hub.publish("gsi_update", parsed)
            if cur_ctx.get("my_hero_id"):
                _sync_left_antique_hud()

        return jsonify({"ok": True})

    @app.post("/api/left-antique/toggle")
    def api_left_antique_toggle():
        body = request.get_json(silent=True) or {}
        if left_hud is None:
            return jsonify({"ok": True, "left_hud_enabled": False})
        target = bool(body["enabled"]) if "enabled" in body else (not left_hud.enabled)
        panel_data = _sync_left_antique_hud() if target else state.get("left_antique_panel")
        if target and panel_data is None:
            panel_data = {"hero_name": "待选人", "route_short": "", "owned_count": 0, "owned_names": [], "antiques": []}
        enabled = left_hud.set_enabled(target, panel_data=panel_data)
        hub.publish("left_hud_state", {"enabled": enabled})
        return jsonify({"ok": True, "left_hud_enabled": enabled})

    @app.get("/api/gsi/status")
    def api_gsi_status():
        return jsonify({
            "ok": True,
            "status": get_gsi_install_status(int(state.get("port", 17421))),
            "live": state.get("gsi_live"),
        })

    @app.post("/api/gsi/install")
    def api_gsi_install():
        port = int(state.get("port", 17421))
        ok, msg, path = install_gsi_config(port)
        return jsonify({
            "ok": ok,
            "message": msg,
            "cfg_path": path,
            "status": get_gsi_install_status(port),
        })

    def _run_hover_eval(item: Dict[str, Any]) -> Dict[str, Any]:
        cur_ctx = state.get("current_context") or {}
        my_hid = cur_ctx.get("my_hero_id") or "gyrocopter"
        ally_ids = cur_ctx.get("ally_hero_ids") or []
        diff = cur_ctx.get("difficulty") or "clown"
        route = cur_ctx.get("route") or "auto"
        owned_m = cur_ctx.get("owned_materials") or []
        owned_s = cur_ctx.get("owned_souvenirs") or []

        if item["kind"] in ("material", "antique", "extra_item"):
            sev = engine.evaluate_shop(
                shop_items=[item],
                my_hero_id=my_hid,
                ally_hero_ids=ally_ids,
                difficulty=diff,
                route=route,
                current_gold=int(cur_ctx.get("current_gold") or 1500),
                free_rerolls=int(cur_ctx.get("free_rerolls") or 0),
                reroll_cost=int(cur_ctx.get("reroll_cost") or 100),
                act=int(cur_ctx.get("act") or 1),
                owned_materials=owned_m,
                owned_souvenirs=owned_s,
            )
            ev0 = (sev.get("items") or [{}])[0]
            code = ev0.get("action_code", "optional")
            style = "star_gold" if code == "must_buy" else ("star_green" if code == "good_buy" else ("warn_red" if code in ("caution_buy", "hold_buyback") else "muted_skip"))
            targets = ev0.get("craft_targets") or []
            t_str = f" → {targets[0]['name_zh']}" if targets else ""
            return {
                "style": style,
                "title": f"{ev0.get('name_zh', item['name'])} · {ev0.get('grade', 'B')} ({int(round(ev0.get('score', 50)))})",
                "subtitle": f"{ev0.get('action_tag', '')}{t_str}",
                "detail": ev0,
            }
        else:
            cev = engine.evaluate_choices(
                candidates=[item],
                my_hero_id=my_hid,
                ally_hero_ids=ally_ids,
                difficulty=diff,
                route=route,
                owned_materials=owned_m,
                owned_souvenirs=owned_s,
            )
            ev0 = (cev.get("choices") or [{}])[0]
            g = ev0.get("grade", "B")
            style = "star_gold" if g == "S" else ("star_green" if g == "A" else ("info_blue" if g == "B" else "muted_skip"))
            reason0 = (ev0.get("reasons") or [""])[0][:28]
            return {
                "style": style,
                "title": f"{ev0.get('name_zh', item['name'])} · {g} ({int(round(ev0.get('score', 50)))})",
                "subtitle": reason0 or ev0.get("verdict_tag", ""),
                "detail": ev0,
            }

    state["run_hover_eval"] = _run_hover_eval

    @app.post("/api/vision/hover")
    def api_vision_hover():
        try:
            if hud and hud.visible:
                hud.hide()
                time.sleep(0.06)
            bgr, meta = capture_around_cursor()
            hres = recognizer.recognize_hover(bgr)
            if hres["found"] and hres["item"]:
                ev = _run_hover_eval(hres["item"])
                hres["eval"] = ev
                if hud and hud.enabled:
                    hud.show_hover_tooltip(
                        cursor_x=meta["cursor_x"],
                        cursor_y=meta["cursor_y"],
                        title=ev["title"],
                        subtitle=ev["subtitle"],
                        style=ev["style"],
                        duration_sec=6.5,
                    )
            return jsonify({"ok": True, "hover": hres})
        except Exception as e:
            return jsonify({"ok": False, "error": str(e)}), 500

    def _enrich_scan_with_eval(scan_res: Dict[str, Any], ctx: Dict[str, Any]) -> Dict[str, Any]:
        """若截屏识别出三选一卡片或商店货架，自动融合底部装备栏视觉检测结果并跑实时打分/性价比与刷新建议。"""
        cur_ctx = dict(state.get("current_context") or {})
        my_hid = ctx.get("my_hero_id") or cur_ctx.get("my_hero_id")
        if not my_hid and scan_res.get("squad"):
            my_hid = scan_res["squad"][0]["hero_id"]
        if not my_hid:
            my_hid = "gyrocopter"

        # 合并底部装备栏视觉识别到的已拥有装备（与 GSI/上下文互补，防漏检已持有古董与常规核心装）
        vis_inv_ids = [it["id"] for it in (scan_res.get("detected_inventory") or []) if it.get("id")]
        base_owned = list(ctx.get("owned_materials") or cur_ctx.get("owned_materials") or [])
        if vis_inv_ids:
            state["visual_owned_materials"] = list(vis_inv_ids)
            merged_cnt: Dict[str, int] = {}
            for m_id in base_owned:
                merged_cnt[m_id] = merged_cnt.get(m_id, 0) + 1
            vis_cnt: Dict[str, int] = {}
            for m_id in vis_inv_ids:
                vis_cnt[m_id] = vis_cnt.get(m_id, 0) + 1
            for m_id, vc in vis_cnt.items():
                if vc > merged_cnt.get(m_id, 0):
                    merged_cnt[m_id] = vc
            eff_owned: List[str] = []
            for m_id, mc in merged_cnt.items():
                eff_owned.extend([m_id] * mc)
            cur_ctx["owned_materials"] = eff_owned
            cur_ctx["my_hero_id"] = my_hid
            state["current_context"] = cur_ctx
        else:
            eff_owned = base_owned

        cards = scan_res.get("pick_cards") or []
        if cards:
            try:
                ev = engine.evaluate_choices(
                    candidates=cards,
                    my_hero_id=my_hid,
                    ally_hero_ids=ctx.get("ally_hero_ids") or cur_ctx.get("ally_hero_ids") or [],
                    difficulty=ctx.get("difficulty") or cur_ctx.get("difficulty") or "clown",
                    route=ctx.get("route") or cur_ctx.get("route") or "auto",
                    owned_materials=eff_owned,
                    owned_souvenirs=ctx.get("owned_souvenirs") or cur_ctx.get("owned_souvenirs") or [],
                    owned_augments=ctx.get("owned_augments") or cur_ctx.get("owned_augments") or [],
                    act=int(ctx.get("act") or cur_ctx.get("act") or 1),
                    current_gold=int(ctx.get("current_gold") or cur_ctx.get("current_gold") or 1500),
                    lives_left=int(ctx.get("lives_left") if ctx.get("lives_left") is not None else cur_ctx.get("lives_left", 2)),
                    hp_pct=int(ctx.get("hp_pct") or cur_ctx.get("hp_pct") or 100),
                    special_build_id=str(ctx.get("special_build_id") or cur_ctx.get("special_build_id") or ""),
                )
                scan_res["choice_eval"] = ev
            except Exception:
                pass

        shop_items = scan_res.get("shop_items") or []
        if shop_items:
            try:
                sig = scan_res.get("shop_signals") or {}
                # 金币优先级：官方 GSI 实时精确金币（15秒内活跃） > OCR 金币 > 手动输入金币
                gsi_live = state.get("gsi_live") or {}
                gsi_ts = float(gsi_live.get("updated_at") or gsi_live.get("received_at") or 0.0)
                gsi_gold = gsi_live.get("gold") if (gsi_live.get("gold") is not None and (time.time() - gsi_ts) <= 15.0) else None
                if gsi_gold is not None:
                    gold = int(gsi_gold)
                elif sig.get("detected_gold") is not None:
                    gold = int(sig["detected_gold"])
                elif ctx.get("current_gold") is not None:
                    gold = int(ctx["current_gold"])
                elif cur_ctx.get("current_gold") is not None:
                    gold = int(cur_ctx["current_gold"])
                else:
                    gold = 1500
                rcost = sig.get("detected_reroll_cost")
                if rcost is None:
                    rcost = ctx.get("reroll_cost") if ctx.get("reroll_cost") is not None else (cur_ctx.get("reroll_cost") if cur_ctx.get("reroll_cost") is not None else 100)
                free_r = 1 if sig.get("detected_free_reroll") else int(ctx.get("free_rerolls") or cur_ctx.get("free_rerolls") or 0)
                sev = engine.evaluate_shop(
                    shop_items=shop_items,
                    my_hero_id=my_hid,
                    ally_hero_ids=ctx.get("ally_hero_ids") or cur_ctx.get("ally_hero_ids") or [],
                    difficulty=ctx.get("difficulty") or cur_ctx.get("difficulty") or "clown",
                    route=ctx.get("route") or cur_ctx.get("route") or "auto",
                    current_gold=int(gold),
                    free_rerolls=free_r,
                    reroll_cost=int(rcost),
                    act=int(ctx.get("act") or cur_ctx.get("act") or 1),
                    owned_materials=eff_owned,
                    owned_souvenirs=ctx.get("owned_souvenirs") or cur_ctx.get("owned_souvenirs") or [],
                    owned_augments=ctx.get("owned_augments") or cur_ctx.get("owned_augments") or [],
                    lives_left=int(ctx.get("lives_left") if ctx.get("lives_left") is not None else cur_ctx.get("lives_left", 2)),
                    hp_pct=int(ctx.get("hp_pct") or cur_ctx.get("hp_pct") or 100),
                    special_build_id=str(ctx.get("special_build_id") or cur_ctx.get("special_build_id") or ""),
                )
                scan_res["shop_eval"] = sev
            except Exception:
                pass

        _sync_left_antique_hud(force_hero_id=my_hid)
        return scan_res

    def _push_hud_overlay(scan_res: Dict[str, Any]) -> bool:
        """若启用原位星标 HUD 且存在识别坐标，直接把透明星标层覆盖到游戏原界面上。"""
        if hud is None or not hud.enabled:
            return False
        payload = build_hud_payload_from_scan(scan_res)
        if not payload:
            return False
        cap = scan_res.get("capture") or {}
        w = int(cap.get("width") or 0)
        h = int(cap.get("height") or 0)
        if w < 320 or h < 200:
            return False
        hud.show_overlay(
            origin_x=int(cap.get("origin_x") or 0),
            origin_y=int(cap.get("origin_y") or 0),
            width=w,
            height=h,
            markers=payload["markers"],
            banner=payload.get("banner"),
            duration_sec=float(state.get("hud_duration", 18)),
            anchor_boxes=payload.get("anchor_boxes"),
            watch_close=bool(payload.get("watch_close")),
            tree_panel=payload.get("tree_panel"),
        )
        return True

    @app.post("/api/vision/scan")
    def api_vision_scan():
        try:
            body = request.get_json(silent=True) or {}
            min_score = float(body.get("min_score", 0.54))
            result = state["run_clean_scan"](min_score=min_score)
            result = _enrich_scan_with_eval(result, body)
            result["hud_shown"] = _push_hud_overlay(result)
            state["last_scan"] = result
            return jsonify({"ok": True, "scan": result})
        except Exception as e:
            return jsonify({"ok": False, "error": str(e)}), 500

    @app.post("/api/hud/config")
    def api_hud_config():
        body = request.get_json(silent=True) or {}
        if hud is not None and "enabled" in body:
            hud.set_enabled(bool(body["enabled"]))
        if "duration" in body:
            state["hud_duration"] = max(4, min(60, int(body["duration"])))
        return jsonify({
            "ok": True,
            "enabled": bool(hud.enabled) if hud else False,
            "duration": int(state.get("hud_duration", 16)),
        })

    @app.post("/api/hud/clear")
    def api_hud_clear():
        if hud is not None:
            hud.hide()
        return jsonify({"ok": True})

    @app.post("/api/hud/demo")
    def api_hud_demo():
        """在当前主屏上演示 8 秒真实透明穿透星标层（鼠标可直接点穿，按 - 提前清除）。"""
        if hud is None:
            return jsonify({"ok": False, "error": "当前模式未初始化 HUD 层"}), 400
        user32 = __import__("ctypes").windll.user32
        sw = int(user32.GetSystemMetrics(0) or 1920)
        sh = int(user32.GetSystemMetrics(1) or 1080)
        cx = sw // 2
        cy = sh // 2
        demo_markers = [
            {
                "box": [cx - 420, cy - 80, 220, 130],
                "style": "star_gold",
                "label": "★ 必买 S·94分 → 弩炮",
                "sub": "极高性价比 (600金)",
            },
            {
                "box": [cx - 110, cy - 80, 220, 130],
                "style": "star_green",
                "label": "★ 推荐买 A·78分 → 三叉戟",
                "sub": "高性价比 (1000金)",
            },
            {
                "box": [cx + 200, cy - 80, 220, 130],
                "style": "muted_skip",
                "label": "⏭ 跳过 (36分)",
                "sub": "",
            },
            {
                "box": [cx + 220, cy + 120, 160, 44],
                "style": "star_green",
                "label": "★ 用免费刷新！",
                "sub": "",
            },
        ]
        demo_banner = {
            "tone": "gold",
            "title": "✨ 透明穿透原位星标层演示中（鼠标可直接点穿操作游戏）",
            "subtitle": "必买件亮发光金星 ★ · 推荐件亮翡翠星 ★ · 按 - 键立刻清除（8 秒后自动淡出）",
        }
        was_en = hud.enabled
        hud.set_enabled(True)
        hud.show_overlay(0, 0, sw, sh, demo_markers, demo_banner, duration_sec=8.0)
        if not was_en:
            hud.set_enabled(False)
        return jsonify({"ok": True, "width": sw, "height": sh})

    @app.post("/api/vision/upload")
    def api_vision_upload():
        try:
            raw: Optional[bytes] = None
            ctx: Dict[str, Any] = {}
            if "file" in request.files:
                raw = request.files["file"].read()
            else:
                body = request.get_json(silent=True) or {}
                ctx = body
                b64 = body.get("image_base64", "")
                if b64:
                    if "," in b64:
                        b64 = b64.split(",", 1)[1]
                    raw = base64.b64decode(b64)
            if not raw:
                return jsonify({"ok": False, "error": "未收到图片数据"}), 400
            bgr = load_image_bytes(raw)
            result = recognizer.recognize(bgr)
            result = _enrich_scan_with_eval(result, ctx)
            state["last_scan"] = result
            return jsonify({"ok": True, "scan": result})
        except Exception as e:
            return jsonify({"ok": False, "error": str(e)}), 500

    @app.post("/api/analyze")
    def api_analyze():
        body = request.get_json(silent=True) or {}
        try:
            my_hero_id = str(body["my_hero_id"])
            ally_ids = [str(x) for x in (body.get("ally_hero_ids") or [])]
            difficulty = str(body.get("difficulty") or "clown")
            route = str(body.get("route") or "auto")
            owned_materials = [str(x) for x in (body.get("owned_materials") or [])]
            owned_souvenirs = [str(x) for x in (body.get("owned_souvenirs") or [])]
            owned_augments = [str(x) for x in (body.get("owned_augments") or [])]
            cog_budget = int(body.get("cog_budget", 200))
            spent_points = int(body.get("spent_points", 0))
            prev_ctx = state.get("current_context") or {}
            act = int(body.get("act", prev_ctx.get("act", 1)))
            current_gold = int(body.get("current_gold", prev_ctx.get("current_gold", 1500)))
            lives_left = int(body.get("lives_left", prev_ctx.get("lives_left", 2)))
            hp_pct = int(body.get("hp_pct", prev_ctx.get("hp_pct", 100)))
            special_build_id = str(body.get("special_build_id") if "special_build_id" in body else (prev_ctx.get("special_build_id") or ""))
            if prev_ctx.get("my_hero_id") and prev_ctx.get("my_hero_id") != my_hero_id and "special_build_id" not in body:
                special_build_id = ""

            state["current_context"] = {
                **prev_ctx,
                "my_hero_id": my_hero_id,
                "ally_hero_ids": ally_ids,
                "difficulty": difficulty,
                "route": route,
                "owned_materials": owned_materials,
                "owned_souvenirs": owned_souvenirs,
                "owned_augments": owned_augments,
                "cog_budget": cog_budget,
                "spent_points": spent_points,
                "act": act,
                "current_gold": current_gold,
                "lives_left": lives_left,
                "hp_pct": hp_pct,
                "special_build_id": special_build_id,
            }

            result = engine.analyze(
                my_hero_id=my_hero_id,
                ally_hero_ids=ally_ids,
                difficulty=difficulty,
                route=route,
                owned_materials=owned_materials,
                owned_souvenirs=owned_souvenirs,
                owned_augments=owned_augments,
                cog_budget=cog_budget,
                spent_points=spent_points,
                act=act,
                current_gold=current_gold,
                lives_left=lives_left,
                hp_pct=hp_pct,
                special_build_id=special_build_id,
            )
            state["last_share_summary"] = result.get("share_summary", "")
            state["last_analysis"] = result
            _sync_left_antique_hud(force_hero_id=my_hero_id)
            return jsonify({"ok": True, "analysis": result})
        except Exception as e:
            return jsonify({"ok": False, "error": str(e)}), 400

    @app.post("/api/evaluate-shop")
    def api_evaluate_shop():
        body = request.get_json(silent=True) or {}
        try:
            shop_items = list(body.get("shop_items") or [])
            if not shop_items:
                return jsonify({"ok": False, "error": "请至少提供 1 件商店货架商品"}), 400
            cur_ctx = state.get("current_context") or {}
            my_hero_id = str(body.get("my_hero_id") or cur_ctx.get("my_hero_id") or "gyrocopter")
            ally_ids = [str(x) for x in (body.get("ally_hero_ids") or cur_ctx.get("ally_hero_ids") or [])]
            difficulty = str(body.get("difficulty") or cur_ctx.get("difficulty") or "clown")
            route = str(body.get("route") or cur_ctx.get("route") or "auto")
            current_gold = int(body.get("current_gold", cur_ctx.get("current_gold", 1500)))
            free_rerolls = int(body.get("free_rerolls", cur_ctx.get("free_rerolls", 0)))
            reroll_cost = int(body.get("reroll_cost", cur_ctx.get("reroll_cost", 100)))
            act = int(body.get("act", cur_ctx.get("act", 1)))
            lives_left = int(body.get("lives_left", cur_ctx.get("lives_left", 2)))
            hp_pct = int(body.get("hp_pct", cur_ctx.get("hp_pct", 100)))
            owned_materials = [str(x) for x in (body.get("owned_materials") or cur_ctx.get("owned_materials") or [])]
            owned_souvenirs = [str(x) for x in (body.get("owned_souvenirs") or cur_ctx.get("owned_souvenirs") or [])]
            owned_augments = [str(x) for x in (body.get("owned_augments") or cur_ctx.get("owned_augments") or [])]

            state["current_context"] = {
                **cur_ctx,
                "current_gold": current_gold,
                "free_rerolls": free_rerolls,
                "reroll_cost": reroll_cost,
                "act": act,
                "lives_left": lives_left,
            }

            res = engine.evaluate_shop(
                shop_items=shop_items,
                my_hero_id=my_hero_id,
                ally_hero_ids=ally_ids,
                difficulty=difficulty,
                route=route,
                current_gold=current_gold,
                free_rerolls=free_rerolls,
                reroll_cost=reroll_cost,
                act=act,
                owned_materials=owned_materials,
                owned_souvenirs=owned_souvenirs,
                owned_augments=owned_augments,
                lives_left=lives_left,
                hp_pct=hp_pct,
                special_build_id=str(body.get("special_build_id") or cur_ctx.get("special_build_id") or ""),
            )
            return jsonify({"ok": True, "shop": res})
        except Exception as e:
            return jsonify({"ok": False, "error": str(e)}), 400

    @app.post("/api/evaluate-choices")
    def api_evaluate_choices():
        body = request.get_json(silent=True) or {}
        try:
            candidates = list(body.get("candidates") or [])
            if not candidates:
                return jsonify({"ok": False, "error": "请至少提供 1 个候选选项"}), 400
            cur_ctx = state.get("current_context") or {}
            my_hero_id = str(body.get("my_hero_id") or cur_ctx.get("my_hero_id") or "gyrocopter")
            ally_ids = [str(x) for x in (body.get("ally_hero_ids") or cur_ctx.get("ally_hero_ids") or [])]
            difficulty = str(body.get("difficulty") or cur_ctx.get("difficulty") or "clown")
            route = str(body.get("route") or cur_ctx.get("route") or "auto")
            owned_materials = [str(x) for x in (body.get("owned_materials") or cur_ctx.get("owned_materials") or [])]
            owned_souvenirs = [str(x) for x in (body.get("owned_souvenirs") or cur_ctx.get("owned_souvenirs") or [])]
            owned_augments = [str(x) for x in (body.get("owned_augments") or cur_ctx.get("owned_augments") or [])]
            act = int(body.get("act", cur_ctx.get("act", 1)))
            current_gold = int(body.get("current_gold", cur_ctx.get("current_gold", 1500)))
            lives_left = int(body.get("lives_left", cur_ctx.get("lives_left", 2)))
            hp_pct = int(body.get("hp_pct", cur_ctx.get("hp_pct", 100)))

            res = engine.evaluate_choices(
                candidates=candidates,
                my_hero_id=my_hero_id,
                ally_hero_ids=ally_ids,
                difficulty=difficulty,
                route=route,
                owned_materials=owned_materials,
                owned_souvenirs=owned_souvenirs,
                owned_augments=owned_augments,
                act=act,
                current_gold=current_gold,
                lives_left=lives_left,
                hp_pct=hp_pct,
                special_build_id=str(body.get("special_build_id") or cur_ctx.get("special_build_id") or ""),
            )
            return jsonify({"ok": True, "evaluation": res})
        except Exception as e:
            return jsonify({"ok": False, "error": str(e)}), 400

    @app.get("/api/search-catalog")
    def api_search_catalog():
        q = request.args.get("q", "")
        hid = request.args.get("hero_id") or None
        limit = min(40, max(5, int(request.args.get("limit", 24))))
        items = engine.search_catalog(q, my_hero_id=hid, limit=limit)
        return jsonify({"ok": True, "items": items})

    @app.post("/api/clipboard")
    def api_clipboard():
        body = request.get_json(silent=True) or {}
        text = str(body.get("text") or state.get("last_share_summary") or "")
        if not text:
            return jsonify({"ok": False, "error": "暂无可复制的构筑摘要"}), 400
        ok = copy_to_clipboard(text)
        return jsonify({"ok": ok, "length": len(text)})

    @app.post("/api/refresh-cache")
    def api_refresh_cache():
        try:
            client.get_data(force_refresh=True)
            portraits = client.ensure_portraits(force=False)
            recognizer._loaded = False
            recognizer._resized_cache.clear()
            return jsonify({"ok": True, "portraits": portraits})
        except Exception as e:
            return jsonify({"ok": False, "error": str(e)}), 500

    @app.get("/api/events")
    def api_events():
        q = hub.subscribe()

        def _gen():
            try:
                yield "event: connected\ndata: {}\n\n"
                while True:
                    try:
                        ev, payload = q.get(timeout=20)
                        yield f"event: {ev}\ndata: {payload}\n\n"
                    except queue.Empty:
                        yield ": keepalive\n\n"
            finally:
                hub.unsubscribe(q)

        return Response(_gen(), mimetype="text/event-stream", headers={"Cache-Control": "no-cache"})

    return app


def _pick_free_port(preferred: int) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex(("127.0.0.1", preferred)) != 0:
            return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _takeover_previous_instance() -> None:
    """单实例自动接管：启动前若检测到旧版迷乱奇境助手仍在运行，先干净结束旧进程，避免双进程同时监听热键/覆盖 HUD 及占用 GSI 17421 端口。"""
    pid_file = DATA_DIR / "app.pid"
    my_pid = os.getpid()
    if pid_file.exists():
        try:
            old_pid = int(pid_file.read_text(encoding="utf-8").strip())
            if old_pid > 0 and old_pid != my_pid:
                creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                subprocess.run(
                    ["taskkill", "/PID", str(old_pid), "/F"],
                    capture_output=True,
                    timeout=4,
                    creationflags=creationflags,
                )
                time.sleep(0.35)
        except Exception:
            pass
    try:
        pid_file.parent.mkdir(parents=True, exist_ok=True)
        pid_file.write_text(str(my_pid), encoding="utf-8")
    except Exception:
        pass


def is_dota2_running() -> bool:
    """使用 Win32 TH32CS_SNAPPROCESS 枚举进程名检测 dota2.exe 是否在运行（不打开游戏进程句柄，100% VAC 安全，耗时 <0.5ms）。"""
    import ctypes
    import ctypes.wintypes as wt

    TH32CS_SNAPPROCESS = 0x00000002
    INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

    class _PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wt.DWORD),
            ("cntUsage", wt.DWORD),
            ("th32ProcessID", wt.DWORD),
            ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
            ("th32ModuleID", wt.DWORD),
            ("cntThreads", wt.DWORD),
            ("th32ParentProcessID", wt.DWORD),
            ("pcPriClassBase", ctypes.c_long),
            ("dwFlags", wt.DWORD),
            ("szExeFile", wt.WCHAR * 260),
        ]

    kernel32 = ctypes.windll.kernel32
    kernel32.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
    kernel32.CreateToolhelp32Snapshot.restype = wt.HANDLE
    kernel32.Process32FirstW.argtypes = [wt.HANDLE, ctypes.POINTER(_PROCESSENTRY32W)]
    kernel32.Process32FirstW.restype = wt.BOOL
    kernel32.Process32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(_PROCESSENTRY32W)]
    kernel32.Process32NextW.restype = wt.BOOL
    kernel32.CloseHandle.argtypes = [wt.HANDLE]
    kernel32.CloseHandle.restype = wt.BOOL

    snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if not snap or snap == INVALID_HANDLE_VALUE:
        return False
    try:
        pe = _PROCESSENTRY32W()
        pe.dwSize = ctypes.sizeof(_PROCESSENTRY32W)
        ok = kernel32.Process32FirstW(snap, ctypes.byref(pe))
        while ok:
            if str(pe.szExeFile).lower() == "dota2.exe":
                return True
            ok = kernel32.Process32NextW(snap, ctypes.byref(pe))
        return False
    finally:
        kernel32.CloseHandle(snap)


class Dota2AutoExitWatcher(threading.Thread):
    """监测 Dota 2 生命周期：仅在检测到游戏运行过之后，若 dota2.exe 连续退出则自动安全关闭本助手。"""

    def __init__(
        self,
        on_exit: Any,
        check_fn: Any = None,
        poll_interval: float = 2.0,
        miss_threshold: int = 2,
    ) -> None:
        super().__init__(daemon=True)
        self._on_exit = on_exit
        self._check_fn = check_fn or is_dota2_running
        self._poll_interval = float(poll_interval)
        self._miss_threshold = max(1, int(miss_threshold))
        self._stop_evt = threading.Event()
        self.seen_dota: bool = False
        self._miss_streak: int = 0

    def mark_seen(self) -> None:
        self.seen_dota = True
        self._miss_streak = 0

    def stop(self) -> None:
        self._stop_evt.set()

    def run(self) -> None:
        while not self._stop_evt.is_set():
            try:
                running = bool(self._check_fn())
                if running:
                    if not self.seen_dota:
                        print("[迷乱奇境助手] 已关联运行中的 Dota 2（退出游戏后将自动关闭助手）", flush=True)
                    self.seen_dota = True
                    self._miss_streak = 0
                elif self.seen_dota:
                    self._miss_streak += 1
                    if self._miss_streak >= self._miss_threshold:
                        print("[迷乱奇境助手] 检测到 Dota 2 已退出，正在自动关闭助手...", flush=True)
                        self._stop_evt.set()
                        try:
                            self._on_exit()
                        except Exception:
                            pass
                        return
            except Exception:
                pass
            self._stop_evt.wait(self._poll_interval)


def main() -> None:
    parser = argparse.ArgumentParser(description="Dota 2 迷乱奇境 PvE 构筑与三选一实时决策助手")
    parser.add_argument("--port", type=int, default=17421, help="本地服务端口（默认 17421）")
    parser.add_argument("--web-only", action="store_true", help="仅以浏览器副屏网页模式运行（不启悬浮窗）")
    parser.add_argument("--no-browser", action="store_true", help="web-only 模式下不自动打开浏览器")
    parser.add_argument("--no-auto-exit", action="store_true", help="禁用退出 Dota 2 时自动关闭助手")
    args = parser.parse_args()

    _takeover_previous_instance()
    port = _pick_free_port(args.port)
    url = f"http://127.0.0.1:{port}/"
    overlay_mode = not args.web_only

    print("[迷乱奇境助手] 正在初始化本地缓存与 7.42a 游戏图鉴数据...", flush=True)
    client = MidwayDataClient()
    data = client.get_data()
    print(
        f"[迷乱奇境助手] 已就绪：{len(data['heroes'])} 英雄 / {len(data['souvenirs'])} 纪念品 / "
        f"{len(data['antiques'])} 古董 / {len(data['augments'])} 强化词条 ({data['patch']})",
        flush=True,
    )

    recognizer = MidwayScreenRecognizer(client)
    engine = MidwayAdvisorEngine(client)
    hub = EventHub()
    hud = TransparentHudOverlay()
    hud.start()
    left_hud = LeftAntiqueHud()
    left_hud.start()
    state: Dict[str, Any] = {
        "port": port,
        "last_share_summary": "",
        "last_scan": None,
        "last_analysis": None,
        "current_context": {},
        "gsi_live": None,
        "hud_duration": 18,
    }

    def _warmup() -> None:
        try:
            recognizer._load_templates()
        except Exception as e:
            print(f"[迷乱奇境助手] 后台预热警告: {e}", flush=True)

    threading.Thread(target=_warmup, daemon=True).start()

    flask_app = create_app(
        client, engine, recognizer, hub, overlay_mode, state,
        hud=hud, left_hud=left_hud,
    )
    ctrl = OverlayWindowController(url)

    def _run_clean_scan(min_score: float = 0.54) -> Dict[str, Any]:
        """截屏前短暂隐藏悬浮窗、透明星标层与左侧常驻面板，防止自身图标/文字污染 OCR 与商店识别。"""
        was_hud = hud.visible
        if was_hud:
            hud.hide()
        was_left = bool(left_hud is not None and left_hud.visible)
        if was_left:
            left_hud.hide()
        was_visible = overlay_mode and ctrl._visible
        if was_visible:
            ctrl.hide()
        if was_hud or was_left or was_visible:
            time.sleep(0.12)
        try:
            bgr, meta = capture_game_screen()
        finally:
            if was_left and left_hud is not None and left_hud.enabled:
                left_hud.refresh(state.get("left_antique_panel"))
            if was_visible and not hud.enabled:
                ctrl.show(steal_focus=False)
        res = recognizer.recognize(bgr, min_score=min_score)
        res["capture"] = meta
        return res

    state["run_clean_scan"] = _run_clean_scan

    scan_lock = threading.Lock()

    def _on_hotkey_scan() -> None:
        if not scan_lock.acquire(blocking=False):
            return
        try:
            play_cue("trigger")
            print("[迷乱奇境助手] 热键触发：智能截屏识别（三选一卡片 + 4人小队阵容）...", flush=True)
            hub.publish("toast", {"type": "info", "text": "已触发智能截屏识别（三选一卡片 + 4人小队）..."})
            res = _run_clean_scan()
            cur_ctx = dict(state.get("current_context") or {})
            my_hid = cur_ctx.get("my_hero_id") or (res["squad"][0]["hero_id"] if res.get("squad") else "gyrocopter")
            # 融合底部装备栏视觉检测到的已拥有装备（与 GSI 互补），确保已拥有装备不再打标！
            vis_inv_ids = [it["id"] for it in (res.get("detected_inventory") or []) if it.get("id")]
            base_owned = list(cur_ctx.get("owned_materials") or [])
            if vis_inv_ids:
                state["visual_owned_materials"] = list(vis_inv_ids)
                merged_cnt: Dict[str, int] = {}
                for m_id in base_owned:
                    merged_cnt[m_id] = merged_cnt.get(m_id, 0) + 1
                vis_cnt: Dict[str, int] = {}
                for m_id in vis_inv_ids:
                    vis_cnt[m_id] = vis_cnt.get(m_id, 0) + 1
                for m_id, vc in vis_cnt.items():
                    if vc > merged_cnt.get(m_id, 0):
                        merged_cnt[m_id] = vc
                eff_owned: List[str] = []
                for m_id, mc in merged_cnt.items():
                    eff_owned.extend([m_id] * mc)
                cur_ctx["owned_materials"] = eff_owned
                cur_ctx["my_hero_id"] = my_hid
                state["current_context"] = cur_ctx
            else:
                eff_owned = base_owned

            cards = res.get("pick_cards") or []
            if cards:
                res["choice_eval"] = engine.evaluate_choices(
                    candidates=cards,
                    my_hero_id=my_hid,
                    ally_hero_ids=cur_ctx.get("ally_hero_ids") or [],
                    difficulty=cur_ctx.get("difficulty") or "clown",
                    route=cur_ctx.get("route") or "auto",
                    owned_materials=eff_owned,
                    owned_souvenirs=cur_ctx.get("owned_souvenirs") or [],
                    owned_augments=cur_ctx.get("owned_augments") or [],
                    act=int(cur_ctx.get("act") or 1),
                    current_gold=int(cur_ctx.get("current_gold") or 1500),
                    lives_left=int(cur_ctx.get("lives_left", 2)),
                    hp_pct=int(cur_ctx.get("hp_pct") or 100),
                    special_build_id=str(cur_ctx.get("special_build_id") or ""),
                )
            shop_items = res.get("shop_items") or []
            if shop_items:
                sig = res.get("shop_signals") or {}
                # 官方 GSI 实时精确金币绝对优先（避免 OCR 把商品价格或血蓝误当金币！）
                gsi_live = state.get("gsi_live") or {}
                gsi_ts = float(gsi_live.get("updated_at") or gsi_live.get("received_at") or 0.0)
                gsi_gold = gsi_live.get("gold") if (gsi_live.get("gold") is not None and (time.time() - gsi_ts) <= 15.0) else None
                if gsi_gold is not None:
                    gold = int(gsi_gold)
                elif sig.get("detected_gold") is not None:
                    gold = int(sig["detected_gold"])
                elif cur_ctx.get("current_gold") is not None:
                    gold = int(cur_ctx["current_gold"])
                else:
                    gold = 1500
                rcost = sig.get("detected_reroll_cost") if sig.get("detected_reroll_cost") is not None else (cur_ctx.get("reroll_cost") if cur_ctx.get("reroll_cost") is not None else 100)
                free_r = 1 if sig.get("detected_free_reroll") else int(cur_ctx.get("free_rerolls") or 0)
                res["shop_eval"] = engine.evaluate_shop(
                    shop_items=shop_items,
                    my_hero_id=my_hid,
                    ally_hero_ids=cur_ctx.get("ally_hero_ids") or [],
                    difficulty=cur_ctx.get("difficulty") or "clown",
                    route=cur_ctx.get("route") or "auto",
                    current_gold=int(gold),
                    free_rerolls=free_r,
                    reroll_cost=int(rcost),
                    act=int(cur_ctx.get("act") or 1),
                    owned_materials=eff_owned,
                    owned_souvenirs=cur_ctx.get("owned_souvenirs") or [],
                    owned_augments=cur_ctx.get("owned_augments") or [],
                    lives_left=int(cur_ctx.get("lives_left", 2)),
                    hp_pct=int(cur_ctx.get("hp_pct") or 100),
                    special_build_id=str(cur_ctx.get("special_build_id") or ""),
                )
            # 立刻刷新左侧常驻「最适配古董」面板（带最新装备栏拥有状态）
            if state.get("sync_left_antique_hud"):
                state["sync_left_antique_hud"](force_hero_id=my_hid)
            state["last_scan"] = res
            cap_dbg = res.get("capture") or {}
            det_items_dbg = [
                f"{it['name']}({it.get('source','ocr')}:{it['box']})"
                for it in (res.get("shop_items") or res.get("pick_cards") or [])
            ]
            inv_dbg = [it["name"] for it in (res.get("detected_inventory") or [])]
            mid_dbg = ""
            if res["total_shop_items"] == 0 and res["total_cards"] < 3 and res.get("debug_mid_ocr"):
                mid_dbg = f" | 中区OCR={res['debug_mid_ocr']}"
            print(
                f"[迷乱奇境助手] 识别完成：{res['total_shop_items']} 件商店货 / {res['total_cards']} 张候选卡 / {res['total_heroes']} 名英雄 / 装备栏={inv_dbg} "
                f"| cap={cap_dbg.get('source')}@{cap_dbg.get('origin_x',0)},{cap_dbg.get('origin_y',0)} {cap_dbg.get('width',0)}x{cap_dbg.get('height',0)} "
                f"| 命中={det_items_dbg}{mid_dbg} ({res['elapsed_ms']}ms)",
                flush=True,
            )
            # 保存最新一次识屏标注图到 data/last_debug_scan.jpg 便于随时核对坐标对齐
            try:
                pv = res.get("preview_base64") or ""
                if "," in pv:
                    DATA_DIR.mkdir(parents=True, exist_ok=True)
                    (DATA_DIR / "last_debug_scan.jpg").write_bytes(base64.b64decode(pv.split(",", 1)[1]))
            except Exception:
                pass

            # 若开启「原位透明星标层」，直接把星标覆盖到 Dota 2 原画面对应位置，且三选一/商店时不弹出大窗口挡视线！
            hud_shown = False
            if hud.enabled:
                payload = build_hud_payload_from_scan(res)
                cap = res.get("capture") or {}
                if payload and int(cap.get("width", 0)) >= 320:
                    hud.show_overlay(
                        origin_x=int(cap.get("origin_x", 0)),
                        origin_y=int(cap.get("origin_y", 0)),
                        width=int(cap["width"]),
                        height=int(cap["height"]),
                        markers=payload["markers"],
                        banner=payload.get("banner"),
                        duration_sec=float(state.get("hud_duration", 18)),
                        anchor_boxes=payload.get("anchor_boxes"),
                        watch_close=bool(payload.get("watch_close")),
                        tree_panel=payload.get("tree_panel"),
                    )
                    hud_shown = True
            res["hud_shown"] = hud_shown

            hub.publish("scan_result", res)
            if res["total_shop_items"] > 0 or res["total_cards"] > 0:
                play_cue("pick")
                # 透明星标层未启用或未绘制时才弹出主悬浮窗
                if overlay_mode and not hud_shown:
                    ctrl.show(steal_focus=False)
            elif res["total_heroes"] > 0:
                play_cue("done")
                if overlay_mode and not hud_shown:
                    ctrl.show(steal_focus=False)
            else:
                play_cue("error")
                if overlay_mode:
                    ctrl.show(steal_focus=False)
        except Exception as e:
            play_cue("error")
            hub.publish("toast", {"type": "error", "text": f"截屏识别失败: {e}"})
        finally:
            scan_lock.release()

    def _on_hotkey_toggle() -> None:
        if overlay_mode:
            ctrl.toggle_visible()

    def _on_hotkey_copy() -> None:
        summary = state.get("last_share_summary", "")
        if not summary:
            play_cue("error")
            hub.publish("toast", {"type": "warn", "text": "请先选择英雄生成构筑后再按 \\ 复制摘要"})
            return
        ok = copy_to_clipboard(summary)
        play_cue("copy" if ok else "error")
        hub.publish(
            "toast",
            {
                "type": "success" if ok else "error",
                "text": "已复制本局构筑速查摘要！可直接 Ctrl+V 粘贴到队内聊天" if ok else "复制失败",
            },
        )

    def _on_hotkey_opacity() -> None:
        if overlay_mode:
            pct = ctrl.cycle_opacity()
            hub.publish("toast", {"type": "info", "text": f"悬浮窗透明度已切换为 {pct}%"})

    def _on_hotkey_clear_hud() -> None:
        if hud.visible:
            hud.hide()
            play_cue("trigger")
            hub.publish("toast", {"type": "info", "text": "已清除原位透明星标覆盖层"})

    def _on_hotkey_hover() -> None:
        if not scan_lock.acquire(blocking=False):
            return
        try:
            if hud.visible:
                hud.hide()
                time.sleep(0.05)
            bgr, meta = capture_around_cursor()
            hres = recognizer.recognize_hover(bgr)
            if hres["found"] and hres["item"]:
                ev = state["run_hover_eval"](hres["item"])
                play_cue("pick" if ev["style"] in ("star_gold", "star_green") else "done")
                if hud.enabled:
                    hud.show_hover_tooltip(
                        cursor_x=meta["cursor_x"],
                        cursor_y=meta["cursor_y"],
                        title=ev["title"],
                        subtitle=ev["subtitle"],
                        style=ev["style"],
                        duration_sec=6.5,
                    )
            else:
                play_cue("error")
        except Exception:
            play_cue("error")
        finally:
            scan_lock.release()

    def _on_hotkey_toggle_left_hud() -> None:
        target = not left_hud.enabled
        pdata = state["sync_left_antique_hud"]() if (target and state.get("sync_left_antique_hud")) else state.get("left_antique_panel")
        enabled = left_hud.set_enabled(target, panel_data=pdata)
        play_cue("pick" if enabled else "trigger")
        hub.publish("left_hud_state", {"enabled": enabled})
        hub.publish("toast", {"type": "info", "text": "已开启左侧道中构筑面板（核心装/饰品/强化，按 ; 显隐）" if enabled else "已隐藏左侧道中构筑面板"})

    hotkeys = GlobalHotkeyListener(
        on_scan=_on_hotkey_scan,
        on_toggle=_on_hotkey_toggle,
        on_copy=_on_hotkey_copy,
        on_opacity=_on_hotkey_opacity,
        on_clear_hud=_on_hotkey_clear_hud,
        on_hover_scan=_on_hotkey_hover,
        on_toggle_left_hud=_on_hotkey_toggle_left_hud,
    )
    hotkeys.start()

    # 退出游戏自动关闭监听器（检测到 Dota 2 运行后，游戏退出即自动清理并退出本程序）
    auto_exit_evt = threading.Event()

    def _trigger_auto_exit() -> None:
        auto_exit_evt.set()
        try:
            hotkeys.stop()
            left_hud.stop()
            hud.stop()
            if overlay_mode:
                ctrl.close()
        except Exception:
            pass
        # 兜底 2.5 秒后强退，防止 WebView2 或后台线程残留
        def _force_exit() -> None:
            time.sleep(2.5)
            os._exit(0)
        threading.Thread(target=_force_exit, daemon=True).start()

    dota_watcher: Optional[Dota2AutoExitWatcher] = None
    if not args.no_auto_exit:
        dota_watcher = Dota2AutoExitWatcher(on_exit=_trigger_auto_exit, poll_interval=2.0, miss_threshold=2)
        dota_watcher.start()

    server_thread = threading.Thread(
        target=lambda: flask_app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False, threaded=True),
        daemon=True,
    )
    server_thread.start()
    print(f"[迷乱奇境助手] 本地服务已启动：{url}（官方 GSI 接收地址：{url}api/gsi）", flush=True)
    print(
        "[迷乱奇境助手] 游戏内热键：] 全屏原位标星+右侧合成树 | ' 鼠标悬停微扫 | ; 左侧适配古董常驻 | - 清除星标 | [ 显隐主面板 | \\ 复制摘要 | = 切透明度",
        flush=True,
    )

    try:
        if overlay_mode:
            launch_overlay(url, ctrl)
        else:
            if not args.no_browser:
                time.sleep(0.5)
                webbrowser.open(url)
            print("[迷乱奇境助手] 网页模式运行中（按 Ctrl+C 退出）...", flush=True)
            while not auto_exit_evt.is_set():
                time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        if dota_watcher is not None:
            dota_watcher.stop()
        hotkeys.stop()
        left_hud.stop()
        hud.stop()


if __name__ == "__main__":
    main()
