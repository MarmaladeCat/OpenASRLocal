#!/usr/bin/env bash
# From a source checkout on Debian/Ubuntu amd64: prepare and run or build.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"
action="${1:-run}"
if (($#)); then shift; fi
case "$action" in run|prepare|build) ;; *) echo "Usage: $0 {run|prepare|build} [arguments]" >&2; exit 2;; esac
[[ "$(uname -sm)" == "Linux x86_64" && -x /usr/bin/apt-get ]] || {
  echo "Debian/Ubuntu x86-64 required" >&2; exit 1;
}
priv=()
if [[ "$(id -u)" != 0 ]]; then priv=(sudo); fi
packages=(ca-certificates curl tar gzip)
if [[ "$action" == build ]]; then
  packages+=(git)
  command -v docker >/dev/null || packages+=(docker.io)
else
  packages+=(ffmpeg libsndfile1 libgomp1 build-essential unzip)
fi
missing=()
for pkg in "${packages[@]}"; do
  [[ "$(dpkg-query -W -f='${Status}' "$pkg" 2>/dev/null || true)" == 'install ok installed' ]] || missing+=("$pkg")
done
if ((${#missing[@]})); then
  "${priv[@]}" apt-get update
  "${priv[@]}" env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${missing[@]}"
fi
cache="$root/.cache/bootstrap"
mkdir -p "$cache"
if [[ ! -x "$cache/python/bin/python3" ]]; then
  file='cpython-3.12.10+20250409-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz'
  url="${OPENLOCALASR_PYTHON_URL:-https://github.com/astral-sh/python-build-standalone/releases/download/20250409/$file}"
  curl -fLsS --retry 1 --connect-timeout 10 --speed-time 30 --speed-limit 1024 \
    "$url" -o "$cache/python.tar.gz" ||
    curl -fLsS --retry 2 --connect-timeout 10 --max-time 300 \
      "https://gh-proxy.com/$url" -o "$cache/python.tar.gz"
  echo "8c59b9ac6bff2dc3934181d7bc82594f9f59a613afed8d72c9e89d7194e790ee  $cache/python.tar.gz" | sha256sum -c -
  temp="$(mktemp -d "$cache/unpack.XXXXXX")"
  tar -xzf "$cache/python.tar.gz" -C "$temp"
  mv "$temp/python" "$cache/python"
  rmdir "$temp"
fi
export OPENLOCALASR_PYTHON="$cache/python/bin/python3"
if [[ "$action" == build ]]; then
  if ! docker info >/dev/null 2>&1; then
    "${priv[@]}" service docker start
    docker info >/dev/null || { echo "Grant the build user access to the Docker daemon" >&2; exit 1; }
  fi
  if ! (($#)); then set -- --deployment local --arch amd64; fi
  exec "$OPENLOCALASR_PYTHON" scripts/build.py "$@"
fi
export OPENLOCALASR_DATA="${OPENLOCALASR_DATA:-$root/runtime/localasr}"
policy="${OPENLOCALASR_DEVICES:-cpu}"
args=("$@")
model="${OPENLOCALASR_MODEL-funasr_sensevoice_small}"
while (($#)); do
  case "$1" in
    --devices) policy="$2"; shift 2;;
    --devices=*) policy="${1#*=}"; shift;;
    --model) model="$2"; shift 2;;
    --model=*) model="${1#*=}"; shift;;
    --models-dir) export OPENLOCALASR_MODELS_DIR="$2"; shift 2;;
    --models-dir=*) export OPENLOCALASR_MODELS_DIR="${1#*=}"; shift;;
    *) shift;;
  esac
done
setup=()
[[ "$policy" == cpu ]] || setup=(--cuda)
bash scripts/setup.sh "${setup[@]}"
if [[ ! -x runtime/websocket_server_main || ! -d runtime/wenet ]]; then
  bash scripts/build-wenet.sh
fi
if [[ -n "$model" ]]; then bash scripts/download-model.sh "$model"; fi
if [[ "$action" == run ]]; then OPENLOCALASR_MODEL="$model" exec bash scripts/run.sh "${args[@]}"; fi
