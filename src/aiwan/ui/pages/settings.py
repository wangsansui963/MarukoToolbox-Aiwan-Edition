"""设置页：外观、语言、输出、任务、编码、其它。"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk

from ...core import paths
from ...core.ffmpeg import get_ffmpeg
from ...core.i18n import LANGUAGES
from .. import widgets as W
from .base import Page

PRIORITIES = ["idle", "below_normal", "normal", "above_normal", "high"]


class SettingsPage(Page):
    """设置页。"""

    title_key = "tab.settings"
    icon = "⚙"

    def build(self) -> None:
        outer = ttk.Frame(self, style="TFrame")
        outer.pack(fill="both", expand=True)

        header = ttk.Frame(outer, style="TFrame")
        header.pack(fill="x", padx=18, pady=(14, 6))
        ttk.Label(header, text=self.t("settings.title"), style="PageTitle.TLabel").pack(side="left")

        self.scroll = W.ScrollFrame(outer, self.theme)
        self.scroll.pack(fill="both", expand=True, padx=(18, 10), pady=(0, 8))
        body = self.scroll.inner

        self._build_appearance(body)
        self._build_output(body)
        self._build_tasks(body)
        self._build_encoding(body)
        self._build_ffmpeg(body)
        self._build_maintenance(body)

        bar = ttk.Frame(outer, style="Toolbar.TFrame", padding=(18, 10))
        bar.pack(fill="x")
        ttk.Button(bar, text=self.t("common.reset"), command=self._reset_all, style="Ghost.TButton").pack(side="left")
        ttk.Button(bar, text="打开数据目录", command=lambda: self.app.open_path(paths.data_dir()), style="Ghost.TButton").pack(
            side="left", padx=(8, 0)
        )
        ttk.Button(bar, text=self.t("common.save"), command=self._save, style="Accent.TButton").pack(side="right")

    # ------------------------------------------------------------------ 外观
    def _build_appearance(self, parent: tk.Misc) -> None:
        card = W.Card(parent, "外观")
        card.pack(fill="x", pady=(0, 12))
        body = card.body

        row = ttk.Frame(body, style="Surface.TFrame")
        row.pack(fill="x", pady=(0, 6))
        ttk.Label(row, text=self.t("settings.theme"), style="Surface.TLabel").pack(side="left", padx=(0, 8))
        self.theme_var = tk.StringVar(value=str(self.cfg.get("theme") or "light"))
        for value, key in (("light", "settings.theme_light"), ("dark", "settings.theme_dark")):
            ttk.Radiobutton(
                row,
                text=self.t(key),
                value=value,
                variable=self.theme_var,
                command=self._apply_appearance,
                style="Surface.TRadiobutton",
            ).pack(side="left", padx=(0, 12))

        row2 = ttk.Frame(body, style="Surface.TFrame")
        row2.pack(fill="x", pady=(0, 6))
        self.language_combo = W.LabeledCombo(
            row2,
            self.t("settings.language"),
            [LANGUAGES[k] for k in LANGUAGES],
            theme=self.theme,
            default=LANGUAGES.get(str(self.cfg.get("language") or "zh_CN"), "简体中文"),
            width=16,
            on_change=lambda _v: self._apply_appearance(),
        )
        self.language_combo.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.scale_combo = W.LabeledCombo(
            row2,
            self.t("settings.ui_scale"),
            ["small", "medium", "large"],
            theme=self.theme,
            default=str(self.cfg.get("ui_scale") or "medium"),
            width=12,
            on_change=lambda _v: self._apply_appearance(),
        )
        self.scale_combo.pack(side="left", fill="x", expand=True)

        self.splash = W.CheckRow(body, self.t("settings.splash"), theme=self.theme, default=bool(self.cfg.get("show_splash")))
        self.splash.pack(fill="x")

    # ------------------------------------------------------------------ 输出
    def _build_output(self, parent: tk.Misc) -> None:
        card = W.Card(parent, self.t("common.output"))
        card.pack(fill="x", pady=(0, 12))
        body = card.body

        self.out_dir = self.file_row(body, self.t("settings.output_dir"), mode="dir", default=str(self.cfg.output_dir()))
        self.out_dir.pack(fill="x", pady=(0, 6))
        self.name_pattern = W.LabeledEntry(
            body,
            self.t("settings.name_pattern"),
            theme=self.theme,
            default=str(self.cfg.get("output_name_pattern") or "{name}_aiwan"),
            width=28,
        )
        self.name_pattern.pack(fill="x", pady=(0, 6))
        ttk.Label(body, text="可用占位符：{name} 源文件名（不含扩展名）、{ext} 源扩展名", style="SurfaceMuted.TLabel", anchor="w").pack(
            fill="x", pady=(0, 6)
        )
        self.overwrite = W.CheckRow(body, "覆盖同名输出文件", theme=self.theme, default=bool(self.cfg.get("overwrite")))
        self.overwrite.pack(fill="x")

    # ------------------------------------------------------------------ 任务
    def _build_tasks(self, parent: tk.Misc) -> None:
        card = W.Card(parent, self.t("tab.tasks"))
        card.pack(fill="x", pady=(0, 12))
        body = card.body

        row = ttk.Frame(body, style="Surface.TFrame")
        row.pack(fill="x", pady=(0, 6))
        self.concurrency = W.LabeledSpin(
            row, self.t("settings.concurrency"), theme=self.theme, default=int(self.cfg.get("concurrency") or 2), frm=1, to=16, increment=1
        )
        self.concurrency.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.priority = W.LabeledCombo(
            row,
            self.t("settings.priority"),
            PRIORITIES,
            theme=self.theme,
            default=str(self.cfg.get("priority") or "normal"),
            width=14,
        )
        self.priority.pack(side="left", fill="x", expand=True)

        self.confirm = W.CheckRow(body, self.t("settings.confirm"), theme=self.theme, default=bool(self.cfg.get("confirm_before_export")))
        self.confirm.pack(fill="x", pady=(0, 4))
        self.fallback = W.CheckRow(
            body,
            self.t("settings.fallback"),
            theme=self.theme,
            default=bool(self.cfg.get("fallback_cpu_retry")),
            hint="硬件编码失败时自动改用 CPU 重试",
        )
        self.fallback.pack(fill="x", pady=(0, 4))
        self.auto_start = W.CheckRow(body, "添加任务后立即开始", theme=self.theme, default=bool(self.cfg.get("auto_start_queue")))
        self.auto_start.pack(fill="x", pady=(0, 4))
        self.sound = W.CheckRow(body, self.t("settings.sound"), theme=self.theme, default=bool(self.cfg.get("finish_sound")))
        self.sound.pack(fill="x", pady=(0, 4))
        self.shutdown = W.CheckRow(
            body,
            self.t("settings.shutdown"),
            theme=self.theme,
            default=bool(self.cfg.get("shutdown_after_done")),
            hint="全部任务完成后 60 秒关机，可取消",
        )
        self.shutdown.pack(fill="x")

    # ------------------------------------------------------------------ 编码
    def _build_encoding(self, parent: tk.Misc) -> None:
        card = W.Card(parent, "编码")
        card.pack(fill="x", pady=(0, 12))
        body = card.body

        self.threads = W.LabeledSpin(
            body, self.t("settings.threads"), theme=self.theme, default=int(self.cfg.get("threads") or 0), frm=0, to=128, increment=1
        )
        self.threads.pack(fill="x", pady=(0, 6))
        self.custom_args = W.LabeledEntry(
            body, self.t("settings.custom_args"), theme=self.theme, default=str(self.cfg.get("custom_codec_args") or ""), width=40
        )
        self.custom_args.pack(fill="x", pady=(0, 6))
        self.keep_temp = W.CheckRow(body, "退出时保留临时文件", theme=self.theme, default=bool(self.cfg.get("keep_temp_on_exit")))
        self.keep_temp.pack(fill="x")

    # ------------------------------------------------------------------ FFmpeg
    def _build_ffmpeg(self, parent: tk.Misc) -> None:
        card = W.Card(parent, self.t("settings.ffmpeg"))
        card.pack(fill="x", pady=(0, 12))
        body = card.body

        ff = get_ffmpeg()
        self.ffmpeg_info = ttk.Label(body, text=ff.describe(), style="Surface.TLabel", anchor="w", justify="left")
        self.ffmpeg_info.pack(fill="x", pady=(0, 4))
        self.ffmpeg_path = ttk.Label(
            body, text=f"ffmpeg: {ff.ffmpeg or '未找到'}", style="SurfaceMuted.TLabel", anchor="w", wraplength=620
        )
        self.ffmpeg_path.pack(fill="x", pady=(0, 4))
        self.ffprobe_path = ttk.Label(
            body, text=f"ffprobe: {ff.ffprobe or '未找到'}", style="SurfaceMuted.TLabel", anchor="w", wraplength=620
        )
        self.ffprobe_path.pack(fill="x", pady=(0, 6))

        row = ttk.Frame(body, style="Surface.TFrame")
        row.pack(fill="x")
        ttk.Button(row, text="重新检测", command=self._refresh_ffmpeg, style="Ghost.TButton").pack(side="left")
        ttk.Button(row, text="指定 FFmpeg…", command=self._pick_ffmpeg, style="Ghost.TButton").pack(side="left", padx=(8, 0))
        self.hw_label = ttk.Label(body, text="", style="SurfaceMuted.TLabel", anchor="w")
        self.hw_label.pack(fill="x", pady=(6, 0))
        self._refresh_hw()

    # ------------------------------------------------------------------ 维护
    def _build_maintenance(self, parent: tk.Misc) -> None:
        card = W.Card(parent, self.t("settings.cleanup"))
        card.pack(fill="x", pady=(0, 12))
        body = card.body

        self.log_days = W.LabeledSpin(
            body, "日志保留天数", theme=self.theme, default=int(self.cfg.get("log_keep_days") or 30), frm=1, to=3650, increment=1
        )
        self.log_days.pack(fill="x", pady=(0, 6))
        self.tray = W.CheckRow(body, self.t("settings.tray"), theme=self.theme, default=bool(self.cfg.get("tray_progress")))
        self.tray.pack(fill="x", pady=(0, 4))
        self.export_record = W.CheckRow(body, "记录导出历史", theme=self.theme, default=bool(self.cfg.get("export_record")))
        self.export_record.pack(fill="x", pady=(0, 6))
        ttk.Button(body, text="清理临时文件", command=self._clean_temp, style="Ghost.TButton").pack(anchor="w")

    # ------------------------------------------------------------------ 交互
    def _apply_appearance(self) -> None:
        language = next((k for k, v in LANGUAGES.items() if v == self.language_combo.get()), "zh_CN")
        self.app.apply_appearance(
            theme=self.theme_var.get(),
            language=language,
            scale=self.scale_combo.get(),
        )

    def _refresh_hw(self) -> None:
        ff = get_ffmpeg()
        accels = ff.hwaccels()
        self.hw_label.configure(text="硬件加速：" + ("、".join(accels) if accels else "未检测到"))

    def _refresh_ffmpeg(self) -> None:
        ff = get_ffmpeg()
        ff.refresh()
        self.ffmpeg_info.configure(text=ff.describe())
        self.ffmpeg_path.configure(text=f"ffmpeg: {ff.ffmpeg or '未找到'}")
        self.ffprobe_path.configure(text=f"ffprobe: {ff.ffprobe or '未找到'}")
        self._refresh_hw()
        self.toast("已重新检测 FFmpeg", kind="success")

    def _pick_ffmpeg(self) -> None:
        from tkinter import filedialog

        chosen = filedialog.askopenfilename(
            title="选择 ffmpeg.exe",
            filetypes=[("可执行文件", "*.exe"), ("所有文件", "*.*")],
            parent=self.app,
        )
        if not chosen:
            return
        import os

        os.environ["FFMPEG_PATH"] = chosen
        probe_path = Path(chosen).with_name("ffprobe.exe")
        if probe_path.exists():
            os.environ["FFPROBE_PATH"] = str(probe_path)
        self._refresh_ffmpeg()

    def _clean_temp(self) -> None:
        temp = paths.temp_dir()
        removed = 0
        try:
            for item in temp.iterdir():
                if item.is_file():
                    item.unlink()
                    removed += 1
        except OSError as exc:
            self.toast(f"清理失败：{exc}", kind="danger")
            return
        self.toast(f"已清理 {removed} 个临时文件", kind="success")

    def _collect(self) -> dict:
        language = next((k for k, v in LANGUAGES.items() if v == self.language_combo.get()), "zh_CN")
        return {
            "theme": self.theme_var.get(),
            "language": language,
            "ui_scale": self.scale_combo.get(),
            "show_splash": self.splash.get(),
            "output_dir": self.out_dir.get(),
            "output_name_pattern": self.name_pattern.get() or "{name}_aiwan",
            "overwrite": self.overwrite.get(),
            "concurrency": self.concurrency.get_int() or 2,
            "priority": self.priority.get() or "normal",
            "confirm_before_export": self.confirm.get(),
            "fallback_cpu_retry": self.fallback.get(),
            "auto_start_queue": self.auto_start.get(),
            "finish_sound": self.sound.get(),
            "shutdown_after_done": self.shutdown.get(),
            "threads": self.threads.get_int(),
            "custom_codec_args": self.custom_args.get(),
            "keep_temp_on_exit": self.keep_temp.get(),
            "log_keep_days": self.log_days.get_int() or 30,
            "tray_progress": self.tray.get(),
            "export_record": self.export_record.get(),
        }

    def _save(self) -> None:
        self.cfg.update(self._collect())
        self.queue.set_concurrency(int(self.cfg.get("concurrency") or 2))
        self.toast("设置已保存", kind="success")

    def _reset_all(self) -> None:
        if not W.ask_confirm(self.app, self.t("common.reset"), "确定恢复全部默认设置？"):
            return
        self.cfg.reset()
        self.toast("已恢复默认设置，重启后完全生效", kind="info")
