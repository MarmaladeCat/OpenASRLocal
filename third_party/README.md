# Third-party source

**English** | [简体中文](README.zh-CN.md)

WeNet is pinned to d17059667d6afe0680d19b3a4948ab825ef25105. Download/preparation scripts place original source under `sources/wenet-<commit>/`, excluded from Git. Executable runtimes install under runtime/; OPENLOCALASR_MODELS_DIR selects models.

scripts/fetch-wenet-deps.sh pins/verifies LibTorch dependencies. Downloads cache in .cache/wenet-deps/; native intermediates in build/wenet/. Existing build scripts retain compatibility patches. Downloads/models/frameworks each follow their own licenses.
