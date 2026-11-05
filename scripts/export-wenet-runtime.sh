#!/usr/bin/env bash
# 从镜像导出 Linux 本地运行时；导出的 Linux 二进制和共享库不能直接用于 Windows。
#
# Exports only the optional native WeNet binary/libraries for OpenLocalASR.
# Usage: bash scripts/export-wenet-runtime.sh [target-dir]
#
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE="${OPENLOCALASR_WENET_IMAGE:-openlocalasr-wenet:local}"
TARGET="${1:-$ROOT/runtime}"

if ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
  if [ "${OPENLOCALASR_SKIP_BUILD:-0}" = "1" ]; then
    echo "[runtime] image ${IMAGE} not found; run scripts/build-docker-wenet.sh first" >&2
    exit 1
  fi
  bash "$ROOT/scripts/build-docker-wenet.sh"
fi

CONTAINER="$(docker create "$IMAGE" true)"
trap 'docker rm -f "$CONTAINER" >/dev/null 2>&1 || true' EXIT

mkdir -p "$TARGET/lib"
echo "[runtime] exporting binary and libraries to $TARGET"
docker cp "$CONTAINER:/home/wenet/websocket_server_main" "$TARGET/websocket_server_main"
docker cp "$CONTAINER:/home/wenet/lib/." "$TARGET/lib/"
chmod +x "$TARGET/websocket_server_main"

echo "[runtime] done."
echo "[runtime] set OPENLOCALASR_BINARY=$TARGET/websocket_server_main when starting this ASR service."
