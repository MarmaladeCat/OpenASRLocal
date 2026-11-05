# OpenLocalASR architecture and design

**English** | [简体中文](architecture.zh-CN.md)

LocalASR prepares models/inference; Portal owns unified downstream protocols, accounts, hotwords, and quotas. No Notes tokens, desktop, or microphone access.

## Layers

src/openlocalasr/entrypoints owns CLI/download/startup; api HTTP/WS; application models/sessions; domain model/result structures; engines FunASR etc.; runtimes native integration; processing audio/text; storage model directories; foundation product-internal infrastructure.

Weights live in a separate writable directory. Neither runtimes nor weights belong in installed resources. Registration/download differs from activation/loading; liveness differs from ready.

## Models and sessions

Management reports available/installed/active state. Switching is service-wide and rejected during active sessions. Request model must match active model; names are not implicit download requests.

WS: run-task → task-started → PCM → finish-task → stable results → task-finished. HTTP reuses engine/model constraints. Adapters map preview/final semantics, then Portal converts to client v1 ledger; do not mix protocol names across layers.

## Runtimes and isolation

FunASR CPU packages supply pinned/verified wheels. Windows still needs VC++ runtime; Linux audio/OpenMP libraries. WeNet native builds are a separate explicit toolchain with pinned commits/LibTorch, never another product's interpreter as fallback.

Business uses Bearer keys; health is public. This service owns model/download caches. Current sessions lack personal hotword injection; never modify global vocabularies to simulate private per-key hotwords.

## Verification boundaries

Simulated engines test protocols/cleanup/errors. Real models test finals/accuracy/RTF. Target OS/CPU dependency installation/dynamic linking require separate checks. Images/wheel downloads are not inference acceptance. See [testing](testing.md) and [API](API.md).
