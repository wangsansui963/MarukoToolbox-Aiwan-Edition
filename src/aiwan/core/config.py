"""全局配置：读写 JSON，提供带默认值的访问。"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any, Dict

from . import paths

CONFIG_FILE = "settings.json"

DEFAULTS: Dict[str, Any] = {
    # 界面
    "theme": "light",  # light / dark
    "language": "zh_CN",  # zh_CN / zh_TW / en / ja
    "ui_scale": "medium",  # small / medium / large
    "show_splash": True,
    "first_run_done": False,
    "window_geometry": "",
    # 输出
    "output_dir": "",
    "output_name_pattern": "{name}_aiwan",
    "overwrite": False,
    # 任务
    "concurrency": 2,
    "confirm_before_export": True,
    "fallback_cpu_retry": True,
    "finish_sound": True,
    "shutdown_after_done": False,
    "auto_start_queue": False,
    # 编码
    "threads": 0,  # 0 = auto
    "priority": "normal",  # idle / below_normal / normal / above_normal
    "custom_codec_args": "",
    "keep_temp_on_exit": False,
    # 其它
    "preview_player": "",
    "tray_progress": True,
    "log_keep_days": 30,
    "export_record": True,
    "watermark_text": "",
}


class Config:
    """线程安全的配置容器。"""

    def __init__(self, path: Path | None = None) -> None:
        self._lock = threading.RLock()
        self._path = path or (paths.data_dir() / CONFIG_FILE)
        self._data: Dict[str, Any] = dict(DEFAULTS)
        self.load()

    # ------------------------------------------------------------------ 读写
    def load(self) -> None:
        with self._lock:
            try:
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    for k, v in raw.items():
                        if k in DEFAULTS:
                            self._data[k] = v
            except FileNotFoundError:
                pass
            except (json.JSONDecodeError, OSError):
                # 配置损坏时保留默认值，避免启动失败
                pass

    def save(self) -> bool:
        with self._lock:
            try:
                self._path.parent.mkdir(parents=True, exist_ok=True)
                self._path.write_text(
                    json.dumps(self._data, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                return True
            except OSError:
                return False

    # ------------------------------------------------------------------ 访问
    def get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            if key in self._data:
                return self._data[key]
            return DEFAULTS.get(key, default)

    def set(self, key: str, value: Any, *, save: bool = True) -> None:
        with self._lock:
            self._data[key] = value
        if save:
            self.save()

    def update(self, values: Dict[str, Any], *, save: bool = True) -> None:
        with self._lock:
            self._data.update(values)
        if save:
            self.save()

    def as_dict(self) -> Dict[str, Any]:
        with self._lock:
            return dict(self._data)

    def reset(self) -> None:
        with self._lock:
            self._data = dict(DEFAULTS)
        self.save()

    # ------------------------------------------------------------------ 便捷
    @property
    def path(self) -> Path:
        return self._path

    def output_dir(self) -> Path:
        """有效输出目录；配置为空或失效时回退到默认目录。"""
        raw = self.get("output_dir") or ""
        if raw:
            p = Path(raw)
            try:
                p.mkdir(parents=True, exist_ok=True)
                return p
            except OSError:
                pass
        return paths.default_output_dir()
