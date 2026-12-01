# Third-party source

**English** | [简体中文](README.zh-CN.md)

The additional seven checkpoints have per-file content IDs, repositories and revisions in [the asset lock](../src/openlocalasr/domain/asr_assets.json). FireRed uses the [upstream Apache-2.0 AED implementation](https://github.com/FireRedTeam/FireRedASR2S), installed at a fixed revision only for that worker. Zipformer uses sherpa-onnx; Fun-ASR-Nano uses FunASR. The Transformers runtime serves Qwen 0.6B, Voxtral Realtime, Nemotron 3.5 Streaming and VibeVoice-ASR. Model terms apply separately to each set of weights.

ASR weights are separate downloads, not included in the service license or image. See the upstream model cards and terms for [NVIDIA Parakeet v3](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3), [Qwen3-ASR 1.7B](https://huggingface.co/Qwen/Qwen3-ASR-1.7B-hf), and [OpenAI Whisper turbo](https://huggingface.co/openai/whisper-large-v3-turbo). OpenLocalASR loads local safetensors using the Transformers implementation, without executing repository Python code.

WeNet is pinned to d17059667d6afe0680d19b3a4948ab825ef25105. Download/preparation scripts place original source under `sources/wenet-<commit>/`, excluded from Git. Executable runtimes install under runtime/; OPENLOCALASR_MODELS_DIR selects models.

scripts/fetch-wenet-deps.sh pins/verifies LibTorch dependencies. Downloads cache in .cache/wenet-deps/; native intermediates in build/wenet/. Existing build scripts retain compatibility patches. Downloads/models/frameworks each follow their own licenses.

Cross-target dependency preparation packages the unmodified Python 3 fallback from
[crcmod 1.7](https://pypi.org/project/crcmod/1.7/) (MIT). `entrypoints/source_wheels.py` pins
the upstream source SHA-256 and retains the original metadata, license and README in its portable wheel.
