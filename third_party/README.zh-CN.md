# 第三方源码

[English](README.md) | **简体中文**

扩展的七款模型的逐文件内容哈希、仓库与固定版本见[资源锁文件](../src/openlocalasr/domain/asr_assets.json)。FireRed 使用 [Apache-2.0 上游 AED 实现](https://github.com/FireRedTeam/FireRedASR2S)，按固定提交安装，仅供其独立进程加载。Zipformer 使用 sherpa-onnx，Fun-ASR-Nano 使用 FunASR；Qwen 0.6B、Voxtral Realtime、Nemotron 3.5 Streaming 和 VibeVoice-ASR 使用 Transformers。各权重分别遵守其模型条款。

模型权重独立下载，不包含在服务许可证或镜像中。上游模型说明和使用条款见 [NVIDIA Parakeet v3](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3)、[Qwen3-ASR 1.7B](https://huggingface.co/Qwen/Qwen3-ASR-1.7B-hf)、[OpenAI Whisper turbo](https://huggingface.co/openai/whisper-large-v3-turbo)。OpenLocalASR 使用 Transformers 实现加载本地 safetensors，不执行模型仓库中的 Python 代码。

WeNet 固定提交 `d17059667d6afe0680d19b3a4948ab825ef25105`，下载和准备脚本
将原始源码放入 `sources/wenet-<commit>/`。该目录不提交 Git。
可执行运行时安装到 `runtime/`，模型统一由 `OPENLOCALASR_MODELS_DIR` 指定。

WeNet 的 LibTorch 构建依赖由 `scripts/fetch-wenet-deps.sh` 固定版本并校验，
下载缓存位于 `.cache/wenet-deps/`，原生编译中间文件位于 `build/wenet/`。
兼容补丁保留在现有构建脚本中；下载资源、模型与框架分别遵守其许可证。

跨目标依赖准备使用 [crcmod 1.7](https://pypi.org/project/crcmod/1.7/)（MIT）
未经修改的 Python 3 回退实现。`entrypoints/source_wheels.py` 固定上游源码 SHA-256，
并在通用 wheel 中保留原始元数据、许可证与 README。
