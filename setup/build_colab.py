"""Build the standalone Colab notebook. Include tracked application inputs only."""
import base64
from io import BytesIO
import json
import tomllib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    "backend.py", "cipher.py", "chat_template.py", "gscript.json", "models/llm.json",
    "maintenance/__init__.py", "maintenance/downloads.py", "maintenance/kobold.py",
    "novel/__init__.py", "novel/projects.py", "novel/writing.py",
    "colab/__init__.py", "colab/bridge.py", "colab/client.js", "colab/editor.css",
    "frontend/public/app.js", "frontend/public/style.css", "LICENSE",
)


def payload():
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        for name in FILES:
            data = (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
            archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
        for package in ("react", "react-dom", "scheduler", "lucide-react"):
            archive.writestr(ZipInfo("licenses/" + package + ".txt"),
                             (ROOT / "frontend/node_modules" / package / "LICENSE").read_bytes())
    return base64.b64encode(buffer.getvalue()).decode()


def cell(kind, name, text):
    result = dict(cell_type=kind, metadata={"id": name}, id=name, source=text.strip().splitlines(True))
    if kind == "code":
        result["metadata"]["cellView"] = "form"
        result.update(execution_count=None, outputs=[])
    return result


def notebook():
    import textwrap
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf8"))["project"]["version"]
    install = '''#@title ① 執筆環境を準備（アプリを同梱）
import base64, io, os, sys, tempfile, zipfile
from pathlib import Path
import requests
from google.colab import output
if sys.version_info < (3, 11):
    raise RuntimeError("Python 3.11 以上のランタイムを選んでください")
if globals().get("_osu_close"):
    _osu_close()
    _osu_close = None
if "_osu_dir" not in globals():
    _osu_dir = Path(tempfile.mkdtemp(prefix="osuchitsu-"))
os.chdir(_osu_dir)
if str(_osu_dir) not in sys.path:
    sys.path.insert(0, str(_osu_dir))
_osu_zip = """PAYLOAD"""
with zipfile.ZipFile(io.BytesIO(base64.b64decode(_osu_zip))) as package:
    package.extractall(_osu_dir)
del _osu_zip
from colab.bridge import show
print("準備完了。②を実行してください。")'''.replace("PAYLOAD", "\n".join(textwrap.wrap(payload(), 128)))
    cells = [
        cell("markdown", "intro", f"""# ENACCHI ｜ Google Colab 版 v{version}

PC の Chrome を推奨します。スマホは試験対応です。

1. 「ランタイム」→「ランタイムのタイプを変更」で、利用できれば T4 GPU を選択します。CPU で試す場合はモデル起動前に GPU レイヤーを 0 にします。
2. ①の再生ボタンを押し、「準備完了」が表示されたら②を実行します。「すべてのセルを実行」も使えます。
3. ②の下に執筆画面が表示されます。スマホでは「執筆画面を開く」をタップします。

モデル起動時は GitHub と Hugging Face からダウンロードします。大型モデルでは取得と読み込みに 10 分以上かかることがあります。

**最初はテスト原稿を使用してください。** 作品の読込とダウンロードはブラウザ内で行います。生成時は現在の章・構成・適用する人物や世界・指示と必要な変換設定が Colab に送られます。変換辞書の読込・書出しもランタイムで処理します。Drive のマウント、外部公開 URL、トンネルは使用しません。

出力欄を閉じる、再実行する、接続を切る前に、必ず **JSON保存** で端末に退避してください。ブラウザの一時保存は復元を保証しません。ノートブックそのものの保存は作品の保存にはなりません。

[Colab の利用条件](https://research.google.com/colaboratory/faq.html) を確認し、ノートブック内で対話的に使ってください。ランタイムの利用時間と GPU の提供には制限があります。"""),
        cell("code", "setup", install),
        cell("markdown", "guide", """### ② 執筆画面
画面が表示されたら「AI接続」→「動作確認用/LFM2.5-1.2B-JP-Q8_0」→「起動」。初回は約 2 GB の取得が必要です。「接続済み」になったら本文を入力して「続きを生成」→「採用」。既存の作品は「ファイル」→「JSONを別作品として開く」から読み込めます。読み込みでモデルが切り替わった場合は再度起動してください。

生成やダウンロード中は他のセルを実行しないでください。画面を作り直す前に必ず作品をダウンロードしてください。"""),
        cell("code", "editor", '''#@title ② 執筆画面を開く
if globals().get("_osu_close"):
    _osu_close()
_osu_close = show()'''),
        cell("markdown", "end", """### 終了するとき
作品JSONをダウンロードして内容を確認し、「接続」→「停止」を押してください。最後に「ランタイム」からセッションを切断・削除します。ランタイムを削除すると、取得したモデルも消えます。次回は①から実行して作品JSONを開いてください。"""),
    ]
    return dict(nbformat=4, nbformat_minor=5, cells=cells,
                metadata={"kernelspec": {"display_name": "Python 3", "name": "python3", "language": "python"},
                          "colab": {"provenance": [], "private_outputs": True}})


if __name__ == "__main__":
    path = ROOT / "colab/osuChitsu.ipynb"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(notebook(), ensure_ascii=False, indent=1)+"\n", encoding="utf8", newline="\n")
    print(path, path.stat().st_size)
