"""为「小丸工具箱爱丸版（ai重构）」创建 GitHub Release 并上传下载包。

用法：
    $env:GITHUB_PAT='ghp_xxx'
    python release_to_github.py            # 全流程：打包校验 -> 建 Release -> 上传资产
    python release_to_github.py --no-zip   # 只上传 7z 包

令牌仅从环境变量读取，不写入任何文件。
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist" / "小丸工具箱爱丸版（ai重构）"
RELEASE_DIR = ROOT / "release"
ARCHIVE_STEM = "MarukoToolbox-Aiwan-Edition-v2.0-win64"
OWNER = "wangsansui963"
REPO = "MarukoToolbox-Aiwan-Edition"
TAG = "v2.0.0"
RELEASE_NAME = "小丸工具箱爱丸版（ai重构）v2.0.0"
SEVEN_ZIP = ROOT / "downloads" / "7zr.exe"

TOKEN = os.environ.get("GITHUB_PAT", "").strip()
API = "https://api.github.com"
UPLOAD = "https://uploads.github.com"


def request(method, url, payload=None, timeout=120):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    req.add_header("Authorization", f"Bearer {TOKEN}")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            return resp.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            body = json.loads(raw) if raw else {}
        except ValueError:
            body = {"message": raw.decode("utf-8", "replace")[:400]}
        return e.code, body
    except urllib.error.URLError as e:
        return 0, {"message": str(e)}


def build_archives(make_zip=True):
    RELEASE_DIR.mkdir(parents=True, exist_ok=True)
    seven = RELEASE_DIR / f"{ARCHIVE_STEM}.7z"
    if not seven.exists():
        print("[pack] 生成 7z 包 ...")
        subprocess.run(
            [str(SEVEN_ZIP), "a", "-t7z", "-mx=5", str(seven), str(DIST), "-y"],
            check=True,
            capture_output=True,
        )
    else:
        print(f"[pack] 复用已有 {seven.name}")

    assets = [seven]
    if make_zip:
        zpath = RELEASE_DIR / f"{ARCHIVE_STEM}.zip"
        if not zpath.exists():
            print("[pack] 生成 zip 包（Windows 自带解压可用）...")
            with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
                for item in sorted(DIST.rglob("*")):
                    if item.is_file():
                        z.write(item, item.relative_to(DIST.parent))
        else:
            print(f"[pack] 复用已有 {zpath.name}")
        assets.append(zpath)
    return assets


def write_checksums(assets):
    import hashlib

    lines = []
    for path in assets:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        lines.append(f"{h.hexdigest()}  {path.name}")
        print(f"[hash] {path.name} {h.hexdigest()}")
    out = RELEASE_DIR / "SHA256SUMS.txt"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assets.append(out)
    return assets


def ensure_release():
    notes = (ROOT / "docs" / "release-notes-v2.0.0.md").read_text(encoding="utf-8")
    status, body = request("GET", f"{API}/repos/{OWNER}/{REPO}/releases/tags/{TAG}")
    if status == 200:
        print(f"[release] 已存在 {TAG}，更新说明")
        status, body = request(
            "PATCH",
            f"{API}/repos/{OWNER}/{REPO}/releases/{body['id']}",
            {"name": RELEASE_NAME, "body": notes, "draft": False, "prerelease": False},
        )
        if status != 200:
            print(f"[release] 更新失败 {status}: {json.dumps(body, ensure_ascii=False)[:400]}")
            return None
        return body

    status, body = request(
        "POST",
        f"{API}/repos/{OWNER}/{REPO}/releases",
        {
            "tag_name": TAG,
            "target_commitish": "main",
            "name": RELEASE_NAME,
            "body": notes,
            "draft": False,
            "prerelease": False,
        },
    )
    if status not in (200, 201):
        print(f"[release] 创建失败 {status}: {json.dumps(body, ensure_ascii=False)[:500]}")
        return None
    print(f"[release] 已创建 {TAG}")
    return body


def prune_assets(release, keep_names):
    status, body = request("GET", f"{API}/repos/{OWNER}/{REPO}/releases/{release['id']}/assets")
    if status != 200:
        return
    for a in body:
        if a.get("name") not in keep_names:
            print(f"[prune] 删除多余资产 {a.get('name')}")
            request("DELETE", f"{API}/repos/{OWNER}/{REPO}/releases/assets/{a['id']}")


def upload_asset(release, path):
    upload_url = release["upload_url"].split("{")[0]
    url = f"{upload_url}?name={urllib.parse.quote(path.name)}"
    size = path.stat().st_size

    status, body = request("GET", f"{API}/repos/{OWNER}/{REPO}/releases/{release['id']}/assets")
    if status == 200:
        for a in body:
            if a.get("name") == path.name:
                print(f"[upload] 删除同名旧资产 {path.name}")
                request("DELETE", f"{API}/repos/{OWNER}/{REPO}/releases/assets/{a['id']}")

    req = urllib.request.Request(url, data=path.read_bytes(), method="POST")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    req.add_header("Authorization", f"Bearer {TOKEN}")
    req.add_header("Content-Type", "application/octet-stream")
    req.add_header("Content-Length", str(size))
    started = time.time()
    try:
        with urllib.request.urlopen(req, timeout=1800) as resp:
            body = json.loads(resp.read())
            mb = size / 1048576
            speed = mb / max(time.time() - started, 0.001)
            print(f"[upload] OK {path.name} {mb:.1f} MB @ {speed:.2f} MB/s")
            return body
    except urllib.error.HTTPError as e:
        raw = e.read()
        print(f"[upload] 失败 {e.code}: {raw.decode('utf-8', 'replace')[:400]}")
        return None
    except urllib.error.URLError as e:
        print(f"[upload] 网络错误: {e}")
        return None


def main():
    if not TOKEN:
        print("缺少 GITHUB_PAT 环境变量，未执行任何网络操作。")
        return 2

    make_zip = "--no-zip" not in sys.argv
    assets = build_archives(make_zip=make_zip)
    assets = write_checksums(assets)

    release = ensure_release()
    if not release:
        return 3

    prune_assets(release, {p.name for p in assets})

    for path in assets:
        result = upload_asset(release, path)
        if not result:
            print(f"[warn] {path.name} 未上传成功")

    status, body = request("GET", f"{API}/repos/{OWNER}/{REPO}/releases/tags/{TAG}")
    if status == 200:
        print("\n=== Release ===")
        print("页面:", body["html_url"])
        for a in body.get("assets", []):
            print(f"  - {a['name']}  {a['size'] / 1048576:.1f} MB  {a['browser_download_url']}")
        return 0
    print("无法读取最终 Release 状态")
    return 4


if __name__ == "__main__":
    sys.exit(main())
