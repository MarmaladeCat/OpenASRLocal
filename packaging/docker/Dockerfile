FROM python:3.12.10-slim-bookworm
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libsndfile1 ffmpeg && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml LICENSE ./
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/pip pip install torch==2.9.1 torchaudio==2.9.1 --index-url https://download.pytorch.org/whl/cpu
RUN --mount=type=cache,target=/root/.cache/pip pip install '.[funasr]' && python -m openlocalasr.entrypoints.install_firered
ENV OPENLOCALASR_MODELS_DIR=/models OPENLOCALASR_HOST=0.0.0.0 PYTHONDONTWRITEBYTECODE=1
EXPOSE 10095
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import json,urllib.request; assert json.load(urllib.request.urlopen('http://127.0.0.1:10095/health', timeout=3))['service'] == 'OpenLocalASR'"
CMD ["python", "-m", "openlocalasr"]
