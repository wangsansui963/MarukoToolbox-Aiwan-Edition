"""预设系统：把一组压制参数保存成 JSON，随时载入复用。

预设分两类：
- ``video``：视频压制参数（对应 :class:`aiwan.core.builder.VideoParams`）
- ``audio``：音频参数（对应 :class:`aiwan.core.builder.AudioParams`）

内置预设在首次启动时写入用户预设目录，用户可以删除、覆盖或新建。
"""

from __future__ import annotations

import json
import threading
from dataclasses import asdict, fields
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import paths
from .builder import AudioParams, VideoParams

VIDEO = "video"
AUDIO = "audio"

_VIDEO_FIELDS = {f.name for f in fields(VideoParams)}
_AUDIO_FIELDS = {f.name for f in fields(AudioParams)}


# 内置预设：名称 -> 参数覆盖
BUILTIN_VIDEO: Dict[str, Dict[str, Any]] = {
    "均衡（默认）": {"encoder": "libx264", "rate_mode": "crf", "crf": 23.0, "preset": "medium"},
    "高画质": {"encoder": "libx264", "rate_mode": "crf", "crf": 18.0, "preset": "slow"},
    "小体积": {"encoder": "libx264", "rate_mode": "crf", "crf": 28.0, "preset": "medium"},
    "极致压缩": {"encoder": "libx265", "rate_mode": "crf", "crf": 30.0, "preset": "slow"},
    "H.265 高画质": {"encoder": "libx265", "rate_mode": "crf", "crf": 20.0, "preset": "slow"},
    "AV1 均衡": {"encoder": "libaom-av1", "rate_mode": "crf", "crf": 32.0, "preset": "medium"},
    "B站投稿 1080P": {
        "encoder": "libx264",
        "rate_mode": "2pass",
        "bitrate": 6000,
        "preset": "slow",
        "profile": "high",
        "level": "4.1",
        "pix_fmt": "yuv420p",
        "keep_size": False,
        "width": 1920,
        "height": 1080,
    },
    "B站投稿 720P": {
        "encoder": "libx264",
        "rate_mode": "2pass",
        "bitrate": 3000,
        "preset": "medium",
        "profile": "high",
        "level": "4.0",
        "pix_fmt": "yuv420p",
        "keep_size": False,
        "width": 1280,
        "height": 720,
    },
    "NVIDIA 硬件加速": {"encoder": "h264_nvenc", "rate_mode": "crf", "crf": 23.0, "preset": "medium"},
    "AMD 硬件加速": {"encoder": "h264_amf", "rate_mode": "crf", "crf": 23.0, "preset": "medium"},
    "Intel 硬件加速": {"encoder": "h264_qsv", "rate_mode": "crf", "crf": 23.0, "preset": "medium"},
    "动画（tune animation）": {
        "encoder": "libx264",
        "rate_mode": "crf",
        "crf": 20.0,
        "preset": "slow",
        "tune": "animation",
    },
    "影视（tune film）": {
        "encoder": "libx264",
        "rate_mode": "crf",
        "crf": 19.0,
        "preset": "slow",
        "tune": "film",
    },
}

BUILTIN_AUDIO: Dict[str, Dict[str, Any]] = {
    "AAC 128k": {"codec": "aac", "bitrate": 128},
    "AAC 192k": {"codec": "aac", "bitrate": 192},
    "AAC 320k": {"codec": "aac", "bitrate": 320},
    "MP3 128k": {"codec": "libmp3lame", "bitrate": 128},
    "MP3 320k": {"codec": "libmp3lame", "bitrate": 320},
    "Opus 96k": {"codec": "libopus", "bitrate": 96},
    "FLAC 无损": {"codec": "flac", "bitrate": 0},
    "WAV 16bit": {"codec": "pcm_s16le", "bitrate": 0},
    "WAV 24bit": {"codec": "pcm_s24le", "bitrate": 0},
}


def _safe_name(name: str) -> str:
    """把预设名转成安全文件名。"""
    cleaned = "".join(ch for ch in name if ch not in '\\/:*?"<>|').strip()
    return cleaned or "preset"


