# Headless administration and runtime packages

**English** | [简体中文](administration.zh-CN.md)

OpenLocalASR runs as a background/server process. Its `/admin` page is served by the same HTTP
listener; neither a desktop nor Node.js is required on the server. Closing the browser leaves
recognition running. See [Windows SCM, systemd and Docker hosting](service-hosting.md) for unattended operation.

## Start and connect

Set a private `OPENLOCALASR_API_KEY` and a writable `OPENLOCALASR_DATA`, then start the service.
The default address is `127.0.0.1:10095`. Open `/admin` and enter the key. The page keeps it only
in memory, not local/session storage. All management and recognition requests require Bearer
authentication; the HTML/assets and `/health` are public. Remote management uses an HTTPS reverse
proxy forwarding both HTTP and WS, or an SSH tunnel. The server never opens a local desktop window.

An empty installation starts unconfigured, without downloading a default model. Prepare an engine,
select a model artifact, and create a deployment. Qwen3-ASR uses its own Transformers adapter;
whisper.cpp is a design reference, not a dependency. AMD/Intel GPU execution is not enabled by
the current CPU/CUDA package selectors.

## Package choices

Native variants are built by this product's public entry point:

```bash
# Private Python + lightweight control service; install selected engines later.
python scripts/build.py --deployment local --arch amd64 --engine none --bundle-python
# Private Python + Qwen CPU inference dependencies and offline wheels.
python scripts/build.py --deployment local --arch amd64 --engine qwen --bundle-python
# CUDA user-space inference dependencies; host driver remains external.
python scripts/build.py --deployment local --arch amd64 --engine qwen --torch-index cu128 --bundle-python
# Wheels-only, using an operator-provided Python 3.12.
python scripts/build.py --deployment local --arch amd64 --engine whisper
```

Supported engine extras: `none`, `funasr`, `whisper`, `sherpa`, `qwen`, or a comma-separated set.
The pinned sherpa package is CPU-only and cannot be included in a CUDA flavor. Linux builds run
in a Python 3.12.10 / Debian 12 container; bundled Python requires glibc 2.36 or newer. Python and
non-glibc dependency libraries are copied from the isolated build runtime; glibc and GPU drivers
belong to the host. Windows builds require the isolated Windows Python 3.12.10 environment;
the host still needs the matching Microsoft Visual C++ runtime. Each OS/architecture is separate.
Weights are separate from executable/runtime packages: use downloads or complete local copies.

In a bundled Linux ZIP extraction, use `sh run.sh`; Windows uses `run.cmd`. No system Python or
`install.py` step is needed for bundled variants. Set the data directory to a writable location
before launch. Wheels-only variants use `python3.12 install.py` (Windows: `py -3.12 install.py`),
then the same launchers. Release manifests identify the selected engines, CUDA/CPU flavor and
whether Python is bundled. Retain data/configuration when extracting a new release.

NVIDIA deployment requires a compatible host driver, not a full CUDA development Toolkit when
using these prebuilt packages. PyTorch/torchaudio CUDA flavors use 2.9.1/cu128. Containers also
require host GPU device integration (NVIDIA Container Toolkit); images include user-space libraries.
Installing CUDA packages on a machine without a GPU is preparation only, not CUDA acceptance.

## Browser workflow

- **Inference environments:** select an engine/backend and install. Online installation downloads
  dependencies; the offline checkbox restricts pip to the release wheelhouse. Only engines whose
  complete dependencies are present can install offline. The installed product must have
  `OPENLOCALASR_WHEELHOUSE` pointing to its release wheels; ZIP launchers set it automatically.
  Source checkouts can install from their own project metadata. Installation requires Python 3.12.
- **Check environment:** verifies library imports and device availability, not model inference.
  CUDA environments may be installed with `device_available: false` and checked again on a GPU host.
  Managed environments are in `runtimes/<engine>-<backend>/`; job progress and bounded pip output
  are shown. Failed installations created by the job are removed. Stop the service before manually
  removing or replacing a managed environment; do not move venvs between machines.
- **Model catalog:** download with progress, or put complete artifacts under `models/<catalog-id>`.
  Missing/incomplete artifacts are reported. Downloaded weights are not yet a ready deployment.
- **Deployments:** choose the public name, artifact, environment, replica devices, precision,
  threads, bounded queue, loading deadline, default language/hotwords and offline/download policy.
  One replica means one simultaneous inference session. Saving the first deployment starts it; other profiles remain on standby in single mode.
  Updating or removing drains active sessions first. Edit/save a failed deployment to retry.
- **Existing environments:** set an absolute `python` interpreter path in the local config instead
  of `runtime`. HTTP does not accept executable paths; editing a locally configured deployment
  preserves its interpreter unless a managed runtime is selected. Leaving both blank uses the
  service interpreter (including engines bundled in its package).

## Persistence and protocol

Desired deployments and default selection are atomically written to `service.json` under the
data directory, or the file selected by `--config` / `OPENLOCALASR_CONFIG`. This file must be writable
by the service. A disk-write error leaves running deployments untouched. Startup restores profiles and prepares the selected deployment (all deployments in shared mode); preparation failures remain visible rather than implying ready.
Avoid editing the file externally while the service is running. A single service owns a config.

`GET /v1/config` returns public desired state (excluding interpreter paths). `GET /v1/runtimes`
returns installed runtime metadata and current installation jobs. `POST /v1/runtimes` accepts
`{"engine":"qwen","device":"cpu","offline":false}`; poll for completion.
`POST /v1/runtimes/{name}/check` rechecks a managed environment. `GET /v1/protocol` identifies the
shared recognition paths/limits. Deployment APIs are documented in [API v1](API.md).

All engines share the same HTTP file and DashScope-style WS protocol. Portal uses deployment
capabilities before recognition, forwards supported session terms without weights, and reports
omissions for unsupported models. A request's explicit `hotwords: []` clears deployment defaults;
omitted options inherit that deployment's defaults. Each session receives a fresh options snapshot.

See [testing](testing.md) for browser, restart, package and real-engine acceptance. Build success,
library imports, device discovery and real CPU/CUDA recognition are distinct results.
