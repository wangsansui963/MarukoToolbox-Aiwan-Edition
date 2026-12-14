"""AVS 页：生成 AVS 脚本，并可用 FFmpeg 等价滤镜直接压制（不依赖 AviSynth）。"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk
from typing import Optional

from ...core import builder
from ...core.probe import MediaInfo
from .. import widgets as W
from .base import Page


class AvsPage(Page):
    """AVS 页。"""

    title_key = "tab.avs"
    icon = "◈"

    def build(self) -> None:
        self._info: Optional[MediaInfo] = None

        outer = ttk.Frame(self, style="TFrame")
        outer.pack(fill="both", expand=True)

        header = ttk.Frame(outer, style="TFrame")
        header.pack(fill="x", padx=18, pady=(14, 6))
        ttk.Label(header, text=self.t("avs.title"), style="PageTitle.TLabel").pack(side="left")

        self.scroll = W.ScrollFrame(outer, self.theme)
        self.scroll.pack(fill="both", expand=True, padx=(18, 10), pady=(0, 8))
        body = self.scroll.inner

        self._build_source(body)
        self._build_geometry(body)
        self._build_effects(body)
        self._build_script(body)

        bar = ttk.Frame(outer, style="Toolbar.TFrame", padding=(18, 10))
        bar.pack(fill="x")
        ttk.Button(bar, text="命令预览", command=self._preview, style="Ghost.TButton").pack(side="left")
        ttk.Button(bar, text=self.t("avs.export"), command=self._export_script, style="Ghost.TButton").pack(side="left", padx=(6, 0))
        ttk.Button(bar, text=self.t("common.queue"), command=self._enqueue, style="Accent.TButton").pack(side="right")

    # ------------------------------------------------------------------ 源
    def _build_source(self, parent: tk.Misc) -> None:
        card = W.Card(parent, self.t("avs.source"))
        card.pack(fill="x", pady=(0, 12))
        body = card.body

        self.source_row = self.file_row(body, self.t("common.input"), filetypes=W.VIDEO_TYPES, on_change=self._on_source)
        self.source_row.pack(fill="x", pady=(0, 6))
        self.sub_row = self.file_row(body, "字幕（可选）", filetypes=W.SUBTITLE_TYPES)
        self.sub_row.pack(fill="x", pady=(0, 6))
        self.source_info = ttk.Label(body, text="", style="SurfaceMuted.TLabel", anchor="w")
        self.source_info.pack(fill="x", pady=(0, 4))
        self.badges = W.BadgeBar(body, self.theme)
        self.badges.pack(fill="x")

    # ------------------------------------------------------------------ 几何
    def _build_geometry(self, parent: tk.Misc) -> None:
        card = W.Card(parent, "裁剪与加边")
        card.pack(fill="x", pady=(0, 12))
        body = card.body

        ttk.Label(body, text="裁剪（像素）", style="SurfaceBold.TLabel").pack(fill="x", pady=(0, 4))
        row = ttk.Frame(body, style="Surface.TFrame")
        row.pack(fill="x", pady=(0, 8))
        self.crop_left = W.LabeledSpin(row, "左", theme=self.theme, default=0, frm=0, to=8192, increment=2)
        self.crop_left.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.crop_right = W.LabeledSpin(row, "右", theme=self.theme, default=0, frm=0, to=8192, increment=2)
        self.crop_right.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.crop_top = W.LabeledSpin(row, "上", theme=self.theme, default=0, frm=0, to=8192, increment=2)
        self.crop_top.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.crop_bottom = W.LabeledSpin(row, "下", theme=self.theme, default=0, frm=0, to=8192, increment=2)
        self.crop_bottom.pack(side="left", fill="x", expand=True)

        ttk.Label(body, text="加边（像素）", style="SurfaceBold.TLabel").pack(fill="x", pady=(0, 4))
        row2 = ttk.Frame(body, style="Surface.TFrame")
        row2.pack(fill="x", pady=(0, 8))
        self.pad_left = W.LabeledSpin(row2, "左", theme=self.theme, default=0, frm=0, to=8192, increment=2)
        self.pad_left.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.pad_right = W.LabeledSpin(row2, "右", theme=self.theme, default=0, frm=0, to=8192, increment=2)
        self.pad_right.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.pad_top = W.LabeledSpin(row2, "上", theme=self.theme, default=0, frm=0, to=8192, increment=2)
        self.pad_top.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.pad_bottom = W.LabeledSpin(row2, "下", theme=self.theme, default=0, frm=0, to=8192, increment=2)
        self.pad_bottom.pack(side="left", fill="x", expand=True)

        self.pad_color = W.LabeledEntry(body, "边框颜色", theme=self.theme, default="$000000", width=12)
        self.pad_color.pack(fill="x")

    # ------------------------------------------------------------------ 效果
    def _build_effects(self, parent: tk.Misc) -> None:
        card = W.Card(parent, "时间与效果")
        card.pack(fill="x", pady=(0, 12))
        body = card.body

        row = ttk.Frame(body, style="Surface.TFrame")
        row.pack(fill="x", pady=(0, 6))
        self.trim_start = W.LabeledSpin(row, "起始（秒）", theme=self.theme, default=0, frm=0, to=100000, increment=0.5, decimals=2)
        self.trim_start.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.trim_end = W.LabeledSpin(row, "结束（秒）", theme=self.theme, default=0, frm=0, to=100000, increment=0.5, decimals=2)
        self.trim_end.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.fps_spin = W.LabeledSpin(row, self.t("video.fps"), theme=self.theme, default=0, frm=0, to=240, increment=1, decimals=3)
        self.fps_spin.pack(side="left", fill="x", expand=True)

        row2 = ttk.Frame(body, style="Surface.TFrame")
        row2.pack(fill="x", pady=(0, 6))
        self.brightness = W.LabeledSpin(row2, "亮度 (-100~100)", theme=self.theme, default=0, frm=-100, to=100, increment=1)
        self.brightness.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.sharpen = W.LabeledSpin(row2, "锐化 (0~1.5)", theme=self.theme, default=0, frm=0, to=1.5, increment=0.1, decimals=2)
        self.sharpen.pack(side="left", fill="x", expand=True)

        self.denoise = W.CheckRow(body, "降噪 (hqdn3d)", theme=self.theme, default=False)
        self.denoise.pack(fill="x", pady=(0, 6))

        W.hsep(body, pady=8)
        row3 = ttk.Frame(body, style="Surface.TFrame")
        row3.pack(fill="x")
        self.encoder_combo = W.LabeledCombo(row3, "编码器", ["libx264", "libx265"], theme=self.theme, default="libx264", width=16)
        self.encoder_combo.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.crf_spin = W.LabeledSpin(row3, "CRF", theme=self.theme, default=20, frm=0, to=63, increment=1)
        self.crf_spin.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.preset_combo = W.LabeledCombo(
            row3, "preset", ["veryfast", "faster", "fast", "medium", "slow", "slower"], theme=self.theme, default="medium", width=12
        )
        self.preset_combo.pack(side="left", fill="x", expand=True)

    # ------------------------------------------------------------------ 脚本预览
    def _build_script(self, parent: tk.Misc) -> None:
        card = W.Card(parent, self.t("avs.script"))
        card.pack(fill="x", pady=(0, 12))
        body = card.body
        self.script_text = tk.Text(body, height=10, wrap="none", padx=10, pady=8)
        self.script_text.pack(side="left", fill="both", expand=True)
        self.theme.register_plain(self.script_text, kind="text")
        scroll = ttk.Scrollbar(body, orient="vertical", command=self.script_text.yview, style="Vertical.TScrollbar")
        scroll.pack(side="right", fill="y")
        self.script_text.configure(yscrollcommand=scroll.set)

        row = ttk.Frame(card, style="Surface.TFrame")
        row.pack(fill="x", pady=(8, 0))
        ttk.Button(row, text="刷新脚本", command=self._refresh_script, style="Ghost.TButton").pack(side="left")
        ttk.Button(row, text=self.t("common.copy"), command=self._copy_script, style="Ghost.TButton").pack(side="left", padx=(6, 0))

    # ------------------------------------------------------------------ 交互
    def _on_source(self, path: Path) -> None:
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
        self._refresh_script()

    def collect(self) -> Optional[builder.AvsParams]:
        source = self.source_row.path()
        if not source:
            return None
        sub = self.sub_row.path()
        return builder.AvsParams(
            source=source,
            subtitle=Path(sub) if sub and Path(sub).exists() else None,
            pad_left=self.pad_left.get_int(),
            pad_right=self.pad_right.get_int(),
            pad_top=self.pad_top.get_int(),
            pad_bottom=self.pad_bottom.get_int(),
            pad_color=self.pad_color.get() or "$000000",
            crop_left=self.crop_left.get_int(),
            crop_right=self.crop_right.get_int(),
            crop_top=self.crop_top.get_int(),
            crop_bottom=self.crop_bottom.get_int(),
            trim_start=self.trim_start.get(),
            trim_end=self.trim_end.get(),
            brightness=self.brightness.get(),
            sharpen=self.sharpen.get(),
            denoise=self.denoise.get(),
            fps=self.fps_spin.get(),
        )

    def _refresh_script(self) -> None:
        params = self.collect()
        self.script_text.configure(state="normal")
        self.script_text.delete("1.0", "end")
        if params:
            self.script_text.insert("1.0", params.script())
        else:
            self.script_text.insert("1.0", "请先选择源文件。")
        self.script_text.configure(state="disabled")

    def _copy_script(self) -> None:
        self._refresh_script()
        W.copy_to_clipboard(self.app, self.script_text.get("1.0", "end-1c"))
        self.toast("脚本已复制到剪贴板", kind="success")

    def _export_script(self) -> None:
        params = self.collect()
        if not params:
            self.toast(self.t("msg.no_input"), kind="warning")
            return
        from tkinter import filedialog

        target = filedialog.asksaveasfilename(
            title=self.t("avs.export"),
            initialfile=f"{params.source.stem}.avs",
            defaultextension=".avs",
            filetypes=[("AVS 脚本", "*.avs"), ("所有文件", "*.*")],
            parent=self.app,
        )
        if not target:
            return
        try:
            Path(target).write_text(params.script(), encoding="utf-8")
            self.toast(f"脚本已导出：{Path(target).name}", kind="success")
        except OSError as exc:
            self.toast(f"导出失败：{exc}", kind="danger")

    def _video_params(self) -> builder.VideoParams:
        return builder.VideoParams(
            encoder=self.encoder_combo.get() or "libx264",
            rate_mode="crf",
            crf=self.crf_spin.get(),
            preset=self.preset_combo.get() or "medium",
            audio_mode="copy",
        )

    def _build_steps(self):
        source = self.require_input(self.source_row.path(), "源文件")
        if not source:
            return None
        params = self.collect()
        if not params:
            return None
        output = self.make_output(source, suffix="_avs", ext="mp4")
        steps = builder.build_avs_render(
            source, output, params, video=self._video_params(), overwrite=bool(self.cfg.get("overwrite"))
        )
        duration = self._info.duration if self._info else self.duration_of(source)
        if params.trim_end > params.trim_start:
            duration = params.trim_end - params.trim_start
        return ("AVS 压制", steps, output, source, duration)

    def _preview(self) -> None:
        result = self._build_steps()
        if result:
            self.show_commands(result[1])

    def _enqueue(self) -> None:
        result = self._build_steps()
        if not result:
            return
        title, steps, output, source, duration = result
        job = self.make_job(f"{title} · {source.name}", steps, output, source=source, duration=duration, kind="avs")
        self.submit([job])
