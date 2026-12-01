#!/usr/bin/env bash
# 预取 WeNet 编译所需依赖，复用项目缓存，减少 Docker 构建时的重复网络下载。
#
# Pre-fetches the third-party sources that the WeNet libtorch runtime would
# otherwise download during the CMake configure step. CMake's built-in
# downloader is unreliable in some networks (it hangs or fails behind
# proxies), so OpenLocalASR downloads the archives here and passes them to the
# Docker build as a named build context.
#
# Archives match the pins in wenet runtime/core/cmake/*.cmake at the commit
# used by Dockerfile.wenet. WeTextProcessing is pinned here as well
# because wenet fetches it unpinned (origin/master), and current master needs
# a newer openfst than the pinned one; a two-line compatibility patch is
# applied below.
#
# GitHub archives are tried through the gh-proxy.com mirror first, because
# codeload.github.com is frequently unreachable here.
#
set -euo pipefail

WETEXT_COMMIT="039007e6b819bd40c4c4a0644f3939da1da47e44"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BASE="$ROOT/.cache/wenet-deps"
ARCH="$(uname -m)"
case "$ARCH" in
  x86_64) ;;
  aarch64) BASE="$BASE/aarch64" ;;
  *) echo "Unsupported WeNet dependency architecture: $ARCH" >&2; exit 1 ;;
esac
ARCHIVES="$BASE/archives"

mkdir -p "$ARCHIVES"

try_download() {
  local url="$1" out="$2" proxy="$3"
  local rc=0
  if [ "$proxy" = "1" ]; then
    curl -L --fail --retry 1 --connect-timeout 15 --max-time 240 -o "$out" "$url" || rc=$?
  else
    env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY \
      curl -L --fail --retry 1 --connect-timeout 15 --max-time 240 -o "$out" "$url" || rc=$?
  fi
  return $rc
}

