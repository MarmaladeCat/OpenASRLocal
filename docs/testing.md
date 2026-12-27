# OpenLocalASR testing requirements

**English** | [简体中文](testing.zh-CN.md)

`ui/desktop-window` requires WebView2 on Windows or system Python GI and WebKitGTK 4.1 under Xvfb on Linux. It checks the real renderer's authenticated task-list request and keeps the key off the command line. Browser fallback does not count. The `bundle --target` unit fixture serves platform-specific wheels over local HTTP and inspects the exported manifest for all three destinations.

Development/release acceptance follows this and [executable scenarios](../tests/functional/manifest.json). Run from this repository alone, without parent/other-product sources/interpreters.

## Repository-local tests

Protocol-only checks support Python 3.10+. Use Python 3.12 for the full `core`, `unit` and `ui` suites: even with fixture weights, dependency export, offline installation and the admin UI import scenario check the Python version. Real inference also requires Python 3.12. To select a prepared interpreter inside this repository, use `python scripts/test.py run --suite core --python <path-to-python>` and repeat for `unit` and `ui`.

The headless service has no Node dependency; browser tests install product-owned Playwright/Chromium tools. Run `python scripts/test.py setup --suite ui`, then `python scripts/test.py run --suite ui` for login, sidebar/keyboard navigation, bilingual draft retention, model-paired settings, persistent Qwen deployments, key creation/rename/disable/enable/revoke, theme persistence, errors, logout and desktop/mobile layout. These use missing offline weights, not simulated recognition success.

```bash
python scripts/test.py list --suite core
python scripts/test.py setup --suite unit
python scripts/test.py run --suite unit --allow-skips
python scripts/test.py setup --suite core
python scripts/test.py run --suite core
```

setup creates protocol environment under .cache/functional/. Prepare real dependencies/weights separately in product-owned environments; substitutes cannot establish model acceptance. The app retains its runtime. Every run creates fresh test-results/functional/ logs/reports. `--case <ID>` selects one check, not product acceptance.

## Required coverage

Check both new-task entry points in the service and the standalone wizard on a host without
visible GPUs. Expect one Qwen3-ASR 0.6B option (`qwen3_asr_06b`), CUDA by default, explicit CPU
preserved, and CPU-only recipes in mixed plans. Test the original Transformers ZIP separately:
re-import must reuse its files, and relabelling it as the toolkit model must fail.
On an isolated fresh service, check two empty password fields and no automatic setup request.
Race two setup pages, verify a single winner, and require sign-in after restart. Never use
the test setup fixture to provision a service for a user.

`ui/resilient-ui` uses owned HTTP/browser/worker processes and cached fixture packages to check
field-local target validation, script/API bootstrap failure, stale-state gates, retained drafts,
manual recovery without repeated imports, healthy-page setup-challenge reuse (without exhausting
the multi-window quota), backend-path errors/import, every numeric sort heading
and keyboard `aria-sort`, expired-session login, browser closure during an active task, explicit
quit/port closure and same-ID restart recovery. `test_offline_bundles` additionally checks path
authentication, regular-file/link/FIFO/permission admission, concurrent modification, snapshot
cleanup, corrupt content and repeat import. Root's permission-bypass branch is labelled separately;
actual unreadability also needs an unprivileged process. These fixtures do not establish model
recognition, native Windows filesystem behavior or physical-device acceptance.

Connection-gate checks also reject late successful probes after a permission failure and cancel
previously scheduled polls. Tar packaging checks require intermediate member-byte progress,
exact summed input bytes, manifest-first round-trip integrity and cleanup after interruption;
progress must never expose a partial final archive. Compression progress is not model inference.

