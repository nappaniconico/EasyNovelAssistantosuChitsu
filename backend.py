import json
import time
import subprocess
from dataclasses import dataclass
from typing import Any, Dict, Optional,  Iterator
import os
import threading
import signal
import sys
import requests
from pathlib import Path
from maintenance.downloads import ensure_model, model_path as gguf_path
import socket
from cipher import SimpleStringCipher
from chat_template import Chat_templates

# =========================
# KoboldCpp backend class
# =========================

@dataclass
class KoboldCppConfig:
    base_url: str = "http://127.0.0.1:5001"
    timeout_sec: int = 180
    kobold_path="koboldcpp"


def startup_stage(line):
    text = line.lower()
    if "starting kobold api" in text or "load text model ok: true" in text:
        return "モデル読込完了・接続を確認中"
    if any(key in text for key in ("warming up", "warmup", "warm-up", "warm up")):
        return "ウォームアップ中（初回の試運転）"
    if "llama_kv_cache:" in text or "sched_reserve:" in text:
        return "生成用メモリを確保中"
    if "load_tensors:" in text:
        return "モデルの重みをメモリに読込中"
    if "loading text model" in text or "llama_model_loader:" in text:
        return "モデルファイルを読込中"
    if "initializing dynamic library" in text or "ggml_cuda_init:" in text:
        return "推論ライブラリを初期化中"
    return None


def _launch_server(cmd, *, capture=False):
    output = dict(stdout=subprocess.PIPE, stderr=subprocess.STDOUT) if capture else {}
    if os.name == "nt":
        return subprocess.Popen(cmd, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP, **output)
    env = os.environ.copy()
    if getattr(sys, "frozen", False):
        # The PyInstaller bootloader prepends its private libraries to the search path.
        original = env.get("LD_LIBRARY_PATH_ORIG")
        if original:
            env["LD_LIBRARY_PATH"] = original
        else:
            env.pop("LD_LIBRARY_PATH", None)
        env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return subprocess.Popen(cmd, start_new_session=True, env=env, **output)


def _stop_server(proc):
    if not proc or proc.poll() is not None:
        return
    if os.name == "nt":
        try:
            proc.send_signal(signal.CTRL_BREAK_EVENT)
        except OSError:
            proc.terminate()
    else:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        if os.name == "nt":
            proc.kill()
        else:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        proc.wait(timeout=5)


