"""统一路径解析模块：同时兼容源码运行与 PyInstaller 打包单文件 EXE 运行。

规则：
- 只读打包资产（`web/`、`advisor/ocr_boxes.ps1`、`seed_data/`）统一从 `BUNDLE_DIR`（`sys._MEIPASS`）读取。
- 可写运行数据（`app.log`、`app.pid`、`cache/`、`portraits/`）：
  - 源码模式：固定为项目根目录 `data/`；
  - EXE 打包模式：若 EXE 同级目录已存在 `data/` 则走绿色便携模式，否则自动落到 `%LOCALAPPDATA%\\MidwayAdvisor\\data`（直接放桌面双击也不会在桌面建杂乱文件夹），并自动从内置 `seed_data/` 秒级初始化离线图鉴与图标。
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

IS_FROZEN: bool = bool(getattr(sys, "frozen", False))
BUNDLE_DIR: Path = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
APP_DIR: Path = Path(sys.executable).resolve().parent if IS_FROZEN else Path(__file__).resolve().parent.parent
WEB_DIR: Path = BUNDLE_DIR / "web"
OCR_SCRIPT_PATH: Path = BUNDLE_DIR / "advisor" / "ocr_boxes.ps1"
ASSETS_DIR: Path = BUNDLE_DIR / "assets"
FONTS_DIR: Path = ASSETS_DIR / "fonts"
SEED_DATA_DIR: Path = BUNDLE_DIR / "seed_data"


def get_data_dir() -> Path:
    if not IS_FROZEN:
        return APP_DIR / "data"
    portable = APP_DIR / "data"
    if portable.is_dir():
        return portable
    local_app = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(local_app) / "MidwayAdvisor" / "data"


def seed_bundled_data(target_data_dir: Path | None = None) -> None:
    """首次运行或升级新版 EXE 时，将内置的离线图鉴缓存与官方装备/英雄图标增量同步到可写数据目录。"""
    if not IS_FROZEN or not SEED_DATA_DIR.is_dir():
        return
    dst_root = target_data_dir or get_data_dir()
    dst_root.mkdir(parents=True, exist_ok=True)
    for src in SEED_DATA_DIR.rglob("*"):
        if not src.is_file():
            continue
        rel = src.relative_to(SEED_DATA_DIR)
        dst = dst_root / rel
        should_copy = not dst.exists()
        if not should_copy and rel.name == "midway_data.json":
            # 若新版 EXE 内置图鉴包含更多英雄或更新时间戳，自动覆盖旧本地缓存，确保新英雄立即生效
            try:
                import json as _json
                s_obj = _json.loads(src.read_text(encoding="utf-8"))
                d_obj = _json.loads(dst.read_text(encoding="utf-8"))
                if len(s_obj.get("heroes") or {}) > len(d_obj.get("heroes") or {}) or int(s_obj.get("fetched_at") or 0) > int(d_obj.get("fetched_at") or 0):
                    should_copy = True
            except Exception:
                should_copy = True
        if should_copy:
            dst.parent.mkdir(parents=True, exist_ok=True)
            try:
                shutil.copy2(src, dst)
            except Exception:
                pass