fetch() {
  local url="$1" out="$2" hash="$3"
  if [ -f "$out" ]; then
    echo "[deps] cached $(basename "$out")"
  else
    echo "[deps] downloading $(basename "$out")"
    local candidates=("$url")
    if [[ "$url" == https://github.com/* ]]; then
      candidates=("https://gh-proxy.com/$url" "$url")
    fi
    local ok=0
    for candidate in "${candidates[@]}"; do
      for proxy in 0 1; do
        echo "[deps]   trying ${candidate} (proxy=${proxy})"
        if try_download "$candidate" "$out.part" "$proxy"; then
          ok=1
          break 2
        fi
      done
    done
    if [ "$ok" != "1" ]; then
      echo "[deps] download failed: $url" >&2
      exit 1
    fi
    mv "$out.part" "$out"
  fi
  if [ "$hash" != "-" ]; then
    echo "${hash}  ${out}" | sha256sum -c -
  fi
}

extract() {
  local archive="$1" target="$2"
  rm -rf "$target" "$target.tmp"
  mkdir -p "$target.tmp"
  case "$archive" in
    *.zip) unzip -q "$archive" -d "$target.tmp" ;;
    *.tar.gz|*.tgz) tar -xzf "$archive" -C "$target.tmp" ;;
    *) echo "[deps] unknown archive type: $archive" >&2; exit 1 ;;
  esac
  # Archives with a single top-level directory are stripped, matching the
  # behaviour of CMake's FetchContent extraction.
  local roots=("$target.tmp"/*)
  if [ "${#roots[@]}" -eq 1 ] && [ -d "${roots[0]}" ]; then
    mv "${roots[0]}" "$target"
    rm -rf "$target.tmp"
  else
    mv "$target.tmp" "$target"
  fi
}

if [ "$ARCH" = aarch64 ]; then
  # Official ARM64 Torch contains the same native C++ headers/libraries/CMake
  # config. Python extension modules are not needed by the standalone server.
  fetch "https://files.pythonhosted.org/packages/49/0c/46ffc4377156b1126c1bec9e177e16bb0410b592c5391e690486b21e4f62/torch-2.2.0-cp312-cp312-manylinux2014_aarch64.whl" \
    "$ARCHIVES/torch-2.2.0-aarch64.whl" \
    "9eeb42971619e24392c9088b5b6d387d896e267889d41d267b1fec334f5227c5"
else
  fetch "https://download.pytorch.org/libtorch/cpu/libtorch-shared-with-deps-2.2.0%2Bcpu.zip" \
    "$ARCHIVES/libtorch-2.2.0-cpu.zip" \
    "e1f6bc48403022ff4680c7299cc8b160df146892c414b8a6b6f7d5aff65bcbce"
fi
# Boost comes from libboost-all-dev and is used header-only via
# -DFETCHCONTENT_SOURCE_DIR_BOOST=/usr/include, so no archive is needed.
fetch "https://github.com/gflags/gflags/archive/v2.2.2.zip" \
  "$ARCHIVES/gflags-2.2.2.zip" \
  "19713a36c9f32b33df59d1c79b4958434cb005b5b47dc5400a7a4b078111d9b5"
fetch "https://github.com/google/glog/archive/v0.4.0.zip" \
  "$ARCHIVES/glog-0.4.0.zip" \
  "9e1b54eb2782f53cd8af107ecf08d2ab64b8d0dc2b7f5594472f3bd63ca85cdc"
fetch "https://github.com/kkm000/openfst/archive/refs/tags/win/1.7.2.1.tar.gz" \
  "$ARCHIVES/openfst-1.7.2.1.tar.gz" \
  "e04e1dabcecf3a687ace699ccb43a8a27da385777a56e69da6e103344cc66bca"
# Verify the pinned archive before reusing it from a previous build.
fetch "https://github.com/wenet-e2e/WeTextProcessing/archive/${WETEXT_COMMIT}.tar.gz" \
  "$ARCHIVES/wetextprocessing-${WETEXT_COMMIT}.tar.gz" \
  "038a919f38378e63b1722554146de5f96164e09ad0ad7ffd2240ebbe53a3830c"

if [ "$ARCH" = aarch64 ]; then
  mkdir -p "$BASE/libtorch.tmp"
  unzip -qo "$ARCHIVES/torch-2.2.0-aarch64.whl" 'torch/include/*' 'torch/lib/*' \
    'torch/share/*' 'torch.libs/*' -d "$BASE/libtorch.tmp"
  # auditwheel stores BLAS/OpenMP/ARM Compute beside torch, not in torch/lib.
  # The standalone payload uses one library directory and an explicit loader path.
  cp -a "$BASE/libtorch.tmp/torch.libs/." "$BASE/libtorch.tmp/torch/lib/"
  rm -rf "$BASE/libtorch.tmp/torch.libs"
  rm -rf "$BASE/libtorch"
  mv "$BASE/libtorch.tmp/torch" "$BASE/libtorch"
  rmdir "$BASE/libtorch.tmp"
else
  extract "$ARCHIVES/libtorch-2.2.0-cpu.zip" "$BASE/libtorch"
fi
extract "$ARCHIVES/gflags-2.2.2.zip" "$BASE/gflags"
extract "$ARCHIVES/glog-0.4.0.zip" "$BASE/glog"
extract "$ARCHIVES/openfst-1.7.2.1.tar.gz" "$BASE/openfst"
extract "$ARCHIVES/wetextprocessing-${WETEXT_COMMIT}.tar.gz" "$BASE/wetextprocessing"

# Compatibility with the pinned openfst 1.7.2.1, which has no default
# constructor and uses the old BYTE enum name (newer openfst: kByteString).
WETEXT_CC="$BASE/wetextprocessing/runtime/processor/wetext_processor.cc"
sed -i 's/std::make_shared<StringCompiler<StdArc>>()/std::make_shared<StringCompiler<StdArc>>(fst::BYTE)/' "$WETEXT_CC"
sed -i 's/std::make_shared<StringPrinter<StdArc>>()/std::make_shared<StringPrinter<StdArc>>(fst::BYTE)/' "$WETEXT_CC"
if ! grep -q 'StringCompiler<StdArc>>(fst::BYTE)' "$WETEXT_CC"; then
  echo "[deps] WeTextProcessing compatibility patch failed" >&2
  exit 1
fi

for dir in libtorch gflags glog openfst wetextprocessing; do
  if [ ! -d "$BASE/$dir" ]; then
    echo "[deps] missing extracted directory: $BASE/$dir" >&2
    exit 1
  fi
done

echo "[deps] ready under $BASE"
