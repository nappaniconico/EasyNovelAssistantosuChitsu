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
            print(f"osuChitsu  {url}", flush=True)
            if "--no-browser" not in sys.argv:
                webbrowser.open(url)

        threading.Thread(target=open_editor, daemon=True).start()
        server.run(sockets=[sock])


if __name__ == "__main__":
    main()
