"""任务页：队列列表、进度、日志、并发控制。"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk
from typing import Dict, Optional

from ...core.probe import format_duration
from ...core.queue import (
    STATUS_CANCELLED,
    STATUS_DONE,
    STATUS_FAILED,
    STATUS_QUEUED,
    STATUS_RUNNING,
    Job,
)
from .. import widgets as W
from .base import Page

STATUS_TEXT = {
    STATUS_QUEUED: "排队中",
    STATUS_RUNNING: "进行中",
    STATUS_DONE: "已完成",
    STATUS_FAILED: "失败",
    STATUS_CANCELLED: "已取消",
}


class TasksPage(Page):
    """任务队列页。"""

    title_key = "tab.tasks"
    icon = "☰"

    def build(self) -> None:
        self._jobs: Dict[str, Job] = {}
        self._selected: Optional[str] = None

        outer = ttk.Frame(self, style="TFrame")
        outer.pack(fill="both", expand=True)

        header = ttk.Frame(outer, style="TFrame")
        header.pack(fill="x", padx=18, pady=(14, 6))
        ttk.Label(header, text=self.t("tasks.title"), style="PageTitle.TLabel").pack(side="left")
        self.count_label = ttk.Label(header, text="", style="Muted.TLabel")
        self.count_label.pack(side="left", padx=(12, 0))

        right = ttk.Frame(header, style="TFrame")
        right.pack(side="right")
        ttk.Label(right, text=self.t("tasks.concurrency"), style="TLabel").pack(side="left", padx=(0, 6))
        self.concurrency = tk.StringVar(value=str(self.queue.concurrency))
        spin = ttk.Spinbox(right, textvariable=self.concurrency, from_=1, to=16, width=4, command=self._apply_concurrency)
        spin.pack(side="left", padx=(0, 10))
        spin.bind("<FocusOut>", lambda _e: self._apply_concurrency())

        body = ttk.Frame(outer, style="TFrame")
        body.pack(fill="both", expand=True, padx=18, pady=(0, 8))
        body.rowconfigure(0, weight=1)
        body.columnconfigure(0, weight=3)
        body.columnconfigure(1, weight=2)

        # 左侧：任务表
        left = ttk.Frame(body, style="Surface.TFrame")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        columns = ("status", "title", "progress", "elapsed")
        self.tree = ttk.Treeview(left, columns=columns, show="headings", selectmode="browse")
        for col, title, width, anchor in (
            ("status", "状态", 80, "w"),
            ("title", "任务", 320, "w"),
            ("progress", "进度", 90, "w"),
            ("elapsed", "耗时", 90, "w"),
        ):
            self.tree.heading(col, text=title)
            self.tree.column(col, width=width, anchor=anchor)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview, style="Vertical.TScrollbar")
        scroll.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.tag_configure("done", foreground=self.theme.palette.success)
        self.tree.tag_configure("failed", foreground=self.theme.palette.danger)
        self.tree.tag_configure("cancelled", foreground=self.theme.palette.text_faint)
        self.tree.tag_configure("running", foreground=self.theme.palette.accent)

        self._tree_scroll = scroll
        self.empty = W.EmptyState(left, self.theme, self.t("tasks.empty"), sub="在其它页签添加任务后会显示在这里。")

        # 右侧：详情与日志
        right_panel = ttk.Frame(body, style="Surface.TFrame")
        right_panel.grid(row=0, column=1, sticky="nsew")
        ttk.Label(right_panel, text=self.t("tasks.log"), style="SurfaceBold.TLabel").pack(fill="x", padx=12, pady=(12, 6))
        self.detail = ttk.Label(right_panel, text="", style="SurfaceMuted.TLabel", anchor="w", justify="left", wraplength=360)
        self.detail.pack(fill="x", padx=12, pady=(0, 6))

        log_frame = ttk.Frame(right_panel, style="Surface.TFrame")
        log_frame.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.log_text = tk.Text(log_frame, wrap="none", padx=10, pady=8)
        self.log_text.pack(side="left", fill="both", expand=True)
        self.theme.register_plain(self.log_text, kind="text")
        log_scroll = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview, style="Vertical.TScrollbar")
        log_scroll.pack(side="right", fill="y")
        self.log_text.configure(yscrollcommand=log_scroll.set, state="disabled")

        # 底部操作
        bar = ttk.Frame(outer, style="Toolbar.TFrame", padding=(18, 10))
        bar.pack(fill="x")
        ttk.Button(bar, text=self.t("tasks.start_all"), command=self._start, style="Accent.TButton").pack(side="left")
        ttk.Button(bar, text=self.t("tasks.stop_all"), command=self._stop, style="Ghost.TButton").pack(side="left", padx=(8, 0))
        ttk.Button(bar, text="取消选中", command=self._cancel_selected, style="Ghost.TButton").pack(side="left", padx=(8, 0))
        ttk.Button(bar, text="移除选中", command=self._remove_selected, style="Ghost.TButton").pack(side="left", padx=(8, 0))
        ttk.Button(bar, text=self.t("tasks.clear_done"), command=self._clear_finished, style="Ghost.TButton").pack(side="left", padx=(8, 0))
        ttk.Button(bar, text="打开输出目录", command=self._open_output, style="Ghost.TButton").pack(side="left", padx=(8, 0))
        ttk.Button(bar, text="复制命令", command=self._copy_command, style="Ghost.TButton").pack(side="right")

        self._refresh_empty()

    # ------------------------------------------------------------------ 刷新
    def _refresh_empty(self) -> None:
        if self.tree.get_children():
            self.empty.pack_forget()
            if not self.tree.winfo_ismapped():
                self.tree.pack(side="left", fill="both", expand=True)
                self._tree_scroll.pack(side="right", fill="y")
        else:
            self.tree.pack_forget()
            self._tree_scroll.pack_forget()
            self.empty.pack(fill="both", expand=True)

    def update_job(self, job: Job) -> None:
        """队列回调入口（已在 UI 线程）。"""
        self._jobs[job.id] = job
        values = (
            STATUS_TEXT.get(job.status, job.status),
            job.title,
            f"{job.progress:.0f}%",
            format_duration(job.elapsed) if job.elapsed else "-",
        )
        tag = {
            STATUS_DONE: "done",
            STATUS_FAILED: "failed",
            STATUS_CANCELLED: "cancelled",
            STATUS_RUNNING: "running",
        }.get(job.status, "")
        if self.tree.exists(job.id):
            self.tree.item(job.id, values=values, tags=(tag,) if tag else ())
        else:
            self.tree.insert("", "end", iid=job.id, values=values, tags=(tag,) if tag else ())
        self._refresh_empty()
        self._update_counts()
        if self._selected == job.id:
            self._show_detail(job)

    def _update_counts(self) -> None:
        jobs = list(self._jobs.values())
        active = sum(1 for j in jobs if j.is_active)
        done = sum(1 for j in jobs if j.status == STATUS_DONE)
        failed = sum(1 for j in jobs if j.status == STATUS_FAILED)
        self.count_label.configure(text=f"共 {len(jobs)} 个 · 进行中 {active} · 完成 {done} · 失败 {failed}")

    def sync_all(self) -> None:
        """整体重建（清空队列后调用）。"""
        for item in self.tree.get_children():
            self.tree.delete(item)
        self._jobs.clear()
        for job in self.queue.jobs:
            self.update_job(job)
        self._refresh_empty()
        self._update_counts()

    # ------------------------------------------------------------------ 详情
    def _on_select(self, _event=None) -> None:
        selection = self.tree.selection()
        self._selected = selection[0] if selection else None
        job = self._jobs.get(self._selected) if self._selected else None
        if job:
            self._show_detail(job)

    def _show_detail(self, job: Job) -> None:
        lines = [
            f"任务: {job.title}",
            f"状态: {STATUS_TEXT.get(job.status, job.status)}",
            f"进度: {job.progress:.1f}%",
        ]
        if job.source:
            lines.append(f"输入: {job.source}")
        lines.append(f"输出: {job.output}")
        if job.used_fallback:
            lines.append("已使用 CPU 回退")
        if job.error:
            lines.append(f"错误: {job.error}")
        self.detail.configure(text="\n".join(lines))

        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.insert("1.0", job.log[-20000:] if job.log else "（暂无日志）")
        self.log_text.configure(state="disabled")
        self.log_text.see("end")

    # ------------------------------------------------------------------ 动作
    def _apply_concurrency(self) -> None:
        try:
            value = max(1, min(16, int(self.concurrency.get())))
        except (TypeError, ValueError):
            value = 1
        self.concurrency.set(str(value))
        self.queue.set_concurrency(value)
        self.cfg.set("concurrency", value)

    def _start(self) -> None:
        if not self.queue.jobs:
            self.toast(self.t("tasks.empty"), kind="warning")
            return
        self.app.start_queue()

    def _stop(self) -> None:
        if not W.ask_confirm(self.app, self.t("common.stop"), self.t("msg.stop_confirm")):
            return
        self.app.stop_queue()

    def _cancel_selected(self) -> None:
        job = self._jobs.get(self._selected) if self._selected else None
        if not job:
            return
        job.cancel()
        self.toast("已请求取消", kind="info")

    def _remove_selected(self) -> None:
        if not self._selected:
            return
        job = self._jobs.get(self._selected)
        if job and job.is_active:
            job.cancel()
        self.queue.remove(self._selected)
        if self.tree.exists(self._selected):
            self.tree.delete(self._selected)
        self._jobs.pop(self._selected, None)
        self._selected = None
        self.detail.configure(text="")
        self._refresh_empty()
        self._update_counts()

    def _clear_finished(self) -> None:
        removed = self.queue.clear_finished()
        for job_id in list(self._jobs):
            job = self._jobs[job_id]
            if not job.is_active:
                if self.tree.exists(job_id):
                    self.tree.delete(job_id)
                self._jobs.pop(job_id, None)
        self._refresh_empty()
        self._update_counts()
        self.toast(f"已清理 {removed} 个任务", kind="info")

    def _open_output(self) -> None:
        job = self._jobs.get(self._selected) if self._selected else None
        target = job.output.parent if job else self.cfg.output_dir()
        self.app.open_path(target)

    def _copy_command(self) -> None:
        job = self._jobs.get(self._selected) if self._selected else None
        if not job:
            return
        W.copy_to_clipboard(self.app, self.command_preview(job.steps))
        self.toast("命令已复制", kind="success")

    def on_show(self) -> None:
        self.sync_all()
