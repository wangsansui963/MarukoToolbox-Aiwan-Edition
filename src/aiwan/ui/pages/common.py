"""常用页：截取、旋转、分离音视频、一图流、截图。"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk
from typing import Optional

from ...core import builder
from ...core.probe import MediaInfo
from .. import widgets as W
from .base import Page

ROTATE_LABELS = {
    "clock": "顺时针 90°",
    "cclock": "逆时针 90°",
    "180": "旋转 180°",
    "hflip": "水平镜像",
    "vflip": "垂直镜像",
    "clock_flip": "顺时针 90° + 镜像",
    "cclock_hflip": "逆时针 90° + 镜像",
}


class CommonPage(Page):
    """常用工具页。"""

    title_key = "tab.common"
    icon = "✂"

    def build(self) -> None:
        self._mode = tk.StringVar(value="trim")
        self._info: Optional[MediaInfo] = None

        outer = ttk.Frame(self, style="TFrame")
        outer.pack(fill="both", expand=True)

        header = ttk.Frame(outer, style="TFrame")
        header.pack(fill="x", padx=18, pady=(14, 6))
        ttk.Label(header, text=self.t("common.tab_title"), style="PageTitle.TLabel").pack(side="left")

        tabs = ttk.Frame(header, style="TFrame")
        tabs.pack(side="right")
        for value, key in (
            ("trim", "common.cut"),
            ("rotate", "common.rotate"),
            ("split", "common.split"),
            ("oneshot", "common.oneshot"),
            ("screenshot", "common.screenshot"),
        ):
            ttk.Radiobutton(
                tabs, text=self.t(key), value=value, variable=self._mode, command=self._switch_mode, style="TRadiobutton"
            ).pack(side="left", padx=(0, 10))

        self.scroll = W.ScrollFrame(outer, self.theme)
        self.scroll.pack(fill="both", expand=True, padx=(18, 10), pady=(0, 8))
        body = self.scroll.inner

        self._build_source(body)
        self._build_trim(body)
        self._build_rotate(body)
        self._build_split(body)
        self._build_oneshot(body)
        self._build_screenshot(body)
        self._build_actions(outer)
        self._switch_mode()

    # ------------------------------------------------------------------ 通用输入
    def _build_source(self, parent: tk.Misc) -> None:
        card = W.Card(parent, "输入与输出")
        card.pack(fill="x", pady=(0, 12))
        body = card.body

        self.source_row = self.file_row(
            body, self.t("common.input"), filetypes=W.VIDEO_TYPES, on_change=self._on_source_changed
        )
        self.source_row.pack(fill="x", pady=(0, 6))

        self.source_info = ttk.Label(body, text="", style="SurfaceMuted.TLabel", anchor="w")
        self.source_info.pack(fill="x", pady=(0, 4))
        self.badges = W.BadgeBar(body, self.theme)
        self.badges.pack(fill="x", pady=(0, 8))

        self.out_row = self.file_row(body, self.t("common.output_dir"), mode="dir")
        self.out_row.set(self.cfg.output_dir())
        self.out_row.pack(fill="x")

    # ------------------------------------------------------------------ 截取
    def _build_trim(self, parent: tk.Misc) -> None:
        card = W.Card(parent, self.t("common.cut"))
        card.pack(fill="x", pady=(0, 12))
        self.trim_card = card
        body = card.body

        row = ttk.Frame(body, style="Surface.TFrame")
        row.pack(fill="x", pady=(0, 6))
        self.trim_start = W.LabeledEntry(row, self.t("common.cut_start"), theme=self.theme, default="00:00:00", width=14)
        self.trim_start.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.trim_end = W.LabeledEntry(row, self.t("common.cut_end"), theme=self.theme, default="00:00:10", width=14)
        self.trim_end.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(row, text="用总时长", command=self._fill_duration, width=10).pack(side="left")

        self.trim_accurate = W.CheckRow(
            body,
            "精确截取（重新编码）",
            theme=self.theme,
            default=False,
            hint="关闭时为无损截取，速度快但只能落在关键帧上",
        )
        self.trim_accurate.pack(fill="x", pady=(0, 4))

        row2 = ttk.Frame(body, style="Surface.TFrame")
        row2.pack(fill="x")
        self.trim_encoder = W.LabeledCombo(row2, "编码器", ["libx264", "libx265"], theme=self.theme, default="libx264", width=16)
        self.trim_encoder.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.trim_crf = W.LabeledSpin(row2, "CRF", theme=self.theme, default=23, frm=0, to=63, increment=1)
        self.trim_crf.pack(side="left", fill="x", expand=True)

    # ------------------------------------------------------------------ 旋转
    def _build_rotate(self, parent: tk.Misc) -> None:
        card = W.Card(parent, self.t("common.rotate"))
        card.pack(fill="x", pady=(0, 12))
        self.rotate_card = card
        body = card.body

        self.rotate_mode = W.LabeledCombo(
            body, "方式", list(ROTATE_LABELS.values()), theme=self.theme, default=ROTATE_LABELS["clock"], width=24
        )
        self.rotate_mode.pack(fill="x", pady=(0, 6))

        row = ttk.Frame(body, style="Surface.TFrame")
        row.pack(fill="x")
        self.rotate_encoder = W.LabeledCombo(row, "编码器", ["libx264", "libx265"], theme=self.theme, default="libx264", width=16)
        self.rotate_encoder.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.rotate_crf = W.LabeledSpin(row, "CRF", theme=self.theme, default=20, frm=0, to=63, increment=1)
        self.rotate_crf.pack(side="left", fill="x", expand=True)

    # ------------------------------------------------------------------ 分离
    def _build_split(self, parent: tk.Misc) -> None:
        card = W.Card(parent, self.t("common.split"))
        card.pack(fill="x", pady=(0, 12))
        self.split_card = card
        body = card.body
        ttk.Label(
            body,
            text="无损分离视频流与音频流，分别输出为独立文件。",
            style="SurfaceMuted.TLabel",
            anchor="w",
        ).pack(fill="x")

    # ------------------------------------------------------------------ 一图流
    def _build_oneshot(self, parent: tk.Misc) -> None:
        card = W.Card(parent, self.t("common.oneshot"))
        card.pack(fill="x", pady=(0, 12))
        self.oneshot_card = card
        body = card.body

        self.image_row = self.file_row(body, "图片", filetypes=W.IMAGE_TYPES)
        self.image_row.pack(fill="x", pady=(0, 6))
        self.audio_row = self.file_row(body, "音频", filetypes=W.AUDIO_TYPES)
        self.audio_row.pack(fill="x", pady=(0, 6))

        row = ttk.Frame(body, style="Surface.TFrame")
        row.pack(fill="x", pady=(0, 6))
        self.oneshot_fps = W.LabeledSpin(row, "帧率", theme=self.theme, default=30, frm=1, to=120, increment=1)
        self.oneshot_fps.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.oneshot_crf = W.LabeledSpin(row, "CRF", theme=self.theme, default=23, frm=0, to=63, increment=1)
        self.oneshot_crf.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.oneshot_bitrate = W.LabeledSpin(row, "音频码率", theme=self.theme, default=128, frm=8, to=2000, increment=16)
        self.oneshot_bitrate.pack(side="left", fill="x", expand=True)

        self.oneshot_copy = W.CheckRow(body, "音频直接复制（不重编码）", theme=self.theme, default=False)
        self.oneshot_copy.pack(fill="x")

    # ------------------------------------------------------------------ 截图
    def _build_screenshot(self, parent: tk.Misc) -> None:
        card = W.Card(parent, self.t("common.screenshot"))
        card.pack(fill="x", pady=(0, 12))
        self.shot_card = card
        body = card.body

        row = ttk.Frame(body, style="Surface.TFrame")
        row.pack(fill="x")
        self.shot_time = W.LabeledEntry(row, "时间点", theme=self.theme, default="00:00:01", width=14)
        self.shot_time.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(row, text="取中点", command=self._fill_middle, width=10).pack(side="left", padx=(0, 8))
        self.shot_ext = W.LabeledCombo(row, "格式", ["png", "jpg", "webp"], theme=self.theme, default="png", width=8)
        self.shot_ext.pack(side="left")

    def _build_actions(self, parent: tk.Misc) -> None:
        bar = ttk.Frame(parent, style="Toolbar.TFrame", padding=(18, 10))
        bar.pack(fill="x")
        ttk.Button(bar, text="命令预览", command=self._preview, style="Ghost.TButton").pack(side="left")
        ttk.Button(bar, text=self.t("common.queue"), command=self._enqueue, style="Accent.TButton").pack(side="right")

    # ------------------------------------------------------------------ 交互
    def _switch_mode(self) -> None:
        mode = self._mode.get()
        cards = {
            "trim": self.trim_card,
            "rotate": self.rotate_card,
            "split": self.split_card,
            "oneshot": self.oneshot_card,
            "screenshot": self.shot_card,
        }
        for key, card in cards.items():
            if key == mode:
                card.pack(fill="x", pady=(0, 12))
            else:
                card.pack_forget()

    def _on_source_changed(self, path: Path) -> None:
        if not path.exists():
            self._info = None
            self.source_info.configure(text="")
            self.badges.clear()
            return
        self.source_info.configure(text="正在读取媒体信息…")
        self.probe(path, on_done=self._on_info)

    def _on_info(self, info: Optional[MediaInfo]) -> None:
        self._info = info
        if not info:
            self.source_info.configure(text="无法读取媒体信息")
            self.badges.clear()
            return
        self.source_info.configure(text=self.media_summary(info))
        self.badges.set_badges(info.badges())

    def _fill_duration(self) -> None:
        info = self._info
        if not info or not info.duration:
            self.toast("请先选择视频", kind="warning")
            return
        self.trim_end.set(W.format_timecode(info.duration))

    def _fill_middle(self) -> None:
        info = self._info
        if not info or not info.duration:
            self.toast("请先选择视频", kind="warning")
            return
        self.shot_time.set(W.format_timecode(info.duration / 2))

    def _out_dir(self) -> Path:
        raw = self.out_row.get()
        out_dir = Path(raw) if raw else self.output_dir()
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            out_dir = self.output_dir()
        return out_dir

    # ------------------------------------------------------------------ 任务
    def _build_steps(self):
        mode = self._mode.get()
        overwrite = bool(self.cfg.get("overwrite"))
        out_dir = self._out_dir()

        if mode == "oneshot":
            image = self.require_input(self.image_row.path(), "图片")
            audio = self.require_input(self.audio_row.path(), "音频")
            if not image or not audio:
                return None
            duration = self.duration_of(audio)
            output = self.make_output(audio, suffix="_oneshot", ext="mp4", out_dir=out_dir)
            steps = builder.build_oneshot(
                image,
                audio,
                output,
                duration=duration,
                fps=self.oneshot_fps.get_int() or 30,
                crf=self.oneshot_crf.get(),
                audio_bitrate=self.oneshot_bitrate.get_int() or 128,
                copy_audio=self.oneshot_copy.get(),
                overwrite=overwrite,
            )
            return ("一图流", steps, output, audio, duration)

        source = self.require_input(self.source_row.path(), "输入文件")
        if not source:
            return None
        info = self._info or self.probe_sync(source)
        duration = info.duration if info else 0.0

        if mode == "trim":
            start = self.trim_start.get() or "00:00:00"
            end = self.trim_end.get()
            accurate = self.trim_accurate.get()
            params = builder.VideoParams(
                encoder=self.trim_encoder.get() or "libx264",
                rate_mode="crf",
                crf=self.trim_crf.get(),
                audio_mode="copy",
            )
            output = self.make_output(source, suffix="_cut", out_dir=out_dir)
            steps = builder.build_trim(source, output, start, end, accurate=accurate, params=params, overwrite=overwrite)
            end_seconds = W.parse_timecode(end)
            job_duration = max(0.0, end_seconds - W.parse_timecode(start)) if end_seconds > 0 else duration
            return ("视频截取", steps, output, source, job_duration)

        if mode == "rotate":
            label = self.rotate_mode.get()
            mode_key = next((k for k, v in ROTATE_LABELS.items() if v == label), "clock")
            params = builder.VideoParams(
                encoder=self.rotate_encoder.get() or "libx264",
                rate_mode="crf",
                crf=self.rotate_crf.get(),
                audio_mode="copy",
            )
            output = self.make_output(source, suffix="_rotated", out_dir=out_dir)
            steps = builder.build_rotate(source, output, mode_key, params=params, overwrite=overwrite)
            return ("旋转翻转", steps, output, source, duration)

        if mode == "split":
            video_out = self.make_output(source, suffix="_video", out_dir=out_dir)
            audio_ext = ".m4a"
            if info and info.first_audio():
                audio_ext = builder.stream_extension(info.first_audio().codec_name, "audio")
            audio_out = self.make_output(source, suffix="_audio", ext=audio_ext, out_dir=out_dir)
            steps = builder.build_split(source, video_out, audio_out, overwrite=overwrite)
            return ("分离音视频", steps, video_out, source, duration)

        # screenshot
        ext = self.shot_ext.get() or "png"
        output = self.make_output(source, suffix="_shot", ext=ext, out_dir=out_dir)
        steps = builder.build_screenshot(source, output, self.shot_time.get() or "00:00:01", overwrite=overwrite)
        return ("截图", steps, output, source, 0.0)

    def _preview(self) -> None:
        result = self._build_steps()
        if not result:
            return
        self.show_commands(result[1])

    def _enqueue(self) -> None:
        result = self._build_steps()
        if not result:
            return
        title, steps, output, source, duration = result
        job = self.make_job(f"{title} · {source.name}", steps, output, source=source, duration=duration, kind="common")
        self.submit([job])

    def on_show(self) -> None:
        if not self.out_row.get():
            self.out_row.set(self.cfg.output_dir())
