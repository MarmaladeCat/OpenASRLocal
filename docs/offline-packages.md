# Offline models, downloader and dependency environments

**English** | [简体中文](offline-packages.zh-CN.md)

Standalone launchers preserve explicitly configured `SSL_CERT_FILE` / `SSL_CERT_DIR` and the
host's trusted roots. On a minimal host with no trusted roots, they use the Mozilla CA bundle
already included with private pip. HTTPS certificate verification remains enabled.

OpenLocalASR 1.1.0 separates the private Python service runtime, model files and independently
installed inference environments. The Linux DEB and Windows MSI include private Python.
The service includes the complete downloader workflow. Use the standalone ZIP when preparing
resources on another machine, matching the online preparation machine's OS/architecture.
Match the downloader version to the receiving service. The importer checks the product version
in the manifest for both tar.bz2 and ZIP files. After an upgrade, re-export older packages with
the matching downloader.
The installed CLI is `openlocalasr-downloader`; source users run `python scripts/downloader.py`.

## Downloader WebUI (Windows / Linux)

The target platform's missing-value explanation is attached to the field, with a red marker,
`aria-invalid`, and keyboard focus when advancing without a target. The draft's cart and
confirmation inventory scroll independently; narrow screens and enlarged page zoom stack the
layout. Action errors appear beside their operation or task, without a header-wide notice strip.
Successful submission is represented by the actual new task in the task list.

Closing a tab or the whole browser leaves background work running. **Quit downloader** is
different: after confirmation it closes admission, stops owned workers in order, persists
interrupted tasks and closes the listener/process. Valid caches remain available after restart;
interrupted tasks require explicit same-ID retry. The embedded return button never quits LocalASR.

In **Offline packages**, upload a package or enter its complete **backend file path**.
Only administrators can import by path. The path is on the server, or inside its container's
mounted filesystem, not on the browser machine. Select a process-readable regular `.zip` or
`.tar.bz2`; symbolic links/reparse points, directories and special files are rejected. The server
copies a stable open file into a private, size-bounded snapshot before applying the same manifest,
checksum, safe extraction and transactional publication checks as an upload. A changing source
is rejected. The source file is retained; the snapshot is removed after import. No file content
is returned by this endpoint. Allow disk space for the snapshot plus validated staging.

After export, both the task list and details show the final path on the downloader host.
Use **Copy file path** for backend import, or **Copy directory** to find the archive for transfer.
The task workspace and a browser's downloaded copy are separate. Reopening a completed task
uses its original destination, even if defaults changed. Missing files cannot be copied from the task.

For online preparation inside LocalASR, sign into `/admin` and select cards in
**Available models → Available to download**, then review the editable basic/network settings and confirm. That submission queues the models with their complete environments and
automatically imports the successful export. **Downloads** provides the full shared task list,
settings and wizard, with the target fixed to this service host. New embedded tasks automatically
import after packaging; a separate fifth stage shows actual import state/results, not export readiness.
Legacy completed exports still offer **Import into this service**, without download/re-upload.
For complete packages, import includes offline installation and checks. In **Model deployment**
leave the environment on **Automatic**. A weights-only task installs no dependencies.

The embedded and standalone interfaces share the queue, resolver, transfer verification and assets.
Embedded APIs use management authentication; recognition keys cannot download or import.
Closing the page does not cancel tasks. The return button opens environment installation and never
stops recognition. Downloads default to `<service-data>/downloads/`; saved directory changes persist.
Packaged services supply their product wheel through `OPENLOCALASR_WHEELHOUSE`.

The task's Details stage shows its source snapshot (origins only, no URL secrets). Verification,
per-model/environment transfer and package/import stages are individually selectable. Import progress
is indeterminate until actual publication completes; transfer byte counters are not import percentages.
Terminal errors retain their stage and cause. Retry preserves original settings; a replacement task
uses current defaults. **Default settings** separates shared work/cache storage from package output;
changing work storage is blocked during active jobs. Light/dark and language follow the parent console
when embedded. Browser page zoom uses responsive layout and content scrolling; wide file tables
have their own horizontal scroll region.

