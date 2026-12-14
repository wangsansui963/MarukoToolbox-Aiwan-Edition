# -*- mode: python ; coding: utf-8 -*-
"""小丸工具箱爱丸版（ai重构） onedir 打包配置。

所有路径均由本 spec 所在位置推导，不依赖原作者机器上的绝对路径。
运行：python -m PyInstaller MarukoToolboxPlus.spec --distpath <输出目录> --workpath <临时目录>
"""

import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules


project_dir = Path(globals().get("SPECPATH", os.getcwd())).resolve()
workspace = project_dir.parents[1]
python_dir = Path(os.environ.get("MARUKO_PYTHON", str(workspace / "runtime" / "python")))
ffmpeg_dir = Path(os.environ.get("MARUKO_FFMPEG_DIR", str(workspace / "tools" / "ffmpeg")))
icon_file = project_dir / "gzya5-3b5gl-001.ico"
tcl_root = python_dir / "tcl"
tkdnd_root = python_dir / "Lib" / "site-packages" / "tkinterdnd2" / "tkdnd"

# 二进制素材（图标 / 图片）不随源码仓库分发，缺失时仍可正常打包。
datas = []
if icon_file.is_file():
    datas.append((str(icon_file), "."))
for name in ("logo.png", "loading.gif", "LICENSE", "README.md"):
    candidate = project_dir / name
    if candidate.is_file():
        datas.append((str(candidate), "."))

for tcl_data in sorted(tcl_root.glob("tcl*")):
    if tcl_data.is_dir():
        datas.append((str(tcl_data), "_tcl_data"))
for tk_data in sorted(tcl_root.glob("tk*")):
    if tk_data.is_dir():
        datas.append((str(tk_data), "_tk_data"))
for zipped in ("libtcl9.0.5.zip", "libtk9.0.5.zip"):
    candidate = tcl_root / zipped
    if candidate.is_file():
        datas.append((str(candidate), "tcl"))

if tkdnd_root.is_dir():
    datas.append((str(tkdnd_root), "tkinterdnd2/tkdnd"))
datas += collect_data_files("tkinterdnd2")

binaries = []
for name in ("ffmpeg.exe", "ffprobe.exe"):
    candidate = ffmpeg_dir / name
    if candidate.is_file():
        binaries.append((str(candidate), "."))
for name in ("_tkinter.pyd", "tcl9tk90.dll", "tcl86t.dll", "tk86t.dll"):
    candidate = python_dir / "DLLs" / name
    if candidate.is_file():
        binaries.append((str(candidate), "."))

hiddenimports = ["tkinter", "_tkinter", "tkinterdnd2", "tkinterdnd2.TkinterDnD"]
hiddenimports += collect_submodules("tkinter")
hiddenimports += collect_submodules("tkinterdnd2")

a = Analysis(
    ["main.py"],
    pathex=[str(project_dir)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[str(project_dir / "hooks")],
    hooksconfig={},
    runtime_hooks=[str(project_dir / "pyi_rth_tk_env.py")],
    excludes=[],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="小丸工具箱爱丸版（ai重构）",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    contents_directory=".",
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=[str(icon_file)] if icon_file.is_file() else [],
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="小丸工具箱爱丸版（ai重构）",
)
