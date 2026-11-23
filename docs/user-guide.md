# OpenLocalASR user guide

**English** | [简体中文](user-guide.zh-CN.md)

OpenLocalASR **0.14.0** serves local ASR models over HTTP/WS and provides a browser management
console at `/admin`. It runs on headless servers; recording clients and desktop input remain
separate products. See [administration and packages](administration.md), [shared inference](shared-service.md)
and [API v1](API.md).

## Install and start

Choose the matching OS/CPU and engine flavor. Native ZIPs with `bundled` in their variant contain
private Python plus the selected engines; `wheels` variants require Python 3.12. Models are separate.
Check release `SHA256SUMS` before extracting. Linux baseline is Debian 12/glibc 2.36; Windows requires
the matching Visual C++ runtime. NVIDIA CUDA additionally requires a compatible host driver.

### Linux

For a bundled Linux package, set a writable data directory and your own random API key, then start:

```bash
export OPENLOCALASR_DATA="$HOME/.local/share/OpenASR/localasr"
export OPENLOCALASR_API_KEY='replace-with-your-private-random-key'
sh run.sh
```

### Windows

For bundled Windows, use PowerShell in the extraction directory:

```powershell
$env:OPENLOCALASR_DATA = "$env:LOCALAPPDATA\OpenASR\localasr"
$env:OPENLOCALASR_API_KEY = 'replace-with-your-private-random-key'
.\run.cmd
```

Retain and reuse the key in future service launches and Portal. An ordinary foreground launch stops
with Ctrl+C; use systemd or a service supervisor for unattended operation. A wheels-only package
first needs `python3.12 install.py` / `py -3.12 install.py`. Its installer verifies wheel hashes and
prepares a product-owned `.venv`. Source installation uses `scripts/setup.sh` and its own interpreter.

Without a data override, state is under `/var/lib/OpenASR/localasr` on Linux or
`%ProgramData%/OpenASR/localasr` on Windows. Prepare that directory's ownership before running as
an ordinary service user. State contains `service.json`, `models/`, `cache/`, and `runtimes/`.
`OPENLOCALASR_MODELS_DIR` relocates weights independently. No other product's database or runtime
is read. Do not share a writable configuration between multiple service instances.

## Configure in the browser

Open `http://127.0.0.1:10095/admin`, enter the service API key, then:

1. Use an engine already bundled in the service, install a managed environment, or configure a
   user-managed interpreter locally. Qwen uses its own Transformers environment.
2. Download a model or import a complete artifact under `models/<catalog-id>`.
3. Create a deployment: public model name, artifact, runtime, device(s), precision and capacity.
   Missing weights can download automatically unless offline mode is enabled.
4. Wait for `ready`, which requires loading and inference warmup. Inspect errors if preparation fails.
5. Set a default deployment if desired. Other ready deployments remain independently selectable.

Changes persist atomically and restore on restart. Updating/removing a deployment waits for active
sessions to drain. Closing the browser leaves service and inference running. An empty installation
starts unconfigured and downloads nothing. The UI supports English and Simplified Chinese.

`cpu` selects CPU; `cuda:0` or `cuda:GPU-...` selects a visible NVIDIA device. A comma-separated
list creates independent replicas, not a model split across cards. See [device mapping and limits](shared-service.md).
CPU availability does not mean a large model meets realtime latency. AMD/Intel GPU inference is not
implemented; whisper.cpp is a reference, not an engine dependency.

## Connect Portal

In Portal, add LocalASR realtime or complete-recording upstream. Enter the reachable service URL,
the same API key and a **ready deployment's public name**, not a weight path. Realtime uses
`ws://127.0.0.1:10095/api-ws/v1/inference`; file recognition uses
`http://127.0.0.1:10095/api/v1/services/aigc/multimodal-generation/generation`.
Remote services use TLS and appropriate hostnames. Container loopback refers to the container itself.

Portal queries `/v1/deployments` before recognition, so forward that authenticated HTTP route as well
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
the private key, persistent data/model volumes and ports, then start Compose. CPU/CUDA engine flavors
are separate; CUDA needs host device integration. Keep the config volume writable for web changes.

Before upgrading, stop the service and retain its data directory. Extract the new matching package;
recreate managed environments when Python/dependencies change. Never copy a venv between OSs or
machines. Optional data migration uses `python -m openlocalasr.entrypoints.data --source OLD_ROOT`
with a new destination, retains the source and does not replace existing data.

- Connection refused: check process, bind address, published port and network route.
- Unauthorized: use the LocalASR service key, not a Portal key/password.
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