The logo returns home by pointer or keyboard. New-task steps appear above the main content,
separate from the task-list home; narrow screens wrap them. Defaults stay at the lower left,
with backend RTT above. The service keeps its version/protocol information at the lower left.
See [sources and latency](download-sources.md) for presets, probe boundaries and WeNet integrity.

Online downloads require outbound DNS/HTTPS. Docker `--network none` prevents them regardless of
browser reachability. A model's offline-loading setting concerns inference weights, not explicit
administrator downloads.

Extract `OpenLocalASR-Downloader-only_1.1.0_<os>_<arch>.zip` on an online machine.
Choose `windows_amd64`, `linux_amd64` or `linux_arm64`. Each ZIP has one runtime and one launcher:
`downloader.cmd` (Windows) or `downloader.sh` (Linux), one bilingual
`README.txt`, and `app/` with private Python, dependencies and licenses. Keep the whole directory.
No system Python or running LocalASR service is needed. Double-click the Windows launcher or
run `sh downloader.sh` on Linux. With no arguments the launcher opens a system WebView with browser fallback. Jobs/cache default to `LocalASREnv-0.15.0/`
beside the launchers. Download settings can save a different absolute target directory.
`app/python/` contains only the selected platform's Python and dependencies.
Run it in the foreground as needed, not through systemd/SCM or an automatic-restart service.

The Linux downloader ZIP supports **Ubuntu 18.04 / glibc 2.27 or newer** with its own Python 3.12.
No Python or Docker installation is required. Extract upgrades into a new directory; retain the old
`LocalASREnv-0.15.0/` data directory and select it in download settings to reuse tasks and caches.
This host baseline applies to downloading, not to running the exported inference environments.

For an optional container-based downloader, load the control-only Docker image, copy
`scripts/downloader-container.sh` into a writable directory, and run `sh downloader-container.sh`.
It prints the keyed URL, publishes a loopback-only port, and removes its container on exit.
Data stays in `LocalASREnv-0.15.0/` beside the script. `OPENLOCALASR_DOWNLOAD_PORT`,
`OPENLOCALASR_DOWNLOAD_DIRECTORY` and `OPENLOCALASR_DOWNLOADER_IMAGE` override defaults;
select an image matching the host architecture. In the browser, retain `/downloads` as the target:
it is the mounted data directory that survives container removal. No service is registered.

The three builds share application source and pages. Extract the whole ZIP.
If a model source rate-limits a request (HTTP 429/503), the active task waits and retries
automatically within a bounded budget. Its completed files remain in staging during that wait.
If retries are exhausted, wait before resubmitting or select a different source.
The launcher's architecture selects only its own Python. In **Connection & settings**, explicitly
select and save the destination OpenLocalASR platform: Windows amd64, Linux amd64 or Linux arm64.
Linux targets require glibc 2.36 or newer; this is the project's Debian 12 native build baseline,
also declared by the DEB installer, not an intrinsic requirement of downloading or Python.
All targets use CPython 3.12. Dependency tags, markers,
native components and export manifests follow this target, even on a different downloader host.
Source-only native dependencies still require a matching prebuilt target wheel; host binaries
are never relabelled for another platform.
For cross-platform WeNet preparation, copy the target downloader's
`app/wheels/openlocalasr_wenet_native-*.whl` into the current downloader's `app/wheels/`
before verification. Only the package's own native target is bundled by default.
To select a directory, listening address or port, start from a terminal:

```bash
# Linux
sh downloader.sh --host 127.0.0.1 --port 10096 --work-dir ./runtime/downloader
# All IPv4 interfaces / LAN access
sh downloader.sh --host 0.0.0.0 --port 10096
```

```bat
rem Windows
downloader.cmd --host 127.0.0.1 --port 10096 --work-dir .\runtime\downloader
downloader.cmd --host 0.0.0.0 --port 10096
```

No subcommand starts the WebUI. `--help` and `web --help` list `--host`, `--port` and other options;
both address and port are launch-time settings. With custom arguments, add `--desktop` for a window or `--open-browser` for a browser. Closing the window leaves the queue running; use **Quit downloader** to stop it. Source users run `python scripts/downloader.py` with Python 3.12 and
`--product-wheel <matching-release-wheel>` to prepare environments.

