# Offline models, downloader and dependency environments

**English** | [简体中文](offline-packages.zh-CN.md)

OpenLocalASR 0.14.0 separates the private Python service runtime, model files and independently
installed inference environments. Use a native release built with `--bundle-python` when the
target machine has no Python or Internet access. The release includes `downloader.sh` /
`downloader.cmd`; it can also be copied to an online preparation machine of the same platform.
The installed CLI is `openlocalasr-downloader`; source users run `python scripts/downloader.py`.

## Downloader WebUI (Windows / Linux)

Extract the matching private-Python downloader ZIP on an online machine. No system Python or
running LocalASR service is needed. Start from a terminal:

```bash
# Linux
sh downloader.sh --host 127.0.0.1 --port 10096 --work-dir ./runtime/downloader
```

```bat
rem Windows
downloader.cmd --host 127.0.0.1 --port 10096 --work-dir .\runtime\downloader
```

No subcommand starts the WebUI. `web --help` lists options; `--open-browser` opens the generated
URL. Source users run `python scripts/downloader.py` with Python 3.12 and
`--product-wheel <matching-release-wheel>` to prepare environments.

The default listener is **127.0.0.1:10096**. `--host` accepts an interface IP/hostname; use
`0.0.0.0` or `::` to listen on all interfaces, and `--port 0` for an available port. The terminal
prints a new random `/?key=...` URL on every start. For a remote browser, replace only the hostname
with the reachable host. The valid URL establishes an HttpOnly, SameSite=Strict browser session
and redirects to a clean address. Pages, assets, APIs and exports all require authentication;
plain or incorrect-key URLs do not authorize a new browser. An already authenticated browser
can reopen the clean URL until the downloader stops. The key is not persisted and becomes invalid
on restart. API clients can use `Authorization: Bearer <startup-key>`.

Add model cards to the **Download cart**, select CPU/CUDA, and click **Calculate download contents**.
The summary includes model revisions, supported precision parameters, target OS/architecture/Python
and derived environment recipes. Compatible engine/backend/recipe selections share one environment;
CPU-only models remain CPU. Specialized native adapters are marked explicitly and require weights-only
selection plus their separately prepared native runtime.

In **Download settings**, select official PyPI, Tsinghua or a custom index, configure the Hugging Face
endpoint, optional PyTorch index and HTTP(S) proxy. Optional JSON customizes recipes by engine, for
example `{"whisper":{"constraints":["numpy==2.2.6"]}}`. These settings apply on submission.

**Submit download** runs the queue and shows model byte progress, dependency resolution/download/build
updates and packaging progress. Exact dependency sizes are not known before resolution; indeterminate
stages are not fabricated percentages. Matching environment results and complete model directories
are reusable across jobs. A shared wheel cache and pip download/build cache avoid repeated transfers
of identical available artifacts; dependency versions that differ remain distinct. A collection
stores each shared wheel once. Metadata resolution can still contact the configured index.

When packaging finishes, the browser plays a short beep and displays **Save import package** with
the ZIP's SHA-256. Click **Test notification sound** to enable/check browser sound; tab muting or
browser audio policy can suppress it. Keep the tab open for the completion sound.

**Quit downloader** shuts down the server and cancels unfinished jobs and their child processes.
Ctrl+C does the same. Closing a browser tab alone leaves transfers running; reopen the keyed URL.
Completed exports and job records remain in `<work-dir>/exports` and `<work-dir>/jobs`; interrupted
jobs become cancelled after restart. Only one downloader can own a work directory. Network/proxy
credentials are not stored in job records or transfer packages.

Windows dependencies must be prepared with the Windows downloader, Linux dependencies with Linux,
on the destination architecture and compatible glibc baseline. Model-only collections are portable.
The generated schema-v2 collection imports into the accompanying updated LocalASR 0.14.0; the importer
also accepts the earlier schema-v1 CLI packages. Update the service from the same release before
using v2 collections.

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

Each model retains **Download weights** and adds **Download commands**, with POSIX sh, PowerShell
and Windows cmd formatting. For Hugging Face artifacts, choose `hf download` or run every `curl`
or `wget` command in that tool's group. Commands include the catalog revision and destination.
The HF command sets `HF_ENDPOINT`; the product downloader also checks upstream file hashes.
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

