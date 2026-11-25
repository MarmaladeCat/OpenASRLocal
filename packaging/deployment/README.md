# OpenLocalASR Docker deployment bundle

**English** | [简体中文](README.zh-CN.md)

Standalone CPU ASR with FunASR/SenseVoice dependencies. Target hosts need Docker/Compose, not source, Python, OpenASRSoftwares, or Portal. Images/weights ship separately. Verify image.json architecture: linux/amd64 or linux/arm64.

## Install and start

From the unpacked directory:

```bash
docker load -i image.tar
cp .env.example .env
# Edit .env: model/data directories, ports, etc. No keys belong in configuration.
# Download default model; complete existing models are reused.
docker compose run --rm asr openlocalasr-download funasr_sensevoice_small --models-dir /models
docker compose up -d
docker compose ps
docker compose logs -f asr
```

Without the plugin, use docker-compose. First download needs network; offline users set OPENLOCALASR_MODELS_DIR to prepared weights and skip download. Container path remains /models; host data survives recreation. Open `/admin` to create ready deployments and manage environments. `OPENLOCALASR_DATA` persists configuration and managed runtimes across recreation.

Empty OPENLOCALASR_MODEL starts management/API only; download/load through model APIs later. Optional punctuation:

```bash
docker compose run --rm asr openlocalasr-download funasr_ct_punc --models-dir /models
```

## Connections and health

Optional engine bundles record their engines/torchIndex in image.json. CUDA bundles include
compose.cuda.yaml: select it explicitly, set OPENLOCALASR_CONFIG_DIR to a writable directory containing service.json,
set the API key/model directory, and install NVIDIA Container Toolkit on the host. Adjust
service.cuda.example.json to the visible GPUs/model size; omit python paths to use the image's
interpreter. CPU multi-model configs can use service.example.json when the matching engines
are installed. The default FunASR image does not contain every optional adapter.

- Publishes host 127.0.0.1:10095 by default; set OPENLOCALASR_BIND=0.0.0.0 for external deployment.
- GET /health is public. Docker healthy means API accessible, not recognition ready; require status=ready.
- Open `/admin` to initialize a management password. GET /v1/models uses the resulting management
  Bearer session to inspect catalog/loading. Create a separate recognition key for Portal in the browser.
- Portal openlocalasr upstream: `ws://<service-host>:10095/api-ws/v1/inference`, matching .env key and a ready deployment's public name. Forward authenticated `/v1/deployments` for capability discovery too.
- Within Portal's container, 127.0.0.1 means Portal itself. Use reachable LocalASR container/host addresses and matching published binding.

## Upgrade and stop

Load new image.tar, retain .env/model directory, update changed image tags, then `docker compose up -d --force-recreate`. Stop with docker compose down; models remain.

The Linux amd64 `docker-full` bundle includes native WeNet and the expanded catalog runtime. Use `compose.yaml` for CPU; for GPUs use `docker compose -f compose.yaml -f compose.gpu.yaml up -d` with NVIDIA Container Toolkit. Choose `OPENLOCALASR_DEVICES=single`, `all` or a visible GPU list. Weights are separate. Open `/settings` to select an installed model.
