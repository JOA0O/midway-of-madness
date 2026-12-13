"""Windows 原生 WebView2 置顶悬浮窗 + Win32 GetAsyncKeyState 全局热键管理（零游戏进程注入，VAC 安全）。

使用 `GetAsyncKeyState` 硬件键态轮询（20ms 边沿触发）：
- 在 DirectX / Vulkan / Raw Input 游戏（Dota 2）内稳定响应，不被游戏吞键
- 三选一 30 秒倒计时中按 `]` 一键截屏识别三张卡并立刻打分推荐，不冲突游戏键位
- 零 DLL 注入、零键盘钩子、零内存读取

默认热键（适配 60%/65% 小配列键盘，不与 Dota 2 技能/物品键位冲突）：
- ]（右方括号，兼容 Alt+S）：一键智能截屏（自动识别三选一卡片或 4 人小队阵容）
- [（左方括号，兼容 Alt+D）：一键显示 / 隐藏悬浮窗
- \（反斜杠，兼容 Alt+C）：一键复制当前局构筑速查摘要（可直接粘贴到队内聊天）
- =（等号，兼容 Alt+O）：循环切换悬浮窗透明度（96% / 84% / 70%）
"""

from __future__ import annotations

import base64
import ctypes
import threading
import time
import webbrowser
import winsound
from typing import Callable, Optional

user32 = ctypes.windll.user32

# Win32 窗口常量
GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
LWA_ALPHA = 0x00000002

HWND_TOPMOST = -1
HWND_NOTOPMOST = -2
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_NOACTIVATE = 0x0010

SW_HIDE = 0
SW_SHOW = 5
SW_SHOWNOACTIVATE = 4

# 虚拟键码
VK_MENU = 0x12       # Alt
VK_S = 0x53
VK_D = 0x44
VK_C = 0x43
VK_O = 0x4F
VK_X = 0x58
VK_H = 0x48
VK_A = 0x41
VK_OEM_1 = 0xBA      # ;
VK_OEM_4 = 0xDB      # [
VK_OEM_5 = 0xDC      # \
VK_OEM_6 = 0xDD      # ]
VK_OEM_7 = 0xDE      # '
VK_OEM_PLUS = 0xBB   # =
VK_OEM_MINUS = 0xBD  # -


def play_cue(kind: str = "trigger") -> None:
    """极轻短促提示音，方便在全屏/无边框游戏内确认热键已响应。"""
    def _beep() -> None:
        try:
            if kind == "trigger":
                winsound.Beep(880, 55)
            elif kind == "done":
                winsound.Beep(1175, 70)
            elif kind == "pick":
                winsound.Beep(988, 45)
                winsound.Beep(1318, 65)
            elif kind == "copy":
                winsound.Beep(1046, 50)
                winsound.Beep(1318, 65)
            elif kind == "error":
                winsound.Beep(420, 120)
        except Exception:
            pass
    threading.Thread(target=_beep, daemon=True).start()


def _copy_via_win32(text: str) -> bool:
    """直接写 CF_UNICODETEXT，全程 UTF-16 内存传递，不经过任何子进程/管道编码转换。"""
    from ctypes import wintypes

    CF_UNICODETEXT = 13
    GMEM_MOVEABLE = 0x0002

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    user32 = ctypes.WinDLL("user32", use_last_error=True)

    kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = wintypes.LPVOID
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalUnlock.restype = wintypes.BOOL
    kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalFree.restype = wintypes.HGLOBAL
    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.EmptyClipboard.restype = wintypes.BOOL
    user32.CloseClipboard.restype = wintypes.BOOL
    user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    user32.SetClipboardData.restype = wintypes.HANDLE

    # 剪贴板可能被其它进程短暂占用，重试若干次再放弃
    opened = False
    for _ in range(10):
        if user32.OpenClipboard(None):
            opened = True
            break
        time.sleep(0.05)
    if not opened:
        return False

    try:
        if not user32.EmptyClipboard():
            return False
        buf = ctypes.create_unicode_buffer(text)  # 自带结尾 \0
        size = ctypes.sizeof(buf)
        h = kernel32.GlobalAlloc(GMEM_MOVEABLE, size)
        if not h:
            return False
        ptr = kernel32.GlobalLock(h)
        if not ptr:
            kernel32.GlobalFree(h)
            return False
        try:
            ctypes.memmove(ptr, ctypes.addressof(buf), size)
        finally:
            kernel32.GlobalUnlock(h)
        if not user32.SetClipboardData(CF_UNICODETEXT, h):
            kernel32.GlobalFree(h)
            return False
        return True
    finally:
        user32.CloseClipboard()