`ui/connection-races` uses an owned HTTP proxy to split or slowly stream real JSON bodies.
Deadlines include body consumption, not only headers; manual Retry must abort the old transaction
and issue a fresh read. A stalled response to an accepted write must never replay that write.
Real setup/logout/login sequences release explicitly controlled old-session 401/403/success/bad-JSON
responses; they must not change the new credentials, drafts or readiness. Current 401 still requires
login. Explicit renderer visibility/online/embedded events cannot clear a 403 permission barrier;
these are event fixtures, not a claim that an OS/browser tab switch reproduced the transition.

`test_source_latency` covers fixed presets, direct/proxy/environment routing, private DNS rejection,
HEAD-only HTTP fixtures, redirect non-following, timeout, batch throttling, three-request concurrency
and cancellation. `test_model_catalog` covers the migrated WeNet manifest, missing entries,
unknown size/no Content-Length, digest corruption and retry. Inventory regressions recover an
atomically published archive before its worker checkpoint and reject altered cached files.
`check_navigation_network.cjs`, called by visual-workspace, checks both hosts' real authenticated
source-probe responses, then labelled response fixtures for one batch per opening without polling,
retained/blank RTT, four latency colors, keyboard radio selection and focus, busy responses,
rapid reopen/network-change/hidden-view cancellation, late replies and settings before submission.
Real HEAD reachability is separate from full-model transfer and inference.
`ui/source-admission` uses real authenticated HTTP and unchanged global admission, replacing
only outbound HEAD transport. It verifies first HF, immediate PyPI/HF switching, rapid same-list
reopening, one automatic Retry-After recovery without polling, pending/in-flight cancellation,
policy replacement, keyboard focus and invalid/custom-group rejection on both hosts.
Its HEAD journal checks the three-socket bound. `--legacy` with `ADMISSION_SOURCE_ROOT` is an
explicit counterexample calibration mode, not a passing product acceptance run.
`ui/source-contention` uses the same real admission and HEAD-only transport fixture with two
and three visible windows per host. Every window must obtain RTT without further interaction,
respect Retry-After/global batch spacing, then stop requesting. Its `--legacy` mode calibrates
the previous single-retry two-window failure. `ui/source-transaction` runs the actual UI functions
with a deterministic monotonic clock/API fixture: repeated 429 recovery, six-request/30-second
budgets, deadline-aborted fetch, invalid headers, cancellation, stale callbacks/responses and
new-policy isolation. Clock advancement is explicit; passing does not depend on longer sleeps.
`check_notification_sound.cjs`, called by downloader-browser, renders the four actual WebAudio
patterns offline and checks duration/amplitude, toggle labels/state, immediate stop, status-only
notifications, initial/repeated polling silence, controlled visibility-event suppression and
real AudioContext suspension/gesture recovery.
These are scheduling/rendering checks, not physical speaker acceptance.

`test_task_lifecycle` exercises real child pause/stop, FIFO ownership, same-ID resume,
export-failure retry without network, automatic local import and deletion retaining exports/shared
models. Tar.bz2 round-trips include model/environment fixtures and reject links.
Inventory tests verify hash-based complete-file reuse and refetch of corrupted files.
Browser checks include the task-list home, three-step wizard, compact multiselection,
four clickable stages, independent export directory, defaults and light/dark persistence.
Lifecycle regressions interrupt an already-published export before result delivery, restart and
retry the same ID, and check Linux TERM-resistant descendants with both live and exited leaders
while another FIFO job waits. Wheel failure checks preserve individually verified files.
Tar-specific tests cover two distinct environments sharing wheels, duplicates, traversal, extras,
missing members, modified hashes, sparse headers, truncation and manifest bounds.
Keyboard browser checks preserve selected-card focus through rerender/polling. New compatible cards
prefer visible `cuda:0`, otherwise CPU. Direct GPU multiselection submits ordered independent replicas.
Verify independent form drafts, no duplicate profile overwrite, and per-replica live state.
Admin Chromium also edits CPU/index/UUID profiles with simulated GPU discovery and intercepted saves,
checking exact binding preservation, missing/reconnected devices and bilingual errors. Swap indices
between identically named GPUs, verify keyboard focus and drafts, then deselect or add a GPU and
inspect the submitted UUID/index order. Check that opening **Model details** preserves selection,
focus and disclosure state across status refreshes and that both model sections are reachable.
The same regression runs against packaged admin assets; it does not establish GPU inference.

