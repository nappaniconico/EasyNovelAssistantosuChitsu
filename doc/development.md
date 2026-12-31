# 開発・テスト・配布

リポジトリのルートで実行します。通常の利用手順は [インストール](installation.md) を参照してください。

## 構成

- React 版は main.py がローカルサーバーを起動します。api/server.py が FastAPI と静的ファイル配信、frontend/src が画面を担当します。
- novel/projects.py は作品保存、novel/writing.py はプロンプト・生成・置換、backend.py は KoboldCpp との通信を担当します。
- maintenance/ はダウンロードと更新、git_controll.py は Git 版の本体更新を担当します。

## 開発環境とテスト

Windows、Git、uv、Node.js と npm を用意します。ブラウザテストには Chrome を使用します。

```powershell
uv sync --locked
npm --prefix frontend ci
npm --prefix frontend run build
.\.venv\Scripts\python.exe -m unittest discover -s tests
npm --prefix frontend test
```

JSX を変更したら必ず再ビルドします。操作テストは一時作品と模擬生成を使います。tests/test_installer.py は一時 Git リポジトリと依存のないテスト用アプリで、導入、再実行、自動起動、変更保護を確認します。Windows、Git、uv が必要です。外部からのツール取得は別途クリーンな Windows 環境で確認します。

## Linux x64 ビルド

Ubuntu 24.04 では uv、binutils、Node.js、npm を用意します。Python は共有ライブラリのある環境を使用します。Linux 用のビルドは Linux 上で行い、Windows 版と別の仮想環境に保存します。

```bash
export UV_PROJECT_ENVIRONMENT="$PWD/.venv-linux"
uv sync --locked
.venv-linux/bin/python -m unittest discover -s tests
npm --prefix frontend ci
npm --prefix frontend run build
frontend/node_modules/.bin/playwright install chromium
npm --prefix frontend test
bash setup/build_linux.sh
```

配布ファイルを dist/vX.Y.Z に作成し、展開・起動・保存・再起動を確認します。既存の Linux 用 KoboldCpp と GGUF で追加検証する場合は `build/release-linux-env/bin/python setup/check_linux.py /path/to/koboldcpp /path/to/model.gguf` を実行します。テストは一時作品を使用します。両 OS の成果物を同じフォルダでビルドすると SHA256SUMS.txt に両方が記載されます。別々にビルドした場合は公開するファイルの照合値をまとめてください。

## 公開前の確認

1. git status で未追跡ファイルを確認します。main に起動 BAT、main.py、api、frontend のソース・ロックファイル・public 内のビルド成果物、依存定義、ドキュメントが揃っていることを確認します。作品、モデル本体、開発用環境は配布しません。
2. 新規取得したソースで Node.js なしの起動、初回保存、既存作品の復元、終了を確認します。単体配布する onestep-install.bat は GitHub の main を取得するため公開対象と取得先を一致させます。
3. EXE を作成する場合は `.\setup\build_react.bat` を実行します。ビルド用の仮想環境は build/release-env に作成します。dist/vX.Y.Z に Windows x64 ポータブル ZIP と SHA256SUMS.txt が出力されます。モデル本体、作品、KoboldCpp は同梱されません。書き込み可能な新しいフォルダで起動確認します。
4. ビルド末尾の setup/check_release.py が照合、展開、EXE の起動、作品の保存・再起動後の読み込みを一時環境で検証します。フロントエンドのライセンス収集には npm ci 済みの frontend/node_modules が必要です。
5. Windows で `.\build\release-env\Scripts\python.exe setup\check_update.py` を実行します。展開したコピーで置き換え・再起動と、版の不一致時の自動復旧を検証します。更新検出には vX.Y.Z（プレビューは vX.Y.Z-rc.1 など）のタグ、同名バージョンの osuChitsu-vX.Y.Z-windows-x64.zip と GitHub API の digest が必要です。
6. [Colab 版のビルドと確認](colab.md#開発者向け)を配布用アーカイブの作成前に済ませてください。setup/release.py が同梱済みのノートブックを配布先にコピーしてチェックサムに含めます。
7. 公開対象を main に統合し、pyproject.toml と同じバージョンのタグをそのコミットに付けます。GitHub Releases の本文には RELEASE_NOTES.md を使い、同じ版の Windows ZIP、Linux tar.gz、osuChitsu.ipynb と SHA256SUMS.txt を添付します。単独の EXE、開発環境、ユーザーデータは添付しません。
