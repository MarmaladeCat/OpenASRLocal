# OpenLocalASR

**English** | [简体中文](README.zh-CN.md)

**1.0.0** · Local model download, loading, and inference service. Provides model-management HTTP, recognition HTTP, and a DashScope-compatible WebSocket subset. Portal adapts it to the unified client protocol. This is not a desktop recorder or notes application.

[Source on GitHub](https://github.com/MarmaladeCat/OpenASRLocal) · [Service and downloader packages](https://github.com/MarmaladeCat/OpenASRLocal/releases)

On first launch, restrict access to the owner and open `http://127.0.0.1:10095/admin`.
Enter your own management password twice. No password is assigned. Sign in with the same
password after a restart or upgrade.

Online: select cards under **Available models → Available to download**, review network/storage settings, then prepare models and complete environments
as one serial, automatically imported task. Offline: run the standalone task-list downloader on an online
machine, copy its tar.bz2, and import it in **Offline packages**. Use the same product version for the downloader and service, including for ZIP imports.
Both downloaders default to a CUDA target even on a machine without GPUs. Choose CPU for
a CPU package; CPU-only models always get CPU environments. Qwen3-ASR 0.6B uses `qwen3_asr_06b`.
Complete packages install and check a separate CPU/CUDA environment per model on import.
Use **Copy file path** on a completed task if the service can read the archive directly.
Deploy from each model's card with **Automatic**. CUDA-capable models initially select `cuda:0`
when detected. Selecting several GPUs creates independent replicas. The standalone downloader
is an on-demand extraction of the same workflow; it does not require or register a service.

## Documentation

- **Shared service:** [CPU/CUDA, multiple models/replicas, downloads and hotwords](docs/shared-service.md).
- **Administration:** [headless web console and self-contained runtime packages](docs/administration.md).
- **Offline use:** [Windows/Linux keyed downloader WebUI, model cart and conflict-safe dependency packages](docs/offline-packages.md).
- **Download sources:** [mirror presets, backend RTT and WeNet integrity](docs/download-sources.md).
- **Unattended hosting:** [Windows service, Linux systemd and Docker](docs/service-hosting.md).

- **Deploy/use:** [Windows / Linux guide](docs/user-guide.md), with real health-response captures.
- **Integrate:** [recognition/model API](docs/API.md).
- **Design:** [architecture](docs/architecture.md).
- **Develop/deliver:** [development/releases](docs/development.md).
- **Verify:** [testing requirements](docs/testing.md).
- **Compare models:** [FLEURS local-model scores and historical online references](docs/fleurs-200/README.md).
- **Changes:** [1.0.0 release notes](docs/release.md).

Inference environments use Python 3.12. Linux DEB and Windows MSI service installers include private Python; the standalone downloader uses separate Windows amd64, Linux amd64 and Linux arm64 ZIPs. Container variants are also available. Models and optional CPU/CUDA inference environments remain separate. The `/admin` console needs no desktop, Electron or Node on the server.

`/admin` and `/settings` share a bilingual sidebar for status, model selection/settings, access keys
and themes. Environments follow the selected model; independently revocable recognition keys connect Portal.

Service configuration contains no keys.
Deploying loads the model onto selected hardware and measures a short synthetic workload before ready.
Evaluation settings also show FLEURS corpus results with their test date and hardware,
separately from the current deployment's synthetic speed probe. Online references retain their own date.

Models/frameworks/WeNet retain their own licenses; see [third-party notes](third_party/README.md). English/Chinese docs are authored manually. Weights, environments, runtime data, and release packages never enter Git.

## License

Copyright (C) 2026 OpenLocalASR contributors.

Original code/docs use **GNU GPL v3 (`GPL-3.0-only`)**, permitting use, modification, and redistribution, including commercial use, under its terms, without warranty. See [LICENSE](LICENSE). Third-party code/frameworks/weights retain their copyrights/licenses. Provide matching source/build instructions when distributing packages as required by the license.