The default listener is **127.0.0.1:10096**. `--host` accepts an interface IP/hostname; use
`0.0.0.0` or `::` to listen on all interfaces, and `--port 0` for an available port. The terminal
prints a new random `/?key=...` URL on every start. For a remote browser, replace only the hostname
with the reachable host. The valid URL establishes an HttpOnly, SameSite=Strict browser session
and redirects to a clean address. Pages, assets, APIs and exports all require authentication;
plain or incorrect-key URLs do not authorize a new browser. An already authenticated browser
can reopen the clean URL until the downloader stops. The key is not persisted and becomes invalid
on restart. API clients can use `Authorization: Bearer <startup-key>`.

Filter models by **Native realtime**, **Non-realtime · segmented**, punctuation or supported language.
WebSocket preview alone does not make a model realtime. Compact cards show model name, realtime
support, inference engine, main languages, total model-file size and exact-adapter FLEURS metrics.
Unknown observations stay unknown. Click a card (or press Space/Enter) to toggle selection;
selected cards are green and unselected cards grey.
For Qwen3-ASR 0.6B both downloaders offer `qwen3_asr_06b` (`Qwen/Qwen3-ASR-0.6B`,
Qwen-ASR toolkit, context keywords and language selection). The previous `qwen3_asr_0_6b`
uses `Qwen/Qwen3-ASR-0.6B-hf` with native Transformers. Its checkpoint, processor and
environment are different. Keep the original ID and folder for existing profiles, archives,
cached files and retries. They remain usable without conversion or an automatic second download.
Do not rename the files or select both formats in one new task.
Qwen3-ASR 1.7B offers one download choice: the Transformers adapter (`qwen3_asr_1_7b`),
with its own environment even when downloading Voxtral too. Existing toolkit-based deployments/imports remain supported.
Adapter variants have separate cards; exact model IDs, measurements and dependencies remain distinct.

The home page is the task list. **New task** opens three steps: basic target/network/export settings,
model multiselection, then confirmation of all selected models. Confirming returns to the list.
The lower-left **Default settings** prefill future tasks; the latency above it measures an authenticated
backend round-trip. Language and light/dark controls are in the upper-right.

New standalone and embedded tasks target **CUDA** by default. No GPU is required on the
download machine. Choose **CPU** for CPU packages; a saved CPU PyTorch source also starts
new tasks on CPU. CPU-only models always use CPU, even in a mixed selection. Check the effective
device for each model and whether to include environments before confirming. The download
target does not select a deployment device or establish GPU readiness.
Task details start with the full unique ID and four clickable stages: **Details**, **Verify inventory**,
**Download resources**, **Complete export**. Completed stages turn green; opening a task follows its
current execution stage. Verification results automatically continue after success, even when
you leave the page. Failure stops that task before transfer. Verification resolves versions and file sizes using package-index/core metadata
and bounded wheel ZIP ranges. It does not download complete large binary dependencies. Small source-only
dependencies may need an individual online build; the row reports that stage. An index lacking metadata
and range support is reported explicitly rather than silently downloading a large wheel.
For cross-target preparation, `crcmod==1.7` uses its upstream pure-Python implementation:
the downloader checks the pinned source SHA-256 and packages a portable wheel without a compiler.
This also handles Windows downloads for Linux; an old host-native build cache is not reused.
CRC computation is slower than the optional C accelerator. Other native-only source dependencies
still require wheels matching the destination; host binaries are never relabeled.
Model and dependency rows show names, revisions/versions, GB sizes and verification states.
Cards show only the complete model size, with a dedicated Realtime/segmented badge; the cart also uses cards.
All displayed sizes use decimal GB (1 GB = 1,000,000,000 bytes). Shared dependencies count once.
Expanded environment estimates, when available from a complete local cache, exclude base Python,
bytecode and temporary space. WeNet archive sizes describe
the compressed upstream archive; cached models describe their actual local files.

