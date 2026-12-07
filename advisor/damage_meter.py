"""Dota 2 迷乱奇境 VAC 安全多源实时伤害统计插件（Damage & DPS Meter）。

100% VAC 安全（零内存读取、零 DLL 注入），融合三条官方/合规数据源：
1. **Valve 官方 GSI 实时流**（免额外配置，开箱即用）：
   - 实时追踪 `hero_damage` 总伤害、5 秒滑动窗口实时 DPS、峰值 DPS、场均 DPS、60 秒趋势折线；
   - 基于 `hero.health` 逐帧差分精准计算 **实时承伤 (`damage_taken`)** 与 **有效回血/吸血 (`healing_done`)**；
   - 自动追踪击杀、助攻、补刀、GPM、经济效率，以及 GSI `allplayers`（多人/观战/自定义房）小队排行。
2. **Dota 2 官方 CombatLog 文件增量监听**（可选高精度技能拆解）：
   - 支持监听 Dota 2 控制台 `dota_combatlog_file "combatlog.txt"` 生成的纯文本战斗日志；
   - 实时解析每个英雄、每个技能/装备/纪念品的精准伤害占比、命中次数与最高单次暴击。
3. **战绩板 / 关卡结算 OCR 自动捕捉**：
   - 在记分板或 Boss 结算界面按 `]` 时，自动提取屏幕上显示的队伍伤害数字补全小队排行。
"""

from __future__ import annotations

import os
import re
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional, Tuple

from .gsi import find_dota2_gsi_dir


def format_compact_num(val: float) -> str:
    """将大额伤害数值格式化为易读短文本（如 125400 -> 125.4k，1420000 -> 1.42M）。"""
    v = float(val or 0.0)
    if v >= 1_000_000:
        return f"{v / 1_000_000.0:.2f}M"
    if v >= 10_000:
        return f"{v / 1_000.0:.1f}k"
    if v >= 1_000:
        return f"{v / 1_000.0:.2f}k"
    return str(int(round(v)))


def _clean_entity_name(raw: str, hero_name_map: Optional[Dict[str, str]] = None) -> str:
    s = (raw or "").strip()
    if s.startswith("npc_dota_hero_"):
        hid = s[len("npc_dota_hero_"):]
        if hero_name_map and hid in hero_name_map:
            return hero_name_map[hid]
        return hid.replace("_", " ").title()
    if s.startswith("item_"):
        return s[len("item_"):].replace("_", " ").title()
    return s


# 支持 Dota 2 官方 combatlog 英文与中文多种输出格式
_RE_CL_EN = re.compile(
    r"(?:\[(?P<ts>[\d:.]+)\]\s*)?"
    r"(?P<attacker>npc_dota_hero_[\w]+|[\w\s'\-]+?)\s+"
    r"(?:hits|damages)\s+(?P<target>[\w\s'\-]+?)\s+"
    r"(?:with\s+(?P<ability>[\w\s'\-]+?)\s+)?"
    r"for\s+(?P<dmg>\d+)\s+damage",
    re.IGNORECASE,
)
_RE_CL_HEAL_EN = re.compile(
    r"(?P<healer>npc_dota_hero_[\w]+|[\w\s'\-]+?)\s+"
    r"(?:heals|restores)\s+(?P<target>[\w\s'\-]+?)\s+"
    r"(?:with\s+(?P<ability>[\w\s'\-]+?)\s+)?"
    r"for\s+(?P<heal>\d+)\s+(?:health|hp)",
    re.IGNORECASE,
)
_RE_CL_ZH = re.compile(
    r"(?P<attacker>[\u4e00-\u9fff\w]+)\s*(?:使用\s*(?P<ability>[\u4e00-\u9fff\w·]+)\s*)?"
    r"对\s*(?P<target>[\u4e00-\u9fff\w]+)\s*造成了?\s*(?P<dmg>\d+)\s*点?伤害"
)


