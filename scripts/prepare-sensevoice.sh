#!/usr/bin/env bash
# Prepare SenseVoice CPU inference without installing into the system Python.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/local-env.sh"
ROOT="$OPENLOCALASR_ROOT"
COMMIT=d17059667d6afe0680d19b3a4948ab825ef25105
CACHE="$ROOT/.cache/local-build"
SOURCES="$ROOT/third_party/sources"
SOURCE="$SOURCES/wenet-$COMMIT"
mkdir -p "$CACHE" "$ROOT/runtime" "$SOURCES"
if [ ! -d "$SOURCE/wenet" ]; then
  curl -fL --retry 3 -o "$CACHE/wenet-sensevoice.tar.gz" \
    "https://codeload.github.com/wenet-e2e/wenet/tar.gz/$COMMIT"
  tar -xzf "$CACHE/wenet-sensevoice.tar.gz" -C "$SOURCES"
fi
if [ ! -d "$ROOT/runtime/wenet" ]; then
  cp -a "$SOURCE/wenet" "$ROOT/runtime/wenet"
  cp "$SOURCE/LICENSE" "$ROOT/runtime/WENET_LICENSE"
fi
if [ ! -x "$ROOT/runtime/sensevoice/bin/python" ]; then
  "$OPENLOCALASR_PYTHON" -m venv "$ROOT/runtime/sensevoice"
fi
PYTHON="$ROOT/runtime/sensevoice/bin/python"
export PIP_CONFIG_FILE=/dev/null
export PIP_CACHE_DIR="$ROOT/.cache/pip"
"$PYTHON" -m pip install --index-url https://download.pytorch.org/whl/cpu \
  torch==2.9.1 torchaudio==2.9.1
"$PYTHON" -m pip install numpy pyyaml
PYTHONPATH="$ROOT/src" WENET_PYTHON_DIR="$ROOT/runtime/wenet" "$PYTHON" -m openlocalasr.runtimes.sensevoice_server --help
echo "[sensevoice] Python environment and WeNet sources ready under $ROOT/runtime"
