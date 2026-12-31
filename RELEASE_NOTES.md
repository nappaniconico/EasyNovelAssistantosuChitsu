# osuChitsu v0.3.0 — Windows / Linux x64 / Google Colab

## Google Colab 版を追加しました

[この版を Colab で開く](https://colab.research.google.com/github/nappaniconico/EasyNovelAssistantosuChitsu/blob/v0.3.0/colab/osuChitsu.ipynb) か、Assets の **osuChitsu.ipynb** を Colab にアップロードしてください。①と②を実行し、「AI接続」からモデルを起動します。PC の Chrome を推奨します。スマホは試験対応です。

生成時は現在の章や設定が Colab に送られます。Google Drive のマウントは不要です。**セルの再実行や終了前には「JSON保存」で作品を端末に保存してください。** 未採用の候補は別途コピーしてください。更新時は新しいノートブックで作品JSONを開きます。

## Linux のダウンロードと起動

Ubuntu 24.04（WSL2）で動作確認しました。**osuChitsu-v0.3.0-linux-x64.tar.gz** を展開し、フォルダ内で `./osuChitsu` を実行します。ブラウザを自分で開く場合は `./osuChitsu --no-browser` を使います。AI起動時に Linux 用 KoboldCpp を取得します。Windows と同じ作品JSONを利用できます。

## Windows のダウンロードと起動

Assets の **osuChitsu-v0.3.0-windows-x64.zip** をダウンロードし、右クリックから「すべて展開」を選びます。書き込み可能な新しいフォルダに展開し、**osuChitsu.exe** を起動してください。Python・Git・Node.js は不要です。Source code は開発用です。

本文の編集と保存はそのまま使えます。ローカルAIの初回起動時は KoboldCpp と選択モデルをダウンロードします。ネット接続と数GB以上の空き容量をご用意ください。SHA256SUMS.txt は 各配布ファイルの照合用です。

## Windows ポータブル版の本体更新

- 「接続」→「本体の更新を確認」で新しい版のリリースノートを確認し、「更新して再起動」で適用できます。
- 起動時の更新確認とプレリリースの受け取りは任意です。自動でインストールされることはありません。
- GitHub の SHA-256 と照合し、旧版をバックアップします。新版が起動できない場合は自動復旧を試みます。
- 追加したモデルや編集済みの設定を保持しながら、同梱のモデル一覧を更新します。

**v0.1.0 からは初回のみ手動更新です。** アプリを終了してから、新しい ZIP を別フォルダに展開し、既存の EXE を退避して新しい EXE に入れ替えてください。

## 主な変更

- 執筆画面を React に統一。章管理、候補の比較・編集、選択範囲の書き直しに対応
- 「人物・世界」をカードと表で編集。常時適用とキーワード一致を候補ごとに確認
- 生成設定に数値入力と説明を追加。自由指示は折りたたみ可能
- 全章と生成設定を作品JSONに書き出し。旧形式JSONの読み込み、全章のTXT出力にも対応

## 旧版から移行する方へ

旧版を終了し、projects と手持ちのモデル・辞書をバックアップしてください。新しいフォルダで初回起動前に projects をコピーするか、「ファイル」→「JSONを別作品として開く」を使います。旧形式JSONは現在の一章が対象です。旧版のソースは [legacy-gradio](https://github.com/nappaniconico/EasyNovelAssistantosuChitsu/tree/legacy-gradio) にあります。

自動保存には未採用の候補、生成設定、採用履歴は含まれません。設定や履歴も残したいときは、作品を閉じる前に「作品JSON保存（推奨）」を使ってください。
