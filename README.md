# 小丸工具箱爱丸版（ai 重构）

> MarukoToolbox Aiwan Edition — 用最新 FFmpeg 从零重构的视频压制工具箱

[![Release](https://img.shields.io/badge/release-v3.0.0-blue)](https://github.com/wangsansui963/MarukoToolbox-Aiwan-Edition/releases)
[![License](https://img.shields.io/badge/license-Apache--2.0-green)](LICENSE)
[![FFmpeg](https://img.shields.io/badge/FFmpeg-9.1-orange)](https://ffmpeg.org/)

## 这是什么

原版小丸工具箱（Maruko Toolbox）是一个经典的 Windows 视频压制工具箱。本项目在**逆向分析原版安装包全部功能**的基础上，
**完全从零重新编写**了全部代码，命令行层直接对接 **FFmpeg 9.1**，并吸收了
[MarukoToolbox-Rewrite](https://github.com/arenascats/MarukoToolbox-Rewrite) 的硬件编码、任务队列、预设系统、主题切换等增强能力。

> 本版本**没有复用**仓库中已发布的 v2.0.0 代码，`src/aiwan/` 下的每一个文件都是重新实现的。

## 下载

前往 [Releases](https://github.com/wangsansui963/MarukoToolbox-Aiwan-Edition/releases) 下载安装包：

```
MarukoToolbox-Aiwan-Setup-3.0.0.exe
```

双击即可安装，无需额外安装 Python 或 FFmpeg（均已内置）。

## 功能

### 11 个功能页签

| 页签 | 能力 |
| --- | --- |
| **视频** | 编码器选择（CPU / NVIDIA / AMD / Intel）、CRF / 2Pass / 自定义码率、preset / tune / profile / level、分辨率、帧率、像素格式、帧范围、变速、字幕封装与烧录、批量压制 |
| **音频** | 转码、抽取音轨、合并音轨、倒放、声道复制、音量 |
| **常用** | 无损 / 精确截取、旋转翻转、音视频分离、一图流、截图 |
| **封装** | 视频+音频封装、无损换容器、替换音轨 |
| **抽取** | 按轨道无损抽流（视频 / 音频 / 字幕），自动推断扩展名 |
| **字幕** | 封装外挂字幕、导出内嵌字幕、移除字幕、轨道筛选 |
| **AVS** | 生成 AVS 脚本，并用等价 FFmpeg 滤镜直接压制（不依赖 AviSynth） |
| **MediaInfo** | 媒体详情、特性指示灯（4K / HDR / 高帧率 / 多音轨）、A/B 对比、CSV / JSON 导出 |
| **任务** | 并发队列、实时进度、日志、取消、失败回退 |
| **设置** | 明暗主题、四种语言、界面缩放、输出规则、并发、优先级、FFmpeg 管理 |
| **帮助** | 环境信息、检查更新、使用提示 |

### 相比原版的增强

- **FFmpeg 9.1**（原版停留在 4.x 时代），支持 AV1、SVT-AV1 等新编码器
- **硬件编码**：NVENC / AMF / QSV 全家桶，失败时自动回退 CPU 重试
- **任务队列**：并发执行、进度解析、随时取消、失败回退
- **预设系统**：14 个内置视频预设 + 9 个音频预设，支持自定义保存
- **导出前确认**：提交前展示完整参数摘要与命令
- **明暗主题 + 界面缩放**：small / medium / large 三档
- **多语言**：简体中文 / 繁體中文 / English / 日本語
- **MediaInfo 指示灯与 A/B 对比**：直观评估压制效果

## 从源码运行

```bash
git clone https://github.com/wangsansui963/MarukoToolbox-Aiwan-Edition.git
cd MarukoToolbox-Aiwan-Edition

pip install -r requirements.txt

# 准备内置 FFmpeg（把 ffmpeg.exe / ffprobe.exe 放到 bin/）
# 从 https://www.gyan.dev/ffmpeg/builds/ 下载 essentials 构建

PYTHONPATH=src python -m aiwan.main
```

### 测试

```bash
# 冒烟测试：核心层 + UI 构建（112 项）
PYTHONPATH=src python tests/smoke_test.py

# 端到端测试：用真实 FFmpeg 跑通全部命令构建器（42 项）
PYTHONPATH=src python tests/e2e_test.py
```

### 打包

```bash
# 需要 PyInstaller 与 Inno Setup 6
python packaging/build.py
# 产物：release/MarukoToolbox-Aiwan-Setup-3.0.0.exe
```

## 目录结构

```
src/aiwan/
├── version.py          # 版本与仓库常量
├── main.py             # 入口
├── core/               # 与界面无关的核心层
│   ├── paths.py        # 冻结 / 开发双模式路径
│   ├── config.py       # 线程安全 JSON 配置
│   ├── i18n.py         # 四语言词条
│   ├── ffmpeg.py       # FFmpeg 定位、版本、编码器能力探测
│   ├── probe.py        # ffprobe 封装、特性指示灯
│   ├── runner.py       # 进程运行、进度解析、取消、优先级
│   ├── builder.py      # 全部 FFmpeg 命令构建器
│   ├── queue.py        # 并发任务队列
│   └── presets.py      # 预设系统
└── ui/                 # Tkinter 界面层
    ├── theme.py        # 明暗主题、ttk 样式、界面缩放
    ├── widgets.py      # 通用组件
    ├── app.py          # 主窗口、导航、队列回调
    └── pages/          # 11 个功能页签
```

## 文档

- [逆向调查报告](docs/craft-anything-逆向调查报告.md)
- [功能对照与验证报告](docs/功能对照与验证报告.md)
- [第三方声明](THIRD-PARTY-NOTICES.md)

## 致谢

- 原版**小丸工具箱**（Maruko Toolbox）— 功能设计的来源
- [FFmpeg](https://ffmpeg.org/) — 全部音视频处理能力
- [MarukoToolbox-Rewrite](https://github.com/arenascats/MarukoToolbox-Rewrite) — 增强功能的参考

## 许可证

[Apache License 2.0](LICENSE)
