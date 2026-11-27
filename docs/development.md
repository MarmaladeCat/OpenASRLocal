# OpenLocalASR development and releases

**English** | [简体中文](development.zh-CN.md)

Inference/release environments use **Python 3.12**. Protocol units can run on 3.10+, which does not establish model dependency compatibility. No Node/Electron needed.

## Source environment

```bash
OPENLOCALASR_PYTHON=python3.12 bash scripts/setup.sh
bash scripts/download-model.sh funasr_sensevoice_small
bash scripts/run.sh --model funasr_sensevoice_small
```

Set a product-owned OPENLOCALASR_MODELS_DIR and initialize the management password in `/admin` after launch. Configuration contains no keys. Windows creates its own Python 3.12 venv and installs pyproject.toml/selected engine dependencies. Users should prefer [offline dependency packages](user-guide.md). Never commit weights/keys/recordings.

## Implementation and checks

Standalone downloader builds use `python scripts/build.py --deployment downloader-linux --arch amd64`
in the pinned Linux container, or `--deployment downloader-windows --arch amd64` in the isolated
Windows Python 3.12.10 environment. Both force private Python and the control-only wheel set;
inference dependencies are selected later in the cart. They remain OpenLocalASR 0.15.0 artifacts.

`api/downloader.py` owns the keyed standalone server and cancellable child queue;
`application/download_plan.py` derives recipes from the catalog, and
`entrypoints/download_worker.py` prepares models, shared wheels and schema-v2 collections.
The downloader's `api/downloader_web/` assets ship as package data. The importer accepts v1/v2
file schemas; HTTP/WS remain v1. Keep both launchers and packaged assets covered by native checks.

Offline transfer is implemented in `storage/offline_bundle.py` (schema, hashes, staging/conflicts),
`application/offline_imports.py` (bounded upload/background work), `application/environments.py`
(fresh offline venv installation), and `entrypoints/offline_cli.py` (online preparation).
Keep these separate from model activation and the worker protocol. No archive-provided scripts,
venv copies or global pip installs are allowed. Network configuration belongs to the downloader
process, never a manifest or persisted credential. See [offline package design/use](offline-packages.md).
Change the schema explicitly if interoperability changes; keep product version 0.15.0.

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

For real-model/performance comparisons follow [testing](testing.md), fixing audio/weight hashes/threads/hardware. Use product Ruff. WeNet uses scripts/fetch-wenet-deps.sh/native build scripts, with [pinned sources](../third_party/README.md); it is outside default FunASR CPU ZIP.

## Builds and releases

```bash
python scripts/build.py --deployment local --arch amd64
python scripts/build.py --deployment docker --arch amd64
# Linux ARM64: --arch arm64; Windows: isolated native environment
python scripts/build.py --deployment windows --arch amd64
```

Linux uses Python 3.12.10 / Debian 12 containers; Windows isolated native Python 3.12.10. Native `--engine` and `--torch-index` select runtime dependencies; `--bundle-python` adds private Python and installed engines. Omit it for wheels-only delivery. Weights remain separate. See [runtime package design](administration.md).

Version 0.15.0. Candidates: `.cache/build/artifacts/<os>/<arch>/<variant>/`. release/0.15.0/ flat output: ZIPs, images, bilingual docs ZIP/READMEs, manifest.json, SHA256SUMS, never dist/. Verify platform/version/unique candidates/hashes; merge only same-source other-platform outputs.

Offline installation, pip check, CPU imports, health, real HTTP/WS inference, and package acceptance are distinct. Record each; building is not acceptance.

## Authored docs and Git

For a docs-only preview, create `test-results/`, then run `python scripts/release.py --docs test-results/product-docs.zip`. All authored Markdown, images, and linked attachments retain their original bytes and relative paths. Flat releases include `release.md` / `release.zh-CN.md` beside identical README copies to keep language links valid.

Maintain both languages for usage/API/architecture/development/testing/[release notes](release.md). Release READMEs copy notes verbatim; docs ZIP retains images/third-party notes. Browser assets are shipped as package data; UI acceptance uses real HTTP and isolated state.

Commit source, registry descriptions, checksums, constraints, download scripts, recipes. Ignore weights/downloaded third-party source/runtimes/model caches/real configuration/test and release outputs. Project licenses never replace third-party licenses. Review/push product before workspace references.

Build the expanded catalog image on Linux x86-64 with `python scripts/build.py --deployment docker-full --arch amd64`. It uses the `catalog` extra, pinned FireRed frontend and native WeNet binary. Keep the separate `qwen` extra in its own environment. `asr_assets.json` and the browser assets are required package data.