In **Download settings**, select official PyPI, Tsinghua or a custom index, configure the Hugging Face
endpoint and PyTorch source. Choose **Direct** to disable all inherited HTTP/HTTPS/ALL proxy
variables, **Explicit HTTP(S) proxy**, or **Use process proxy environment**.
PyPI/HF URLs are editable only for Custom.
PyTorch offers automatic, CPU, cu124, cu128 and custom sources. cu124 selects the Torch/Torchaudio
2.6.0 pair; automatic CPU/cu128 use 2.9.1. Each model's transitive constraints and platform wheels
must still resolve; selecting a source does not guarantee model or GPU compatibility.
Optional JSON customizes recipes by engine, for example `{"whisper":{"constraints":["numpy==2.2.6"]}}`.
Wizard edits belong to that new task. **Save defaults** stores them for future tasks;
restoring saved values discards the draft.
Non-sensitive settings survive restart. Proxy values apply only to the current downloader session;
an explicit proxy resets to Direct after restart and must be entered again.
Running jobs retain their original settings. Each task has its own absolute export directory;
internal task/model/cache directories cannot be used as export destinations.
Export publication is atomic and does not overwrite an existing user file. A destination must
support hardlinks or atomic no-replace rename; otherwise choose another directory after the explicit
filesystem error. Interrupted publication reuses a complete archive only after checking its saved
receipt and hash. Individually verified wheels survive failures of later files in the same environment.
Verification shows actual artifact origins (including local cache/files and Torch/PyPI hosts) and
the configured HF endpoint; credentials and URL queries are not displayed.

The launch-time work directory contains models, shared wheels, metadata, frontend and tool caches,
task-private temporary files and job records. Changing the wizard's export directory does not relocate
these caches or hide earlier tasks. Browser refresh never saves a draft.

After verification, the same worker transfers the approved wheel files, verifies hashes, checks resolution
without network access and exports the collection. Metadata and complete caches are reused.
Each new task verifies its saved selection and source snapshot. Editing another selection or settings
does not cancel or change submitted tasks. A changed prepared model/dependency
cache is rejected rather than silently exporting different content. Identical dependencies share
wheel bytes only; CPU-only models remain CPU. Preparation progress describes real
inventory/dependency stages; no percentage is invented during dependency resolution. Shared wheel and
pip caches avoid repeated transfers. Metadata resolution can still contact the configured index.

Submission returns to the task list, with counts and state filters. Each task has a separate
`<work-dir>/tasks/<task-id>/` cache directory. Click its heading to see retained verification results, model and
environment dependency progress, target, directory, errors and checksum. Verification success does
not mark a component as downloaded. Byte progress is labelled for the current operation; unknown totals
remain indeterminate. **New task** starts a new selection while existing tasks continue in FIFO order.
**Pause/Resume** share one control. **Stop** terminates the owned process tree and retains caches without
automatically continuing. **Retry** reuses verified complete files and wheels; an incomplete individual
file is fetched again. **Delete task & private cache** removes only that task's record/cache,
retaining shared models, shared wheels and exported user artifacts.

Model transfers stage under `tasks/<task-id>/.openlocalasr-download-*` on the same volume
as `models/`, and publish only complete verified models. These are temporary files, not another
model installation. Pause/stop waits for the worker tree to exit before returning. Restart persists
interrupted jobs as stopped, retaining resumable staging. A worker lock protects a still-running transfer.
Completed exports and shared caches are retained. Progress is checkpointed at phase changes
and at most once every two seconds between changes.

Older releases may leave `models/.opennotes-download-*` after a forced exit; this is a legacy
temporary-directory name. Such directories have no reliable task ownership and are not deleted
automatically. After stopping the originating download, verify the completed model/export before
removing the redundant partial directory. Legacy unowned partial files are not reused automatically.
New model receipts use `openlocalasr-model.json`; existing `opennotes-model.json` receipts
and completed bundles remain usable.

Approved model file requests identify themselves as `OpenLocalASR/<version>`, including redirects
through the configured mirror. HTTP failures show the status code and model-relative filename
without exposing signed URLs. Inventory resolution alone does not establish file accessibility;
transfers still verify each approved size and checksum.

The task automatically exports `<task-id>.tar.bz2` to its chosen directory. Only successful export
marks completion; export failure can retry without downloading valid resources again. The page shows
the artifact and SHA-256. **New task** in the sidebar opens or resumes the current draft without
resetting its selection or step. The three horizontal steps are connected by arrows; version,
backend RTT and defaults are grouped in the sidebar (in normal page flow on narrow screens).

