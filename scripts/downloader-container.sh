#!/bin/sh
# Foreground portable downloader for hosts older than the native glibc baseline.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
DATA=${OPENLOCALASR_DOWNLOAD_DIRECTORY:-"$ROOT/LocalASREnv-0.15.0"}
PORT=${OPENLOCALASR_DOWNLOAD_PORT:-10096}
IMAGE=${OPENLOCALASR_DOWNLOADER_IMAGE:-openlocalasr:0.15.1-linux-amd64-none-cpu}
mkdir -p "$DATA"
DATA=$(CDPATH= cd -- "$DATA" && pwd)
exec docker run --rm --init -i \
    --user "$(id -u):$(id -g)" \
    -p "127.0.0.1:$PORT:$PORT" \
    -v "$DATA:/downloads" \
    -e HOME=/downloads \
    "$IMAGE" python -B -m openlocalasr.entrypoints.offline_cli \
    web --host 0.0.0.0 --port "$PORT" --work-dir /downloads "$@"
