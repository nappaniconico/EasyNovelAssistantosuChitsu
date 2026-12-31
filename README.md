# ENACCHI ・ EasyNovelAssistantosuChitsu

Windows 10 / 11 と Linux x86_64（Ubuntu 24.04 で検証）で動く小説執筆アプリです。ブラウザで章や登場人物を管理し、KoboldCpp を使って続きや書き直しの候補を作れます。**本文の編集と保存は、AIを起動する前から使えます。**

Easy Novel Assistant に着想を得て独立開発しました。現行版は React + FastAPI に統一しました。以前の画面は [legacy-gradio](https://github.com/nappaniconico/EasyNovelAssistantosuChitsu/tree/legacy-gradio) に保管しています。

## どれを使えばいい？

| 状況 | 選ぶもの |
| --- | --- |
| Python を入れずに使いたい | [配布ページ](https://github.com/nappaniconico/EasyNovelAssistantosuChitsu/releases) から Windows x64 用 ZIP を取得し、展開して `osuChitsu.exe` を起動 |
| Windows x64 で初めて導入する、Git で更新したい | 下のワンステップ導入 |
| Linux x86_64 で使いたい | 配布用の linux-x64.tar.gz またはソース版の bash launch.sh |
| Windows で手元にソース版がある | 同じフォルダの `launch.bat` を起動。再インストールは不要 |

## Google Colab 版

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/nappaniconico/EasyNovelAssistantosuChitsu/blob/main/colab/osuChitsu.ipynb)

ボタンから最新版を開き、①と②を順に実行します。PC の Chrome を推奨します。スマホは試験対応です。生成時には現在の章や設定を Colab に送信します。

ボタンで開けない場合は [osuChitsu.ipynb](colab/osuChitsu.ipynb) をダウンロードして Colab にアップロードしてください。スマホでは②の出力にある「執筆画面を開く」をタップします。アプリの公開URLや Google Drive のマウントは不要です。**セルを再実行する前に「JSON保存」で作品を端末に保存してください。** [動作確認とデータの扱い](doc/colab.md)

## Linux 版

[Releases](https://github.com/nappaniconico/EasyNovelAssistantosuChitsu/releases) の linux-x64.tar.gz をホームディレクトリなどに展開し、展開先で次を実行します。

```bash
./osuChitsu
```

ソース版は uv または Python 3.11 以上と venv を用意し、リポジトリのルートで `bash launch.sh` を実行します。WSL2 などでは `--no-browser` を付け、端末の URL を開いてください。[詳しい手順](doc/installation.md)

## Windows ポータブル版（おすすめ）

Releases の Assets でファイル名が `-windows-x64.zip` で終わるものを選び、「すべて展開」します。展開先の `osuChitsu.exe` をダブルクリックします。初回は書き込み可能な新しいフォルダを使い、旧版からは [移行手順](doc/installation.md) を確認してください。ZIP 内から直接起動しないでください。

## Windows ワンステップ導入

1. [onestep-install.bat を開く](https://github.com/nappaniconico/EasyNovelAssistantosuChitsu/blob/main/onestep-install.bat)。GitHub の「Download raw file」で保存します。
2. 書き込み可能な専用フォルダ（例 `C:\Users\自分の名前\osuChitsu`）に **このファイルだけ** を置き、ダブルクリックします。既存のアプリ本体の中には置きません。
3. 必要な Git・uv・Python とライブラリを準備し、アプリが起動します。黒い画面は閉じずに残します。次回からは作成された `EasyNovelAssistantosuChitsu` 内の **`launch.bat`** を使います。

初回はインターネット接続が必要です。KoboldCpp とモデルの取得は初めてローカルAIを起動したときです。モデルにより数GB以上の空き容量が必要です。通常の利用に Node.js は不要です。

## Windows ポータブル版の更新

v0.1.1 以降は「接続」→「本体の更新を確認」でリリース内容を確認し、更新して再起動できます。v0.1.0 からは初回のみ [手動更新](doc/installation.md) が必要です。

AI起動時は処理内容と経過秒数を表示します。ウォームアップはKoboldCppのログで確認できた場合に表示します。

## 最初の一作

1. 「構成」でタイトルや登場人物を入力し、「本文」に書き出しを入力します。5秒ごとに自動保存されます。Ctrl+S でも保存できます。
2. 「AI接続」でモデルを選び「起動」。接続後に「続きを生成」を押します。
3. 候補を確認して「採用」。本文を選んで「選択範囲を書き直す」こともできます。
4. 移行やバックアップには「ファイル」→「作品JSON保存（推奨）」を使います。終了は「ファイル」→「保存して終了」です。

ブラウザが開かないときは黒い画面の URL を開いてください。アプリは通常 `http://127.0.0.1:7861` です。同じ作品を複数の画面から同時に編集しないでください。

## ガイド

- [インストール・更新・移行](doc/installation.md)
- [執筆・人物設定・書き出し](doc/usage.md)
- [モデルの選び方とメモリ調整](doc/models.md)
- [起動や生成に失敗したとき](doc/troubleshooting.md)
- [開発・テスト・配布](doc/development.md)

## AI に相談する

リポジトリを読めるAIに、次の文章をコピーして依頼できます。説明だけ必要なら、末尾に「操作せず手順だけ教えて」と付けてください。

> https://github.com/nappaniconico/EasyNovelAssistantosuChitsu の README.md と AGENTS.md を読んで、Windows で osuChitsu を使えるように案内してください。既存の作品とモデルを残し、導入済みならその環境を使ってください。まず本文の保存を確認し、次に私のPCでのAI接続と最初の生成方法を教えてください。

[AI 向け作業ガイド](AGENTS.md) は手動でも参照できます。相談時に小説本文や作品JSONを送る必要はありません。

[MIT License](LICENSE)
