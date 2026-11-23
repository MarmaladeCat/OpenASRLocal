FROM python:3.12.10-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 libsndfile1 libstdc++6 \
    && rm -rf /var/lib/apt/lists/*
