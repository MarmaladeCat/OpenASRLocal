#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/local-env.sh"
if [ ! -x "$OPENLOCALASR_ROOT/.venv/bin/python" ]; then
  "$OPENLOCALASR_PYTHON" -m venv "$OPENLOCALASR_ROOT/.venv"
fi
PYTHON="$OPENLOCALASR_ROOT/.venv/bin/python"
"$PYTHON" -m pip install -e "$OPENLOCALASR_ROOT"
if [ "${1:-}" != '--api-only' ]; then
  "$PYTHON" -m pip install torch==2.9.1 torchaudio==2.9.1 --index-url https://download.pytorch.org/whl/cpu
  "$PYTHON" -m pip install -e "${OPENLOCALASR_ROOT}[funasr]"
fi
