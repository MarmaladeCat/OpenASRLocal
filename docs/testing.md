# OpenLocalASR testing requirements

**English** | [简体中文](testing.zh-CN.md)

Development/release acceptance follows this and [executable scenarios](../tests/functional/manifest.json). Run from this repository alone, without parent/other-product sources/interpreters.

## Repository-local tests

Protocol units: Python 3.10+. Real inference: Python 3.12. The headless service has no Node dependency; browser tests install product-owned Playwright/Chromium tools. Run `python scripts/test.py setup --suite ui`, then `python scripts/test.py run --suite ui` for login, sidebar/keyboard navigation, bilingual draft retention, model-paired settings, persistent Qwen deployments, key creation/rename/disable/enable/revoke, theme persistence, errors, logout and desktop/mobile layout. These use missing offline weights, not simulated recognition success.

```bash
python scripts/test.py list --suite core
python scripts/test.py setup --suite unit
python scripts/test.py run --suite unit --allow-skips
python scripts/test.py setup --suite core
python scripts/test.py run --suite core
```

setup creates protocol environment under .cache/functional/. Prepare real dependencies/weights separately in product-owned environments; substitutes cannot establish model acceptance. The app retains its runtime. Every run creates fresh test-results/functional/ logs/reports. `--case <ID>` selects one check, not product acceptance.

## Required coverage

Downloader: `core/downloader-workflow` covers cart grouping, shared-wheel v2 import/reuse,
authentication on all resources, cross-origin rejection, cache ownership and child cancellation.
`ui/downloader-browser` exercises Chromium cart/plan, language retention, desktop/mobile layout,
completion Web Audio oscillator, real fixture export/import, reload and explicit server exit.
The audio check verifies browser scheduling, not a physical speaker. Native acceptance must
exercise the packaged WebUI using private Python. Fixture models/wheels are not real inference.

Offline bundles: `core` includes `offline-bundles`, covering manifest/checksum failures, unsafe
paths/links, platform mismatch, repeated import, model conflicts, rollback, authenticated HTTP
upload/refresh/commands and actual venv/pip installation with tiny test-only wheels. These wheels
are fixtures, not real engines. The browser suite covers upload/reuse/error, offline installation,
command display/shell choice and bilingual custom-environment selection. Native ZIP acceptance
must additionally exercise the packaged downloader and imports with networking disabled. Real
dependency downloads through mirrors/proxies, genuine model inference, CUDA and Windows need
their own target acceptance; fixture checks do not substitute for those.

Browser-auth checks cover first-run challenges and password confirmation, salted hash persistence,
origin rejection, attempt limits, login/logout, expiry, password changes invalidating sessions, and
restart requiring login. Recognition keys and management sessions cannot substitute for each other.
Check migration of legacy digest-only key records into SQLite without credentials in configuration.
Deployment checks verify explicit activation, real worker loading, one synthetic warmup plus three
timed inferences, failure/cancellation before readiness, and separation of loading/inference times.
Published corpus values must exactly match the authored FLEURS report and model IDs. Verify the
local test date, bilingual hardware description and manifest hash in both the API and browser.
Online references retain their own date and must not be presented as rerun local measurements.
Missing numeric observations render as “—”; every published local accuracy row requires all 200
fresh sample IDs and matching audio hashes. Toolkit and Transformers adapters require separate predictions.

Windows SCM: run `python scripts/test.py setup --suite windows-native`, then
`python scripts/test.py run --suite windows-native` on the isolated Windows desktop and approve test
elevation. The test installs current source in the product-owned environment and checks Session 0,
automatic-start registration, management/auth/assets, restart persistence, cleanup and uninstall retaining
data. For a bundled ZIP use `python tests/check_windows_service.py --package <ZIP>`; add `--model
<catalog-id> --models-dir <directory> --audio <16k-mono-PCM16-WAV>` for real CPU HTTP/WS before and after
restart. `--runtime-install funasr|whisper|sherpa|qwen` checks offline managed installation from package
wheels. See [hosting](service-hosting.md). Automatic-start configuration is not OS-reboot acceptance.
After `setup --suite ui`, add `--ui` to the Windows package check to run the same bilingual browser
journey against the SCM listener. Real-model mode also kills the owned service process, verifies worker
reclamation, restarts and recognizes again. All runs check that an occupied port fails service startup.

For a physical Windows CUDA check, prepare this product's Python 3.12 engine environment with
the pinned Torch/Torchaudio version and a CUDA wheel compatible with the installed driver. Add
`--device cuda:0 --engine-python <absolute-python.exe> --expect <known-phrase>` to the real-model
SCM command. The service uses this interpreter in Session 0; the report records replica placement
and HTTP/WS results before restart, after restart and after forced process termination. Use the
same audio with `--device cpu` for a CPU comparison. A known-phrase check is not corpus accuracy.
Windows unit tests use real venv redirectors; symlink extraction checks still require elevation
or Developer Mode and remain incomplete when that privilege is unavailable.