def _copy_via_powershell(text: str) -> bool:
    """兜底通道：把文本以 Base64 内嵌进 -EncodedCommand，彻底绕开 stdin 代码页解码。"""
    import subprocess

    encoded = base64.b64encode(text.encode("utf-8")).decode("ascii")
    # Set-Clipboard 偶尔因剪贴板被其它进程占用而抛 CLIPBRD_E_CANT_OPEN，脚本内重试
    script = (
        "$t=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('" + encoded + "'));"
        "for($i=0;$i -lt 10;$i++){"
        "  try{ Set-Clipboard -Value $t; exit 0 }"
        "  catch{ Start-Sleep -Milliseconds 60 }"
        "}"
        "exit 1"
    )
    cmd = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    try:
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        p = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", cmd],
            capture_output=True,
            timeout=12,
            creationflags=creationflags,
        )
        return p.returncode == 0
    except Exception:
        return False


def copy_to_clipboard(text: str) -> bool:
    """将字符串可靠写入 Windows 系统剪贴板（UTF-16 原生写入，无编码损失，无需额外依赖）。"""
    if not text:
        return False
    # 剪贴板规范使用 CRLF 换行，避免粘贴到聊天框后行尾错位
    normalized = str(text).replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\r\n")
    if _copy_via_win32(normalized):
        return True
    return _copy_via_powershell(normalized)


def _is_down(vk: int) -> bool:
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


