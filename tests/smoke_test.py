"""冒烟测试：验证核心层命令构建、预设、队列与 UI 构建。

运行：``PYTHONPATH=src python tests/smoke_test.py``
"""

from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from aiwan import APP_NAME, VERSION  # noqa: E402
from aiwan.core import builder, paths, presets  # noqa: E402
from aiwan.core.config import Config  # noqa: E402
from aiwan.core.ffmpeg import get_ffmpeg  # noqa: E402
from aiwan.core.i18n import LANGUAGES, Translator  # noqa: E402
from aiwan.core.probe import format_duration, format_size  # noqa: E402
from aiwan.core.queue import STATUS_DONE, Job, TaskQueue  # noqa: E402
from aiwan.core.runner import format_command  # noqa: E402

PASSED = 0
FAILED = 0


def check(name: str, condition: bool, detail: str = "") -> None:
    global PASSED, FAILED
    if condition:
        PASSED += 1
        print(f"  [OK] {name}")
    else:
        FAILED += 1
        print(f"  [FAIL] {name} {detail}")


def section(title: str) -> None:
    print(f"\n== {title} ==")


# --------------------------------------------------------------------------- 基础


def test_basics() -> None:
    section("基础")
    check("应用名", APP_NAME == "小丸工具箱爱丸版（ai重构）", APP_NAME)
    check("版本号", VERSION.count(".") == 2, VERSION)
    check("路径解析", paths.data_dir().exists())
    check("默认输出目录", paths.default_output_dir().exists())

    for lang in LANGUAGES:
        t = Translator(lang)
        check(f"i18n {lang}", t("app.title") != "", t("app.title"))
    check("i18n 缺键回退", Translator("en")("no.such.key") == "no.such.key")

    check("时长格式化", format_duration(3661) == "01:01:01", format_duration(3661))
    check("大小格式化", format_size(1536) == "1.50 KB", format_size(1536))


def test_config() -> None:
    section("配置")
    with tempfile.TemporaryDirectory() as tmp:
        cfg = Config(Path(tmp) / "settings.json")
        check("默认值", cfg.get("theme") == "light")
        cfg.set("theme", "dark")
        check("写入", cfg.get("theme") == "dark")
        cfg2 = Config(Path(tmp) / "settings.json")
        check("持久化", cfg2.get("theme") == "dark")
        cfg2.reset()
        check("重置", cfg2.get("theme") == "light")
        check("未知键返回默认", cfg2.get("nope", "fallback") == "fallback")


# --------------------------------------------------------------------------- 命令构建


