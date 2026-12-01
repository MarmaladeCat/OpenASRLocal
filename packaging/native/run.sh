#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
unset PYTHONHOME PYTHONPATH
export PYTHONDONTWRITEBYTECODE=1
if [ -f "$ROOT/python/bin/python3.12" ]; then
    if [ ! -x "$ROOT/python/bin/python3.12" ]; then
        chmod u+x "$ROOT/python/bin/python3.12"
    fi
    export LD_LIBRARY_PATH="$ROOT/python/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
    exec "$ROOT/python/bin/python3.12" "$ROOT/run.py" "$@"
fi
exec "$ROOT/.venv/bin/python" "$ROOT/run.py" "$@"
