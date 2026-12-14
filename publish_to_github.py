"""把「小丸工具箱爱丸版（ai重构）」发布到 GitHub 的本地辅助脚本。

用法（令牌仅通过环境变量传入，不落盘、不打印）：
    set GITHUB_PAT=<你的 GitHub Personal Access Token>
    runtime\\python\\python.exe publish_to_github.py

脚本会：
  1. 创建公开仓库（已存在则复用）；
  2. 用 GitHub Contents API 逐个推送源码、文档、构建脚本与小型二进制素材；
  3. 不上传 FFmpeg 可执行文件、dist/ 构建产物与运行时缓存。
"""

import base64
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src" / "MarukoToolbox-Plus"
DOCS = ROOT / "docs"
OWNER = "wangsansui963"
REPO = "MarukoToolbox-Aiwan-Edition"
BRANCH = "main"
DESCRIPTION = (
    "小丸工具箱爱丸版（ai重构）— 基于 arenascats/MarukoToolbox-Rewrite 与 "
    "FFmpeg 9.1 的 Windows 本地媒体处理工具箱（AI 辅助逆向分析与重构）"
)
API = "https://api.github.com"
TOKEN = os.environ.get("GITHUB_PAT", "").strip()

# (本地绝对路径, 仓库内相对路径)
FILES: list[tuple[Path, str]] = []


def add(local: Path, remote: str) -> None:
    if local.is_file():
        FILES.append((local, remote))


def collect() -> None:
    add(ROOT / "README.md", "README.md")
    add(ROOT / "LICENSE", "LICENSE")
    add(ROOT / "THIRD-PARTY-NOTICES.md", "THIRD-PARTY-NOTICES.md")
    add(ROOT / "publish.gitignore", ".gitignore")
    add(ROOT / "build_release.py", "build_release.py")
    add(ROOT / "publish_to_github.py", "publish_to_github.py")
    add(ROOT / "tests" / "smoke_test.py", "tests/smoke_test.py")
    for name in (
        "README-爱丸版.md",
        "功能对照与验证报告.md",
        "craft-anything-逆向调查报告.md",
        "THIRD-PARTY-NOTICES.md",
    ):
        add(DOCS / name, f"docs/{name}")

    text_ext = {".py", ".spec", ".md", ".txt", ".json", ".gitignore"}
    binary_names = {"gzya5-3b5gl-001.ico", "logo.png", "loading.gif"}
    for p in sorted(SRC.iterdir()):
        if p.is_dir():
            continue
        if p.suffix.lower() in text_ext and p.name != ".gitignore":
            add(p, f"src/MarukoToolbox-Plus/{p.name}")
        elif p.name in binary_names:
            add(p, f"src/MarukoToolbox-Plus/{p.name}")
    add(SRC / "hooks" / "hook-tkinter.py", "src/MarukoToolbox-Plus/hooks/hook-tkinter.py")
    for p in sorted((SRC / "doc").glob("*.png")):
        add(p, f"src/MarukoToolbox-Plus/doc/{p.name}")


def request(method: str, url: str, payload=None, retries=4):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    for attempt in range(retries):
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Accept", "application/vnd.github+json")
        req.add_header("X-GitHub-Api-Version", "2022-11-28")
        req.add_header("Authorization", f"Bearer {TOKEN}")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                raw = resp.read()
                return resp.status, (json.loads(raw) if raw else {})
        except urllib.error.HTTPError as e:
            raw = e.read()
            try:
                body = json.loads(raw) if raw else {}
            except ValueError:
                body = {"message": raw.decode("utf-8", "replace")[:300]}
            return e.code, body
        except (urllib.error.URLError, OSError) as e:
            if attempt == retries - 1:
                return 0, {"message": str(e)}
            time.sleep(1.5 * (attempt + 1))
    return 0, {"message": "请求重试耗尽"}


def main() -> int:
    if not TOKEN:
        print("缺少 GITHUB_PAT 环境变量，未执行任何网络操作。")
        return 2
    collect()
    only = set(sys.argv[1:])
    if only:
        FILES[:] = [(local, remote) for local, remote in FILES if remote in only]
        missing = only - {remote for _, remote in FILES}
        if missing:
            print(f"未知路径：{', '.join(sorted(missing))}")
            return 2
    print(f"待发布文件：{len(FILES)} 个；目标仓库：{OWNER}/{REPO}")

    status, body = request("GET", f"{API}/repos/{OWNER}/{REPO}")
    if status == 200:
        print("仓库已存在，直接推送内容。")
    else:
        status, body = request(
            "POST",
            f"{API}/user/repos",
            {"name": REPO, "description": DESCRIPTION, "private": False, "auto_init": False},
        )
        if status not in (201, 422):
            print(f"创建仓库失败：HTTP {status} {body.get('message')}")
            return 3
        print("仓库已创建（公开）。" if status == 201 else "仓库名已存在，改用现有仓库。")

    ok, failed = 0, []
    for local, remote in FILES:
        quoted = urllib.parse.quote(remote, safe="/")
        url = f"{API}/repos/{OWNER}/{REPO}/contents/{quoted}"
        sha = None
        st, existing = request("GET", f"{url}?ref={BRANCH}")
        if st == 200 and isinstance(existing, dict):
            sha = existing.get("sha")
        payload = {
            "message": f"publish: 小丸工具箱爱丸版（ai重构）— {remote}",
            "content": base64.b64encode(local.read_bytes()).decode("ascii"),
            "branch": BRANCH,
        }
        if sha:
            payload["sha"] = sha
        st, body = request("PUT", url, payload)
        if st in (200, 201):
            ok += 1
            print(f"  [OK] {remote}")
        else:
            failed.append((remote, st, body.get("message")))
            print(f"  [FAIL] {remote} HTTP {st} {body.get('message')}")

    print(f"\n完成：{ok}/{len(FILES)} 个文件已推送")
    if failed:
        print("失败清单：")
        for remote, st, msg in failed:
            print(f"  {remote}: HTTP {st} {msg}")
        return 4
    print(f"仓库地址：https://github.com/{OWNER}/{REPO}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
