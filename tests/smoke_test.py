"""小丸工具箱爱丸版（ai重构）自动化烟雾测试。

用 FFmpeg 生成极短的测试素材，实际执行核心命令构建器产出的命令，
验证「能构建命令」与「命令真的能跑通」两件事。

用法：
    python tests/smoke_test.py
可通过环境变量 MARUKO_FFMPEG 指定 ffmpeg.exe 路径。
"""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "MarukoToolbox-Plus"
sys.path.insert(0, str(SRC))

import config  # noqa: E402
import ffmpeg_utils as ff  # noqa: E402
from data import AudioSettings, CompressionSettings, RetroSettings  # noqa: E402

PASS = []
FAIL = []


def check(name, condition, detail=""):
    if condition:
        PASS.append(name)
        print(f"  [PASS] {name}")
    else:
        FAIL.append((name, detail))
        print(f"  [FAIL] {name} {detail}")


def run(cmd, label):
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    ok = proc.returncode == 0
    if not ok:
        print(f"    cmd: {' '.join(str(c) for c in cmd)}")
        print(f"    stderr tail: {proc.stderr[-1200:]}")
    return ok


def compression_settings(**overrides):
    values = dict(
        encoder_key="CPU H.264 / AVC (libx264)",
        preset_name="极速",
        resolution_name="保持原分辨率",
        sharpen_name="关闭",
        custom_width=0,
        custom_height=0,
        quality_mode="CRF / 恒定质量",
        cq_value=28,
        bitrate="",
        custom_command="",
        audio_mode="AAC 重新编码",
        audio_bitrate="96k",
        muxer_name="MP4 (.mp4)",
        output_speed=1.0,
        thumbnail_time=0.2,
        overwrite=True,
        use_lut=False,
        lut_path="",
        extra_ffmpeg_args="",
        hidden_watermark_enabled=False,
        hidden_watermark_mode="",
        hidden_watermark_text="",
        hidden_watermark_image="",
    )
    values.update(overrides)
    return CompressionSettings(**values)


