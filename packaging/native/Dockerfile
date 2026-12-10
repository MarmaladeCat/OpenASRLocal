FROM python:3.12.10-slim-bookworm
ARG DEBIAN_MIRROR=http://deb.debian.org
RUN sed -i "s|http://deb.debian.org|${DEBIAN_MIRROR}|g" /etc/apt/sources.list.d/debian.sources \
    && apt-get update && apt-get install -y --no-install-recommends libgomp1 libsndfile1 libstdc++6 \
    && rm -rf /var/lib/apt/lists/*
