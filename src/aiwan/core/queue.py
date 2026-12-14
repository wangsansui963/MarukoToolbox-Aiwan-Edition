"""任务队列：并发执行、进度回调、取消、失败回退。"""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Optional

from .runner import RunOptions, format_command, run_command

JobCallback = Callable[["Job"], None]

STATUS_QUEUED = "queued"
STATUS_RUNNING = "running"
STATUS_DONE = "done"
STATUS_FAILED = "failed"
STATUS_CANCELLED = "cancelled"


@dataclass
class Job:
    """一个待执行的任务。"""

    title: str
    steps: List[List[str]]
    output: Path
    duration: float = 0.0
    kind: str = ""
    source: Optional[Path] = None
    fallback_steps: Optional[List[List[str]]] = None
    fallback_title: str = ""
    priority: str = "normal"
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    status: str = STATUS_QUEUED
    progress: float = 0.0
    log: str = ""
    error: str = ""
    started_at: float = 0.0
    finished_at: float = 0.0
    used_fallback: bool = False
    _cancel: threading.Event = field(default_factory=threading.Event, repr=False)

    # ------------------------------------------------------------------ 状态
    @property
    def is_active(self) -> bool:
        return self.status in (STATUS_QUEUED, STATUS_RUNNING)

    @property
    def elapsed(self) -> float:
        if not self.started_at:
            return 0.0
        end = self.finished_at or time.time()
        return max(0.0, end - self.started_at)

    def command_text(self) -> str:
        return "\n".join(format_command(step) for step in self.steps)

    def cancel(self) -> None:
        self._cancel.set()

    @property
    def cancelled(self) -> bool:
        return self._cancel.is_set()

    def summary(self) -> str:
        parts = [self.title]
        if self.source:
            parts.append(f"源: {self.source.name}")
        parts.append(f"输出: {self.output.name}")
        return " | ".join(parts)