class KoboldCppBackend:
    """
    KoboldCpp の HTTP API を叩くバックエンド。
    - generate(prompt, params) で文章生成
    - start/stop は任意（koboldcpp 実行ファイルを持っている場合のみ）
    """

    def __init__(self, config: KoboldCppConfig):
        self.temps=Chat_templates()
        self.config = config
        self._proc: Optional[subprocess.Popen] = None
        self.comp_proc: Optional[subprocess.Popen] = None
        self.startup_stage = ""
        self.not_first_gen=False
        self.ssc=SimpleStringCipher("my-password")
        self.models = {}
        catalog = Path("models/llm.json")
        if catalog.exists():
            data = json.loads(catalog.read_text(encoding="utf8"))
            self.models = {k: v for k, v in data.items() if not k.startswith("オリジナル/")}
        known = {gguf_path(v["urls"][0]) for v in self.models.values()}
        for path in Path("models").glob("*.gguf"):
            if path not in known:
                self.models[f"オリジナル/{path.stem}"] = dict(
                    max_gpu_layer=0, context_size=4096, urls=[path.name])

        if os.path.exists("gscript.json"):
            self.gscript=self.ssc.load_encrypt_json("gscript.json")
        else:
            self.gscript={}

    # ---- HTTP helpers ----
    def _post_json(self, path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        url = self.config.base_url.rstrip("/") + path
        r = requests.post(url, json=payload, timeout=self.config.timeout_sec)
        r.raise_for_status()
        return r.json()
    
    def _get_none(self,path: str):
        url = self.config.base_url.rstrip("/") + path
        r = requests.get(url, timeout=self.config.timeout_sec)
        r.raise_for_status()
        return r.json()

    def _try_generate_endpoints(self, payload: Dict[str, Any]) -> str:
        """
        KoboldCpp は環境によって返却形式が微妙に違うので、代表的な候補を試す。
        """
        candidates = [
            "/api/v1/generate",         # Kobold / KoboldCpp 互換でよく見る
            "/api/v1/generate/text",    # 亜種
            "/api/generate",            # 旧/簡易
        ]

        last_err: Optional[Exception] = None
        for p in candidates:
            try:
                data = self._post_json(p, payload)
                # 返却形式候補を吸収
                # 例1: {"results":[{"text":"..."}]}
                if isinstance(data, dict) and "results" in data and data["results"]:
                    item = data["results"][0]
                    if isinstance(item, dict) and "text" in item:
                        return str(item["text"])

                # 例2: {"text":"..."}
                if isinstance(data, dict) and "text" in data:
                    return str(data["text"])

                # 例3: {"data":{"text":"..."}}
                if isinstance(data, dict) and "data" in data and isinstance(data["data"], dict) and "text" in data["data"]:
                    return str(data["data"]["text"])

                # 形式が想定外ならダンプしてエラー扱い
                raise RuntimeError(f"未知のレスポンス形式: {json.dumps(data, ensure_ascii=False)[:400]}")

            except Exception as e:
                last_err = e

        raise RuntimeError(f"生成APIに接続できませんでした。base_url={self.config.base_url} / err={last_err}")

    # ---- Public API ----
    def generate(self, prompt: str, params: Dict[str, Any]) -> str:
        """
        prompt: 入力プロンプト
        params: temperature, top_k, top_p, repeat_penalty, max_length など
        """
        # Kobold系の一般的な payload 名に寄せる
        payload = {
            "prompt": prompt,
            "temperature": float(params.get("temperature", 0.7)),
            "top_k": int(params.get("top_k", 40)),
            "top_p": float(params.get("top_p", 0.95)),
            "rep_pen": float(params.get("repeat_penalty", 1.1)),
            # Koboldは max_length / max_context_length などが混在しがち
            "max_length": int(params.get("max_new_tokens", 400)),
        }
        return self._try_generate_endpoints(payload)
    
    def _extract_text_from_generate_resp(self, data: dict) -> str:
            if isinstance(data, dict) and "results" in data and data["results"]:
                return str(data["results"][0].get("text", ""))
            if isinstance(data, dict) and "text" in data:
                return str(data["text"])
            if isinstance(data, dict) and "data" in data and isinstance(data["data"], dict) and "text" in data["data"]:
                return str(data["data"]["text"])
            return ""

    def generate_polled_stream(self, prompt: str, params: Dict, header: str="", current_text: str="",cut_mode: str="シンプル",exepath: str="koboldcpp",max_tokens: int=1024) -> Iterator[str]:
        """
        途中経過は全文スナップショット。最後は生成リクエストの応答で確定する。
        """
        modelname=self._get_none("/api/v1/model")["result"]
        print(modelname)
        template=self.temps.templates["chatml"]
        for temp in self.temps.temp_name.keys():
            if temp in modelname:
                template=self.temps.templates[self.temps.temp_name[temp]]
        
        formated=self.comp_hub(cut_mode,header,current_text,template,exepath,max_tokens)

        
        if self.check_over_tokens(formated)+max_tokens>0:
            raise ValueError("設定がコンテキスト長を超えています")

        payload = {
            "prompt": formated,
            "temperature": float(params.get("temperature", 0.7)),
            "top_k": int(params.get("top_k", 40)),
            "top_p": float(params.get("top_p", 0.95)),
            "rep_pen": float(params.get("repeat_penalty", 1.1)),
            "max_length": int(params.get("max_new_tokens", 400)),
        }

        done = threading.Event()
        final = {"text": "", "err": None}

        def _run_generate():
            try:
                data = self._post_json("/api/v1/generate", payload)
                final["text"] = self._extract_text_from_generate_resp(data)
            except Exception as e:
                final["err"] = e
            finally:
                done.set()

        t = threading.Thread(target=_run_generate, daemon=True)
        t.start()

        previous = None
        while not done.wait(0.1):
            try:
                snapshot = self._extract_text_from_generate_resp(
                    self._post_json("/api/extra/generate/check", {})
                )
            except (requests.RequestException, ValueError, KeyError, TypeError):
                # Servers without polling still return the final generation response.
                done.wait()
                break
            if snapshot and snapshot != previous and not done.is_set():
                previous = snapshot
                yield snapshot

        if final["err"] is not None:
            raise RuntimeError(str(final["err"])) from final["err"]
        yield final["text"]

    def abort(self) -> None:
        """
        生成中断（対応している場合のみ）
        """
        for p in ["/api/v1/abort", "/api/abort"]:
            try:
                self._post_json(p, {})
                return
            except Exception:
                pass

    # ---- Optional: start/stop koboldcpp process ----
    def _read_output(self, proc, echo):
        # Drain the pipe even after startup. Send only fixed labels to the editor.
        with proc.stdout as stream:
            for raw in stream:
                line = raw.decode("utf8", errors="replace")
                if self._proc is proc and self.startup_stage:
                    stage = startup_stage(line)
                    if stage:
                        self.startup_stage = stage
                if echo:
                    try:
                        print(line, end="", flush=True)
                    except (OSError, ValueError):
                        echo = False

    def start(self, koboldcpp_exe: str, model_path: str, layers: int = 40, port: int = 5001,context_length: int = 2048, *, echo=True):
        """
        koboldcpp をプロセス起動したい場合用（任意）。
        koboldcpp_exe: koboldcpp の実行ファイルパス（例: ./koboldcpp.exe や ./koboldcpp）
        model_path: gguf のパス
        """
        if self._proc and self._proc.poll() is None:
            return "すでに起動しています。"

        cmd = [
            koboldcpp_exe,
            "--model", str(gguf_path(self.models[model_path]["urls"][0])),
            "--host", "127.0.0.1",
            "--port", str(port),
            "--gpulayers", str(layers),
            "--contextsize", str(context_length)
        ]
        self.startup_stage = "KoboldCpp を起動中（実行環境を準備）"
        self._proc = _launch_server(cmd, capture=True)
        threading.Thread(target=self._read_output, args=(self._proc, echo), daemon=True).start()
        self.not_first_gen=False

        # 起動待ち（雑に少し待つ）
        return f"起動コマンド: {' '.join(cmd)}"


    def stop(self) -> str:
        if not self._proc:
            return "起動していません。"
        _stop_server(self._proc)
        self._proc = None
        return "終了しました。"

    def reload_gscript(self,path: str):
        if os.path.exists(path):
            self.gscript=self.ssc.load_encrypt_json(path)
            return None

#コンテクスト長圧縮用処理
    def setting_aicompresser(self,exepath: str):
        if self.comp_proc and self.comp_proc.poll() is None:
            return "すでに起動しています。"
        path = ensure_model({"urls": [
            "https://huggingface.co/LiquidAI/LFM2.5-1.2B-JP-GGUF/resolve/main/LFM2.5-1.2B-JP-Q8_0.gguf?download=true"
        ]})
        cmd = [
            exepath,
            "--model", path,
            "--host", "127.0.0.1",
            "--port", "5015",
            "--gpulayers", "0",
            "--contextsize", "2048"
        ]
        self.comp_proc = _launch_server(cmd)
        return "起動完了"
    
    def stop_aicompesser(self):
        if not self.comp_proc:
            return "起動していません。"
        _stop_server(self.comp_proc)
        self.comp_proc = None
        return "終了しました。"
    
    def send_aicompresser(self,text: str):
        """
        prompt: 入力プロンプト
        params: temperature, top_k, top_p, repeat_penalty, max_length など
        """
        # Kobold系の一般的な payload 名に寄せる
        payload = {
            "prompt": "以下の文章を3文以内で要約してください。\n"+text,
            "temperature": 0.7,
            "top_k": 40,
            "top_p": 0.95,
            "rep_pen": 1.1,
            # Koboldは max_length / max_context_length などが混在しがち
            "max_length": 256,
        }

        """
        KoboldCpp は環境によって返却形式が微妙に違うので、代表的な候補を試す。
        """
        candidates = [
            "/api/v1/generate",         # Kobold / KoboldCpp 互換でよく見る
            "/api/v1/generate/text",    # 亜種
            "/api/generate",            # 旧/簡易
        ]

        last_err: Optional[Exception] = None
        for p in candidates:
            try:
                url = "http://127.0.0.1:5015"+p
                r = requests.post(url, json=payload, timeout=self.config.timeout_sec)
                r.raise_for_status()
                data = r.json()
                # 返却形式候補を吸収
                # 例1: {"results":[{"text":"..."}]}
                if isinstance(data, dict) and "results" in data and data["results"]:
                    item = data["results"][0]
                    if isinstance(item, dict) and "text" in item:
                        return str(item["text"])

                # 例2: {"text":"..."}
                if isinstance(data, dict) and "text" in data:
                    return str(data["text"])

                # 例3: {"data":{"text":"..."}}
                if isinstance(data, dict) and "data" in data and isinstance(data["data"], dict) and "text" in data["data"]:
                    return str(data["data"]["text"])

                # 形式が想定外ならダンプしてエラー扱い
                raise RuntimeError(f"未知のレスポンス形式: {json.dumps(data, ensure_ascii=False)[:400]}")

            except Exception as e:
                last_err = e

        raise RuntimeError(f"生成APIに接続できませんでした。base_url={self.config.base_url} / err={last_err}")
    
    def check_over_tokens(self,text: str):
        """
        最大コンテクスト長に対する入力プロンプトの超過量を計算
        
        :param self: 説明
        :param text: 説明
        :type text: str
        """
        token_values=int(self._post_json("/api/extra/tokencount",{"prompt":text})["value"])
        true_max_context_length=int(self._get_none("/api/extra/true_max_context_length")["value"])
        print(f"check current token {token_values}/{true_max_context_length}")
        return token_values-true_max_context_length
    
    def check_current_token(self,text: str):
        return int(self._post_json("/api/extra/tokencount",{"prompt":text})["value"])
    
    def simple_compresser(self,texts:list[str], header: str, template: str, max_tokens: int):
        text = "\n".join(texts)
        low, high = 0, len(text)
        while low < high:
            mid = (low + high) // 2
            if self.check_over_tokens(template.format(header + text[mid:])) + max_tokens <= 0:
                high = mid
            else:
                low = mid + 1
        return text[low:]

    def ai_compresser(self,texts:list[str], header: str, template: str, max_tokens: int):
        n = 20
        chunks = [texts[i:i + n] for i in range(0, len(texts), n)]
        if self.comp_proc and self.comp_proc.poll() is None:
            pass
        else:
            print(self.setting_aicompresser(exepath=self.config.kobold_path))
            def is_listening(host: str="127.0.0.1",port: int = 5015, timeout: float =0.3)-> bool:
                    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                        s.settimeout(timeout)
                        return s.connect_ex((host, port)) == 0
            deadline = time.monotonic() + 300
            while not is_listening():
                if self.comp_proc.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError("AI圧縮用KoboldCppの起動に失敗しました")
                time.sleep(0.1)
        over=True
        current_index=0
        comped_chunks=[]
        while over:
            comped_chunks.append(self.send_aicompresser("\n".join(chunks[current_index])))
            new_raw_text=""
            for item in comped_chunks:
                new_raw_text+=item
            for item in chunks[len(comped_chunks):]:
                new_raw_text+="\n".join(item)
            new_texts=template.format(header + new_raw_text)
            length=self.check_over_tokens(new_texts)
            if length+max_tokens<0:
                over=False
            current_index+=1
        return new_raw_text
    
    def comp_hub(self,mode: str,header: str, current_text:str, template: str,exepath: str, max_tokens: int):  
        formatted=template.format(header+current_text)
        if self.check_over_tokens(formatted)+max_tokens<0:
            return formatted
        if self.check_over_tokens(template.format(header)) + max_tokens > 0:
            raise ValueError("設定・選択範囲を短くするか、生成量を減らしてください")
        texts=current_text.split("\n")
        print(mode)
        mode_dict={
            "シンプル":1,
            "AI圧縮":2
        }
        match mode_dict[mode]:
            case 1:
                print(1)
                self.stop_aicompesser()
                result=self.simple_compresser(texts,header,template,max_tokens)
            case 2:
                print(2)
                result=self.ai_compresser(texts,header,template,max_tokens)
            case _:
                result=""
                print(3)
        return template.format(header+result)