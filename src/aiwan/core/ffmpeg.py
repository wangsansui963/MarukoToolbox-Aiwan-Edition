"""FFmpeg / ffprobe 定位、版本与能力探测。"""

from __future__ import annotations

import re
import shutil
import subprocess
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from . import paths
from ..version import MIN_FFMPEG_VERSION

_IS_WIN = __import__("sys").platform.startswith("win")
_EXE = ".exe" if _IS_WIN else ""

_NO_WINDOW = 0x08000000 if _IS_WIN else 0  # CREATE_NO_WINDOW


def _run_text(cmd: List[str], timeout: int = 30) -> Tuple[int, str]:
    """运行命令并返回 (退出码, 合并后的输出文本)。"""
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            timeout=timeout,
            creationflags=_NO_WINDOW,
        )
    except (OSError, subprocess.TimeoutExpired):
        return -1, ""
    return proc.returncode, proc.stdout.decode("utf-8", "replace")


@dataclass
class EncoderInfo:
    """一个可用编码器。"""

    name: str
    kind: str  # video / audio / subtitle
    vendor: str  # cpu / nvidia / amd / intel / other
    label: str
    families: List[str] = field(default_factory=list)


# 编码器展示名与厂商归类
_VIDEO_ENCODER_META: Dict[str, Tuple[str, str, List[str]]] = {
    "libx264": ("CPU H.264 / AVC (libx264)", "cpu", ["h264"]),
    "libx265": ("CPU H.265 / HEVC (libx265)", "cpu", ["hevc"]),
    "libvpx-vp9": ("CPU VP9 (libvpx-vp9)", "cpu", ["vp9"]),
    "libaom-av1": ("CPU AV1 (libaom-av1)", "cpu", ["av1"]),
    "libsvtav1": ("CPU AV1 (SVT-AV1)", "cpu", ["av1"]),
    "librav1e": ("CPU AV1 (rav1e)", "cpu", ["av1"]),
    "mpeg4": ("MPEG-4 Part 2", "cpu", ["mpeg4"]),
    "h264_nvenc": ("NVIDIA H.264 (NVENC)", "nvidia", ["h264"]),
    "hevc_nvenc": ("NVIDIA H.265 (NVENC)", "nvidia", ["hevc"]),
    "av1_nvenc": ("NVIDIA AV1 (NVENC)", "nvidia", ["av1"]),
    "h264_amf": ("AMD H.264 (AMF)", "amd", ["h264"]),
    "hevc_amf": ("AMD H.265 (AMF)", "amd", ["hevc"]),
    "av1_amf": ("AMD AV1 (AMF)", "amd", ["av1"]),
    "h264_qsv": ("Intel H.264 (QSV)", "intel", ["h264"]),
    "hevc_qsv": ("Intel H.265 (QSV)", "intel", ["hevc"]),
    "av1_qsv": ("Intel AV1 (QSV)", "intel", ["av1"]),
    "h264_videotoolbox": ("Apple H.264 (VideoToolbox)", "apple", ["h264"]),
    "hevc_videotoolbox": ("Apple H.265 (VideoToolbox)", "apple", ["hevc"]),
}

_AUDIO_ENCODER_META: Dict[str, Tuple[str, str]] = {
    "aac": ("AAC (内置)", "cpu"),
    "libfdk_aac": ("AAC (libfdk_aac)", "cpu"),
    "libmp3lame": ("MP3 (libmp3lame)", "cpu"),
    "libopus": ("Opus", "cpu"),
    "libvorbis": ("Vorbis", "cpu"),
    "flac": ("FLAC", "cpu"),
    "alac": ("ALAC", "cpu"),
    "ac3": ("AC-3", "cpu"),
    "eac3": ("E-AC-3", "cpu"),
    "pcm_s16le": ("WAV (PCM 16bit)", "cpu"),
    "pcm_s24le": ("WAV (PCM 24bit)", "cpu"),
}


