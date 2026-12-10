FROM ubuntu:18.04@sha256:152dc042452c496007f07ca9127571cb9c29697f42acbfad72324b2bb2e43c98

# Bootstrap HTTPS apt mirrors before Bionic's ca-certificates package is installed.
COPY --from=python:3.12.10-slim-bookworm /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt

# Only the downloader host runtime uses this baseline. Inference targets remain separate.
ARG UBUNTU_MIRROR
RUN if [ -n "$UBUNTU_MIRROR" ]; then \
        sed -i -e "s|http://archive.ubuntu.com/ubuntu|${UBUNTU_MIRROR}|g" \
            -e "s|http://security.ubuntu.com/ubuntu|${UBUNTU_MIRROR}|g" \
            -e "s|http://ports.ubuntu.com/ubuntu-ports|${UBUNTU_MIRROR}|g" /etc/apt/sources.list; \
    fi \
    && apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        build-essential ca-certificates curl xz-utils zlib1g-dev libbz2-dev \
        libffi-dev libssl-dev libsqlite3-dev liblzma-dev libreadline-dev \
        libncursesw5-dev uuid-dev \
    && rm -rf /var/lib/apt/lists/*

# SHA-256 published in python.org's release Sigstore bundle.
RUN curl --fail --location --retry 3 \
        https://www.python.org/ftp/python/3.12.10/Python-3.12.10.tar.xz -o /tmp/python.tar.xz \
    && echo "07ab697474595e06f06647417d3c7fa97ded07afc1a7e4454c5639919b46eaea  /tmp/python.tar.xz" | sha256sum -c - \
    && mkdir /tmp/python \
    && tar -xJf /tmp/python.tar.xz -C /tmp/python --strip-components=1 \
    && cd /tmp/python \
    && ./configure --prefix=/usr/local --enable-shared --with-ensurepip=install \
    && make -j8 \
    && make install \
    && ldconfig \
    && ln -s python3.12 /usr/local/bin/python \
    && python -c "import ssl, sqlite3, bz2, lzma, ctypes, venv; assert ssl.OPENSSL_VERSION_INFO >= (1, 1, 1)" \
    && rm -rf /tmp/python /tmp/python.tar.xz
