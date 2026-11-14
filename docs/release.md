# OpenLocalASR 0.14.0 release notes

**English** | [简体中文](release.zh-CN.md)

Independent inference product **0.14.0**, public API v1, English-first bilingual documentation. No desktop recording UI.

## Capabilities

- Unified `OpenASR/localasr` model/state/cache root for source and installed launches, shared download/service defaults, and an offline data preparation/migration command.

- Model downloads/listing/loading and session-guarded switching.
- HTTP audio inference and DashScope-compatible WS subset.
- FunASR CPU and optional WeNet native integration.
- Bearer business auth/public health; Portal adapts for clients.

## Packages and docs

Linux amd64/arm64 and Windows amd64 local.zip packages contain service/offline wheels/checksums/install.py/run.py, not Python/system libraries/weights. Linux docker.tar.gz contains image.tar/Compose; weights remain separate.

OpenLocalASR_0.14.0_docs.zip contains complete bilingual authored docs. Read README.md, docs/user-guide.md, docs/API.md. Verify manifest.json/SHA256SUMS. Dependencies/weights retain their licenses.

## Environment and upgrades

CPU ZIPs use Python 3.12. Windows needs x64 VC++; Linux matching glibc/audio/OpenMP. Default FunASR ZIP omits WeNet. Retain models/configuration, rebuild dependencies after upgrade; never copy venv across OSs.

unconfigured means no active model; recognition requires ready. No session personal hotwords. Record library loading, real models, performance, package acceptance separately, without substituting another platform's results.
