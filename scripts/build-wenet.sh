#!/usr/bin/env bash
# Native Linux x86_64/aarch64 build; downloads, sources and outputs stay in this project.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/local-env.sh"
ROOT="$OPENLOCALASR_ROOT"
CACHE="$ROOT/build/wenet"
DEPS="$ROOT/.cache/wenet-deps"
COMMIT=d17059667d6afe0680d19b3a4948ab825ef25105
SOURCES="$ROOT/third_party/sources"
SOURCE="$SOURCES/wenet-$COMMIT"
ARCH="$(uname -m)"
case "$ARCH" in
  x86_64) CMAKE_HASH=931e3c0d546ee03ca72bb147ccd9b49e3b6252f765f66bf21b9d165519940458 ;;
  aarch64)
    CACHE="$ROOT/build/wenet-aarch64"
    DEPS="$ROOT/.cache/wenet-deps/aarch64"
    CMAKE_HASH=7909cc2128ce9442c63ce674a0bfb0e4f4ce04cef667d887e15ad5670d594ba7 ;;
  *) echo "Unsupported native build architecture: $ARCH" >&2; exit 1 ;;
esac
CMAKE="$CACHE/cmake-3.28.6-linux-$ARCH/bin/cmake"
mkdir -p "$CACHE" "$SOURCES" "$ROOT/runtime/lib"

fetch() {
  if [ ! -f "$2" ]; then
    if ! curl -fsSL --retry 1 --connect-timeout 10 --speed-limit 1024 --speed-time 30 -o "$2.part" "$1"; then
      [[ "$1" == https://github.com/* ]] || return 1
      curl -fsSL --retry 2 --max-time 300 -o "$2.part" "https://gh-proxy.com/$1"
    fi
    mv "$2.part" "$2"
  fi
}

if [ ! -d "$SOURCE" ]; then
  fetch "https://codeload.github.com/wenet-e2e/wenet/tar.gz/$COMMIT" "$CACHE/wenet.tar.gz"
  echo "b328889e72b78db2f33b5882b54b44af4a5665c09fcc881c5b734a0167df43ec  $CACHE/wenet.tar.gz" | sha256sum -c -
  tar -xzf "$CACHE/wenet.tar.gz" -C "$SOURCES"
fi
if [ ! -x "$CMAKE" ]; then
  fetch "https://github.com/Kitware/CMake/releases/download/v3.28.6/cmake-3.28.6-linux-$ARCH.tar.gz" "$CACHE/cmake.tar.gz"
  echo "$CMAKE_HASH  $CACHE/cmake.tar.gz" | sha256sum -c -
  tar -xzf "$CACHE/cmake.tar.gz" -C "$CACHE"
fi
if [ ! -d "$CACHE/boost_1_75_0" ]; then
  fetch "https://archives.boost.io/release/1.75.0/source/boost_1_75_0.tar.gz" "$CACHE/boost.tar.gz"
  echo "aeb26f80e80945e82ee93e5939baebdca47b9dee80a07d3144be1e1a6a66dd6a  $CACHE/boost.tar.gz" | sha256sum -c -
  tar -xzf "$CACHE/boost.tar.gz" -C "$CACHE"
fi
bash "$ROOT/scripts/fetch-wenet-deps.sh"
if [ ! -d "$CACHE/openfst" ]; then
  cp -a "$DEPS/openfst" "$CACHE/openfst"
  cp -a "$SOURCE/runtime/core/patch/openfst/." "$CACHE/openfst/"
fi
mkdir -p "$SOURCE/runtime/libtorch/fc_base"
if [ ! -d "$SOURCE/runtime/libtorch/fc_base/wetextprocessing-src" ]; then
  cp -a "$DEPS/wetextprocessing" "$SOURCE/runtime/libtorch/fc_base/wetextprocessing-src"
fi
# Match the multithreaded Docker runtime patch.
"$OPENLOCALASR_PYTHON" - "$SOURCE/runtime/core/decoder/params.h" "$CACHE/openfst" <<'PY'
import pathlib
import sys
def update(path, text):
    if path.read_text() != text:
        path.write_text(text)
p = pathlib.Path(sys.argv[1])
text = p.read_text()
update(p, text.replace('const int kNumGemmThreads = 1;',
                       'const int kNumGemmThreads = FLAGS_core_number;'))
p = p.parents[1] / 'websocket/websocket_server.cc'
update(p, p.read_text().replace('make_address("0.0.0.0")', 'make_address("127.0.0.1")'))
# GCC 15 diagnoses these old OpenFST template errors even before instantiation.
headers = pathlib.Path(sys.argv[2]) / 'src/include/fst'
p = headers / 'fst.h'
text = p.read_text()
for name in ('isymbols_', 'osymbols_'):
    text = text.replace(f'{name} = impl.{name} ? impl.{name}->Copy() : nullptr;',
                        f'{name}.reset(impl.{name} ? impl.{name}->Copy() : nullptr);')
update(p, text)
p = headers / 'bi-table.h'
update(p, p.read_text().replace('new S(table.s_)', 'new S(*table.selector_)'))
PY
"$CMAKE" -S "$SOURCE/runtime/libtorch" -B "$CACHE/build" \
  -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF \
  -DCMAKE_BUILD_WITH_INSTALL_RPATH=ON '-DCMAKE_INSTALL_RPATH=$ORIGIN/lib' \
  "-DCMAKE_EXE_LINKER_FLAGS=-Wl,-rpath-link,$DEPS/libtorch/lib" \
  -DFETCHCONTENT_SOURCE_DIR_LIBTORCH="$DEPS/libtorch" \
  -DFETCHCONTENT_SOURCE_DIR_BOOST="$CACHE/boost_1_75_0" \
  -DFETCHCONTENT_SOURCE_DIR_GFLAGS="$DEPS/gflags" \
  -DFETCHCONTENT_SOURCE_DIR_GLOG="$DEPS/glog" \
  -DFETCHCONTENT_SOURCE_DIR_OPENFST="$CACHE/openfst" \
  -DFETCHCONTENT_SOURCE_DIR_WETEXTPROCESSING="$SOURCE/runtime/libtorch/fc_base/wetextprocessing-src"
"$CMAKE" --build "$CACHE/build" --target websocket_server_main -j"${BUILD_JOBS:-4}"
cp "$CACHE/build/bin/websocket_server_main" "$ROOT/runtime/"
cp -P "$DEPS/libtorch/lib/"*.so* "$ROOT/runtime/lib/"
if [ ! -d "$ROOT/runtime/wenet" ]; then
  cp -a "$SOURCE/wenet" "$ROOT/runtime/wenet"
fi
cp "$SOURCE/LICENSE" "$ROOT/runtime/WENET_LICENSE"
echo "[runtime] ready at $ROOT/runtime"
