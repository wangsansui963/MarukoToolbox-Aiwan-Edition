"""进程运行器：执行 FFmpeg 命令、解析进度、支持取消与优先级。"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Optional

_IS_WIN = sys.platform.startswith("win")
_NO_WINDOW = 0x08000000 if _IS_WIN else 0

# Windows 进程优先级
_PRIORITY_FLAGS = {
    "idle": 0x00000040,
    "below_normal": 0x00004000,
    "normal": 0x00000020,
    "above_normal": 0x00008000,
    "high": 0x00000080,
}

ProgressCallback = Callable[[float, str], None]
LogCallback = Callable[[str], None]

_TIME_RE = re.compile(r"out_time_(?:us|ms)=(\d+)")
_SPEED_RE = re.compile(r"speed=\s*([0-9.]+)")


@dataclass
class RunResult:
    """一次运行的结果。"""

    returncode: int
    log: str = ""
    cancelled: bool = False
    elapsed: float = 0.0
    output_path: Optional[Path] = None

    @property
    def ok(self) -> bool:
        return self.returncode == 0 and not self.cancelled


@dataclass
class RunOptions:
    """运行选项。"""

    total_duration: float = 0.0
    on_progress: Optional[ProgressCallback] = None
    on_log: Optional[LogCallback] = None
    cancel: Optional[threading.Event] = None
    priority: str = "normal"
    timeout: Optional[float] = None
    env: dict = field(default_factory=dict)


def build_progress_args() -> List[str]:
    """让 FFmpeg 把进度写到 stdout 的参数。"""
    return ["-progress", "pipe:1", "-nostats"]


def _apply_priority(priority: str) -> int:
    if not _IS_WIN:
        return 0
    return _NO_WINDOW | _PRIORITY_FLAGS.get(priority, _PRIORITY_FLAGS["normal"])


def run_command(cmd: List[str], options: Optional[RunOptions] = None) -> RunResult:
    """运行一条命令，实时回调进度与日志。"""
    opts = options or RunOptions()
    log_parts: List[str] = []
    started = time.time()
    cancelled = False

    env = dict(os.environ)
    env.update(opts.env or {})

    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.DEVNULL,
            creationflags=_apply_priority(opts.priority),
            env=env,
        )
    except OSError as exc:
        return RunResult(returncode=-1, log=f"无法启动进程: {exc}", elapsed=time.time() - started)

    def _pump_stderr() -> None:
        assert proc.stderr is not None
        for raw in iter(proc.stderr.readline, b""):
            line = raw.decode("utf-8", "replace").rstrip()
            if not line:
                continue
            log_parts.append(line)
            if opts.on_log:
                opts.on_log(line)

    stderr_thread = threading.Thread(target=_pump_stderr, daemon=True)
    stderr_thread.start()

    total = opts.total_duration or 0.0
    last_percent = -1.0
    try:
        assert proc.stdout is not None
        for raw in iter(proc.stdout.readline, b""):
            line = raw.decode("utf-8", "replace").strip()
            if not line:
                continue
            log_parts.append(line)
            if opts.on_log:
                opts.on_log(line)

            if "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            if key.startswith("out_time"):
                m = _TIME_RE.match(line)
                if m and total > 0:
                    micros = int(m.group(1))
                    # out_time_us 与 out_time_ms 在不同版本里混用，统一按微秒处理
                    if key.endswith("_ms"):
                        micros = micros * 1000
                    percent = min(100.0, micros / 1_000_000 / total * 100)
                    if percent - last_percent >= 0.2:
                        last_percent = percent
                        if opts.on_progress:
                            opts.on_progress(percent, "")
            elif key == "speed":
                if opts.on_progress:
                    opts.on_progress(max(last_percent, 0.0), value.strip())
            elif key == "progress" and value.strip() == "end":
                if opts.on_progress:
                    opts.on_progress(100.0, "")

            if opts.cancel is not None and opts.cancel.is_set():
                cancelled = True
                _terminate(proc)
                break
    except (OSError, ValueError):
        pass

    try:
        proc.wait(timeout=opts.timeout)
    except subprocess.TimeoutExpired:
        _terminate(proc)
        log_parts.append("进程超时，已终止")
        cancelled = True

    stderr_thread.join(timeout=3)
    if opts.cancel is not None and opts.cancel.is_set():
        cancelled = True

    return RunResult(
        returncode=proc.returncode if proc.returncode is not None else -1,
        log="\n".join(log_parts),
        cancelled=cancelled,
        elapsed=time.time() - started,
    )


def _terminate(proc: subprocess.Popen) -> None:
    """先温和终止，超时后强杀。"""
    try:
        proc.terminate()
    except OSError:
        return
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        try:
            proc.kill()
        except OSError:
            pass


def quote_arg(arg: str) -> str:
    """把参数转成可复制的命令行片段（仅用于展示与日志）。"""
    if not arg:
        return '""'
    if re.search(r'[\s"&<>|^]', arg):
        return '"' + arg.replace('"', '\\"') + '"'
    return arg


def format_command(cmd: List[str]) -> str:
    """把命令列表拼成一行，便于复制到终端复现。"""
    return " ".join(quote_arg(str(a)) for a in cmd)
