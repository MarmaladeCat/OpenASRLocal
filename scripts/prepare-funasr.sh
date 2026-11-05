#!/usr/bin/env bash
# FunASR and SenseVoice share a project-local CPU Python environment.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/local-env.sh"
bash "$OPENLOCALASR_ROOT/scripts/prepare-sensevoice.sh"
PYTHON="$OPENLOCALASR_ROOT/runtime/sensevoice/bin/python"
export PIP_CONFIG_FILE=/dev/null
export PIP_CACHE_DIR="$OPENLOCALASR_ROOT/.cache/pip"
"$PYTHON" -m pip install 'funasr==1.4.16' 'modelscope==1.40.1'
"$PYTHON" -c 'from funasr import AutoModel; print("FunASR runtime ready")'