class FFmpeg:
    """FFmpeg 环境：可执行文件定位与能力缓存。"""

    def __init__(self, ffmpeg_path: Optional[Path] = None, ffprobe_path: Optional[Path] = None) -> None:
        self._lock = threading.RLock()
        self._ffmpeg = Path(ffmpeg_path) if ffmpeg_path else None
        self._ffprobe = Path(ffprobe_path) if ffprobe_path else None
        self._version: Optional[Tuple[int, int, int]] = None
        self._version_text: str = ""
        self._encoders: Optional[List[EncoderInfo]] = None
        self._muxers: Optional[set] = None
        self._hwaccels: Optional[List[str]] = None

    # ---------------------------------------------------------------- 定位
    def _resolve(self, name: str, explicit: Optional[Path]) -> Optional[Path]:
        if explicit and explicit.exists():
            return explicit
        # 1) 内置 bin 目录
        bundled = paths.bin_dir() / f"{name}{_EXE}"
        if bundled.exists():
            return bundled
        # 2) 环境变量
        env = __import__("os").environ.get(name.upper() + "_PATH")
        if env and Path(env).exists():
            return Path(env)
        # 3) PATH
        found = shutil.which(name) or shutil.which(name + _EXE)
        if found:
            return Path(found)
        return None

    @property
    def ffmpeg(self) -> Optional[Path]:
        with self._lock:
            if self._ffmpeg is None:
                self._ffmpeg = self._resolve("ffmpeg", None)
            return self._ffmpeg

    @property
    def ffprobe(self) -> Optional[Path]:
        with self._lock:
            if self._ffprobe is None:
                self._ffprobe = self._resolve("ffprobe", None)
            return self._ffprobe

    def available(self) -> bool:
        return self.ffmpeg is not None and self.ffprobe is not None

    # ---------------------------------------------------------------- 版本
    def version(self) -> Tuple[int, int, int]:
        with self._lock:
            if self._version is not None:
                return self._version
        exe = self.ffmpeg
        if exe is None:
            with self._lock:
                self._version = (0, 0, 0)
            return self._version
        _, out = _run_text([str(exe), "-hide_banner", "-version"])
        m = re.search(r"ffmpeg version n?(\d+)\.(\d+)(?:\.(\d+))?", out)
        ver = (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)) if m else (0, 0, 0)
        with self._lock:
            self._version = ver
            self._version_text = out.splitlines()[0].strip() if out else ""
        return ver

    def version_text(self) -> str:
        self.version()
        with self._lock:
            return self._version_text

    def is_new_enough(self) -> bool:
        return self.version() >= MIN_FFMPEG_VERSION

    # ---------------------------------------------------------------- 能力
    def _parse_encoders(self) -> List[EncoderInfo]:
        exe = self.ffmpeg
        result: List[EncoderInfo] = []
        if exe is None:
            return result
        _, out = _run_text([str(exe), "-hide_banner", "-encoders"], timeout=60)
        for line in out.splitlines():
            line = line.strip()
            if not line or line.startswith("---") or line.startswith("Encoders:"):
                continue
            m = re.match(r"^([VAS\.])(.{5})\s+(\S+)\s+(.*)$", line)
            if not m:
                continue
            kind_char, name, desc = m.group(1), m.group(3), m.group(4).strip()
            if name.startswith("=") or desc.startswith("="):
                continue  # 图例行
            kind = {"V": "video", "A": "audio", "S": "subtitle"}.get(kind_char)
            if kind is None:
                continue
            if kind == "video" and name in _VIDEO_ENCODER_META:
                label, vendor, families = _VIDEO_ENCODER_META[name]
                result.append(EncoderInfo(name, kind, vendor, label, families))
            elif kind == "audio" and name in _AUDIO_ENCODER_META:
                label, vendor = _AUDIO_ENCODER_META[name]
                result.append(EncoderInfo(name, kind, vendor, label, []))
        return result

    def encoders(self) -> List[EncoderInfo]:
        with self._lock:
            if self._encoders is None:
                self._encoders = self._parse_encoders()
            return list(self._encoders)

    def video_encoders(self) -> List[EncoderInfo]:
        return [e for e in self.encoders() if e.kind == "video"]

    def audio_encoders(self) -> List[EncoderInfo]:
        return [e for e in self.encoders() if e.kind == "audio"]

    def has_encoder(self, name: str) -> bool:
        return any(e.name == name for e in self.encoders())

    def muxers(self) -> set:
        with self._lock:
            if self._muxers is not None:
                return set(self._muxers)
        exe = self.ffmpeg
        names: set = set()
        if exe is not None:
            _, out = _run_text([str(exe), "-hide_banner", "-muxers"], timeout=60)
            for line in out.splitlines():
                m = re.match(r"^\s*[DE]+\s+(\S+)", line)
                if m:
                    names.add(m.group(1))
        with self._lock:
            self._muxers = names
        return set(names)

    def hwaccels(self) -> List[str]:
        with self._lock:
            if self._hwaccels is not None:
                return list(self._hwaccels)
        exe = self.ffmpeg
        accels: List[str] = []
        if exe is not None:
            _, out = _run_text([str(exe), "-hide_banner", "-hwaccels"], timeout=30)
            for line in out.splitlines():
                line = line.strip()
                if line and not line.startswith("Hardware"):
                    accels.append(line)
        with self._lock:
            self._hwaccels = accels
        return list(accels)

    def refresh(self) -> None:
        """清空能力缓存（切换 FFmpeg 后调用）。"""
        with self._lock:
            self._ffmpeg = None
            self._ffprobe = None
            self._version = None
            self._version_text = ""
            self._encoders = None
            self._muxers = None
            self._hwaccels = None

    # ---------------------------------------------------------------- 便捷
    def describe(self) -> str:
        if not self.available():
            return "FFmpeg: 未找到"
        ver = ".".join(str(x) for x in self.version())
        ve = len(self.video_encoders())
        ae = len(self.audio_encoders())
        return f"FFmpeg {ver} | 视频编码器 {ve} 个 | 音频编码器 {ae} 个"


_singleton: Optional[FFmpeg] = None
_singleton_lock = threading.Lock()


def get_ffmpeg() -> FFmpeg:
    """全局单例。"""
    global _singleton
    with _singleton_lock:
        if _singleton is None:
            _singleton = FFmpeg()
        return _singleton
