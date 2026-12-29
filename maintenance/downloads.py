import hashlib
import os
from pathlib import Path
import re
import shutil
import threading
import time
from urllib.parse import urlsplit, unquote

import requests

_lock = threading.RLock()


def model_path(url):
    name = unquote(urlsplit(url).path.split("/")[-1])
    if not name.lower().endswith(".gguf") or any(c in name for c in "/\\:"):
        raise ValueError("GGUFファイル名が不正です")
    return Path("models") / name


def verify(path, magic, digest=None):
    with path.open("rb") as file:
        if file.read(len(magic)) != magic:
            raise ValueError(f"{path.name} の形式が不正です")
        if digest:
            file.seek(0)
            if hashlib.file_digest(file, "sha256").hexdigest() != digest.lower():
                raise ValueError(f"{path.name} のSHA-256が一致しません")


def fetch(url, target, magic, *, size=None, digest=None, report=None):
    """Resume only the same resource with a strong validator. Publish after validation."""
    if urlsplit(url).scheme != "https":
        raise ValueError("HTTPSのダウンロード先が必要です")
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    meta = part.with_suffix(".part.etag")
    source = hashlib.sha256(url.encode()).hexdigest()
    for attempt in range(3):
        headers = {"Accept-Encoding": "identity"}
        offset = 0
        if part.exists() and meta.exists():
            key, _, tag = meta.read_text(encoding="utf8").partition("\n")
            if key == source and tag.startswith('"') and tag.endswith('"'):
                offset = part.stat().st_size
                headers.update({"Range": f"bytes={offset}-", "If-Range": tag})
        try:
            with requests.get(url, stream=True, timeout=(10, 60), headers=headers) as response:
                if response.status_code == 416 and offset:
                    meta.unlink(missing_ok=True)
                    continue
                response.raise_for_status()
                if response.status_code == 206:
                    match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", response.headers.get("Content-Range", ""))
                    if not match or int(match[1]) != offset or (
                        offset and response.headers.get("ETag", tag) != tag
                    ):
                        meta.unlink(missing_ok=True)
                        continue
                    total = int(match[3])
                elif response.status_code == 200:
                    offset = 0
                    total = int(response.headers.get("Content-Length", 0)) or size
                else:
                    raise ValueError("ダウンロード応答が不正です")
                if not total or (size and total != size):
                    raise ValueError("ファイルサイズを確認できません")
                if shutil.disk_usage(target.parent).free < total - offset:
                    raise OSError("保存先の空き容量が不足しています")
                with part.open("ab" if offset else "wb") as output:
                    meta.write_text(source + "\n" + response.headers.get("ETag", ""), encoding="utf8")
                    last = 0
                    for block in response.iter_content(1024 * 1024):
                        output.write(block)
                        if report and time.monotonic() - last >= 0.4:
                            report(output.tell(), total)
                            last = time.monotonic()
                if part.stat().st_size != total:
                    raise requests.ConnectionError("ダウンロードサイズが一致しません")
                try:
                    verify(part, magic, digest)
                except ValueError:
                    meta.unlink(missing_ok=True)
                    raise
                os.replace(part, target)
                meta.unlink(missing_ok=True)
                if report:
                    report(total, total)
                return
        except requests.RequestException as exc:
            if attempt == 2 or (exc.response is not None and 400 <= exc.response.status_code < 500
                                and exc.response.status_code not in (408, 429)):
                raise
            time.sleep(2 ** attempt)
    raise ValueError("再開位置を確認できません")


def ensure_model(info, report=None):
    url = info["urls"][0]
    path = model_path(url)
    with _lock:
        if path.exists():
            verify(path, b"GGUF", info.get("sha256"))
        else:
            fetch(url, path, b"GGUF", digest=info.get("sha256"), report=report)
    return str(path)
