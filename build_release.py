"""小丸工具箱爱丸版（ai重构）一键构建与验证脚本。

用法：
    runtime\\python\\python.exe build_release.py

前置条件：
    tools/ffmpeg/ 下放置 FFmpeg 9.1 的 ffmpeg.exe / ffprobe.exe / ffplay.exe
    runtime/python 为带 Tkinter 且已安装 PyInstaller、tkinterdnd2 的 Python 环境
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src" / "MarukoToolbox-Plus"
TOOLS = ROOT / "tools" / "ffmpeg"
DIST = ROOT / "dist"
WORK = ROOT / "build"
PY = ROOT / "runtime" / "python" / "python.exe"
APP_NAME = "小丸工具箱爱丸版（ai重构）"


def step(message):
    print(f"\n=== {message} ===", flush=True)


def main():
    if not PY.is_file():
        print(f"缺少 Python 运行时：{PY}")
        return 2
    for name in ("ffmpeg.exe", "ffprobe.exe"):
        if not (TOOLS / name).is_file():
            print(f"缺少 FFmpeg 组件：{TOOLS / name}")
            return 2
    step("检查 FFmpeg 版本")
    version = subprocess.run([str(TOOLS / "ffmpeg.exe"), "-version"], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.splitlines()
    print(version[0] if version else "<无输出>")

    step("源码语法检查")
    result = subprocess.run([str(PY), "-m", "compileall", "-q", str(SRC)])
    if result.returncode != 0:
        return result.returncode

    step("PyInstaller onedir 打包")
    env = dict(os.environ)
    env["MARUKO_PYTHON"] = str(ROOT / "runtime" / "python")
    env["MARUKO_FFMPEG_DIR"] = str(TOOLS)
    DIST.mkdir(exist_ok=True)
    WORK.mkdir(exist_ok=True)
    cmd = [
        str(PY), "-m", "PyInstaller",
        str(SRC / "MarukoToolboxPlus.spec"),
        "--noconfirm",
        "--distpath", str(DIST),
        "--workpath", str(WORK),
    ]
    result = subprocess.run(cmd, cwd=str(SRC), env=env)
    if result.returncode != 0:
        return result.returncode

    out_dir = DIST / APP_NAME
    exe = out_dir / f"{APP_NAME}.exe"
    if not exe.is_file():
        print(f"未找到打包产物：{exe}")
        return 3
    for name in ("ffmpeg.exe", "ffprobe.exe"):
        if not (out_dir / name).is_file():
            print(f"发行包缺少 {name}")
            return 3

    step("复制文档与许可")
    for name in ("README-爱丸版.md", "功能对照与验证报告.md", "THIRD-PARTY-NOTICES.md", "craft-anything-逆向调查报告.md"):
        candidate = ROOT / "docs" / name
        if candidate.is_file():
            shutil.copy2(candidate, out_dir / name)
    shutil.copy2(SRC / "LICENSE", out_dir / "LICENSE-上游.txt")

    step("对发行包内 FFmpeg 运行烟雾测试")
    env["MARUKO_FFMPEG"] = str(out_dir / "ffmpeg.exe")
    result = subprocess.run([str(PY), str(ROOT / "tests" / "smoke_test.py")], env=env)
    if result.returncode != 0:
        print("烟雾测试未全部通过，请检查上方输出")
        return 4

    total = sum(f.stat().st_size for f in out_dir.rglob("*") if f.is_file())
    step("构建完成")
    print(f"发行目录：{out_dir}")
    print(f"主程序：{exe}")
    print(f"文件数：{sum(1 for f in out_dir.rglob('*') if f.is_file())}，总大小：{total / 1024 / 1024:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
