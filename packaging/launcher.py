"""PyInstaller 启动入口。"""

from __future__ import annotations

import sys

from aiwan.main import main

if __name__ == "__main__":
    sys.exit(main())