Prepare dependencies using **CPython 3.12 on the target OS and architecture**. Linux preparation
must use a glibc baseline no newer than the destination. A matching native release/private Python
is recommended. Environment preparation does not support cross-platform resolution.

Example recipe (also in [examples](../examples/offline-whisper-cpu.json)):

```json
{
  "engine": "whisper",
  "device": "cpu",
  "requirements": [],
  "constraints": ["numpy==2.2.6"]
}
```

Supported managed engines are `funasr`, `whisper`, `sherpa` and `qwen`; devices are `cpu` and
`cuda` (`sherpa` is CPU-only). `requirements` adds registry packages, optionally with extras/version
specifiers; `constraints` restricts dependency versions. These fields accept package specifiers,
not shell commands, URLs, local paths or pip switches. Built-in engine pins still apply; incompatible
custom constraints fail resolution rather than silently replacing the engine. Native WeNet and
specialized catalog adapters continue to require their documented packaged/native preparation.

Use the matching **OpenLocalASR wheel from the release's `wheels/` directory**:

```bash
python scripts/downloader.py bundle \
  --model whisper_small --models-dir ./runtime/downloaded-models \
  --recipe examples/offline-whisper-cpu.json \
  --product-wheel ./wheels/openlocalasr-0.14.0-py3-none-any.whl \
  --work-dir ./.cache/offline-work --output ./runtime/whisper-with-dependencies.zip \
  --tsinghua
```

For native releases substitute `sh downloader.sh` or `downloader.cmd` for
`python scripts/downloader.py`, and place your recipe next to the package. Omit `--model` for a
dependencies-only package. The CLI `bundle` command writes schema v1 with at most one environment;
the WebUI writes schema v2 with multiple environments and shared wheels. Weight-only ZIPs are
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

1. Open **Offline packages**, select the downloader ZIP and click **Import package**. Upload is
   streamed with progress; server-side validation/import continues as a background job.
2. The result lists imported/reused models and the dependency environment identity. Invalid packages
   report an error. Models become visible immediately through refresh.
3. For a dependency package, click **Install offline environment**. The service creates a fresh venv
   using its private Python, installs only the imported wheels, runs `pip check` and imports the
   selected engine. A failed installation removes only the new environment; the wheel set remains
   available for retry.
4. In **Model settings → Select compatible environment**, select the content-addressed name.
   The existing automatic paired selection is unchanged. Imported custom environments are never
   silently selected for existing deployments. Deploy & activate performs actual model loading.

Upload is limited to 32 GiB; expanded data to 64 GiB and 100,000 files. Split large collections into
model-only and dependency-only ZIPs. Allow disk space for the archive, staging, destination model
copies and installed environments. Reverse proxies may need larger request limits/timeouts. One
upload/import and one runtime installation are admitted at a time. Refreshing the page loses the
upload connection; once accepted, import jobs are visible until service restart (latest 20).
Imported models and dependency sets survive restart. Imports do not activate deployments.

## Manifest, conflict policy and trust

The ZIP contains `manifest.json`, `models/<id>/...` and optional `wheels/*.whl`. The manifest records:

- format `openlocalasr-offline`, schema version `1` (CLI) or `2` (WebUI collection), product version
  and UTC creation time; these file schema versions do not change public HTTP protocol v1;
- model ID, adapter/runtime, repository and catalog revision;
- optional engine/device/requirements/constraints recipe and OS/architecture/Python/glibc target;
- every payload file's relative path, byte count and SHA-256.

Schema v2 has an `environments` array instead of the single `environment`; each item has `recipe`,
`target` and `wheels` (references into the shared file inventory). Import normalizes each environment
to an independently installable content-fingerprinted set. All sets are validated before publication,
and the import result lists every environment. Install/select the matching environment for each model.

The service checks product version, known model metadata, dependency target, complete inventory,
file types, sizes and hashes before publishing anything. Links, traversal, duplicate/case-colliding
paths, special files and undeclared files are rejected. Only models known to this server's catalog
can be imported. The fixed schema does not contain executable installation scripts.

An existing model with exactly the same files/hashes is reused. Any different content under that
ID rejects the whole import before publication, retaining the current model. There is no force
overwrite. Resolve a conflict locally after considering deployed models; rename neither catalog
IDs nor installed environments blindly.

An environment's recipe, target and complete wheel inventory produce a SHA-256 fingerprint.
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