The standalone and owned-service browser journeys also run `check_task_focus.cjs`: controlled HTTP
progress responses drive the real polling timer and replace actual DOM nodes. Assert stage focus,
stage activation, pause/resume, stop/retry, action/task disappearance, list/detail hidden duplicates,
and that settings/parent controls retain focus while progress changes. A changed progress value
must be observed; unchanged-response no-op rendering is not a focus regression check. These
responses are fixtures, not real model transfers. Each journey writes `task-focus.json`.

`scripts/test.py run --python <product-owned-interpreter>` selects an independently prepared runtime
and records its actual version/path. This supports older hosts that cannot execute a container-created
test venv. It does not install missing dependencies or establish native package acceptance.

Built-in downloads: `core/offline-bundles` exercises management-protected preparation/export,
server-local import and identical-content reuse with a real child worker and cached fixture weights.
Exports must survive import, and the embedded API must not offer service shutdown.
`ui/web-administration` checks the embedded page, bilingual navigation, responsive layout,
return to installation, recognition-key denial and cross-origin rejection.
These fixtures do not establish genuine model downloads or inference.

`ui/visual-workspace` exercises the shared settings entry, persisted source defaults, memory-only
proxy credentials, host-locked service target and a real worker's cached-model automatic import
while defaults change. The task source snapshot must remain unchanged. Labelled state fixtures
exercise failed transfer and in-progress import, with indeterminate import progress and five
selectable stages. An isolated Chromium extension calls `chrome.tabs.setZoom` at 80%, 100%, 125%,
150% and 200%, verifies the actual zoom and device pixel ratio, and captures English/Chinese in
light/dark mode. The 360px check uses viewport emulation and is explicitly not browser zoom.
Original screenshots and machine-readable measurements live under `test-results/visual-workspace-*/`.
The check uses its own browser profile and stops its own services; it does not touch a user browser.

For complete downloads, verify distinct prefixes for two models of the same engine, standalone
export followed by destination installation without the original prefixes, embedded auto-import,
restart reuse, corrupt module repair, cancellation/retry and rejection of foreign owners. Test
foreign targets without executing wheels. Fixture wheels exercise installation, not inference.
For CUDA acceptance check the assigned UUID after container masking, execute real recognition
and also check the no-GPU failure path; do not infer GPU success from a CUDA wheel version.

Downloader: `core/downloader-workflow` covers per-model plans, shared-wheel v2/v3 import/reuse,
authentication on all resources, cross-origin rejection, cache ownership and child cancellation.
`ui/downloader-browser` exercises Chromium cart/plan, language retention, desktop/mobile layout,
completion Web Audio oscillator, real fixture export/import, reload and explicit server exit.
The audio check verifies browser scheduling, not a physical speaker. Native acceptance must
exercise the packaged WebUI using private Python. Fixture models/wheels are not real inference.

`test_download_inventory` checks exact byte sums, adapter-specific score equality, native platform
rejection, approved transfer hashes, stale model/dependency caches and supplementary-wheel resolution.
The downloader browser also checks realtime/language filters, file inventories and preparation
invalidation. Real dependency acceptance must prepare the current product wheel online, import into
  a fresh network-disabled service, run pip/import probes, then load actual weights separately.
Use `tests/check_prepared_environment.py --wheelhouse <directory> --engine <recipe>
--output <new-test-results-directory>` inside that network-disabled target for import/install probes.

Approved model transfers also cover product User-Agent retention across HTTP redirects and sanitized
HTTP status/filename errors. Multi-environment exports must preserve the explicit target after
writing the first environment's shared-wheel cache.

