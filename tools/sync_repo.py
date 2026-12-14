"""把 aiwan/ 的新源码同步到 repo/ 工作区（不推送）。"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

WS = Path(r"C:/Users/linguan/WorkBuddy/2026-12-14-16-52-31")
SRC = WS / "aiwan"
REPO = WS / "repo"

# 需要从仓库移除的旧内容
REMOVE = [
    "src/MarukoToolbox-Plus",
    "build_release.py",
    "publish_to_github.py",
    "release_to_github.py",
    "docs/README-爱丸版.md",
    "docs/THIRD-PARTY-NOTICES.md",
    "docs/release-notes-v2.0.0.md",
    "tests",
]

# 需要从 aiwan 复制到仓库的条目
COPY = [
    "README.md",
    "LICENSE",
    "THIRD-PARTY-NOTICES.md",
    "requirements.txt",
    ".gitignore",
    "src/aiwan",
    "tests",
    "packaging",
    "tools",
    "assets",
    "docs",
]

SKIP_DIRS = {"__pycache__", ".pytest_cache"}


def git(*args: str) -> str:
    result = subprocess.run(["git", *args], cwd=str(REPO), capture_output=True, text=True)
    if result.returncode != 0 and "did not match any files" not in result.stderr:
        print(f"  git {' '.join(args)} -> {result.returncode}\n{result.stderr.strip()}")
    return result.stdout


def copy_tree(src: Path, dst: Path) -> int:
    count = 0
    if src.is_file():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        return 1
    for item in src.rglob("*"):
        if any(part in SKIP_DIRS for part in item.parts):
            continue
        rel = item.relative_to(src)
        target = dst / rel
        if item.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target)
            count += 1
    return count


def main() -> int:
    print("== 1. 更新到远端最新 ==")
    git("fetch", "origin")
    git("checkout", "main")
    git("reset", "--hard", "origin/main")

    print("\n== 2. 移除旧内容 ==")
    for item in REMOVE:
        path = REPO / item
        if path.exists():
            out = git("rm", "-r", "--quiet", item)
            print(f"  removed {item} {out.strip()}")

    print("\n== 3. 复制新内容 ==")
    total = 0
    for item in COPY:
        src = SRC / item
        if not src.exists():
            print(f"  [skip] {item} 不存在")
            continue
        n = copy_tree(src, REPO / item)
        total += n
        print(f"  {item}: {n} 个文件")
    print(f"  合计 {total} 个文件")

    print("\n== 4. 暂存 ==")
    git("add", "-A")
    status = git("status", "--short")
    lines = [l for l in status.splitlines() if l.strip()]
    print(f"  变更 {len(lines)} 项")
    for line in lines[:80]:
        print("   ", line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
