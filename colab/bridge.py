"""Colab kernel callbacks. No public server, Drive mount or project store."""
import atexit
import json
from pathlib import Path
import socket
import threading
import time
from uuid import uuid4

import requests

from backend import KoboldCppBackend, KoboldCppConfig
from maintenance import kobold
from maintenance.downloads import ensure_model
from novel.projects import blank
from novel.writing import Target, generate

SMALL = "動作確認用/LFM2.5-1.2B-JP-Q8_0"
SMALL_URL = "https://huggingface.co/LiquidAI/LFM2.5-1.2B-JP-GGUF/resolve/main/LFM2.5-1.2B-JP-Q8_0.gguf"


class Bridge:
    def __init__(self):
        self.runtime = KoboldCppBackend(KoboldCppConfig())
        self.runtime.models = {SMALL: dict(max_gpu_layer=32, context_size=2048, urls=[SMALL_URL]),
                               **self.runtime.models}
        self.ready = False
        self.loaded = None
        self.job = None
        self.state = {}
        self.worker = None

    def info(self):
        return dict(models=self.runtime.models, blank=blank(), installed=kobold.installed(),
                    version="Colab beta", portable=False, colab=True, suggested=SMALL)

    def report(self, label, done, total):
        self.state = dict(progress=f"{label}を取得中 {done/total:.0%}（{done//1048576} / {total//1048576} MB）")

    def start(self, data):
        model = data["model"]
        if model not in self.runtime.models:
            raise ValueError("モデルを選択してください")
        layers, context = int(data["layers"]), int(data["context"])
        if not -1 <= layers <= 1024 or not 512 <= context <= 262144:
            raise ValueError("GPU レイヤーまたはコンテキスト長が不正です")
        config = (model, layers, context)
        if self.ready and self.loaded == config and self.runtime._proc.poll() is None:
            try:
                res = requests.get(self.runtime.config.base_url + "/api/v1/model", timeout=2)
                if res.ok and res.json().get("result"):
                    return dict(message="接続済みのモデルを再利用しました", installed=kobold.installed())
            except (requests.RequestException, ValueError):
                pass
        self.state = dict(progress="以前のモデルを停止中")
        self.stop()
        if not kobold.TARGET.exists():
            self.state = dict(progress="KoboldCpp の配布情報を確認中")
            kobold.install(lambda done, total: self.report("KoboldCpp", done, total))
        self.state = dict(progress="モデルファイルを確認中")
        ensure_model(self.runtime.models[model], lambda done, total: self.report("モデル", done, total))
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        exe = str(kobold.TARGET.resolve())
        self.runtime.config.kobold_path = exe
        self.runtime.config.base_url = f"http://127.0.0.1:{port}"
        self.runtime.start(exe, model, layers, port, context, echo=False)
        deadline = time.monotonic() + 300
        while time.monotonic() < deadline and self.runtime._proc.poll() is None:
            self.state = dict(progress=self.runtime.startup_stage)
            try:
                res = requests.get(self.runtime.config.base_url + "/api/v1/model", timeout=2)
                if res.ok and res.json().get("result"):
                    self.loaded = config
                    self.runtime.startup_stage = ""
                    self.ready = True
                    return dict(message="接続済み　" + model, installed=kobold.installed())
            except (requests.RequestException, ValueError):
                pass
            time.sleep(.5)
        self.stop()
        raise RuntimeError("モデルを起動できません。小型モデルやGPUレイヤー 0 を試してください")

    def stop(self):
        self.ready = False
        self.runtime.stop_aicompesser()
        self.runtime.stop()
        return dict(message="AIを停止しました。作品JSONをダウンロードしてから終了してください。", installed=kobold.installed())

    def draft(self, data):
        if not self.ready or self.runtime._proc.poll() is not None:
            raise ValueError("「AI接続」でモデルを起動してください")
        body, a, b = data["body"], data["start"], data["end"]
        if not 0 <= a <= b <= len(body):
            raise ValueError("選択範囲を確認してください")
        rules = data.get("rules")
        if rules is None:
            rules = self.runtime.gscript
        applied = []
        target = Target("session", 0, body, a, b)
        for text in generate(self.runtime, data["settings"], target, data["instruction"],
                             data["params"], data["mode"], self.runtime.config.kobold_path,
                             rules if data["replace"] else None, applied):
            self.state = dict(text=text)
        return dict(text=text, applied=applied)

    def run(self, action, data):
        try:
            result = action(data)
            self.state = dict(done=True, result=result)
        except Exception as exc:
            self.state = dict(done=True, error=str(exc) or type(exc).__name__)

    def call(self, path, data=None):
        if path == "poll":
            if not self.job or data != self.job:
                raise ValueError("セルが再実行されました。作品JSONを保存して画面を開き直してください")
            state = self.state
            if state.get("done"):
                self.state, self.job = {}, None
            return state
        if path in ("script/import", "script/export"):
            transform = self.runtime.ssc.decrypt if path.endswith("import") else self.runtime.ssc.encrypt
            return {k: [transform(v) for v in values] for k, values in data.items()}
        if self.worker and self.worker.is_alive():
            raise ValueError("別の処理が実行中です")
        if path == "runtime/stop":
            return self.stop()
        action = {"runtime/start": self.start, "generate": self.draft}.get(path)
        if not action:
            raise ValueError("Colabでは使えない操作です")
        self.job, self.state = uuid4().hex, {}
        self.worker = threading.Thread(target=self.run, args=(action, data), daemon=True)
        self.worker.start()
        return self.job


def html(info, callback):
    public = Path("frontend/public")
    css = (public / "style.css").read_text(encoding="utf8")
    css += "\n" + Path("colab/editor.css").read_text(encoding="utf8")
    app = (public / "app.js").read_text(encoding="utf8")
    adapter = Path("colab/client.js").read_text(encoding="utf8")
    config = json.dumps(dict(info=info, callback=callback), ensure_ascii=True)
    js = f"window.osuNotebook={config};\n{adapter}\n{app}".replace("</script", "<\\/script")
    return (f'<style>{css}</style>'
            '<div id="root"><button id="osu-open" class="btn primary">執筆画面を開く</button></div>'
            '<script>(()=>{const button=document.getElementById("osu-open");'
            'function start(){button.disabled=true;button.textContent="執筆画面を準備中…";'
            f'\n{js}\n'
            '}if(matchMedia("(pointer: coarse), (max-width: 720px)").matches){'
            'button.onclick=start}else{start()}})()</script>')


def show():
    from google.colab import output
    from IPython.display import display, HTML, JSON
    bridge = Bridge()
    name = "osuchitsu." + uuid4().hex

    def invoke(path, data=None):
        try:
            return JSON({"value": bridge.call(path, data)})
        except Exception as exc:
            return JSON({"error": str(exc)})

    output.register_callback(name, invoke)
    atexit.register(bridge.stop)
    display(HTML(html(bridge.info(), name)))

    def close():
        if bridge.worker and bridge.worker.is_alive():
            raise RuntimeError("処理が終わってから再実行してください")
        output.unregister_callback(name)
        atexit.unregister(bridge.stop)
        bridge.stop()
    return close
