# osuChitsu v0.1.0 — Windows x64

## ダウンロードと起動

Assets の **osuChitsu-v0.1.0-windows-x64.zip** をダウンロードし、右クリックから「すべて展開」を選びます。書き込み可能な新しいフォルダに展開し、**osuChitsu.exe** を起動してください。Python・Git・Node.js は不要です。Source code は開発用です。

本文の編集と保存はそのまま使えます。ローカルAIの初回起動時は KoboldCpp と選択モデルをダウンロードします。ネット接続と数GB以上の空き容量をご用意ください。SHA256SUMS.txt は ZIP の照合用です。

## 主な変更

- 執筆画面を React に統一。章管理、候補の比較・編集、選択範囲の書き直しに対応
- 「人物・世界」をカードと表で編集。常時適用とキーワード一致を候補ごとに確認
- 生成設定に数値入力と説明を追加。自由指示は折りたたみ可能
- 全章と生成設定を作品JSONに書き出し。旧形式JSONの読み込み、全章のTXT出力にも対応

## 旧版から移行する方へ

旧版を終了し、projects と手持ちのモデル・辞書をバックアップしてください。新しいフォルダで初回起動前に projects をコピーするか、「ファイル」→「JSONを別作品として開く」を使います。旧形式JSONは現在の一章が対象です。旧版のソースは [legacy-gradio](https://github.com/nappaniconico/EasyNovelAssistantosuChitsu/tree/legacy-gradio) にあります。

自動保存には未採用の候補、生成設定、採用履歴は含まれません。設定や履歴も残したいときは、作品を閉じる前に「作品JSON保存（推奨）」を使ってください。
