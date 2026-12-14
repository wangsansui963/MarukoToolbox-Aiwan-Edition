"""帮助页：关于、FFmpeg 环境、检查更新、打开仓库、快捷提示。"""

from __future__ import annotations

import platform
import sys
import tkinter as tk
import webbrowser
from tkinter import ttk

from ...core.ffmpeg import get_ffmpeg
from ...version import APP_NAME, APP_NAME_EN, ISSUE_URL, REPO_URL, VERSION
from .. import widgets as W
from .base import Page

TIPS = [
    "硬件编码（NVENC / AMF / QSV）失败时，会自动回退到 CPU 重新压制一次。",
    "2Pass 模式会生成两条命令，需要比 CRF 多一倍的编码时间。",
    "无损截取只能落在关键帧上；需要精确到帧请勾选“精确截取”。",
    "封装页的“换容器”不重新编码，速度接近文件复制。",
    "MediaInfo 页支持 A/B 对比，可以直观看到压制前后的体积与码率变化。",
    "输出命名规则支持 {name} 与 {ext} 两个占位符。",
    "任务页可以随时调整并发数量，新设置对后续任务立即生效。",
]


class HelpPage(Page):
    """帮助页。"""

    title_key = "tab.help"
    icon = "?"

    def build(self) -> None:
        outer = ttk.Frame(self, style="TFrame")
        outer.pack(fill="both", expand=True)

        header = ttk.Frame(outer, style="TFrame")
        header.pack(fill="x", padx=18, pady=(14, 6))
        ttk.Label(header, text=self.t("help.title"), style="PageTitle.TLabel").pack(side="left")

        self.scroll = W.ScrollFrame(outer, self.theme)
        self.scroll.pack(fill="both", expand=True, padx=(18, 10), pady=(0, 12))
        body = self.scroll.inner

        about = W.Card(body, self.t("help.about"))
        about.pack(fill="x", pady=(0, 12))
        inner = about.body
        ttk.Label(inner, text=APP_NAME, style="Title.TLabel").pack(fill="x")
        ttk.Label(inner, text=f"{APP_NAME_EN}  ·  v{VERSION}", style="SurfaceMuted.TLabel").pack(fill="x", pady=(2, 10))
        ttk.Label(
            inner,
            text="基于原版小丸工具箱的功能清单从零重构，命令行层全部对接最新 FFmpeg，"
            "并吸收了 MarukoToolbox-Rewrite 的硬件编码、任务队列、预设与主题等增强能力。",
            style="Surface.TLabel",
            anchor="w",
            justify="left",
            wraplength=640,
        ).pack(fill="x")

        env_card = W.Card(body, "运行环境")
        env_card.pack(fill="x", pady=(0, 12))
        env_body = env_card.body
        ff = get_ffmpeg()
        rows = [
            ("程序版本", VERSION),
            ("Python", sys.version.split()[0]),
            ("系统", f"{platform.system()} {platform.release()} ({platform.machine()})"),
            ("FFmpeg", ff.version_text() or "未找到"),
            ("视频编码器", f"{len(ff.video_encoders())} 个"),
            ("音频编码器", f"{len(ff.audio_encoders())} 个"),
            ("硬件加速", "、".join(ff.hwaccels()) or "未检测到"),
        ]
        kv = W.KeyValueView(env_body, self.theme)
        kv.set_rows(rows)
        kv.pack(fill="x")

        link_card = W.Card(body, "链接")
        link_card.pack(fill="x", pady=(0, 12))
        link_body = link_card.body
        row = ttk.Frame(link_body, style="Surface.TFrame")
        row.pack(fill="x")
        ttk.Button(row, text=self.t("help.open_repo"), command=lambda: webbrowser.open(REPO_URL), style="Accent.TButton").pack(side="left")
        ttk.Button(row, text="反馈问题", command=lambda: webbrowser.open(ISSUE_URL), style="Ghost.TButton").pack(side="left", padx=(8, 0))
        ttk.Button(row, text=self.t("help.check_update"), command=self._check_update, style="Ghost.TButton").pack(side="left", padx=(8, 0))
        self.update_label = ttk.Label(link_body, text="", style="SurfaceMuted.TLabel", anchor="w")
        self.update_label.pack(fill="x", pady=(8, 0))

        tips_card = W.Card(body, "使用提示")
        tips_card.pack(fill="x", pady=(0, 12))
        tips_body = tips_card.body
        for index, tip in enumerate(TIPS, start=1):
            ttk.Label(tips_body, text=f"{index}. {tip}", style="Surface.TLabel", anchor="w", justify="left", wraplength=640).pack(
                fill="x", pady=3
            )

        thanks = W.Card(body, "致谢")
        thanks.pack(fill="x")
        ttk.Label(
            thanks.body,
            text="原版小丸工具箱（Maruko Toolbox）· FFmpeg 项目 · MarukoToolbox-Rewrite",
            style="SurfaceMuted.TLabel",
            anchor="w",
        ).pack(fill="x")

    def _check_update(self) -> None:
        self.update_label.configure(text="正在检查…")

        def worker() -> None:
            import json
            import urllib.request

            result = ""
            try:
                req = urllib.request.Request(
                    f"https://api.github.com/repos/wangsansui963/MarukoToolbox-Aiwan-Edition/releases/latest",
                    headers={"User-Agent": "MarukoToolbox-Aiwan"},
                )
                with urllib.request.urlopen(req, timeout=10) as resp:
                    data = json.loads(resp.read().decode("utf-8", "replace"))
                tag = str(data.get("tag_name") or "")
                result = f"最新版本：{tag}" if tag else "未获取到版本信息"
                if tag and tag.lstrip("v") != VERSION:
                    result += "（有新版本可用）"
            except Exception as exc:  # 网络异常一律提示，不阻塞界面
                result = f"检查失败：{exc}"

            def finish() -> None:
                self.update_label.configure(text=result)

            try:
                self.after(0, finish)
            except tk.TclError:
                pass

        import threading

        threading.Thread(target=worker, daemon=True).start()
