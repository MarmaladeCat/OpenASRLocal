# OpenLocalASR 0.14.0 版本说明

[English](release.md) | **简体中文**

源码与安装启动统一使用 `OpenASR/localasr` 保存模型、状态及缓存；下载与服务共享默认目录，并提供离线目录准备和迁移命令。

独立本地推理产品版本 **0.14.0**，公开 API v1。全部文档提供英文默认入口及中文链接。没有桌面录音界面。

## 本版能力

- 模型下载、列表、加载与受活动会话约束的切换。
- HTTP 音频推理和 DashScope 兼容 WebSocket 子集。
- FunASR CPU 推理与可选 WeNet 原生运行时集成。
- Bearer 业务认证与公开健康状态，可通过 Portal 接入客户端。

## 包型与文档

Linux amd64/arm64、Windows amd64 的 `*_local.zip` 提供服务、离线 wheels、校验清单、install.py 与 run.py，不含 Python、系统动态库或模型权重。Linux `*_docker.tar.gz` 含 image.tar 和 Compose 配方，模型仍单独下载。

完整人工文档为 `OpenLocalASR_0.14.0_docs.zip`，解压后阅读 README.md、docs/user-guide.md 和 docs/API.md 并切换中文。核对 manifest.json、SHA256SUMS；依赖与权重另遵守各自许可。

## 环境与升级

CPU ZIP 使用 Python 3.12；Windows 需要 x64 VC++ 运行库，Linux 依赖匹配的 glibc、音频和 OpenMP 库。WeNet 不包含在默认 FunASR ZIP 中。保留模型目录与本地配置，升级后重新建立依赖环境，不跨系统复制 venv。

健康为 unconfigured 只表示未激活模型；ready 才能识别。当前不提供会话级个人热词。动态库加载、真实模型、性能和安装包验收需要分别记录，不能用其他平台结果代替。
