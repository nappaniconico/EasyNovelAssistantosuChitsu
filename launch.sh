#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
export UV_PROJECT_ENVIRONMENT="$PWD/.venv-linux"
python="$UV_PROJECT_ENVIRONMENT/bin/python"
if [[ ! -x "$python" ]] || ! "$python" -c 'import fastapi, uvicorn, requests, packaging' 2>/dev/null; then
    bash setup/install_linux.sh
fi
exec "$python" main.py "$@"
