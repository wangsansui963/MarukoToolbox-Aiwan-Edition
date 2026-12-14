"""抽取页：按轨道无损抽流（视频 / 音频 / 字幕）。"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk
from typing import Dict, List, Optional

from ...core import builder
from ...core.probe import MediaInfo, Stream
from .. import widgets as W
from .base import Page

KIND_LABEL = {"video": "视频流", "audio": "音频流", "subtitle": "字幕流", "data": "数据流", "attachment": "附件"}


class ExtractPage(Page):
    """抽取页。"""

    title_key = "tab.extract"
    icon = "⇪"

    def build(self) -> None:
        self._info: Optional[MediaInfo] = None
        self._stream_map: Dict[str, Stream] = {}

        outer = ttk.Frame(self, style="TFrame")
        outer.pack(fill="both", expand=True)

        header = ttk.Frame(outer, style="TFrame")
        header.pack(fill="x", padx=18, pady=(14, 6))
        ttk.Label(header, text=self.t("extract.title"), style="PageTitle.TLabel").pack(side="left")

        self.scroll = W.ScrollFrame(outer, self.theme)
        self.scroll.pack(fill="both", expand=True, padx=(18, 10), pady=(0, 8))
        body = self.scroll.inner

        card = W.Card(body, "源文件")
        card.pack(fill="x", pady=(0, 12))
        inner = card.body

        self.source_row = self.file_row(inner, self.t("common.input"), filetypes=W.MEDIA_TYPES, on_change=self._on_source)
        self.source_row.pack(fill="x", pady=(0, 6))
        self.source_info = ttk.Label(inner, text="请选择要抽取轨道的媒体文件。", style="SurfaceMuted.TLabel", anchor="w")
        self.source_info.pack(fill="x", pady=(0, 4))
        self.badges = W.BadgeBar(inner, self.theme)
        self.badges.pack(fill="x")

        track_card = W.Card(body, self.t("extract.track"))
        track_card.pack(fill="x", pady=(0, 12))
        track_body = track_card.body

        self.track_list = tk.Listbox(track_body, height=8, selectmode="extended", exportselection=False)
        self.track_list.pack(side="left", fill="both", expand=True)
        self.theme.register_plain(self.track_list, kind="listbox")
        scroll = ttk.Scrollbar(track_body, orient="vertical", command=self.track_list.yview, style="Vertical.TScrollbar")
        scroll.pack(side="right", fill="y")
        self.track_list.configure(yscrollcommand=scroll.set)

        quick = ttk.Frame(track_card, style="Surface.TFrame")
        quick.pack(fill="x", pady=(8, 0))
        ttk.Label(quick, text="快速选择：", style="SurfaceMuted.TLabel").pack(side="left", padx=(0, 8))
        ttk.Button(quick, text=self.t("extract.video"), command=lambda: self._select_kind("video"), style="Ghost.TButton").pack(side="left", padx=(0, 4))
        ttk.Button(quick, text=self.t("extract.audio"), command=lambda: self._select_kind("audio"), style="Ghost.TButton").pack(side="left", padx=(0, 4))
        ttk.Button(quick, text=self.t("extract.subtitle"), command=lambda: self._select_kind("subtitle"), style="Ghost.TButton").pack(side="left", padx=(0, 4))
        ttk.Button(quick, text=self.t("extract.all"), command=self._select_all, style="Ghost.TButton").pack(side="left")

        out_card = W.Card(body, self.t("common.output"))
        out_card.pack(fill="x", pady=(0, 12))
        self.out_row = self.file_row(out_card.body, self.t("common.output_dir"), mode="dir")
        self.out_row.set(self.cfg.output_dir())
        self.out_row.pack(fill="x")

        bar = ttk.Frame(outer, style="Toolbar.TFrame", padding=(18, 10))
        bar.pack(fill="x")
        ttk.Button(bar, text="命令预览", command=self._preview, style="Ghost.TButton").pack(side="left")
        ttk.Button(bar, text=self.t("common.queue"), command=self._enqueue, style="Accent.TButton").pack(side="right")

    # ------------------------------------------------------------------ 交互
    def _on_source(self, path: Path) -> None:
        self.track_list.delete(0, "end")
        self._stream_map.clear()
        self._info = None
        if not path.exists():
            self.source_info.configure(text="请选择要抽取轨道的媒体文件。")
            self.badges.clear()
            return
        self.source_info.configure(text="正在读取轨道信息…")
        self.probe(path, on_done=self._on_info)

    def _on_info(self, info: Optional[MediaInfo]) -> None:
        self._info = info
        self.track_list.delete(0, "end")
        self._stream_map.clear()
        if not info:
            self.source_info.configure(text="无法读取媒体信息")
            self.badges.clear()
            return
        self.source_info.configure(text=self.media_summary(info))
        self.badges.set_badges(info.badges())
        for stream in info.streams:
            label = f"#{stream.index}  {KIND_LABEL.get(stream.codec_type, stream.codec_type)}  {stream.label()}"
            self.track_list.insert("end", label)
            self._stream_map[label] = stream

    def _select_kind(self, kind: str) -> None:
        self.track_list.selection_clear(0, "end")
        for index, label in enumerate(self.track_list.get(0, "end")):
            stream = self._stream_map.get(label)
            if stream and stream.codec_type == kind:
                self.track_list.selection_set(index)

    def _select_all(self) -> None:
        self.track_list.selection_set(0, "end")

    def _selected_streams(self) -> List[Stream]:
        return [
            self._stream_map[label]
            for label in (self.track_list.get(i) for i in self.track_list.curselection())
            if label in self._stream_map
        ]

    def _out_dir(self) -> Path:
        raw = self.out_row.get()
        out_dir = Path(raw) if raw else self.output_dir()
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            out_dir = self.output_dir()
        return out_dir

    def _build_jobs(self) -> List:
        source = self.require_input(self.source_row.path(), "源文件")
        if not source:
            return []
        streams = self._selected_streams()
        if not streams:
            self.toast("请至少选择一条轨道", kind="warning")
            return []

        overwrite = bool(self.cfg.get("overwrite"))
        out_dir = self._out_dir()
        jobs = []
        for stream in streams:
            ext = builder.stream_extension(stream.codec_name, stream.codec_type)
            suffix = f"_track{stream.index}"
            output = self.make_output(source, suffix=suffix, ext=ext, out_dir=out_dir)
            steps = builder.build_extract_stream(source, output, stream.index, overwrite=overwrite)
            jobs.append(
                self.make_job(
                    f"抽取 #{stream.index} {stream.codec_name} · {source.name}",
                    steps,
                    output,
                    source=source,
                    duration=0.0,
                    kind="extract",
                )
            )
        return jobs

    def _preview(self) -> None:
        jobs = self._build_jobs()
        if jobs:
            steps: List = []
            for job in jobs:
                steps.extend(job.steps)
            self.show_commands(steps)

    def _enqueue(self) -> None:
        jobs = self._build_jobs()
        if jobs:
            self.submit(jobs)

    def on_show(self) -> None:
        if not self.out_row.get():
            self.out_row.set(self.cfg.output_dir())
