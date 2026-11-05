# OpenLocalASR Docker deployment bundle

**English** | [简体中文](README.zh-CN.md)

Standalone CPU ASR with FunASR/SenseVoice dependencies. Target hosts need Docker/Compose, not source, Python, OpenASRSoftwares, or Portal. Images/weights ship separately. Verify image.json architecture: linux/amd64 or linux/arm64.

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

Without the plugin, use docker-compose. First download needs network; offline users set OPENLOCALASR_MODELS_DIR to prepared weights and skip download. Container path remains /models; host data survives recreation. Default image lacks WeNet native libtorch; use the dedicated product WeNet image if needed.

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