def test_builder() -> None:
    section("命令构建")
    src = Path("C:/tmp/sample.mp4")
    out = Path("C:/tmp/out.mp4")

    vp = builder.VideoParams()
    steps = vp.build(src, out, None)
    check("CRF 单条命令", len(steps) == 1, str(len(steps)))
    cmd = steps[0]
    check("含编码器", "-c:v" in cmd and "libx264" in cmd)
    check("含 CRF", "-crf" in cmd)
    check("含输出", str(out) in cmd)

    vp2 = builder.VideoParams(rate_mode="2pass", bitrate=6000)
    steps2 = vp2.build(src, out, None)
    check("2Pass 两条命令", len(steps2) == 2, str(len(steps2)))
    check("pass1 丢弃输出", "-f" in steps2[0] and "null" in steps2[0])
    check("pass2 标记", "-pass" in steps2[1])

    vp3 = builder.VideoParams(encoder="h264_nvenc", crf=20)
    check("NVENC 用 cq", "-cq" in vp3._rate_args(), str(vp3._rate_args()))
    vp4 = builder.VideoParams(encoder="h264_amf", crf=20)
    check("AMF 用 qp", "-qp_i" in vp4._rate_args(), str(vp4._rate_args()))
    vp5 = builder.VideoParams(encoder="h264_qsv", crf=20)
    check("QSV 用 global_quality", "-global_quality" in vp5._rate_args(), str(vp5._rate_args()))

    vp6 = builder.VideoParams(keep_size=False, width=1280, height=720, fps=30, speed=2.0)
    filters = vp6.video_filters(None)
    check("缩放滤镜", any(f.startswith("scale=") for f in filters), str(filters))
    check("帧率滤镜", any(f.startswith("fps=") for f in filters), str(filters))
    check("变速滤镜", any(f.startswith("setpts=") for f in filters), str(filters))
    check("音频变速链", len(vp6.audio_filters()) > 0, str(vp6.audio_filters()))

    vp7 = builder.VideoParams(audio_mode="none")
    check("无音频", "-an" in vp7.build(src, out, None)[0])
    vp8 = builder.VideoParams(audio_mode="copy")
    check("复制音频", "copy" in vp8.build(src, out, None)[0])

    vp9 = builder.VideoParams(start_frame=100, frame_count=50)
    f9 = vp9.video_filters(None)
    check("帧范围裁剪", any("trim=start_frame=100:end_frame=150" in f for f in f9), str(f9))

    check("偶数取整", builder.even(1081) == 1080, str(builder.even(1081)))
    check("唯一路径", builder.unique_path(Path(tempfile.gettempdir()) / "no_such_file_xyz.mp4").name == "no_such_file_xyz.mp4")
    check("命令文本", "ffmpeg" in format_command(cmd).lower())

    rows = builder.describe(vp)
    check("参数摘要", any(k == "编码器" for k, _ in rows), str(rows[:2]))

    # 音频
    ap = builder.AudioParams(codec="libmp3lame", bitrate=192)
    a_steps = builder.build_audio_transcode(src, Path("C:/tmp/a.mp3"), ap, reverse=True)
    check("音频转码", "-af" in a_steps[0] and "areverse" in a_steps[0][a_steps[0].index("-af") + 1])
    check("音频码率", "-b:a" in a_steps[0])

    flac = builder.AudioParams(codec="flac")
    check("无损不设码率", "-b:a" not in flac.args(), str(flac.args()))

    # 常用
    trim = builder.build_trim(src, out, "00:00:10", "00:00:20")
    check("无损截取", "-c" in trim[0] and "copy" in trim[0])
    trim2 = builder.build_trim(src, out, "00:00:10", "00:00:20", accurate=True)
    check("精确截取重编码", "-c:v" in trim2[0])

    check("旋转模式表", len(builder.ROTATE_FILTERS) >= 6)
    rot = builder.build_rotate(src, out, "clock")
    check("旋转滤镜", "transpose=1" in rot[0][rot[0].index("-vf") + 1])

    split = builder.build_split(src, Path("C:/tmp/v.mp4"), Path("C:/tmp/a.m4a"))
    check("分离两条命令", len(split) == 2)

    oneshot = builder.build_oneshot(Path("C:/tmp/i.png"), Path("C:/tmp/a.mp3"), out, duration=10.0)
    check("一图流 loop", "-loop" in oneshot[0])

    shot = builder.build_screenshot(src, Path("C:/tmp/s.png"), "00:00:05")
    check("截图单帧", "-frames:v" in shot[0])

    # 封装 / 抽取 / 字幕
    check("封装", "-map" in builder.build_mux(src, Path("C:/tmp/a.m4a"), out)[0])
    check("换容器", "copy" in builder.build_remux(src, Path("C:/tmp/o.mkv"))[0])
    check("替换音轨", "copy" in builder.build_replace_audio(src, Path("C:/tmp/a.m4a"), out)[0])
    check("抽流", "0:2" in builder.build_extract_stream(src, out, 2)[0])
    check("扩展名推断", builder.stream_extension("h264", "video") == ".h264")
    check("扩展名兜底", builder.stream_extension("unknown", "audio") == ".bin")
    check("封装字幕", "-c:s" in builder.build_subtitle_embed(src, Path("C:/tmp/s.ass"), out)[0])
    check("导出字幕", "0:3" in builder.build_subtitle_export(src, out, 3)[0])
    check("移除字幕", "-0:s" in builder.build_subtitle_remove(src, out)[0])
    check("轨道筛选", "-map" in builder.build_tracks_keep(src, out, ["0:v:0"])[0])

    # AVS
    avs = builder.AvsParams(source=src, crop_left=10, crop_top=10, pad_left=20, fps=25, brightness=10, sharpen=0.5, denoise=True)
    script = avs.script()
    check("AVS 脚本", "FFVideoSource" in script and "Crop" in script and "AddBorders" in script)
    chain = avs.ffmpeg_filters()
    check("AVS 等价滤镜", any(c.startswith("crop=") for c in chain) and any(c.startswith("pad=") for c in chain), str(chain))
    avs_steps = builder.build_avs_render(src, out, avs)
    check("AVS 压制命令", "-vf" in avs_steps[0])


