"""Optional end-to-end Linux test with an existing KoboldCpp executable and GGUF."""
import json
from pathlib import Path
import socket
import subprocess
import sys
import tarfile
import tempfile
import threading

import requests
from release import ARCHIVE, NAME


def check(folder, kobold, gguf):
    (folder / "models").mkdir(exist_ok=True)
    (folder / "models/test.gguf").symlink_to(gguf.resolve(strict=True))
    (folder / "koboldcpp").symlink_to(kobold.resolve(strict=True))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    with requests.Session() as session:
        session.trust_env = False
        session.headers.update({"X-Editor": "local"})
        process = subprocess.Popen([str(folder / "osuChitsu"), "--no-browser"], cwd=folder,
                                   stdout=subprocess.PIPE, text=True)
        try:
            url = process.stdout.readline().strip().split()[-1]
            threading.Thread(target=lambda: sys.stdout.writelines(process.stdout), daemon=True).start()

            def post(endpoint, **data):
                result = session.post(url + "/api/" + endpoint, json=data, timeout=330)
                if not result.ok:
                    raise RuntimeError(result.text)
                return result

            try:
                init = session.get(url + "/api/init", timeout=10).json()
                assert init["linux"] and init["portable"] and init["updates"] is None
                engine = dict(model="オリジナル/test", url=f"http://127.0.0.1:{port}", layers=0)
                print(post("runtime/start", **engine).json())
                project = init["project"]
                body = "森の中を歩いていると、"
                project["chapters"][0][1] = body
                response = post("generate", project=project, engine=engine, params={"max_new_tokens": 24},
                                mode="シンプル", start=len(body), end=len(body), instruction="")
                lines = [json.loads(line) for line in response.text.splitlines()]
                assert lines[-1].get("done") and lines[-2].get("text"), lines
                print("Generated:", lines[-2]["text"])
                post("runtime/stop")
                with socket.socket() as probe:
                    assert probe.connect_ex(("127.0.0.1", port)) != 0, "KoboldCpp still running"
            finally:
                post("runtime/exit")
        finally:
            process.wait(timeout=30)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(ARCHIVE) as bundle:
            bundle.extractall(tmp, filter="data")
        check(Path(tmp) / NAME, Path(sys.argv[1]), Path(sys.argv[2]))
        print("Linux inference test passed")
