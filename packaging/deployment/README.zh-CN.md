# OpenLocalASR Docker 部署包

[English](README.md) | **简体中文**

标准包包含 CPU FunASR；amd64 的 `docker-full` 包还包含 CUDA 和两种 WeNet 运行时。目标机器需要 Docker 与 Compose，
无需检出源码、安装 Python、OpenASRSoftwares 或 Portal。镜像与模型权重分开分发。
安装前核对 `image.json` 的 CPU 架构：`linux/amd64` 或 `linux/arm64`。

## 安装和启动

在解压后的本目录执行：

```bash
docker load -i image.tar
cp .env.example .env
# 编辑 .env：设置自己的 OPENLOCALASR_API_KEY，以及模型目录、端口等。

# 下载默认模型；如果指定目录已有完整模型，命令会复用它。
docker compose run --rm asr openlocalasr-download funasr_sensevoice_small --models-dir /models
docker compose up -d
docker compose ps
docker compose logs -f asr
```

没有 Compose 插件时，将 `docker compose` 换成 `docker-compose`。
首次模型下载需要网络；离线部署时，将已有权重目录通过 `OPENLOCALASR_MODELS_DIR` 指定，
跳过下载步骤。容器内部始终使用 `/models`，宿主机目录不随容器重建删除。
`docker-full` 的 CPU 模式不需要 GPU 设备。GPU 模式需要主机装有兼容 NVIDIA 驱动及 NVIDIA Container Toolkit。在 `.env` 中设置 `OPENLOCALASR_DEVICES=single`、`all` 或逗号分隔的可见 GPU 序号/UUID，执行 `docker compose -f compose.yaml -f compose.gpu.yaml up -d`。在 `/settings` 手动选择一个已安装模型；只在选中卡上复制当前活动 ASR。原生 libtorch 识别及辅助 CT 标点使用 CPU。

`OPENLOCALASR_MODEL` 留空可只启动管理/API 服务，再通过模型接口下载、加载模型。
可选标点模型的下载命令为：

```bash
docker compose run --rm asr openlocalasr-download funasr_ct_punc --models-dir /models
```

## 连接与健康状态

- 默认仅发布宿主机 `127.0.0.1:10095`；对外部署时在 `.env` 设置 `OPENLOCALASR_BIND=0.0.0.0`。
- `GET /health` 是无认证状态接口。Docker 健康检查表示 API 可访问，识别还需要 `status=ready`。
- `GET /v1/models` 使用 `Authorization: Bearer <OPENLOCALASR_API_KEY>`，检查模型列表及加载状态。
- Portal 中配置 `openlocalasr` 上游：端点 `ws://<服务地址>:10095/api-ws/v1/inference`，
  Key 与 `.env` 一致，模型填写 `funasr_sensevoice_small`（或实际加载的模型 ID）。
- Portal 在容器中时，`127.0.0.1` 指向 Portal 自己；请使用可达的 LocalASR 容器/宿主机地址，
  并相应调整本包的端口监听地址。

## 升级与停止

升级时加载新 `image.tar`，保留原来的 `.env` 和模型目录；镜像标签变化时更新 `.env`，再运行
`docker compose up -d --force-recreate`。停止使用 `docker compose down`，模型文件仍然保留。
