import time
from typing import List, Tuple
import os
import threading
import socket
from backend import KoboldCppBackend,KoboldCppConfig
from gscript_edit import Gscript_editer
import git_controll as gic
import json
import signal
import pathlib
import sys
from ui.library import library_panel, bind_library
from maintenance import kobold
from maintenance.downloads import ensure_model
from ui.editor import editor_panel, bind_editor
import shutil

import gradio as gr


def is_pyinstaller_bundle() -> bool:
    return bool(getattr(sys, "frozen", False))


def prepare_runtime_environment() -> None:
    if is_pyinstaller_bundle():
        app_dir = pathlib.Path(sys.executable).resolve().parent
        bundled_dir = pathlib.Path(getattr(sys, "_MEIPASS", app_dir))
    else:
        app_dir = pathlib.Path(__file__).resolve().parent
        bundled_dir = app_dir

    os.chdir(app_dir)

    for source, destination in [
        (bundled_dir / "models" / "llm.json", app_dir / "models" / "llm.json"),
        (bundled_dir / "gscript.json", app_dir / "gscript.json"),
    ]:
        if source.exists() and not destination.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)



# =========================
# UI helpers (undo/redo)
# =========================

def _undo(current: str, undo_stack: List[str], redo_stack: List[str]) -> Tuple[str, List[str], List[str]]:
    undo_stack = list(undo_stack)
    redo_stack = list(redo_stack)

    if not undo_stack:
        return current, undo_stack, redo_stack

    prev = undo_stack.pop()
    redo_stack.append(current)
    return prev, undo_stack, redo_stack


def _redo(current: str, undo_stack: List[str], redo_stack: List[str]) -> Tuple[str, List[str], List[str]]:
    undo_stack = list(undo_stack)
    redo_stack = list(redo_stack)

    if not redo_stack:
        return current, undo_stack, redo_stack

    nxt = redo_stack.pop()
    undo_stack.append(current)
    return nxt, undo_stack, redo_stack