**Enable notification sound / Disable notification sound** toggles sound for the current page
session, including the service's embedded downloads. Enabled remains the initial preference;
it is not saved to disk or local storage. A user click/keypress attempts audio unlock; browser
policies and muted tabs may still suppress sound. Toggling does not play a preview or add a notice.
Success plays an ascending 1.7-second cue after export (and service-local import); failure plays
three low pulses over 2 seconds. Pause/stop and an explicit successful delete use a 1.3-second
attention cue; entering running (including resume/retry) uses a lighter 1-second cue.
Each cue fades in/out. Progress, intermediate stages and automatic transport retries are silent.
Initial old tasks are silent; multiple changes in one refresh prioritize failure, success,
attention, then start. Disabling stops all scheduled notes immediately. Hidden views and blocked
audio never accumulate a playback queue; returning or enabling does not replay missed events.

**Quit downloader** shuts down the server and stops unfinished jobs and their child processes.
Ctrl+C does the same. Closing a browser tab alone leaves transfers running; reopen the keyed URL.
Completed exports remain in the chosen export directory, and records in `<work-dir>/jobs`; interrupted
jobs become stopped after restart. Only one downloader can own a work directory. Network/proxy
credentials are not stored in job records or transfer packages.

Dependencies are prepared for the saved destination platform, independently of the downloader host.
Model-only collections are portable.
For a complete package on a compatible CPython 3.12 host, the standalone downloader must install
and check each model in its own `<work-dir>/runtimes/` prefix before reporting success. A failed
install or check fails the task. Embedded auto-import performs these checks in the service before
the task completes. A different OS, architecture or incompatible Python or libc defers standalone
installation to import on the target (`target_install_required`). For example, Linux x86_64 with
glibc 2.31 can export for the standard Linux x86_64 target (glibc ≥ 2.36), but cannot prepare
a local runtime for that target. The archive is ready for transfer, not for local inference.
In both cases transfer the archive only: it carries a portable, locked wheel set, not absolute
paths, scripts from a venv or a dependency on the download machine. Use a matching updated service.

## Find models already on disk

In Settings → Model selection, read the **server's model directory**. Put a complete model
under `<models-directory>/<catalog-model-id>/`, such as `whisper_small`, and click **Refresh local
models**. This re-reads disk; there is no restart or Internet request. Set `OPENLOCALASR_MODELS_DIR`
locally before starting the service to change the root. A remote browser's filesystem is different
from the server's; use ZIP upload to transfer files.

Required filenames and, for pinned assets, sizes determine availability. Empty weights and Git LFS
pointers are rejected. Discovery is not a complete hash audit or inference test. Supported custom
FunASR IDs must first be registered in the server's local `catalog.json`; an import never rewrites
that file. Unknown directories are not guessed to be models.

Available models support batched downloads. The product downloader checks upstream file hashes.
ModelScope manifests, archive extraction and multi-resource models use the product downloader.
`git clone` alone is not offered as a complete recipe: Git LFS objects and the selected revision
must also be materialized. If preparing with Git manually, remove `.git` and put actual weights
in the model directory before refresh/export.

## Prepare on an online machine

Download one model:

```bash
python scripts/downloader.py model whisper_small --models-dir ./runtime/downloaded-models
```

Export existing model files without network access:

```bash
python scripts/downloader.py bundle \
  --model whisper_small --models-dir ./runtime/downloaded-models --local-only \
  --work-dir ./.cache/offline-work --output ./runtime/whisper-model.zip
```

Omit `--local-only` to download missing weights first. Repeat `--model` to include more models;
the named directories can also contain complete files downloaded manually.

### Customize an environment

For `bundle --recipe`, choose `--target windows-amd64`, `--target linux-amd64` or `--target linux-arm64`. For example, the command below prepares a Windows package even on Linux. Use Python 3.12 and a matching product wheel. The downloader resolves and checks the target wheels, leaving installation to the destination when the host is incompatible. Without `--target`, the CLI uses the preparation machine's OS, architecture and Python; its Linux glibc must be no newer than the destination's. Omit `--target` for weights alone. Embedded service downloads always target the service host.

