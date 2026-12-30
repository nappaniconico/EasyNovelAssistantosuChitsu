"""Local app for Playwright. No real projects, downloads or LLM required."""
import socket
import tempfile
from pathlib import Path
import sys

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from api import server


def fake_generate(*args):
    yield "候"
    yield "候補【一】"


with tempfile.TemporaryDirectory() as folder, socket.socket() as sock:
    server.store = server.Projects(folder)
    server.runtime.generate_polled_stream = fake_generate
    sock.bind(("127.0.0.1", 0))
    runner = uvicorn.Server(uvicorn.Config(server.app, access_log=False))
    server.app.state.server = runner
    print(f"URL http://127.0.0.1:{sock.getsockname()[1]}", flush=True)
    runner.run(sockets=[sock])
