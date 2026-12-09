"""Keep packaged HTTPS usable on minimal hosts without replacing configured trust."""
import os
import ssl


def configure_certificates():
    if os.environ.get("SSL_CERT_FILE") or os.environ.get("SSL_CERT_DIR"):
        return
    if ssl.create_default_context().cert_store_stats()["x509_ca"]:
        return
    # Private runtimes already carry pinned pip and its licensed Mozilla CA bundle.
    # Load it before publishing the path, so a damaged package fails verification.
    from pip._vendor import certifi

    path = certifi.where()
    ssl.create_default_context(cafile=path)
    os.environ["SSL_CERT_FILE"] = path
