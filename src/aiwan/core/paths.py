"""路径解析：冻结（PyInstaller）与开发模式下的资源、数据目录。"""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_DIR_NAME = "MarukoToolbox-Aiwan"


def is_frozen() -> bool:
    """是否运行在 PyInstaller 打包后的环境。"""
    return getattr(sys, "frozen", False)


def bundle_dir() -> Path:
    """只读资源所在目录（打包后为解压目录，开发时为包所在目录）。"""
    if is_frozen():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass)
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def exe_dir() -> Path:
    """可执行文件所在目录（打包后即安装目录）。"""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent.parent


def resource_path(*parts: str) -> Path:
    """定位随程序分发的资源文件。"""
    return bundle_dir().joinpath(*parts)


def bin_dir() -> Path:
    """内置 FFmpeg 所在目录。"""
    candidates = [
        exe_dir() / "bin",
        bundle_dir() / "bin",
        Path(__file__).resolve().parent.parent / "bin",
    ]
    for c in candidates:
        if (c / "ffmpeg.exe").exists() or (c / "ffmpeg").exists():
            return c
    return candidates[0]


def data_dir() -> Path:
    """用户数据目录（配置、预设、日志）。"""
    base = os.environ.get("APPDATA") or os.environ.get("LOCALAPPDATA")
    if base:
        root = Path(base) / APP_DIR_NAME
    else:
        root = Path.home() / f".{APP_DIR_NAME.lower()}"
    root.mkdir(parents=True, exist_ok=True)
    return root


def logs_dir() -> Path:
    d = data_dir() / "logs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def presets_dir() -> Path:
    d = data_dir() / "presets"
    d.mkdir(parents=True, exist_ok=True)
    return d


def default_output_dir() -> Path:
    """默认输出目录，优先与输入文件同目录。"""
    d = data_dir() / "output"
    d.mkdir(parents=True, exist_ok=True)
    return d


def temp_dir() -> Path:
    d = data_dir() / "temp"
    d.mkdir(parents=True, exist_ok=True)
    return d
