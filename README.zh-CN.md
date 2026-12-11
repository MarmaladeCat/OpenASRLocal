# OpenLocalASR

[English](README.md) | **简体中文**

联网时，在“可用模型”多选灰卡，先确认可编辑的网络/存储设置，再提交模型与完整环境的串行任务，完成后自动导入本机。
离线时，在联网机器运行以任务列表为首页的独立下载器，将生成的 tar.bz2 拷贝到目标机器，
在“离线导入包”导入、安装；仍兼容旧版 ZIP。
独立下载器是同一下载流程的独立运行入口，无需安装或注册常驻服务。

**0.15.1** · 本地模型下载、加载与推理服务。提供模型管理 HTTP API、HTTP 识别与 DashScope 兼容 WebSocket 子集；Portal 将其适配成统一客户端协议。它不是桌面录音或笔记软件。

## 文档导航

- **共享服务**：[CPU/CUDA、多模型副本、自动下载与会话热词](docs/shared-service.zh-CN.md)。
- **网页管理**：[无桌面管理与自包含运行环境包](docs/administration.zh-CN.md)。
- **离线使用**：[Windows/Linux 带 key 下载器 WebUI、模型购物车与防冲突依赖包](docs/offline-packages.zh-CN.md)。
- **下载来源**：[镜像预置、后端 RTT 及 WeNet 完整性](docs/download-sources.zh-CN.md)。
- **无人值守**：[Windows 服务、Linux systemd 与 Docker](docs/service-hosting.zh-CN.md)。

- **部署和使用**：[Windows / Linux 手册](docs/user-guide.zh-CN.md)，包含真实健康查询截图。
- **服务对接**：[识别与模型 API](docs/API.zh-CN.md)。
- **内部设计**：[架构说明](docs/architecture.zh-CN.md)。
- **开发交付**：[开发与发布](docs/development.zh-CN.md)。
- **验证标准**：[测试环境与约束](docs/testing.zh-CN.md)。
- **模型对比**：[本地模型 FLEURS 评分与历史在线参考](docs/fleurs-200/README.zh-CN.md)。
- **版本变化**：[0.15.1 版本说明](docs/release.zh-CN.md)。

推理环境使用 Python 3.12；Linux DEB、Windows MSI 服务安装器自带 Python，独立下载器分别提供 Windows amd64、Linux amd64 和 Linux arm64 ZIP，也提供容器变体。模型与可选 CPU/CUDA 推理环境单独准备。`/admin` 网页管理无需服务器桌面、Electron 或 Node.js。

`/admin` 与 `/settings` 共用双语侧边栏，提供状态、模型选择/设置、接入 Key 及主题。
推理环境跟随模型，使用可独立撤销的识别 Key 接入 Portal。

模型、框架与 WeNet 等资源遵循各自许可证，见 [第三方说明](third_party/README.zh-CN.md)。文档人工维护；模型权重、环境、运行数据与发布包均不提交 Git。

安装后在网页初始化管理密码，配置不放 Key。部署实际加载模型到所选硬件，完成短时合成测速后就绪。
评估设置展示带测试日期和硬件说明的 FLEURS 语料集实测结果，与当前部署的合成测速分开。
历史在线参考保留独立测试日期。

## 许可证

Copyright (C) 2026 OpenLocalASR contributors.

原创代码与文档按 **GNU GPL v3（GPL-3.0-only）** 授权，允许在该许可条件下使用、修改和再分发，包括商业用途；不提供担保。完整条款见 [LICENSE](LICENSE)。第三方代码、框架与模型权重保留各自版权和许可。分发软件包时应提供与其对应的源码和构建说明。
