"""音频页：转码、抽取音轨、合并音轨。"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk
from typing import List, Optional

from ...core import builder
from ...core.probe import MediaInfo
from .. import widgets as W
from .base import Page

AUDIO_CODECS = ["aac", "libmp3lame", "libopus", "libvorbis", "flac", "alac", "ac3", "eac3", "pcm_s16le", "pcm_s24le"]
EXT_BY_CODEC = {
    "aac": ".m4a",
    "libmp3lame": ".mp3",
    "libopus": ".opus",
    "libvorbis": ".ogg",
    "flac": ".flac",
    "alac": ".m4a",
    "ac3": ".ac3",
    "eac3": ".eac3",
    "pcm_s16le": ".wav",
    "pcm_s24le": ".wav",
}


class AudioPage(Page):
    """音频处理页。"""

    title_key = "tab.audio"
    icon = "♪"

    def build(self) -> None:
        self._mode = tk.StringVar(value="transcode")
        self._info: Optional[MediaInfo] = None

        outer = ttk.Frame(self, style="TFrame")
        outer.pack(fill="both", expand=True)

        header = ttk.Frame(outer, style="TFrame")
        header.pack(fill="x", padx=18, pady=(14, 6))
        ttk.Label(header, text=self.t("audio.title"), style="PageTitle.TLabel").pack(side="left")
        tabs = ttk.Frame(header, style="TFrame")
        tabs.pack(side="right")
        for value, key in (("transcode", "audio.title"), ("extract", "audio.extract"), ("merge", "audio.merge")):
            ttk.Radiobutton(
                tabs,
                text=self.t(key),
                value=value,
                variable=self._mode,
                command=self._switch_mode,
                style="TRadiobutton",
            ).pack(side="left", padx=(0, 10))

        self.scroll = W.ScrollFrame(outer, self.theme)
        self.scroll.pack(fill="both", expand=True, padx=(18, 10), pady=(0, 8))
        body = self.scroll.inner

        self._build_source(body)
        self._build_params(body)
        self._build_actions(outer)
        self._switch_mode()

    # ------------------------------------------------------------------ 界面
    def _build_source(self, parent: tk.Misc) -> None:
        card = W.Card(parent, "输入与输出")
        card.pack(fill="x", pady=(0, 12))
        body = card.body

        # 转码 / 抽取：单文件
        self.single_row = self.file_row(
            body,
            self.t("audio.input"),
            filetypes=W.MEDIA_TYPES,
            on_change=self._on_source_changed,
        )
        self.single_row.pack(fill="x", pady=(0, 6))

        # 合并：多文件列表
        self.merge_box = W.FileListBox(body, self.theme, filetypes=W.AUDIO_TYPES, height=6)
        self.merge_box.pack(fill="x", pady=(0, 6))

        self.source_info = ttk.Label(body, text="", style="SurfaceMuted.TLabel", anchor="w")
        self.source_info.pack(fill="x", pady=(0, 4))
        self.badges = W.BadgeBar(body, self.theme)
        self.badges.pack(fill="x", pady=(0, 8))

        # 抽取专用：音轨选择
        self.track_row = ttk.Frame(body, style="Surface.TFrame")
        self.track_row.pack(fill="x", pady=(0, 6))
        self.track_combo = W.LabeledCombo(self.track_row, "音轨", [], theme=self.theme, width=40)
        self.track_combo.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.copy_audio = W.CheckRow(self.track_row, "无损抽取", theme=self.theme, default=True)
        self.copy_audio.pack(side="left")

        self.out_row = self.file_row(body, self.t("common.output_dir"), mode="dir")
        self.out_row.set(self.cfg.output_dir())
        self.out_row.pack(fill="x")

    def _build_params(self, parent: tk.Misc) -> None:
        card = W.Card(parent, "编码参数")
        card.pack(fill="x", pady=(0, 12))
        body = card.body

        row = ttk.Frame(body, style="Surface.TFrame")
        row.pack(fill="x", pady=(0, 6))
        self.codec_combo = W.LabeledCombo(row, self.t("audio.codec"), AUDIO_CODECS, theme=self.theme, default="aac", width=16)
        self.codec_combo.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.bitrate_spin = W.LabeledSpin(row, self.t("audio.bitrate"), theme=self.theme, default=128, frm=8, to=2000, increment=16)
        self.bitrate_spin.pack(side="left", fill="x", expand=True)

        row2 = ttk.Frame(body, style="Surface.TFrame")
        row2.pack(fill="x", pady=(0, 6))
        self.rate_spin = W.LabeledSpin(row2, self.t("audio.sample_rate"), theme=self.theme, default=0, frm=0, to=192000, increment=1000)
        self.rate_spin.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.channels_spin = W.LabeledSpin(row2, self.t("audio.channels"), theme=self.theme, default=0, frm=0, to=8, increment=1)
        self.channels_spin.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.volume_spin = W.LabeledSpin(row2, "音量倍率", theme=self.theme, default=1.0, frm=0, to=10, increment=0.1, decimals=2)
        self.volume_spin.pack(side="left", fill="x", expand=True)

        W.hsep(body, pady=8)

        self.reverse = W.CheckRow(body, self.t("audio.reverse"), theme=self.theme, default=False, hint="仅转码模式生效")
        self.reverse.pack(fill="x", pady=(0, 4))
        self.swap = W.CheckRow(body, self.t("audio.swap_channels"), theme=self.theme, default=False, hint="左声道复制到右声道")
        self.swap.pack(fill="x")

    def _build_actions(self, parent: tk.Misc) -> None:
        bar = ttk.Frame(parent, style="Toolbar.TFrame", padding=(18, 10))
        bar.pack(fill="x")
        ttk.Button(bar, text="命令预览", command=self._preview, style="Ghost.TButton").pack(side="left")
        ttk.Button(bar, text=self.t("common.reset"), command=self._reset, style="Ghost.TButton").pack(side="left", padx=(6, 0))
        ttk.Button(bar, text=self.t("common.queue"), command=self._enqueue, style="Accent.TButton").pack(side="right")

    # ------------------------------------------------------------------ 交互
    def _switch_mode(self) -> None:
        mode = self._mode.get()
        for widget, visible in (
            (self.single_row, mode != "merge"),
            (self.merge_box, mode == "merge"),
            (self.track_row, mode == "extract"),
            (self.reverse, mode == "transcode"),
            (self.swap, mode == "transcode"),
        ):
            if visible:
                widget.pack(fill="x", pady=(0, 6))
            else:
                widget.pack_forget()
        if mode == "merge":
            self.source_info.configure(text=f"已选择 {self.merge_box.count()} 条音轨（按顺序合并）")
            self.badges.clear()
        elif mode == "extract":
            self.source_info.configure(text=self.source_info.cget("text") or "请选择包含音轨的视频文件")

    def _on_source_changed(self, path: Path) -> None:
        if not path.exists():
            self._info = None
            self.source_info.configure(text="")
            self.badges.clear()
            self.track_combo.set_values([])
            return
        self.source_info.configure(text="正在读取媒体信息…")
        self.probe(path, on_done=self._on_info)

    def _on_info(self, info: Optional[MediaInfo]) -> None:
        self._info = info
        if not info:
            self.source_info.configure(text="无法读取媒体信息")
            self.badges.clear()
            self.track_combo.set_values([])
            return
        self.source_info.configure(text=self.media_summary(info))
        self.badges.set_badges(info.badges())
        tracks = [f"#{s.index} {s.label()}" for s in info.audio_streams]
        self._track_map = {label: s.index for label, s in zip(tracks, info.audio_streams)}
        self.track_combo.set_values(tracks, keep=False)

    def collect_params(self) -> builder.AudioParams:
        return builder.AudioParams(
            codec=self.codec_combo.get() or "aac",
            bitrate=self.bitrate_spin.get_int() or 128,
            sample_rate=self.rate_spin.get_int(),
            channels=self.channels_spin.get_int(),
            volume=self.volume_spin.get() or 1.0,
        )

    def _output_ext(self) -> str:
        return EXT_BY_CODEC.get(self.codec_combo.get(), ".m4a")

    def _out_dir(self) -> Path:
        raw = self.out_row.get()
        out_dir = Path(raw) if raw else self.output_dir()
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            out_dir = self.output_dir()
        return out_dir

    # ------------------------------------------------------------------ 动作
    def _build_steps(self):
        mode = self._mode.get()
        params = self.collect_params()
        overwrite = bool(self.cfg.get("overwrite"))
        out_dir = self._out_dir()

        if mode == "merge":
            inputs = self.require_files(self.merge_box.paths(), minimum=2, label="音轨")
            if not inputs:
                return None
            output = self.make_output(inputs[0], suffix="_merged", ext=self._output_ext(), out_dir=out_dir)
            steps = builder.build_audio_merge(inputs, output, params=params, overwrite=overwrite)
            return ("音频合并", steps, output, inputs[0], sum(self._durations(inputs)))

        source = self.require_input(self.single_row.path(), "输入文件")
        if not source:
            return None
        info = self._info or self.probe_sync(source)
        duration = info.duration if info else 0.0

        if mode == "extract":
            label = self.track_combo.get()
            index = getattr(self, "_track_map", {}).get(label)
            copy = self.copy_audio.get()
            ext = self._output_ext() if not copy else builder.stream_extension(
                info.first_audio().codec_name if info and info.first_audio() else "aac", "audio"
            )
            output = self.make_output(source, suffix="_audio", ext=ext, out_dir=out_dir)
            steps = builder.build_audio_extract(
                source, output, stream_index=index, copy=copy, params=params, overwrite=overwrite
            )
            return ("抽取音轨", steps, output, source, duration)

        output = self.make_output(source, suffix="_audio", ext=self._output_ext(), out_dir=out_dir)
        steps = builder.build_audio_transcode(
            source,
            output,
            params,
            reverse=self.reverse.get(),
            swap_channels=self.swap.get(),
            overwrite=overwrite,
        )
        return ("音频转码", steps, output, source, duration)

    def _durations(self, paths: List[Path]) -> List[float]:
        return [self.duration_of(p) for p in paths]

    def _preview(self) -> None:
        result = self._build_steps()
        if not result:
            return
        _title, steps, _output, _source, _duration = result
        self.show_commands(steps)

    def _reset(self) -> None:
        self.codec_combo.set("aac")
        self.bitrate_spin.set(128)
        self.rate_spin.set(0)
        self.channels_spin.set(0)
        self.volume_spin.set(1.0)
        self.reverse.set(False)
        self.swap.set(False)
        self.toast("参数已重置", kind="info")

    def _enqueue(self) -> None:
        result = self._build_steps()
        if not result:
            return
        title, steps, output, source, duration = result
        job = self.make_job(
            f"{title} · {source.name}",
            steps,
            output,
            source=source,
            duration=duration,
            kind="audio",
        )
        self.submit([job])

    def on_show(self) -> None:
        if not self.out_row.get():
            self.out_row.set(self.cfg.output_dir())