class TaskQueue:
    """带并发上限的任务队列。"""

    def __init__(self, concurrency: int = 2) -> None:
        self._lock = threading.RLock()
        self._jobs: List[Job] = []
        self._workers: List[threading.Thread] = []
        self._concurrency = max(1, int(concurrency))
        self._running = False
        self._on_update: Optional[JobCallback] = None
        self._on_finished: Optional[JobCallback] = None
        self._on_all_done: Optional[Callable[[], None]] = None
        self._condition = threading.Condition(self._lock)

    # ------------------------------------------------------------------ 回调
    def set_callbacks(
        self,
        on_update: Optional[JobCallback] = None,
        on_finished: Optional[JobCallback] = None,
        on_all_done: Optional[Callable[[], None]] = None,
    ) -> None:
        with self._lock:
            self._on_update = on_update
            self._on_finished = on_finished
            self._on_all_done = on_all_done

    # ------------------------------------------------------------------ 队列操作
    @property
    def jobs(self) -> List[Job]:
        with self._lock:
            return list(self._jobs)

    def add(self, job: Job) -> Job:
        with self._condition:
            self._jobs.append(job)
            self._condition.notify_all()
        self._notify_update(job)
        return job

    def add_many(self, jobs: List[Job]) -> List[Job]:
        with self._condition:
            self._jobs.extend(jobs)
            self._condition.notify_all()
        for job in jobs:
            self._notify_update(job)
        return jobs

    def remove(self, job_id: str) -> bool:
        with self._lock:
            for i, job in enumerate(self._jobs):
                if job.id == job_id:
                    if job.status == STATUS_RUNNING:
                        job.cancel()
                        return False
                    self._jobs.pop(i)
                    return True
        return False

    def clear_finished(self) -> int:
        with self._lock:
            before = len(self._jobs)
            self._jobs = [j for j in self._jobs if j.is_active]
            return before - len(self._jobs)

    def move(self, job_id: str, delta: int) -> bool:
        with self._lock:
            for i, job in enumerate(self._jobs):
                if job.id == job_id:
                    target = i + delta
                    if 0 <= target < len(self._jobs):
                        self._jobs[i], self._jobs[target] = self._jobs[target], self._jobs[i]
                        return True
                    return False
        return False

    def get(self, job_id: str) -> Optional[Job]:
        with self._lock:
            for job in self._jobs:
                if job.id == job_id:
                    return job
        return None

    # ------------------------------------------------------------------ 启停
    @property
    def concurrency(self) -> int:
        with self._lock:
            return self._concurrency

    def set_concurrency(self, value: int) -> None:
        with self._condition:
            self._concurrency = max(1, int(value))
            self._condition.notify_all()

    @property
    def running(self) -> bool:
        with self._lock:
            return self._running

    def start(self) -> None:
        with self._condition:
            if self._running:
                return
            self._running = True
            self._condition.notify_all()
        for _ in range(self._concurrency):
            thread = threading.Thread(target=self._worker, daemon=True)
            thread.start()
            with self._lock:
                self._workers.append(thread)

    def stop(self) -> None:
        with self._condition:
            self._running = False
            self._condition.notify_all()
        with self._lock:
            workers = list(self._workers)
            self._workers.clear()
        for thread in workers:
            thread.join(timeout=2)

    def cancel_all(self) -> None:
        with self._lock:
            for job in self._jobs:
                if job.is_active:
                    job.cancel()
                    if job.status == STATUS_QUEUED:
                        job.status = STATUS_CANCELLED
                        job.finished_at = time.time()
        self._maybe_all_done()

    def active_count(self) -> int:
        with self._lock:
            return sum(1 for j in self._jobs if j.is_active)

    # ------------------------------------------------------------------ 执行
    def _next_job(self) -> Optional[Job]:
        settled: List[Job] = []
        with self._lock:
            for job in self._jobs:
                if job.status == STATUS_QUEUED and job.cancelled:
                    # 排队期间被取消：直接落定，不进入执行
                    job.status = STATUS_CANCELLED
                    job.finished_at = time.time()
                    settled.append(job)
                    continue
                if job.status == STATUS_QUEUED:
                    return job
        for job in settled:
            self._notify_update(job)
        if settled:
            self._maybe_all_done()
        return None

    def _worker(self) -> None:
        while True:
            with self._condition:
                while self._running and self._next_job() is None:
                    self._condition.wait(timeout=0.5)
                if not self._running:
                    return
            job = self._next_job()
            if job is None:
                continue
            self._run_job(job)

    def _run_job(self, job: Job) -> None:
        job.status = STATUS_RUNNING
        job.started_at = time.time()
        job.progress = 0.0
        job.log = ""
        job.error = ""
        self._notify_update(job)

        steps = job.steps
        title = job.title
        result_ok = False

        for attempt in range(2):
            if attempt == 1:
                if not job.fallback_steps or job.cancelled:
                    break
                steps = job.fallback_steps
                job.used_fallback = True
                title = job.fallback_title or job.title
                job.log += f"\n===== 回退重试：{title} =====\n"
                job.progress = 0.0
                self._notify_update(job)

            total_steps = max(1, len(steps))
            ok = True
            for index, step in enumerate(steps):
                if job.cancelled:
                    ok = False
                    break
                job.log += f"\n$ {format_command(step)}\n"

                def on_progress(percent: float, speed: str, _i=index, _n=total_steps) -> None:
                    overall = (_i + percent / 100.0) / _n * 100.0
                    job.progress = min(100.0, overall)
                    self._notify_update(job)

                def on_log(line: str) -> None:
                    job.log += line + "\n"
                    if len(job.log) > 400_000:
                        job.log = job.log[-200_000:]
                    self._notify_update(job)

                result = run_command(
                    step,
                    RunOptions(
                        total_duration=job.duration,
                        on_progress=on_progress,
                        on_log=on_log,
                        cancel=job._cancel,
                        priority=job.priority,
                    ),
                )
                if result.cancelled or job.cancelled:
                    ok = False
                    job.error = "已取消"
                    break
                if result.returncode != 0:
                    ok = False
                    job.error = f"退出码 {result.returncode}"
                    job.log += result.log[-8000:]
                    break
            if ok:
                result_ok = True
                break

        job.finished_at = time.time()
        if job.cancelled:
            job.status = STATUS_CANCELLED
        elif result_ok:
            job.status = STATUS_DONE
            job.progress = 100.0
        else:
            job.status = STATUS_FAILED

        self._notify_update(job)
        if self._on_finished:
            try:
                self._on_finished(job)
            except Exception:  # 回调异常不应影响队列
                pass
        self._maybe_all_done()

    def _maybe_all_done(self) -> None:
        with self._lock:
            if not self._jobs:
                return
            if any(j.is_active for j in self._jobs):
                return
            callback = self._on_all_done
        if callback:
            try:
                callback()
            except Exception:
                pass

    def _notify_update(self, job: Job) -> None:
        callback = self._on_update
        if callback:
            try:
                callback(job)
            except Exception:
                pass
