# OpenLocalASR 0.15.0 release notes

**English** | [简体中文](release.zh-CN.md)

Independent shared ASR service **0.15.0**, public protocol v1. Product versions are independent.

## Capabilities

- Windows/Linux standalone downloader WebUI with a keyed startup URL, configurable bind address/port,
  model cart, automatic compatible-environment grouping, shared-wheel collections, progress,
  browser completion beep and explicit shutdown. LocalASR imports multi-environment schema-v2
  collections while retaining schema-v1 compatibility; public HTTP/WS remain v1.

- Local model-directory refresh and copyable download commands; a separate configurable downloader
  prepares model/dependency ZIPs with PyPI/Tsinghua, Hugging Face endpoint and proxy options.
  Settings import validates manifests, targets and SHA-256, reuses identical content and rejects
  model conflicts. Custom wheel environments install offline into fingerprint-isolated venvs and
  can be selected per model. See [offline packages](offline-packages.md).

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
  appearance. Four themes support light/dark/system modes. Model-owned environment/precision options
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

The base delivery targets Windows amd64 and Linux amd64/arm64. Each target has a private-Python
control-service ZIP and a standalone downloader ZIP. Linux additionally has FunASR CPU Docker
deployment archives. Prepare model weights and model-specific environments with the downloader;
the lightweight service ZIP does not include inference engines or weights.

Native ZIP flavors select engine(s), CPU/cu128 and optionally private Python through `--bundle-python`.
Bundled variants launch with `run.sh`/`run.cmd`; wheels-only variants require Python 3.12/install.py.
Linux builds use Python 3.12.10 / Debian 12; glibc 2.36 is the baseline. Windows needs the matching
VC++ runtime. CUDA requires a compatible host driver; container GPU deployments additionally need
device integration. Weights remain separate. See [administration](administration.md).

Release output is flat under `release/0.15.0/`, with packages, bilingual original documentation,
manifest and SHA256SUMS. Retain data/configuration on upgrade and recreate managed environments
when dependencies change. Never copy venvs between machines or operating systems.

## Scope

Unconfigured/installed/library-import/device-discovery states do not imply inference readiness.
CUDA and multi-GPU acceptance require target hardware. AMD/Intel GPU adapters, vLLM native Qwen
streaming, dynamic batching and single-model sharding are not implemented. HTTP file limit remains
60 seconds. Model-specific streaming/hotword limits and verification rules are documented in
[shared service](shared-service.md) and [testing](testing.md).
