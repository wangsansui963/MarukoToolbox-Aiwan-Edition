"""端到端验证：用真实 FFmpeg 跑通各类命令构建器。"""

from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from aiwan.core import builder  # noqa: E402
from aiwan.core.probe import probe  # noqa: E402
from aiwan.core.queue import Job, TaskQueue  # noqa: E402

SAMPLE = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "build/e2e/sample.mp4")
OUT = SAMPLE.parent / "out"
OUT.mkdir(parents=True, exist_ok=True)

PASSED = 0
FAILED = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global PASSED, FAILED
    if ok:
        PASSED += 1
        print(f"  [OK] {name}")
    else:
        FAILED += 1
        print(f"  [FAIL] {name} {detail}")


def run_jobs(jobs, concurrency: int = 3) -> None:
    queue = TaskQueue(concurrency)
    queue.add_many(jobs)
    queue.start()
    deadline = time.time() + 300
    while queue.active_count() and time.time() < deadline:
        time.sleep(0.2)
    queue.stop()
    for job in jobs:
        if job.status != "done":
            print(f"    日志尾部:\n{job.log[-1500:]}")
        check(job.title, job.status == "done", f"status={job.status} err={job.error}")


def main() -> int:
    print(f"样本: {SAMPLE}")
    info = probe(SAMPLE)
    check("探测样本", info.duration > 0 and info.has_video and info.has_audio, info.format_name)
    print(f"  时长 {info.duration:.2f}s，轨道 {len(info.streams)}，徽标 {info.badges()}")

    jobs = []

    # 1. CRF 压制
    vp = builder.VideoParams(encoder="libx264", rate_mode="crf", crf=28, preset="veryfast", audio_mode="encode")
    jobs.append(Job("CRF 压制", vp.build(SAMPLE, OUT / "crf.mp4", info), OUT / "crf.mp4", duration=info.duration))

    # 2. 2Pass
    vp2 = builder.VideoParams(encoder="libx264", rate_mode="2pass", bitrate=800, preset="ultrafast", audio_mode="copy")
    jobs.append(Job("2Pass 压制", vp2.build(SAMPLE, OUT / "2pass.mp4", info), OUT / "2pass.mp4", duration=info.duration))

    # 3. 缩放 + 帧率 + 变速
    vp3 = builder.VideoParams(
        encoder="libx264", crf=30, preset="ultrafast", keep_size=False, width=640, height=360, fps=24, speed=1.5
    )
    jobs.append(Job("缩放变速", vp3.build(SAMPLE, OUT / "scaled.mp4", info), OUT / "scaled.mp4", duration=info.duration))

    # 4. H.265
    vp4 = builder.VideoParams(encoder="libx265", crf=32, preset="ultrafast", audio_mode="copy")
    jobs.append(Job("H.265 压制", vp4.build(SAMPLE, OUT / "hevc.mp4", info), OUT / "hevc.mp4", duration=info.duration))

    # 5. 无损截取 + 精确截取
    jobs.append(Job("无损截取", builder.build_trim(SAMPLE, OUT / "cut.mp4", "00:00:01", "00:00:03"), OUT / "cut.mp4", duration=2))
    jobs.append(
        Job(
            "精确截取",
            builder.build_trim(
                SAMPLE, OUT / "cut_acc.mp4", "00:00:01", "00:00:03", accurate=True,
                params=builder.VideoParams(crf=26, preset="ultrafast", audio_mode="copy"),
            ),
            OUT / "cut_acc.mp4",
            duration=2,
        )
    )

    # 6. 旋转
    jobs.append(
        Job(
            "旋转 90°",
            builder.build_rotate(SAMPLE, OUT / "rot.mp4", "clock", params=builder.VideoParams(crf=30, preset="ultrafast")),
            OUT / "rot.mp4",
            duration=info.duration,
        )
    )

    # 7. 分离音视频
    jobs.append(
        Job(
            "分离音视频",
            builder.build_split(SAMPLE, OUT / "v.mp4", OUT / "a.m4a"),
            OUT / "v.mp4",
            duration=info.duration,
        )
    )

    # 8. 截图
    jobs.append(Job("截图", builder.build_screenshot(SAMPLE, OUT / "shot.png", "00:00:02"), OUT / "shot.png"))

    # 9. 音频转码 / 抽取
    jobs.append(
        Job(
            "音频转码 MP3",
            builder.build_audio_transcode(SAMPLE, OUT / "audio.mp3", builder.AudioParams(codec="libmp3lame", bitrate=192)),
            OUT / "audio.mp3",
            duration=info.duration,
        )
    )
    jobs.append(
        Job(
            "抽取音轨",
            builder.build_audio_extract(SAMPLE, OUT / "extract.m4a", copy=True),
            OUT / "extract.m4a",
            duration=info.duration,
        )
    )

    # 10. 封装 / 换容器 / 替换音轨
    jobs.append(Job("换容器 mkv", builder.build_remux(SAMPLE, OUT / "remux.mkv"), OUT / "remux.mkv", duration=info.duration))
    jobs.append(
        Job(
            "替换音轨",
            builder.build_replace_audio(SAMPLE, OUT / "audio.mp3", OUT / "newaudio.mp4"),
            OUT / "newaudio.mp4",
            duration=info.duration,
        )
    )

    # 11. 抽流
    jobs.append(
        Job("抽取视频流", builder.build_extract_stream(SAMPLE, OUT / "stream.h264", 0), OUT / "stream.h264")
    )

    # 12. 字幕
    sub = OUT / "test.ass"
    sub.write_text(
        "[Script Info]\nScriptType: v4.00+\n\n[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        "Style: Default,Arial,32,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,2,0,2,10,10,10,1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        "Dialogue: 0,0:00:00.00,0:00:05.00,Default,,0,0,0,,小丸工具箱爱丸版\n",
        encoding="utf-8",
    )
    jobs.append(
        Job(
            "封装字幕",
            builder.build_subtitle_embed(SAMPLE, sub, OUT / "subbed.mkv"),
            OUT / "subbed.mkv",
            duration=info.duration,
        )
    )
    jobs.append(Job("移除字幕", builder.build_subtitle_remove(SAMPLE, OUT / "nosub.mp4"), OUT / "nosub.mp4", duration=info.duration))

    # 13. 烧录字幕
    vp5 = builder.VideoParams(
        encoder="libx264", crf=30, preset="ultrafast", subtitle_path=sub, subtitle_mode="burn", audio_mode="copy"
    )
    jobs.append(Job("烧录字幕", vp5.build(SAMPLE, OUT / "burn.mp4", info), OUT / "burn.mp4", duration=info.duration))

    # 14. AVS 等价滤镜
    avs = builder.AvsParams(source=SAMPLE, crop_left=20, crop_top=20, pad_left=10, fps=25, sharpen=0.4)
    jobs.append(
        Job(
            "AVS 滤镜压制",
            builder.build_avs_render(SAMPLE, OUT / "avs.mp4", avs, video=builder.VideoParams(crf=30, preset="ultrafast")),
            OUT / "avs.mp4",
            duration=info.duration,
        )
    )

    # 15. 一图流（依赖前面的截图与音频产物，放到第二阶段）
    late_jobs = [
        Job(
            "一图流",
            builder.build_oneshot(OUT / "shot.png", OUT / "audio.mp3", OUT / "oneshot.mp4", duration=3.0, crf=30),
            OUT / "oneshot.mp4",
            duration=3.0,
        ),
        Job(
            "音频合并",
            builder.build_audio_merge(
                [OUT / "audio.mp3", OUT / "audio.mp3"],
                OUT / "merged.mp3",
                params=builder.AudioParams(codec="libmp3lame", bitrate=192),
            ),
            OUT / "merged.mp3",
            duration=info.duration * 2,
        ),
    ]

    print(f"\n共 {len(jobs)} 个任务待执行")
    run_jobs(jobs)
    print("\n== 第二阶段（依赖前置产物） ==")
    run_jobs(late_jobs)
    jobs = jobs + late_jobs

    # 校验产物
    print("\n== 产物校验 ==")
    for path in sorted(OUT.iterdir()):
        if path.suffix in (".mp4", ".mkv", ".m4a", ".mp3", ".h264"):
            try:
                meta = probe(path)
                check(f"{path.name}", meta.size > 0, "size=0")
            except Exception as exc:
                # 裸流无法探测属正常
                if path.suffix == ".h264":
                    check(f"{path.name}（裸流）", path.stat().st_size > 0)
                else:
                    check(f"{path.name}", False, str(exc))
        elif path.suffix == ".png":
            check(f"{path.name}", path.stat().st_size > 1000, str(path.stat().st_size))

    # 体积对比
    crf_out = OUT / "crf.mp4"
    if crf_out.exists():
        ratio = crf_out.stat().st_size / SAMPLE.stat().st_size * 100
        print(f"\nCRF28 体积比: {ratio:.1f}%（原始 {SAMPLE.stat().st_size} → {crf_out.stat().st_size}）")

    print(f"\n通过 {PASSED} 项，失败 {FAILED} 项")
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
