# OpenLocalASR

**English** | [简体中文](README.zh-CN.md)

**0.14.0** · Local model download, loading, and inference service. Provides model-management HTTP, recognition HTTP, and a DashScope-compatible WebSocket subset. Portal adapts it to the unified client protocol. This is not a desktop recorder or notes application.

## Documentation

- **Deploy/use:** [Windows / Linux guide](docs/user-guide.md), with real health-response captures.
- **Integrate:** [recognition/model API](docs/API.md).
- **Design:** [architecture](docs/architecture.md).
- **Develop/deliver:** [development/releases](docs/development.md).
- **Verify:** [testing requirements](docs/testing.md).
- **Changes:** [0.14.0 release notes](docs/release.md).

Real CPU inference/offline dependencies use Python 3.12. Local ZIPs include neither Python nor model weights; Docker includes runtime but models remain separate. No Electron/Node/other-product sources are needed.

Models/frameworks/WeNet retain their own licenses; see [third-party notes](third_party/README.md). English/Chinese docs are authored manually. Weights, environments, runtime data, and release packages never enter Git.

## License

Copyright (C) 2026 OpenLocalASR contributors.

Original code/docs use **GNU GPL v3 (`GPL-3.0-only`)**, permitting use, modification, and redistribution, including commercial use, under its terms, without warranty. See [LICENSE](LICENSE). Third-party code/frameworks/weights retain their copyrights/licenses. Provide matching source/build instructions when distributing packages as required by the license.
