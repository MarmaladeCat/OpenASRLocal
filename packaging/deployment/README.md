# OpenLocalASR Docker deployment bundle

**English** | [简体中文](README.zh-CN.md)

Standalone ASR; the standard bundle supplies CPU FunASR, the amd64 `docker-full` bundle also includes CUDA and both WeNet runtimes. Target hosts need Docker/Compose; images and weights ship separately. Verify the architecture in `image.json`.

## Install and start

From the unpacked directory:

```bash
docker load -i image.tar
cp .env.example .env
# Edit .env: your OPENLOCALASR_API_KEY, model directory, ports, etc.
# Download default model; complete existing models are reused.
docker compose run --rm asr openlocalasr-download funasr_sensevoice_small --models-dir /models
docker compose up -d
docker compose ps
docker compose logs -f asr
```

Without the plugin, use docker-compose. First download needs network; offline users set OPENLOCALASR_MODELS_DIR to prepared weights and skip download. Container path remains /models; host data survives recreation.

With `docker-full`, CPU needs no GPU device. For GPU, install a compatible NVIDIA driver and NVIDIA Container Toolkit on the host. Set `OPENLOCALASR_DEVICES=single`, `all`, or a comma-separated list of visible GPU ordinals/UUIDs in `.env`. Start with `docker compose -f compose.yaml -f compose.gpu.yaml up -d`. Select one installed model at `/settings`. Only that ASR model is replicated across the selected cards. Native libtorch decoding and auxiliary CT punctuation stay on CPU.

Empty OPENLOCALASR_MODEL starts management/API only; download/load through model APIs later. Optional punctuation:

```bash
docker compose run --rm asr openlocalasr-download funasr_ct_punc --models-dir /models
```

## Connections and health

- Publishes host 127.0.0.1:10095 by default; set OPENLOCALASR_BIND=0.0.0.0 for external deployment.
- GET /health is public. Docker healthy means API accessible, not recognition ready; require status=ready.
- GET /v1/models uses `Authorization: Bearer <OPENLOCALASR_API_KEY>` to inspect catalog/loading.
- Portal openlocalasr upstream: `ws://<service-host>:10095/api-ws/v1/inference`, matching .env key, funasr_sensevoice_small or actual active model ID.
- Within Portal's container, 127.0.0.1 means Portal itself. Use reachable LocalASR container/host addresses and matching published binding.

## Upgrade and stop

Load new image.tar, retain .env/model directory, update changed image tags, then `docker compose up -d --force-recreate`. Stop with docker compose down; models remain.
