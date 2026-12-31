import json
import os
import platform
import sys
from pathlib import Path
import shutil
import threading
import requests

from maintenance.downloads import fetch

TARGET = Path("koboldcpp.exe" if os.name == "nt" else "koboldcpp")
META = Path("koboldcpp.version.json")
_lock = threading.Lock()


def latest():
    if os.name != "nt" and (sys.platform != "linux" or platform.machine() not in ("x86_64", "AMD64")):
        raise ValueError("自動取得は Windows / Linux x64 用です。対応するKoboldCppを別途指定してください")
    response = requests.get("https://api.github.com/repos/LostRuins/koboldcpp/releases/latest",
                            timeout=(10, 30))
    response.raise_for_status()
    release = response.json()
    name = "koboldcpp.exe" if os.name == "nt" else "koboldcpp-linux-x64"
    for asset in release["assets"]:
        if asset["name"] == name:
            return release["tag_name"], asset
    raise ValueError("対応する配布ファイルがありません")


def installed():
    if not TARGET.is_file():
        return "未導入"
    try:
        record = json.loads(META.read_text(encoding="utf8"))
        if record["mtime"] == TARGET.stat().st_mtime_ns and record["size"] == TARGET.stat().st_size:
            return record["tag"]
    except (OSError, KeyError, ValueError, TypeError):
        pass
    return "バージョン不明（手動導入など）"


def install(report=None):
    with _lock:
        tag, asset = latest()
        if installed() == tag:
            return f"KoboldCpp {tag} は導入済みです"
        digest = asset.get("digest") or ""
        if not digest.startswith("sha256:") or len(digest) != 71:
            raise ValueError("配布元のSHA-256を確認できないため更新を中止しました")
        staged = TARGET.with_name(TARGET.name + ".new")
        fetch(asset["browser_download_url"], staged, b"MZ" if os.name == "nt" else b"\x7fELF",
              size=asset["size"], digest=digest[7:], report=report)
        if os.name != "nt":
            staged.chmod(0o755)
        if TARGET.exists():
            backup = TARGET.with_name(TARGET.name + ".bak")
            temp = backup.with_suffix(".bak.tmp")
            shutil.copy2(TARGET, temp)
            temp.replace(backup)
        staged.replace(TARGET)
        temp = META.with_suffix(".tmp")
        temp.write_text(json.dumps(dict(tag=tag, size=asset["size"], mtime=TARGET.stat().st_mtime_ns)),
                        encoding="utf8")
        temp.replace(META)
        return f"KoboldCpp {tag} を導入しました"


if __name__ == "__main__":
    print(install())
