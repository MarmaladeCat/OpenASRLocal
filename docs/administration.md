# Headless administration and runtime packages

**English** | [简体中文](administration.zh-CN.md)

OpenLocalASR runs as a background/server process. Its `/admin` page is served by the same HTTP
listener; `/settings` opens the same console. Neither a desktop nor Node.js is required on the server. Closing the browser leaves
recognition running. See [Windows SCM, systemd and Docker hosting](service-hosting.md) for unattended operation.

## Start and connect

The HTML contains a readable connecting shell, including a reload link if scripts fail.
Management opens only after health, authentication and required management data are ready.
On connection loss, the last task snapshot is marked non-live, drafts remain in the page and
backend operations are blocked. Read-only reconnection uses at most six failed attempts with
bounded exponential delays, then requires **Retry**; hidden pages suspend polling. Recovery
never resubmits a download, upload or import. If a submission's response was lost, check its
task results before deciding to submit again. Expired sessions return to login; standalone
downloads instead need their startup keyed URL. A browser that never received the HTML must
use its own network-error/reload page; no service worker caches management state.

Evaluation reference tables sort by clicking a column heading or pressing Enter/Space on it.
Click again to reverse direction. Metrics use numeric values, successful/tested sorts by the
success fraction, missing/non-finite values stay last in either direction and ties retain
source order. Sorting persists through refresh, language changes and reference-group selection;
it does not change the published measurements.

Set a writable `OPENLOCALASR_DATA`, then start the service. The default address is `127.0.0.1:10095`.
Until setup is complete, allow only the owner to access the service. Open `/admin`, enter
a management password (12–1024 characters) twice and choose **Create password and sign in**.
No password is assigned. Only one setup can succeed; other open setup pages return to sign-in.
Subsequent visits log in with that password. A 30-minute Bearer session stays only in page/server memory,
not browser storage. Logout invalidates it; restart invalidates all sessions. Change the password in
**Downstream management** to invalidate other management sessions. Only a salted scrypt password hash is persisted.
Configuration files contain no credentials; `OPENLOCALASR_API_KEY` no longer authenticates the server.
Management and recognition use separate Bearer credentials. HTML/assets, `/health` and setup/login
endpoints are public; setup uses a short-lived page challenge. Remote management uses an HTTPS reverse
proxy forwarding both HTTP and WS, or an SSH tunnel. The server never opens a local desktop window.