# --------------------------------------------------------------------------- 预设


def test_presets() -> None:
    section("预设")
    with tempfile.TemporaryDirectory() as tmp:
        store = presets.PresetStore(Path(tmp))
        names = store.names(presets.VIDEO)
        check("内置视频预设", len(names) >= 8, str(len(names)))
        check("内置音频预设", len(store.names(presets.AUDIO)) >= 5)

        params = store.video_params("高画质")
        check("载入预设", params.encoder == "libx264" and params.crf == 18.0, f"{params.encoder} {params.crf}")

        ok = store.save(presets.VIDEO, "我的预设", {"encoder": "libx265", "crf": 26.0, "bogus": 1})
        check("保存预设", ok)
        check("保存后可见", "我的预设" in store.names(presets.VIDEO))
        loaded = store.video_params("我的预设")
        check("读回预设", loaded.encoder == "libx265" and loaded.crf == 26.0)
        check("过滤非法字段", not hasattr(loaded, "bogus"))
        check("删除用户预设", store.delete(presets.VIDEO, "我的预设"))
        check("内置不可删", not store.delete(presets.VIDEO, "高画质"))

        audio = store.audio_params("MP3 320k")
        check("音频预设", audio.codec == "libmp3lame" and audio.bitrate == 320)


# --------------------------------------------------------------------------- FFmpeg


def test_ffmpeg() -> None:
    section("FFmpeg")
    ff = get_ffmpeg()
    check("ffmpeg 可用", ff.available(), f"{ff.ffmpeg} / {ff.ffprobe}")
    if not ff.available():
        return
    ver = ff.version()
    check("版本 >= 4.0", ff.is_new_enough(), str(ver))
    check("版本文本", "ffmpeg version" in ff.version_text().lower(), ff.version_text()[:60])
    video = ff.video_encoders()
    check("视频编码器", len(video) >= 3, str(len(video)))
    check("含 libx264", ff.has_encoder("libx264"))
    audio = ff.audio_encoders()
    check("音频编码器", len(audio) >= 3, str(len(audio)))
    check("含 aac", ff.has_encoder("aac"))
    check("描述文本", "FFmpeg" in ff.describe(), ff.describe())
    check("硬件加速列表", isinstance(ff.hwaccels(), list))
    check("复用器", len(ff.muxers()) > 0)
    ff.refresh()
    check("刷新后仍可用", ff.available())


# --------------------------------------------------------------------------- 队列


