import os
import sys
from pathlib import Path


def _set_tk_env():
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    tcl_dir = base / "tcl"
    for candidate in sorted(tcl_dir.glob("tk*"), reverse=True):
        if candidate.is_dir():
            os.environ["TK_LIBRARY"] = str(candidate)
            break
    for candidate in sorted(tcl_dir.glob("tcl*"), reverse=True):
        if candidate.is_dir():
            os.environ["TCL_LIBRARY"] = str(candidate)
            break
    # PyInstaller 6 会把 tcl/tk 数据放到 _tcl_data / _tk_data
    for env_name, dir_name in (("TCL_LIBRARY", "_tcl_data"), ("TK_LIBRARY", "_tk_data")):
        candidate = base / dir_name
        if env_name not in os.environ and candidate.is_dir():
            os.environ[env_name] = str(candidate)


_set_tk_env()
