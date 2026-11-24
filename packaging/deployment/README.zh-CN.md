# OpenLocalASR Docker 部署包

[English](README.md) | **简体中文**

可选引擎包在 image.json 记录 engines/torchIndex。CUDA 包附 compose.cuda.yaml，显式选择该文件，设置包含 service.json 的可写目录 OPENLOCALASR_CONFIG_DIR、Key 和模型目录，并在宿主安装 NVIDIA Container Toolkit。按实际可见 GPU/模型大小修改 service.cuda.example.json，省略 python 路径即可使用镜像解释器。安装对应引擎后可使用 service.example.json 的 CPU 多模型配置；默认 FunASR 镜像不包含全部适配器。

独立 CPU 识别服务，包含 FunASR/SenseVoice 推理依赖。目标机器只需要 Docker 与 Compose，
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
访问 `/admin` 创建就绪部署并管理推理环境，`OPENLOCALASR_DATA` 持久化配置与受管环境，容器重建后恢复。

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
  Key 与 `.env` 一致，模型填写就绪部署的对外名称；同时转发鉴权 `/v1/deployments` 供能力发现。
- Portal 在容器中时，`127.0.0.1` 指向 Portal 自己；请使用可达的 LocalASR 容器/宿主机地址，
  并相应调整本包的端口监听地址。

## 升级与停止

升级时加载新 `image.tar`，保留原来的 `.env` 和模型目录；镜像标签变化时更新 `.env`，再运行
`docker compose up -d --force-recreate`。停止使用 `docker compose down`，模型文件仍然保留。

Linux amd64 的 `docker-full` 包内含原生 WeNet 和扩展模型运行时。CPU 使用 `compose.yaml`；GPU 需 NVIDIA Container Toolkit，运行 `docker compose -f compose.yaml -f compose.gpu.yaml up -d`。`OPENLOCALASR_DEVICES` 可设为 `single`、`all` 或可见卡列表。权重单独存放，在 `/settings` 选择已安装模型。
