# OpenLocalASR 1.1.0 release notes

**English** | [简体中文](release.zh-CN.md)

Independent shared ASR service **1.1.0**, public protocol v1. Product versions are independent.

**Exit settings** stops the temporary listener, displays a confirmation and closes the local settings window after two seconds. Recognition continues. **Manage themes** starts with a default palette. Import a local theme file, switch palettes or delete imported copies.

Model names, searches and benchmark labels follow the selected interface language in the console and downloader. Model IDs stay the same in both languages. The remote settings link dialog follows the desktop language (Chinese or English).

Native Windows and Linux installations include an on-demand management window. The standalone downloader opens a window by default; `bundle --target` selects Windows x64, Linux x64 or Linux ARM64 independently of the download machine. Source archive verification streams to disk before publishing the file.

Use the [1.1.0 downloader and service](https://github.com/MarmaladeCat/OpenASRLocal/releases) together.
The importer supports ZIP and tar.bz2, but the manifest's product version must match the service.
Re-export older [offline packages](offline-packages.md) with the matching downloader.

## Downloader fixes

Standalone and built-in downloads now default to CUDA, with CPU selection and CPU-only
models supported. New Qwen3-ASR 0.6B downloads offer only `qwen3_asr_06b`. Existing
Transformers profiles, weights and archives keep their own adapter and ID.
The first-run console asks the owner to create and confirm a management password.
Existing installations continue to use their saved password.

Download target validation is field-local and accessible. Draft carts and confirmation inventories
scroll independently; operation feedback is attached to its field/task/action instead of a global
header notice. Both consoles provide a readable bootstrap shell, required-data connection gates,
bounded read-only reconnection and retained drafts/non-live task snapshots. Recovery never replays
submissions. Browser closure leaves queue workers running; explicit standalone quit closes the
service and retains recoverable task state.

Offline packages support both browser upload and administrator-only backend file paths, with
stable snapshots and the existing bounded, transactional validation pipeline. Evaluation table
headers support stable numeric and keyboard sorting, with missing values last.

Large tar.bz2 members report their current filename and bounded byte progress during
compression, rather than leaving the previous member displayed until a whole file finishes.
Permission failures cancel scheduled connection probes and invalidate older successful probes.

Connection deadlines cover complete JSON responses. Manual recovery cancels superseded reads;
automatic visibility/network wake-ups do not clear permission barriers. Authentication epochs
isolate delayed responses and cleanup from a previous login, including upload/error paths.

Model-card downloads first open editable basic/network settings before confirmation.
The sidebar's New task entry resumes the draft, while the main-content three-step wizard has
two connecting arrows. Version, backend RTT and defaults share the sidebar; narrow layouts avoid
overlays. Shared PyPI/HF presets measure once per opening, retain RTT during refresh and use
accessible radio choices with numeric green/yellow/orange/red latency. Notification sound is
a session toggle with distinct, gently faded success/failure/attention/start cues and no progress spam.
Source openings retain the backend limits and recover finite multi-window admission contention
within 30 seconds/six requests, honoring Retry-After. Success stops further requests;
closing, hiding or changing policy cancels the entire transaction.
WeNet uses the migrated ModelScope Git LFS manifest, pinned
revision and SHA-256, with unknown-size and verified-cache recovery support.
See [sources and limits](download-sources.md).

The downloader opens on its task list, with a three-step creation wizard and four clickable
detail stages. Pause/resume, stop, retry and task-private deletion retain valid shared resources.
Tasks automatically export tar.bz2 to their own directories; ZIP imports remain compatible.
Default settings, backend latency, bilingual light/dark controls and state-change audio are available.
LocalASR groups compact available-model cards by local/download/import state, batches downloads
serially with automatic import, and offers local-only model cards plus discovered devices for deployment.
Both interfaces use coordinated light/dark workspaces with distinct navigation, toolbars and status
sections. Service task cards open the full shared progress view, including actual automatic-import
results. Network/storage settings are directly accessible from Available models; service targets
are host-locked, while standalone cross-platform preparation remains available.

Launcher `--help` exposes `--host` beside `--port`, including `--host 0.0.0.0` for all IPv4
interfaces. Wildcard listeners print a usable local keyed URL and explain how to access it over LAN.

Model downloads retain the product User-Agent across redirects in both direct model management
and the shared downloader, including locked/checkpoint, Hugging Face, ModelScope and archive paths.
HTTP status, DNS, TLS, timeout, disk-full and permission failures produce sanitized actionable errors.
Model HTTP 429/503 responses retry up to five times, honoring `Retry-After` within a five-minute
total wait budget (otherwise exponential backoff). Verified preceding files and progress stay
in the active task during retries; both interfaces show a waiting-to-retry state.
Progress is persisted before completion; interrupted tasks recover their state after restart.
Cancellation waits for the worker to exit before removing incomplete task staging, retaining completed
exports and shared caches. The default `LocalASREnv-0.15.0/` directory is retained for upgrade continuity.

## Capabilities

- LocalASR includes the full model/environment downloader in its console, sharing the standalone
  queue and resolver. Completed downloads import directly into the service; offline ZIP upload and
  isolated environment installation remain available. Standalone downloading runs on demand with
  a keyed URL, without service registration; its Linux ZIP supports Ubuntu 18.04 / glibc 2.27+
  using private Python 3.12.10. Download targets retain their separate inference requirements.

- Administration navigation uses font-independent vector icons, including on minimal Linux hosts.

- Downloader navigation selects the destination OS/architecture explicitly, offers direct,
  explicit-proxy and process-proxy modes, and groups model adapter variants on one card.
  Independent task directories and component detail pages support repeated download workflows.
  Wheel metadata parsing accepts vendored nested metadata while validating the top-level distribution.

- Downloader cards distinguish native realtime, segmented inference and punctuation, with language
  filters, named runtimes, Settings-identical FLEURS results and exact model file inventories.
  Model/cart cards show total model size in decimal GB and dedicated realtime badges.
  A single submitted task verifies metadata, retains results and automatically downloads the locked
  inventory. Task filters, stage tracks and separate component progress distinguish verification
  from completed transfers; model and environment SVG icons identify resource types in both hosts.
  FireRed/WeNet frontends and platform-specific WeNet data wheels support managed offline installation.
  Saved download settings select mirrors, HF/PyTorch sources and one target directory for all caches;
  unsaved drafts never change tasks. Non-sensitive preferences persist; proxies are session-only.

- Windows/Linux standalone downloader WebUI with a keyed startup URL, configurable bind address/port,
  model cart, per-model installation, shared-wheel collections, progress,
  browser completion beep and explicit shutdown. LocalASR imports model-bound schema-v3
  collections while retaining v1/v2 compatibility; public HTTP/WS remain v1.

- Separate local-file, task and downloadable-model sections. Per-model deployment cards preserve
  explicit bindings, support multi-GPU replicas and default new compatible profiles to visible
  `cuda:0`. Successful tasks show the actual export path and directory for copying.
- Local model-directory refresh; a separate configurable downloader
  prepares model/dependency ZIPs with PyPI/Tsinghua, Hugging Face endpoint and proxy options.
  Settings import validates manifests, targets and SHA-256, reuses identical content and rejects
  model conflicts. Complete packages install offline and bind checked environments per model.
  See [offline packages](offline-packages.md).

- First-run browser management-password setup, 30-minute memory-only sessions, logout and password
  changes. Configuration is credential-free; a private SQLite database stores salted password hashes
  and recognition-key digests. Legacy digest files migrate automatically.
- Deploy-and-activate loads each replica on its configured hardware and runs one warmup plus three
  timed synthetic inferences before ready. Evaluation settings separate live loading/RTF measurements
  from dated FLEURS corpus results. Local-model comparisons include test hardware and corpus identity;
  historical online profiles retain their separate evaluation date.

- Windows SCM hosting with automatic-start registration, Session 0 operation, graceful stop/restart,
  process-tree ownership and data-preserving removal. Native Linux and Docker use the same application
  and public features; see [service hosting](service-hosting.md).

- Authenticated `/v1/service` describes the active model, readiness and file/realtime capabilities.
  Recognition can omit model selection; optional revision guards reject stale service snapshots before
  inference, while existing named-deployment clients retain their v1 interface.

- Headless service with English/Chinese `/admin`, authenticated management, persistent deployments
  and default selection, model downloads, runtime installation/checks and device/status inspection.
- Shared `/admin` and `/settings` sidebar console: status, model selection/settings, access/keys and
  appearance. Themes support light/dark/system modes. Model-owned environment/precision options
  prevent unrelated engine selection; managed environment installation follows the selected model.
- Named recognition keys for Portal with one-time token display, digest-only persistence, rename,
  disable/re-enable and permanent revocation. Recognition keys cannot administer the service.
- Named multi-model CPU/CUDA deployments; isolated one-session workers, multiple replicas,
  bounded admission and draining. Updates are saved and restored on restart.
- FunASR, faster-whisper/CTranslate2, CPU sherpa-onnx and Qwen-ASR Transformers adapters.
  Qwen uses an independent engine; whisper.cpp is only a design reference.
- One HTTP file and DashScope-style WS contract across engines, immutable finals and capability-aware
  language/hotwords. Portal discovers deployment capabilities and forwards supported unweighted terms.
- Separate model artifacts, control process and inference environments; automatic preparation,
  local-only loading, authenticated loopback workers and explicit readiness.

## Packages

The service ships as `OpenLocalASR_1.1.0_linux_<arch>.deb` (amd64 or arm64) and
`OpenLocalASR_1.1.0_windows_amd64.msi`, with private Python and automatic system service registration.
Installers stop/start the service during upgrades; uninstall retains models, managed environments,
credentials and logs. Linux purge removes the packaged host environment file but retains service data.
See [service hosting](service-hosting.md) for paths and lifecycle commands.

The standalone downloader ships as three independent
`OpenLocalASR-Downloader-only_1.1.0_<os>_<arch>.zip` files: Windows amd64, Linux amd64, Linux arm64.
Each has one launcher, bilingual `README.txt`, and one platform's runtime/native components in `app/`.
Application code/pages share source. Cross-target preparation remains explicit; cross-target WeNet
needs the target data wheel as described in [offline packages](offline-packages.md).
The lightweight service has no inference engine or weights. CPU/CUDA is selected when preparing
model environments. Linux also offers FunASR CPU Docker deployment archives.

Native installer flavors can select engines and CPU/cu128; Python is always bundled.
Linux service builds use Python 3.12.10 / Debian 12; glibc 2.36 is the inference baseline.
The standalone downloader builds Python 3.12.10 on Ubuntu 18.04 for glibc 2.27+ hosts.
Windows needs the matching
VC++ runtime. CUDA requires a compatible host driver; container GPU deployments additionally need
device integration. Weights remain separate. See [administration](administration.md).

Release output is flat under `release/1.1.0/`, with packages, bilingual original documentation,
manifest and SHA256SUMS. Retain data/configuration on upgrade and recreate managed environments
when dependencies change. Never copy venvs between machines or operating systems.

## Scope

Unconfigured/installed/library-import/device-discovery states do not imply inference readiness.
CUDA and multi-GPU acceptance require target hardware. AMD/Intel GPU adapters, vLLM native Qwen
streaming, dynamic batching and single-model sharding are not implemented. HTTP file limit remains
60 seconds. Model-specific streaming/hotword limits and verification rules are documented in
[shared service](shared-service.md) and [testing](testing.md).
