"""剪贴板编码回归测试：验证中文摘要写入 Windows 剪贴板后逐字节无损。

历史缺陷（issue #1）：`copy_to_clipboard` 把 UTF-8 字节流通过管道喂给
`powershell -Command "$input | Set-Clipboard"`，而 Windows PowerShell 5.1
按当前 ANSI/OEM 代码页（简中系统为 GBK/cp936）解码 stdin，导致
「【迷乱奇境构筑】」被写成「銆愯糠涔卞澧冩瀯绛戙€戙」式乱码。

本测试只依赖标准库与 advisor.overlay，不加载 cv2 / flask，可在任意 Windows
Python 上直接运行：`python -m unittest tests.test_clipboard -v`
"""

from __future__ import annotations

import ctypes
import sys
import time
import unittest
from ctypes import wintypes
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from advisor.overlay import _copy_via_powershell, _copy_via_win32, copy_to_clipboard  # noqa: E402

CF_UNICODETEXT = 13

# 与 issue #1 中实际被破坏的摘要同源样本，覆盖标题符号、括号、全角标点与换行
SAMPLE = (
    "【迷乱奇境构筑】昆卡(幽灵船流) | 难度:小丑(买命500金) | 小队:昆卡\r\n"
    "开局加点：主 W(潮汐使者) → 前 1Q(涌流) → 1级 E(X标记) → 本 R(幽灵船)\r\n"
    "必抢纪念品：船长驾轮(S)、克拉劈斧弯刀(S)、亚巴顿之矛(S)、小小船(S)\r\n"
    "核心古董合成：朱红长剑[辉耀+赤红甲]；法术棱长[加速护符+极限法球]\r\n"
    "终局要点：科里奥克奇 65 护甲，地暗停手进聚光圈，第一时间拆救人箱！"
)

# 典型的 UTF-8 被按 GBK 解码后的产物，出现任意一个即说明链路又走回管道
MOJIBAKE_MARKERS = ("锛", "銆", "鐨", "涓", "鏄", "寮", "缁", "㈠", "\ufffd")


def read_clipboard() -> str:
    """用 Win32 API 读取 CF_UNICODETEXT 原始内容（绕过 PowerShell 自身编码）。"""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = wintypes.LPVOID
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalUnlock.restype = wintypes.BOOL
    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.GetClipboardData.argtypes = [wintypes.UINT]
    user32.GetClipboardData.restype = wintypes.HANDLE
    user32.CloseClipboard.restype = wintypes.BOOL

    if not user32.OpenClipboard(None):
        raise RuntimeError("无法打开剪贴板")
    try:
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return ""
        ptr = kernel32.GlobalLock(handle)
        if not ptr:
            return ""
        try:
            return ctypes.wstring_at(ptr)
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


def wait_clipboard(expected: str, timeout: float = 3.0, interval: float = 0.05) -> str:
    """轮询读取剪贴板直到内容匹配或超时。

    剪贴板是跨进程共享资源：写入方刚 SetClipboardData 成功时，其它进程（剪贴板
    管理器、IDE 的粘贴历史钩子）可能瞬间改写或清空，直接读会拿到空串。这里做
    有界轮询，既避免假失败，也不会掩盖真正的编码错误。
    """
    deadline = time.monotonic() + timeout
    got = ""
    while time.monotonic() < deadline:
        try:
            got = read_clipboard()
        except RuntimeError:
            got = ""
        if got == expected:
            return got
        time.sleep(interval)
    return got


class TestClipboardEncoding(unittest.TestCase):
    maxDiff = None

    def assertCopied(self, expected: str, msg: str = "") -> None:
        self.assertTrue(copy_to_clipboard(expected), msg or "写入剪贴板失败")
        got = wait_clipboard(expected)
        self.assertEqual(got, expected)

    def test_win32_path_is_lossless(self) -> None:
        self.assertTrue(_copy_via_win32(SAMPLE), "Win32 原生写入剪贴板失败")
        self.assertEqual(wait_clipboard(SAMPLE), SAMPLE)

    def test_powershell_fallback_is_lossless(self) -> None:
        self.assertTrue(_copy_via_powershell(SAMPLE), "EncodedCommand 兜底通道失败")
        self.assertEqual(wait_clipboard(SAMPLE), SAMPLE)

    def test_public_api_normalizes_newlines_only(self) -> None:
        self.assertTrue(copy_to_clipboard(SAMPLE))
        got = wait_clipboard(SAMPLE)
        # 只允许换行符归一化为 CRLF，正文不允许任何字符变化
        self.assertEqual(got.replace("\r\n", "\n"), SAMPLE.replace("\r\n", "\n"))

    def test_no_mojibake_markers(self) -> None:
        self.assertTrue(copy_to_clipboard(SAMPLE))
        got = wait_clipboard(SAMPLE)
        for marker in MOJIBAKE_MARKERS:
            self.assertNotIn(marker, got, f"剪贴板出现乱码标记 {marker!r}")

    def test_empty_text_returns_false(self) -> None:
        self.assertFalse(copy_to_clipboard(""))

    def test_long_text_roundtrip(self) -> None:
        payload = "\r\n".join(f"第{i}行：必抢纪念品 船长驾轮(S)、亚巴顿之矛(S)" for i in range(1, 40))
        self.assertCopied(payload)


if __name__ == "__main__":
    unittest.main(verbosity=2)