Example recipe (also in [examples](../examples/offline-whisper-cpu.json)):

```json
{
  "engine": "whisper",
  "device": "cpu",
  "requirements": [],
  "constraints": ["numpy==2.2.6"]
}
```

Supported recipes are `funasr`, `whisper`, `sherpa`, `qwen`, `transformers`, `funasr-nano`,
`firered`, `wenet-python` and `wenet-native`; devices are `cpu` and `cuda`
(`sherpa` and `wenet-native` are CPU-only). `requirements` adds registry packages, optionally with extras/version
specifiers; `constraints` restricts dependency versions. These fields accept package specifiers,
not shell commands, URLs, local paths or pip switches. Built-in engine pins still apply; incompatible
custom constraints fail resolution rather than silently replacing the engine.

FireRed and WeNet Python include fixed-revision frontend wheels. Prepare these with the downloader,
then import and install in Settings; direct engine installation directs you to this complete path.
WeNet native uses a platform-tagged prebuilt wheel containing the executable, shared libraries,
license notices and source provenance. Windows uses the native MSVC/LibTorch executable;
Linux uses the matching ELF runtime. The downloader finds the fixed-revision payload in its
release wheelhouse or target `frontend-cache/`. Neither verification nor offline import needs
Docker or a compiler. A missing matching payload is an incomplete release, not a reason to
silently substitute another model or segmented recognition. The catalog reports which targets
are enabled; enable a new target only after its installation and inference checks pass.

Use the matching **OpenLocalASR wheel from the release's `wheels/` directory**:

```bash
python scripts/downloader.py bundle \
  --model whisper_small --models-dir ./runtime/downloaded-models \
  --recipe examples/offline-whisper-cpu.json --target windows-amd64 \
  --product-wheel ./wheels/openlocalasr-1.1.0-py3-none-any.whl \
  --work-dir ./.cache/offline-work --output ./runtime/whisper-with-dependencies.zip \
  --tsinghua
```

For native releases substitute `sh downloader.sh` or `downloader.cmd` for
`python scripts/downloader.py`, and place your recipe next to the package. Omit `--model` for a
dependencies-only package. The CLI `bundle` command with models and a matching recipe and the WebUI
write schema v3 for complete packages. Single-resource CLI bundles use v1; WebUI weights-only bundles use v2. Weight-only ZIPs are
platform-independent.

The downloader resolves dependencies, builds wheels for source-only packages on the online machine,
and checks that the resulting wheelhouse resolves offline. Build tools may be required on that
machine. Only wheels travel to the service, never a copied venv or user site-packages. The private
Python and baseline OS libraries come from the native release; CUDA still needs a compatible host
driver. Arbitrary system libraries, drivers and native toolchains are not installed by ZIP import.

### Mirrors and proxies

- `--tsinghua`: Tsinghua **PyPI** mirror. It does not mirror model weights or PyTorch automatically.
- `--index-url https://.../simple`: custom Python package index.
- `--torch-index https://download.pytorch.org/whl/cu128`: explicit PyTorch source; default is
  `cpu` / `cu128` according to the recipe. Torch and Torchaudio retain the product's pinned versions.
- `--hf-endpoint https://huggingface.co`: HF model endpoint; also accepts `HF_ENDPOINT`.
- `--proxy http://127.0.0.1:7890`: proxy for both model and package transfers. Without it, standard
  `HTTP_PROXY` / `HTTPS_PROXY` / `NO_PROXY` settings apply.

The service's one-click downloads honor `HF_ENDPOINT` and standard proxy variables as well; there
is no hard-coded mirror bypass. For credential-bearing proxies, prefer environment variables to
command-line history. Index/model endpoints must not embed credentials. Network settings and
proxy credentials are not written into the bundle manifest. An explicit proxy overrides inherited
`NO_PROXY` bypasses. TLS verification stays enabled.

## Import and install in Settings

1. Open **Offline packages**, select the downloader tar.bz2 (or legacy ZIP) and click **Import package**. Upload is
   streamed with progress; server-side validation/import continues as a background job.