Cancellation checks kill a real child holding a task lock, verify that partial model staging is
removed only after it exits, and retain completed exports. Restart checks persist interrupted
statuses/component states, preserve caches and unowned legacy model directories, and skip
cleanup while a worker still holds its lock. Progress snapshots must reach disk before completion.

`test_dependency_inventory` exercises HTTP metadata, dependency backtracking/extras/markers,
bounded Range reads, source-build reuse, changed-content rejection and Torch source/device rules.
The settings tests cover draft/save separation, restart persistence, target locks and failed-save
rollback; the browser checks GB-only cards, dedicated realtime labels, card-based selections and
the full-width item-status page. Check these again with packaged pip 25.0.1.

Run `tests/check_dependency_metadata.py --product-wheel <wheel> --engine <recipe> --output
<test-results-directory>` for online metadata-only cold/hot request and transfer measurements.
Use `--device cuda --torch-source https://download.pytorch.org/whl/cu124` (or cu128) to check that
channel. These results establish resolution, not installation or GPU inference.
Add `--target linux-amd64|linux-arm64|windows-amd64` to resolve for an explicit destination.
Cross-target crcmod regression checks cover Windows-host/Linux-target selection, old native cache
isolation, portable wheel reuse, source hash rejection and no-network closure on all three targets.
Portable wheel staging is also checked near Windows' legacy path-length limit.
For actual upstream code, run `tests/check_crcmod_portable.py --source <crcmod-1.7.tar.gz>
--output <new-test-results-directory>` with product `src` on PYTHONPATH. It verifies the pinned
source, installs the portable wheel without an index, checks CRC-64/XZ and runs the upstream suite.
Run it in a network-disabled target for offline acceptance; fixture tests alone do not establish this.
`tests/check_native_environment.py --product-wheel <wheel> --native-wheel <wheel> --output
<test-results-directory>` performs real native model export/import, no-index installation,
binary probes and HTTP/WS recognition. Its default is the full WenetSpeech catalog ID.
It does not disable the OS network; repeat on a network-disabled target for that claim.
Nonempty recognition/partial results alone do not establish accuracy.

Run `python tests/check_downloader_package.py --package <ZIP>` on the target OS.
It checks the single-platform launcher/runtime/native assets, CLI subcommands, relocated paths containing spaces,
authenticated packaged assets, product-wheel discovery, cart grouping and clean shutdown.
Linux runs on the package architecture in a digest-pinned minimal Ubuntu 18.04 / glibc 2.27
container, independent of the build image; `--linux-image` can select an additional newer baseline.
Repeat with `--host` for direct execution on the current Linux host.
Use `--bind-host 0.0.0.0 --connect-host <host-LAN-IP> --host` to verify the packaged
`--host`/`--port` options and authenticated HTTP through a non-loopback interface.
The default container is network-disabled with system Python and
system CA directories hidden. The actual packaged bootstrap must provide trusted roots without
disabling HTTPS verification. Separately exercise real HTTPS preparation/export on a minimal host;
an offline trust-store probe cannot establish network downloads.
Windows runs the actual CMD launcher with its bundled interpreter; neither check proves real model inference.
Run each of the three ZIPs on its own target; `--arch` can assert the expected Linux architecture.
Check one-submit automatic verification/export and retained verification results, shared-code lookup
in child jobs, stale PYTHONHOME/PYTHONPATH isolation, wheel discovery,
unsupported architectures and missing runtimes. Native asset validation rejects mismatched PE/ELF
architectures and invalid wheel RECORDs. Package tests are separate from model accuracy.
Restarted interrupted tasks must remain stopped with their private staging retained; an explicit
same-ID retry must complete using unchanged cached fixture files in the network-disabled container.
The package check validates manifest-first tar.bz2 membership, lengths and hashes, imports it with
the packaged library, verifies repeat/legacy-ZIP reuse and rejects corrupted tar before publication.
For `tests/check_native.py` under ARM64 QEMU, pass `--startup-timeout 120`; the default is
10 seconds. Record this emulation allowance with the result rather than treating it as native latency.
For real HTTP/WS smoke tests under slow emulation, `tests/check_engines.py --inference-timeout 600`
sets a test-only inference budget and records it in the report. Product defaults remain unchanged;
emulated timings do not establish native ARM64 latency.

