"""Exercise the generated notebook with real Linux inference and a mock Colab output API."""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time
from types import ModuleType
from unittest.mock import patch

import IPython.display

root = Path(__file__).resolve().parents[1]
notebook = json.loads((root / "colab/osuChitsu.ipynb").read_text(encoding="utf8"))
callbacks = {}
google = ModuleType("google")
google.colab = ModuleType("google.colab")
google.colab.output = ModuleType("output")
google.colab.output.register_callback = callbacks.__setitem__
google.colab.output.unregister_callback = callbacks.pop


def run(path, data):
    handler = next(iter(callbacks.values()))
    answer = handler(path, data).data
    assert "error" not in answer, answer
    token = answer["value"]
    for _ in range(1800):
        state = handler("poll", token).data["value"]
        assert "error" not in state, state
        if state.get("done"):
            return state["result"]
        time.sleep(.2)
    raise TimeoutError(path)


with TemporaryDirectory() as tmp, patch.dict(sys.modules, {"google": google, "google.colab": google.colab}), \
        patch.object(IPython.display, "display") as render:
    cache = Path(sys.argv[1]).resolve()
    folder = Path(tmp)
    (folder / "koboldcpp").symlink_to(cache / "koboldcpp")
    (folder / "models").mkdir()
    name = "LFM2.5-1.2B-JP-Q8_0.gguf"
    (folder / "models" / name).symlink_to(cache / "models" / name)
    scope = {"_osu_dir": folder}
    for cell in notebook["cells"]:
        if cell["cell_type"] == "code":
            exec("".join(cell["source"]), scope)
    try:
        html = render.call_args.args[0].data
        assert "window.osuNotebook" in html
        (root / "build").mkdir(exist_ok=True)
        (root / "build/colab-test.html").write_text("<!doctype html><meta charset=utf-8>"+html, encoding="utf8")
        from colab.bridge import SMALL
        from novel.projects import blank
        print(run("runtime/start", dict(model=SMALL, context=2048, layers=0)))
        text = "森の奥には"
        data = dict(body=text, start=len(text), end=len(text), instruction="", mode="シンプル",
                    settings=dict(blank(), lore=[["世界","森","","夏"]]), params={"max_new_tokens":24}, replace=False)
        result = run("generate", data)
        assert result["text"] and result["applied"]
        print("Generated", result)
        data.update(start=0, end=1, instruction="短く")
        assert run("generate", data)["text"]
        assert not (folder / "projects").exists()
        print("Notebook callbacks passed")
    finally:
        scope["_osu_close"]()
        os.chdir(root)
        assert not callbacks
