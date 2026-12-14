"""字幕页：封装外挂字幕、导出内嵌字幕、移除字幕、轨道筛选。"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk
from typing import Dict, List, Optional

from ...core import builder
from ...core.probe import MediaInfo, Stream
from .. import widgets as W
from .base import Page


class SubtitlePage(Page):
    """字幕页。"""

    title_key = "tab.subtitle"
    icon = "字"

    def build(self) -> None:
        self._mode = tk.StringVar(value="embed")
        self._info: Optional[MediaInfo] = None
        self._sub_map: Dict[str, Stream] = {}
        self._track_map: Dict[str, str] = {}

        outer = ttk.Frame(self, style="TFrame")
        outer.pack(fill="both", expand=True)

        header = ttk.Frame(outer, style="TFrame")
        header.pack(fill="x", padx=18, pady=(14, 6))
        ttk.Label(header, text=self.t("subtitle.title"), style="PageTitle.TLabel").pack(side="left")
        tabs = ttk.Frame(header, style="TFrame")
        tabs.pack(side="right")
        for value, key in (
            ("embed", "subtitle.embed"),
            ("export", "subtitle.export"),
            ("remove", "subtitle.remove"),
            ("keep", "subtitle.keep"),
        ):
            ttk.Radiobutton(
                tabs, text=self.t(key), value=value, variable=self._mode, command=self._switch_mode, style="TRadiobutton"
            ).pack(side="left", padx=(0, 10))

        self.scroll = W.ScrollFrame(outer, self.theme)
        self.scroll.pack(fill="both", expand=True, padx=(18, 10), pady=(0, 8))
        body = self.scroll.inner

        self._build_source(body)
        self._build_embed(body)
        self._build_export(body)
        self._build_remove(body)
        self._build_keep(body)
        self._build_actions(outer)
        self._switch_mode()

    # ------------------------------------------------------------------ 源
    def _build_source(self, parent: tk.Misc) -> None:
        card = W.Card(parent, "源文件")
        card.pack(fill="x", pady=(0, 12))
        body = card.body
        self.source_row = self.file_row(body, self.t("common.input"), filetypes=W.MEDIA_TYPES, on_change=self._on_source)
        self.source_row.pack(fill="x", pady=(0, 6))
        self.source_info = ttk.Label(body, text="请选择包含或需要字幕的媒体文件。", style="SurfaceMuted.TLabel", anchor="w")
        self.source_info.pack(fill="x", pady=(0, 4))
        self.badges = W.BadgeBar(body, self.theme)
        self.badges.pack(fill="x")

    # ------------------------------------------------------------------ 封装
    def _build_embed(self, parent: tk.Misc) -> None:
        card = W.Card(parent, self.t("subtitle.embed"))
        card.pack(fill="x", pady=(0, 12))
        self.embed_card = card
        body = card.body

        self.sub_file = self.file_row(body, "外挂字幕", filetypes=W.SUBTITLE_TYPES)
        self.sub_file.pack(fill="x", pady=(0, 6))
        row = ttk.Frame(body, style="Surface.TFrame")
        row.pack(fill="x")
        self.sub_lang = W.LabeledCombo(row, "语言标记", ["chi", "jpn", "eng", "kor", "und"], theme=self.theme, default="chi", width=10)
        self.sub_lang.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.embed_container = W.LabeledCombo(row, "输出容器", ["mkv", "mp4", "mov"], theme=self.theme, default="mkv", width=10)
        self.embed_container.pack(side="left", fill="x", expand=True)
        ttk.Label(body, text="封装为软字幕轨，不影响画质；MP4 仅支持 SRT / MOV_TEXT。", style="SurfaceMuted.TLabel", anchor="w").pack(
            fill="x", pady=(6, 0)
        )

    # ------------------------------------------------------------------ 导出
    def _build_export(self, parent: tk.Misc) -> None:
        card = W.Card(parent, self.t("subtitle.export"))
        card.pack(fill="x", pady=(0, 12))
        self.export_card = card
        body = card.body
        self.sub_track = W.LabeledCombo(body, "字幕轨", [], theme=self.theme, width=44)
        self.sub_track.pack(fill="x")
        ttk.Label(body, text="仅当源文件含内嵌字幕轨时可用。", style="SurfaceMuted.TLabel", anchor="w").pack(fill="x", pady=(6, 0))

    # ------------------------------------------------------------------ 移除
    def _build_remove(self, parent: tk.Misc) -> None:
        card = W.Card(parent, self.t("subtitle.remove"))
        card.pack(fill="x", pady=(0, 12))
        self.remove_card = card
        body = card.body
        self.remove_container = W.LabeledCombo(body, "输出容器", ["mp4", "mkv", "mov"], theme=self.theme, default="mp4", width=10)
        self.remove_container.pack(fill="x")
        ttk.Label(body, text="移除全部字幕轨，其余轨道无损复制。", style="SurfaceMuted.TLabel", anchor="w").pack(fill="x", pady=(6, 0))

    # ------------------------------------------------------------------ 轨道筛选
    def _build_keep(self, parent: tk.Misc) -> None:
        card = W.Card(parent, self.t("subtitle.keep"))
        card.pack(fill="x", pady=(0, 12))
        self.keep_card = card
        body = card.body

        self.track_list = tk.Listbox(body, height=8, selectmode="extended", exportselection=False)
        self.track_list.pack(side="left", fill="both", expand=True)
        self.theme.register_plain(self.track_list, kind="listbox")
        scroll = ttk.Scrollbar(body, orient="vertical", command=self.track_list.yview, style="Vertical.TScrollbar")
        scroll.pack(side="right", fill="y")
        self.track_list.configure(yscrollcommand=scroll.set)

        self.keep_container = W.LabeledCombo(card, "输出容器", ["mp4", "mkv", "mov"], theme=self.theme, default="mkv", width=10)
        self.keep_container.pack(fill="x", pady=(8, 0))
        ttk.Label(card, text="只保留选中的轨道，全部无损复制。", style="SurfaceMuted.TLabel", anchor="w").pack(fill="x", pady=(4, 0))

    def _build_actions(self, parent: tk.Misc) -> None:
        bar = ttk.Frame(parent, style="Toolbar.TFrame", padding=(18, 10))
        bar.pack(fill="x")
        ttk.Button(bar, text="命令预览", command=self._preview, style="Ghost.TButton").pack(side="left")
        ttk.Button(bar, text=self.t("common.queue"), command=self._enqueue, style="Accent.TButton").pack(side="right")

    # ------------------------------------------------------------------ 交互
    def _switch_mode(self) -> None:
        mode = self._mode.get()
        cards = {
            "embed": self.embed_card,
            "export": self.export_card,
            "remove": self.remove_card,
            "keep": self.keep_card,
        }
        for key, card in cards.items():
            if key == mode:
                card.pack(fill="x", pady=(0, 12))
            else:
                card.pack_forget()

    def _on_source(self, path: Path) -> None:
        self._info = None
        self.sub_track.set_values([])
        self.track_list.delete(0, "end")
        self._sub_map.clear()
        self._track_map.clear()
        if not path.exists():
            self.source_info.configure(text="请选择包含或需要字幕的媒体文件。")
            self.badges.clear()
            return
        self.source_info.configure(text="正在读取媒体信息…")
        self.probe(path, on_done=self._on_info)

    def _on_info(self, info: Optional[MediaInfo]) -> None:
        self._info = info
        self.track_list.delete(0, "end")
        self._sub_map.clear()
        self._track_map.clear()
        if not info:
            self.source_info.configure(text="无法读取媒体信息")
            self.badges.clear()
            self.sub_track.set_values([])
            return
        self.source_info.configure(text=self.media_summary(info))
        self.badges.set_badges(info.badges())

        sub_labels: List[str] = []
        for stream in info.streams:
            label = f"#{stream.index}  {stream.codec_type}  {stream.label()}"
            self.track_list.insert("end", label)
            self._track_map[label] = f"0:{stream.index}"
            if stream.is_subtitle:
                sub_labels.append(f"#{stream.index}  {stream.label()}")
                self._sub_map[f"#{stream.index}  {stream.label()}"] = stream
        self.sub_track.set_values(sub_labels, keep=False)
        if not sub_labels:
            self.source_info.configure(text=self.media_summary(info) + " · 未发现内嵌字幕轨")

    # ------------------------------------------------------------------ 任务
    def _build_steps(self):
        mode = self._mode.get()
        source = self.require_input(self.source_row.path(), "源文件")
        if not source:
            return None
        overwrite = bool(self.cfg.get("overwrite"))
        out_dir = self.output_dir()
        duration = self._info.duration if self._info else self.duration_of(source)

        if mode == "embed":
            subtitle = self.require_input(self.sub_file.path(), "外挂字幕")
            if not subtitle:
                return None
            container = self.embed_container.get() or "mkv"
            output = self.make_output(source, suffix="_subbed", ext=container, out_dir=out_dir)
            steps = builder.build_subtitle_embed(
                source, subtitle, output, language=self.sub_lang.get() or "chi", overwrite=overwrite
            )
            return ("封装字幕", steps, output, source, duration)

        if mode == "export":
            label = self.sub_track.get()
            stream = self._sub_map.get(label)
            if not stream:
                self.toast("请选择一条字幕轨", kind="warning")
                return None
            ext = builder.stream_extension(stream.codec_name, "subtitle")
            output = self.make_output(source, suffix=f"_sub{stream.index}", ext=ext, out_dir=out_dir)
            steps = builder.build_subtitle_export(source, output, stream.index, overwrite=overwrite)
            return ("导出字幕", steps, output, source, 0.0)

        if mode == "remove":
            container = self.remove_container.get() or "mp4"
            output = self.make_output(source, suffix="_nosub", ext=container, out_dir=out_dir)
            steps = builder.build_subtitle_remove(source, output, overwrite=overwrite)
            return ("移除字幕", steps, output, source, duration)

        selection = [self.track_list.get(i) for i in self.track_list.curselection()]
        keep = [self._track_map[label] for label in selection if label in self._track_map]
        if not keep:
            self.toast("请至少选择一条要保留的轨道", kind="warning")
            return None
        container = self.keep_container.get() or "mkv"
        output = self.make_output(source, suffix="_tracks", ext=container, out_dir=out_dir)
        steps = builder.build_tracks_keep(source, output, keep, overwrite=overwrite)
        return ("轨道筛选", steps, output, source, duration)

    def _preview(self) -> None:
        result = self._build_steps()
        if result:
            self.show_commands(result[1])

    def _enqueue(self) -> None:
        result = self._build_steps()
        if not result:
            return
        title, steps, output, source, duration = result
        job = self.make_job(f"{title} · {source.name}", steps, output, source=source, duration=duration, kind="subtitle")
        self.submit([job])