2. The result lists imported/reused models and the dependency environment identity. Invalid packages
   report an error. Models become visible immediately through refresh.
3. The service creates a separate final prefix per model, trying **uv → offline conda → venv**.
   Only prefix creation falls back. Locked wheels install without indexes or dependency resolution;
   `pip check`, isolated imports and CPU/CUDA build checks precede publication. Installation failure
   fails the task; retry the task or re-import. Verified weights and wheel sets are retained.
4. **Automatic** reuses the last successfully bound environment for this exact model and backend.
   CPU can also use that model's CUDA build with GPUs hidden. CUDA never uses a CPU-only build.
   For a dependencies-only package, open the compatible local model card's **Advanced settings**,
   choose the matching backend, use **Install offline environment** and select its full name.
   Only **Deploy & activate** loads the model and benchmarks inference. A CUDA build may install
   with `device_available: false`; see [container GPU access](service-hosting.md).

Upload is limited to 32 GiB; expanded data to 64 GiB and 100,000 files. Split large collections into
model-only and dependency-only ZIPs. Allow disk space for the archive, staging, destination model
copies and installed environments. Reverse proxies may need larger request limits/timeouts. One
upload/import and one runtime installation are admitted at a time. Refreshing the page loses the
upload connection; once accepted, import jobs are visible until service restart (latest 20).
Imported models and dependency sets survive restart. Imports do not activate deployments.

## Manifest, conflict policy and trust

ZIP and tar.bz2 share `manifest.json`, `models/<id>/...` and optional `wheels/*.whl`.
For streaming tar.bz2 import, `manifest.json` is the first member. Only regular, non-sparse files
are accepted; links, duplicate paths, extras, unsafe names and hash/size mismatches fail before publication.
The manifest records:

- format `openlocalasr-offline`, schema version `1`, `2` or `3`, product version
  and UTC creation time; these file schema versions do not change public HTTP protocol v1;
- model ID, adapter/runtime, repository and catalog revision;
- optional engine/device/requirements/constraints recipe and OS/architecture/Python/glibc target;
- every payload file's relative path, byte count and SHA-256.

Schema v2 has an `environments` array instead of the single `environment`; each item has `recipe`,
`target` and `wheels` (references into the shared file inventory). Import normalizes each environment
to an independently installable content-fingerprinted set. All sets are validated before publication,
and the import result lists every environment. Schema v3 adds the exact `model` ID to each item
and requires one compatible item per model. Only wheel files are deduplicated. Older grouped
packages are split by matching adapter on import. If two v2 environments match the same model
and backend, import stops before publishing any files or changing bindings. Re-export with v3
model IDs or keep only one recipe per engine and backend. CPU and CUDA are separate backends.
After an upgrade, an unambiguous previous
embedded auto-import receipt can recover a missing prefix from verified local wheels. For a
missing or ambiguous association, or after moving service directories, re-import the desired archive.

The service checks product version, known model metadata, dependency target, complete inventory,
file types, sizes and hashes before publishing anything. Links, traversal, duplicate/case-colliding
paths, special files and undeclared files are rejected. Only models known to this server's catalog
can be imported. The fixed schema does not contain executable installation scripts.

An existing model with exactly the same files/hashes is reused. Any different content under that
ID rejects the whole import before publication, retaining the current model. There is no force
overwrite. Resolve a conflict locally after considering deployed models; rename neither catalog
IDs nor installed environments blindly.

The model ID (when bound), recipe, target and complete wheel inventory produce a SHA-256 fingerprint.
Names use `<engine>-<device>-<first-20-hex>` and compare the full fingerprint/content on reuse.
Different dependencies coexist. Publication uses same-filesystem directory renames. A handled
failure rolls back only the directories created by that import. A power loss may leave staging or
already-published complete directories; retry safely reuses complete identical artifacts. There is
no claim of a cross-filesystem crash-atomic transaction. Hidden `.upload-*` / `.import-*` leftovers
can be removed locally when no import is running.

Checksums detect corruption, not publisher authenticity. Import packages only from sources you
trust: wheels are executable software when installed/imported. An environment import check does
not establish model quality, GPU availability, native library compatibility or successful inference.
Use [testing](testing.md) for those separate acceptance layers.
