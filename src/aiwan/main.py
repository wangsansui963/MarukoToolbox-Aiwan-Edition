"""程序入口。"""

from __future__ import annotations

import sys


def main() -> int:
    """启动小丸工具箱爱丸版。"""
    try:
        from .ui.app import run
    except ImportError as exc:  # 缺少 tkinter 等依赖时给出明确提示
        print(f"启动失败：{exc}", file=sys.stderr)
        print("请确认 Python 安装包含 tkinter（Windows 官方安装包默认包含）。", file=sys.stderr)
        return 1
    return run()


if __name__ == "__main__":
    raise SystemExit(main())
