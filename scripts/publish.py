"""queue/ 内の投稿を Instagram に公開し、posted/ に移動する。

各投稿フォルダの中身:
  queue/<名前>/
    1.jpg, 2.jpg ...   画像（JPEG。2枚以上ならカルーセル投稿。ファイル名順）
    caption.txt        キャプション（ハッシュタグ込み）
    publish_at.txt     任意。この日時（JST, 例 2026-12-01 20:00）以降に投稿
"""
import json
import os
import shutil
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

API = "https://graph.instagram.com"
JST = timezone(timedelta(hours=9))
ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "queue"
POSTED = ROOT / "posted"
IMAGE_EXT = {".jpg", ".jpeg"}

TOKEN = os.environ["IG_TOKEN"]
REPO = os.environ["GITHUB_REPOSITORY"]
BRANCH = os.environ.get("GITHUB_REF_NAME", "main")
SHA = os.environ.get("GITHUB_SHA", BRANCH)


def call(method, path, **params):
    params["access_token"] = TOKEN
    data = urllib.parse.urlencode(params).encode()
    url = f"{API}/{path}"
    if method == "GET":
        req = urllib.request.Request(f"{url}?{data.decode()}")
    else:
        req = urllib.request.Request(url, data=data, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace").replace(TOKEN, "***")
        raise RuntimeError(f"{method} {path} -> {e.code}: {body}") from None


def wait_ready(container_id):
    for _ in range(30):
        st = call("GET", container_id, fields="status_code").get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"container {container_id} status={st}")
        time.sleep(5)
    raise RuntimeError(f"container {container_id} timed out")


def raw_url(path: Path):
    rel = path.relative_to(ROOT).as_posix()
    return f"https://raw.githubusercontent.com/{REPO}/{SHA}/{urllib.parse.quote(rel)}"


def is_due(folder: Path):
    f = folder / "publish_at.txt"
    if not f.exists():
        return True
    when = datetime.strptime(f.read_text().strip(), "%Y-%m-%d %H:%M").replace(tzinfo=JST)
    return datetime.now(JST) >= when


def publish(folder: Path, ig_id: str):
    images = sorted(p for p in folder.iterdir() if p.suffix.lower() in IMAGE_EXT)
    if not images:
        raise RuntimeError("JPEG画像がありません")
    caption = (folder / "caption.txt").read_text(encoding="utf-8").strip()

    if len(images) == 1:
        c = call("POST", f"{ig_id}/media", image_url=raw_url(images[0]), caption=caption)
        creation_id = c["id"]
    else:
        children = []
        for img in images[:10]:
            c = call("POST", f"{ig_id}/media", image_url=raw_url(img), is_carousel_item="true")
            wait_ready(c["id"])
            children.append(c["id"])
        c = call("POST", f"{ig_id}/media", media_type="CAROUSEL",
                 children=",".join(children), caption=caption)
        creation_id = c["id"]

    wait_ready(creation_id)
    res = call("POST", f"{ig_id}/media_publish", creation_id=creation_id)
    return res["id"]


def main():
    folders = sorted(p for p in QUEUE.iterdir() if p.is_dir()) if QUEUE.exists() else []
    due = [f for f in folders if is_due(f)]
    if not due:
        print("投稿待ちなし")
        return 0

    ig_id = call("GET", "me", fields="user_id,username")
    print(f"アカウント: @{ig_id.get('username')}")
    ig_id = ig_id.get("user_id") or ig_id["id"]

    failed = 0
    for folder in due:
        try:
            media_id = publish(folder, ig_id)
            (folder / "result.json").write_text(json.dumps(
                {"media_id": media_id, "posted_at": datetime.now(JST).isoformat()},
                ensure_ascii=False, indent=2))
            POSTED.mkdir(exist_ok=True)
            shutil.move(str(folder), str(POSTED / folder.name))
            print(f"投稿完了: {folder.name} (media_id={media_id})")
        except Exception as e:  # 1件失敗しても残りは続ける
            failed += 1
            print(f"投稿失敗: {folder.name}: {e}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
