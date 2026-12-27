# OpenLocalASR development and releases

**English** | [简体中文](development.zh-CN.md)

Inference/release environments use **Python 3.12**. Protocol units can run on 3.10+, which does not establish model dependency compatibility. No Node needed.

## Source environment

Use `pip install -e ".[desktop]"` for the optional Windows WebView2 binding. On Linux the window runs with `/usr/bin/python3`, GI and WebKitGTK 4.1. Run `python -m openlocalasr --settings-local` or `--settings-remote` in a separate user session, never inside the SCM/systemd host. The temporary listener maps its own handles to loopback management sessions and streams package uploads. `--open-admin` remains a direct shortcut. `python scripts/downloader.py web --desktop` uses the same child process protocol: the keyed URL is sent over stdin. See [cross-target preparation](offline-packages.md).

Clone [OpenASRLocal](https://github.com/MarmaladeCat/OpenASRLocal) using `git@github.com:MarmaladeCat/OpenASRLocal.git` (SSH) or `https://github.com/MarmaladeCat/OpenASRLocal.git` (HTTPS). Run the commands below from the repository root. The product and package names remain `OpenLocalASR` and `openlocalasr`.

```bash
OPENLOCALASR_PYTHON=python3.12 bash scripts/setup.sh
bash scripts/download-model.sh funasr_sensevoice_small
bash scripts/run.sh --model funasr_sensevoice_small
```

Set a product-owned OPENLOCALASR_MODELS_DIR and initialize the management password in `/admin` after launch. Configuration contains no keys. Windows creates its own Python 3.12 venv and installs pyproject.toml/selected engine dependencies. Users should prefer [offline dependency packages](user-guide.md). Never commit weights/keys/recordings.

## Implementation and checks

The task-first UI submits a per-task target/network/export snapshot after its three-step wizard.
Defaults retain the work directory; `export_directory` is independent. `DownloadQueue.control`
owns pause/resume, stop/retry and task-private deletion. The serial slot remains held through
child-tree termination and atomic auto-import. Restarted interrupted tasks are stopped.
Proxy secrets remain memory-only; retries after restart may require re-entry.

Export receipts are fsynced before no-clobber publication; a same-ID retry checks the saved
destination, length and SHA-256 before recovering a published archive. Temporary archives live on
the destination filesystem. Hardlink publication or atomic no-replace rename prevents partially
published finals; filesystems supporting neither fail without overwriting user files.
Linux FIFO ownership includes the whole session/process group, even after the leader exits;
TERM-resistant descendants are killed and live group members must disappear before release.
Each locked wheel is hash-verified and published into the content-addressed cache immediately,
independently of later wheel/closure success. Import failures retain sanitized actionable causes.

File-inventory transfers reuse only files matching approved lengths and hashes. Partial individual
files restart; complete models and wheels survive export failures. The worker checkpoints the local
model inventory before later stages. `write_bundle` writes manifest-first tar.bz2 for task exports;
CLI ZIP and manifest versions 1–3 remain readable. The streaming tar importer shares validation
and transactional publication with ZIP, rejecting links, sparse files, extra members and traversal.
Deleting tasks must retain shared models and user exports.

During tar.bz2 compression, the current member is announced before reading it and byte deltas
are reported at most twice per second, plus the final remainder. Packaging `received` counts
uncompressed input bytes, not archive bytes or a published result. The worker uses `building`
while compressing; checksums, receipt persistence and atomic publication still precede readiness.

Service cards consume the same catalog metadata as the downloader. Selecting downloadable cards opens
the shared editable settings wizard; final confirmation submits one auto-import task.
Imports expose validated model IDs while publishing. Deployment selection
admits local models and discovered devices. Authentication, permission boundaries, environment
installation and appearance retain their existing owners. Key deployment forms by artifact and
profile; reconcile live replicas separately from unsaved devices. The backend resolves `export_path`
from the same archive lookup used for download/import, including restored ZIP records.

Embedded downloads pin the canonical target to the service host at route registration and reject
foreign targets at settings, planning and task/preparation submission boundaries. Both hosts share
the same network preferences and immutable task snapshots. The admin model page links into shared
task detail/settings via a same-origin frame bridge; messages verify origin and frame identity.
Embedded frame height follows its content so the outer document owns vertical scrolling.
Automatic import is its own fifth stage; only an actual `import_result` marks local publication done.
Task controls carry stable task/stage/action identities. Each renderer restores keyboard focus only
inside its previously focused visible list/detail context; hidden duplicates and parent editors are
excluded. Pause/resume and stop/retry follow their replacement actions; disappearing controls fall
back to the selected stage (or the task opener in the list), and removed tasks to back/new-task.

`api/downloader.py:register_download_routes` mounts the shared workflow into both hosts.
`application/download_sources.py` owns presets. `source_latency.py` performs cancellable,
fixed-destination HEAD probes with public DNS checks and the task's proxy policy.
The source picker aborts on close/visibility/navigation and uses an epoch to ignore stale results.
WeNet resolves the migrated ModelScope Git LFS manifest and checks archive SHA-256 before extraction;
unknown lengths remain null, never invented totals. Published-file receipts cover pre-checkpoint recovery.
The UI submits one download job. `download_worker.run_job` verifies the complete inventory,
publishes `verified_plan`, then transfers and packages without a browser callback. Keep verification
records separate from transfer components: metadata readiness is not downloaded-byte progress.
The shared dashboard renders per-job stages, resource-type SVG icons and filterable task states.
The service uses management Bearer authentication at `/admin/downloads/api`; the embedded page
delegates requests to its same-origin parent without storing credentials. Standalone hosting retains
its ephemeral keyed session and quit action. Service-local import admits only completed queue exports
and uses `OfflineImports.start_local`, retaining the original package. Both hosts close their owned queue.

Standalone downloader builds use `python scripts/build.py --deployment downloader-linux --arch amd64`
in the pinned Linux container, or `--deployment downloader-windows --arch amd64` in the isolated
Windows Python 3.12.10 environment. Both force private Python and the control-only wheel set;
inference dependencies are selected later in the cart. They remain OpenLocalASR 1.1.0 artifacts.

Each build directly releases `OpenLocalASR-Downloader-only_<version>_<os>_<arch>.zip`.
`packaging/downloader/` supplies separate Windows/Linux launchers, bilingual `README.txt` and shared
`app/launch.py`. Each archive includes only its own Python/dependencies in `app/python/`,
licenses in `app/licenses/`, and product/native wheels in `app/wheels/`.
Core application/pages share source; there is no cross-platform or cross-architecture merger.
The bootstrap defaults WebUI data to `LocalASREnv-0.15.0/` beside the launchers while preserving
`model`, `bundle` and `web` options. Explicitly saved settings can select another absolute directory.
The lightweight service uses `.deb` on Linux and `.msi` on Windows, with private Python.
`scripts/build_installers.py` packages the payload; `packaging/linux/` owns systemd/dpkg lifecycle,
and `packaging/windows/` initializes persistent hosting state. MSI uses WiX 3.14.1 (`--wix-bin`).

`api/downloader.py` owns the keyed standalone server and cancellable child queue;
`application/download_plan.py` derives recipes from the catalog, and
`entrypoints/download_worker.py` prepares models, shared wheels and model-bound schema-v3 collections.
The downloader's `api/downloader_web/` assets ship as package data. The importer accepts v1/v2/v3
file schemas; HTTP/WS remain v1. Keep both launchers and packaged assets covered by native checks.

`domain/benchmark_results.py` shares exact model-ID scores with Settings; `model_presentation.py`
owns language/category metadata. Refresh fixed upstream file metadata with
`python scripts/update-download-inventory.py --output src/openlocalasr/domain/model_files.json`.
Review revision, required files and byte sums before accepting the result. `/api/preparations`
resolves package metadata and returns a locked inventory; `/api/jobs` accepts its `prepared_id`
and transfers those exact wheels before a no-index completeness check.
Source/selection fingerprints and cache hashes guard reuse. Dedicated frontends/native assets are
data wheels built by `entrypoints/environment_wheels.py`, with no archive installation scripts.
Keep the three pinned native shell scripts in minimal build contexts and product wheel data.

`ModelDownloads._open` supplies the product User-Agent for every model catalog/file request,
including injected proxy openers, and keeps it on redirects. Direct model management and
downloader workers share `foundation/download_errors.py`; never expose signed URLs or proxy
credentials in transport errors. Testing a mirror homepage alone does not verify file downloads.
`foundation/model_http.py` also handles metadata and file HTTP 429/503 at the request-open
boundary: five retries, `Retry-After` seconds/date support, five-minute aggregate wait ceiling,
and 5/10/20/40/60-second fallback. Never shorten a valid server delay to fit the budget.
Other HTTP failures and content/checksum failures are not retried. Worker termination interrupts
the wait; a recovered request resumes its preceding state without restarting the model transfer.

`application/downloader_settings.py` normalizes saved settings and target-local caches.
`entrypoints/dependency_inventory.py` uses the bundled pip packaging/resolvelib pair, PEP 658
metadata, bounded ZIP ranges, four concurrent index requests and short-lived index/resolution caches.
Binary fallback is bounded to 16 MiB; source-only archives to 64 MiB. Source-built wheels are
hash-checked and reused. Progress replaces backtracked candidates with the final resolved inventory.
`entrypoints/source_wheels.py` packages the hash-pinned crcmod 1.7 upstream Python fallback for
foreign targets, retaining its metadata/license and using a separate portable-build cache.
Only the wheel's top-level `.dist-info/METADATA` describes its distribution; vendored metadata
inside packages (for example setuptools) is ignored. `application/download_target.py` defines
explicit target tags/markers and connection-mode environment handling. Offline closure checks use
the same target-aware resolver with local wheels only. Each job owns `tasks/<id>/`; shared caches
are verified before reuse. Model-family grouping preserves exact adapter IDs and measurements.

Build native WeNet assets separately with `scripts/build_wenet_native.py`: Windows uses
`--platform windows --prepare-tools` (isolated MSVC 14.44, SDK 10.0.22621, CMake 3.28.4);
Linux uses `--platform linux --arch amd64|arm64 --product-wheel <matching-wheel>`.
The Linux path runs pinned Python 3.12.10 / Debian 12 containers and CMake 3.28.6.
ARM64 takes the C++ payload from the hash-pinned official Torch 2.2.0 ARM64 wheel.
Linux builds retain archives, extracted sources and compiler outputs under
`.cache/build/wenet-linux-<arch>/work/` for retries. `--inputs <directory>` reuses existing
`wenet.tar.gz`, `boost.tar.gz`, architecture-matched CMake archives and `dependencies/`;
the build recipes verify archive hashes. Cross-architecture containers need a registered emulator.
Each downloader requires its own target's native data wheel under
`.cache/build/artifacts/<os>/<arch>/wenet-native/`, or supplied through `--native-wheel`.
`downloader_assets.py` verifies RECORD, provenance and PE/ELF architecture, preserves a reusable
copy in `.cache/build/native-assets/`, and packages that wheel in `app/wheels/`.
Download verification never compiles WeNet.
Native build success must be followed by managed installation and real inference on each target.

Offline transfer is implemented in `storage/offline_bundle.py` (schema, hashes, staging/conflicts),
`application/offline_imports.py` (bounded upload/background work), `application/environments.py`
(offline installation), and `entrypoints/offline_cli.py` (online preparation).
`application/runtime_prefix.py` selects uv, offline conda or venv for CPython 3.12.
Run conda with a temporary private home and environment registry under the runtime root and
use only its `.conda-pkgs/` offline cache. Older conda may ignore `CONDA_REGISTER_ENVS=false`.
Fall back to venv if isolation fails or the private cache cannot supply Python 3.12.
Create prefixes at the final path, install locked wheels with controller pip `--python`, and
publish a checked `runtime.json` atomically. Maintain separate model/backend bindings. Verify
the interpreter, prefix and installed content before reuse or deployment. Run probes and workers
with `-I -B`; the bootstrap loads only the service's product code. Never use another model's prefix.
Keep these separate from model activation and the worker protocol. No archive-provided scripts,
venv copies or global pip installs are allowed. Network configuration belongs to the downloader
process, never a manifest or persisted credential. See [offline package design/use](offline-packages.md).
Change the schema explicitly if interoperability changes; its version is independent of the product version.

Install optional product-owned engine environments through `scripts/install-engine.py`; see [shared service](shared-service.md). The control API does not import model frameworks. Worker settings and authentication use stdin; device binding precedes framework imports. File/realtime inference semantics are independent of HTTP/WS transport.

Model-specific execution choices live in `domain/model_settings.py`; the browser consumes their public
metadata rather than maintaining independent engine choices. Recognition credentials belong to
`storage/access_keys.py` and their separate digest-only store. Changes must preserve management/recognition
permission boundaries, atomic persistence and the sidebar's drafts/theme behavior; run unit/core/UI suites.

Preserve [API](API.md) task ordering, model matching, stable finals, and error semantics. Simulated engines verify state machines; real libraries/loading/accuracy must run on targets.

```bash
python scripts/test.py setup --suite unit
python scripts/test.py run --suite unit --allow-skips
python scripts/test.py setup --suite core
python scripts/test.py run --suite core
```

For real-model/performance comparisons follow [testing](testing.md), fixing audio/weight hashes/threads/hardware. Use product Ruff. WeNet uses scripts/fetch-wenet-deps.sh/native build scripts, with [pinned sources](../third_party/README.md).

## Builds and releases

Linux native and Docker builds forward `PIP_INDEX_URL`, `PIP_EXTRA_INDEX_URL` and `PIP_TRUSTED_HOST`
into their isolated build container, so a selected PyPI mirror also applies to private-runtime packaging
and control-only images (`--deployment docker --engine none`).
Docker builds also accept `DEBIAN_MIRROR` (base URL containing `debian/` and `debian-security/`)
for system packages; repository signatures and TLS verification remain enabled.
WeNet's pinned PyTorch license files use the official GitHub contents endpoint if the raw-file
endpoint fails. Both paths require the same SHA-256; changed or corrupted content is rejected.

```bash
python scripts/build.py --deployment local --arch amd64
python scripts/build.py --deployment docker --arch amd64
# Linux ARM64: --arch arm64; Windows: isolated native environment
python scripts/build.py --deployment windows --arch amd64
```

Linux service builds use Python 3.12.10 / Debian 12 containers; Windows isolated native Python 3.12.10. Native `--engine` and `--torch-index` select runtime dependencies. Private Python is mandatory; `--bundle-python` remains a compatibility flag. Native defaults to control-only; Docker defaults to FunASR. Weights remain separate. See [runtime package design](administration.md).

Linux standalone downloaders instead build CPython **3.12.10** from its SHA-256-pinned upstream
source in the digest-pinned Ubuntu 18.04 image in `packaging/downloader/Dockerfile`.
`UBUNTU_MIRROR` optionally selects an Ubuntu package repository (including `/ubuntu` or `/ubuntu-ports`).
`scripts/build.py --deployment downloader-linux --arch amd64 --native-wheel <wheel>` uses this
isolated builder. Build-time ELF version checks reject any runtime/extension/shared-library dependency
above **glibc 2.27**. The ZIP bundles non-glibc libraries; the host provides its loader and glibc.
The newer WeNet data wheel is a target artifact in `app/wheels/`, never imported by the downloader.
Inference platform tags and native-service requirements remain glibc 2.36 / CPython 3.12.

Version 1.1.0. Candidates: `.cache/build/artifacts/<os>/<arch>/<variant>/`. release/1.1.0/ flat output: DEB/MSI installers, downloader ZIPs, images, bilingual docs ZIP/READMEs, manifest.json, SHA256SUMS, never dist/. Verify platform/version/unique candidates/hashes; merge only same-source other-platform outputs.

Offline installation, pip check, CPU imports, health, real HTTP/WS inference, and package acceptance are distinct. Record each; building is not acceptance.

## Authored docs and Git

For a docs-only preview, create `test-results/`, then run `python scripts/release.py --docs test-results/product-docs.zip`. All authored Markdown, images, and linked attachments retain their original bytes and relative paths. Flat releases include `release.md` / `release.zh-CN.md` beside identical README copies to keep language links valid.

Maintain both languages for usage/API/architecture/development/testing/[release notes](release.md). Release READMEs copy notes verbatim; docs ZIP retains images/third-party notes. Browser assets are shipped as package data; UI acceptance uses real HTTP and isolated state.

Commit source, registry descriptions, checksums, constraints, download scripts, recipes. Ignore weights/downloaded third-party source/runtimes/model caches/real configuration/test and release outputs. Project licenses never replace third-party licenses. Review/push product before workspace references.

Build the expanded catalog image on Linux x86-64 with `python scripts/build.py --deployment docker-full --arch amd64`. It uses the `catalog` extra, pinned FireRed frontend and native WeNet binary. Keep the separate `qwen` extra in its own environment. `asr_assets.json` and the browser assets are required package data.
