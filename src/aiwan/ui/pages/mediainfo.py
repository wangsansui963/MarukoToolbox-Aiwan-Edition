"""MediaInfo 页：查看媒体详情、特性指示灯、CSV 导出、A/B 对比。"""

from __future__ import annotations

import csv
import json
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk
from typing import Optional

from ...core.probe import MediaInfo, ProbeError, format_duration, format_size, probe
from .. import widgets as W
from .base import Page


class MediaInfoPage(Page):
    """媒体信息页。"""

    title_key = "tab.mediainfo"
    icon = "ⓘ"

    def build(self) -> None:
        self._info_a: Optional[MediaInfo] = None
        self._info_b: Optional[MediaInfo] = None
        self._compare = tk.BooleanVar(value=False)

        outer = ttk.Frame(self, style="TFrame")
        outer.pack(fill="both", expand=True)

        header = ttk.Frame(outer, style="TFrame")
        header.pack(fill="x", padx=18, pady=(14, 6))
        ttk.Label(header, text=self.t("mediainfo.title"), style="PageTitle.TLabel").pack(side="left")
        right = ttk.Frame(header, style="TFrame")
        right.pack(side="right")
        ttk.Checkbutton(
            right, text=self.t("mediainfo.compare"), variable=self._compare, command=self._switch_compare, style="TCheckbutton"
        ).pack(side="left", padx=(0, 10))
        ttk.Button(right, text=self.t("mediainfo.export_csv"), command=self._export_csv, style="Ghost.TButton").pack(side="left", padx=(0, 6))
        ttk.Button(right, text="导出 JSON", command=self._export_json, style="Ghost.TButton").pack(side="left", padx=(0, 6))
        ttk.Button(right, text=self.t("common.copy"), command=self._copy, style="Ghost.TButton").pack(side="left")

        self.scroll = W.ScrollFrame(outer, self.theme)
        self.scroll.pack(fill="both", expand=True, padx=(18, 10), pady=(0, 12))
        body = self.scroll.inner

        # A 文件
        self.card_a = W.Card(body, "文件 A")
        self.card_a.pack(fill="x", pady=(0, 12))
        inner_a = self.card_a.body
        self.row_a = self.file_row(inner_a, "文件", filetypes=W.MEDIA_TYPES, on_change=lambda p: self._load(p, "a"))
        self.row_a.pack(fill="x", pady=(0, 6))
        self.info_a = ttk.Label(inner_a, text="请选择媒体文件。", style="SurfaceMuted.TLabel", anchor="w")
        self.info_a.pack(fill="x", pady=(0, 4))
        self.badges_a = W.BadgeBar(inner_a, self.theme)
        self.badges_a.pack(fill="x", pady=(0, 8))
        self.kv_a = W.KeyValueView(inner_a, self.theme)
        self.kv_a.pack(fill="x")

        # B 文件（对比模式）
        self.card_b = W.Card(body, "文件 B")
        inner_b = self.card_b.body
        self.row_b = self.file_row(inner_b, "文件", filetypes=W.MEDIA_TYPES, on_change=lambda p: self._load(p, "b"))
        self.row_b.pack(fill="x", pady=(0, 6))
        self.info_b = ttk.Label(inner_b, text="请选择对比文件。", style="SurfaceMuted.TLabel", anchor="w")
        self.info_b.pack(fill="x", pady=(0, 4))
        self.badges_b = W.BadgeBar(inner_b, self.theme)
        self.badges_b.pack(fill="x", pady=(0, 8))
        self.kv_b = W.KeyValueView(inner_b, self.theme)
        self.kv_b.pack(fill="x")

        # 轨道表
        self.track_card = W.Card(body, "轨道")
        self.track_card.pack(fill="x", pady=(0, 12))
        track_body = self.track_card.body
        columns = ("index", "type", "codec", "detail", "bitrate", "lang")
        self.tree = ttk.Treeview(track_body, columns=columns, show="headings", height=8)
        for col, title, width in (
            ("index", "#", 50),
            ("type", "类型", 80),
            ("codec", "编码", 110),
            ("detail", "详情", 320),
            ("bitrate", "码率", 100),
            ("lang", "语言", 80),
        ):
            self.tree.heading(col, text=title)
            self.tree.column(col, width=width, anchor="w")
        self.tree.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(track_body, orient="vertical", command=self.tree.yview, style="Vertical.TScrollbar")
        scroll.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=scroll.set)

        # 对比结果
        self.diff_card = W.Card(body, "对比结果")
        self.diff_body = self.diff_card.body
        self.diff_text = tk.Text(self.diff_body, height=10, wrap="none", padx=10, pady=8)
        self.diff_text.pack(side="left", fill="both", expand=True)
        self.theme.register_plain(self.diff_text, kind="text")
        diff_scroll = ttk.Scrollbar(self.diff_body, orient="vertical", command=self.diff_text.yview, style="Vertical.TScrollbar")
        diff_scroll.pack(side="right", fill="y")
        self.diff_text.configure(yscrollcommand=diff_scroll.set)

        self._switch_compare()

    # ------------------------------------------------------------------ 交互
    def _switch_compare(self) -> None:
        compare = bool(self._compare.get())
        if compare:
            self.card_b.pack(fill="x", pady=(0, 12), before=self.track_card)
            self.diff_card.pack(fill="x", pady=(0, 12))
        else:
            self.card_b.pack_forget()
            self.diff_card.pack_forget()

    def _load(self, path: Path, slot: str) -> None:
        if not path.exists():
            return
        info_label = self.info_a if slot == "a" else self.info_b
        badges = self.badges_a if slot == "a" else self.badges_b
        kv = self.kv_a if slot == "a" else self.kv_b
        info_label.configure(text="正在读取…")
        badges.clear()

        def done(info: Optional[MediaInfo]) -> None:
            if slot == "a":
                self._info_a = info
            else:
                self._info_b = info
            if not info:
                info_label.configure(text="无法读取媒体信息")
                kv.clear()
                return
            info_label.configure(text=self.media_summary(info))
            badges.set_badges(info.badges())
            kv.set_rows(self._rows(info))
            if slot == "a":
                self._fill_tree(info)
            self._refresh_diff()

        self.probe(path, on_done=done)

    def _rows(self, info: MediaInfo):
        rows = [
            ("文件", info.path.name),
            ("路径", str(info.path.parent)),
            ("容器", info.format_name),
            ("时长", format_duration(info.duration)),
            ("大小", format_size(info.size)),
        ]
        if info.bit_rate:
            rows.append(("总码率", f"{info.bit_rate // 1000} kbps"))
        video = info.first_video()
        if video:
            rows.append(("分辨率", f"{video.width}x{video.height}"))
            if video.fps():
                rows.append(("帧率", f"{video.fps():g} fps"))
            if video.pix_fmt:
                rows.append(("像素格式", video.pix_fmt))
            if video.profile():
                rows.append(("Profile", video.profile()))
            if video.color_transfer():
                rows.append(("色彩传递", video.color_transfer()))
        audio = info.first_audio()
        if audio:
            rows.append(("音频", audio.label()))
        rows.append(("轨道数", str(len(info.streams))))
        return rows

    def _fill_tree(self, info: MediaInfo) -> None:
        for item in self.tree.get_children():
            self.tree.delete(item)
        for stream in info.streams:
            detail = stream.label()
            if stream.is_video:
                detail = f"{stream.width}x{stream.height} {stream.fps():g}fps {stream.pix_fmt}".strip()
            elif stream.is_audio:
                detail = f"{stream.channels}ch {stream.sample_rate}Hz".strip()
            self.tree.insert(
                "",
                "end",
                values=(
                    stream.index,
                    stream.codec_type,
                    stream.codec_name,
                    detail,
                    f"{stream.bit_rate // 1000} kbps" if stream.bit_rate else "-",
                    stream.language or "-",
                ),
            )

    def _refresh_diff(self) -> None:
        if not self._compare.get():
            return
        a, b = self._info_a, self._info_b
        self.diff_text.configure(state="normal")
        self.diff_text.delete("1.0", "end")
        if not a or not b:
            self.diff_text.insert("1.0", "请同时选择文件 A 与文件 B。")
        else:
            lines = []
            fields = [
                ("时长", format_duration(a.duration), format_duration(b.duration)),
                ("大小", format_size(a.size), format_size(b.size)),
                ("总码率", f"{a.bit_rate // 1000} kbps", f"{b.bit_rate // 1000} kbps"),
                ("容器", a.format_name, b.format_name),
                ("轨道数", str(len(a.streams)), str(len(b.streams))),
            ]
            va, vb = a.first_video(), b.first_video()
            if va and vb:
                fields.append(("分辨率", f"{va.width}x{va.height}", f"{vb.width}x{vb.height}"))
                fields.append(("帧率", f"{va.fps():g}", f"{vb.fps():g}"))
                fields.append(("视频编码", va.codec_name, vb.codec_name))
            aa, ab = a.first_audio(), b.first_audio()
            if aa and ab:
                fields.append(("音频编码", aa.codec_name, ab.codec_name))
                fields.append(("声道", str(aa.channels), str(ab.channels)))
            for name, left, right in fields:
                mark = "  " if left == right else "≠ "
                lines.append(f"{mark}{name:<8} A: {left:<28} B: {right}")
            if a.size and b.size:
                delta = b.size - a.size
                ratio = (b.size / a.size * 100) if a.size else 0
                lines.append("")
                lines.append(f"体积变化: {delta:+d} 字节（{ratio:.1f}%）")
            self.diff_text.insert("1.0", "\n".join(lines))
        self.diff_text.configure(state="disabled")

    # ------------------------------------------------------------------ 导出
    def _export_csv(self) -> None:
        infos = [i for i in (self._info_a, self._info_b) if i]
        if not infos:
            self.toast(self.t("msg.no_input"), kind="warning")
            return
        target = filedialog.asksaveasfilename(
            title=self.t("mediainfo.export_csv"),
            initialfile="mediainfo.csv",
            defaultextension=".csv",
            filetypes=[("CSV 文件", "*.csv"), ("所有文件", "*.*")],
            parent=self.app,
        )
        if not target:
            return
        rows = []
        for info in infos:
            rows.extend(info.to_rows())
        try:
            with open(target, "w", newline="", encoding="utf-8-sig") as fh:
                writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows)
            self.toast(f"已导出：{Path(target).name}", kind="success")
        except OSError as exc:
            self.toast(f"导出失败：{exc}", kind="danger")

    def _export_json(self) -> None:
        info = self._info_a
        if not info:
            self.toast(self.t("msg.no_input"), kind="warning")
            return
        target = filedialog.asksaveasfilename(
            title="导出 JSON",
            initialfile=f"{info.path.stem}_mediainfo.json",
            defaultextension=".json",
            filetypes=[("JSON 文件", "*.json"), ("所有文件", "*.*")],
            parent=self.app,
        )
        if not target:
            return
        try:
            Path(target).write_text(json.dumps(info.raw, ensure_ascii=False, indent=2), encoding="utf-8")
            self.toast(f"已导出：{Path(target).name}", kind="success")
        except OSError as exc:
            self.toast(f"导出失败：{exc}", kind="danger")

    def _copy(self) -> None:
        info = self._info_a
        if not info:
            self.toast(self.t("msg.no_input"), kind="warning")
            return
        W.copy_to_clipboard(self.app, "\n".join(info.summary_lines()))
        self.toast("媒体信息已复制", kind="success")

    def on_show(self) -> None:
        if not self.row_a.get() and self.app.last_media_path:
            self.row_a.set(self.app.last_media_path)