def build_ui() -> gr.Blocks:
    backend = KoboldCppBackend(KoboldCppConfig(base_url="http://127.0.0.1:5001"))
    gse=Gscript_editer()

    with gr.Blocks(title="osuChitsu") as demo:
        # undo/redo stacks
        undo_stack = gr.State([])  # List[str]
        redo_stack = gr.State([])  # List[str]
        gscripts_state=gr.State(backend.gscript)
        gsc_edit_state=gr.State({}) #dict
        gsc_edit_state_text=gr.State([]) #List[str]

        library = library_panel()
        with gr.Row():
            with gr.Column(scale=2, min_width=480):
                editor = editor_panel()
                output_display, undo_btn, redo_btn = editor[:3]

            with gr.Column(scale=1):
                with gr.Tabs():
                    with gr.TabItem("構成"):
                        with gr.Accordion("文章構成"):                      
                            title = gr.Textbox(label="タイトル", lines=2,max_lines=2)
                            genre = gr.Textbox(label="ジャンル", lines=2,max_lines=2)
                            characters = gr.Textbox(label="登場人物", lines=4,max_lines=4,placeholder="例)\n名前\n○○\n特徴\n一人称は□□、職業は△△")
                            background=gr.Textbox(label="舞台背景", lines=4,max_lines=4)
                            additional = gr.Textbox(label="続きの展開", lines=4,max_lines=4)
                        with gr.Accordion("その他",open=False):
                            with gr.Column():
                                replace_token=gr.Checkbox(False,label="ガタライズスクリプト")
                                original_gscripts=gr.Checkbox(False,label="オリジナルのガタライズスクリプトを使用")
                            original_file=gr.File(visible="hidden")
                            
                    with gr.TabItem("人物・世界"):
                        gr.Markdown("種類に「人物」または「世界」を入力。名前や別名が本文・展開・書き直し指示に出た設定を生成時に追加します。「常時適用」にチェックすると、名前の一致に関係なく追加します。名前は必須です。")
                        lore = gr.Dataframe(headers=["種類", "名前", "別名（読点区切り）", "設定", "常時適用"],
                                            column_count=5, datatype=["str"] * 4 + ["bool"], type="array", interactive=True)

                    with gr.TabItem("パラメータ"):
                        temperature = gr.Slider(0.0, 1.0, value=0.7, step=0.05, label="temperature", interactive=True,info="このパラメータが高いほど意外性のある文章になります。")
                        top_k = gr.Slider(1, 64, value=40, step=1, label="top_k", interactive=True,info="このパラメータが高いほどより多様な語彙を使用するようになります。")
                        top_p = gr.Slider(0.01, 1.0, value=0.95, step=0.01, label="top_p", interactive=True,info="このパラメータが高いほどより多様な語彙を使用するようになります。")
                        repeat_penalty = gr.Slider(0, 2.0, value=1.1, step=0.1, label="repeat_penalty", interactive=True, info="このパラメータが高いほど同じ文章の繰り返しを抑制します。")                      
                        max_new_tokens = gr.Slider(64, 2048, value=512, step=32, label="max_new_tokens", interactive=True,info="1度に生成する文章量を決定します。")
                        cut_mode=gr.Radio(["AI圧縮","シンプル"],label="context長圧縮方式",interactive=True,value="シンプル")
                        

                    with gr.TabItem("KoboldCpp"):
                        
                        if backend.models:
                            model_list=[item for item in backend.models.keys()]
                            model_choice = gr.Dropdown(
                            model_list,
                            label="モデル選択",
                            interactive=True
                        )
                            gr.Markdown("以下のパラメータは使用するPCのビデオメモリ、メインメモリを確認しながら調整してください<br>許容値を超えた場合、起動に失敗することがあります")
                            layers= backend.models[model_list[0]]["max_gpu_layer"]
                            layers= gr.Slider(-1, layers, value=-1, step=1, label="layers",info="大きいほどGPUを重点的に使用します。\nビデオメモリが小さい場合は小さくしてください。\nCPU生成の場合は0にしてください。")
                            
                        else:
                            model_choice = gr.Dropdown(
                            [],
                            label="モデル選択",
                            interactive=True
                        )
                            gr.Markdown("以下のパラメータは使用するPCのビデオメモリ、メインメモリを確認しながら調整してください<br>許容値を超えた場合、起動に失敗することがあります")
                            layers = gr.Slider(-1, 0, value=-1, step=1, label="layers",info="大きいほどGPUを重点的に使用します。\nビデオメモリが小さい場合は小さくしてください。\nCPU生成の場合は0にしてください。")
                        context_length = gr.Slider(2048, 262144, value=2048, step=2048, label="context_length", interactive=True,info="LLMが参照できる文章量を指定します。長編や設定の細かい作品では大きくしてください。\nビデオメモリが小さい場合は小さくしてください。")
                        with gr.Row():
                            start_btn = gr.Button("起動",variant="primary")
                            stop_btn = gr.Button("終了",variant="stop")
                        koboldcpp_exe = gr.Textbox(
                            label="koboldcpp 実行ファイルパス（起動する場合のみ）",
                            placeholder="例: ./koboldcpp  または  C:\\path\\koboldcpp.exe",
                            value="koboldcpp",
                        )
                        base_url = gr.Textbox(label="base_url", value="http://127.0.0.1:5001", interactive=True)
                        status = gr.Markdown("")

                    with gr.TabItem("保存/終了"):
                        extxt=gr.DownloadButton("現在の章をTXT保存")
                        exjson=gr.DownloadButton("現在の章＋基本設定をJSON保存（旧形式）")
                        imjson=gr.Button("設定＋出力をjsonファイルから読み込む")
                        uploadfile=gr.File(visible="hidden",interactive=True)
                        file_status=gr.Markdown("           下の青い文字を押してダウンロードしてください",visible="hidden")
                        downloadfile=gr.File(visible="hidden",interactive=False,show_label=False)
                        gr.Markdown(f"**起動時の本体**　{gic.version()}")
                        with gr.Row(visible=not is_pyinstaller_bundle()):
                            check_app_btn = gr.Button("本体の更新を確認")
                            update_button = gr.Button("本体を更新")
                        versions = gr.Textbox(label="同梱KoboldCpp", value=kobold.installed(), interactive=False)
                        with gr.Row():
                            check_btn = gr.Button("最新版を確認")
                            install_btn = gr.Button("同梱KoboldCppを更新")
                        update_status = gr.Textbox(label="更新結果", interactive=False)
                        exit_button=gr.Button("アプリ終了",variant="stop")
                    
                    with gr.TabItem("ガタライズスクリプト作成"):
                        gscfile_edit=gr.File(label="編集したいガタライズスクリプト")
                        gsc_key=gr.Textbox(label="変換したい言葉",info="置き換えたい言葉を入力",placeholder="例: 俺")
                        gsc_value=gr.Textbox(label="変換先の言葉",info="置き換え後の言葉の候補を入力、複数ある場合は「,」で区切る",placeholder="例: 俺は一気に野獣モード,オレ,俺")
                        gsc_add=gr.Button("追加する")
                        gsc_word=gr.Dropdown(label="削除したい語彙")
                        gsc_remove_button=gr.Button("選択した語彙を削除")
                        gsc_save_button=gr.Button("ガタライズスクリプトを保存する")
                        gsc_output_edit=gr.File(label="作成済みファイル",visible="hidden",interactive=False)

                free_instr = gr.Textbox(
                    label="自由指示文",
                    lines=10,
                    placeholder="LLMへの指示を入力",
                    max_lines=10
                )

        # ---- events ----
        def reload_gscripts(path:str):
            backend.reload_gscript(path)
            return backend.gscript
        original_file.upload(reload_gscripts,inputs=[original_file],outputs=[gscripts_state]).then(lambda x:gr.update(visible="hidden"),
                                                                                                inputs=[original_file],outputs=[original_file])

        def switch_bool(bl:bool):
            if bl:
                return gr.update(visible=True)
            else:
                return gr.update(value=None,visible="hidden")
        
        def switch_dict(bl:bool,current:dict):
            if not bl:
                backend.reload_gscript("gscript.json")
                return backend.gscript
            else:
                return current
        original_gscripts.input(switch_bool,inputs=[original_gscripts],outputs=[original_file]).then(switch_dict,inputs=[original_gscripts,gscripts_state],
                                                                                                    outputs=[gscripts_state])

        def on_change_base_url(new_url: str):
            backend.config.base_url = new_url
            return f"base_url を {new_url} に設定しました。"
        
        def on_change_kobold_path(new_path: str):
            backend.config.kobold_path=new_path
            return None

        base_url.change(on_change_base_url, inputs=[base_url], outputs=[status])
        koboldcpp_exe.change(on_change_kobold_path,inputs=[koboldcpp_exe],outputs=[])

        def on_undo(current_text: str, undo_stack: List[str], redo_stack: List[str]):
            new_text, undo_stack, redo_stack = _undo(current_text, undo_stack, redo_stack)
            return new_text, undo_stack, redo_stack

        def on_redo(current_text: str, undo_stack: List[str], redo_stack: List[str]):
            new_text, undo_stack, redo_stack = _redo(current_text, undo_stack, redo_stack)
            return new_text, undo_stack, redo_stack

        undo_btn.click(on_undo, inputs=[output_display, undo_stack, redo_stack], outputs=[output_display, undo_stack, redo_stack])
        redo_btn.click(on_redo, inputs=[output_display, undo_stack, redo_stack], outputs=[output_display, undo_stack, redo_stack])
        
        def progress_cb(progress):
            def report(done, total):
                progress(done / total, desc=f"{done / 1048576:.1f} / {total / 1048576:.1f} MiB")
            return report

        def check_release():
            try:
                return f"{kobold.installed()}　／　最新 {kobold.latest()[0]}"
            except Exception as exc:
                return f"確認失敗　{exc}"

        def install_release(progress=gr.Progress()):
            if any(proc and proc.poll() is None for proc in (backend._proc, backend.comp_proc)):
                return kobold.installed(), "先にKoboldCppを終了してください"
            try:
                message = kobold.install(progress_cb(progress))
            except Exception as exc:
                message = f"更新失敗　{exc}"
            return kobold.installed(), message

        def on_start(exe, model, layers, base_url, context_length, progress=gr.Progress()):
            backend.config.base_url = base_url
            if not exe.strip():
                yield "外部KoboldCppを使用します。"
                return
            if model not in backend.models:
                yield "モデルを選択してください"
                return
            try:
                if exe.strip() in ("koboldcpp", "koboldcpp.exe") and not kobold.TARGET.exists():
                    yield "KoboldCppを取得中"
                    kobold.install(progress_cb(progress))
                yield "モデルを確認中"
                ensure_model(backend.models[model], progress_cb(progress))
            except Exception as exc:
                yield f"取得失敗　{exc}"
                return
            try:
                port=5001
                if not base_url.endswith("5001"):
                    try:
                        port=int(base_url.split(":")[-1])
                    except Exception:
                        port=5001
                msg = backend.start(exe.strip(), model, layers=layers, port=port,context_length=context_length)
                def is_listening(host: str="127.0.0.1",port: int = port, timeout: float =0.3)-> bool:
                    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                        s.settimeout(timeout)
                        return s.connect_ex((host, port)) == 0
                deadline=time.time()+300
                while time.time()<deadline:
                    if is_listening():
                        yield "起動完了"
                        break
                    else:
                        if backend._proc and backend._proc.poll() is not None:
                            yield "KoboldCppが起動中に終了しました。ログを確認してください"
                            return
                        yield f"{msg}\n起動中"
                        time.sleep(0.5)
                if time.time()>deadline:
                    yield "起動失敗"
            except Exception as e:
                yield {status:f"起動失敗: {e}"}

        def on_stop():
            try:
                backend.stop_aicompesser()
                return backend.stop()
            except Exception as e:
                return f"終了失敗: {e}"
        
        def load_model_config(modelname):
            if modelname in backend.models.keys():
                new_layer= backend.models[modelname]["max_gpu_layer"]
            else:
                new_layer=0
            return gr.Slider(-1, new_layer, value=-1, step=1, label="layers",info="大きいほどGPUを重点的に使用します。ビデオメモリが小さい場合やCPUで生成したい場合は小さくしてください。")
        
        def on_exit():
            """
            1) koboldcpp 停止
            2) gradio を閉じる（可能なら）
            3) プロセス強制終了（サーバごと落ちる）
            """
            # 先に koboldcpp を止める（あなたの backend.stop() を使う）
            try:
                backend.stop()
                backend.stop_aicompesser()
            except Exception:
                pass
            
            # 「UIにメッセージを返す」ために、終了は少し遅らせる
            def _shutdown_later():
                time.sleep(0.3)  # ブラウザへレスポンスを返す猶予
                try:
                    demo.close()   # ポート解放のため（効かない環境もある）
                except Exception:
                    pass
                os._exit(0)       # これが “サーバごと落とす” 本体

            threading.Thread(target=_shutdown_later, daemon=True).start()

            return "アプリを終了しました\nこの画面を閉じてください"
        
        def export_txt(text:str):
            os.makedirs("output",exist_ok=True)
            filename=f"output/{time.strftime('%Y%m%d-%H%M%S')}.txt"
            with open(filename,mode="w",encoding="utf-8")as f:
                text=text
                f.write(text)
            return filename
        
        def export_json(main:str,title:str,genre:str,characters:str,background:str,add:str,free_instr:str,temperature:float,top_k:int,top_p:float,repeat:float,token:int,model:str,layers:int,context:int,undo:list,redo:list):
            os.makedirs("output",exist_ok=True)
            datas={
                "main":main,
                "title":title,
                "genre":genre,
                "characters":characters,
                "background":background,
                "add":add,
                "inst":free_instr,
                "params":{
                    "temp":temperature,
                    "top_k":top_k,
                    "top_p":top_p,
                    "repeat":repeat,
                    "tokens":token
                },
                "koboldcpp":{
                    "modelname":model,
                    "layers":layers,
                    "context":context
                },
                "dolist":{
                    "undo":undo,
                    "redo":redo
                }
            }
            filename=f"output/{time.strftime('%Y%m%d-%H%M%S')}.json"
            with open(filename,mode="w",encoding="utf-8")as f:
                json.dump(datas,f,ensure_ascii=False)
            return filename
        
        def import_json(path:str,currentmodel: str):
            if os.path.exists(path):
                with open(path,mode="r",encoding="utf-8")as f:
                    datas=json.load(f)
                    param=datas["params"]
                    if "llamacpp" in datas:
                        kobo=datas["llamacpp"]
                    else:
                        kobo=datas["koboldcpp"]
                    if kobo["modelname"] in backend.models.keys():
                        modelname=kobo["modelname"]
                        modellayer=kobo["layers"]
                        modelcontext=kobo["context"]
                    else:
                        modelname=currentmodel
                        modellayer=0
                        modelcontext=2048
                    dolist=datas["dolist"]
                    return datas["main"],datas["title"],datas["genre"],datas["characters"],datas["background"],datas["add"],datas["inst"],\
                        param["temp"],param["top_k"],param["top_p"],param["repeat"],param["tokens"],modelname,modellayer,\
                            modelcontext,dolist["undo"],dolist["redo"]
            else:
                return "","","","","","","",1.0,40,0.95,1.1,64,"",30,2048,[],[]
        
        ###ガタライズスクリプト作成編集タブ用
        def reload_dropdown(list:list):
            return gr.update(choices=list)
        
        gscfile_edit.upload(
            gse.load_gsc,inputs=[gscfile_edit],outputs=[gsc_edit_state]
            ).then(
            gse.dictkey_to_list,inputs=[],outputs=[gsc_edit_state_text]
            ).then(
            reload_dropdown,inputs=[gsc_edit_state_text],outputs=[gsc_word]
        )
        gsc_remove_button.click(
            gse.remove_from_loaded,inputs=[gsc_word],outputs=[gsc_edit_state_text]
        ).then(
            reload_dropdown,inputs=[gsc_edit_state_text],outputs=[gsc_word]
        )
        gsc_add.click(gse.add_gsc,inputs=[gsc_key,gsc_value],outputs=[gsc_edit_state]).then(
            gse.dictkey_to_list,inputs=[],outputs=[gsc_edit_state_text]
        ).then(
            reload_dropdown,inputs=[gsc_edit_state_text],outputs=[gsc_word]
        ).then(
            lambda x: gr.update(value=""),inputs=[gsc_key],outputs=[gsc_key]
        ).then(
            lambda x: gr.update(value=""),inputs=[gsc_value],outputs=[gsc_value]
        )
        gsc_save_button.click(
            gse.save_to_json,inputs=[],outputs=[gsc_output_edit]
        ).then(
            lambda x:gr.update(visible=True),inputs=[gsc_output_edit],outputs=[gsc_output_edit]
        )
        ###



        start_btn.click(on_start, inputs=[koboldcpp_exe, model_choice, layers, base_url, context_length],
                        outputs=status, concurrency_id="runtime", concurrency_limit=1).then(
                            kobold.installed, outputs=versions)
        check_btn.click(check_release, outputs=versions)
        install_btn.click(install_release, outputs=[versions, update_status],
                          concurrency_id="runtime", concurrency_limit=1)
        stop_btn.click(on_stop, inputs=[], outputs=[status])
        model_choice.change(load_model_config,inputs=[model_choice],outputs=[layers])
        if not is_pyinstaller_bundle():
            check_app_btn.click(gic.check_app, outputs=update_status, concurrency_id="git")
            update_button.click(gic.update_enacchi, outputs=update_status, concurrency_id="git")
        extxt.click(export_txt,inputs=[output_display],outputs=[downloadfile]).then(lambda x:gr.update(visible=True),
                                                                        inputs=[file_status],outputs=[file_status]).then(lambda x:gr.update(visible=True),
                                                                                                                        inputs=[downloadfile],outputs=[downloadfile])
        exjson.click(
            export_json,inputs=[output_display,title,genre,characters,background,additional,free_instr,temperature,top_k,top_p,repeat_penalty,max_new_tokens,model_choice,layers,context_length,undo_stack,redo_stack],
                    outputs=[downloadfile]
                    ).then(
                        lambda x:gr.update(visible=True),inputs=[file_status],outputs=[file_status]
                        ).then(
                            lambda x:gr.update(visible=True),inputs=[downloadfile],outputs=[downloadfile])
        imjson.click(lambda x:gr.File(value=None,visible=True),inputs=[uploadfile],outputs=[uploadfile])
        fields = dict(title=title, genre=genre, characters=characters, background=background,
                      additional=additional, free_instr=free_instr, lore=lore)
        params = [temperature, top_k, top_p, repeat_penalty, max_new_tokens]
        identity = bind_library(demo, library, fields, output_display, undo_stack, redo_stack,
                                exit_button, on_exit, uploadfile, model_choice,
                                params + [model_choice, layers, context_length], import_json)
        bind_editor(editor, identity, fields, backend,
                    params + [cut_mode, koboldcpp_exe, replace_token, gscripts_state],
                    undo_stack, redo_stack)
        downloadfile.download(lambda x:gr.update(visible="hidden"),inputs=[file_status],outputs=[file_status])

    demo.queue(default_concurrency_limit=1)
    return demo

def cleanup():
    if os.path.exists("output"):
        for file in pathlib.Path("output").iterdir():
            if file.is_file():
                file.unlink()

def signal_handler(signum,frame)->None:
    sys.exit(1)

def print_message(text: str):
    print(text)
    return None

def main():
    prepare_runtime_environment()
    signal.signal(signal.SIGTERM,signal_handler)
    try:
        demo = build_ui()
        threading.Thread(target=print_message,args=("-"*80+"\nブラウザが自動的に開かない場合は以下のURLをCtrl+クリックしてください\n"+("-"*80),)).run()
        demo.launch(inbrowser=True)
    finally:
        cleanup()


if __name__ == "__main__":
    main()