def test_queue() -> None:
    section("队列")
    sys_exe = "cmd" if sys.platform.startswith("win") else "/bin/echo"
    args = ["/c", "echo ok"] if sys.platform.startswith("win") else ["ok"]

    job = Job(title="测试任务", steps=[[sys_exe, *args]], output=Path("C:/tmp/out.txt"), duration=1.0)
    queue = TaskQueue(concurrency=2)
    updates = []
    queue.set_callbacks(on_update=lambda j: updates.append(j.status))
    queue.add(job)
    queue.start()
    deadline = time.time() + 20
    while job.is_active and time.time() < deadline:
        time.sleep(0.1)
    queue.stop()
    check("任务完成", job.status == STATUS_DONE, f"{job.status} {job.error}")
    check("进度回调", len(updates) > 0, str(len(updates)))
    check("命令文本", "echo" in job.command_text() or "ok" in job.command_text())
    check("摘要", "测试任务" in job.summary())

    # 取消
    cancel_job = Job(title="取消任务", steps=[[sys_exe, *args]], output=Path("C:/tmp/o2.txt"))
    queue2 = TaskQueue(concurrency=1)
    queue2.add(cancel_job)
    cancel_job.cancel()
    queue2.start()
    deadline = time.time() + 10
    while cancel_job.is_active and time.time() < deadline:
        time.sleep(0.1)
    queue2.stop()
    check("取消生效", not cancel_job.is_active)

    # 失败回退
    fail = Job(
        title="回退任务",
        steps=[[sys_exe, "/c", "exit 1"] if sys.platform.startswith("win") else ["/bin/false"]],
        output=Path("C:/tmp/o3.txt"),
        fallback_steps=[[sys_exe, *args]],
        fallback_title="回退版本",
    )
    queue3 = TaskQueue(concurrency=1)
    queue3.add(fail)
    queue3.start()
    deadline = time.time() + 20
    while fail.is_active and time.time() < deadline:
        time.sleep(0.1)
    queue3.stop()
    check("回退后成功", fail.status == STATUS_DONE and fail.used_fallback, f"{fail.status} fallback={fail.used_fallback}")

    # 队列操作
    q = TaskQueue()
    jobs = [Job(title=f"J{i}", steps=[[sys_exe, *args]], output=Path(f"C:/tmp/{i}.txt")) for i in range(3)]
    q.add_many(jobs)
    check("批量添加", len(q.jobs) == 3)
    check("移动", q.move(jobs[0].id, 1))
    check("移除", q.remove(jobs[2].id))
    check("活跃计数", q.active_count() == 2)
    check("清理已完成", q.clear_finished() == 0)
    q.set_concurrency(4)
    check("并发设置", q.concurrency == 4)


# --------------------------------------------------------------------------- UI


def test_ui() -> None:
    section("UI")
    try:
        import tkinter as tk
    except ImportError as exc:
        print(f"  [SKIP] tkinter 不可用: {exc}")
        return

    try:
        from aiwan.ui.app import App
    except Exception as exc:
        check("导入 UI", False, str(exc))
        return

    try:
        app = App()
    except tk.TclError as exc:
        print(f"  [SKIP] 无法创建窗口: {exc}")
        return
    except Exception as exc:
        check("创建主窗口", False, repr(exc))
        return

    try:
        check("创建主窗口", True)
        check("页面数量", len(app._pages) >= 10, str(len(app._pages)))
        for key in ("video", "audio", "common", "mux", "extract", "subtitle", "avs", "mediainfo", "tasks", "settings", "help"):
            check(f"页面 {key}", key in app._pages)

        for key in list(app._pages):
            app.show_page(key)
            app.update_idletasks()
        check("页面切换", app._current == "help")

        app.apply_appearance(theme="dark", language="zh_CN", scale="large")
        app.update_idletasks()
        check("暗色主题", app.theme.mode == "dark")
        app.apply_appearance(theme="light", language="zh_CN", scale="medium")
        check("主题还原", app.theme.mode == "light")

        page = app._pages["video"]
        params = page.collect_params()
        check("视频页参数", params.encoder == "libx264" and params.rate_mode == "crf", f"{params.encoder} {params.rate_mode}")
        steps = params.build(Path("C:/tmp/a.mp4"), Path("C:/tmp/b.mp4"), None)
        check("视频页生成命令", len(steps) >= 1)

        audio = app._pages["audio"]
        ap = audio.collect_params()
        check("音频页参数", ap.codec == "aac")

        store = presets.PresetStore()
        page._apply_preset_by_name = None  # noqa: SLF001
        _ = store
    finally:
        try:
            app.queue.stop()
            app.destroy()
        except Exception:
            pass


def main() -> int:
    print(f"{APP_NAME} v{VERSION} 冒烟测试")
    test_basics()
    test_config()
    test_builder()
    test_presets()
    test_ffmpeg()
    test_queue()
    test_ui()
    print(f"\n通过 {PASSED} 项，失败 {FAILED} 项")
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
