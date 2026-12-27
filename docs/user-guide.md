# OpenLocalASR user guide

**English** | [简体中文](user-guide.zh-CN.md)

OpenLocalASR **1.1.0** serves local ASR models over HTTP/WS and provides a browser management
console at `/admin`. It runs on headless servers; recording clients and desktop input remain
separate products. See [administration and packages](administration.md), [shared inference](shared-service.md)
and [API v1](API.md).

## Install and start

Choose the matching service installer: Linux amd64/arm64 DEB or Windows amd64 MSI.
Both include private Python; models and optional inference environments are separate.
Before installation, compare the package's SHA-256 with the matching `<filename>.sha256` on GitHub
or its entry in `SHA256SUMS` in the full release directory.
The Linux service baseline is Debian 12/glibc 2.36; Windows requires
the matching Visual C++ runtime. NVIDIA CUDA additionally requires a compatible host driver.
The [standalone downloader](offline-packages.md) supports Ubuntu 18.04/glibc 2.27+ independently.

### Linux

Install the matching architecture (use `arm64` instead of `amd64` on ARM64):

```bash
sudo apt install ./OpenLocalASR_1.1.0_linux_amd64.deb
systemctl status openlocalasr
```

### Windows

Open `OpenLocalASR_1.1.0_windows_amd64.msi`, or install from an elevated terminal:

```powershell
msiexec /i OpenLocalASR_1.1.0_windows_amd64.msi
```

Both installers register an automatic system service. Initialize your management password in
the browser; create a separate recognition key for Portal there. Install the new package to upgrade.
Uninstall through APT/Windows Apps; models, environments, credentials and logs remain.
See [service hosting](service-hosting.md) for configuration, restart and removal details.
The separate [downloader ZIP](offline-packages.md) is selected by preparation-machine OS/architecture.

Without a data override, state is under `/var/lib/OpenASR/localasr` on Linux or
`%ProgramData%/OpenASR/localasr` on Windows. Installers prepare directory ownership.
State contains `service.json`, `service.auth.sqlite3`, `models/`, `cache/`, and `runtimes/`.
`OPENLOCALASR_MODELS_DIR` relocates weights independently. No other product's database or runtime
is read. Do not share a writable configuration between multiple service instances.

## Desktop window and browser

Start the Windows SCM, Linux systemd or Docker service first. Find OpenLocalASR in Start or Applications. **设置页面-本地** (`openlocalasr --settings-local`) opens a window on loopback port 10295. **设置页面-远程** (`openlocalasr --settings-remote`) listens on `0.0.0.0:10195`. From source use `python -m openlocalasr`. Use `--port` for the service port on this host (including a Docker mapping), `--settings-port` for the temporary port and `--no-open` to print links.

Use the existing management password. After local password sign-in you can leave the field empty and click Sign in for 30 days. Changing the password revokes remembered sign-ins. Remote access always requires a password and the complete link including its fragment. Choose a reachable address on a trusted network or private tunnel; HTTP is unencrypted. **Exit settings** or closing the native window releases this temporary listener. Use the button in a browser. Recognition, downloads and the original management API continue running.

The local window uses WebView2 on Windows (source install: `pip install -e ".[desktop]"`) or WebKitGTK 4.1 on Linux (Debian: `python3-gi`, `gir1.2-webkit2-4.1`). If unavailable, the launcher tries the default browser. Set `OPENASR_UI=browser` to prefer it.

Open `http://127.0.0.1:10095/admin` (or `/settings`), set and confirm a management password on first launch
(12–1024 characters), or log in on subsequent visits. Configuration contains no keys; credentials are
hashed in the private SQLite database. Sessions last 30 minutes and are invalidated on logout/restart.
Then:

1. **Service status** shows readiness, active model and hardware (CPU or a discovered CUDA index),
   local available models and enabled downstream-key count; active recognition sessions are separate.
