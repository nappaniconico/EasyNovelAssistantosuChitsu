"""Windows portable updates. Only GitHub's official repository may supply assets."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from zipfile import ZipFile

import requests
from packaging.version import Version, InvalidVersion

from maintenance.downloads import fetch

REPO = "nappaniconico/EasyNovelAssistantosuChitsu"
ROOT = Path(__file__).resolve().parents[1]
PREFS = Path("update-settings.json")
LIMIT = 256 * 1024 * 1024


def available():
    return sys.platform == "win32" and getattr(sys, "frozen", False)


def settings():
    try:
        data = json.loads(PREFS.read_text(encoding="utf8"))
        if isinstance(data, dict):
            return {"automatic": data.get("automatic") is True, "preview": data.get("preview") is True}
    except (OSError, ValueError):
        pass
    return {"automatic": False, "preview": False}


def write_json(path, value):
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf8", delete=False) as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
    try:
        os.replace(f.name, path)
    finally:
        Path(f.name).unlink(missing_ok=True)


def refresh_catalog(bundled, folder):
    """Preserve local edits. Replace only known unchanged defaults, add new entries."""
    target = folder / "models/llm.json"
    previous = folder / "models/.bundled.json"
    defaults = json.loads((bundled / "models/llm.json").read_text(encoding="utf8"))
    old = json.loads(previous.read_text(encoding="utf8")) if previous.exists() else {}
    if old == defaults:
        return
    local = json.loads(target.read_text(encoding="utf8"))
    merged = dict(local)
    for name, value in defaults.items():
        if (name not in old and name not in local) or (name in old and local.get(name) == old[name]):
            merged[name] = value
    if merged != local:
        write_json(target, merged)
    write_json(previous, defaults)


@dataclass(frozen=True)
class Release:
    tag: str
    notes: str
    size: int
    digest: str

    @property
    def stem(self):
        return f"osuChitsu-{self.tag}-windows-x64"

    @property
    def url(self):
        return f"https://github.com/{REPO}/releases/download/{self.tag}/{self.stem}.zip"


def select(releases, current, preview):
    found = {}
    for item in releases:
        tag = item["tag_name"]
        if item.get("draft") or not re.fullmatch(r"v\d+\.\d+\.\d+(?:-?(?:alpha|beta|rc|a|b)\.?\d+)?", tag):
            continue
        try:
            version = Version(tag)
        except InvalidVersion:
            continue
        if version <= Version(current) or ((item["prerelease"] or version.is_prerelease) and not preview):
            continue
        for asset in item["assets"]:
            if asset["name"] == f"osuChitsu-{tag}-windows-x64.zip" and asset["state"] == "uploaded":
                found[version] = Release(tag, (item.get("body") or "")[:12000],
                                         asset["size"], asset.get("digest") or "")
    if not found:
        return None
    release = found[max(found)]
    if not re.fullmatch(r"sha256:[a-fA-F0-9]{64}", release.digest) or not 0 < release.size <= LIMIT:
        raise ValueError("配布ZIPのSHA-256またはサイズを確認できません")
    return release


def latest():
    response = requests.get(f"https://api.github.com/repos/{REPO}/releases",
                            params={"per_page": 100}, timeout=(8, 25))
    response.raise_for_status()
    return select(response.json(), (ROOT / "VERSION").read_text().strip(), settings()["preview"])


def stage(release, folder, report):
    archive = folder / "release.zip"
    fetch(release.url, archive, b"PK", size=release.size, digest=release.digest[7:], report=report)
    target = folder / "next.exe"
    with ZipFile(archive) as z:
        name = release.stem + "/osuChitsu.exe"
        info = z.getinfo(name)
        if z.namelist().count(name) != 1 or not 0 < info.file_size <= LIMIT:
            raise ValueError("配布ZIP内の実行ファイルが不正です")
        with z.open(info) as src, target.open("xb") as dest:
            shutil.copyfileobj(src, dest)
    with target.open("rb") as src:
        if src.read(2) != b"MZ":
            raise ValueError("Windows用の実行ファイルではありません")
        src.seek(0)
        return hashlib.file_digest(src, "sha256").hexdigest()


def handoff(exe, folder, digest, tag, no_browser=False):
    # PowerShell runs independently of the one-file bundle's temporary directory.
    script = (ROOT / "maintenance/replace.ps1").read_text(encoding="utf8")
    env = dict(os.environ, OSU_EXE=str(exe), OSU_STAGE=str(folder), OSU_HASH=digest,
               OSU_VERSION=tag[1:], OSU_HEADLESS="1" if no_browser else "0",
               PYINSTALLER_RESET_ENVIRONMENT="1")
    env.pop("PSMODULEPATH", None)  # Let Windows PowerShell load its own built-in modules.
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    return subprocess.Popen([str(shell), "-NoProfile", "-NonInteractive", "-Command", script],
                            cwd=exe.parent, env=env, creationflags=subprocess.CREATE_NO_WINDOW,
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def prepare(tag, digest, report):
    release = latest()
    if not release or (release.tag, release.digest) != (tag, digest):
        raise ValueError("配布情報が変わりました。もう一度更新を確認してください")
    exe = Path(sys.executable).resolve()
    folder = Path(tempfile.mkdtemp(prefix=".osu-update-", dir=exe.parent))
    try:
        checksum = stage(release, folder, report)
        proc = handoff(exe, folder, checksum, tag, "--no-browser" in sys.argv)
        for _ in range(100):
            if proc.poll() is not None:
                break
            if (folder / "waiting").exists():
                (folder / "go").touch()
                return
            time.sleep(.1)
        raise ValueError("更新処理を開始できませんでした。PowerShell の実行環境を確認してください")
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise
