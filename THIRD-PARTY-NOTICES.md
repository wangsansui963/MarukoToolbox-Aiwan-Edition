# 第三方许可说明

本发行包含以下第三方组件，各自权利归原作者所有。

## 1. MarukoToolbox-Rewrite（上游源码）

- 项目：https://github.com/arenascats/MarukoToolbox-Rewrite
- 许可：Apache License 2.0
- 使用方式：复制其 Python/Tkinter 实现作为本项目的功能底座，并做缺陷修复与体验改进
- 许可全文：随发行包提供 `LICENSE-上游.txt`
- 依 Apache-2.0 第 4 条，本文件记录了对其源码的修改；原项目版权声明与许可文本保持原样

## 2. FFmpeg 9.1（随程序附带的可执行文件）

- 项目：https://ffmpeg.org/
- 版本：9.1（2026-11-20 官方稳定版）
- Windows 构建来源：https://www.gyan.dev/ffmpeg/builds/（`ffmpeg-release-essentials`）
- 许可：`ffmpeg.exe -L` 实测输出为 **GNU GPL version 3 或更高版本**（"either version 3 of the License, or (at your option) any later version"）；该 essentials 构建启用了 `--enable-gpl --enable-version3`，含 libx264、libx265、libaom-av1 等
- 实测版本行：`ffmpeg version 9.1-essentials_build-www.gyan.dev Copyright (c) 2000-2026 the FFmpeg developers`
- 源码获取：https://ffmpeg.org/download.html
- 本程序仅通过命令行调用 `ffmpeg.exe` / `ffprobe.exe` / `ffplay.exe`，不链接其库，也不修改其二进制

## 3. Python 运行时与打包组件

- CPython：https://www.python.org/（PSF License）
- Tk / Tcl、tkinterdnd2、PyInstaller：随打包产物附带其运行时文件，许可分别见各自项目
- 这些组件仅在构建期使用或作为运行时依赖打进 onedir 目录

## 4. 原版小丸工具箱 236

- 本次仅对用户提供的 InstallShield 安装启动器做只读静态分析，未包含、未再分发其任何二进制或资源文件
- 原版名称与功能描述仅用于对照说明，权利归原作者所有