2. In **Available models**, **Available locally** means the service found the model files. Check each
    card's environment separately. **Available to download** lists selectable models without local files.
   Use **Browse downloads** and **Back to local models** to move between the groups without losing
   your search or selections. Cards summarize languages, file size and environment availability.
   Open **Model details** for the inference mode, runtime versions, language list and CER/WER/RTF.
   Opening details does not select a download. Details stay open during status refreshes.
   Task cards show their unique ID, actual stage, per-resource progress and terminal errors.
   Open a stage or **Task details** for the shared downloader's full inventory and progress view.
   Choose **Select for download** on one or more cards, review basic/network settings and confirm to download models and
   their environments as one FIFO task. The default target is CUDA, even on a download machine
   without a GPU. Choose CPU for CPU packages. Successful downloads import automatically. Offline users
   can upload the downloader's tar.bz2 or a ZIP from the same product version. Check the latest
   job in **Import results**: reaching 100% only means the browser sent the file. If the service
   rejects the upload because another import is running, wait for that job to finish and retry.
   **Network & storage settings** opens the same settings used by the downloader: PyPI, Hugging Face,
   PyTorch, direct/explicit/process proxy, shared work directory and package output directory.
   Saved non-sensitive defaults survive restart; proxy credentials are session-only. New tasks take
   their own snapshot; retry keeps the original snapshot. To use changed sources on a failed task,
   choose **New task with current defaults** in its details.
   Service downloads are fixed to the service host platform, checked by the API as well as the UI.
   The standalone downloader retains cross-platform preparation. Installation and activation remain
    separate operations. A container's proxy `localhost` refers to that container, not the browser.
    See [download sources](download-sources.md) for presets and backend RTT. New installations
    default to Direct. The logo returns to service status; version/protocol and backend RTT stay
    at the lower left.
3. In **Model deployment**, choose devices directly on each model's card. New CUDA-capable profiles
   start on `cuda:0` when visible; CPU-only models and hosts without visible GPUs start on CPU.
   Select more GPUs to serve concurrent sessions with one full replica per card, not model sharding.
   Each card keeps its own edits. **Advanced settings** contains the public name, precision, capacity,
   compatible environments, repeated devices, hotwords and additional named profiles.
   GPU choices distinguish index (`cuda:0`) and stable UUID (`cuda:GPU-…`) bindings. Editing preserves
   the saved form exactly; a UUID follows its discovered GPU when indices change. A missing device
   stays selected and blocks saving until it returns or you explicitly select another device.
4. Click **Deploy & activate** to save and load. The default single mode loads only the active profile;
   **Save without switching** keeps another profile on standby. In shared mode all saved profiles
   load and activation selects the default. Read the live replica badges separately from the device draft.
5. Wait for `ready`; each replica first completes one warmup and three timed synthetic-audio inferences.
   **Evaluation results** shows load time, median inference, RTF and historical FLEURS references separately.
   Synthetic speed is not speech accuracy; historical results do not measure this computer.
6. **Downstream management** creates, renames, disables, enables and revokes recognition keys.
   **Evaluation results** keeps unknown metrics unknown and separates current synthetic probes
   from dated corpus measurements.

By default you can save several named deployments but only the selected one loads, including after restart. Recognition requests never download or switch models. To keep several models resident on one port, start with `--serving-mode shared` (or `OPENLOCALASR_SERVING_MODE=shared`).

Changes persist atomically and restore on restart. Updating/removing a deployment waits for active
sessions to drain. Closing the browser leaves service and inference running. An empty installation
starts unconfigured and downloads nothing. The UI supports English and Simplified Chinese.
**Appearance** offers Material/GitHub/Nord/Rosé Pine themes and light/dark/system modes. These
browser-local preferences do not change model settings. See [administration](administration.md).

`cpu` selects CPU; `cuda:0` or `cuda:GPU-...` selects a visible NVIDIA device. A comma-separated
list creates independent replicas, not a model split across cards. See [device mapping and limits](shared-service.md).
CPU availability does not mean a large model meets realtime latency. AMD/Intel GPU inference is not
implemented; whisper.cpp is a reference, not an engine dependency.

## Connect Portal

In **Downstream management**, create and copy a recognition key for Portal. It is shown only once; you can
rename, disable, re-enable or permanently revoke each key. These keys cannot modify management settings.
In Portal, add LocalASR realtime or complete-recording upstream. Enter the reachable service URL
and this recognition key. Portal discovers the **active model** automatically. Realtime uses
`ws://127.0.0.1:10095/api-ws/v1/inference`; file recognition uses
`http://127.0.0.1:10095/api/v1/services/aigc/multimodal-generation/generation`.
Remote services use TLS and appropriate hostnames. Container loopback refers to the container itself.

Portal queries `/v1/service` before recognition, so forward that authenticated HTTP route as well
as recognition paths. It sends supported hotwords without weights and reports unsupported omissions.
Default language is configurable per deployment; Portal's page language does not select recognition
language. LocalASR does not return actual token billing; use audio-duration quotas.

