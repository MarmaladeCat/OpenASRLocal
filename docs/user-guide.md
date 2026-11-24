# OpenLocalASR user guide

**English** | [简体中文](user-guide.zh-CN.md)

Version **0.14.0**. Runs local models through HTTP/WS; `/settings` selects the active model. See [API](API.md), [GPL v3](../LICENSE), and [third-party weights/frameworks](../third_party/README.md).

## 1. Logical architecture

### 1.1 Control service, models, inference

```text
Recording client → Portal → LocalASR auth/protocol (default 10095)
                              ├─ model directory/download tasks
                              ├─ active ASR inference subprocess
                              └─ optional punctuation
```

No microphone capture, notes management, or system text injection. Portal normally adapts to Input/Notes/Drafts; developers may call the DashScope subset directly.

Control API starts before models are ready. Weights live separately; activation creates an inference subprocess. **Reachable service, downloaded model, loaded model, and successful real recognition are four distinct states.**

### 1.2 Active model per instance

One active ASR model per instance; every requested model must match. Switching is service-wide, blocked during recognition/loading. Simultaneous models require separate ports/runtime directories/resource budgets.

Default: funasr_sensevoice_small. Installed means weight structure exists, not runtime availability. FunASR, WeNet Python, and WeNet libtorch differ; default CPU packages mainly prepare FunASR.

## 2. Installation and configuration

### 2.1 Packages, space, dependencies

CPU ZIP includes service/offline wheels/checksums/install.py/run.py, not Python/system libraries/models. Docker includes image/recipes/CPU runtime, not weights. Choose one deployment.

Windows amd64; Linux amd64/arm64 by CPU. Disk must fit extraction, venv, models, temporary downloads. Model RAM cannot be inferred from installer size. Verify SHA256SUMS using Windows Get-FileHash -Algorithm SHA256 or Linux sha256sum.

### 2.2 Windows CPU ZIP