class GlobalHotkeyListener(threading.Thread):
    """基于 Win32 GetAsyncKeyState 20ms 轮询的全局热键监听器（游戏内稳定不丢键）。"""

    def __init__(
        self,
        on_scan: Callable[[], None],
        on_toggle: Callable[[], None],
        on_copy: Callable[[], None],
        on_opacity: Callable[[], None],
        on_clear_hud: Optional[Callable[[], None]] = None,
        on_hover_scan: Optional[Callable[[], None]] = None,
        on_toggle_left_hud: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(daemon=True)
        self.on_scan = on_scan
        self.on_toggle = on_toggle
        self.on_copy = on_copy
        self.on_opacity = on_opacity
        self.on_clear_hud = on_clear_hud
        self.on_hover_scan = on_hover_scan
        self.on_toggle_left_hud = on_toggle_left_hud
        self._stop_evt = threading.Event()
        self.registered = {
            "] / Alt+S": True,
            "' / Alt+H": True,
            "; / Alt+A": True,
            "[ / Alt+D": True,
            "\\ / Alt+C": True,
            "= / Alt+O": True,
            "- / Alt+X": True,
        }

    def run(self) -> None:
        prev = {"scan": False, "hover": False, "toggle_left": False, "toggle": False, "copy": False, "opacity": False, "clear_hud": False}
        last_fire = {"scan": 0.0, "hover": 0.0, "toggle_left": 0.0, "toggle": 0.0, "copy": 0.0, "opacity": 0.0, "clear_hud": 0.0}
        cooldown = {"scan": 0.8, "hover": 0.45, "toggle_left": 0.3, "toggle": 0.25, "copy": 0.4, "opacity": 0.25, "clear_hud": 0.25}

        while not self._stop_evt.is_set():
            alt = _is_down(VK_MENU)
            now_state = {
                "scan": _is_down(VK_OEM_6) or (alt and _is_down(VK_S)),
                "hover": _is_down(VK_OEM_7) or (alt and _is_down(VK_H)),
                "toggle_left": _is_down(VK_OEM_1) or (alt and _is_down(VK_A)),
                "toggle": _is_down(VK_OEM_4) or (alt and _is_down(VK_D)),
                "copy": _is_down(VK_OEM_5) or (alt and _is_down(VK_C)),
                "opacity": _is_down(VK_OEM_PLUS) or (alt and _is_down(VK_O)),
                "clear_hud": _is_down(VK_OEM_MINUS) or (alt and _is_down(VK_X)),
            }
            now = time.monotonic()

            for name, cb in (
                ("scan", self.on_scan),
                ("hover", self.on_hover_scan),
                ("toggle_left", self.on_toggle_left_hud),
                ("toggle", self.on_toggle),
                ("copy", self.on_copy),
                ("opacity", self.on_opacity),
                ("clear_hud", self.on_clear_hud),
            ):
                if cb is not None and now_state[name] and not prev[name]:
                    if (now - last_fire[name]) >= cooldown[name]:
                        last_fire[name] = now
                        threading.Thread(target=cb, daemon=True).start()
                prev[name] = now_state[name]

            time.sleep(0.02)

    def stop(self) -> None:
        self._stop_evt.set()


class OverlayWindowController:
    """管理 pywebview 原生窗口的显隐、透明度、置顶与尺寸切换。"""

    WINDOW_TITLE = "Dota 2 迷乱奇境 PvE 构筑与三选一助手"

    def __init__(self, url: str) -> None:
        self.url = url
        self.window = None
        self._hwnd: Optional[int] = None
        self._visible = True
        self._topmost = True
        self._opacity_levels = [96, 84, 70]
        self._opacity_idx = 0
        self._layout_mode = "wide"  # "wide" | "compact" | "pill"

    def attach(self, window) -> None:
        self.window = window

    def _find_hwnd(self) -> Optional[int]:
        if self._hwnd and user32.IsWindow(self._hwnd):
            return self._hwnd
        hwnd = user32.FindWindowW(None, self.WINDOW_TITLE)
        if hwnd:
            self._hwnd = hwnd
        return self._hwnd

    def set_opacity(self, percent: int) -> int:
        pct = max(45, min(100, int(percent)))
        hwnd = self._find_hwnd()
        if hwnd:
            ex = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            if not (ex & WS_EX_LAYERED):
                user32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex | WS_EX_LAYERED)
            alpha = int(round(pct * 255 / 100.0))
            user32.SetLayeredWindowAttributes(hwnd, 0, alpha, LWA_ALPHA)
        return pct

    def cycle_opacity(self) -> int:
        self._opacity_idx = (self._opacity_idx + 1) % len(self._opacity_levels)
        return self.set_opacity(self._opacity_levels[self._opacity_idx])

    def set_topmost(self, flag: bool) -> bool:
        self._topmost = bool(flag)
        hwnd = self._find_hwnd()
        if hwnd:
            z = HWND_TOPMOST if self._topmost else HWND_NOTOPMOST
            user32.SetWindowPos(hwnd, z, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
        return self._topmost

    def show(self, steal_focus: bool = False) -> None:
        hwnd = self._find_hwnd()
        if hwnd:
            user32.ShowWindow(hwnd, SW_SHOW if steal_focus else SW_SHOWNOACTIVATE)
            if self._topmost:
                user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
            self._visible = True
        elif self.window:
            try:
                self.window.show()
                self._visible = True
            except Exception:
                pass

    def hide(self) -> None:
        hwnd = self._find_hwnd()
        if hwnd:
            user32.ShowWindow(hwnd, SW_HIDE)
            self._visible = False
        elif self.window:
            try:
                self.window.hide()
                self._visible = False
            except Exception:
                pass

    def toggle_visible(self) -> bool:
        if self._visible:
            self.hide()
        else:
            self.show(steal_focus=False)
        return self._visible

    def set_layout_mode(self, mode: str) -> str:
        if mode not in ("wide", "compact", "pill"):
            mode = "wide"
        self._layout_mode = mode
        if self.window:
            try:
                if mode == "pill":
                    self.window.resize(390, 54)
                elif mode == "compact":
                    self.window.resize(430, 760)
                else:
                    self.window.resize(1020, 740)
            except Exception:
                pass
        return self._layout_mode

    def set_compact(self, compact: bool) -> bool:
        self.set_layout_mode("compact" if compact else "wide")
        return bool(compact)

    def open_browser(self) -> None:
        webbrowser.open(self.url)

    def close(self) -> None:
        if self.window:
            try:
                self.window.destroy()
            except Exception:
                pass


class JsBridge:
    """暴露给前端 `window.pywebview.api` 调用的桌面原生控制接口。"""

    def __init__(self, ctrl: OverlayWindowController) -> None:
        self._ctrl = ctrl

    def set_opacity(self, pct: int) -> int:
        return self._ctrl.set_opacity(pct)

    def set_topmost(self, flag: bool) -> bool:
        return self._ctrl.set_topmost(flag)

    def set_compact(self, compact: bool) -> bool:
        return self._ctrl.set_compact(compact)

    def set_layout_mode(self, mode: str) -> str:
        return self._ctrl.set_layout_mode(mode)

    def hide_window(self) -> None:
        self._ctrl.hide()

    def open_browser(self) -> None:
        self._ctrl.open_browser()

    def close_app(self) -> None:
        self._ctrl.close()


def launch_overlay(
    url: str,
    ctrl: OverlayWindowController,
    on_ready: Optional[Callable[[], None]] = None,
) -> None:
    """启动原生 Edge WebView2 置顶悬浮窗（阻塞主线程直至窗口关闭）。"""
    import webview

    bridge = JsBridge(ctrl)
    window = webview.create_window(
        title=ctrl.WINDOW_TITLE,
        url=url,
        width=1020,
        height=740,
        min_size=(340, 50),
        frameless=True,
        easy_drag=False,
        on_top=True,
        background_color="#0d1117",
        js_api=bridge,
    )
    ctrl.attach(window)

    def _on_loaded() -> None:
        ctrl._find_hwnd()
        if on_ready:
            on_ready()

    window.events.loaded += _on_loaded
    webview.start(gui="edgechromium")
