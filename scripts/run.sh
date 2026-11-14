#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/local-env.sh"
export OPENLOCALASR_MODELS_DIR="${OPENLOCALASR_MODELS_DIR:-${OPENLOCALASR_DATA:-${OPENASR_DATA_ROOT:-/var/lib/OpenASR}/localasr}/models}"
export OPENLOCALASR_BINARY="${OPENLOCALASR_BINARY:-$OPENLOCALASR_ROOT/runtime/websocket_server_main}"
export WENET_PYTHON_DIR="${WENET_PYTHON_DIR:-$OPENLOCALASR_ROOT/runtime/wenet}"
exec "$OPENLOCALASR_ROOT/.venv/bin/python" -m openlocalasr "$@"
