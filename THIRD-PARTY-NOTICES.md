# 第三方声明

小丸工具箱爱丸版（ai 重构）使用了以下第三方组件与参考项目。

## 随程序分发的组件

### FFmpeg

- **用途**：全部音视频处理能力
- **版本**：9.1（essentials 构建，gyan.dev）
- **许可**：**GPL v3**（essentials 构建启用了 `--enable-gpl --enable-version3`）
- **网站**：https://ffmpeg.org/
- **构建来源**：https://www.gyan.dev/ffmpeg/builds/

> 由于分发的是 GPL 构建的 FFmpeg，本安装包整体受 GPL v3 约束。源码可从上述地址获取。

### Python

- **用途**：运行时（通过 PyInstaller 打包分发）
- **版本**：3.13
- **许可**：PSF License
- **网站**：https://www.python.org/

### Tcl / Tk

- **用途**：图形界面（Python tkinter 依赖）
- **版本**：Tcl/Tk 8.6
- **许可**：BSD-style
- **网站**：https://www.tcl.tk/

## 打包工具（不随程序分发）

| 工具 | 用途 | 许可 |
| --- | --- | --- |
| [PyInstaller](https://pyinstaller.org/) | 将 Python 应用打包为可执行文件 | GPL（仅构建工具） |
| [Inno Setup](https://jrsoftware.org/isinfo.php) | 制作 Windows 安装程序 | Inno Setup License |

## 参考项目

### 原版小丸工具箱（Maruko Toolbox）

- **用途**：功能设计的来源（本项目未使用其任何代码）
- **说明**：本项目在逆向分析原版安装包功能清单的基础上**完全从零重写**，未复制原版源码或资源文件。

### MarukoToolbox-Rewrite

- **仓库**：https://github.com/arenascats/MarukoToolbox-Rewrite
- **用途**：增强功能的参考（硬件编码、任务队列、预设系统、主题切换、MediaInfo 指示灯等）
- **说明**：本项目参考了其功能设计思路，代码为独立实现。

### craft-anything

- **仓库**：https://github.com/storytold/craft-anything
- **用途**：逆向分析工具（仅分析阶段使用，不随程序分发）
- **许可**：见其仓库

## 本项目

- **许可**：Apache License 2.0（见 [LICENSE](LICENSE)）
- **说明**：仓库中 `src/aiwan/` 下的全部代码为本次独立编写，未复用仓库已发布的 v2.0.0 代码。
