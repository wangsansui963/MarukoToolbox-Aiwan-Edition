# 小丸工具箱爱丸版（ai重构）

基于 [arenascats/MarukoToolbox-Rewrite](https://github.com/arenascats/MarukoToolbox-Rewrite)（Apache-2.0）重构的 Windows 本地媒体处理工具箱，随程序附带 **FFmpeg 9.1**，不依赖系统 PATH 里的旧版 FFmpeg，也不需要账号、联网或云服务。

本项目由 AI 辅助完成静态逆向分析、缺陷修复、构建与回归测试，源码与构建脚本全部开放。

## 与上游版本相比改了什么

| 问题 | 爱丸版的处理 |
| --- | --- |
| 找不到 FFmpeg 时把字符串 `"ffmpeg"` 当作可用路径，界面误判为"环境正常" | `find_tool()` 找不到就返回空；环境检测页明确显示版本、可用编码器数量与 NVENC / AMF / QSV 状态 |
| 默认输出目录是 `D:\maru-output` 或 `C:\maru-output`，可能落在磁盘根目录 | 默认改为 `%USERPROFILE%\Documents\MarukoToolbox Plus\output` |
| `CPU AV1 (libsvtav1)` 在 essentials 构建中并不存在，选中即失败 | 增加 `CPU AV1 通用兼容 (libaom-av1)`，并让编码器列表按 `-encoders` 实际结果过滤 |
| Windows 上 `shlex.split(posix=False)` 会在引号内部继续按空格切分，中文/带空格路径的附加参数必然出错 | 新增保留反斜杠、支持引号内空格的 `split_extra_args()`；自定义命令、`x264 参数`、附加参数统一走该函数 |
| 输出文件可能与输入同路径，导致边读边写覆盖源文件 | 所有命令构建入口增加 `ensure_distinct_output()` 校验 |
| 崩溃日志写入当前工作目录，程序装在只读目录时写不进去 | 优先写程序目录，失败回退用户主目录，并弹出错误摘要 |
| 打包 spec 写死了原作者机器的 `C:\Users\sinzo\...` 和 `C:\ffmpeg-7.1.1\...` | 新 spec 全部从 spec 所在路径推导，可用环境变量覆盖 |
| Tk runtime hook 写死 `tcl8.6` / `tk8.6` | 改为自动探测 `tcl*` / `tk*`，兼容 Tk 9.0 |
| 没有可重复执行的验证 | 新增 `tests/smoke_test.py`，生成测试素材并真实执行压缩/音频/封装/截图/代理/复古/自定义命令；`build_release.py` 打包后自动对发行包内 FFmpeg 复跑 |

## 功能覆盖

保留上游全部页签与能力：视频压缩（CPU / NVIDIA / AMD / Intel，含 CRF、2PASS、自定义命令、变速、锐化、LUT、隐藏水印）、音频处理、常用工具（截取、分离音视频、幻灯片、左右声道复制）、字幕封装、AVS 脚本、反挤压、封装、复古格式、LUT 预览、MediaInfo 分析、任务队列与并发、Benchmark、预设系统、日间/黑暗模式、首次使用向导。

## 运行发行版

解压（或直接打开）`小丸工具箱爱丸版（ai重构）` 目录，双击 `小丸工具箱爱丸版（ai重构）.exe`。
目录内的 `ffmpeg.exe` / `ffprobe.exe` 是程序优先使用的版本，请勿删除；放一个新版 FFmpeg 到同一目录即可升级内核。

## 从源码运行

```bash
runtime\python\python.exe src\MarukoToolbox-Plus\main.py
```

把 `tools\ffmpeg\` 下的 `ffmpeg.exe` 与 `ffprobe.exe` 复制到 `src\MarukoToolbox-Plus\`，或加入 PATH。

## 从源码构建

```bash
runtime\python\python.exe -m pip install pyinstaller tkinterdnd2
runtime\python\python.exe build_release.py
```

构建脚本会检查 FFmpeg 版本、编译源码、执行 PyInstaller onedir 打包、复制文档，并对发行包内的 FFmpeg 跑一遍烟雾测试。

单独跑测试：

```bash
runtime\python\python.exe tests\smoke_test.py
set MARUKO_FFMPEG=C:\path\to\ffmpeg.exe   # 可选：指定被测 FFmpeg
```

## 已知限制

- 硬件编码（NVENC / AMF / QSV）依赖显卡驱动与 FFmpeg 编译选项，界面按实际 `-encoders` 输出过滤，但驱动不兼容时仍可能失败，可开启上游自带的"自动回退 CPU H.264"。
- 随包发布的是 FFmpeg **essentials** 构建，不含 `libsvtav1`；需要 SVT-AV1 时请换用 full 构建并放到程序目录。
- 原版小丸工具箱 236 的安装器为 InstallShield 封装，本次未运行安装器、未展开其内嵌载荷；功能基线来自开源重构版的源码审查，详见 `功能对照与验证报告.md`。

## 许可

上游代码按 Apache-2.0 使用并保留 `LICENSE-上游.txt`；随包 FFmpeg 的许可见 `THIRD-PARTY-NOTICES.md`。
