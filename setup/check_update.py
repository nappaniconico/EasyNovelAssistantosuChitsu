"""Exercise the real Windows replacement helper on disposable copies only."""
from pathlib import Path
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import time
import requests
from zipfile import ZipFile

from release import ROOT, NAME, OUT, VERSION
sys.path.insert(0, str(ROOT))
from maintenance import portable


def running_port(exe):
    # Resolve the listener by the exact disposable EXE path, never by a default port.
    script = """
    $ids = @(Get-Process -Name osuChitsu -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -eq $env:TEST_EDITOR } | Select-Object -ExpandProperty Id)
    if ($ids.Count) {
        Get-NetTCPConnection -State Listen -LocalAddress 127.0.0.1 -ErrorAction SilentlyContinue |
        Where-Object { $ids -contains $_.OwningProcess } | Select-Object -ExpandProperty LocalPort -First 1
    }
    """
    return subprocess.run(["powershell.exe", "-NoProfile", "-Command", script],
                          env={**{k:v for k,v in os.environ.items() if k.upper()!="PSMODULEPATH"}, "TEST_EDITOR":str(exe)}, capture_output=True, text=True,
                          timeout=30).stdout.strip()


def test(exe, fail):
    folder = Path(tempfile.mkdtemp(dir=exe.parent))
    target = folder / "next.exe"
    shutil.copyfile(exe, target)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    proc = portable.handoff(exe, folder, digest, "v999.0.0" if fail else "v"+VERSION, True)
    for _ in range(150):
        if (folder / "waiting").exists() or proc.poll() is not None:
            break
        time.sleep(.1)
    if not (folder / "waiting").exists():
        print(Path(str(exe)+".update.log").read_text(encoding="utf8"))
        raise AssertionError("no handshake")
    (folder / "go").touch()
    code = proc.wait(timeout=150)
    message = Path(str(exe)+".update.log").read_text(encoding="utf8")
    print(code, message, flush=True)
    for _ in range(10):
        port = running_port(exe)
        if port.isdigit():
            break
        time.sleep(1)
    assert port.isdigit(), "Editor not restarted"
    with requests.Session() as s:
        s.trust_env = False
        s.headers.update({"X-Editor": "local"})
        url = "http://127.0.0.1:"+port+"/api/"
        try:
            data = s.get(url+"init", timeout=5).json()
            assert data["rolled_back"] == fail
            assert data["portable"] and VERSION in data["version"]
            assert code == int(fail)
            assert hashlib.sha256(exe.read_bytes()).hexdigest() == digest
        finally:
            s.post(url+"runtime/exit", json={}, timeout=5).raise_for_status()
    time.sleep(3)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "日本語 test"
        with ZipFile(OUT / (NAME+".zip")) as z:
            z.extractall(folder)
        exe = folder / NAME / "osuChitsu.exe"
        test(exe, False)
        assert Path(str(exe)+".bak").exists()
        test(exe, True)
        print("Update and rollback passed")
