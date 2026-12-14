## 小丸工具箱爱丸版（ai重构）v2.0.0

首个正式发行版。基于 [arenascats/MarukoToolbox-Rewrite](https://github.com/arenascats/MarukoToolbox-Rewrite)（Apache-2.0）重构的 Windows 本地媒体处理工具箱，**随包附带 FFmpeg 9.1**，解压即用，不依赖系统 PATH 里的旧版 FFmpeg，不需要账号、联网或云服务。

## 下载

| 文件 | 说明 |
| --- | --- |
| `MarukoToolbox-Aiwan-Edition-v2.0-win64.zip` | **推荐**。Windows 自带解压即可，无需安装 7-Zip |
| `MarukoToolbox-Aiwan-Edition-v2.0-win64.7z` | 体积更小，需 7-Zip 或同类工具解压 |
| `SHA256SUMS.txt` | 上述两个包的 SHA-256 校验值 |

> 资产文件名使用纯英文，避免 GitHub 下载时中文被转码；解压后得到的目录名仍是 `小丸工具箱爱丸版（ai重构）`。

使用方式：解压到任意可写目录，双击 `小丸工具箱爱丸版（ai重构）.exe`。
目录内的 `ffmpeg.exe` / `ffprobe.exe` 是程序优先使用的内核，请勿删除；放一份更新版 FFmpeg 到同一目录即可升级内核。

校验（PowerShell）：

```powershell
Get-FileHash -Algorithm SHA256 .\MarukoToolbox-Aiwan-Edition-v2.0-win64.zip
```

## 本版改动

修复了上游版本中的 8 类实际缺陷：

- 找不到 FFmpeg 时把字符串 `"ffmpeg"` 当作可用路径，界面误判"环境正常" → 改为找不到即返回空，环境检测页显示版本、可用编码器数量与 NVENC / AMF / QSV 状态
- 默认输出目录落在磁盘根目录（`D:\maru-output` / `C:\maru-output`）→ 改为 `%USERPROFILE%\Documents\MarukoToolbox Plus\output`
- `CPU AV1 (libsvtav1)` 在 essentials 构建中不存在，选中即失败 → 新增 `CPU AV1 通用兼容 (libaom-av1)`，编码器列表按 `-encoders` 实际结果过滤
- Windows 上附加参数会在引号内部被空格切断，中文/带空格路径必然出错 → 新增保留反斜杠与引号内空格的 `split_extra_args()`，自定义命令、x264 参数、附加参数统一走该函数
- 输出文件可能与输入同路径，导致边读边写覆盖源文件 → 所有命令构建入口增加 `ensure_distinct_output()` 校验
- 崩溃日志写入当前工作目录，程序装在只读目录时写不进去 → 优先写程序目录，失败回退用户主目录并弹出错误摘要
- 打包 spec 写死原作者机器路径 → 全部从 spec 所在路径推导，可用环境变量覆盖
- Tk runtime hook 写死 `tcl8.6` / `tk8.6` → 改为自动探测 `tcl*` / `tk*`，兼容 Tk 9.0

同时新增 `tests/smoke_test.py` 自动化烟雾测试与 `build_release.py` 一键构建脚本。

## 功能覆盖

保留上游全部页签与能力：视频压缩（CPU / NVIDIA / AMD / Intel，含 CRF、2PASS、自定义命令、变速、锐化、LUT、隐藏水印）、音频处理、常用工具（截取、分离音视频、幻灯片、左右声道复制）、字幕封装、AVS 脚本、反挤压、封装、复古格式、LUT 预览、MediaInfo 分析、任务队列与并发、Benchmark、预设系统、日间/黑暗模式、首次使用向导。

## 验证结果

- FFmpeg 9.1 发行包官方 SHA-256 校验通过
- 烟雾测试真实生成素材并执行压缩、音频、封装、截图、代理、复古格式、自定义命令：**28/28 通过**；打包后用发行包内 FFmpeg 复跑仍为 28/28
- 发行包 262 个文件 / 245.1 MB，主程序 5.01 MB

## 已知限制

- 硬件编码（NVENC / AMF / QSV）依赖显卡驱动与 FFmpeg 编译选项，界面按实际 `-encoders` 输出过滤，驱动不兼容时仍可能失败，可开启"自动回退 CPU H.264"
- 随包为 FFmpeg **essentials** 构建，不含 `libsvtav1`；需要 SVT-AV1 时请换用 full 构建并放到程序目录
- 原版小丸工具箱 236 为 InstallShield 封装，本次仅做静态分析、未运行安装器、未展开其内嵌载荷；功能基线来自开源重构版的源码审查，详见仓库内 `功能对照与验证报告.md`

## 许可

上游代码按 Apache-2.0 使用并保留 `LICENSE-上游.txt`；随包 FFmpeg 为 GPL v3+，详见 `THIRD-PARTY-NOTICES.md`。
