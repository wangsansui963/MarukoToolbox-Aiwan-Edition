"""封装页：视频+音频封装、无损换容器、替换音轨。"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk

from ...core import builder
from .. import widgets as W
from .base import Page


class MuxPage(Page):
    """封装页。"""

    title_key = "tab.mux"
    icon = "⧉"

    def build(self) -> None:
        self._mode = tk.StringVar(value="mux")

        outer = ttk.Frame(self, style="TFrame")
        outer.pack(fill="both", expand=True)

        header = ttk.Frame(outer, style="TFrame")
        header.pack(fill="x", padx=18, pady=(14, 6))
        ttk.Label(header, text=self.t("mux.title"), style="PageTitle.TLabel").pack(side="left")
        tabs = ttk.Frame(header, style="TFrame")
        tabs.pack(side="right")
        for value, key in (("mux", "mux.merge_mp4"), ("remux", "mux.remux"), ("replace", "mux.replace_audio")):
            ttk.Radiobutton(
                tabs, text=self.t(key), value=value, variable=self._mode, command=self._switch_mode, style="TRadiobutton"
            ).pack(side="left", padx=(0, 10))

        self.scroll = W.ScrollFrame(outer, self.theme)
        self.scroll.pack(fill="both", expand=True, padx=(18, 10), pady=(0, 8))
        body = self.scroll.inner

        self._build_mux(body)
        self._build_remux(body)
        self._build_replace(body)
        self._build_actions(outer)
        self._switch_mode()

    # ------------------------------------------------------------------ 封装
    def _build_mux(self, parent: tk.Misc) -> None:
        card = W.Card(parent, self.t("mux.merge_mp4"))
        card.pack(fill="x", pady=(0, 12))
        self.mux_card = card
        body = card.body

        self.video_row = self.file_row(body, "视频文件", filetypes=W.VIDEO_TYPES)
        self.video_row.pack(fill="x", pady=(0, 6))
        self.audio_row = self.file_row(body, "音频文件（可留空）", filetypes=W.AUDIO_TYPES)
        self.audio_row.pack(fill="x", pady=(0, 6))

        row = ttk.Frame(body, style="Surface.TFrame")
        row.pack(fill="x", pady=(0, 6))
        self.mux_container = W.LabeledCombo(row, "输出容器", ["mp4", "mkv", "mov", "ts"], theme=self.theme, default="mp4", width=10)
        self.mux_container.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.mux_reencode = W.CheckRow(row, "重编码音频", theme=self.theme, default=False)
        self.mux_reencode.pack(side="left")

        self.mux_codec = W.LabeledCombo(body, "音频编码器", ["aac", "libmp3lame", "libopus", "flac"], theme=self.theme, default="aac", width=14)
        self.mux_codec.pack(fill="x", pady=(0, 6))
        self.mux_bitrate = W.LabeledSpin(body, "音频码率 (kbps)", theme=self.theme, default=192, frm=8, to=2000, increment=16)
        self.mux_bitrate.pack(fill="x")

    # ------------------------------------------------------------------ 换容器
    def _build_remux(self, parent: tk.Misc) -> None:
        card = W.Card(parent, self.t("mux.remux"))
        card.pack(fill="x", pady=(0, 12))
        self.remux_card = card
        body = card.body

        self.remux_row = self.file_row(body, "源文件", filetypes=W.MEDIA_TYPES)
        self.remux_row.pack(fill="x", pady=(0, 6))
        self.remux_container = W.LabeledCombo(
            body, "目标容器", ["mp4", "mkv", "mov", "ts", "avi", "webm", "m4a"], theme=self.theme, default="mp4", width=12
        )
        self.remux_container.pack(fill="x")
        ttk.Label(body, text="全部轨道无损复制，不重新编码。", style="SurfaceMuted.TLabel", anchor="w").pack(fill="x", pady=(6, 0))

    # ------------------------------------------------------------------ 替换音轨
    def _build_replace(self, parent: tk.Misc) -> None:
        card = W.Card(parent, self.t("mux.replace_audio"))
        card.pack(fill="x", pady=(0, 12))
        self.replace_card = card
        body = card.body

        self.replace_video = self.file_row(body, "视频文件", filetypes=W.VIDEO_TYPES)
        self.replace_video.pack(fill="x", pady=(0, 6))
        self.replace_audio_row = self.file_row(body, "新音轨", filetypes=W.AUDIO_TYPES)
        self.replace_audio_row.pack(fill="x", pady=(0, 6))
        self.replace_container = W.LabeledCombo(body, "输出容器", ["mp4", "mkv", "mov"], theme=self.theme, default="mp4", width=10)
        self.replace_container.pack(fill="x")

    def _build_actions(self, parent: tk.Misc) -> None:
        bar = ttk.Frame(parent, style="Toolbar.TFrame", padding=(18, 10))
        bar.pack(fill="x")
        ttk.Button(bar, text="命令预览", command=self._preview, style="Ghost.TButton").pack(side="left")
        ttk.Button(bar, text=self.t("common.queue"), command=self._enqueue, style="Accent.TButton").pack(side="right")

    # ------------------------------------------------------------------ 交互
    def _switch_mode(self) -> None:
        mode = self._mode.get()
        cards = {"mux": self.mux_card, "remux": self.remux_card, "replace": self.replace_card}
        for key, card in cards.items():
            if key == mode:
                card.pack(fill="x", pady=(0, 12))
            else:
                card.pack_forget()

    def _build_steps(self):
        mode = self._mode.get()
        overwrite = bool(self.cfg.get("overwrite"))
        out_dir = self.output_dir()

        if mode == "mux":
            video = self.require_input(self.video_row.path(), "视频文件")
            if not video:
                return None
            audio = self.audio_row.path()
            audio = Path(audio) if audio and Path(audio).exists() else None
            container = self.mux_container.get() or "mp4"
            output = self.make_output(video, suffix="_mux", ext=container, out_dir=out_dir)
            reencode = None
            if self.mux_reencode.get():
                reencode = builder.AudioParams(
                    codec=self.mux_codec.get() or "aac", bitrate=self.mux_bitrate.get_int() or 192
                )
            steps = builder.build_mux(video, audio, output, overwrite=overwrite, reencode_audio=reencode)
            duration = self.duration_of(video)
            return ("封装", steps, output, video, duration)

        if mode == "remux":
            source = self.require_input(self.remux_row.path(), "源文件")
            if not source:
                return None
            container = self.remux_container.get() or "mp4"
            output = self.make_output(source, suffix="_remux", ext=container, out_dir=out_dir)
            steps = builder.build_remux(source, output, overwrite=overwrite)
            return ("换容器", steps, output, source, self.duration_of(source))

        video = self.require_input(self.replace_video.path(), "视频文件")
        audio = self.require_input(self.replace_audio_row.path(), "新音轨")
        if not video or not audio:
            return None
        container = self.replace_container.get() or "mp4"
        output = self.make_output(video, suffix="_newaudio", ext=container, out_dir=out_dir)
        steps = builder.build_replace_audio(video, audio, output, overwrite=overwrite)
        return ("替换音轨", steps, output, video, self.duration_of(video))

    def _preview(self) -> None:
        result = self._build_steps()
        if result:
            self.show_commands(result[1])

    def _enqueue(self) -> None:
        result = self._build_steps()
        if not result:
            return
        title, steps, output, source, duration = result
        job = self.make_job(f"{title} · {source.name}", steps, output, source=source, duration=duration, kind="mux")
        self.submit([job])
