"""页签基类：统一提供任务提交、输出路径、媒体探测、导出前确认等能力。"""

from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk
from typing import Callable, List, Optional, Sequence, Tuple

from ...core import builder
from ...core.builder import AudioParams, VideoParams
from ...core.config import Config
from ...core.i18n import Translator
from ...core.probe import MediaInfo, ProbeError, format_duration, probe
from ...core.queue import Job, TaskQueue
from ...core.runner import format_command
from ...version import APP_NAME
from .. import widgets as W
from ..theme import Theme

# 需要 CPU 回退的硬件编码器前缀
_HW_SUFFIXES = ("_nvenc", "_amf", "_qsv", "_videotoolbox")
# 各硬件编码器对应的 CPU 回退编码器
_CPU_FALLBACK = {
    "h264": "libx264",
    "hevc": "libx265",
    "av1": "libaom-av1",
    "vp9": "libvpx-vp9",
}


def cpu_fallback_encoder(encoder: str) -> Optional[str]:
    """硬件编码器不可用时回退到的 CPU 编码器。"""
    if not encoder.endswith(_HW_SUFFIXES):
        return None
    family = encoder.split("_", 1)[0]
    return _CPU_FALLBACK.get(family)


class Page(ttk.Frame):
    """所有功能页签的基类。"""

    #: 页签标题（i18n 键）
    title_key = "tab.video"
    #: 侧边栏图标字符
    icon = "▶"

    def __init__(self, app, master: tk.Misc) -> None:
        super().__init__(master, style="TFrame")
        self.app = app
        self.theme: Theme = app.theme
        self.cfg: Config = app.cfg
        self.t: Translator = app.translator
        self.queue: TaskQueue = app.queue
        self._info_cache: dict = {}
        self._info_token = 0
        self.build()

    # ------------------------------------------------------------------ 需子类实现
    def build(self) -> None:
        """构建界面。子类必须覆盖。"""

    def on_show(self) -> None:
        """页签被切换到时调用。"""

    def on_theme_changed(self) -> None:
        """主题切换后刷新。"""

    # ------------------------------------------------------------------ 便捷
    def toast(self, message: str, *, kind: str = "info") -> None:
        self.app.toast(message, kind=kind)

    def status(self, message: str) -> None:
        self.app.set_status(message)

    def scroll_body(self, parent: Optional[tk.Misc] = None) -> W.ScrollFrame:
        """创建一个可滚动的内容区。"""
        frame = W.ScrollFrame(parent or self, self.theme)
        return frame

    # ------------------------------------------------------------------ 输出路径
    def output_dir(self) -> Path:
        return self.cfg.output_dir()

    def make_output(
        self,
        source: Path,
        *,
        suffix: str = "",
        ext: str = "",
        pattern: Optional[str] = None,
        out_dir: Optional[Path] = None,
    ) -> Path:
        """按命名规则生成不冲突的输出路径。"""
        target = builder.make_output_path(
            source,
            out_dir or self.output_dir(),
            pattern or str(self.cfg.get("output_name_pattern") or "{name}"),
            suffix,
            ext,
        )
        if not self.cfg.get("overwrite"):
            target = builder.unique_path(target)
        return target

    # ------------------------------------------------------------------ 探测
    def probe(self, path: Path, *, on_done: Optional[Callable[[Optional[MediaInfo]], None]] = None) -> None:
        """后台探测媒体信息，完成后在 UI 线程回调。"""

        def worker() -> None:
            try:
                info = probe(path)
                result: Optional[MediaInfo] = info
                error = ""
            except (ProbeError, OSError) as exc:
                result = None
                error = str(exc)

            def finish() -> None:
                if on_done:
                    on_done(result)
                if error:
                    self.status(error)

            try:
                self.after(0, finish)
            except tk.TclError:
                pass

        threading.Thread(target=worker, daemon=True).start()

    def probe_sync(self, path: Path) -> Optional[MediaInfo]:
        """同步探测（用于生成任务时长）。"""
        try:
            return probe(path)
        except (ProbeError, OSError):
            return None

    def duration_of(self, path: Path) -> float:
        info = self.probe_sync(path)
        return info.duration if info else 0.0

    # ------------------------------------------------------------------ 任务
    def make_job(
        self,
        title: str,
        steps: List[List[str]],
        output: Path,
        *,
        source: Optional[Path] = None,
        duration: float = 0.0,
        kind: str = "",
        fallback_steps: Optional[List[List[str]]] = None,
        fallback_title: str = "",
    ) -> Job:
        return Job(
            title=title,
            steps=steps,
            output=output,
            source=source,
            duration=duration,
            kind=kind,
            fallback_steps=fallback_steps,
            fallback_title=fallback_title,
            priority=str(self.cfg.get("priority") or "normal"),
        )

    def video_job(
        self,
        title: str,
        source: Path,
        output: Path,
        params: VideoParams,
        *,
        info: Optional[MediaInfo] = None,
        kind: str = "video",
    ) -> Job:
        """生成视频压制任务，硬件编码器失败时自动回退 CPU。"""
        info = info or self.probe_sync(source)
        duration = info.duration if info else 0.0
        params.threads = int(self.cfg.get("threads") or 0)
        params.priority = str(self.cfg.get("priority") or "normal")
        params.overwrite = bool(self.cfg.get("overwrite"))
        extra = str(self.cfg.get("custom_codec_args") or "").strip()
        if extra and not params.extra_args:
            params.extra_args = extra

        steps = params.build(source, output, info)

        fallback_steps = None
        fallback_title = ""
        if self.cfg.get("fallback_cpu_retry"):
            cpu = cpu_fallback_encoder(params.encoder)
            if cpu:
                fallback = VideoParams(**{k: v for k, v in vars(params).items() if k != "audio"})
                fallback.audio = AudioParams(**vars(params.audio))
                fallback.encoder = cpu
                fallback.rate_mode = "crf" if params.rate_mode == "crf" else params.rate_mode
                fallback_steps = fallback.build(source, output, info)
                fallback_title = f"{title}（回退 {cpu}）"

        return self.make_job(
            title,
            steps,
            output,
            source=source,
            duration=duration,
            kind=kind,
            fallback_steps=fallback_steps,
            fallback_title=fallback_title,
        )

    def submit(self, jobs: Sequence[Job], *, confirm: Optional[bool] = None, switch: bool = True) -> bool:
        """提交任务到队列；confirm 为 None 时遵循配置。"""
        jobs = [j for j in jobs if j is not None]
        if not jobs:
            self.toast(self.t("msg.no_input"), kind="warning")
            return False

        need_confirm = self.cfg.get("confirm_before_export") if confirm is None else confirm
        if need_confirm:
            if not self.confirm_jobs(jobs):
                return False

        self.queue.add_many(list(jobs))
        self.app.on_jobs_added(len(jobs), switch=switch)
        return True

    def confirm_jobs(self, jobs: Sequence[Job]) -> bool:
        """导出前确认：列出任务、输出与命令。"""
        lines: List[str] = []
        for index, job in enumerate(jobs[:12], start=1):
            lines.append(f"{index}. {job.title}")
            if job.source:
                lines.append(f"   输入: {job.source.name}")
            lines.append(f"   输出: {job.output}")
            if job.fallback_steps:
                lines.append(f"   回退: {job.fallback_title}")
        if len(jobs) > 12:
            lines.append(f"… 另有 {len(jobs) - 12} 个任务")
        detail = "\n".join(lines)
        return W.ask_confirm(self.app, self.t("msg.confirm_export"), f"共 {len(jobs)} 个任务即将加入队列。", detail=detail)

    def confirm_params(self, params: VideoParams) -> bool:
        """视频页导出前确认参数摘要。"""
        rows = builder.describe(params)
        detail = "\n".join(f"{k}: {v}" for k, v in rows)
        return W.ask_confirm(self.app, self.t("msg.confirm_export"), self.t("msg.export_summary"), detail=detail)

    # ------------------------------------------------------------------ 校验
    def require_input(self, path: Optional[Path], label: str = "输入文件") -> Optional[Path]:
        if path is None or not str(path).strip():
            self.toast(f"请先选择{label}", kind="warning")
            return None
        p = Path(path)
        if not p.exists():
            self.toast(f"{label}不存在：{p.name}", kind="danger")
            return None
        return p

    def require_files(self, paths: Sequence[Path], minimum: int = 1, label: str = "文件") -> Optional[List[Path]]:
        items = [Path(p) for p in paths if str(p).strip()]
        if len(items) < minimum:
            self.toast(f"至少需要 {minimum} 个{label}", kind="warning")
            return None
        missing = [p.name for p in items if not p.exists()]
        if missing:
            self.toast(f"文件不存在：{missing[0]}", kind="danger")
            return None
        return items

    # ------------------------------------------------------------------ 命令预览
    def command_preview(self, steps: Sequence[Sequence[str]]) -> str:
        return "\n".join(format_command(list(step)) for step in steps)

    def show_commands(self, steps: Sequence[Sequence[str]], title: str = "命令预览") -> None:
        """弹出命令预览窗口。"""
        win = tk.Toplevel(self.app)
        win.title(f"{APP_NAME} - {title}")
        win.geometry("900x420")
        win.transient(self.app)
        p = self.theme.palette
        win.configure(bg=p.bg)

        frame = ttk.Frame(win, style="TFrame", padding=12)
        frame.pack(fill="both", expand=True)

        text = tk.Text(frame, wrap="word", padx=10, pady=8)
        text.pack(side="left", fill="both", expand=True)
        self.theme.configure_plain(text, kind="text")
        text.insert("1.0", self.command_preview(steps))
        text.configure(state="disabled")

        scroll = ttk.Scrollbar(frame, orient="vertical", command=text.yview, style="Vertical.TScrollbar")
        scroll.pack(side="right", fill="y")
        text.configure(yscrollcommand=scroll.set)

        bar = ttk.Frame(win, style="TFrame", padding=(12, 0, 12, 12))
        bar.pack(fill="x")
        ttk.Button(bar, text=self.t("common.copy"), command=lambda: W.copy_to_clipboard(win, self.command_preview(steps))).pack(
            side="left"
        )
        ttk.Button(bar, text=self.t("common.close"), command=win.destroy).pack(side="right")

    # ------------------------------------------------------------------ 通用行
    def file_row(self, parent: tk.Misc, label: str, **kwargs) -> W.FileRow:
        return W.FileRow(parent, label, theme=self.theme, **kwargs)

    def info_line(self, parent: tk.Misc, text: str = "") -> W.BadgeBar:
        bar = W.BadgeBar(parent, self.theme)
        bar.pack(fill="x", pady=(4, 0))
        return bar

    def media_summary(self, info: Optional[MediaInfo]) -> str:
        if not info:
            return ""
        parts = [info.path.name]
        if info.duration:
            parts.append(format_duration(info.duration))
        video = info.first_video()
        if video:
            parts.append(f"{video.width}x{video.height}")
            if video.fps():
                parts.append(f"{video.fps():g}fps")
        audio = info.first_audio()
        if audio:
            parts.append(f"{audio.codec_name} {audio.channels}ch")
        return " · ".join(parts)


__all__ = ["Page", "cpu_fallback_encoder", "AudioParams", "VideoParams"]
