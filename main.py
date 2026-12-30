import os
import shutil
import sys
from pathlib import Path
import socket
import threading
import time
import webbrowser

import uvicorn


def main():
    bundled = Path(__file__).resolve().parent
    folder = Path(sys.executable).parent if getattr(sys, "frozen", False) else bundled
    os.chdir(folder)
    for item in ("models/llm.json", "gscript.json"):
        if not Path(item).exists():
            Path(item).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(bundled / item, item)
    from maintenance import portable
    ready = os.environ.pop("OSU_READY", None) if portable.available() else None
    if ready and (bundled / "VERSION").read_text().strip() != os.environ["OSU_VERSION"]:
        raise RuntimeError("更新対象のバージョンが一致しません")
    if getattr(sys, "frozen", False):
        portable.refresh_catalog(bundled, folder)
    from api.server import app

    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", 7861))
        except OSError:
            sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        server = uvicorn.Server(uvicorn.Config(app, access_log=False))
        app.state.server = server

        def open_editor():
            while not server.started:
                time.sleep(.1)
            if ready:
                import requests
                with requests.Session() as client:
                    client.trust_env = False
                    client.get(url + "/api/init", headers={"X-Editor": "local"}, timeout=10).raise_for_status()
                marker = Path(ready)
                temp = marker.with_suffix(".tmp")
                temp.write_text(os.environ["OSU_VERSION"], encoding="ascii")
                temp.replace(marker)
            print(f"osuChitsu  {url}", flush=True)
            if "--no-browser" not in sys.argv:
                webbrowser.open(url)

        threading.Thread(target=open_editor, daemon=True).start()
        server.run(sockets=[sock])


if __name__ == "__main__":
    main()
