#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
if [ "$(uname -s)" != Linux ]; then
    echo "This launcher requires Linux. Windows: use downloader.cmd." >&2
    exit 1
fi
case "$(uname -m)" in
    x86_64|amd64) TARGET=linux-amd64 ;;
    aarch64|arm64) TARGET=linux-arm64 ;;
    *) echo "Unsupported Linux architecture: $(uname -m)" >&2; exit 1 ;;
esac
PYTHON="$ROOT/app/python"
if [ ! -f "$PYTHON/bin/python3.12" ]; then
    echo "Missing runtime for $TARGET. Extract the entire ZIP, including app/." >&2
    exit 1
fi
# Some ZIP extractors discard Unix executable bits.
if [ ! -x "$PYTHON/bin/python3.12" ]; then chmod u+x "$PYTHON/bin/python3.12"; fi
unset PYTHONHOME PYTHONPATH
export OPENLOCALASR_WHEELHOUSE="$ROOT/app/wheels"
export LD_LIBRARY_PATH="$PYTHON/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
exec "$PYTHON/bin/python3.12" -B -s "$ROOT/app/launch.py" "$@"
