#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/local-env.sh"
exec "$OPENLOCALASR_ROOT/.venv/bin/python" -m openlocalasr.entrypoints.download_cli "${1:-funasr_sensevoice_small}" \
  --models-dir "$OPENLOCALASR_MODELS_DIR"