Offline bundles: `core` includes `offline-bundles`, covering manifest/checksum failures, unsafe
paths/links, platform mismatch, repeated import, model conflicts, rollback, authenticated HTTP
upload/refresh/commands and actual venv/pip installation with tiny test-only wheels. These wheels
are fixtures, not real engines. The browser suite covers upload/reuse/error, offline installation,
per-model import results and bilingual custom-environment selection. Check both hosts show the
completed file path; test copied file/directory, reload, missing exports and unfinished retries.
Native package acceptance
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
data. For an MSI payload use `python tests/check_windows_service.py --package <MSI>`; add `--model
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

For a Linux Qwen DEB, run `python tests/check_native.py --package <DEB>` for relocated,
read-only startup, packaged web assets, authentication and configuration restart. The container
disables networking and hides `/usr/local`, so the image's system Python cannot satisfy imports.
After preparing Qwen weights/public audio with `tests/check_engines.py`, add
`--model qwen3_asr_06b --runtime-install` to verify offline managed-environment installation and real
CPU HTTP/WS smoke recognition. Reports remain in `test-results/native-*`; these are not accuracy,
CUDA, Windows or live-latency acceptance.
The same command accepts a control-only DEB for console/key lifecycle and restart checks;
it does not establish engine installation or recognition acceptance.

Installer lifecycle is separate: `python tests/check_deb.py --package <DEB>` uses an offline,
disposable container to check dpkg install, enabled systemd unit, HTTP under the service account,
same-version upgrade, conffile/data retention, remove/reinstall and purge. It does not run systemd
as PID 1; systemd start/stop/reboot acceptance requires a systemd test host.
On the isolated Windows VM run `python tests/check_windows_msi.py --package <MSI> --results <test-results/path>`.
It checks actual MSI install, SCM automatic start, HTTP setup, repair, same-version MajorUpgrade to a new program directory,
uninstall and reinstall retaining configuration, authentication and models. It elevates when needed;
it refuses an existing same-name service and uses test-owned state. No models are downloaded.

```bash
python tests/check_container.py --image openlocalasr:test
```

## Result rules

Downloader regressions use local HTTP fixtures for target-specific tags/markers and offline
locked closure, nested vendored wheel metadata, direct/proxy environment isolation and bounded
transfers. Verify that one task completes verification before transfer, emits only one final result,
and does not transfer/package after failed verification. The browser journey covers both hosts,
explicit target saving, adapter selection, automatic continuation, retained verification results,
model/environment SVG icons, task filtering, bilingual/mobile details and independent directories.
Reuse cached wheels and
models for native/package checks; these fixtures do not establish cross-platform model inference.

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

docs/images/linux-health.png: independent Linux amd64 source service/Chrome. windows-health.png: CPU ZIP under isolated Windows 11 amd64 Python 3.12/Edge. Both capture product **1.0**, with new ports/empty model directories, explicitly disabled startup model, real /health, browser zoom 200%. These capture versions do not establish acceptance of current packages.

Both intentionally show unconfigured, distinguishing API liveness/model readiness. No fake ready or real weights. Windows test Python used app-local VC++ DLLs; captures do not certify system runtime installation/inference. Originals/scripts stay in test-results/; public images have no private paths/keys.

Use `tests/functional/check_device_matrix.py --help` for real HTTP/WS and replica checks. Run `cpu`, `single`, a specific GPU, `all`, and a reordered list on reserved cards. `--realtime` measures first text and final latency. Score new predictions for the same 200 recordings and low-volume subset with `tests/functional/score_fleurs.py`; count empty outputs and failures. Verify `/settings` switches only while idle and `/admin` restores saved profiles after restart.
