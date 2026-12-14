"""FFmpeg 命令构建：把界面参数翻译成可执行的命令行。

所有函数只负责“拼命令”，不执行；执行统一交给 queue / runner。
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .ffmpeg import get_ffmpeg
from .probe import MediaInfo, probe

# --------------------------------------------------------------------------- 基础


def ffmpeg_exe() -> str:
    ff = get_ffmpeg()
    exe = ff.ffmpeg
    return str(exe) if exe else "ffmpeg"


def ffprobe_exe() -> str:
    ff = get_ffmpeg()
    exe = ff.ffprobe
    return str(exe) if exe else "ffprobe"


def even(value: int) -> int:
    """编码器要求偶数宽高。"""
    if value <= 0:
        return value
    return value - (value % 2)


def escape_filter_path(path: Path | str) -> str:
    """把路径转义成滤镜参数可用的形式（Windows 盘符与反斜杠）。"""
    text = str(path).replace("\\", "/")
    text = text.replace(":", "\\:")
    text = text.replace("'", "\\'")
    text = text.replace("[", "\\[").replace("]", "\\]")
    return text


def unique_path(path: Path) -> Path:
    """若目标已存在则追加 _1、_2 … 直到不冲突。"""
    if not path.exists():
        return path
    stem, suffix = path.stem, path.suffix
    parent = path.parent
    for i in range(1, 1000):
        candidate = parent / f"{stem}_{i}{suffix}"
        if not candidate.exists():
            return candidate
    return parent / f"{stem}_{os.getpid()}{suffix}"


def make_output_path(
    source: Path,
    out_dir: Path,
    pattern: str = "{name}",
    suffix: str = "",
    ext: str = "",
) -> Path:
    """按命名规则生成输出路径。"""
    name = source.stem
    try:
        base = pattern.format(name=name, stem=name, ext=source.suffix.lstrip("."))
    except (KeyError, IndexError, ValueError):
        base = name
    if suffix:
        base = f"{base}{suffix}"
    extension = ext or source.suffix
    if extension and not extension.startswith("."):
        extension = "." + extension
    return out_dir / f"{base}{extension}"


# --------------------------------------------------------------------------- 参数


@dataclass
class AudioParams:
    """音频编码参数。"""

    codec: str = "aac"
    bitrate: int = 128  # kbps
    sample_rate: int = 0  # 0 = 跟随源
    channels: int = 0  # 0 = 跟随源
    volume: float = 1.0

    def args(self) -> List[str]:
        out = ["-c:a", self.codec]
        if self.codec.startswith("pcm_") or self.codec in ("flac", "alac"):
            pass  # 无损格式不设码率
        else:
            out += ["-b:a", f"{max(8, int(self.bitrate))}k"]
        if self.sample_rate:
            out += ["-ar", str(self.sample_rate)]
        if self.channels:
            out += ["-ac", str(self.channels)]
        return out


@dataclass
class VideoParams:
    """视频压制参数（对应原版“视频”页签的全部选项）。"""

    encoder: str = "libx264"
    rate_mode: str = "crf"  # crf / 2pass / custom
    crf: float = 23.0
    bitrate: int = 1000  # kbps，仅 2pass 使用
    custom_args: str = ""
    preset: str = "medium"
    tune: str = ""
    profile: str = ""
    level: str = ""
    width: int = 0
    height: int = 0
    keep_size: bool = True
    fps: float = 0.0
    pix_fmt: str = ""
    audio_mode: str = "encode"  # copy / encode / none
    audio: AudioParams = field(default_factory=AudioParams)
    start_frame: int = 0
    frame_count: int = 0
    speed: float = 1.0
    container: str = "mp4"
    threads: int = 0
    priority: str = "normal"
    extra_args: str = ""
    demuxer: str = "auto"  # auto / lavf
    subtitle_path: Optional[Path] = None
    subtitle_mode: str = "none"  # none / embed / burn
    subtitle_lang: str = "chi"
    burn_force_style: str = ""
    overwrite: bool = False
    deblock: str = ""
    keyint: int = 0
    bframes: int = -1
    ref: int = 0

    # -------------------------------------------------------------- 编码器参数
    def _rate_args(self) -> List[str]:
        enc = self.encoder
        if self.rate_mode == "custom":
            return _split_args(self.custom_args)
        if self.rate_mode == "2pass":
            return ["-b:v", f"{max(50, int(self.bitrate))}k"]

        crf = max(0.0, min(63.0, float(self.crf)))
        if enc in ("libx264", "libx265", "libvpx-vp9", "libaom-av1", "libsvtav1", "librav1e"):
            return ["-crf", f"{crf:g}"]
        if enc.endswith("_nvenc"):
            return ["-rc:v", "vbr", "-cq", f"{crf:g}", "-b:v", "0"]
        if enc.endswith("_amf"):
            q = int(round(crf))
            return ["-rc", "cqp", "-qp_i", str(q), "-qp_p", str(q), "-qp_b", str(q)]
        if enc.endswith("_qsv"):
            return ["-global_quality", f"{crf:g}"]
        if enc.endswith("_videotoolbox"):
            return ["-q:v", f"{crf:g}"]
        return ["-crf", f"{crf:g}"]

    def _encoder_args(self) -> List[str]:
        out: List[str] = []
        enc = self.encoder
        if self.rate_mode != "custom":
            out += self._rate_args()
            if self.preset:
                if enc in ("libx264", "libx265"):
                    out += ["-preset", self.preset]
                elif enc.endswith("_nvenc"):
                    out += ["-preset", _nvenc_preset(self.preset)]
                elif enc.endswith("_qsv"):
                    out += ["-preset", _qsv_preset(self.preset)]
                elif enc.endswith("_amf"):
                    out += ["-quality", _amf_quality(self.preset)]
            if self.tune and enc in ("libx264", "libx265"):
                out += ["-tune", self.tune]
            if self.profile:
                out += ["-profile:v", self.profile]
            if self.level:
                out += ["-level", self.level]
            if self.keyint:
                out += ["-g", str(self.keyint)]
            if self.bframes >= 0:
                out += ["-bf", str(self.bframes)]
            if self.ref:
                out += ["-refs", str(self.ref)]
            if self.deblock:
                out += ["-deblock", self.deblock]
        return out

    # -------------------------------------------------------------- 滤镜链
    def video_filters(self, source: Optional[MediaInfo] = None) -> List[str]:
        """按参数生成视频滤镜链。"""
        chain: List[str] = []

        if self.start_frame or self.frame_count:
            start = max(0, int(self.start_frame))
            if self.frame_count:
                end = start + int(self.frame_count)
                chain.append(f"trim=start_frame={start}:end_frame={end}")
            else:
                chain.append(f"trim=start_frame={start}")
            chain.append("setpts=PTS-STARTPTS")

        if not self.keep_size and (self.width or self.height):
            w = even(int(self.width)) if self.width else -2
            h = even(int(self.height)) if self.height else -2
            w = -2 if w <= 0 else w
            h = -2 if h <= 0 else h
            chain.append(f"scale={w}:{h}:flags=lanczos")

        if self.fps and self.fps > 0:
            chain.append(f"fps={self.fps:g}")

        if self.speed and abs(self.speed - 1.0) > 1e-6:
            chain.append(f"setpts=PTS/{self.speed:g}")

        if self.subtitle_mode == "burn" and self.subtitle_path:
            ext = self.subtitle_path.suffix.lower()
            path = escape_filter_path(self.subtitle_path)
            if ext in (".ass", ".ssa"):
                chain.append(f"ass='{path}'")
            else:
                chain.append(f"subtitles='{path}'")

        return chain

    def audio_filters(self) -> List[str]:
        chain: List[str] = []
        if self.speed and abs(self.speed - 1.0) > 1e-6:
            chain.extend(_atempo_chain(self.speed))
        if self.audio.volume and abs(self.audio.volume - 1.0) > 1e-6:
            chain.append(f"volume={self.audio.volume:g}")
        return chain

    # -------------------------------------------------------------- 命令
    def build(
        self,
        source: Path,
        output: Path,
        info: Optional[MediaInfo] = None,
    ) -> List[List[str]]:
        """返回一到两条命令（2Pass 时为两条）。"""
        exe = ffmpeg_exe()
        info = info or _safe_probe(source)
        duration = info.duration if info else 0.0

        steps: List[List[str]] = []
        base_inputs = ["-hide_banner", "-y" if self.overwrite else "-n"]
        if self.demuxer == "lavf":
            base_inputs += ["-fflags", "+genpts"]

        vf = self.video_filters(info)
        af = self.audio_filters()

        common_tail: List[str] = []
        if self.threads:
            common_tail += ["-threads", str(self.threads)]
        if self.extra_args:
            common_tail += _split_args(self.extra_args)

        def build_step(pass_num: Optional[int]) -> List[str]:
            cmd = [exe, *base_inputs, "-i", str(source)]
            if self.subtitle_mode == "embed" and self.subtitle_path:
                cmd += ["-i", str(self.subtitle_path)]

            # 映射
            if self.audio_mode == "none":
                cmd += ["-map", "0:v:0"]
            else:
                cmd += ["-map", "0:v:0", "-map", "0:a?"]
            if self.subtitle_mode == "embed" and self.subtitle_path:
                cmd += ["-map", "1:0"]

            if vf:
                cmd += ["-vf", ",".join(vf)]
            if af and self.audio_mode == "encode":
                cmd += ["-af", ",".join(af)]

            cmd += ["-c:v", self.encoder]
            cmd += self._encoder_args()
            if self.pix_fmt:
                cmd += ["-pix_fmt", self.pix_fmt]

            if pass_num == 1:
                cmd += ["-pass", "1", "-an", "-f", "null"]
                cmd += ["-passlogfile", str(output.with_suffix(""))]
                if _is_windows():
                    cmd.append("NUL")
                else:
                    cmd.append("/dev/null")
                return cmd

            if pass_num == 2:
                cmd += ["-pass", "2", "-passlogfile", str(output.with_suffix(""))]

            if self.audio_mode == "none":
                cmd += ["-an"]
            elif self.audio_mode == "copy":
                cmd += ["-c:a", "copy"]
            else:
                cmd += self.audio.args()

            if self.subtitle_mode == "embed" and self.subtitle_path:
                cmd += ["-c:s", _subtitle_codec(output.suffix)]

            if self.fps and self.fps > 0:
                cmd += ["-r", f"{self.fps:g}"]

            cmd += common_tail
            cmd += ["-movflags", "+faststart"] if output.suffix.lower() == ".mp4" else []
            cmd.append(str(output))
            return cmd

        if self.rate_mode == "2pass":
            steps.append(build_step(1))
            steps.append(build_step(2))
        else:
            steps.append(build_step(None))
        _ = duration
        return steps


def _is_windows() -> bool:
    return os.name == "nt"


def _split_args(text: str) -> List[str]:
    """把用户输入的参数串拆成列表（支持引号）。"""
    if not text or not text.strip():
        return []
    out: List[str] = []
    current = ""
    quote: Optional[str] = None
    for ch in text:
        if quote:
            if ch == quote:
                quote = None
            else:
                current += ch
        elif ch in ("'", '"'):
            quote = ch
        elif ch.isspace():
            if current:
                out.append(current)
                current = ""
        else:
            current += ch
    if current:
        out.append(current)
    return out


def _nvenc_preset(preset: str) -> str:
    mapping = {
        "ultrafast": "p1",
        "superfast": "p1",
        "veryfast": "p2",
        "faster": "p3",
        "fast": "p4",
        "medium": "p5",
        "slow": "p6",
        "slower": "p7",
        "veryslow": "p7",
        "placebo": "p7",
    }
    return mapping.get(preset, "p5")


def _qsv_preset(preset: str) -> str:
    mapping = {
        "ultrafast": "veryfast",
        "superfast": "veryfast",
        "veryfast": "veryfast",
        "faster": "faster",
        "fast": "fast",
        "medium": "medium",
        "slow": "slow",
        "slower": "slower",
        "veryslow": "veryslow",
        "placebo": "veryslow",
    }
    return mapping.get(preset, "medium")


def _amf_quality(preset: str) -> str:
    mapping = {
        "ultrafast": "speed",
        "superfast": "speed",
        "veryfast": "speed",
        "faster": "balanced",
        "fast": "balanced",
        "medium": "balanced",
        "slow": "quality",
        "slower": "quality",
        "veryslow": "quality",
        "placebo": "quality",
    }
    return mapping.get(preset, "balanced")


def _subtitle_codec(container_suffix: str) -> str:
    suffix = container_suffix.lower()
    if suffix in (".mp4", ".m4v", ".mov"):
        return "mov_text"
    if suffix == ".webm":
        return "webvtt"
    return "ass"


def _atempo_chain(speed: float) -> List[str]:
    """atempo 单次范围 0.5–100，超出时串联多段。"""
    if speed <= 0:
        return []
    chain: List[str] = []
    remaining = speed
    while remaining > 100.0:
        chain.append("atempo=100")
        remaining /= 100.0
    while remaining < 0.5:
        chain.append("atempo=0.5")
        remaining /= 0.5
    if abs(remaining - 1.0) > 1e-6:
        chain.append(f"atempo={remaining:.6g}")
    return chain


def _safe_probe(path: Path) -> Optional[MediaInfo]:
    try:
        return probe(path)
    except Exception:
        return None


# --------------------------------------------------------------------------- 音频页


def build_audio_transcode(
    source: Path,
    output: Path,
    params: AudioParams,
    *,
    reverse: bool = False,
    swap_channels: bool = False,
    overwrite: bool = False,
) -> List[List[str]]:
    """音频转码（含倒放、声道复制）。"""
    cmd = [ffmpeg_exe(), "-hide_banner", "-y" if overwrite else "-n", "-i", str(source)]
    filters: List[str] = []
    if reverse:
        filters.append("areverse")
    if swap_channels:
        filters.append("pan=stereo|c0=c0|c1=c0")
    if params.volume and abs(params.volume - 1.0) > 1e-6:
        filters.append(f"volume={params.volume:g}")
    if filters:
        cmd += ["-af", ",".join(filters)]
    cmd += ["-vn", *params.args(), str(output)]
    return [cmd]


def build_audio_extract(
    source: Path,
    output: Path,
    *,
    stream_index: Optional[int] = None,
    copy: bool = True,
    params: Optional[AudioParams] = None,
    overwrite: bool = False,
) -> List[List[str]]:
    """从视频中抽取音轨。"""
    cmd = [ffmpeg_exe(), "-hide_banner", "-y" if overwrite else "-n", "-i", str(source)]
    if stream_index is None:
        cmd += ["-map", "0:a:0"]
    else:
        cmd += ["-map", f"0:{stream_index}"]
    cmd += ["-vn"]
    if copy:
        cmd += ["-c:a", "copy"]
    else:
        cmd += (params or AudioParams()).args()
    cmd.append(str(output))
    return [cmd]


def build_audio_merge(
    inputs: List[Path],
    output: Path,
    *,
    params: Optional[AudioParams] = None,
    overwrite: bool = False,
) -> List[List[str]]:
    """按顺序合并多条音轨。"""
    if len(inputs) < 2:
        raise ValueError("至少需要两条音轨")
    cmd = [ffmpeg_exe(), "-hide_banner", "-y" if overwrite else "-n"]
    for item in inputs:
        cmd += ["-i", str(item)]
    filter_parts = []
    for i in range(len(inputs)):
        filter_parts.append(f"[{i}:a]")
    filter_complex = "".join(filter_parts) + f"concat=n={len(inputs)}:v=0:a=1[outa]"
    cmd += ["-filter_complex", filter_complex, "-map", "[outa]"]
    cmd += (params or AudioParams()).args()
    cmd.append(str(output))
    return [cmd]


# --------------------------------------------------------------------------- 常用页


def build_trim(
    source: Path,
    output: Path,
    start: str,
    end: str,
    *,
    accurate: bool = False,
    params: Optional[VideoParams] = None,
    overwrite: bool = False,
) -> List[List[str]]:
    """视频截取。accurate=False 为无损截取，True 为重新编码的精确截取。"""
    cmd = [ffmpeg_exe(), "-hide_banner", "-y" if overwrite else "-n"]
    if not accurate and start:
        cmd += ["-ss", start]
    cmd += ["-i", str(source)]
    if end:
        cmd += ["-to", end]
    if accurate:
        vp = params or VideoParams()
        cmd += ["-c:v", vp.encoder, *vp._encoder_args()]
        cmd += ["-c:a", "copy"] if vp.audio_mode == "copy" else vp.audio.args()
    else:
        cmd += ["-c", "copy", "-avoid_negative_ts", "make_zero"]
    cmd.append(str(output))
    return [cmd]


ROTATE_FILTERS: Dict[str, str] = {
    "cclock_hflip": "transpose=2,hflip",
    "clock": "transpose=1",
    "cclock": "transpose=2",
    "clock_flip": "transpose=1,hflip",
    "hflip": "hflip",
    "vflip": "vflip",
    "180": "hflip,vflip",
}


def build_rotate(
    source: Path,
    output: Path,
    mode: str,
    *,
    params: Optional[VideoParams] = None,
    overwrite: bool = False,
) -> List[List[str]]:
    """旋转 / 翻转（会重新编码）。"""
    vf = ROTATE_FILTERS.get(mode, "transpose=1")
    vp = params or VideoParams()
    cmd = [ffmpeg_exe(), "-hide_banner", "-y" if overwrite else "-n", "-i", str(source)]
    cmd += ["-vf", vf, "-c:v", vp.encoder, *vp._encoder_args()]
    cmd += ["-c:a", "copy"]
    cmd.append(str(output))
    return [cmd]


def build_split(
    source: Path,
    video_out: Path,
    audio_out: Path,
    *,
    overwrite: bool = False,
) -> List[List[str]]:
    """无损分离音视频。"""
    base = [ffmpeg_exe(), "-hide_banner", "-y" if overwrite else "-n", "-i", str(source)]
    v = [*base, "-map", "0:v:0", "-c:v", "copy", "-an", str(video_out)]
    a = [*base, "-map", "0:a:0", "-c:a", "copy", "-vn", str(audio_out)]
    return [v, a]


def build_oneshot(
    image: Path,
    audio: Path,
    output: Path,
    *,
    duration: float,
    fps: int = 30,
    crf: float = 23.0,
    audio_bitrate: int = 128,
    copy_audio: bool = False,
    encoder: str = "libx264",
    overwrite: bool = False,
) -> List[List[str]]:
    """一图流：静态图 + 音频合成视频。"""
    cmd = [ffmpeg_exe(), "-hide_banner", "-y" if overwrite else "-n"]
    cmd += ["-loop", "1", "-framerate", str(max(1, int(fps))), "-i", str(image)]
    cmd += ["-i", str(audio)]
    cmd += ["-c:v", encoder, "-crf", f"{crf:g}", "-pix_fmt", "yuv420p"]
    if copy_audio:
        cmd += ["-c:a", "copy"]
    else:
        cmd += ["-c:a", "aac", "-b:a", f"{max(8, int(audio_bitrate))}k"]
    if duration > 0:
        cmd += ["-t", f"{duration:.3f}"]
    else:
        cmd += ["-shortest"]
    cmd += ["-movflags", "+faststart", str(output)]
    return [cmd]


def build_screenshot(
    source: Path,
    output: Path,
    timestamp: str,
    *,
    overwrite: bool = False,
) -> List[List[str]]:
    """截取单帧。"""
    cmd = [
        ffmpeg_exe(),
        "-hide_banner",
        "-y" if overwrite else "-n",
        "-ss",
        timestamp or "00:00:00",
        "-i",
        str(source),
        "-frames:v",
        "1",
        str(output),
    ]
    return [cmd]


# --------------------------------------------------------------------------- 封装页


def build_mux(
    video: Path,
    audio: Optional[Path],
    output: Path,
    *,
    overwrite: bool = False,
    reencode_audio: Optional[AudioParams] = None,
) -> List[List[str]]:
    """把视频流与音频流封装到一起（默认无损）。"""
    cmd = [ffmpeg_exe(), "-hide_banner", "-y" if overwrite else "-n", "-i", str(video)]
    if audio:
        cmd += ["-i", str(audio)]
        cmd += ["-map", "0:v:0", "-map", "1:a:0"]
        cmd += ["-c:v", "copy"]
        if reencode_audio:
            cmd += reencode_audio.args()
        else:
            cmd += ["-c:a", "copy"]
    else:
        cmd += ["-map", "0", "-c", "copy"]
    if output.suffix.lower() == ".mp4":
        cmd += ["-movflags", "+faststart"]
    cmd.append(str(output))
    return [cmd]


def build_remux(
    source: Path,
    output: Path,
    *,
    overwrite: bool = False,
) -> List[List[str]]:
    """无损换容器。"""
    cmd = [
        ffmpeg_exe(),
        "-hide_banner",
        "-y" if overwrite else "-n",
        "-i",
        str(source),
        "-map",
        "0",
        "-c",
        "copy",
    ]
    if output.suffix.lower() == ".mp4":
        cmd += ["-movflags", "+faststart"]
    cmd.append(str(output))
    return [cmd]


def build_replace_audio(
    video: Path,
    audio: Path,
    output: Path,
    *,
    overwrite: bool = False,
) -> List[List[str]]:
    """替换音轨（视频流保持无损）。"""
    cmd = [
        ffmpeg_exe(),
        "-hide_banner",
        "-y" if overwrite else "-n",
        "-i",
        str(video),
        "-i",
        str(audio),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "copy",
        "-c:a",
        "copy",
    ]
    if output.suffix.lower() == ".mp4":
        cmd += ["-movflags", "+faststart"]
    cmd.append(str(output))
    return [cmd]


# --------------------------------------------------------------------------- 抽取页


def build_extract_stream(
    source: Path,
    output: Path,
    stream_index: int,
    *,
    overwrite: bool = False,
) -> List[List[str]]:
    """按轨道索引无损抽流。"""
    cmd = [
        ffmpeg_exe(),
        "-hide_banner",
        "-y" if overwrite else "-n",
        "-i",
        str(source),
        "-map",
        f"0:{stream_index}",
        "-c",
        "copy",
        str(output),
    ]
    return [cmd]


def stream_extension(codec_name: str, codec_type: str) -> str:
    """按编码器推断抽流后的文件扩展名。"""
    table = {
        "h264": ".h264",
        "hevc": ".h265",
        "vp9": ".vp9",
        "av1": ".av1",
        "mpeg4": ".m4v",
        "mpeg2video": ".m2v",
        "aac": ".aac",
        "mp3": ".mp3",
        "ac3": ".ac3",
        "eac3": ".eac3",
        "flac": ".flac",
        "alac": ".m4a",
        "opus": ".opus",
        "vorbis": ".ogg",
        "pcm_s16le": ".wav",
        "pcm_s24le": ".wav",
        "ass": ".ass",
        "ssa": ".ssa",
        "subrip": ".srt",
        "mov_text": ".srt",
        "webvtt": ".vtt",
    }
    if codec_name in table:
        return table[codec_name]
    return {"video": ".bin", "audio": ".bin", "subtitle": ".srt"}.get(codec_type, ".bin")


# --------------------------------------------------------------------------- 字幕页


def build_subtitle_embed(
    source: Path,
    subtitle: Path,
    output: Path,
    *,
    language: str = "chi",
    overwrite: bool = False,
) -> List[List[str]]:
    """把外挂字幕封装进容器。"""
    cmd = [
        ffmpeg_exe(),
        "-hide_banner",
        "-y" if overwrite else "-n",
        "-i",
        str(source),
        "-i",
        str(subtitle),
        "-map",
        "0",
        "-map",
        "1:0",
        "-c",
        "copy",
        "-c:s",
        _subtitle_codec(output.suffix),
        "-metadata:s:s:0",
        f"language={language}",
    ]
    if output.suffix.lower() == ".mp4":
        cmd += ["-movflags", "+faststart"]
    cmd.append(str(output))
    return [cmd]


def build_subtitle_export(
    source: Path,
    output: Path,
    stream_index: int,
    *,
    overwrite: bool = False,
) -> List[List[str]]:
    """导出某条字幕轨。"""
    cmd = [
        ffmpeg_exe(),
        "-hide_banner",
        "-y" if overwrite else "-n",
        "-i",
        str(source),
        "-map",
        f"0:{stream_index}",
        str(output),
    ]
    return [cmd]


def build_tracks_keep(
    source: Path,
    output: Path,
    keep: List[str],
    *,
    overwrite: bool = False,
) -> List[List[str]]:
    """只保留指定轨道（keep 为 0:v:0 形式的映射）。"""
    cmd = [ffmpeg_exe(), "-hide_banner", "-y" if overwrite else "-n", "-i", str(source)]
    for mapping in keep:
        cmd += ["-map", mapping]
    cmd += ["-c", "copy"]
    if output.suffix.lower() == ".mp4":
        cmd += ["-movflags", "+faststart"]
    cmd.append(str(output))
    return [cmd]


def build_subtitle_remove(
    source: Path,
    output: Path,
    *,
    overwrite: bool = False,
) -> List[List[str]]:
    """移除全部字幕轨。"""
    cmd = [
        ffmpeg_exe(),
        "-hide_banner",
        "-y" if overwrite else "-n",
        "-i",
        str(source),
        "-map",
        "0",
        "-map",
        "-0:s",
        "-c",
        "copy",
        str(output),
    ]
    return [cmd]


# --------------------------------------------------------------------------- AVS


@dataclass
class AvsParams:
    """AVS 脚本生成参数。"""

    source: Path
    subtitle: Optional[Path] = None
    pad_left: int = 0
    pad_right: int = 0
    pad_top: int = 0
    pad_bottom: int = 0
    pad_color: str = "$000000"
    crop_left: int = 0
    crop_right: int = 0
    crop_top: int = 0
    crop_bottom: int = 0
    trim_start: float = 0.0
    trim_end: float = 0.0
    brightness: float = 0.0
    sharpen: float = 0.0
    denoise: bool = False
    fps: float = 0.0

    def script(self) -> str:
        lines: List[str] = []
        lines.append(f'LoadPlugin("ffms2.dll")')
        lines.append(f'FFVideoSource("{self.source}")')
        if self.fps:
            lines.append(f"ConvertToYV12().AssumeFPS({self.fps:g})")
        if any((self.crop_left, self.crop_right, self.crop_top, self.crop_bottom)):
            lines.append(
                f"Crop({self.crop_left},{self.crop_top},-{self.crop_right},-{self.crop_bottom})"
            )
        if any((self.pad_left, self.pad_right, self.pad_top, self.pad_bottom)):
            lines.append(
                f"AddBorders({self.pad_left},{self.pad_top},{self.pad_right},{self.pad_bottom},{self.pad_color})"
            )
        if self.trim_end > self.trim_start:
            lines.append(f"Trim({int(self.trim_start * 25)},{int(self.trim_end * 25)})")
        if self.brightness:
            lines.append(f"Tweak(bright={self.brightness:g})")
        if self.sharpen:
            lines.append(f"Sharpen({self.sharpen:g})")
        if self.denoise:
            lines.append("hqdn3d()")
        if self.subtitle:
            lines.append(f'TextSub("{self.subtitle}")')
        return "\n".join(lines) + "\n"

    def ffmpeg_filters(self) -> List[str]:
        """等价的 FFmpeg 滤镜链（没有 AviSynth 时也能跑）。"""
        chain: List[str] = []
        if any((self.crop_left, self.crop_right, self.crop_top, self.crop_bottom)):
            w = f"iw-{self.crop_left}-{self.crop_right}"
            h = f"ih-{self.crop_top}-{self.crop_bottom}"
            chain.append(f"crop={w}:{h}:{self.crop_left}:{self.crop_top}")
        if any((self.pad_left, self.pad_right, self.pad_top, self.pad_bottom)):
            color = self.pad_color.replace("$", "0x")
            chain.append(
                f"pad=iw+{self.pad_left + self.pad_right}:ih+{self.pad_top + self.pad_bottom}:"
                f"{self.pad_left}:{self.pad_top}:color={color}"
            )
        if self.fps:
            chain.append(f"fps={self.fps:g}")
        if self.brightness:
            chain.append(f"eq=brightness={self.brightness / 100:g}")
        if self.sharpen:
            chain.append(f"unsharp=5:5:{self.sharpen:g}")
        if self.denoise:
            chain.append("hqdn3d")
        if self.subtitle:
            path = escape_filter_path(self.subtitle)
            if self.subtitle.suffix.lower() in (".ass", ".ssa"):
                chain.append(f"ass='{path}'")
            else:
                chain.append(f"subtitles='{path}'")
        return chain


def build_avs_render(
    source: Path,
    output: Path,
    params: AvsParams,
    *,
    video: Optional[VideoParams] = None,
    overwrite: bool = False,
) -> List[List[str]]:
    """用 FFmpeg 滤镜等价实现 AVS 参数（不依赖 AviSynth）。"""
    vp = video or VideoParams()
    chain = params.ffmpeg_filters()
    cmd = [ffmpeg_exe(), "-hide_banner", "-y" if overwrite else "-n"]
    if params.trim_start > 0:
        cmd += ["-ss", f"{params.trim_start:.3f}"]
    cmd += ["-i", str(source)]
    if params.trim_end > params.trim_start:
        cmd += ["-to", f"{params.trim_end:.3f}"]
    if chain:
        cmd += ["-vf", ",".join(chain)]
    cmd += ["-c:v", vp.encoder, *vp._encoder_args()]
    cmd += ["-c:a", "copy"]
    cmd.append(str(output))
    return [cmd]


# --------------------------------------------------------------------------- 汇总


def describe(params: VideoParams) -> List[Tuple[str, str]]:
    """导出前确认用的参数摘要。"""
    rows: List[Tuple[str, str]] = []
    rows.append(("编码器", params.encoder))
    mode = {"crf": "CRF", "2pass": "2Pass", "custom": "自定义"}.get(params.rate_mode, params.rate_mode)
    if params.rate_mode == "crf":
        rows.append((mode, f"{params.crf:g}"))
    elif params.rate_mode == "2pass":
        rows.append((mode, f"{params.bitrate} kbps"))
    else:
        rows.append((mode, params.custom_args or "（未填写）"))
    if params.preset:
        rows.append(("preset", params.preset))
    if params.tune:
        rows.append(("tune", params.tune))
    if params.profile:
        rows.append(("profile", params.profile))
    if params.level:
        rows.append(("level", params.level))
    if params.keep_size:
        rows.append(("分辨率", "保持原分辨率"))
    else:
        rows.append(("分辨率", f"{params.width or '自动'}x{params.height or '自动'}"))
    if params.fps:
        rows.append(("帧率", f"{params.fps:g}"))
    if params.pix_fmt:
        rows.append(("像素格式", params.pix_fmt))
    audio = {"copy": "复制音频流", "encode": "压制音频", "none": "无音频流"}.get(params.audio_mode, params.audio_mode)
    if params.audio_mode == "encode":
        audio = f"{audio}（{params.audio.codec} {params.audio.bitrate}kbps）"
    rows.append(("音频", audio))
    if params.start_frame or params.frame_count:
        rows.append(("帧范围", f"起始 {params.start_frame} / 帧数 {params.frame_count}"))
    if abs(params.speed - 1.0) > 1e-6:
        rows.append(("变速", f"{params.speed:g}x"))
    if params.subtitle_mode != "none" and params.subtitle_path:
        mode = "封装字幕" if params.subtitle_mode == "embed" else "烧录字幕"
        rows.append((mode, params.subtitle_path.name))
    if params.extra_args:
        rows.append(("附加参数", params.extra_args))
    rows.append(("输出格式", params.container))
    return rows


def _unused_regex_guard() -> None:
    """占位，保持 re 导入被使用（避免静态检查误报）。"""
    _ = re.compile(r"^$")
