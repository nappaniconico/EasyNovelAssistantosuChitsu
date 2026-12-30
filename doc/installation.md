# Windows での導入・更新

[README](../README.md) ｜ [使い方](usage.md) ｜ [困ったとき](troubleshooting.md)

書き込み可能な専用フォルダを使います。AIを使う場合は、モデル本体のほかダウンロード中の一時ファイルや更新用の空き容量も確保してください。すでに作品がある場合は、下の「移行」を先に確認してください。

## 配布用 EXE

[Releases](https://github.com/nappaniconico/EasyNovelAssistantosuChitsu/releases) で利用する版のファイル名を確認します。配布がない場合はソース版を選びます。

- Windows x64 用の ZIP を「すべて展開」し、展開先で `osuChitsu.exe` を起動します。Python・Git・Node.js の導入は不要です。初回に設定ファイルが作られます。モデルと KoboldCpp は別途取得します。
- ダウンロードの確認には同時配布の SHA256SUMS.txt を使えます。PowerShell で `Get-FileHash -Algorithm SHA256 .\osuChitsu-v0.1.1-windows-x64.zip` を実行し、表示された値と比較します。バージョンに合わせてファイル名を変更してください。

## ワンステップ導入（Windows x64）

1. [公式リポジトリの BAT](https://github.com/nappaniconico/EasyNovelAssistantosuChitsu/blob/main/onestep-install.bat) を「Download raw file」で保存します。拡張子が .bat.txt や .html になっていないか確認します。
2. 専用の親フォルダに BAT を置き、ダブルクリックします。ダウンロードしたプログラムは入手元と内容を確認してから実行してください。
3. 画面に表示される4段階が終わるのを待ちます。

| 段階 | 実行内容 |
| --- | --- |
| 1 | 既存 Git を探し、なければ Git for Windows の PortableGit を取得。GitHub の配布情報と SHA-256 を照合して展開 |
| 2 | 隣の EasyNovelAssistantosuChitsu に main を取得。既存の同一取得元・main では追跡ファイルの変更を確認し、早送り更新 |
| 3 | 既存の uv を探し、なければ Astral の公式スクリプトでユーザー環境に導入 |
| 4 | uv sync --locked --no-dev で Python とライブラリを .venv に準備 |

成功すると React 版が開きます。導入だけ行う場合は親フォルダの PowerShell で `.\onestep-install.bat --no-launch` を実行します。次回は本体フォルダ内の `launch.bat` を使います。手順の途中で中断した場合は [エラー別の対処](troubleshooting.md) を確認してください。

## 手動導入

Git と [uv](https://docs.astral.sh/uv/getting-started/installation/) が利用できる場合は PowerShell で次を実行します。リポジトリを取得済みなら、そのルートで3行目から始めます。

```powershell
git clone https://github.com/nappaniconico/EasyNovelAssistantosuChitsu.git
Set-Location EasyNovelAssistantosuChitsu
uv sync --locked --no-dev
.\launch.bat
```

Python 3.11 以上を導入済みなら、ソース一式を展開して `launch.bat` を直接実行しても初回環境を構築できます。uv を使わず手動で環境を用意する場合は以下を実行します。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\launch.bat
```

以前の `launch_react.bat` も同じ画面を起動します。ブラウザが開かなければ端末の URL を確認します（通常 7861）。React 版では「AI接続」から初回のローカル起動時に KoboldCpp と選択モデルを取得できます。KoboldCpp だけ先に導入する場合は環境構築後に `.\setup\download_koboldcpp.bat` を実行します。

## 更新

- Git 版は先に作品を保存し、「KoboldCpp」→「更新を確認」→「本体を更新」を使います。成功後は保存して終了し、再起動します。導入用 BAT を再実行する場合は先にアプリを終了します。
- Windows ポータブル版 v0.1.1 以降は「接続」→「本体の更新を確認」で公式 GitHub Releases を確認できます。「起動時にGitHubで更新を確認」と「プレリリースも含める」は個別に選択できます。どちらも初期状態はオフです。更新確認では作品の内容は送信しません。
- 変更内容を確認し、必要な候補を退避して作品JSONを書き出し、KoboldCpp を停止します。他の画面や同じフォルダのアプリを閉じてから「更新して再起動」を選択します。作品保存と ZIP の SHA-256 照合後、EXE を入れ替えます。旧版は osuChitsu.exe.bak に残ります。更新には Windows PowerShell を使います。
- 新しいモデル定義を追加し、前回の同梱内容と一致する定義だけを更新します。自分で編集した定義、GGUF、辞書、作品は保持します。ガイド類を更新する場合は配布 ZIP を展開してください。
- v0.1.0 からの初回更新や手動更新では、アプリ終了後に配布 ZIP を別のフォルダに展開し、既存の EXE を退避してから新しい EXE をコピーします。
- 同梱 KoboldCpp は本体とは別更新です。AIを停止してから「最新版を確認」→「同梱版を更新」。既存の実行ファイルは更新時に koboldcpp.exe.bak に退避されます。

## 移行

旧 Gradio 版からは終了後に projects をバックアップします。旧形式JSONで移せるのは書き出した章と基本設定です。複数章や個別設定がある場合は projects を優先します。

1. React で設定や採用履歴も持ち出す場合は、作品を閉じる前に「作品JSON保存（推奨）」で書き出します。未採用の候補は別途コピーします。
2. 「保存して終了」後、全作品のバックアップには本体と同じ階層の projects フォルダを別の場所にコピーします。必要に応じて models 内の GGUF、独自のモデル定義、gscript.json、output も保管します。
3. 移行先で「JSONを別作品として開く」を使うか、未使用の環境で起動前に projects をコピーします。既存ファイルを上書きしないでください。両方行うと作品が重複します。
4. 章数、本文、人物・世界を確認し、移行先で接続先と実行ファイルを設定します。移行元は確認が終わるまで残します。