All models share the protocol, with capabilities distinguishing native streaming from offline
segment previews. Final text never changes. File requests accept 16 kHz mono PCM16 WAV, at most
60 seconds and 4 MB JSON. Long-file asynchronous jobs, diarization and word timestamps are not provided.

## Containers, upgrades and troubleshooting

These real health-response captures illustrate unconfigured API liveness, not the administration
page or current package acceptance. Their capture versions are recorded in [testing](testing.md).

![Linux health response](images/linux-health.png)
![Windows health response](images/windows-health.png)

Docker packages contain `image.tar` and authored Compose instructions. Load the image, configure
persistent data/model volumes and ports, then start Compose and initialize the password in the browser. CPU/CUDA engine flavors
are separate; CUDA needs host device integration. Keep the config volume writable for web changes.

Before upgrading, stop the service and retain its data directory. Extract the new matching package;
recreate managed environments when Python/dependencies change. Never copy a venv between OSs or
machines. Optional data migration uses `python -m openlocalasr.entrypoints.data --source OLD_ROOT`
with a new destination, retains the source and does not replace existing data.

- Connection refused: check process, bind address, published port and network route.
- Unauthorized: use a LocalASR recognition key for Portal and your browser-initialized management password for this
  console. Check whether the recognition key has been disabled/revoked; Portal-issued client keys do not apply here.
- Runtime install failure: inspect job output, network/wheelhouse completeness, disk and Python 3.12.
- Deployment error: inspect missing weights, selected environment, device, precision and service stderr.
- Slow recognition: compare fixed audio with appropriate CPU threads, model size and replica count;
  measure real accuracy and latency before increasing concurrency.
- Empty/ignored hotwords: inspect model capabilities and submitted parameters; prompt support is not
  a guarantee of improved recall. Explicit empty arrays override deployment defaults.

`GET /health` is public liveness/default-state information. Device discovery, installed weights,
library imports and successful real recognition are different checks. [Testing](testing.md) records
platform-specific acceptance; no GPU execution is inferred from CPU success. Frameworks and weights
retain their own [licenses](../third_party/README.md).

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
| `qwen3_asr_06b` | Segmented | Qwen-ASR toolkit, context keywords and language selection |
| `vibevoice_asr` | Segmented | VibeVoice-ASR transcript only; HTTP retains its 60-second cap, with no speaker track |

Use the [downloader](offline-packages.md) for Qwen3-ASR 0.6B. Keep existing Transformers
profiles and packages under their original `qwen3_asr_0_6b` ID. Their files are not interchangeable.
The other six installers reuse pinned Hub cache entries first and otherwise download directly from `https://hf-mirror.com` without system proxies. Only verified inference assets are installed; runtime is offline. The four WeNet U2 models also use native streaming. SenseVoice, Paraformer, Parakeet TDT v3, Whisper turbo and Qwen3-ASR 1.7B use segmented decoding here.

For the Linux x86-64 catalog use `bash scripts/setup.sh --cuda` (omit `--cuda` for CPU); build the four native WeNet runtimes with `bash scripts/build-wenet.sh`. CLI device policies are `cpu`, `single`, `all` or a comma-separated list of visible indices/UUIDs. Each selected GPU holds one replica for a different concurrent request. `/settings` selects an installed ASR; `/admin` also configures its deployment and queue. The Qwen `06b`/`17b` IDs use the separate qwen-asr engine and weights; the `_0_6b`/`_1_7b` IDs use the catalog Transformers environment. Zipformer works with its four core files; decoder hotwords additionally require the pinned `bpe.vocab`.

## Themes

The gallery offers LocalASR Blue, GitHub, Nord, Rosé Pine, Evergreen, Rice Paper, Tidal Ink, Bamboo and Wisteria. LocalASR Blue matches the default console colors. Install the same `.json.openasr_theme` file separately in the standalone downloader, Input and Portal to use both palettes there.

Open Themes from Administration → Appearance or the downloader toolbar. Preview a palette and close to cancel, or Install to apply. Install from file accepts website downloads and custom OpenASR v1 JSON files (16 KiB each, up to 32 themes). Rename conflicting palettes first. Use switches themes, Remove uninstalls, and Restore built-in colors keeps installed palettes. Light/dark mode is independent. Each browser or system WebView stores themes per origin; reinstall after changing ports or clearing site data.
