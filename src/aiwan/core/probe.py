"""ffprobe 封装：媒体信息、轨道列表、时长。"""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from .ffmpeg import get_ffmpeg

_IS_WIN = sys.platform.startswith("win")
_NO_WINDOW = 0x08000000 if _IS_WIN else 0


class ProbeError(RuntimeError):
    """探测失败。"""


@dataclass
class Stream:
    """一条轨道。"""

    index: int
    codec_type: str
    codec_name: str
    raw: Dict[str, Any] = field(default_factory=dict)

    @property
    def is_video(self) -> bool:
        return self.codec_type == "video"

    @property
    def is_audio(self) -> bool:
        return self.codec_type == "audio"

    @property
    def is_subtitle(self) -> bool:
        return self.codec_type == "subtitle"

    @property
    def language(self) -> str:
        tags = self.raw.get("tags") or {}
        return str(tags.get("language") or tags.get("LANGUAGE") or "")

    @property
    def title(self) -> str:
        tags = self.raw.get("tags") or {}
        return str(tags.get("title") or tags.get("TITLE") or "")

    @property
    def bit_rate(self) -> int:
        try:
            return int(self.raw.get("bit_rate") or 0)
        except (TypeError, ValueError):
            return 0

    @property
    def width(self) -> int:
        try:
            return int(self.raw.get("width") or 0)
        except (TypeError, ValueError):
            return 0

    @property
    def height(self) -> int:
        try:
            return int(self.raw.get("height") or 0)
        except (TypeError, ValueError):
            return 0

    @property
    def pix_fmt(self) -> str:
        return str(self.raw.get("pix_fmt") or "")

    @property
    def channels(self) -> int:
        try:
            return int(self.raw.get("channels") or 0)
        except (TypeError, ValueError):
            return 0

    @property
    def sample_rate(self) -> int:
        try:
            return int(self.raw.get("sample_rate") or 0)
        except (TypeError, ValueError):
            return 0

    @property
    def r_frame_rate(self) -> str:
        return str(self.raw.get("r_frame_rate") or "")

    @property
    def avg_frame_rate(self) -> str:
        return str(self.raw.get("avg_frame_rate") or "")

    def fps(self) -> float:
        for key in ("avg_frame_rate", "r_frame_rate"):
            value = self.raw.get(key)
            if not value or value in ("0/0", "0/1"):
                continue
            try:
                num, den = str(value).split("/")
                den_i = int(den)
                if den_i:
                    return round(int(num) / den_i, 3)
            except (ValueError, ZeroDivisionError):
                continue
        return 0.0

    def profile(self) -> str:
        return str(self.raw.get("profile") or "")

    def color_transfer(self) -> str:
        return str(self.raw.get("color_transfer") or "")

    def color_primaries(self) -> str:
        return str(self.raw.get("color_primaries") or "")

    def label(self) -> str:
        """人类可读的轨道描述。"""
        if self.is_video:
            size = f"{self.width}x{self.height}" if self.width else ""
            fps = f"{self.fps():g}fps" if self.fps() else ""
            parts = [self.codec_name, size, fps, self.pix_fmt]
        elif self.is_audio:
            parts = [self.codec_name, f"{self.channels}ch" if self.channels else "", f"{self.sample_rate}Hz" if self.sample_rate else ""]
        else:
            parts = [self.codec_name]
        if self.language:
            parts.append(f"[{self.language}]")
        if self.title:
            parts.append(f"«{self.title}»")
        return " ".join(p for p in parts if p)


