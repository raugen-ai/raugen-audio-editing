#!/usr/bin/env bash
# Build the Windows EXE on Linux with Wine.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .wine-build/pip-cache
docker run --rm \
  --user "$(id -u):$(id -g)" \
  -e HOME=/tmp \
  -e PIP_CACHE_DIR=/pip-cache \
  -e WINEDEBUG=-all \
  -v "$PWD:/src" \
  -v "$PWD/.wine-build/pip-cache:/pip-cache" \
  -w /src \
  tobix/pywine:3.14 \
  bash -lc 'set -euo pipefail
. /opt/mkuserwineprefix
wine python -m pip install -U pip
wine python -m pip install -e ".[pack]"
export WINEPATH="C:\\Python\\Lib\\site-packages\\PySide6;C:\\Python\\Lib\\site-packages\\shiboken6"
wine python packaging/build.py'
