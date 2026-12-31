#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
export UV_PROJECT_ENVIRONMENT="${OSUCHITSU_BUILD_ENV:-$PWD/build/release-linux-env}"
uv sync --locked
"$UV_PROJECT_ENVIRONMENT/bin/python" setup/release.py
"$UV_PROJECT_ENVIRONMENT/bin/python" setup/check_release.py