An empty installation starts unconfigured, without downloading a default model. Select a model,
prepare its paired environment, and choose **Deploy & activate**. Use the Qwen-ASR toolkit for
`qwen3_asr_06b` and native Transformers for `qwen3_asr_1_7b`;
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
# Private Python + Whisper inference dependencies.
python scripts/build.py --deployment local --arch amd64 --engine whisper
```

Supported engine extras: `none`, `funasr`, `whisper`, `sherpa`, `qwen`, or a comma-separated set.
The pinned sherpa package is CPU-only and cannot be included in a CUDA flavor. Linux builds run
in a Python 3.12.10 / Debian 12 container; bundled Python requires glibc 2.36 or newer. Python and
non-glibc dependency libraries are copied from the isolated build runtime; glibc and GPU drivers
belong to the host. Windows builds require the isolated Windows Python 3.12.10 environment;
the host still needs the matching Microsoft Visual C++ runtime. Each OS/architecture is separate.
Weights are separate from executable/runtime packages: use downloads or complete local copies.

Linux service delivery is DEB, Windows is MSI; both always include Python and register an
automatic service. No system Python or `install.py` step is needed. Installers manage upgrades
and retain service data on uninstall. The download-only utility remains a separate per-platform
ZIP. Release manifests identify engines and CPU/CUDA flavor. See [hosting](service-hosting.md).

NVIDIA deployment requires a compatible host driver, not a full CUDA development Toolkit when
using these prebuilt packages. PyTorch/torchaudio CUDA flavors use 2.9.1/cu128. Containers also
require host GPU device integration (NVIDIA Container Toolkit); images include user-space libraries.
Installing CUDA packages on a machine without a GPU is preparation only, not CUDA acceptance.

## Browser workflow

- **Service status:** inspect the active model, readiness/errors, sessions, queue and CPU/GPU inventory.
- **Available models:** search local files and downloadable models, then open a local deployment card.
  Expand **Model details** for runtime versions, supported languages, inference mode and benchmark results.
  Complete offline artifacts belong under `models/<catalog-id>`; downloading does not activate them.
- **Model deployment:** deploy named profiles and select the active one. Engine and supported precision,
  language and hotword options come from the model. Replica devices determine CPU/CUDA; there is no
  independent engine picker. `runtime: "auto"` prefers the model's checked CPU/CUDA binding.
  A damaged binding requires repair by re-import. With no binding, legacy paired environments,
  explicitly configured interpreters and engine-equipped packages are supported.
- **Paired environment:** install from the model card's **Advanced settings**. Online installation downloads
  dependencies; the offline checkbox restricts pip to the release wheelhouse. Only engines whose
  complete dependencies are present can install offline. The installed product must have
  `OPENLOCALASR_WHEELHOUSE` pointing to its release wheels; installed service hosts set it automatically.
  Source checkouts can install from their own project metadata. Installation requires Python 3.12.
- **Check environment:** verifies library imports and device availability, not model inference.
  CUDA environments may be installed with `device_available: false` and checked again on a GPU host.
  Managed environments are in `runtimes/<environment-name>/`; job progress and bounded pip output
  are shown. Failed installations created by the job are removed. Stop the service before manually
  removing or replacing a managed environment; do not move venvs between machines.
- **Deployment capacity:** choose the public name, artifact, replica devices, supported precision,
  threads, bounded queue, loading deadline, default language/hotwords and offline/download policy.
  One replica means one simultaneous inference session. **Deploy & activate** saves the profile and loads
  it on the selected hardware. **Save without switching** preserves the current default and, in single
  mode, leaves the other profile on standby. Shared mode loads all saved profiles. Use **New profile**
  to keep a second configuration for the same model; use a unique public name.
  Updating or removing drains active sessions first. Edit/save a failed deployment to retry.
- **Existing environments:** set an absolute `python` interpreter path in the local config instead
  of `runtime`. HTTP does not accept executable paths; editing a locally configured deployment
  preserves its interpreter while the model stays unchanged. An explicit incompatible runtime must be
  changed before saving. Leaving both blank in a local configuration uses the service interpreter
  (including engines bundled in its package). Explicit managed runtime names remain validated for compatibility.
- **Appearance:** Material, GitHub, Nord and Rosé Pine themes with light/dark/system modes.
  Language and appearance preferences stay in this browser; navigation and language changes retain form drafts.

### Imported environments and GPU selectors

Use **Automatic** for an imported model package. CPU prefers the CPU binding and may reuse that
model's CUDA build with GPUs hidden. GPU deployments require a CUDA build. To pin an older
compatible build or use an unbound dependency package, select its full fingerprinted name.

GPU indices refer to the devices visible inside the service/container, not the host's full list.
A container exposing just one physical GPU uses `cuda:0`; `cuda:1` is not a second alias for that card.
New compatible profiles select `cuda:0` if discovered. Select several GPU checkboxes to create
one full replica per card. **Advanced settings** accepts exact UUIDs and repeated, ordered selectors.
UUID bindings follow the GPU across index changes, including when two GPUs have the same name.
Adding a second GPU keeps the existing UUID; a new checkbox selection uses the current index.
Switching cards or refreshing does not rewrite saved bindings. The replicas do not split one model.
See [device placement and capacity](shared-service.md#devices-precision-and-capacity).

## Recognition keys and Portal

The copy buttons use the browser Clipboard API when available and a user-initiated copy fallback
on plain HTTP addresses. If browser policy blocks both, the displayed text is selected for manual
copying. Copying does not save keys to browser storage.

Open **Access & keys** and create a named key for Portal. Copy it immediately: the complete token is
returned only on creation, kept in page memory until dismissed, page navigation or logout, and never
stored by the browser. The server stores only its SHA-256 digest. Keys can be renamed, disabled,
re-enabled or permanently revoked. Credentials persist in `service.auth.sqlite3` beside `service.json`
(a custom config filename uses the corresponding `.auth.sqlite3` sibling); retain both on upgrades.
The credential database also stores the management-password hash. Legacy `.keys.json` digest records
are imported when the database has no recognition-key record, then the legacy file is removed.

Recognition keys allow `GET /v1/service`, `GET /v1/protocol`, HTTP recognition and the recognition WS
handshake. Management endpoints return 403. Disabling/revoking rejects new requests immediately;
already admitted recognition sessions may finish. Management sessions cannot perform recognition;
Portal connections use an independently revocable recognition key.

In Portal choose LocalASR realtime or file, enter the reachable service address and this key.
Portal discovers the active model; users select and configure models here in LocalASR.

## Evaluation results

Loading each replica includes a fixed three-second synthetic signal: one warmup followed by three
timed inferences. **Evaluation results** displays device, loading time, median inference time, RTF
(inference seconds / audio seconds), reciprocal speed factor and measurement time. Loading time is
separate; the probe includes internal connection/protocol overhead. During measurement the replica
is `evaluating` and public service status remains `loading`; failure prevents readiness. Measurements
belong to the current loaded replica and are repeated on reload/restart, not saved as a benchmark history.
Synthetic audio measures a short workload, not recognition accuracy or sustained throughput.

The same page displays the [FLEURS model comparison](fleurs-200/README.md). The local group uses
the latest published 200-recording evaluation and shows its test date, hardware and sample-manifest
SHA-256. Historical online profiles are a separate group with their own date; updating local results
does not imply an online rerun. These corpus scores are separate from the current deployment's
synthetic probe. Local HTTP RTF excludes loading; online RTF includes connection and paced upload,
so the two cannot be directly ranked. Local first-text/finalization times are single-recording paced
WebSocket observations, not corpus percentiles. Missing measurements appear as “—”, not zero.
Model settings show only an exact model-ID match; Qwen toolkit and Transformers adapters never share scores.

## Persistence and protocol

Desired deployments and default selection are atomically written to `service.json` under the
data directory, or the file selected by `--config` / `OPENLOCALASR_CONFIG`. This file must be writable
by the service. A disk-write error leaves running deployments untouched. Startup restores profiles and prepares the selected deployment (all deployments in shared mode); preparation failures remain visible rather than implying ready.
Avoid editing the file externally while the service is running. A single service owns a config.

`GET /v1/config` returns public desired state (excluding interpreter paths). `GET /v1/runtimes`
returns installed runtime metadata and current installation jobs. The legacy `POST /v1/runtimes` accepts
`{"engine":"qwen","device":"cpu","offline":false}`; poll for completion.
`POST /v1/runtimes/{name}/check` rechecks a managed environment. `GET /v1/protocol` identifies the
shared recognition paths/limits. Deployment APIs are documented in [API v1](API.md).
The browser uses `POST /v1/models/{catalog-id}/runtime` with `device` and `offline`; the server
derives the engine from the catalog and rejects unsupported backends or an engine override.

All engines share the same HTTP file and DashScope-style WS protocol. Portal uses deployment
capabilities before recognition, forwards supported session terms without weights, and reports
omissions for unsupported models. A request's explicit `hotwords: []` clears deployment defaults;
omitted options inherit that deployment's defaults. Each session receives a fresh options snapshot.

See [testing](testing.md) for browser, restart, package and real-engine acceptance. Build success,
library imports, device discovery and real CPU/CUDA recognition are distinct results.
