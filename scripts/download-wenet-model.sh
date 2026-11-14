#!/usr/bin/env bash
# 下载指定识别/标点模型，解压后记录来源、文件大小和校验值，便于复现。
#
# Downloads a WeNet pretrained runtime model from the official ModelScope
# dataset (wenet/wenet_pretrained_models) and extracts it into models/<name>.
#
# Usage:
#   scripts/download-model.sh [model-name]
#
# Default model: wenetspeech_u2pp_conformer_libtorch (Chinese, streaming U2++).
#
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODEL="${1:-wenetspeech_u2pp_conformer_libtorch}"
DATASET="wenet_pretrained_models"
FILE="${MODEL}.tar.gz"
DATA="${OPENLOCALASR_DATA:-${OPENASR_DATA_ROOT:-/var/lib/OpenASR}/localasr}"
CACHE="$DATA/cache/downloads"
MODELS="${OPENLOCALASR_MODELS_DIR:-$DATA/models}"
TARGET="$MODELS/$MODEL"

if [[ "$MODEL" == funasr_* ]]; then
  export PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
  exec "${OPENLOCALASR_PYTHON:-python3}" -m openlocalasr.entrypoints.download_cli "$MODEL" --models-dir "$MODELS"
fi

if [ -f "$TARGET/units.txt" ] && { [ -f "$TARGET/final.zip" ] || [ -f "$TARGET/final.pt" ] || [ -f "$TARGET/final.quant.zip" ]; }; then
  echo "[model] ${MODEL} already ready at $TARGET"
  exit 0
fi

mkdir -p "$CACHE" "$MODELS"

TREE="$CACHE/tree.json"
echo "[model] resolving ${FILE} from ModelScope dataset ${DATASET}"
curl -fsSL --retry 3 -o "$TREE" "https://modelscope.cn/api/v1/datasets/wenet/${DATASET}/oss/tree"

URL="$(node -e '
const fs = require("fs");
const tree = JSON.parse(fs.readFileSync(process.argv[1], "utf8"));
const wanted = process.argv[2];
const entry = (tree.Data || []).find((item) => item.Key === wanted);
process.stdout.write(entry && entry.Url ? entry.Url : "");
' "$TREE" "$FILE")"

if [ -z "$URL" ]; then
  echo "[model] ${FILE} not found in the ModelScope dataset" >&2
  exit 1
fi

if [ ! -f "$CACHE/$FILE" ]; then
  echo "[model] downloading ${FILE}"
  curl -L --fail --retry 3 -o "$CACHE/$FILE" "$URL"
fi

echo "[model] extracting"
rm -rf "$TARGET"
mkdir -p "$TARGET"
tar -xzf "$CACHE/$FILE" -C "$TARGET" 2>/dev/null || {
  echo "[model] extraction failed" >&2
  exit 1
}

# Some archives contain a single top-level directory; normalise it.
if [ ! -f "$TARGET/final.zip" ] && [ ! -f "$TARGET/final.pt" ]; then
  SUBDIR="$(find "$TARGET" -maxdepth 2 \( -name final.zip -o -name final.pt \) -printf '%h\n' 2>/dev/null | head -n 1)"
  if [ -n "$SUBDIR" ] && [ "$SUBDIR" != "$TARGET" ]; then
    mv "$SUBDIR"/* "$TARGET"/ 2>/dev/null || true
    rmdir "$SUBDIR" 2>/dev/null || true
  fi
fi

# Drop macOS resource forks and other metadata sidecars.
find "$TARGET" -name '._*' -delete 2>/dev/null || true

if [ ! -f "$TARGET/units.txt" ] || { [ ! -f "$TARGET/final.zip" ] && [ ! -f "$TARGET/final.pt" ]; }; then
  echo "[model] expected final.zip (or final.pt) and units.txt were not found in $TARGET" >&2
  exit 1
fi

node -e '
const crypto = require("crypto");
const fs = require("fs");
const path = require("path");
const archive = process.argv[1];
const target = process.argv[2];
const model = process.argv[3];
const sha256 = crypto.createHash("sha256").update(fs.readFileSync(archive)).digest("hex");
const manifest = {
  model,
  source: `modelscope://wenet/wenet_pretrained_models/${path.basename(archive)}`,
  sha256,
  size: fs.statSync(archive).size,
  downloadedAt: new Date().toISOString(),
  note: "Model weights follow the license of the corresponding training dataset; verify before commercial use."
};
fs.writeFileSync(path.join(target, "opennotes-model.json"), JSON.stringify(manifest, null, 2) + "\n");
' "$CACHE/$FILE" "$TARGET" "$MODEL"

echo "[model] ready at $TARGET"