@dataclass
class MediaInfo:
    """一个媒体文件的探测结果。"""

    path: Path
    format_name: str = ""
    duration: float = 0.0
    size: int = 0
    bit_rate: int = 0
    streams: List[Stream] = field(default_factory=list)
    raw: Dict[str, Any] = field(default_factory=dict)

    # ------------------------------------------------------------ 便捷属性
    @property
    def video_streams(self) -> List[Stream]:
        return [s for s in self.streams if s.is_video]

    @property
    def audio_streams(self) -> List[Stream]:
        return [s for s in self.streams if s.is_audio]

    @property
    def subtitle_streams(self) -> List[Stream]:
        return [s for s in self.streams if s.is_subtitle]

    @property
    def has_video(self) -> bool:
        return bool(self.video_streams)

    @property
    def has_audio(self) -> bool:
        return bool(self.audio_streams)

    def first_video(self) -> Optional[Stream]:
        vs = self.video_streams
        return vs[0] if vs else None

    def first_audio(self) -> Optional[Stream]:
        au = self.audio_streams
        return au[0] if au else None

    # ------------------------------------------------------------ 特性指示灯
    def badges(self) -> List[str]:
        """关键特性标签，用于界面指示灯。"""
        out: List[str] = []
        v = self.first_video()
        if v:
            if v.width >= 3840 or v.height >= 2160:
                out.append("4K")
            if v.width >= 2560 or v.height >= 1440:
                if "4K" not in out:
                    out.append("2K")
            if v.fps() >= 50:
                out.append("高帧率")
            pix = v.pix_fmt.lower()
            if "10" in pix or "12" in pix:
                out.append("10bit+" if "12" not in pix else "12bit")
            transfer = v.color_transfer().lower()
            if transfer in ("smpte2084", "arib-std-b67"):
                out.append("HDR")
        a = self.first_audio()
        if a:
            if a.channels >= 6:
                out.append("5.1" if a.channels == 6 else f"{a.channels}ch")
            name = a.codec_name.lower()
            if name in ("eac3", "ac3", "truehd", "dts", "dtshd"):
                out.append("杜比" if name in ("eac3", "truehd") else "环绕")
        if len(self.audio_streams) > 1:
            out.append("多音轨")
        if self.subtitle_streams:
            out.append("内嵌字幕")
        return out

    def summary_lines(self) -> List[str]:
        """给界面用的摘要行。"""
        lines: List[str] = []
        lines.append(f"文件: {self.path.name}")
        lines.append(f"容器: {self.format_name}")
        if self.duration:
            lines.append(f"时长: {format_duration(self.duration)}")
        lines.append(f"大小: {format_size(self.size)}")
        if self.bit_rate:
            lines.append(f"总码率: {self.bit_rate // 1000} kbps")
        lines.append("")
        for s in self.streams:
            lines.append(f"#{s.index} {s.codec_type:<9} {s.label()}")
            if s.bit_rate:
                lines.append(f"      码率 {s.bit_rate // 1000} kbps")
        return lines

    def to_rows(self) -> List[Dict[str, str]]:
        """导出 CSV 用的扁平行。"""
        rows: List[Dict[str, str]] = []
        fmt = self.raw.get("format") or {}
        base = {
            "file": self.path.name,
            "format": self.format_name,
            "duration": f"{self.duration:.3f}",
            "size": str(self.size),
        }
        for s in self.streams:
            row = dict(base)
            row.update(
                {
                    "stream_index": str(s.index),
                    "codec_type": s.codec_type,
                    "codec_name": s.codec_name,
                    "profile": s.profile(),
                    "width": str(s.width),
                    "height": str(s.height),
                    "pix_fmt": s.pix_fmt,
                    "fps": f"{s.fps():g}",
                    "channels": str(s.channels),
                    "sample_rate": str(s.sample_rate),
                    "bit_rate": str(s.bit_rate),
                    "language": s.language,
                    "title": s.title,
                }
            )
            rows.append(row)
        if not rows:
            rows.append(dict(base, stream_index="", codec_type="", codec_name=""))
        _ = fmt
        return rows


def format_duration(seconds: float) -> str:
    if seconds <= 0:
        return "00:00:00"
    total = int(round(seconds))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def format_size(size: int) -> str:
    if size <= 0:
        return "0 B"
    units = ["B", "KB", "MB", "GB", "TB"]
    value = float(size)
    idx = 0
    while value >= 1024 and idx < len(units) - 1:
        value /= 1024
        idx += 1
    return f"{value:.2f} {units[idx]}"


def probe(path: Path | str) -> MediaInfo:
    """用 ffprobe 读取媒体信息。"""
    p = Path(path)
    if not p.exists():
        raise ProbeError(f"文件不存在: {p}")
    ff = get_ffmpeg()
    if not ff.available():
        raise ProbeError("ffprobe 不可用")
    cmd = [
        str(ff.ffprobe),
        "-hide_banner",
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(p),
    ]
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.DEVNULL,
            timeout=120,
            creationflags=_NO_WINDOW,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ProbeError(f"探测失败: {exc}") from exc
    if proc.returncode != 0:
        raise ProbeError(proc.stderr.decode("utf-8", "replace").strip() or "探测失败")
    try:
        data = json.loads(proc.stdout.decode("utf-8", "replace"))
    except json.JSONDecodeError as exc:
        raise ProbeError(f"解析探测结果失败: {exc}") from exc

    fmt = data.get("format") or {}
    info = MediaInfo(
        path=p,
        format_name=str(fmt.get("format_long_name") or fmt.get("format_name") or ""),
        duration=float(fmt.get("duration") or 0.0),
        size=int(fmt.get("size") or (p.stat().st_size if p.exists() else 0)),
        bit_rate=int(fmt.get("bit_rate") or 0),
        raw=data,
    )
    for raw_stream in data.get("streams") or []:
        try:
            idx = int(raw_stream.get("index", 0))
        except (TypeError, ValueError):
            idx = 0
        info.streams.append(
            Stream(
                index=idx,
                codec_type=str(raw_stream.get("codec_type") or ""),
                codec_name=str(raw_stream.get("codec_name") or ""),
                raw=raw_stream,
            )
        )
    return info


def quick_duration(path: Path | str) -> float:
    """只取时长，失败返回 0。"""
    try:
        return probe(path).duration
    except (ProbeError, OSError):
        return 0.0
