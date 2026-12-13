# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置：生成单文件免安装 Windows 可执行程序 `dist/MidwayOfMadness.exe`。"""

from pathlib import Path
from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH).resolve()

datas = [
    (str(ROOT / "web"), "web"),
    (str(ROOT / "advisor" / "ocr_boxes.ps1"), "advisor"),
]

# 可选自带中文字体目录（assets/fonts/）：精简版 Windows 缺微软雅黑时保证 HUD 中文可渲染
fonts_dir = ROOT / "assets" / "fonts"
if fonts_dir.is_dir() and any(fonts_dir.iterdir()):
    datas.append((str(fonts_dir), "assets/fonts"))

# 内置离线 7.42a 图鉴缓存与 Valve 官方英雄/装备图标（双击 EXE 零等待离线秒开）
seed_cache = ROOT / "data" / "cache" / "midway_data.json"
if seed_cache.is_file():
    datas.append((str(seed_cache), "seed_data/cache"))

seed_portraits = ROOT / "data" / "portraits"
if seed_portraits.is_dir():
    datas.append((str(seed_portraits), "seed_data/portraits"))

binaries = []
hiddenimports = [
    "webview.platforms.edgechromium",
    "webview.platforms.winforms",
    "clr",
    "System",
    "System.Windows.Forms",
    "System.Threading",
    "flask",
    "werkzeug",
    "jinja2",
    "requests",
    "cv2",
    "numpy",
    "PIL",
    "PIL.ImageGrab",
    "winsound",
]

for pkg in ("webview", "pythonnet", "clr_loader"):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

excludes = [
    "matplotlib",
    "scipy",
    "pandas",
    "torch",
    "tensorflow",
    "sklearn",
    "tkinter",
    "PyQt5",
    "PyQt6",
    "PySide2",
    "PySide6",
    "wx",
    "pytest",
    "IPython",
    "jupyter",
    "notebook",
    "docx",
    "openpyxl",
    "pptx",
    "fitz",
    "pymupdf",
]

a = Analysis(
    [str(ROOT / "app.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="MidwayOfMadness",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ROOT / "assets" / "app_icon.ico"),
)
