# OpenLocalASR architecture and design

**English** | [简体中文](architecture.zh-CN.md)

LocalASR prepares models/inference; Portal owns unified downstream protocols, accounts, hotwords, and quotas. No Notes tokens, desktop, or microphone access.

## Layers

src/openlocalasr/entrypoints owns CLI/download/startup; api HTTP/WS; application deployments/sessions; domain model/result structures; engines FunASR etc.; runtimes native integration; processing audio/text; storage model directories; foundation product-internal infrastructure.

Weights live in a separate writable directory. Neither runtimes nor weights belong in installed resources. Registration/download differs from activation/loading; liveness differs from ready.

## Models and sessions

Named deployments bind an artifact, engine environment, precision and replica devices. By default you can save several named deployments but only the selected one loads, including after restart. Recognition requests never download or switch models. To keep several models resident on one port, start with `--serving-mode shared` (or `OPENLOCALASR_SERVING_MODE=shared`). Downloads run during preparation, never recognition startup. Browser changes persist atomically before applying; startup restores desired state. See [shared service](shared-service.md).

`application/service.py` is the single deployment/worker lifecycle owner. HTTP and WS use the same recognition lease and connection cleanup; upload or result failure cancels the peer task before releasing admission. Worker creation shares cancellation-safe process ownership for Python and LibTorch.

WS: run-task → task-started → PCM → finish-task → stable results → task-finished. HTTP reuses engine/model constraints. Adapters map preview/final semantics, then Portal converts to client v1 ledger; do not mix protocol names across layers.

## Runtimes and isolation

Packages optionally bundle private Python and selected CPU/CUDA engines, or install offline wheels into a user-provided Python. Managed engine environments are product-owned; local config can select external interpreters. Qwen and other adapters do not depend on whisper.cpp. See [administration](administration.md).

Business uses Bearer keys; health and browser assets are public. Python workers use authenticated ephemeral loopback endpoints with private settings over stdin. Each replica has one slot, bounded admission and isolated session options/cache. Disconnect cleanup retains the slot until native inference ends; draining preserves existing leases. CUDA visibility precedes framework imports. Session hotwords use decoder bias or context prompts according to capabilities; unsupported direct options fail. Portal queries public capabilities and forwards supported terms.

## Verification boundaries

Simulated engines test protocols/cleanup/errors. Real models test finals/accuracy/RTF. Target OS/CPU dependency installation/dynamic linking require separate checks. Images/wheel downloads are not inference acceptance. See [testing](testing.md) and [API](API.md).
