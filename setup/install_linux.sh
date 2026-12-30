#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
export UV_PROJECT_ENVIRONMENT="$PWD/.venv-linux"
if command -v uv >/dev/null; then
    uv sync --locked --no-dev
elif command -v python3 >/dev/null && python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
    python3 -m venv "$UV_PROJECT_ENVIRONMENT" || { echo "python3-venv または uv を導入してください。" >&2; exit 1; }
    "$UV_PROJECT_ENVIRONMENT/bin/python" -m pip install -r requirements.txt
else
    echo "uv または Python 3.11 以上と venv が必要です。" >&2
    exit 1
fi
echo '準備完了。次回から bash launch.sh で起動できます。'
