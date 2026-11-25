"""Writable service data never lives beside installed Python code."""

import os
from pathlib import Path


def data_directory():
    base = (Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "OpenASR"
            if os.name == "nt" else Path("/var/lib/OpenASR"))
    root = Path(os.environ.get("OPENASR_DATA_ROOT", base)).expanduser()
    return Path(os.environ.get("OPENLOCALASR_DATA", root / "localasr")).expanduser()


def models_directory():
    return Path(os.environ.get("OPENLOCALASR_MODELS_DIR", data_directory() / "models")).expanduser()


def configure_caches():
    cache = data_directory() / "cache"
    for variable, name in (("HF_HOME", "huggingface"), ("MODELSCOPE_CACHE", "modelscope"),
                           ("TORCH_HOME", "torch"), ("XDG_CACHE_HOME", "xdg"), ("PIP_CACHE_DIR", "pip")):
        os.environ.setdefault(variable, str(cache / name))


def binary_path():
    return Path(
        os.environ.get("OPENLOCALASR_BINARY", data_directory() / "engines" /
                       ("websocket_server_main.exe" if os.name == "nt" else "websocket_server_main"))
    ).expanduser()
