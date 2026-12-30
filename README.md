# Easy Novel Assistant osuChitsu  

KoboldCpp を使って小説生成を行う Gradio アプリです。  
特定のコミュニティ向けに調整されたLLMモデルを対象として作成されており、プロンプト補助、パラメータ調整、出力保存、ガタライズスクリプト編集を備えています。

## 動作環境
- Windows 10/11
- Python 3.11 以上
- NVIDIA GeForce RTX 20 / 30 / 40 番台で動作確認済み
- KoboldCpp（同梱の `koboldcpp.exe` か外部起動のどちらでも可）

## インストール  
### ポータブル版(zip版)  
Python や git のセットアップを行わずに利用したい場合は、Release ページからポータブル版の zip ファイルをダウンロードしてください。  

1. Release ページから `EasyNovelAssistant-Portable.zip` をダウンロードします。
2. zip ファイルを任意のフォルダに展開します。
3. 展開したフォルダ内の `EasyNovelAssistant.exe` をクリックして起動します。
4. しばらくすると自動的にブラウザが起動します。起動しない場合は [このリンク](http://127.0.0.1:7860) を開きます。

初回起動時、必要な設定ファイルは自動で作成されます。モデルファイルが未ダウンロードの場合は、「KoboldCpp」タブでモデルを選んで「起動」すると `models` フォルダに自動取得されます。  
ポータブル版ではアプリ内の更新機能は無効です。新しいバージョンを利用する場合は、Release ページから新しい zip ファイルをダウンロードしてください。  

### ワンステップインストール (おすすめ)  
1. [onestep-install.bat](https://github.com/nappaniconico/EasyNovelAssistantosuChitsu/blob/main/onestep-install.bat?v=2) この青い文字をクリックしてください。  
2. 開いたページの右側にある下矢印ボタンをクリックし、ファイルをダウンロードします。  
  <img width="1920" height="946" alt="スクリーンショット 2026-01-12 224649" src="https://github.com/user-attachments/assets/ffa5b6c3-dac9-4f1a-9e42-a807a401b4e8" />

3. 続けて、ダウンロードした`onestep-install.bat`をアプリを配置したいフォルダに移動します。  
4. 最後に、移動先のフォルダで`onestep-install.bat`をクリックし、実行します。  
これにより、Python環境の構築やkoboldcpp.exeのダウンロードを自動的に行います。  

### マニュアルインストール 
自身でのPythonまたはuvのインストール、gitのインストールが可能な場合は以下のいずれかの手順でもインストール可能です。  

#### venv を使う場合  
1. Pythonがインストール済みであることを確認する
2. アプリを配置したいフォルダでコマンドプロンプトを起動し、`git clone https://github.com/nappaniconico/EasyNovelAssistantosuChitsu.git`を実行する
3. そのまま同じコマンドプロンプトで`cd EasyNovelAssistantosuChitsu/setup && create_venv.bat`を実行する
4. そのまま同じコマンドプロンプトで`cd setup && download_koboldcpp.bat`を実行する

#### uv を使う場合 (おすすめ)  
1. Pythonがインストール済みであることを確認する
2. アプリを配置したいフォルダでコマンドプロンプトを起動し、`git clone https://github.com/nappaniconico/EasyNovelAssistantosuChitsu.git`を実行する
3. そのまま同じコマンドプロンプトで`cd EasyNovelAssistantosuChitsu/setup && create_uv.bat`を実行する
4. そのまま同じコマンドプロンプトで`cd setup && download_koboldcpp.bat`を実行する  

起動
----
`launch.bat`をクリックして実行  
しばらくすると自動的にブラウザが起動します。
起動しない場合は[このリンク](http://127.0.0.1:7860)を開きます。

基本的な使い方
--------------
1. 右側の「構成」タブで、タイトル/ジャンル/登場人物/舞台背景などを入力します。
2. 「パラメータ」タブで生成パラメータを調整します。
3. 「KoboldCpp」タブで `koboldcpp.exe` のパスを指定して「起動」します。外部で起動済みの場合は `base_url` を合わせて「起動」します。
4. 「続きを生成」を押します。同じ本文で繰り返すと候補が増えます。「候補一覧を比較」で読み比べ、候補を選んで必要なら編集し、「採用」で本文に反映します。
5. 部分修正は指示を先に入力し、本文を選択して「選択範囲を書き直す」を押します。採用すると選択部分だけを置換します。本文や章が変わった場合は再生成してください。

### 作品と章

- 画面上部で作品と章を作成・切り替えできます。本文、構成、人物・世界の設定を5秒ごとと切り替え時に保存します。閉じる直前は「保存」を押して保存済み表示を確認してください。
- 作品は `projects/<ID>.json` に保存し、直前の版を同名の `.bak` に残します。復旧時はアプリを終了し、現行ファイルを退避してからバックアップのコピーを元のJSON名に戻してください。起動時は最後に保存した作品を開きます。
- 「人物・世界」の種類は「人物」または「世界」です。名前か別名が現在の章、続きの展開、書き直し指示に含まれると設定が加わります。常に必要な設定は「構成」に記入します。
- 未採用の候補と候補欄の編集、Undo履歴、モデル・生成パラメータは作品の自動保存対象外です。候補を切り替えると候補欄の編集は破棄されます。
- TXT・旧形式JSONの出力対象は現在の章です。旧形式JSONの読み込みは別作品を作成します。全章・人物表の移行には `projects` フォルダをコピーしてください。

### 開発

`novel/projects.py` が作品の永続化、`novel/writing.py` がプロンプト・生成・置換を担当します。両方ともGradioに依存しません。`ui/` がGradioの画面とイベント、`main.py` が起動と既存設定の接続、`backend.py` がKoboldCppとの通信を担当します。

テストは `python -m unittest discover -s tests` で実行できます。

使用可能なモデル    
--------------  
本アプリでは、特定のコミュニティ向けに追加学習を行ったモデル及び一般用途向けの日本語モデルを使用できます。  
特定コミュニティ向けモデルは以下のページより確認できます。  
[urikuru-oss](https://huggingface.co/nappa114514/urikuru-oss)  
ベースモデルの種類などにより複数の選択肢があるため、性能や利用環境に適したものを選択してください。  
### 更新とダウンロード

- 「保存/終了」で本体の起動時バージョン、ブランチ、コミットを確認できます。Git版は追跡先を確認し、追跡ファイルに未コミットの変更がない場合に早送り更新できます。更新後は保存して再起動してください。ポータブル版の本体更新は引き続きZIPの入れ替えです。
- 同梱KoboldCppは「保存/終了」から最新版の確認と更新ができます。先にKoboldCppを終了してください。更新時はGitHubの配布サイズ・SHA-256を照合し、旧版を `koboldcpp.exe.bak` に保存します。手動導入版や外部サーバーのバージョンは判定しません。
- 手動セットアップでは仮想環境を構築してから `setup/download_koboldcpp.bat` を実行できます。`update_all.bat` は本体・依存関係・同梱KoboldCppを更新します。
- モデルは一時ファイルに取得します。配布元が強いETagと範囲取得に対応する場合は途中から再開します。新規取得時にサイズとGGUF形式を確認し、`models/llm.json` の各モデルに `sha256` があれば既存ファイルを含め照合します。

メモ
----
- モデルは `models/llm.json` に定義されています。未ダウンロードの場合は起動時に自動取得します。
- 生成結果は「保存/終了」タブから txt/json で保存できます。
- ガタライズスクリプトは特定の単語を別の単語に置き換えて出力する機能です
- ベーシックなガタライズスクリプトの単語リストはgscript.jsonに定義されています。
- 必要に応じてオリジナルの単語リストを作成し利用することも可能です。
- 定期的に`update_all.bat`を実行してください。
- **LLMモデルによっては最新のkoboldcpp.exeを再ダウンロードする必要があります。**
- [最新のkoboldcpp.exeダウンロードはこちら](https://github.com/LostRuins/koboldcpp/releases/latest/download/koboldcpp.exe)  

## Lisence

This project is licensed under the MIT License, see the LICENSE.txt file for details
