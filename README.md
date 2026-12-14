# 小丸工具箱爱丸版（ai重构）

基于 [arenascats/MarukoToolbox-Rewrite](https://github.com/arenascats/MarukoToolbox-Rewrite)（Apache-2.0）重构的 **Windows 本地媒体处理工具箱**，随发行版附带 **FFmpeg 9.1**，不依赖系统 PATH 里的旧版 FFmpeg，不需要账号、联网或云服务。

本版本由 AI 辅助完成静态逆向分析、缺陷定位、代码修复、构建脚本编写与回归测试；源码、打包配置、构建脚本与测试全部开放。

## 为什么叫"爱丸版"

原版小丸工具箱 236 的安装器为 InstallShield 封装。本轮用 `craft-anything` 对其进行静态分析，确认提供的是 **32 位 InstallShield Setup 安装启动器**（`ProductVersion 236`、`CompanyName = Maruko Toolbox Project`、无签名块），71 项 PE 资源以安装界面素材为主，原始字节中未定位到 MSCF(CAB)、OLE/MSI、ZIP 载荷签名。因此**没有把安装步骤误当成软件功能**，功能基线改由开源重构版的源码审查建立。

## 相比上游改了什么

| 问题 | 本版处理 |
| --- | --- |
| 找不到 FFmpeg 时把字符串 `"ffmpeg"` 当作可用路径，界面误判"环境正常" | `find_tool()` 找不到返回空；环境页显示版本、可用编码器数、NVENC/AMF/QSV 状态 |
| 默认输出目录是 `D:\maru-output` / `C:\maru-output`（磁盘根目录） | 默认改为 `%USERPROFILE%\Documents\MarukoToolbox Plus\output` |
| `CPU AV1 (libsvtav1)` 在 essentials 构建中不存在，选中即失败 | 增加 `CPU AV1 通用兼容 (libaom-av1)`，并按 `-encoders` 实际结果过滤编码器列表 |
| Windows 上 `shlex.split(posix=False)` 在引号内继续按空格切分，中文/带空格路径的附加参数必错 | 新增 `split_extra_args()`，自定义命令、`x264 参数`、附加参数统一使用 |
| 输出与输入同路径会边读边写覆盖源文件 | 所有命令构建入口加 `ensure_distinct_output()` |
| 崩溃日志写当前工作目录，装在只读目录时写不进去 | 优先写程序目录，失败回退用户主目录，并弹出错误摘要 |
| 打包 spec 写死原作者机器绝对路径 | 全部从 spec 所在路径推导，支持环境变量覆盖 |
| Tk runtime hook 写死 `tcl8.6` / `tk8.6` | 自动探测 `tcl*` / `tk*`，兼容 Tk 9.0 |
| 没有可重复验证 | 新增 `tests/smoke_test.py` 与 `build_release.py`，打包后自动用发行包内 FFmpeg 复跑 |

## 功能覆盖

保留上游全部页签与能力：视频压缩（CPU / NVIDIA / AMD / Intel，含 CRF、2PASS、自定义命令、变速、锐化、LUT、隐藏水印）、音频处理、常用工具（截取、分离音视频、幻灯片、左右声道复制）、字幕封装、AVS 脚本、反挤压、封装、复古格式、LUT 预览、MediaInfo 分析、任务队列与并发、Benchmark、预设系统、日间/黑暗模式、首次使用向导。

## 快速开始

### 方式一：直接下载发行版（推荐）

到 **[Releases 页面](https://github.com/wangsansui963/MarukoToolbox-Aiwan-Edition/releases/latest)** 下载最新版本：

| 文件 | 说明 |
| --- | --- |
| `MarukoToolbox-Aiwan-Edition-v2.0-win64.zip` | Windows 自带解压即可，无需安装 7-Zip |
| `MarukoToolbox-Aiwan-Edition-v2.0-win64.7z` | 体积更小，需 7-Zip 或同类工具 |
| `SHA256SUMS.txt` | 两个包的 SHA-256 校验值 |

解压到任意可写目录，双击 `小丸工具箱爱丸版（ai重构）.exe` 即可运行；目录内已附带 FFmpeg 9.1 的 `ffmpeg.exe` / `ffprobe.exe`。

仓库源码中**不存放 245 MB 的二进制发行包**，请从 Releases 下载，或按下面方式自行构建。

### 方式二：从源码运行

```bash
python -m pip install tkinterdnd2
python src/MarukoToolbox-Plus/main.py
```

把 FFmpeg 9.1 的 `ffmpeg.exe` / `ffprobe.exe` 放到 `src/MarukoToolbox-Plus/` 或加入 PATH。

### 方式三：一键构建 + 自动验证

准备 `tools/ffmpeg/`（`ffmpeg.exe`、`ffprobe.exe`）与带 Tkinter 的 Python 环境，然后：

```bash
python -m pip install pyinstaller tkinterdnd2
python build_release.py
```

`build_release.py` 会检查 FFmpeg 版本、编译源码、执行 PyInstaller onedir 打包、复制文档，并对发行包内的 FFmpeg 运行烟雾测试。打包参数可用 `MARUKO_PYTHON` / `MARUKO_FFMPEG_DIR` 覆盖。

单独跑测试：

```bash
python tests/smoke_test.py
set MARUKO_FFMPEG=C:\path\to\ffmpeg.exe   # 可选：指定被测 FFmpeg
```

## 目录结构

```
README.md                      本文件
build_release.py               一键构建 + 发行包内 FFmpeg 复验
publish_to_github.py           推送源码与文档到仓库
release_to_github.py           创建 Release 并上传下载包
tests/smoke_test.py            28 项自动化烟雾测试
docs/                          使用说明、功能对照与验证报告、逆向调查报告、第三方许可、Release 说明
src/MarukoToolbox-Plus/        改进版源码（Python + Tkinter）与 PyInstaller spec
```

FFmpeg 可执行文件（`ffmpeg.exe` 110 MB / `ffprobe.exe` 110 MB）与 245 MB 的构建产物不随源码仓库分发，而是作为 **Release 资产**提供下载；spec 已做兼容处理，图标等小型素材缺失时仍可正常打包。

## 验证结果

- FFmpeg 9.1 essentials 构建经官方 SHA-256 校验。
- 烟雾测试真实生成素材并执行压缩、音频转换、无损封装、截图、代理、复古格式、自定义命令（中文路径）：**28/28 通过**；打包后用发行包内 FFmpeg 复跑仍 28/28。
- 冻结模式下的工具定位与环境检测已单独验证。
- 发行包：262 个文件 / 245.1 MB，主程序约 5.25 MB。

详见 `docs/功能对照与验证报告.md`。

## 依赖与许可

| 组件 | 许可 |
| --- | --- |
| 上游 `arenascats/MarukoToolbox-Rewrite` 代码 | Apache-2.0，见 `LICENSE` 与 `src/MarukoToolbox-Plus/LICENSE` |
| 随发行版的 FFmpeg 9.1 essentials 构建 | GPL v3+（以 `ffmpeg.exe -L` 实测输出为准），见 `THIRD-PARTY-NOTICES.md` |
| 本仓库新增的构建脚本、测试与文档 | 按上游 Apache-2.0 条款使用 |

## 已知限制

- 硬件编码（NVENC / AMF / QSV）依赖显卡驱动与 FFmpeg 编译选项；界面按实际 `-encoders` 输出过滤，驱动不兼容时仍可能失败，可开启上游自带的"自动回退 CPU H.264"。
- essentials 构建不含 `libsvtav1`；需要 SVT-AV1 时换用 full 构建并放到程序目录。
- 未解包 InstallShield 私有载荷，因此无法逐字节比对原版 236 主程序的 FFmpeg 参数；本轮也未运行原安装器。
