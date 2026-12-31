import json
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock
import time
from typing import Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from backend import KoboldCppBackend, KoboldCppConfig
import git_controll
from maintenance import kobold, portable
import os
from maintenance.downloads import ensure_model
from novel.projects import Projects, blank
from novel.writing import Target, generate

store = Projects()
runtime = KoboldCppBackend(KoboldCppConfig())
busy = Lock()
progress = ""
startup_version = git_controll.version()


class Project(BaseModel):
    id: str | None = None
    revision: int | None = None
    title: str
    genre: str
    characters: str
    background: str
    additional: str
    free_instr: str
    lore: list[tuple[str, str, str, str] | tuple[str, str, str, str, bool]]
    chapters: list[tuple[str, str]] = Field(min_length=1)
    active: int = Field(ge=0)

    def data(self):
        if self.active >= len(self.chapters) or (self.id is None) != (self.revision is None):
            raise ValueError("作品・章の指定が不正です")
        return self.model_dump(mode="json", exclude_none=True)


class Engine(BaseModel):
    model: str = ""
    exe: str = "koboldcpp"
    url: str = "http://127.0.0.1:5001"
    layers: int = Field(-1, ge=-1)
    context: int = Field(2048, ge=512, le=262144)

    def configure(self):
        parsed = urlsplit(self.url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username:
            raise ValueError("接続先のURLを確認してください")
        exe = self.exe.strip() or "koboldcpp"
        if exe in ("koboldcpp", "koboldcpp.exe"):
            exe = str(kobold.TARGET.resolve())
        else:
            path = Path(exe).expanduser()
            if not path.is_file() or not path.name.lower().startswith("koboldcpp"):
                raise ValueError("KoboldCppの実行ファイルを指定してください")
            if os.name == "nt" and path.suffix.lower() != ".exe":
                raise ValueError("Windows用のKoboldCppを指定してください")
            exe = str(path.resolve())
        if self.exe.strip() and os.name != "nt" and Path(exe).exists() and not os.access(exe, os.X_OK):
            raise ValueError(f"実行権限がありません。chmod +x で実行可能にしてください　{exe}")
        runtime.config.kobold_path = exe
        runtime.config.base_url = self.url.rstrip("/")
        return exe, parsed.port or 5001


class Params(BaseModel):
    temperature: float = Field(.7, ge=0, le=1)
    top_k: int = Field(40, ge=1, le=64)
    top_p: float = Field(.95, ge=0, le=1)
    repeat_penalty: float = Field(1.1, ge=0, le=2)
    max_new_tokens: int = Field(512, ge=1, le=2048)


class Draft(BaseModel):
    project: Project
    engine: Engine
    params: Params
    mode: Literal["シンプル", "AI圧縮"]
    start: int
    end: int
    instruction: str
    rules: dict[str, list[str]] | None = None
    replace: bool = False


def stop():
    runtime.stop_aicompesser()
    runtime.stop()


@asynccontextmanager
async def lifespan(app):
    yield
    stop()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


@app.middleware("http")
async def local_only(request: Request, call_next):
    if request.url.path.startswith("/api/") and request.headers.get("x-editor") != "local":
        return JSONResponse({"detail": "アプリの画面から操作してください"}, 403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Frame-Options"] = "DENY"
    return response


@app.exception_handler(ValueError)
@app.exception_handler(OSError)
async def failure(request, exc):
    return JSONResponse({"detail": str(exc)}, 409)


@app.get("/api/init")
def init():
    titles = store.titles()
    project = store.read(titles[0][1]) if titles else store.save(blank())
    return dict(project=project, titles=titles or store.titles(), models=runtime.models,
                version=startup_version, installed=kobold.installed(), blank=blank(),
                portable=getattr(sys, "frozen", False),
                linux=sys.platform.startswith("linux"),
                updates=portable.settings() if portable.available() else None,
                rolled_back=os.environ.get("OSU_ROLLBACK") == "1")


class UpdateSettings(BaseModel):
    automatic: bool
    preview: bool


class UpdateRequest(BaseModel):
    tag: str
    digest: str


def require_portable():
    if not portable.available():
        raise HTTPException(404, "Windows ポータブル版専用です")


@app.post("/api/portable/settings")
def update_settings(prefs: UpdateSettings):
    require_portable()
    portable.write_json(portable.PREFS, prefs.model_dump())
    return prefs


@app.get("/api/portable/check")
def check_portable():
    require_portable()
    try:
        return portable.latest()
    except Exception as exc:
        raise HTTPException(502, f"更新を確認できません　{exc}") from exc


@app.post("/api/portable/install")
def update_portable(data: UpdateRequest):
    global progress
    require_portable()
    if not busy.acquire(blocking=False):
        raise HTTPException(409, "処理が終わってから操作してください")
    try:
        progress = "更新を確認中…"
        if any(p and p.poll() is None for p in (runtime._proc, runtime.comp_proc)):
            raise ValueError("更新の前にKoboldCppを停止してください")
        portable.prepare(data.tag, data.digest, report)
        app.state.server.should_exit = True
        return {"message": "更新後に自動で再起動します。このタブを閉じてください。"}
    except Exception as exc:
        raise HTTPException(400, str(exc)) from exc
    finally:
        progress = ""
        busy.release()


@app.get("/api/projects/{key}")
def read(key: str):
    return store.read(key)


@app.post("/api/projects")
def save(project: Project):
    return store.save(project.data())


@app.post("/api/script/{action}")
def convert(action: Literal["import", "export"], rules: dict[str, list[str]]):
    convert_text = runtime.ssc.decrypt if action == "import" else runtime.ssc.encrypt
    return {k: [convert_text(v) for v in values] for k, values in rules.items()}


@app.post("/api/generate")
def stream(draft: Draft):
    data = draft.project.data()
    body = data["chapters"][data["active"]][1]
    if not 0 <= draft.start <= draft.end <= len(body):
        raise ValueError("選択範囲が不正です")
    target = Target(data["id"], data["active"], body, draft.start, draft.end)

    def events():
        with busy:
            try:
                exe, _ = draft.engine.configure()
                rules = runtime.gscript if draft.rules is None else draft.rules
                applied = []
                for text in generate(runtime, data, target, draft.instruction, draft.params.model_dump(),
                                     draft.mode, exe, rules if draft.replace else None, applied):
                    yield json.dumps({"text": text}, ensure_ascii=False) + "\n"
                yield json.dumps({"done": True, "applied": applied}, ensure_ascii=False) + "\n"
            except Exception as exc:
                yield json.dumps({"error": str(exc)}) + "\n"

    return StreamingResponse(events(), media_type="application/x-ndjson")


def report(done, total, label="ファイル"):
    global progress
    progress = f"{label}を取得中　{done/total:.0%}　{done/1048576:.0f} / {total/1048576:.0f} MiB"


@app.get("/api/progress")
def status():
    return progress


def start(engine):
    global progress
    exe, port = engine.configure()
    if engine.exe.strip():
        if runtime.config.base_url not in (f"http://127.0.0.1:{port}", f"http://localhost:{port}"):
            raise ValueError("ローカル起動には http://127.0.0.1:5001 などを指定してください。外部接続は実行ファイル欄を空にします")
        if engine.model not in runtime.models:
            raise ValueError("モデルを選択してください")
        if runtime._proc and runtime._proc.poll() is None:
            raise ValueError("起動済みです。切り替えるには先に停止してください")
        if not Path(exe).exists():
            progress = "KoboldCpp の配布情報を確認中"
            kobold.install(lambda done, total: report(done, total, "KoboldCpp"))
        model = runtime.models[engine.model]
        progress = "モデルを確認中"
        ensure_model(model, lambda done, total: report(done, total, "モデル"))
        runtime.start(exe, engine.model, engine.layers, port, engine.context)
    progress = "外部サーバーに接続中"
    deadline = time.monotonic() + (300 if engine.exe.strip() else 10)
    import requests
    while time.monotonic() < deadline:
        if engine.exe.strip():
            progress = runtime.startup_stage
        if engine.exe.strip() and runtime._proc.poll() is not None:
            raise ValueError("KoboldCppが終了しました。設定やメモリ容量を確認してください")
        try:
            response = requests.get(runtime.config.base_url + "/api/v1/model", timeout=2)
            response.raise_for_status()
            name = response.json().get("result")
            if name:
                runtime.startup_stage = ""
                return f"接続済み　{name}"
        except (requests.RequestException, ValueError):
            pass
        time.sleep(.5)
    raise ValueError("接続できません。起動状態とURLを確認してください")


@app.post("/api/runtime/{action}")
def command(action: Literal["start", "stop", "check", "install", "git", "update", "exit"],
            engine: Engine):
    global progress
    if not busy.acquire(blocking=False):
        raise HTTPException(409, "処理が終わってから操作してください")
    try:
        if action in ("update", "git") and getattr(sys, "frozen", False):
            raise ValueError("ポータブル版の「本体の更新を確認」を使用してください")
        if action == "start":
            message = start(engine)
        elif action == "stop":
            stop()
            message = "アプリから起動したKoboldCppを停止しました"
        elif action == "check":
            message = f"最新のKoboldCpp　{kobold.latest()[0]}"
        elif action == "install":
            if any(p and p.poll() is None for p in (runtime._proc, runtime.comp_proc)):
                raise ValueError("先にKoboldCppを停止してください")
            message = kobold.install(report)
        elif action == "git":
            message = git_controll.check_app()
        elif action == "update":
            message = git_controll.update_enacchi()
        else:
            app.state.server.should_exit = True
            message = "終了しました。この画面を閉じてください"
        return dict(message=message, installed=kobold.installed())
    except Exception as exc:
        raise HTTPException(400, str(exc)) from exc
    finally:
        progress = ""
        busy.release()


app.mount("/", StaticFiles(directory=Path(__file__).resolve().parents[1] / "frontend/public", html=True))

