"""一键打包：PyInstaller（one-dir）→ 内置 FFmpeg → Inno Setup 安装程序。

用法：``python packaging/build.py``
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
BUILD = ROOT / "build"
RELEASE = ROOT / "release"
APP_DIR = "MarukoToolbox-Aiwan"

ISCC_CANDIDATES = [
    Path(os.environ.get("ISCC_PATH", "")),
    Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"),
    Path(r"C:\Program Files\Inno Setup 6\ISCC.exe"),
    Path.home() / "AppData" / "Local" / "Programs" / "Inno Setup 6" / "ISCC.exe",
]


def log(message: str) -> None:
    print(f"[build] {message}", flush=True)


def read_version() -> str:
    """从 version.py 读取版本号，避免与源码不同步。"""
    text = (ROOT / "src" / "aiwan" / "version.py").read_text(encoding="utf-8")
    for line in text.splitlines():
        if line.startswith("VERSION"):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("无法从 version.py 读取版本号")


def find_iscc() -> Path:
    for candidate in ISCC_CANDIDATES:
        if candidate and candidate.is_file():
            return candidate
    found = shutil.which("iscc") or shutil.which("ISCC")
    if found:
        return Path(found)
    raise SystemExit("未找到 ISCC.exe，请先安装 Inno Setup 6 或设置 ISCC_PATH 环境变量。")


def run(cmd: list, cwd: Path | None = None) -> None:
    log("$ " + " ".join(str(c) for c in cmd))
    result = subprocess.run(cmd, cwd=str(cwd or ROOT))
    if result.returncode != 0:
        raise SystemExit(f"命令失败，退出码 {result.returncode}")


def dir_size(path: Path) -> int:
    total = 0
    for item in path.rglob("*"):
        if item.is_file():
            try:
                total += item.stat().st_size
            except OSError:
                pass
    return total


def human(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"


def main() -> int:
    started = time.time()

    version = read_version()
    dist_root = DIST / f"v{version}"
    log(f"版本 {version}，输出目录 {dist_root.relative_to(ROOT)}")

    if dist_root.exists():
        log("输出目录已存在，PyInstaller 将覆盖同名文件")
    RELEASE.mkdir(parents=True, exist_ok=True)

    # 1. PyInstaller
    spec = ROOT / "packaging" / "aiwan.spec"
    log("运行 PyInstaller …")
    run(
        [sys.executable, "-m", "PyInstaller", "--noconfirm", "--distpath", str(dist_root), str(spec)],
        cwd=ROOT,
    )

    app = dist_root / APP_DIR
    if not (app / f"{APP_DIR}.exe").exists():
        raise SystemExit("PyInstaller 未生成可执行文件")
    log(f"应用目录 {human(dir_size(app))}")

    # 2. 内置 FFmpeg
    bin_src = ROOT / "bin"
    bin_dst = app / "bin"
    bin_dst.mkdir(parents=True, exist_ok=True)
    copied = 0
    for name in ("ffmpeg.exe", "ffprobe.exe"):
        src = bin_src / name
        if not src.exists():
            raise SystemExit(f"缺少 {src}，请先准备内置 FFmpeg")
        shutil.copy2(src, bin_dst / name)
        copied += src.stat().st_size
    log(f"已内置 FFmpeg（{human(copied)}）")

    # 3. Inno Setup
    iscc = find_iscc()
    log(f"使用 {iscc}")
    run([str(iscc), f"/DMyAppVersion={version}", f"/DMyDistDir=..\\dist\\v{version}", str(ROOT / "packaging" / "installer.iss")], cwd=ROOT / "packaging")

    installers = sorted(RELEASE.glob(f"*{version}*.exe"))
    if not installers:
        raise SystemExit("未生成安装程序")
    for item in installers:
        log(f"安装包: {item.name}  {human(item.stat().st_size)}")

    log(f"完成，用时 {time.time() - started:.0f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
