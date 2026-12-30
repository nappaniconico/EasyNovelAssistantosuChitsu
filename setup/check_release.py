"""Smoke test the packaged executable without using the user's projects or model server."""
import hashlib
import tarfile
import signal
import queue
import re
import subprocess
import tempfile
import threading
from pathlib import Path
from zipfile import ZipFile

import requests
from release import ARCHIVE, EXE, LINUX, NAME, OUT, VERSION


def launch(exe, expected=None):
    process = subprocess.Popen([str(exe), "--no-browser"], cwd=exe.parent,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               start_new_session=LINUX, creationflags=0 if LINUX else subprocess.CREATE_NO_WINDOW)
    lines = queue.Queue()

    def read():
        for line in process.stdout:
            lines.put(line)
        lines.put(None)

    threading.Thread(target=read, daemon=True).start()
    try:
        while True:
            line = lines.get(timeout=60)
            if line is None:
                raise RuntimeError("No startup URL")
            print(line.decode("utf8", "replace").strip())
            match = re.search(rb"http://127\.0\.0\.1:\d+", line)
            if match:
                break
        url = match[0].decode()
        session = requests.Session()
        session.trust_env = False
        session.headers.update({"X-Editor": "local"})
        for asset in ("/", "/app.js", "/style.css"):
            response = session.get(url + asset, timeout=10)
            response.raise_for_status()
            assert response.content
        data = session.get(url + "/api/init", timeout=10).json()
        assert data["portable"] and VERSION in data["version"] and data["models"]
        project = data["project"]
        if expected:
            assert project == expected
        else:
            project["chapters"] = [["一", "確認用の本文"], ["二", "次の章"]]
            project["lore"] = [["世界", "森", "", "深い森", True]]
            response = session.post(url + "/api/projects", json=project, timeout=10)
            response.raise_for_status()
            project = response.json()
        session.post(url + "/api/runtime/exit", json={}, timeout=10).raise_for_status()
        assert process.wait(timeout=20) == 0
        return project
    finally:
        if process.poll() is None:
            if LINUX:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
            else:
                subprocess.run(["taskkill", "/pid", str(process.pid), "/t", "/f"], check=False)
        process.stdout.close()


if __name__ == "__main__":
    archive = ARCHIVE
    assert f"{hashlib.sha256(archive.read_bytes()).hexdigest()}  {archive.name}" in (OUT / "SHA256SUMS.txt").read_text().splitlines()
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "配布版 test"
        if LINUX:
            with tarfile.open(archive) as bundle:
                bundle.extractall(folder, filter="data")
        else:
            with ZipFile(archive) as bundle:
                assert bundle.testzip() is None
                bundle.extractall(folder)
        exe = folder / NAME / EXE
        saved = launch(exe)
        launch(exe, saved)
        print("Release smoke test passed")