Active-service protocol checks cover authenticated `/v1/service`, unconfigured/loading/error snapshots,
default changes and same-name replacement revisions, model-omitted HTTP/WS requests and stale revisions
rejected before inference, including queued admission. Keep explicit-model legacy requests covered.

Recognition-key checks cover management denial, HTTP/WS admission, disable/re-enable/revoke,
already admitted session completion, no plaintext/digest disclosure, atomic-write failures and
restart persistence. Model-settings checks reject mismatched runtime, device and precision before
side effects; verify catalog-derived installation and automatic engine/backend binding.

Shared-service units additionally cover CUDA-mask mapping, replica admission, bounded queues,
cancelled waiters, draining, real child-process cleanup, internal authentication, session hotword
isolation and pinned artifact integrity. `tests/check_engines.py --model <catalog-id>` explicitly
checks real CPU models in the selected Python 3.12 engine environment: it downloads public
weights/audio into `test-results/engines`, exercises HTTP/WS and saves text/timing. Use
`--prepare-only` online, then run inference in a network-disabled container to check offline
resource completeness. Nonempty text is a smoke check, not an accuracy score. CUDA, multi-GPU,
accuracy, hotword recall/false insertion and live latency require separate target/corpus acceptance.

| Layer                  | Checks                                                                                                                       |
| ---------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| unit/core              | Catalog/download validation, safe extraction, session locks during loading/switching, auth/HTTP/WS/punctuation/error cleanup |
| UI                     | Real browser login, language switching, persistent deployment CRUD, errors, responsive layout, logout |
| Native/install/service | CPU dependencies/health/auth, real model download, fixed public audio with nonempty correct finals; not-ready is not success |
| Performance            | Load time, fixed-audio RTF, first result/total time, accuracy, peak RSS; fixed threads/model hashes/punctuation              |

After matching builds:

For a Linux bundled Qwen ZIP, run `python tests/check_native.py --package <ZIP>` for relocated,
read-only startup, packaged web assets, authentication and configuration restart. The container
disables networking and hides `/usr/local`, so the image's system Python cannot satisfy imports.
After preparing Qwen weights/public audio with `tests/check_engines.py`, add
`--model qwen3_asr_06b --runtime-install` to verify offline managed-environment installation and real
CPU HTTP/WS smoke recognition. Reports remain in `test-results/native-*`; these are not accuracy,
CUDA, Windows or live-latency acceptance.
The same command accepts a control-only bundled ZIP for console/key lifecycle and restart checks;
it does not establish engine installation or recognition acceptance.

```bash
python tests/check_container.py --image openlocalasr:test
```

## Result rules

- Failures nonzero; missing environments/dependencies/devices blocked, never passed.
- unittest skips mean incomplete/normally nonzero. Daily --allow-skips permits exit success, not full release acceptance.
- Simulation/synthetic audio verifies business/protocol behavior only, not real recognition/microphone/native input.
- Accept OS/CPU/desktop/input framework/install form separately; never copy platform passes.
- Recheck source/candidate after source/locks/resources change; old reports cannot replace current evidence.
- Temporary HOME/ports/configuration/databases/fictional keys only; no production data or user desktop/input-method restarts.

## Performance

Fix machine/OS/interpreter/dependencies/input/resource hashes, threads, service configuration. Warm up, then interleave ≥5 baseline/candidate runs each. Keep raw samples/median/p95/error rate/peak memory. Functionality/accuracy must hold. Median >10% or p95 >15% regressions block no-regression claims pending investigation; noise/insufficient samples remain unconfirmed. Core duration is not user latency/real RTF. Measurements/baselines belong in test-results/, not old release state in source.

## Environment ownership

Commit reproducible Dockerfiles/Compose/scripts/locks. Exports/layers, VM disks/ISOs/snapshots, secrets/recordings/reports stay in .cache/ or test-results/. Clean only this run's processes/containers/volumes; isolate shared VMs from production data.

## Screenshot provenance

docs/images/linux-health.png: independent Linux amd64 source service/Chrome. windows-health.png: CPU ZIP under isolated Windows 11 amd64 Python 3.12/Edge. Both capture product **1.0**, with new ports/empty model directories, explicitly disabled startup model, real /health, browser zoom 200%. These remain capture-source versions, not 0.14.0 acceptance claims.

Both intentionally show unconfigured, distinguishing API liveness/model readiness. No fake ready or real weights. Windows test Python used app-local VC++ DLLs; captures do not certify system runtime installation/inference. Originals/scripts stay in test-results/; public images have no private paths/keys.

Use `tests/functional/check_device_matrix.py --help` for real HTTP/WS and replica checks. Run `cpu`, `single`, a specific GPU, `all`, and a reordered list on reserved cards. `--realtime` measures first text and final latency. Score new predictions for the same 200 recordings and low-volume subset with `tests/functional/score_fleurs.py`; count empty outputs and failures. Verify `/settings` switches only while idle and `/admin` restores saved profiles after restart.
