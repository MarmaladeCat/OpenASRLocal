#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/local-env.sh"
case "${1:-}" in
  ''|--api-only|--cuda) ;;
  *) echo "Usage: $0 [--api-only|--cuda]" >&2; exit 2 ;;
esac
if [ ! -x "$OPENLOCALASR_ROOT/.venv/bin/python" ]; then
  "$OPENLOCALASR_PYTHON" -m venv "$OPENLOCALASR_ROOT/.venv"
fi
PYTHON="$OPENLOCALASR_ROOT/.venv/bin/python"
"$PYTHON" -m pip install -e "$OPENLOCALASR_ROOT"
if [ "${1:-}" != '--api-only' ]; then
  if [ "${1:-}" = '--cuda' ]; then
    # Fetch only the matched torch wheels here; [catalog] resolves their runtime
    # dependencies from the ordinary package index below.
    "$PYTHON" -m pip install --no-deps 'torch==2.9.1+cu126' 'torchaudio==2.9.1+cu126' \
      --index-url "${OPENLOCALASR_TORCH_INDEX:-https://download.pytorch.org/whl/cu126}"
  else
    "$PYTHON" -m pip install --no-deps 'torch==2.9.1+cpu' 'torchaudio==2.9.1+cpu' \
      --index-url "${OPENLOCALASR_TORCH_INDEX:-https://download.pytorch.org/whl/cpu}"
  fi
  "$PYTHON" -m pip install -e "${OPENLOCALASR_ROOT}[catalog]"
  "$PYTHON" -m openlocalasr.entrypoints.install_firered
fi
