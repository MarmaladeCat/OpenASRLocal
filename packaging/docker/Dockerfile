FROM python:3.12.10-slim-bookworm
ARG ENGINE=funasr
ARG TORCH_INDEX=cpu
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libsndfile1 ffmpeg libgomp1 && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml LICENSE ./
COPY src ./src
COPY scripts/build-wenet.sh scripts/fetch-wenet-deps.sh scripts/local-env.sh ./scripts/
RUN --mount=type=cache,target=/root/.cache/pip if [ "$ENGINE" != none ]; then pip install torch==2.9.1 torchaudio==2.9.1 --index-url https://download.pytorch.org/whl/${TORCH_INDEX}; fi
RUN --mount=type=cache,target=/root/.cache/pip if [ "$ENGINE" = none ]; then pip install .; else pip install ".[${ENGINE}]"; fi \
    && pip check && pip wheel --no-deps --wheel-dir /opt/openlocalasr/wheels .
ENV OPENLOCALASR_MODELS_DIR=/models OPENLOCALASR_HOST=0.0.0.0 PYTHONDONTWRITEBYTECODE=1 OPENLOCALASR_WHEELHOUSE=/opt/openlocalasr/wheels
EXPOSE 10095
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import json,urllib.request; assert json.load(urllib.request.urlopen('http://127.0.0.1:10095/health', timeout=3))['service'] == 'OpenLocalASR'"
CMD ["python", "-m", "openlocalasr"]
