"""主窗口：侧边栏导航、页签容器、状态栏、任务队列回调、启动检查。"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk
from typing import Dict, List, Optional

from ..core import paths
from ..core.config import Config
from ..core.ffmpeg import get_ffmpeg
from ..core.i18n import Translator
from ..core.queue import STATUS_DONE, STATUS_FAILED, Job, TaskQueue
from ..version import APP_NAME, APP_NAME_EN, VERSION
from . import widgets as W
from .pages import (
    audio as audio_page,
    avs as avs_page,
    common as common_page,
    extract as extract_page,
    help as help_page,
    mediainfo as mediainfo_page,
    mux as mux_page,
    settings as settings_page,
    subtitle as subtitle_page,
    tasks as tasks_page,
    video as video_page,
)
from .theme import Theme

# 侧边栏顺序
PAGE_CLASSES = [
    video_page.VideoPage,
    audio_page.AudioPage,
    common_page.CommonPage,
    mux_page.MuxPage,
    extract_page.ExtractPage,
    subtitle_page.SubtitlePage,
    avs_page.AvsPage,
    mediainfo_page.MediaInfoPage,
    tasks_page.TasksPage,
    settings_page.SettingsPage,
    help_page.HelpPage,
]


class App(tk.Tk):
    """应用主窗口。"""

    def __init__(self) -> None:
        super().__init__()
        self.cfg = Config()
        self.translator = Translator(str(self.cfg.get("language") or "zh_CN"))
        self.theme = Theme(self, str(self.cfg.get("theme") or "light"), str(self.cfg.get("ui_scale") or "medium"))
        self.queue = TaskQueue(int(self.cfg.get("concurrency") or 2))
        self.last_media_path: Optional[Path] = None

        self._pages: Dict[str, tk.Widget] = {}
        self._nav_buttons: Dict[str, ttk.Button] = {}
        self._current = ""
        self._pending_updates: Dict[str, Job] = {}
        self._update_scheduled = False
        self._shutdown_job: Optional[str] = None

        self.title(f"{APP_NAME} v{VERSION}")
        self._restore_geometry()
        self._set_icon()
        self.theme.apply()

        self._build_layout()
        self._build_pages()
        self._bind_queue()
        self._bind_shortcuts()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        self.show_page("video")
        self.after(120, self._startup_checks)

    # ------------------------------------------------------------------ 布局
    def _build_layout(self) -> None:
        p = self.theme.palette
        self.configure(bg=p.bg)

        root = ttk.Frame(self, style="TFrame")
        root.pack(fill="both", expand=True)
        root.rowconfigure(0, weight=1)
        root.columnconfigure(1, weight=1)

        # 侧边栏
        sidebar = ttk.Frame(root, style="Sidebar.TFrame", width=190)
        sidebar.grid(row=0, column=0, sticky="nsw")
        sidebar.grid_propagate(False)

        brand = ttk.Frame(sidebar, style="Sidebar.TFrame")
        brand.pack(fill="x", padx=16, pady=(18, 4))
        ttk.Label(brand, text="小丸工具箱", style="Sidebar.TLabel", font=self.theme.font("title")).pack(anchor="w")
        ttk.Label(brand, text="爱丸版 · ai 重构", style="Sidebar.TLabel", foreground=p.text_muted, font=self.theme.font("small")).pack(
            anchor="w", pady=(2, 0)
        )

        ttk.Separator(sidebar, orient="horizontal", style="Thin.TSeparator").pack(fill="x", padx=12, pady=(12, 10))

        self.nav_frame = ttk.Frame(sidebar, style="Sidebar.TFrame")
        self.nav_frame.pack(fill="both", expand=True, padx=8)

        footer = ttk.Frame(sidebar, style="Sidebar.TFrame")
        footer.pack(fill="x", padx=16, pady=(8, 16))
        self.ffmpeg_badge = ttk.Label(footer, text="FFmpeg 检测中…", style="Sidebar.TLabel", foreground=p.text_muted, font=self.theme.font("tiny"))
        self.ffmpeg_badge.pack(anchor="w")

        # 内容区
        self.content = ttk.Frame(root, style="TFrame")
        self.content.grid(row=0, column=1, sticky="nsew")
        self.content.rowconfigure(0, weight=1)
        self.content.columnconfigure(0, weight=1)

        # 状态栏
        status = ttk.Frame(root, style="Toolbar.TFrame", padding=(14, 6))
        status.grid(row=1, column=0, columnspan=2, sticky="ew")
        self.status_label = ttk.Label(status, text=self.translator("common.ready"), style="Alt.TLabel")
        self.status_label.pack(side="left")
        self.queue_label = ttk.Label(status, text="", style="Muted.TLabel")
        self.queue_label.pack(side="right")

    def _build_pages(self) -> None:
        for cls in PAGE_CLASSES:
            key = cls.__name__.replace("Page", "").lower()
            try:
                page = cls(self, self.content)
            except Exception as exc:  # 单页失败不影响整体启动
                print(f"[warn] 页面 {cls.__name__} 构建失败: {exc}", file=sys.stderr)
                continue
            self._pages[key] = page
            page.grid(row=0, column=0, sticky="nsew")
            page.grid_remove()

            button = ttk.Button(
                self.nav_frame,
                text=f"  {cls.icon}  {self.translator(cls.title_key)}",
                style="Nav.TButton",
                command=lambda k=key: self.show_page(k),
            )
            button.pack(fill="x", pady=1)
            self._nav_buttons[key] = button

    # ------------------------------------------------------------------ 导航
    def show_page(self, key: str) -> None:
        if key not in self._pages:
            return
        if self._current and self._current in self._pages:
            self._pages[self._current].grid_remove()
        page = self._pages[key]
        page.grid()
        self._current = key
        for name, button in self._nav_buttons.items():
            button.configure(style="NavActive.TButton" if name == key else "Nav.TButton")
        try:
            page.on_show()
        except Exception as exc:
            print(f"[warn] on_show({key}) 失败: {exc}", file=sys.stderr)

    # ------------------------------------------------------------------ 队列
    def _bind_queue(self) -> None:
        self.queue.set_callbacks(
            on_update=self._on_job_update,
            on_finished=self._on_job_finished,
            on_all_done=self._on_all_done,
        )

    def _on_job_update(self, job: Job) -> None:
        """工作线程回调：合并后投递到 UI 线程。"""
        self._pending_updates[job.id] = job
        if not self._update_scheduled:
            self._update_scheduled = True
            try:
                self.after(60, self._flush_updates)
            except tk.TclError:
                self._update_scheduled = False

    def _flush_updates(self) -> None:
        self._update_scheduled = False
        pending = list(self._pending_updates.values())
        self._pending_updates.clear()
        page = self._pages.get("tasks")
        if page:
            for job in pending:
                try:
                    page.update_job(job)
                except tk.TclError:
                    break
        self._update_queue_label()

    def _on_job_finished(self, job: Job) -> None:
        if job.status == STATUS_DONE:
            self.toast(f"完成：{job.title}", kind="success")
        elif job.status == STATUS_FAILED:
            self.toast(f"失败：{job.title}", kind="danger")

    def _on_all_done(self) -> None:
        try:
            self.after(0, self._handle_all_done)
        except tk.TclError:
            pass

    def _handle_all_done(self) -> None:
        jobs = self.queue.jobs
        done = sum(1 for j in jobs if j.status == STATUS_DONE)
        failed = sum(1 for j in jobs if j.status == STATUS_FAILED)
        self.set_status(f"全部任务结束：成功 {done} 个，失败 {failed} 个")
        if self.cfg.get("finish_sound"):
            self._play_sound()
        if self.cfg.get("shutdown_after_done") and not failed:
            self._schedule_shutdown()

    def _update_queue_label(self) -> None:
        jobs = self.queue.jobs
        active = sum(1 for j in jobs if j.is_active)
        if active:
            self.queue_label.configure(text=f"队列 {active} 个进行中 / 共 {len(jobs)} 个")
        else:
            self.queue_label.configure(text=f"队列 {len(jobs)} 个" if jobs else "")

    def on_jobs_added(self, count: int, *, switch: bool = True) -> None:
        self.toast(f"已加入 {count} 个任务", kind="success")
        self._update_queue_label()
        if switch:
            self.show_page("tasks")
        if self.cfg.get("auto_start_queue"):
            self.start_queue()

    def start_queue(self) -> None:
        self.queue.start()
        self.set_status(self.translator("common.running"))
        self._update_queue_label()

    def stop_queue(self) -> None:
        self.queue.cancel_all()
        self.queue.stop()
        self.set_status(self.translator("common.cancelled"))

    # ------------------------------------------------------------------ 外观
    def apply_appearance(self, *, theme: str, language: str, scale: str) -> None:
        changed = False
        if theme != self.theme.mode:
            self.theme.set_mode(theme)
            self.cfg.set("theme", theme)
            changed = True
        if scale != self.theme.scale_name:
            self.theme.set_scale(scale)
            self.cfg.set("ui_scale", scale)
            changed = True
        if language != self.translator.language:
            self.translator.set_language(language)
            self.cfg.set("language", language)
            self.toast("语言已切换，部分文字需重启后完全生效", kind="info")
        if changed:
            p = self.theme.palette
            self.configure(bg=p.bg)
            self.ffmpeg_badge.configure(foreground=p.text_muted)
            for page in self._pages.values():
                try:
                    page.on_theme_changed()
                except Exception:
                    pass
            self.toast("外观已更新", kind="success")

    # ------------------------------------------------------------------ 工具
    def toast(self, message: str, *, kind: str = "info") -> None:
        W.show_toast(self, self.theme, message, kind=kind)

    def set_status(self, message: str) -> None:
        try:
            self.status_label.configure(text=message)
        except tk.TclError:
            pass

    def open_path(self, path: Path | str) -> None:
        target = str(path)
        try:
            if sys.platform.startswith("win"):
                os.startfile(target)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", target])
            else:
                subprocess.Popen(["xdg-open", target])
        except Exception as exc:
            self.toast(f"无法打开：{exc}", kind="warning")

    def _play_sound(self) -> None:
        if sys.platform.startswith("win"):
            try:
                import winsound

                winsound.MessageBeep(winsound.MB_OK)
            except Exception:
                pass

    def _schedule_shutdown(self) -> None:
        if not W.ask_confirm(self, "关机确认", "全部任务已完成，60 秒后关机。是否取消？"):
            try:
                subprocess.Popen(["shutdown", "/s", "/t", "60", "/c", f"{APP_NAME} 任务完成"])
                self.set_status("已安排 60 秒后关机")
            except OSError as exc:
                self.toast(f"无法安排关机：{exc}", kind="warning")
        else:
            try:
                subprocess.Popen(["shutdown", "/a"])
            except OSError:
                pass

    # ------------------------------------------------------------------ 启动
    def _restore_geometry(self) -> None:
        geometry = str(self.cfg.get("window_geometry") or "")
        if geometry:
            try:
                self.geometry(geometry)
                return
            except tk.TclError:
                pass
        self.geometry("1180x760")
        self.minsize(980, 620)
        self._center()

    def _center(self) -> None:
        self.update_idletasks()
        width, height = 1180, 760
        x = max(0, (self.winfo_screenwidth() - width) // 2)
        y = max(0, (self.winfo_screenheight() - height) // 2 - 20)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _set_icon(self) -> None:
        icon = paths.resource_path("assets", "icon.ico")
        if icon.exists():
            try:
                self.iconbitmap(str(icon))
            except tk.TclError:
                pass

    def _startup_checks(self) -> None:
        ff = get_ffmpeg()
        if not ff.available():
            self.ffmpeg_badge.configure(text="FFmpeg 未找到", foreground=self.theme.palette.danger)
            W.show_error(
                self,
                self.translator("msg.ffmpeg_missing"),
                "未找到 ffmpeg / ffprobe。\n\n请确认安装目录下的 bin 文件夹完整，"
                "或在“设置 → FFmpeg”中手动指定可执行文件。",
            )
            return
        if not ff.is_new_enough():
            self.ffmpeg_badge.configure(text=f"FFmpeg {ff.version()[0]}.{ff.version()[1]}（偏旧）", foreground=self.theme.palette.warning)
        else:
            ver = ff.version()
            self.ffmpeg_badge.configure(text=f"FFmpeg {ver[0]}.{ver[1]}.{ver[2]}", foreground=self.theme.palette.text_muted)
        self.set_status(ff.describe())

        if not self.cfg.get("first_run_done"):
            self.cfg.set("first_run_done", True)
            self.toast(f"欢迎使用 {APP_NAME}", kind="info")

    # ------------------------------------------------------------------ 快捷键
    def _bind_shortcuts(self) -> None:
        self.bind("<Control-q>", lambda _e: self.on_close())
        self.bind("<Control-1>", lambda _e: self.show_page("video"))
        self.bind("<Control-2>", lambda _e: self.show_page("audio"))
        self.bind("<Control-3>", lambda _e: self.show_page("common"))
        self.bind("<Control-4>", lambda _e: self.show_page("mux"))
        self.bind("<Control-5>", lambda _e: self.show_page("extract"))
        self.bind("<Control-6>", lambda _e: self.show_page("subtitle"))
        self.bind("<Control-7>", lambda _e: self.show_page("avs"))
        self.bind("<Control-8>", lambda _e: self.show_page("mediainfo"))
        self.bind("<Control-9>", lambda _e: self.show_page("tasks"))
        self.bind("<Control-comma>", lambda _e: self.show_page("settings"))

    # ------------------------------------------------------------------ 关闭
    def on_close(self) -> None:
        active = self.queue.active_count()
        if active and not W.ask_confirm(self, "退出", self.translator("msg.running_warning")):
            return
        try:
            self.cfg.set("window_geometry", self.geometry())
        except tk.TclError:
            pass
        self.queue.cancel_all()
        self.queue.stop()
        if not self.cfg.get("keep_temp_on_exit"):
            self._clean_temp()
        self.destroy()

    def _clean_temp(self) -> None:
        try:
            temp = paths.temp_dir()
            for item in temp.iterdir():
                if item.is_file():
                    item.unlink()
        except OSError:
            pass


def run() -> int:
    """启动应用。"""
    app = App()
    app.mainloop()
    return 0


__all__ = ["App", "run", "APP_NAME_EN"]
