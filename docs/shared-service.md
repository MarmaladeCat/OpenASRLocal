# Shared CPU/CUDA inference service

**English** | [简体中文](shared-service.zh-CN.md)

OpenLocalASR separates model artifacts, inference adapters and named deployments. By default you can save several named deployments but only the selected one loads, including after restart. Recognition requests never download or switch models. To keep several models resident on one port, start with `--serving-mode shared` (or `OPENLOCALASR_SERVING_MODE=shared`). A deployment's `name` is the model identifier clients send; `model`
selects a catalog artifact. Each entry in `devices` creates one isolated, one-session worker.

## Native installation (default)

Use Python 3.12 and Linux audio/OpenMP libraries (`libsndfile1`, `ffmpeg`, `libgomp1`). Install the
lightweight control service and selected engines in this product's own environments:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install .
python3.12 scripts/install-engine.py --engine whisper --device cpu --directory .cache/engines/whisper
python3.12 scripts/install-engine.py --engine sherpa --device cpu --directory .cache/engines/sherpa
```

Copy [the CPU config](../packaging/deployment/service.example.json) to your private configuration.
Set each deployment's `python` to the absolute path printed by its engine installer. Paths belong
only in your local config. Omit `python` when the control interpreter already has that engine.
Set a writable `OPENLOCALASR_MODELS_DIR`, then start and initialize the management password in `/admin`:

```bash
.venv/bin/python -m openlocalasr --config service.json --punctuation rule
```

`--config` / `OPENLOCALASR_CONFIG` selects the persistent configuration, defaulting to `service.json`
under the data directory. An empty installation starts without a model. A single deployment
can also use `--model whisper_small --devices cpu --compute-type int8 --auto-download`.
Use `--offline` to prohibit automatic preparation for that CLI deployment. For config deployments,
set `offline: true` on each relevant entry. Inference workers always load local resources with HF
offline flags; network downloads happen only in the control downloader before loading.

For systemd, adapt [the unit](../packaging/deployment/openlocalasr.service), create its service user,
install the control/engine environments and place the config/environment file at the unit's paths.
`service.env` contains the private API key and data overrides. Run the service as the data owner.
`--punctuation rule` or `off` avoids an additional punctuation runtime; automatic CT punctuation
uses the control environment's optional FunASR CPU dependencies, independently of ASR devices.

## Devices, precision and capacity

- `cpu` hides CUDA devices from the worker, including model auxiliaries.
- `cuda:0`, `cuda:2` select indices in the **parent process's visible device list**. With
  `CUDA_VISIBLE_DEVICES=2,5`, `cuda:1` selects physical device 5. Inside that worker it becomes
  `cuda:0`. In a container, indices refer to the devices exposed to the container.
- `cuda:GPU-...` selects a UUID. A parent `CUDA_VISIBLE_DEVICES` mask can list full UUIDs or
  unique `GPU-` prefixes in the desired order. Discovery stops at an ambiguous, unknown or
  repeated entry. The service checks the masked inference interpreter's enumeration before
  narrowing a UUID mask. A UUID outside that list cannot be selected.
- `devices: ["cuda:0", "cuda:1"]` creates two independent model replicas, not tensor parallelism.
  Repeated CPU entries or GPU entries create additional independent replicas and consume additional RAM/VRAM.
- `compute_type`: FunASR and this Zipformer artifact accept `default`/`float32`; Whisper accepts
  CTranslate2 precision names such as `int8`, `float16`, `int8_float16`; Qwen accepts
  `float32`/`float16`/`bfloat16`. Unsupported hardware/precision fails loading without CPU fallback.
- `threads` defaults to 4. Every replica has one inference slot. Default `queue_size: 0` rejects
  overflow; a positive queue size permits bounded waiting, with `queue_timeout` 1–5 seconds
  (default 3). This short bound accommodates Portal's startup handshake. Requests must select a
  ready deployment: recognition never initiates downloads or waits for cold loading.

`GET /v1/devices` reports CPU cores, optional `nvidia-smi` inventory and the parent CUDA mask.
Inventory is not proof that any engine can perform CUDA inference. Actual CUDA inference,
multi-GPU performance and capacity require testing on the target machine.

## Available adapters and artifacts

| Catalog ID | Adapter / devices | Realtime inference | Session hotwords |
| --- | --- | --- | --- |
| `funasr_sensevoice_small` | FunASR, CPU/CUDA | Offline VAD segments + rolling previews | None |
| `funasr_paraformer_zh`, `funasr_paraformer_en` | FunASR, CPU/CUDA | Offline VAD segments + rolling previews | None |
| `funasr_seaco_paraformer` | FunASR, CPU/CUDA | Offline VAD segments + rolling previews | Decoder/context bias |
| `whisper_small`, `whisper_large_v3` | faster-whisper/CTranslate2, CPU/CUDA | Offline segments + rolling previews | Keyword prompt |
| `zipformer_zh_en` | sherpa-onnx, CPU | Native incremental Transducer | Decoder bias, modified beam search |
| `qwen3_asr_06b`, `qwen3_asr_17b` | Qwen-ASR Transformers, CPU/CUDA | Offline segments + rolling previews | Context prompt |

Whisper covers many languages; Zipformer targets Chinese/English mixing; Qwen targets multilingual
and Chinese dialect recognition. Choose by measured accuracy and latency, not family name alone.
CPU support does not imply that every large model meets realtime throughput. The pinned sherpa
wheel is CPU-only. Qwen vLLM native streaming, cross-card sharding, dynamic batching, two-pass ASR,
FireRed and Voxtral adapters are not implemented. The shared service accepts only the adapters
listed here; it does not route requests through the old single-active-model runtime.

## File and realtime semantics

Both public endpoints remain [API v1](API.md). HTTP accepts a complete PCM16 WAV (16 kHz mono,
at most 60 seconds / 4 MB JSON); offline adapters transcribe windows of at most 30 seconds without
preview re-decodes. Window boundaries can lose context; this is not a long-file batch job API.
Sherpa feeds file audio incrementally and flushes its decoder, then HTTP collects final segments.

WS accepts continuous PCM. Offline adapters use energy VAD and segments of up to 18 seconds.
Where enabled, previews require 1.2 seconds of audio and elapsed time. A slow decode or burst
upload skips stale previews, not audio. A segment endpoint takes priority over a preview.
Sherpa keeps an independent streaming cache and model endpoints.
Final sentence IDs increase and published finals never change. Sentence times are approximate;
word arrays remain empty. A worker bounds real-time input to one hour and idle upload to 120
seconds. Transport buffering is bounded and inference backpressures the sender. Disconnects do
not interrupt an executing native kernel: the replica stays reserved until it ends; a worker
that cannot become idle within 65 seconds is terminated and marked unhealthy. Failed work is
not automatically replayed. A failed native inference call also invalidates the replica, since
OOM or framework exceptions can leave unsafe state. Unload/recreate the affected deployment to recover.

`parameters.hotwords` is a list of at most 100 strings, each 1–64 characters, total UTF-8 at most
4096 bytes. Duplicates are removed; weights, controls and colon syntax are rejected. Sherpa also
rejects `/`, its internal phrase delimiter. Unsupported models reject hotwords. `language` is
available only where advertised; use the engine's accepted values (Whisper language codes,
Qwen language names, SenseVoice codes). Omitted options inherit deployment defaults; explicit
empty hotwords clear them for that session. `hotwords_submitted` reports the number passed to the engine, not guaranteed recognition
or improved recall. Text replacement is not used to simulate hotwords.

Portal discovers the selected deployment's capabilities and forwards supported terms without
weights through both HTTP and WS. Its session-ready report distinguishes applied and omitted terms.

## Preparation and operations

New Hugging Face artifacts pin repository commits; the downloader verifies file size and LFS
SHA256 or Git blob SHA1, writes a SHA256 manifest and atomically installs complete directories.
ModelScope models retain the existing file-manifest SHA256 checks. The existing ModelScope builtins
track their configured revision (`master` by default); use a custom catalog with a fixed revision
when you need immutable ModelScope inputs. Installed status is structural, not a recurring hash audit.
Offline copies must include all model/processor/tokenizer files and manifests. Invalid existing
directories are never overwritten. Downloads are serialized and deduplicated within one service;
failed transfers can be retried, starting again from scratch. Do not run concurrent downloaders
against the same destination. Downloads already running finish independently if a deployment is
unloaded; they do not activate an unloaded model.

Authenticated management:

- `GET /v1/deployments`: configs, capabilities, states, replica devices/session counts and waiting count.
- `POST /v1/deployments` or `PUT /v1/deployments/{name}`: persist a deployment object → 202, standby profiles are saved without loading; active deployments prepare asynchronously. Updating drains the old deployment first.
  `python` executable overrides are accepted only in the local config, not via HTTP.
- `DELETE /v1/deployments/{name}`: enter `draining`, reject new requests, wait for active leases,
  then unload. The HTTP call completes after draining; use a sufficiently long client timeout.
- `PUT /v1/models/active`: select a saved deployment or installed catalog model. In single mode the old deployment unloads first; selection during a session or load returns 409.

States: `preparing`, `loading`, `ready`, `draining`, `error`. A downloaded model is not ready until
all replicas of the running deployment have loaded. `/health` reports the default
deployment's state; inspect per-deployment state when using other models. Management changes
persist atomically and restore on restart. See [browser management and runtime packages](administration.md).

## CUDA and container deployment

Native CUDA engine installation:

```bash
python3.12 scripts/install-engine.py --engine qwen --device cuda --directory .cache/engines/qwen-cuda
```

This installs PyTorch 2.9.1 CUDA 12.8 user-space wheels; the host needs a compatible NVIDIA driver.
Use the printed interpreter in [the CUDA config](../packaging/deployment/service.cuda.example.json),
adjust GPU selectors and model size, and launch the same control service. Whisper/FunASR can use
their corresponding installer choices. Worker bootstrap exposes this environment's NVIDIA library
directories before loading inference libraries.

Containers use the same config and model directory. The pinned Python 3.12 Dockerfile defaults
to FunASR/CPU. Its `ENGINE` build argument accepts extras such as `whisper,sherpa`; `TORCH_INDEX`
selects `cpu` or `cu128`. CUDA Compose is [packaging/compose.cuda.yaml](../packaging/compose.cuda.yaml):
set `OPENLOCALASR_CONFIG_DIR` to a writable directory containing `service.json`, plus model path and published
port. The host also needs NVIDIA Container Toolkit. Engine paths in container configs refer to
container paths; omit `python` for the image's installed engine. Container recipes do not imply
GPU acceptance. Release builds continue through `scripts/build.py`; default service DEB/MSI packages
contain the control layer and private Python. Download/import optional inference environments separately.

For example, `python scripts/build.py --deployment docker --arch amd64 --engine qwen --torch-index cu128`
builds a separate CUDA image/bundle flavor through the product release pipeline. For a CPU
Whisper/Zipformer image use `--engine whisper,sherpa --torch-index cpu`. Exported CUDA bundles
include `compose.cuda.yaml` without a source-build requirement.
