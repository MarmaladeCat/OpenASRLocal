#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
bash "$ROOT/scripts/fetch-wenet-deps.sh"
docker build --build-context "wenetdeps=$ROOT/.cache/wenet-deps" \
  --build-arg "BUILD_JOBS=${BUILD_JOBS:-4}" -f "$ROOT/packaging/docker/Dockerfile.wenet" \
  -t "${OPENLOCALASR_WENET_IMAGE:-openlocalasr-wenet:local}" "$ROOT"