class PresetStore:
    """预设仓库：读写 JSON 文件，带内置预设兜底。"""

    def __init__(self, directory: Optional[Path] = None) -> None:
        self._lock = threading.RLock()
        self._dir = directory or paths.presets_dir()
        try:
            self._dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            self._dir = paths.presets_dir()

    @property
    def directory(self) -> Path:
        return self._dir

    def _path(self, kind: str, name: str) -> Path:
        return self._dir / f"{kind}__{_safe_name(name)}.json"

    # ------------------------------------------------------------------ 读写
    def _read(self, path: Path) -> Optional[Dict[str, Any]]:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        return data if isinstance(data, dict) else None

    def _write(self, path: Path, payload: Dict[str, Any]) -> bool:
        try:
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            return True
        except OSError:
            return False

    # ------------------------------------------------------------------ 列表
    def names(self, kind: str = VIDEO) -> List[str]:
        """返回预设名：内置在前，用户预设在后。"""
        with self._lock:
            builtin = list(BUILTIN_VIDEO if kind == VIDEO else BUILTIN_AUDIO)
            user: List[str] = []
            try:
                for path in sorted(self._dir.glob(f"{kind}__*.json")):
                    data = self._read(path) or {}
                    name = str(data.get("name") or path.stem.split("__", 1)[-1])
                    if name not in builtin and name not in user:
                        user.append(name)
            except OSError:
                pass
            return builtin + user

    def is_builtin(self, kind: str, name: str) -> bool:
        table = BUILTIN_VIDEO if kind == VIDEO else BUILTIN_AUDIO
        return name in table

    # ------------------------------------------------------------------ 取值
    def load(self, kind: str, name: str) -> Dict[str, Any]:
        """取预设参数；找不到时返回空字典。"""
        with self._lock:
            path = self._path(kind, name)
            if path.exists():
                data = self._read(path) or {}
                values = data.get("params")
                if isinstance(values, dict):
                    return dict(values)
            table = BUILTIN_VIDEO if kind == VIDEO else BUILTIN_AUDIO
            return dict(table.get(name, {}))

    def save(self, kind: str, name: str, params: Dict[str, Any]) -> bool:
        """保存预设（同名覆盖）。"""
        allowed = _VIDEO_FIELDS if kind == VIDEO else _AUDIO_FIELDS
        cleaned = {k: v for k, v in params.items() if k in allowed}
        with self._lock:
            payload = {"kind": kind, "name": name, "params": cleaned}
            return self._write(self._path(kind, name), payload)

    def delete(self, kind: str, name: str) -> bool:
        """删除用户预设（内置预设不可删）。"""
        if self.is_builtin(kind, name):
            return False
        with self._lock:
            path = self._path(kind, name)
            try:
                if path.exists():
                    path.unlink()
                    return True
            except OSError:
                return False
            return False

    # ------------------------------------------------------------------ 便捷
    def video_params(self, name: str, base: Optional[VideoParams] = None) -> VideoParams:
        """按预设名生成 VideoParams，未覆盖字段沿用 base。"""
        params = base or VideoParams()
        values = self.load(VIDEO, name)
        for key, value in values.items():
            if key in _VIDEO_FIELDS:
                setattr(params, key, value)
        if "audio" in values and isinstance(values["audio"], dict):
            for key, value in values["audio"].items():
                if key in _AUDIO_FIELDS:
                    setattr(params.audio, key, value)
        return params

    def audio_params(self, name: str, base: Optional[AudioParams] = None) -> AudioParams:
        params = base or AudioParams()
        values = self.load(AUDIO, name)
        for key, value in values.items():
            if key in _AUDIO_FIELDS:
                setattr(params, key, value)
        return params

    @staticmethod
    def dump_video(params: VideoParams) -> Dict[str, Any]:
        data = asdict(params)
        return data

    @staticmethod
    def dump_audio(params: AudioParams) -> Dict[str, Any]:
        return asdict(params)
