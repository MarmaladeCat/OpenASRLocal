#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
export OPENLOCALASR_WHEELHOUSE="$ROOT/wheels"
if [ -f "$ROOT/python/bin/python3.12" ]; then
    if [ ! -x "$ROOT/python/bin/python3.12" ]; then
        chmod u+x "$ROOT/python/bin/python3.12"
    fi
    export LD_LIBRARY_PATH="$ROOT/python/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
    exec "$ROOT/python/bin/python3.12" -m openlocalasr.entrypoints.offline_cli "$@"
fi
exec "$ROOT/.venv/bin/python" -m openlocalasr.entrypoints.offline_cli "$@"