1. Install **Python 3.12 x64** and official [Visual C++ x64 Redistributable](https://aka.ms/vs/17/release/vc_redist.x64.exe). Check py -3.12 --version.
2. Extract OpenLocalASR_0.14.0_windows_amd64_local.zip to a writable location; open PowerShell beside install.py.
3. Install offline dependencies, then download weights online:

```powershell
py -3.12 install.py
py -3.12 run.py download funasr_sensevoice_small
```

4. Generate a random ASCII service key and retain it privately for future startup/Portal. This sets only the current terminal, not future windows:

```powershell
$env:OPENLOCALASR_API_KEY = py -3.12 -c "import secrets; print(secrets.token_urlsafe(32))"
py -3.12 run.py --model funasr_sensevoice_small
```

5. Keep service running; query from another PowerShell:

```powershell
Invoke-RestMethod http://127.0.0.1:10095/health
```

![LocalASR health in Windows browser](images/windows-health.png)

Real Edge /health, deliberately unconfigured with no active model. This is not a desktop manager or proof of inference; actual recognition requires ready. Original capture version is disclosed in [testing](testing.md).

### 2.3 Linux CPU ZIP

Prepare Python 3.12/venv, libsndfile1, ffmpeg, libgomp1 or equivalents. Baseline: Debian 12/glibc 2.36; check wheel/system compatibility on older distributions. In the matching ZIP extraction:

```bash
python3.12 install.py
python3.12 run.py download funasr_sensevoice_small
export OPENLOCALASR_API_KEY="$(python3.12 -c 'import secrets; print(secrets.token_urlsafe(32))')"
python3.12 run.py --model funasr_sensevoice_small
```

Query curl http://127.0.0.1:10095/health separately. Retain/reuse your key; regenerating requires updating Portal.

![LocalASR health in Linux browser](images/linux-health.png)

Real Chrome service response without a loaded model, illustrating liveness/readiness differences.

`install.py` checks OS/CPU/Python/wheel hashes and installs bundled wheels into `.venv/`. Data defaults to Windows `%ProgramData%/OpenASR/localasr` or Linux `/var/lib/OpenASR/localasr`, with `models/` and `cache/` beneath it. Run installation elevated to prepare permissions; Linux sudo assigns data to its invoking user, or select `--data-owner USER` (Windows accepts a SID). Run recognition as that ordinary owner. Source installations prepare data with their own Python: `python -m openlocalasr.entrypoints.data --owner USER`. `OPENASR_DATA_ROOT` relocates the namespace; `OPENLOCALASR_DATA` relocates this product. Explicit model/framework cache overrides remain supported. Download and service now share the default model directory; `--models-dir` is optional.

Stop LocalASR before migration. `install.py --migrate-data-from OLD_DATA_ROOT` or `python -m openlocalasr.entrypoints.data --source OLD_DATA_ROOT --owner USER` copies a complete old root through private staging, retaining the source and never replacing an existing destination. An old ZIP's `runtime/` can be used when it contains `models/`. Verify models before deleting old copies. Model weights, framework caches and state can then be removed together by deleting only `localasr/`. A custom `install.py --directory` still requires calling that environment's Python directly.

### 2.4 Linux Docker bundle

Extract matching docker.tar.gz; enter OpenLocalASR:

```bash
docker load -i image.tar
cp .env.example .env
```

Edit .env: at least a random OPENLOCALASR_API_KEY, host model directory, port/model. Then:

```bash
docker compose run --rm asr openlocalasr-download funasr_sensevoice_small --models-dir /models
docker compose up -d
docker compose ps
docker compose logs --tail 50 asr
```

Use standalone docker-compose v2 if no plugin. Container /models mounts the .env host directory; no second Python installation. Healthy means API accessible; still require ready.

### 2.5 Portal and first recognition

1. Require /health ready and authenticated /v1/models active matching the intended model.
2. Add Portal OpenLocalASR upstream: same-host noncontainer example `ws://127.0.0.1:10095/api-ws/v1/inference`, model funasr_sensevoice_small, matching service key.
3. Save/test, select from a client, speak briefly, stop/await final.
4. Inspect output/errors before longer recordings. Health queries do not consume recognition tasks.

Remote/container Portal needs reachable addresses; container loopback is itself. Clients still use Portal HTTP(S)/ASR keys, not LocalASR keys.

### 2.6 Linux x86-64: run FunASR on an NVIDIA GPU from source

From the product source directory, install CUDA-enabled PyTorch with Python 3.12. The NVIDIA driver must support the CUDA 12.6 wheels. The CPU offline packages and Docker image do not include this runtime.

```bash
OPENLOCALASR_PYTHON=python3.12 bash scripts/setup.sh --cuda
export OPENLOCALASR_DATA="$PWD/runtime/localasr"
bash scripts/download-model.sh funasr_sensevoice_small
export OPENLOCALASR_API_KEY="$(.venv/bin/python -c 'import secrets; print(secrets.token_urlsafe(32))')"
CUDA_VISIBLE_DEVICES=0 OPENLOCALASR_FUNASR_DEVICE=cuda bash scripts/run.sh --model funasr_sensevoice_small
```

Replace `0` with the chosen GPU UUID (see `nvidia-smi -L`) or CUDA ordinal. Each worker sees one card as `cuda:0`. Its startup log reports actual weight placement; authenticated `/v1/models` reports the physical UUID and request count per replica. Python ASR models fail loading if a requested GPU is unavailable.

### 2.7 Bootstrap from a base Linux system

From the product source on Debian/Ubuntu x86-64, with network, Bash, apt and permission to install system packages, the bootstrap prepares private Python 3.12.10, inference dependencies, compiler, native WeNet runtime and the selected model. GPU requires a compatible host NVIDIA driver. CPU requires no driver.

```bash
bash scripts/bootstrap-linux.sh run --devices cpu --model funasr_sensevoice_small
bash scripts/bootstrap-linux.sh run --devices 0,1 --model funasr_paraformer_zh
```

Set your business key before launch (section 2.3). `prepare` prepares only; `run` prepares and starts. `--devices` or `OPENLOCALASR_DEVICES` accepts `cpu` (default), `single` (first visible card), `all` (all visible cards), or a list of ordinals or full GPU UUIDs. Ordinals index the list **after** `CUDA_VISIBLE_DEVICES` filtering. Each selected GPU hosts one copy of the active model; concurrent sessions prefer the least busy replica. The four native WeNet libtorch entries use one CPU worker. WeNet Python SenseVoice and the four FunASR ASR entries support CUDA. CT punctuation is an auxiliary CPU model.

`bash scripts/bootstrap-linux.sh build --deployment docker-full --arch amd64` prepares the packaging tools and builds the image bundle with CPU/CUDA inference and native WeNet in a pinned Linux environment. The build user needs access to a Docker daemon. GPU containers also require the host NVIDIA Container Toolkit. Extract/load as in section 2.4; CPU uses `compose.yaml`, GPU uses `docker compose -f compose.yaml -f compose.gpu.yaml up -d`. Set `OPENLOCALASR_DEVICES` for GPU placement. Weights are stored separately.

### 2.8 Additional multilingual checkpoints

| Model ID | Upstream model | Language/use | Weight download |
|---|---|---|---:|
| `parakeet_tdt_v3` | NVIDIA Parakeet TDT 0.6B v3 | 25 European languages including English; **no Mandarin** | 2.51 GB |
| `qwen3_asr_1_7b` | Qwen3-ASR 1.7B (official Transformers checkpoint) | Multilingual, including Mandarin and English; automatic language detection | 4.08 GB |
| `whisper_large_v3_turbo` | OpenAI Whisper large-v3-turbo | Multilingual transcription in the spoken language | 1.62 GB |

Use the updated inference environment (`scripts/setup.sh --cuda` for GPU), then run `bash scripts/download-model.sh qwen3_asr_1_7b` or submit its ID to `POST /v1/models/download`. Repeat for other desired IDs. These use pinned Hugging Face revisions; only inference assets are fetched, weights are SHA-256 checked, and an installed model directory works offline. Allow space for both the download cache and installed directory. On an offline host copy the **entire** installed directory into the configured models root. Select it at `/settings` or pass `--model` and `--devices` at startup. All three support CPU and one replica per selected GPU. WS previews re-decode buffered speech; these are not native streaming models. Downloading does not activate a model.

On CPU, Qwen and Whisper emit final segments at pauses or at the end of the task instead of re-decoding every partial preview. Allow up to five minutes for a final result on slower CPUs; the HTTP audio length limit remains 60 seconds.

### 2.9 Additional models and streaming modes (Linux x86-64)

Use `openlocalasr-download --help` for installation options. Refresh `/settings` after installation and select a model. `streamingMode` in `GET /v1/models` describes the decoder used by the service: `native` updates model state with new audio; `segmented` decodes growing segments or complete utterances; `not-applicable` denotes punctuation. Both ASR modes accept HTTP and WebSocket audio. Interim text by itself does not establish native streaming.

| Model ID | Live decoder | Intended use |
|---|---|---|
| `voxtral_realtime` | Native streaming | Voxtral Mini 4B multilingual dictation |
| `nemotron_streaming` | Native streaming | Nemotron 3.5 ASR 0.6B multilingual dictation |
| `zipformer_zh_en` | Native streaming | Chinese and English on CPU |
| `firered_asr2` | Segmented | FireRedASR2-AED, Chinese dialects and code switching |
| `fun_asr_nano` | Segmented | Fun-ASR-Nano-2512, Chinese, English and Japanese |
| `qwen3_asr_0_6b` | Segmented | Smaller Qwen3-ASR |
| `vibevoice_asr` | Segmented | VibeVoice-ASR transcript only; HTTP retains its 60-second cap, with no speaker track |

These seven installers reuse pinned Hub cache entries first and otherwise download directly from `https://hf-mirror.com` without system proxies. Only verified inference assets are installed; runtime is offline. The four WeNet U2 models also use native streaming. SenseVoice, Paraformer, Parakeet TDT v3, Whisper turbo and Qwen3-ASR 1.7B use segmented decoding here.

## 3. Configuration and operation

### 3.1 Select the active model

Open `http://127.0.0.1:10095/settings`, enter the service key, refresh, select an installed ASR model and press Activate. Wait for `ready`. Recognition with an inactive model is rejected and never changes the active model. Finish open sessions before switching.

Use launch arguments, environment, public model APIs. Launch/environment changes require restart; activation applies immediately to the running instance. Runtime selection is not written back into startup configuration.

| Setting          | Entry/default                                                               |
| ---------------- | --------------------------------------------------------------------------- |
| Host             | --host / OPENLOCALASR_HOST; local 127.0.0.1, container 0.0.0.0              |
| Port             | --port / OPENLOCALASR_PORT; 10095                                           |
| Model root       | --models-dir / OPENLOCALASR_MODELS_DIR; default OpenASR/localasr/models       |
| Startup model    | --model / OPENLOCALASR_MODEL; funasr_sensevoice_small                       |
| Business key     | OPENLOCALASR_API_KEY; fallback local-asr; deploy with explicit random ASCII |
| Punctuation      | --punctuation / OPENLOCALASR_PUNCTUATION; auto (default), rule, off         |
| WeNet executable | --binary, only with corresponding native runtime prepared                   |

Docker OPENLOCALASR_BIND/PORT controls host publication. .env model path is host-side; container remains /models. Portal model names are IDs, not filesystem paths.

### 3.2 Inspect state

Public /health reports service/state. Business/model APIs need `Authorization: Bearer <Key>`; the same key permits downloading/switching.

PowerShell with matching key:

```powershell
$headers = @{ Authorization = "Bearer $env:OPENLOCALASR_API_KEY" }
Invoke-RestMethod http://127.0.0.1:10095/v1/models -Headers $headers
```

Linux:

```bash
curl --fail-with-body -H "Authorization: Bearer $OPENLOCALASR_API_KEY" \
  http://127.0.0.1:10095/v1/models
```

Inspect status/active/error/sessions/models; model installed/runtime/task/download shows weights/progress.

| State        | Meaning/action                                              |
| ------------ | ----------------------------------------------------------- |
| unconfigured | No active model; download/activate ASR                      |
| loading      | Inference process loading; wait, do not repeatedly switch   |
| ready        | Runtime ready; proceed with real-audio verification         |
| error        | Inspect error/logs, repair weights/dependencies, reactivate |

### 3.3 Download and activate separately

For management-only startup set OPENLOCALASR_MODEL to empty before launch (Docker .env: OPENLOCALASR_MODEL=). This differs from an unset variable using default.

Example Chinese Paraformer download:

```powershell
$body = @{ model = 'funasr_paraformer_zh' } | ConvertTo-Json
Invoke-RestMethod http://127.0.0.1:10095/v1/models/download -Method Post `
  -Headers $headers -ContentType 'application/json' -Body $body
```

```bash
curl --fail-with-body -X POST -H "Authorization: Bearer $OPENLOCALASR_API_KEY" \
  -H 'Content-Type: application/json' -d '{"model":"funasr_paraformer_zh"}' \
  http://127.0.0.1:10095/v1/models/download
```

**202 means accepted**, not finished. Poll /v1/models progress/errors/installed, then activate after download:

```powershell
Invoke-RestMethod http://127.0.0.1:10095/v1/models/active -Method Put `
  -Headers $headers -ContentType 'application/json' -Body $body
```

```bash
curl --fail-with-body -X PUT -H "Authorization: Bearer $OPENLOCALASR_API_KEY" \
  -H 'Content-Type: application/json' -d '{"model":"funasr_paraformer_zh"}' \
  http://127.0.0.1:10095/v1/models/active
```

Another 202 still is not ready. Await loading, update Portal's model name. For persistence after restart, update startup/OPENLOCALASR_MODEL. Download one model at a time; no switching during active recognition/loading.

### 3.4 Model selection

Default FunASR SenseVoice Small is multilingual. Try funasr_paraformer_zh/en for Chinese/English; funasr_seaco_paraformer is another FunASR model. Compare fixed short audio for language, accuracy, speed, memory.

funasr_ct_punc has task punctuation and **cannot activate as ASR**. sensevoice_small and funasr_sensevoice_small identify different runtimes, not aliases. WeNet libtorch requires additional native runtime absent from default ZIP.

Model capabilities do not imply exposed service APIs. No session personal hotwords or actual token usage currently. Saved Portal hotwords/null tokens do not prove local-model adoption.

### 3.5 Punctuation and audio

off bypasses extra service punctuation while retaining engine output; rule applies rules; auto tries available punctuation models with fallback. Download funasr_ct_punc to the same root for on-demand auto loading; it does not replace ASR, and first loading can add latency.

Portal clients handle sampling/protocol. Direct WS requires 16 kHz mono little-endian PCM16: run-task, await task-started, binary audio, finish-task, await task-finished. HTTP accepts ≤60-second 16 kHz mono PCM16 WAV Base64 Data URI, not paths/MP3/arbitrary URLs/SSE. See [API examples](API.md).

## 4. Advanced configuration

### 4.1 Offline models/custom roots

Download complete model directories online, copy under the offline model root, retaining weights/config/vocabulary/manifests. Not just model.pt, and no extra nesting of the root. installed is structural, not inference integrity: load/test fixed audio after copying.

Incomplete existing same-name directories fail rather than overwrite. Inspect/back up/move them before retrying. Temporary downloads are not finished models.

Experienced FunASR users may add catalog.json arrays with unique name/title/description/repository/pinned revision. Custom entries currently require runtime="funasr", task="asr" and nonbuiltin names. Match dependencies/interfaces/licenses; registration cannot make arbitrary models compatible.

### 4.2 Remote, containers, multiple instances

Keep loopback privately; remote deployments use explicit interfaces/HTTPS-WSS proxies. Business keys also authorize model management, so normally give them to Portal administrators, not ordinary clients.

Same Docker network may use service names; cross-project networks need sharing/reachable host addresses. Changing Portal URL does not change LocalASR binding.

Instances need independent ports/writable directories; avoid concurrent downloads to one target. With CT punctuation also separate OPENLOCALASR_PUNCTUATION_PORT (default 10097). CPU/RAM contention increases latency; measure real audio before allocating instances/threads. Accepted connections are not throughput guarantees.

### 4.3 Stop, backup, upgrade

Foreground Ctrl+C stops normally; Docker compose down in its deployment directory retains host models. End client recording before shutdown. Disconnected tasks need new connections, never resumption.

Back up model root/catalog.json/startup/.env/key. Extract new ZIP, rerun install.py for the target system, point at existing models. Never copy venv across OS/CPU. Docker loads new image/updates IMAGE, retains mounts, recreates/verifies active/ready.

Key/port/model changes require Portal updates. Reinstalling dependencies cannot repair a wrong profile model name.

## 5. Frequently asked questions

### Windows c10.dll / WinError 126?

Check Python 3.12 x64, amd64 package, official VC++ x64 runtime, then detailed linking errors. Do not download arbitrary DLLs into system directories.

### Linux missing libgomp.so.1/audio libraries?

Install OpenMP/sndfile/ffmpeg, check glibc. Wheels do not replace system libraries; Docker/native environments differ.

### Download requires --models-dir?

Current source makes `--models-dir` optional and shares service defaults. Older packages still require it; supply the actual unified model directory when using those packages.

### Download ready but service unconfigured/error?

Download only writes weights; activate afterward. Match service/download roots, ASR task, runtime dependencies. Inspect error/logs; 202 does not authorize recording yet.

### 401/400/409/502/504?

401 key; 400 model/fields/audio (including possible model mismatch); 409 not ready/switch blocked; 502 inference process/connection; 504 inference timeout. Established WS failures use task events, not always HTTP status.

### Results only after speaking, or slow?

Models differ in streaming/segmented previews; not every FunASR model is realtime in the same way. Compare fixed-audio total/first/stable latency, CPU/RAM/concurrency. Separate cold load/warm runs.

### Hotwords/punctuation/model changes have no effect?

No session hotwords; punctuation cannot activate as ASR. Inspect the actual running instance, not just configuration files. Portal model must exactly match /v1/models active.

Report OS/CPU/Python/model/deployment/state/sanitized logs. See [testing](testing.md) for real audio, accuracy, and package acceptance.