class DamageMeterTracker:
    """线程安全的实时伤害统计与 DPS 追踪引擎。"""

    def __init__(self, hero_name_map: Optional[Dict[str, str]] = None) -> None:
        self._lock = threading.Lock()
        self.hero_name_map: Dict[str, str] = dict(hero_name_map or {})

        # 会话元数据
        self._match_id: str = ""
        self._session_started_at: float = 0.0
        self._last_clock_time: int = 0
        self._last_update_ts: float = 0.0
        self._combat_active_secs: float = 0.0
        self._demo_mode: bool = False
        self._sources_active: Dict[str, bool] = {"gsi": False, "combatlog": False, "ocr": False}

        # 自身核心指标（来自 GSI + CombatLog 融合）
        self._self_hero_id: str = ""
        self._self_name: str = "我"
        self._gsi_damage_base: int = 0
        self._gsi_damage_last: int = 0
        self._gsi_damage_total: int = 0
        self._combatlog_self_damage: int = 0
        self._damage_taken: int = 0
        self._healing_done: int = 0
        self._prev_health: Optional[int] = None
        self._prev_max_health: Optional[int] = None
        self._prev_alive: bool = True

        self._kills: int = 0
        self._deaths: int = 0
        self._assists: int = 0
        self._last_hits: int = 0
        self._gpm: int = 0
        self._xpm: int = 0
        self._net_worth: int = 0

        # 实时 5s 滑动窗口事件 + 60 秒秒级趋势桶
        self._recent_events: Deque[Tuple[float, int]] = deque(maxlen=600)
        self._sec_buckets: Dict[int, int] = {}
        self._peak_dps: float = 0.0

        # 小队成员统计 & 技能/装备伤害拆解
        self._players: Dict[str, Dict[str, Any]] = {}
        self._skills: Dict[str, Dict[str, Any]] = {}
        self._rounds: List[Dict[str, Any]] = []
        self._round_index: int = 1
        self._round_start_damage: int = 0
        self._round_start_ts: float = 0.0

        # CombatLog 文件增量监听状态
        self._cl_path: Optional[Path] = self._detect_default_combatlog_path()
        self._cl_enabled: bool = False
        self._cl_offset: int = 0
        self._cl_stop = threading.Event()
        self._cl_thread: Optional[threading.Thread] = None

    @staticmethod
    def _detect_default_combatlog_path() -> Optional[Path]:
        gsi_dir = find_dota2_gsi_dir()
        if gsi_dir is not None:
            # gsi_dir = .../game/dota/cfg/gamestate_integration -> game/dota/combatlog.txt
            dota_dir = gsi_dir.parent.parent
            cand = dota_dir / "combatlog.txt"
            return cand
        return None

    def update_hero_names(self, hero_name_map: Dict[str, str]) -> None:
        with self._lock:
            self.hero_name_map.update(hero_name_map)

    def reset(self, keep_combatlog_state: bool = True) -> Dict[str, Any]:
        with self._lock:
            self._reset_locked(archive=False)
            if not keep_combatlog_state:
                self._cl_enabled = False
        return self.get_snapshot()

    def _reset_locked(self, archive: bool = False) -> None:
        if archive and self._effective_total_damage_locked() > 0:
            self._archive_current_round_locked(label=f"第 {self._round_index} 局")
        self._session_started_at = 0.0
        self._last_clock_time = 0
        self._combat_active_secs = 0.0
        self._demo_mode = False
        self._gsi_damage_base = 0
        self._gsi_damage_last = 0
        self._gsi_damage_total = 0
        self._combatlog_self_damage = 0
        self._damage_taken = 0
        self._healing_done = 0
        self._prev_health = None
        self._prev_max_health = None
        self._prev_alive = True
        self._kills = 0
        self._deaths = 0
        self._assists = 0
        self._last_hits = 0
        self._gpm = 0
        self._xpm = 0
        self._net_worth = 0
        self._recent_events.clear()
        self._sec_buckets.clear()
        self._peak_dps = 0.0
        self._players.clear()
        self._skills.clear()
        self._rounds.clear()
        self._round_index = 1
        self._round_start_damage = 0
        self._round_start_ts = 0.0

    def _effective_total_damage_locked(self) -> int:
        return max(self._gsi_damage_total, self._combatlog_self_damage)

    def _record_damage_delta_locked(self, delta: int, now: float) -> None:
        if delta <= 0:
            return
        self._recent_events.append((now, delta))
        sec_key = int(now)
        self._sec_buckets[sec_key] = self._sec_buckets.get(sec_key, 0) + delta
        # 清理 90 秒前的旧桶
        cutoff = sec_key - 90
        if len(self._sec_buckets) > 100:
            for k in list(self._sec_buckets.keys()):
                if k < cutoff:
                    del self._sec_buckets[k]
        live_dps = self._compute_live_dps_locked(now)
        if live_dps > self._peak_dps:
            self._peak_dps = live_dps

    def _compute_live_dps_locked(self, now: float, window_sec: float = 5.0) -> float:
        cutoff = now - window_sec
        total = 0
        for ts, dmg in self._recent_events:
            if ts >= cutoff:
                total += dmg
        return round(total / window_sec, 1)

    def _archive_current_round_locked(self, label: Optional[str] = None) -> None:
        now = time.time()
        cur_tot = self._effective_total_damage_locked()
        rd_dmg = max(0, cur_tot - self._round_start_damage)
        dur = max(1.0, (now - self._round_start_ts) if self._round_start_ts > 0 else 1.0)
        if rd_dmg > 0 or self._damage_taken > 0:
            self._rounds.append({
                "round": self._round_index,
                "label": label or f"第 {self._round_index} 波/首领",
                "damage": rd_dmg,
                "dps": round(rd_dmg / dur, 1),
                "duration_sec": int(round(dur)),
                "peak_dps": round(self._peak_dps, 1),
                "kills": self._kills,
                "damage_taken": self._damage_taken,
                "ended_at": int(now),
            })
            self._rounds = self._rounds[-12:]
        self._round_index += 1
        self._round_start_damage = cur_tot
        self._round_start_ts = now

    def start_new_round(self, label: Optional[str] = None) -> Dict[str, Any]:
        """将当前阶段/首领战归档到历史记录并开启新一波伤害统计分段。"""
        with self._lock:
            self._archive_current_round_locked(label=label)
        return self.get_snapshot()

    # ------------------------------------------------------------------
    # 通道 1：Valve 官方 GSI 实时帧接入
    # ------------------------------------------------------------------
    def ingest_gsi(self, parsed: Dict[str, Any]) -> None:
        now = time.time()
        with self._lock:
            self._demo_mode = False
            self._sources_active["gsi"] = True
            match_id = str(parsed.get("match_id") or "")
            clock_time = int(parsed.get("clock_time") or 0)

            # 检测到新对局（match_id 切换或游戏时钟回跳）自动重置统计
            if (match_id and self._match_id and match_id != self._match_id) or (
                self._last_clock_time > 30 and clock_time >= 0 and clock_time < self._last_clock_time - 20
            ):
                self._reset_locked(archive=False)

            if match_id:
                self._match_id = match_id
            if self._session_started_at <= 0:
                self._session_started_at = now
                self._round_start_ts = now

            dt = max(0.0, min(3.0, now - self._last_update_ts)) if self._last_update_ts > 0 else 0.0
            self._last_update_ts = now
            self._last_clock_time = clock_time

            hid = str(parsed.get("hero_id") or "")
            if hid:
                self._self_hero_id = hid
            pname = str(parsed.get("player_name") or "")
            hero_zh = self.hero_name_map.get(hid, "")
            self._self_name = hero_zh or pname or self._self_name or "我"

            # 1) 自身英雄伤害（GSI hero_damage 差分）
            raw_dmg = int(parsed.get("hero_damage") or 0)
            if raw_dmg > 0:
                if self._gsi_damage_last == 0 and raw_dmg > 0:
                    self._gsi_damage_last = raw_dmg
                    self._gsi_damage_total = raw_dmg
                elif raw_dmg > self._gsi_damage_last:
                    delta = raw_dmg - self._gsi_damage_last
                    self._gsi_damage_last = raw_dmg
                    self._gsi_damage_total = raw_dmg
                    self._record_damage_delta_locked(delta, now)
                    self._combat_active_secs += max(0.25, dt)

            # 2) 自身实时承伤与回血/吸血（基于 hero.health 精准差分，PvE 模式 100% 稳定可用）
            hp = int(parsed.get("health") or 0)
            max_hp = int(parsed.get("max_health") or 0)
            alive = bool(parsed.get("alive", True))
            if max_hp > 0:
                if self._prev_health is not None and self._prev_alive and alive:
                    # 排除因升级/买装备导致最大生命同步变化造成的假差值
                    max_delta = (max_hp - self._prev_max_health) if self._prev_max_health else 0
                    adj_prev = self._prev_health + max(0, max_delta)
                    diff = hp - adj_prev
                    if diff < -8:
                        self._damage_taken += abs(diff)
                        self._combat_active_secs += max(0.2, dt)
                    elif diff > 12:
                        self._healing_done += diff
                self._prev_health = hp
                self._prev_max_health = max_hp
            self._prev_alive = alive

            # 3) 击杀/助攻/死亡/经济指标
            self._kills = int(parsed.get("kills") or self._kills)
            self._deaths = int(parsed.get("deaths") or self._deaths)
            self._assists = int(parsed.get("assists") or self._assists)
            self._last_hits = int(parsed.get("last_hits") or self._last_hits)
            self._gpm = int(parsed.get("gpm") or self._gpm)
            self._xpm = int(parsed.get("xpm") or self._xpm)
            self._net_worth = int(parsed.get("net_worth") or self._net_worth)

            # 4) 更新自身与小队成员排行
            self_key = f"self:{self._self_hero_id or 'player'}"
            self._players[self_key] = {
                "key": self_key,
                "name": self._self_name,
                "hero_id": self._self_hero_id,
                "damage": self._effective_total_damage_locked(),
                "kills": self._kills,
                "deaths": self._deaths,
                "assists": self._assists,
                "gpm": self._gpm,
                "damage_taken": self._damage_taken,
                "healing": self._healing_done,
                "is_self": True,
            }

            for ap in parsed.get("all_players") or []:
                ap_hid = str(ap.get("hero_id") or "")
                ap_raw_name = str(ap.get("name") or "")
                if (
                    ap.get("is_self")
                    or (ap_hid and self._self_hero_id and ap_hid == self._self_hero_id)
                    or (pname and ap_raw_name and ap_raw_name == pname)
                ):
                    continue
                ap_name = self.hero_name_map.get(ap_hid, "") or ap_raw_name or ap.get("slot") or "队友"
                pk = f"gsi:{ap.get('slot') or ap_name}"
                self._players[pk] = {
                    "key": pk,
                    "name": ap_name,
                    "hero_id": ap_hid,
                    "damage": int(ap.get("damage") or ap.get("hero_damage") or 0),
                    "kills": int(ap.get("kills") or 0),
                    "deaths": int(ap.get("deaths") or 0),
                    "assists": int(ap.get("assists") or 0),
                    "gpm": int(ap.get("gpm") or 0),
                    "damage_taken": 0,
                    "healing": 0,
                    "is_self": False,
                }

    # ------------------------------------------------------------------
    # 通道 2：官方 CombatLog 文本行解析与文件增量监听
    # ------------------------------------------------------------------
    def ingest_combatlog_line(self, line: str) -> bool:
        """解析单行 Dota 2 CombatLog 伤害或治疗记录，返回是否成功命中有效战斗事件。"""
        txt = (line or "").strip()
        if not txt:
            return False
        now = time.time()

        # 1) 英文伤害行
        m = _RE_CL_EN.search(txt)
        if not m:
            m = _RE_CL_ZH.search(txt)
        if m:
            attacker_raw = m.group("attacker").strip()
            ability_raw = (m.group("ability") or "普攻").strip()
            dmg = int(m.group("dmg"))
            if dmg <= 0 or dmg > 5_000_000:
                return False
            with self._lock:
                self._demo_mode = False
                self._sources_active["combatlog"] = True
                if self._session_started_at <= 0:
                    self._session_started_at = now
                    self._round_start_ts = now
                self._last_update_ts = now

                att_disp = _clean_entity_name(attacker_raw, self.hero_name_map)
                att_hid = attacker_raw[len("npc_dota_hero_"):] if attacker_raw.startswith("npc_dota_hero_") else ""
                is_self = bool(
                    (self._self_hero_id and att_hid == self._self_hero_id)
                    or (self._self_name and att_disp == self._self_name)
                )

                pk = f"self:{self._self_hero_id or 'player'}" if is_self else f"cl:{att_disp}"
                rec = self._players.get(pk)
                if rec is None:
                    rec = {
                        "key": pk,
                        "name": self._self_name if is_self else att_disp,
                        "hero_id": self._self_hero_id if is_self else att_hid,
                        "damage": 0,
                        "kills": 0,
                        "deaths": 0,
                        "assists": 0,
                        "gpm": 0,
                        "damage_taken": 0,
                        "healing": 0,
                        "is_self": is_self,
                    }
                    self._players[pk] = rec
                rec["damage"] = int(rec["damage"]) + dmg
                if is_self or not self._self_hero_id:
                    self._combatlog_self_damage += dmg
                    self._record_damage_delta_locked(dmg, now)
                    # 记录技能/装备来源明细
                    sk_name = _clean_entity_name(ability_raw)
                    sk = self._skills.get(sk_name)
                    if sk is None:
                        sk = {"name": sk_name, "damage": 0, "hits": 0, "max_hit": 0}
                        self._skills[sk_name] = sk
                    sk["damage"] += dmg
                    sk["hits"] += 1
                    if dmg > sk["max_hit"]:
                        sk["max_hit"] = dmg
            return True

        # 2) 治疗行
        mh = _RE_CL_HEAL_EN.search(txt)
        if mh:
            heal_val = int(mh.group("heal"))
            if 0 < heal_val < 500_000:
                with self._lock:
                    self._sources_active["combatlog"] = True
                    self._healing_done += heal_val
                return True
        return False

    def configure_combatlog(self, enabled: bool, file_path: Optional[str] = None) -> Dict[str, Any]:
        with self._lock:
            if file_path:
                self._cl_path = Path(file_path)
            self._cl_enabled = bool(enabled)
            if self._cl_enabled:
                if self._cl_path and self._cl_path.exists():
                    try:
                        self._cl_offset = self._cl_path.stat().st_size
                    except Exception:
                        self._cl_offset = 0
                if not self._cl_thread or not self._cl_thread.is_alive():
                    self._cl_stop.clear()
                    self._cl_thread = threading.Thread(target=self._tail_loop, daemon=True)
                    self._cl_thread.start()
            else:
                self._cl_stop.set()
        return self.get_combatlog_status()

    def get_combatlog_status(self) -> Dict[str, Any]:
        p = self._cl_path
        return {
            "enabled": bool(self._cl_enabled),
            "path": str(p) if p else "",
            "exists": bool(p and p.exists()),
            "console_cmd": 'dota_combatlog_file "combatlog.txt"',
        }

    def _tail_loop(self) -> None:
        while not self._cl_stop.is_set():
            p = self._cl_path
            if self._cl_enabled and p and p.exists():
                try:
                    sz = p.stat().st_size
                    if sz < self._cl_offset:
                        self._cl_offset = 0
                    if sz > self._cl_offset:
                        with open(p, "r", encoding="utf-8", errors="ignore") as fp:
                            fp.seek(self._cl_offset)
                            chunk = fp.read(256 * 1024)
                            self._cl_offset = fp.tell()
                        for ln in chunk.splitlines():
                            self.ingest_combatlog_line(ln)
                except Exception:
                    pass
            time.sleep(0.35)

    def stop(self) -> None:
        self._cl_stop.set()

    # ------------------------------------------------------------------
    # 通道 3：战绩板 / 关卡结算 OCR 伤害数字捕捉
    # ------------------------------------------------------------------
    def ingest_ocr_damage_rows(self, rows: List[Dict[str, Any]]) -> int:
        """接收从记分板 / Boss 结算画面 OCR 提取出的小队伤害条目并合并到排行榜。"""
        if not rows:
            return 0
        now = time.time()
        added = 0
        with self._lock:
            self._sources_active["ocr"] = True
            if self._session_started_at <= 0:
                self._session_started_at = now
                self._round_start_ts = now
            for r in rows:
                dmg = int(r.get("damage") or 0)
                if dmg <= 0:
                    continue
                hid = str(r.get("hero_id") or "")
                nm = str(r.get("name") or self.hero_name_map.get(hid, "") or "队友")
                is_self = bool(r.get("is_self") or (hid and hid == self._self_hero_id))
                pk = f"self:{self._self_hero_id or 'player'}" if is_self else f"ocr:{hid or nm}"
                prev = self._players.get(pk) or {
                    "key": pk, "name": nm, "hero_id": hid, "damage": 0,
                    "kills": 0, "deaths": 0, "assists": 0, "gpm": 0,
                    "damage_taken": 0, "healing": 0, "is_self": is_self,
                }
                if dmg > int(prev["damage"]):
                    delta = dmg - int(prev["damage"])
                    prev["damage"] = dmg
                    if is_self:
                        self._record_damage_delta_locked(delta, now)
                        self._gsi_damage_total = max(self._gsi_damage_total, dmg)
                if r.get("kills"):
                    prev["kills"] = max(int(prev["kills"]), int(r["kills"]))
                self._players[pk] = prev
                added += 1
        return added

    # ------------------------------------------------------------------
    # 示例演练数据（一键预览悬浮伤害条 + 4人排行 + 技能占比）
    # ------------------------------------------------------------------
    def load_demo_session(self) -> Dict[str, Any]:
        now = time.time()
        with self._lock:
            self._reset_locked(archive=False)
            self._demo_mode = True
            self._session_started_at = now - 165.0
            self._round_start_ts = now - 68.0
            self._last_update_ts = now
            self._combat_active_secs = 142.0
            self._self_hero_id = "gyrocopter"
            self._self_name = "矮人直升机"
            self._gsi_damage_total = 186420
            self._combatlog_self_damage = 186420
            self._damage_taken = 14280
            self._healing_done = 11650
            self._kills = 84
            self._deaths = 0
            self._assists = 36
            self._last_hits = 192
            self._gpm = 742
            self._xpm = 890
            self._peak_dps = 3120.0
            self._sources_active = {"gsi": True, "combatlog": True, "ocr": False}

            # 生成近 45 秒逼真 DPS 曲线
            import math
            base_sec = int(now) - 44
            for i in range(45):
                wave = 1450 + int(950 * abs(math.sin(i * 0.28)) + 320 * math.cos(i * 0.65))
                self._sec_buckets[base_sec + i] = wave
                if i >= 40:
                    self._recent_events.append((now - (44 - i), wave))

            self._players = {
                "self:gyrocopter": {
                    "key": "self:gyrocopter", "name": "矮人直升机 (你)", "hero_id": "gyrocopter",
                    "damage": 186420, "kills": 84, "deaths": 0, "assists": 36, "gpm": 742,
                    "damage_taken": 14280, "healing": 11650, "is_self": True,
                },
                "demo:lina": {
                    "key": "demo:lina", "name": "莉娜", "hero_id": "lina",
                    "damage": 152800, "kills": 68, "deaths": 1, "assists": 42, "gpm": 685,
                    "damage_taken": 11900, "healing": 4200, "is_self": False,
                },
                "demo:shredder": {
                    "key": "demo:shredder", "name": "伐木机", "hero_id": "shredder",
                    "damage": 94300, "kills": 41, "deaths": 0, "assists": 55, "gpm": 610,
                    "damage_taken": 38400, "healing": 18900, "is_self": False,
                },
                "demo:crystal_maiden": {
                    "key": "demo:crystal_maiden", "name": "水晶室女", "hero_id": "crystal_maiden",
                    "damage": 62150, "kills": 24, "deaths": 1, "assists": 79, "gpm": 540,
                    "damage_taken": 9800, "healing": 26400, "is_self": False,
                },
            }
            self._skills = {
                "高射火炮": {"name": "高射火炮", "damage": 76800, "hits": 412, "max_hit": 1480},
                "火箭弹幕": {"name": "火箭弹幕", "damage": 46200, "hits": 320, "max_hit": 640},
                "普通攻击": {"name": "普通攻击", "damage": 35120, "hits": 168, "max_hit": 1220},
                "雷神之锤": {"name": "雷神之锤", "damage": 19800, "hits": 144, "max_hit": 380},
                "召唤飞弹": {"name": "召唤飞弹", "damage": 8500, "hits": 24, "max_hit": 920},
            }
            self._rounds = [
                {"round": 1, "label": "Act 1 · 麦尔朗造物", "damage": 64200, "dps": 1126.3, "duration_sec": 57, "peak_dps": 1980.0, "kills": 31, "damage_taken": 4800, "ended_at": int(now - 95)},
                {"round": 2, "label": "Act 2 · 双生噬魂鬼", "damage": 122220, "dps": 1797.4, "duration_sec": 68, "peak_dps": 3120.0, "kills": 53, "damage_taken": 9480, "ended_at": int(now - 5)},
            ]
        return self.get_snapshot()

    # ------------------------------------------------------------------
    # 快照输出 & 一键战报摘要
    # ------------------------------------------------------------------
    def get_snapshot(self) -> Dict[str, Any]:
        now = time.time()
        with self._lock:
            elapsed = max(0.0, (now - self._session_started_at) if self._session_started_at > 0 else 0.0)
            total_dmg = self._effective_total_damage_locked()
            live_dps = self._compute_live_dps_locked(now, 5.0)
            denom = max(1.0, self._combat_active_secs if self._combat_active_secs >= 3.0 else elapsed)
            avg_dps = round(total_dmg / denom, 1) if total_dmg > 0 else 0.0

            # 45 秒趋势折线
            now_s = int(now)
            sparkline = [int(self._sec_buckets.get(now_s - 44 + i, 0)) for i in range(45)]

            # 小队成员排序与占比
            players_raw = sorted(self._players.values(), key=lambda p: (int(p.get("damage", 0)), int(p.get("kills", 0))), reverse=True)
            team_total_dmg = max(1, sum(int(p.get("damage", 0)) for p in players_raw))
            players_out = []
            for p in players_raw[:5]:
                pd = int(p.get("damage", 0))
                players_out.append({
                    **p,
                    "damage_str": format_compact_num(pd),
                    "dps": round(pd / max(1.0, elapsed), 1) if elapsed > 0 else 0.0,
                    "share_pct": round(100.0 * pd / team_total_dmg, 1) if pd > 0 else 0.0,
                })

            # 技能/装备伤害明细排序与占比
            skills_raw = sorted(self._skills.values(), key=lambda sk: int(sk.get("damage", 0)), reverse=True)
            sk_total = max(1, sum(int(sk.get("damage", 0)) for sk in skills_raw))
            skills_out = []
            for sk in skills_raw[:8]:
                sd = int(sk.get("damage", 0))
                skills_out.append({
                    **sk,
                    "damage_str": format_compact_num(sd),
                    "share_pct": round(100.0 * sd / sk_total, 1) if sd > 0 else 0.0,
                })

            return {
                "active": bool(self._session_started_at > 0),
                "demo_mode": self._demo_mode,
                "sources": dict(self._sources_active),
                "combatlog": self.get_combatlog_status(),
                "self_hero_id": self._self_hero_id,
                "self_name": self._self_name,
                "elapsed_sec": int(round(elapsed)),
                "total_damage": total_dmg,
                "total_damage_str": format_compact_num(total_dmg),
                "live_dps": live_dps,
                "live_dps_str": format_compact_num(live_dps),
                "peak_dps": round(self._peak_dps, 1),
                "peak_dps_str": format_compact_num(self._peak_dps),
                "avg_dps": avg_dps,
                "avg_dps_str": format_compact_num(avg_dps),
                "damage_taken": self._damage_taken,
                "damage_taken_str": format_compact_num(self._damage_taken),
                "healing_done": self._healing_done,
                "healing_done_str": format_compact_num(self._healing_done),
                "kills": self._kills,
                "deaths": self._deaths,
                "assists": self._assists,
                "last_hits": self._last_hits,
                "gpm": self._gpm,
                "xpm": self._xpm,
                "net_worth": self._net_worth,
                "players": players_out,
                "skills": skills_out,
                "sparkline": sparkline,
                "rounds": list(self._rounds),
                "round_index": self._round_index,
                "updated_at": int(self._last_update_ts),
            }

    def build_chat_report(self) -> str:
        snap = self.get_snapshot()
        if not snap["active"]:
            return "【迷乱奇境伤害统计】当前尚无战斗数据（开启官方 GSI 或按演示即可查看）。"
        lines = [
            f"【迷乱奇境伤害战报】{snap['self_name']} | 总伤 {snap['total_damage_str']} | 实时DPS {snap['live_dps_str']}/s (峰值 {snap['peak_dps_str']}/s) | 击杀 {snap['kills']} | 承伤 {snap['damage_taken_str']} | 回血 {snap['healing_done_str']}"
        ]
        if len(snap["players"]) >= 2:
            p_str = " / ".join(
                f"{p['name']} {p['damage_str']}({p['share_pct']:.0f}%)"
                for p in snap["players"][:4]
            )
            lines.append(f"小队输出排行：{p_str}")
        if snap["skills"]:
            s_str = " / ".join(
                f"{sk['name']} {sk['share_pct']:.0f}%"
                for sk in snap["skills"][:4]
            )
            lines.append(f"主要伤害来源：{s_str}")
        return "\n".join(lines)
