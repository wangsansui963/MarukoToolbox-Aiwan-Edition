"""UI 截图脚本：启动主窗口，逐页截图，用于视觉检查。"""

from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PIL import ImageGrab  # noqa: E402

from aiwan.ui.app import App  # noqa: E402

OUT = ROOT.parent / "build" / "shots"
OUT.mkdir(parents=True, exist_ok=True)


def capture(app: App, name: str) -> None:
    app.update_idletasks()
    app.update()
    time.sleep(0.35)
    app.update()
    # winfo_rooty() 指向窗口外框（含标题栏），需按内容区偏移裁剪
    offset = app.content.winfo_rooty() - app.winfo_rooty()
    x = app.winfo_rootx()
    y = app.winfo_rooty() + offset
    w = app.winfo_width()
    h = app.winfo_height() - offset
    img = ImageGrab.grab(bbox=(x, y, x + w, y + h))
    target = OUT / f"{name}.png"
    img.save(target)
    print("saved", target, img.size)


def main() -> int:
    app = App()
    app.geometry("1240x820+60+40")
    app.update()
    time.sleep(0.6)

    for key in ("video", "audio", "common", "mux", "extract", "subtitle", "avs", "mediainfo", "tasks", "settings", "help"):
        app.show_page(key)
        capture(app, key)

    # 暗色主题
    app.apply_appearance(theme="dark", language="zh_CN", scale="medium")
    app.show_page("video")
    capture(app, "video_dark")
    app.show_page("tasks")
    capture(app, "tasks_dark")

    app.queue.stop()
    app.destroy()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
