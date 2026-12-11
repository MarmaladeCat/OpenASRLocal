# OpenLocalASR

**English** | [简体中文](README.zh-CN.md)

**0.15.1** · Local model download, loading, and inference service. Provides model-management HTTP, recognition HTTP, and a DashScope-compatible WebSocket subset. Portal adapts it to the unified client protocol. This is not a desktop recorder or notes application.

Online: multiselect grey cards in **Available models**, review editable network/storage settings, then prepare models and complete environments
as one serial, automatically imported task. Offline: run the standalone task-list downloader on an online
machine, copy its tar.bz2, and import/install it in **Offline packages** (legacy ZIPs remain supported). The standalone downloader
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
- **Changes:** [0.15.1 release notes](docs/release.md).

Inference environments use Python 3.12. Linux DEB and Windows MSI service installers include private Python; the standalone downloader uses separate Windows amd64, Linux amd64 and Linux arm64 ZIPs. Container variants are also available. Models and optional CPU/CUDA inference environments remain separate. The `/admin` console needs no desktop, Electron or Node on the server.

`/admin` and `/settings` share a bilingual sidebar for status, model selection/settings, access keys
and themes. Environments follow the selected model; independently revocable recognition keys connect Portal.

Initialize the management password in the browser after installation; configuration contains no keys.
Deploying loads the model onto selected hardware and measures a short synthetic workload before ready.
Evaluation settings also show FLEURS corpus results with their test date and hardware,
separately from the current deployment's synthetic speed probe. Online references retain their own date.

Models/frameworks/WeNet retain their own licenses; see [third-party notes](third_party/README.md). English/Chinese docs are authored manually. Weights, environments, runtime data, and release packages never enter Git.

## License

Copyright (C) 2026 OpenLocalASR contributors.

Original code/docs use **GNU GPL v3 (`GPL-3.0-only`)**, permitting use, modification, and redistribution, including commercial use, under its terms, without warranty. See [LICENSE](LICENSE). Third-party code/frameworks/weights retain their copyrights/licenses. Provide matching source/build instructions when distributing packages as required by the license.