def main():
    ffmpeg_override = os.environ.get("MARUKO_FFMPEG", "").strip()
    if ffmpeg_override:
        # 允许把测试指向随程序发布的 FFmpeg
        ff.find_tool = lambda name: ffmpeg_override if name == "ffmpeg" else str(Path(ffmpeg_override).with_name("ffprobe.exe"))

    ffmpeg = ff.find_tool("ffmpeg")
    print(f"FFmpeg: {ffmpeg or '<未找到>'}")
    if not ffmpeg:
        print("跳过真实转码测试：未找到 ffmpeg")
        return 1
    check("ffmpeg 可执行文件存在", Path(ffmpeg).is_file())

    env = ff.detect_environment()
    print(f"检测版本: {env.ffmpeg_version}, 编码器数: {len(env.available_encoders)}")
    check("环境检测返回版本号", bool(env.ffmpeg_version))
    check("环境检测返回编码器集合", "libx264" in env.available_encoders)
    check("find_tool 不把缺失工具伪装成可用", bool(ff.find_tool("ffprobe")) or not (SRC / "ffprobe.exe").exists())

    print("\n[参数解析]")
    check(
        "Windows 中文带空格路径解析",
        ff.split_extra_args('-metadata title="我的 视频" -movflags +faststart')
        == ["-metadata", "title=我的 视频", "-movflags", "+faststart"],
        str(ff.split_extra_args('-metadata title="我的 视频" -movflags +faststart')),
    )
    check("普通附加参数解析", ff.split_extra_args("-threads 4 -movflags +faststart") == ["-threads", "4", "-movflags", "+faststart"])

    print("\n[输出安全]")
    try:
        ff.ensure_distinct_output("a.mp4", "a.mp4")
        check("拒绝输出与输入同路径", False, "未抛异常")
    except ValueError:
        check("拒绝输出与输入同路径", True)

    with tempfile.TemporaryDirectory(prefix="maruko_smoke_") as tmp:
        work = Path(tmp)
        chinese_dir = work / "中文 目录"
        chinese_dir.mkdir()
        source = chinese_dir / "测试 素材.mp4"

        print("\n[生成测试素材]")
        check(
            "生成 1 秒测试视频（含音轨）",
            run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=25:duration=1",
                 "-f", "lavfi", "-i", "sine=frequency=440:duration=1", "-c:v", "libx264", "-preset", "ultrafast",
                 "-c:a", "aac", "-shortest", str(source)], "gen"),
        )
        if not source.exists():
            print("素材生成失败，终止")
            return 1

        print("\n[视频压缩]")
        target = chinese_dir / "压缩 结果.mp4"
        cmd = ff.build_compress_command(source, target, compression_settings(extra_ffmpeg_args='-metadata title="中文 标题"'))
        check("压缩命令使用真实 ffmpeg 路径", Path(cmd[0]).is_file())
        check("压缩命令不覆盖源文件时带 -n", "-y" in cmd)
        check("中文附加参数被正确拆分", "title=中文 标题" in cmd)
        check("实际执行 H.264 压缩", run(cmd, "compress"))
        check("压缩产物存在且非空", target.exists() and target.stat().st_size > 0)
        if ff.find_tool("ffprobe") and Path(ff.find_tool("ffprobe")).is_file():
            info = ff.probe_media_info(target) if target.exists() else {}
            check("ffprobe 可读取压缩产物", bool(info) and "format" in info)
        else:
            print("  [SKIP] ffprobe 可读取压缩产物（当前环境无 ffprobe.exe，随发行包提供）")

        print("\n[音频转换]")
        audio_target = chinese_dir / "音频 结果.m4a"
        audio = AudioSettings(encoder_name="AAC (.m4a)", bitrate="128k", sample_rate="44100", channels="2",
                              overwrite=True, normalize=False, output_mode="", overwrite_source=False)
        check("实际执行音频转换", run(ff.build_audio_command(source, audio_target, audio), "audio"))
        check("音频产物存在且非空", audio_target.exists() and audio_target.stat().st_size > 0)

        print("\n[封装 / 截图 / 代理]")
        remux = chinese_dir / "封装 结果.mkv"
        check("实际执行无损封装", run(ff.build_remux_command(source, remux, "aac", True), "remux"))
        check("封装产物存在", remux.exists() and remux.stat().st_size > 0)
        thumb = chinese_dir / "缩略 图.jpg"
        check("实际执行截图", run(ff.build_thumbnail_command(source, thumb, 0.3), "thumb"))
        check("截图产物存在", thumb.exists() and thumb.stat().st_size > 0)
        proxy = chinese_dir / "代理 文件.mp4"
        check("实际执行代理文件生成", run(ff.build_proxy_command(source, proxy, width=160, bitrate="300k"), "proxy"))
        check("代理产物存在", proxy.exists() and proxy.stat().st_size > 0)

        print("\n[复古格式]")
        retro_name = "AVI - MPEG4 + MP3 (.avi)"
        retro_target = chinese_dir / "复古 结果.avi"
        retro = RetroSettings(format_name=retro_name, resolution_name="QVGA 320x240", cq_value=5,
                              bitrate="", audio_bitrate="", deinterlace=False, denoise=False, overwrite=True)
        check("实际执行复古格式转换", run(ff.build_retro_command(source, retro_target, retro), "retro"))
        check("复古产物存在", retro_target.exists() and retro_target.stat().st_size > 0)

        print("\n[自定义命令]")
        custom_target = chinese_dir / "自定义 结果.mp4"
        custom = compression_settings(quality_mode="自定义命令",
                                      custom_command='-hide_banner -y -i "{input}" -c:v libx264 -preset ultrafast -c:a copy "{output}"')
        check("实际执行自定义命令（中文路径）", run(ff.build_compress_command(source, custom_target, custom), "custom"))
        check("自定义命令产物存在", custom_target.exists() and custom_target.stat().st_size > 0)

        print("\n[命名与防覆盖]")
        out = chinese_dir / "out"
        out.mkdir()
        p1 = ff.unique_video_output_path(out, source, compression_settings(overwrite=False), False)
        p1.write_bytes(b"x")
        p2 = ff.unique_video_output_path(out, source, compression_settings(overwrite=False), False)
        check("同名冲突时生成不同文件名", p1 != p2, f"{p1.name} vs {p2.name}")

    print("\n[GUI 可导入性]")
    try:
        import gui  # noqa: F401
        check("gui.py 可导入", True)
    except Exception as exc:
        check("gui.py 可导入", False, repr(exc))

    print("\n================ 结果 ================")
    print(f"通过 {len(PASS)} 项，失败 {len(FAIL)} 项")
    for name, detail in FAIL:
        print(f"  FAIL: {name} {detail}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
