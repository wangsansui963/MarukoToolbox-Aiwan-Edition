"""视频页：压制 / 转码（对应原版“视频”页签的全部能力）。"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk
from typing import List, Optional

from ...core import builder
from ...core.ffmpeg import get_ffmpeg
from ...core.presets import VIDEO, PresetStore
from ...core.probe import MediaInfo
from .. import widgets as W
from .base import Page

PRESETS_X264 = [
    "ultrafast",
    "superfast",
    "veryfast",
    "faster",
    "fast",
    "medium",
    "slow",
    "slower",
    "veryslow",
    "placebo",
]
TUNES = ["", "film", "animation", "grain", "stillimage", "fastdecode", "zerolatency", "psnr", "ssim"]
PROFILES = ["", "baseline", "main", "high", "high10", "high422", "high444"]
LEVELS = ["", "3.0", "3.1", "3.2", "4.0", "4.1", "4.2", "5.0", "5.1", "5.2", "6.0", "6.1", "6.2"]
PIX_FMTS = ["", "yuv420p", "yuv422p", "yuv444p", "yuv420p10le", "yuv422p10le", "yuv444p10le", "nv12", "rgb24"]
CONTAINERS = ["mp4", "mkv", "mov", "avi", "webm", "ts", "flv", "m4v"]
AUDIO_CODECS = ["aac", "libmp3lame", "libopus", "libvorbis", "flac", "alac", "ac3", "eac3", "pcm_s16le", "pcm_s24le"]
DEMUXERS = ["auto", "lavf"]

VENDOR_LABEL = {
    "cpu": "CPU",
    "nvidia": "NVIDIA",
    "amd": "AMD",
    "intel": "Intel",
    "apple": "Apple",
    "other": "其它",
}


class VideoPage(Page):
    """视频压制页。"""

    title_key = "tab.video"
    icon = "▶"

    def build(self) -> None:
        self._info: Optional[MediaInfo] = None
        self._batch_mode = tk.BooleanVar(value=False)

        outer = ttk.Frame(self, style="TFrame")
        outer.pack(fill="both", expand=True)

        header = ttk.Frame(outer, style="TFrame")
        header.pack(fill="x", padx=18, pady=(14, 6))
        ttk.Label(header, text=self.t("video.title"), style="PageTitle.TLabel").pack(side="left")
        mode = ttk.Frame(header, style="TFrame")
        mode.pack(side="right")
        ttk.Radiobutton(
            mode,
            text=self.t("video.single"),
            value=False,
            variable=self._batch_mode,
            command=self._switch_mode,
            style="TRadiobutton",
        ).pack(side="left", padx=(0, 10))
        ttk.Radiobutton(
            mode,
            text=self.t("video.batch"),
            value=True,
            variable=self._batch_mode,
            command=self._switch_mode,
            style="TRadiobutton",
        ).pack(side="left")

        self.scroll = W.ScrollFrame(outer, self.theme)
        self.scroll.pack(fill="both", expand=True, padx=(18, 10), pady=(0, 8))
        body = self.scroll.inner

        self._build_source(body)
        self._build_preset(body)
        self._build_encoder(body)
        self._build_video_options(body)
        self._build_audio_options(body)
        self._build_advanced(body)
        self._build_actions(outer)

        self._refresh_encoders()
        self._switch_mode()

    # ------------------------------------------------------------------ 输入
    def _build_source(self, parent: tk.Misc) -> None:
        card = W.Card(parent, "输入与输出")
        card.pack(fill="x", pady=(0, 12))
        body = card.body

        self.single_row = self.file_row(
            body,
            self.t("video.input"),
            filetypes=W.VIDEO_TYPES,
            on_change=self._on_source_changed,
        )
        self.single_row.pack(fill="x", pady=(0, 6))

        self.batch_box = W.FileListBox(body, self.theme, filetypes=W.VIDEO_TYPES, height=6)
        self.batch_box.pack(fill="x", pady=(0, 6))

        self.source_info = ttk.Label(body, text="", style="SurfaceMuted.TLabel", anchor="w")
        self.source_info.pack(fill="x", pady=(0, 4))
        self.badges = W.BadgeBar(body, self.theme)
        self.badges.pack(fill="x", pady=(0, 8))

        self.out_row = self.file_row(body, self.t("common.output_dir"), mode="dir")
        self.out_row.set(self.cfg.output_dir())
        self.out_row.pack(fill="x")

    def _build_preset(self, parent: tk.Misc) -> None:
        card = W.Card(parent, "预设")
        card.pack(fill="x", pady=(0, 12))
        body = card.body

        row = ttk.Frame(body, style="Surface.TFrame")
        row.pack(fill="x")
        self.preset_combo = W.LabeledCombo(row, "预设", [], theme=self.theme, width=26)
        self.preset_combo.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(row, text="载入", command=self._apply_preset, width=8).pack(side="left", padx=(0, 6))
        ttk.Button(row, text=self.t("common.save"), command=self._save_preset, width=8).pack(side="left", padx=(0, 6))
        ttk.Button(row, text=self.t("common.remove"), command=self._delete_preset, width=8).pack(side="left")

        self.preset_hint = ttk.Label(body, text="内置预设可直接载入；保存会生成同名用户预设。", style="SurfaceMuted.TLabel")
        self.preset_hint.pack(fill="x", pady=(6, 0))
        self._refresh_presets()

    # ------------------------------------------------------------------ 编码器
    def _build_encoder(self, parent: tk.Misc) -> None:
        card = W.Card(parent, "编码器与码率")
        card.pack(fill="x", pady=(0, 12))
        body = card.body

        row1 = ttk.Frame(body, style="Surface.TFrame")
        row1.pack(fill="x", pady=(0, 6))
        self.encoder_combo = W.LabeledCombo(
            row1, self.t("video.encoder"), ["libx264"], theme=self.theme, width=34, state="readonly"
        )
        self.encoder_combo.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(row1, text="刷新", command=self._refresh_encoders, width=8).pack(side="left")

        self.hw_label = ttk.Label(body, text="", style="SurfaceMuted.TLabel", anchor="w")
        self.hw_label.pack(fill="x", pady=(0, 8))

        row2 = ttk.Frame(body, style="Surface.TFrame")
        row2.pack(fill="x", pady=(0, 6))
        ttk.Label(row2, text=self.t("video.mode"), style="Surface.TLabel").pack(side="left", padx=(0, 8))
        self.rate_mode = tk.StringVar(value="crf")
        for value, key in (("crf", "video.mode_crf"), ("2pass", "video.mode_2pass"), ("custom", "video.mode_custom")):
            ttk.Radiobutton(
                row2,
                text=self.t(key),
                value=value,
                variable=self.rate_mode,
                command=self._switch_rate_mode,
                style="Surface.TRadiobutton",
            ).pack(side="left", padx=(0, 12))

        self.crf_spin = W.LabeledSpin(body, self.t("video.crf"), theme=self.theme, default=23, frm=0, to=63, increment=1, decimals=1)
        self.crf_spin.pack(fill="x", pady=(0, 6))
        self.bitrate_spin = W.LabeledSpin(body, self.t("video.bitrate"), theme=self.theme, default=1000, frm=50, to=200000, increment=100)
        self.bitrate_spin.pack(fill="x", pady=(0, 6))
        self.custom_entry = W.LabeledEntry(body, "自定义参数", theme=self.theme, width=40)
        self.custom_entry.pack(fill="x", pady=(0, 6))

        row3 = ttk.Frame(body, style="Surface.TFrame")
        row3.pack(fill="x")
        self.preset_speed = W.LabeledCombo(row3, self.t("video.preset"), PRESETS_X264, theme=self.theme, default="medium", width=12)
        self.preset_speed.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.tune_combo = W.LabeledCombo(row3, self.t("video.tune"), TUNES, theme=self.theme, default="", width=12)
        self.tune_combo.pack(side="left", fill="x", expand=True)

        row4 = ttk.Frame(body, style="Surface.TFrame")
        row4.pack(fill="x", pady=(6, 0))
        self.profile_combo = W.LabeledCombo(row4, self.t("video.profile"), PROFILES, theme=self.theme, default="", width=12)
        self.profile_combo.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.level_combo = W.LabeledCombo(row4, self.t("video.level"), LEVELS, theme=self.theme, default="", width=12)
        self.level_combo.pack(side="left", fill="x", expand=True)

        self._switch_rate_mode()

    # ------------------------------------------------------------------ 视频选项
    def _build_video_options(self, parent: tk.Misc) -> None:
        card = W.Card(parent, "画面")
        card.pack(fill="x", pady=(0, 12))
        body = card.body

        self.keep_size = W.CheckRow(
            body, self.t("video.keep_size"), theme=self.theme, default=True, on_change=lambda _v: self._switch_size()
        )
        self.keep_size.pack(fill="x", pady=(0, 6))

        row = ttk.Frame(body, style="Surface.TFrame")
        row.pack(fill="x", pady=(0, 6))
        self.width_spin = W.LabeledSpin(row, self.t("video.width"), theme=self.theme, default=1920, frm=0, to=16384, increment=2)
        self.width_spin.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.height_spin = W.LabeledSpin(row, self.t("video.height"), theme=self.theme, default=1080, frm=0, to=16384, increment=2)
        self.height_spin.pack(side="left", fill="x", expand=True)

        row2 = ttk.Frame(body, style="Surface.TFrame")
        row2.pack(fill="x", pady=(0, 6))
        self.fps_spin = W.LabeledSpin(row2, self.t("video.fps"), theme=self.theme, default=0, frm=0, to=240, increment=1, decimals=3)
        self.fps_spin.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.pix_combo = W.LabeledCombo(row2, self.t("video.pixel_format"), PIX_FMTS, theme=self.theme, default="", width=14)
        self.pix_combo.pack(side="left", fill="x", expand=True)

        row3 = ttk.Frame(body, style="Surface.TFrame")
        row3.pack(fill="x", pady=(0, 6))
        self.start_frame = W.LabeledSpin(row3, self.t("video.start_frame"), theme=self.theme, default=0, frm=0, to=10000000, increment=1)
        self.start_frame.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.frame_count = W.LabeledSpin(row3, self.t("video.frame_count"), theme=self.theme, default=0, frm=0, to=10000000, increment=1)
        self.frame_count.pack(side="left", fill="x", expand=True)

        row4 = ttk.Frame(body, style="Surface.TFrame")
        row4.pack(fill="x")
        self.speed_spin = W.LabeledSpin(row4, self.t("video.speed"), theme=self.theme, default=1.0, frm=0.1, to=10, increment=0.05, decimals=2)
        self.speed_spin.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.container_combo = W.LabeledCombo(row4, self.t("video.container"), CONTAINERS, theme=self.theme, default="mp4", width=10)
        self.container_combo.pack(side="left", fill="x", expand=True)

        self._switch_size()

    # ------------------------------------------------------------------ 音频
    def _build_audio_options(self, parent: tk.Misc) -> None:
        card = W.Card(parent, "音频与字幕")
        card.pack(fill="x", pady=(0, 12))
        body = card.body

        row = ttk.Frame(body, style="Surface.TFrame")
        row.pack(fill="x", pady=(0, 6))
        ttk.Label(row, text=self.t("video.audio_mode"), style="Surface.TLabel").pack(side="left", padx=(0, 8))
        self.audio_mode = tk.StringVar(value="encode")
        for value, key in (("encode", "video.audio_encode"), ("copy", "video.audio_copy"), ("none", "video.audio_none")):
            ttk.Radiobutton(
                row,
                text=self.t(key),
                value=value,
                variable=self.audio_mode,
                command=self._switch_audio,
                style="Surface.TRadiobutton",
            ).pack(side="left", padx=(0, 12))

        row2 = ttk.Frame(body, style="Surface.TFrame")
        row2.pack(fill="x", pady=(0, 6))
        self.audio_codec = W.LabeledCombo(row2, self.t("audio.codec"), AUDIO_CODECS, theme=self.theme, default="aac", width=14)
        self.audio_codec.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.audio_bitrate = W.LabeledSpin(row2, self.t("audio.bitrate"), theme=self.theme, default=128, frm=8, to=2000, increment=16)
        self.audio_bitrate.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.audio_rate = W.LabeledSpin(row2, self.t("audio.sample_rate"), theme=self.theme, default=0, frm=0, to=192000, increment=1000)
        self.audio_rate.pack(side="left", fill="x", expand=True)

        row3 = ttk.Frame(body, style="Surface.TFrame")
        row3.pack(fill="x", pady=(0, 6))
        self.audio_channels = W.LabeledSpin(row3, self.t("audio.channels"), theme=self.theme, default=0, frm=0, to=8, increment=1)
        self.audio_channels.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.audio_volume = W.LabeledSpin(row3, "音量倍率", theme=self.theme, default=1.0, frm=0, to=10, increment=0.1, decimals=2)
        self.audio_volume.pack(side="left", fill="x", expand=True)

        W.hsep(body, pady=8)

        row4 = ttk.Frame(body, style="Surface.TFrame")
        row4.pack(fill="x", pady=(0, 6))
        ttk.Label(row4, text=self.t("video.subtitle"), style="Surface.TLabel").pack(side="left", padx=(0, 8))
        self.sub_mode = tk.StringVar(value="none")
        for value, key in (("none", "common.none"), ("embed", "video.embed_sub"), ("burn", "video.burn_sub")):
            ttk.Radiobutton(
                row4,
                text=self.t(key),
                value=value,
                variable=self.sub_mode,
                style="Surface.TRadiobutton",
            ).pack(side="left", padx=(0, 12))

        self.sub_row = self.file_row(body, "字幕文件", filetypes=W.SUBTITLE_TYPES)
        self.sub_row.pack(fill="x", pady=(0, 6))
        self.sub_lang = W.LabeledCombo(body, "字幕语言", ["chi", "jpn", "eng", "kor", "und"], theme=self.theme, default="chi", width=10)
        self.sub_lang.pack(fill="x")

        self._switch_audio()

    # ------------------------------------------------------------------ 高级
    def _build_advanced(self, parent: tk.Misc) -> None:
        card = W.Card(parent, "高级")
        card.pack(fill="x", pady=(0, 12))
        body = card.body

        row = ttk.Frame(body, style="Surface.TFrame")
        row.pack(fill="x", pady=(0, 6))
        self.threads_spin = W.LabeledSpin(row, self.t("settings.threads"), theme=self.theme, default=int(self.cfg.get("threads") or 0), frm=0, to=128, increment=1)
        self.threads_spin.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.priority_combo = W.LabeledCombo(
            row,
            self.t("settings.priority"),
            ["idle", "below_normal", "normal", "above_normal", "high"],
            theme=self.theme,
            default=str(self.cfg.get("priority") or "normal"),
            width=14,
        )
        self.priority_combo.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.demux_combo = W.LabeledCombo(row, self.t("video.demuxer"), DEMUXERS, theme=self.theme, default="auto", width=10)
        self.demux_combo.pack(side="left", fill="x", expand=True)

        self.extra_entry = W.LabeledEntry(body, self.t("video.extra_args"), theme=self.theme, width=40)
        self.extra_entry.pack(fill="x", pady=(0, 6))

        row2 = ttk.Frame(body, style="Surface.TFrame")
        row2.pack(fill="x")
        self.keyint_spin = W.LabeledSpin(row2, "关键帧间隔 (-g)", theme=self.theme, default=0, frm=0, to=100000, increment=1)
        self.keyint_spin.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.bframes_spin = W.LabeledSpin(row2, "B 帧数 (-bf)", theme=self.theme, default=-1, frm=-1, to=32, increment=1)
        self.bframes_spin.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.ref_spin = W.LabeledSpin(row2, "参考帧 (-refs)", theme=self.theme, default=0, frm=0, to=32, increment=1)
        self.ref_spin.pack(side="left", fill="x", expand=True)

        self.deblock_entry = W.LabeledEntry(body, "去块 (-deblock)", theme=self.theme, width=20)
        self.deblock_entry.pack(fill="x", pady=(6, 0))

    # ------------------------------------------------------------------ 底部动作
    def _build_actions(self, parent: tk.Misc) -> None:
        bar = ttk.Frame(parent, style="Toolbar.TFrame", padding=(18, 10))
        bar.pack(fill="x")
        ttk.Button(bar, text="命令预览", command=self._preview, style="Ghost.TButton").pack(side="left")
        ttk.Button(bar, text=self.t("common.reset"), command=self._reset, style="Ghost.TButton").pack(side="left", padx=(6, 0))
        self.summary_label = ttk.Label(bar, text="", style="Muted.TLabel")
        self.summary_label.pack(side="left", padx=(14, 0))
        ttk.Button(bar, text=self.t("common.queue"), command=self._enqueue, style="Accent.TButton").pack(side="right")

    # ------------------------------------------------------------------ 交互
    def _switch_mode(self) -> None:
        batch = bool(self._batch_mode.get())
        if batch:
            self.single_row.pack_forget()
            self.batch_box.pack(fill="x", pady=(0, 6), before=self.source_info)
            self.source_info.configure(text=f"已选择 {self.batch_box.count()} 个文件")
            self.badges.clear()
        else:
            self.batch_box.pack_forget()
            self.single_row.pack(fill="x", pady=(0, 6), before=self.source_info)

    def _switch_rate_mode(self) -> None:
        mode = self.rate_mode.get()
        for widget, visible in (
            (self.crf_spin, mode == "crf"),
            (self.bitrate_spin, mode == "2pass"),
            (self.custom_entry, mode == "custom"),
        ):
            if visible:
                widget.pack(fill="x", pady=(0, 6))
            else:
                widget.pack_forget()

    def _switch_size(self) -> None:
        keep = self.keep_size.get()
        state = "disabled" if keep else "normal"
        self.width_spin.spin.configure(state=state)
        self.height_spin.spin.configure(state=state)

    def _switch_audio(self) -> None:
        mode = self.audio_mode.get()
        state = "normal" if mode == "encode" else "disabled"
        for widget in (self.audio_codec.combo, self.audio_bitrate.spin, self.audio_rate.spin, self.audio_channels.spin, self.audio_volume.spin):
            try:
                widget.configure(state=state)
            except tk.TclError:
                pass
        if mode == "encode":
            self.audio_codec.combo.configure(state="readonly")

    def _refresh_encoders(self) -> None:
        ff = get_ffmpeg()
        encoders = ff.video_encoders()
        if not encoders:
            self.encoder_combo.set_values(["libx264"])
            self.hw_label.configure(text="未检测到 FFmpeg 编码器，请检查内置 bin 目录。")
            return
        labels: List[str] = []
        mapping = {}
        for enc in encoders:
            label = f"[{VENDOR_LABEL.get(enc.vendor, '其它')}] {enc.label}"
            labels.append(label)
            mapping[label] = enc.name
        self._encoder_map = mapping
        self.encoder_combo.set_values(labels, keep=False)
        for label, name in mapping.items():
            if name == "libx264":
                self.encoder_combo.set(label)
                break
        hw = sorted({e.vendor for e in encoders if e.vendor not in ("cpu", "other")})
        text = "硬件编码：" + ("、".join(VENDOR_LABEL.get(v, v) for v in hw) if hw else "未检测到（仅 CPU）")
        self.hw_label.configure(text=text)

    def _refresh_presets(self) -> None:
        store = PresetStore()
        self.preset_combo.set_values(store.names(VIDEO), keep=False)

    def _apply_preset(self) -> None:
        name = self.preset_combo.get()
        if not name:
            return
        store = PresetStore()
        params = store.video_params(name)
        self._fill_from_params(params)
        self.toast(f"已载入预设：{name}", kind="success")

    def _save_preset(self) -> None:
        from tkinter import simpledialog

        name = simpledialog.askstring("保存预设", "预设名称：", parent=self.app, initialvalue=self.preset_combo.get())
        if not name:
            return
        store = PresetStore()
        if store.save(VIDEO, name.strip(), PresetStore.dump_video(self.collect_params())):
            self._refresh_presets()
            self.preset_combo.set(name.strip())
            self.toast(f"预设已保存：{name.strip()}", kind="success")
        else:
            self.toast("预设保存失败", kind="danger")

    def _delete_preset(self) -> None:
        name = self.preset_combo.get()
        store = PresetStore()
        if store.is_builtin(VIDEO, name):
            self.toast("内置预设不可删除", kind="warning")
            return
        if not W.ask_confirm(self.app, "删除预设", f"确定删除预设“{name}”？"):
            return
        if store.delete(VIDEO, name):
            self._refresh_presets()
            self.toast("预设已删除", kind="success")

    def _fill_from_params(self, params: builder.VideoParams) -> None:
        mapping = getattr(self, "_encoder_map", {})
        for label, name in mapping.items():
            if name == params.encoder:
                self.encoder_combo.set(label)
                break
        self.rate_mode.set(params.rate_mode)
        self.crf_spin.set(params.crf)
        self.bitrate_spin.set(params.bitrate)
        self.custom_entry.set(params.custom_args)
        self.preset_speed.set(params.preset or "medium")
        self.tune_combo.set(params.tune)
        self.profile_combo.set(params.profile)
        self.level_combo.set(params.level)
        self.keep_size.set(params.keep_size)
        self.width_spin.set(params.width or 1920)
        self.height_spin.set(params.height or 1080)
        self.fps_spin.set(params.fps)
        self.pix_combo.set(params.pix_fmt)
        self.audio_mode.set(params.audio_mode)
        self.audio_codec.set(params.audio.codec)
        self.audio_bitrate.set(params.audio.bitrate)
        self.audio_rate.set(params.audio.sample_rate)
        self.audio_channels.set(params.audio.channels)
        self.audio_volume.set(params.audio.volume)
        self.start_frame.set(params.start_frame)
        self.frame_count.set(params.frame_count)
        self.speed_spin.set(params.speed)
        self.container_combo.set(params.container)
        self.demux_combo.set(params.demuxer)
        self.keyint_spin.set(params.keyint)
        self.bframes_spin.set(params.bframes)
        self.ref_spin.set(params.ref)
        self.deblock_entry.set(params.deblock)
        self._switch_rate_mode()
        self._switch_size()
        self._switch_audio()

    def _on_source_changed(self, path: Path) -> None:
        if not path.exists():
            self.source_info.configure(text="")
            self.badges.clear()
            self._info = None
            return
        self.source_info.configure(text="正在读取媒体信息…")
        self.badges.clear()
        self.probe(path, on_done=self._on_info)

    def _on_info(self, info: Optional[MediaInfo]) -> None:
        self._info = info
        if not info:
            self.source_info.configure(text="无法读取媒体信息")
            self.badges.clear()
            return
        self.source_info.configure(text=self.media_summary(info))
        self.badges.set_badges(info.badges())
        if info.duration:
            self.status(f"已载入 {info.path.name}（{self.media_summary(info)}）")

    # ------------------------------------------------------------------ 参数
    def collect_params(self) -> builder.VideoParams:
        mapping = getattr(self, "_encoder_map", {})
        encoder = mapping.get(self.encoder_combo.get(), "libx264")
        sub_mode = self.sub_mode.get()
        sub_path = self.sub_row.path() if sub_mode != "none" else None

        audio = builder.AudioParams(
            codec=self.audio_codec.get() or "aac",
            bitrate=self.audio_bitrate.get_int() or 128,
            sample_rate=self.audio_rate.get_int(),
            channels=self.audio_channels.get_int(),
            volume=self.audio_volume.get() or 1.0,
        )

        return builder.VideoParams(
            encoder=encoder,
            rate_mode=self.rate_mode.get(),
            crf=self.crf_spin.get(),
            bitrate=self.bitrate_spin.get_int() or 1000,
            custom_args=self.custom_entry.get(),
            preset=self.preset_speed.get(),
            tune=self.tune_combo.get(),
            profile=self.profile_combo.get(),
            level=self.level_combo.get(),
            width=self.width_spin.get_int(),
            height=self.height_spin.get_int(),
            keep_size=self.keep_size.get(),
            fps=self.fps_spin.get(),
            pix_fmt=self.pix_combo.get(),
            audio_mode=self.audio_mode.get(),
            audio=audio,
            start_frame=self.start_frame.get_int(),
            frame_count=self.frame_count.get_int(),
            speed=self.speed_spin.get() or 1.0,
            container=self.container_combo.get() or "mp4",
            threads=self.threads_spin.get_int(),
            priority=self.priority_combo.get() or "normal",
            extra_args=self.extra_entry.get(),
            demuxer=self.demux_combo.get() or "auto",
            subtitle_path=sub_path,
            subtitle_mode=sub_mode if sub_path else "none",
            subtitle_lang=self.sub_lang.get() or "chi",
            overwrite=bool(self.cfg.get("overwrite")),
            deblock=self.deblock_entry.get(),
            keyint=self.keyint_spin.get_int(),
            bframes=self.bframes_spin.get_int(),
            ref=self.ref_spin.get_int(),
        )

    # ------------------------------------------------------------------ 动作
    def _sources(self) -> List[Path]:
        if self._batch_mode.get():
            return self.batch_box.paths()
        path = self.single_row.path()
        return [path] if path else []

    def _preview(self) -> None:
        sources = self._sources()
        if not sources:
            self.toast(self.t("msg.no_input"), kind="warning")
            return
        params = self.collect_params()
        source = sources[0]
        output = self.make_output(source, suffix="_aiwan", ext=params.container)
        steps = params.build(source, output, self._info if len(sources) == 1 else None)
        self.show_commands(steps)

    def _reset(self) -> None:
        self._fill_from_params(builder.VideoParams())
        self.sub_mode.set("none")
        self.sub_row.clear()
        self.extra_entry.set("")
        self.toast("参数已重置", kind="info")

    def _enqueue(self) -> None:
        sources = self._sources()
        if not sources:
            self.toast(self.t("msg.no_input"), kind="warning")
            return
        if self.sub_mode.get() != "none" and not self.sub_row.path():
            self.toast("选择了字幕模式但未指定字幕文件", kind="warning")
            return

        params = self.collect_params()
        if self.cfg.get("confirm_before_export") and not self.confirm_params(params):
            return

        out_dir = Path(self.out_row.get()) if self.out_row.get() else self.output_dir()
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self.toast(f"输出目录不可用：{exc}", kind="danger")
            return

        jobs = []
        for source in sources:
            if not source.exists():
                self.toast(f"文件不存在：{source.name}", kind="danger")
                continue
            info = self._info if len(sources) == 1 else self.probe_sync(source)
            output = self.make_output(source, suffix="_aiwan", ext=params.container, out_dir=out_dir)
            jobs.append(self.video_job(f"视频压制 · {source.name}", source, output, params, info=info))

        if jobs:
            self.submit(jobs, confirm=False)

    def on_show(self) -> None:
        if not self.out_row.get():
            self.out_row.set(self.cfg.output_dir())
