"""Writable service data never lives beside installed Python code."""

import os
from pathlib import Path


def data_directory():
    base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    return Path(os.environ.get("OPENLOCALASR_DATA", base / "openlocalasr")).expanduser()


def models_directory():
    return Path(os.environ.get("OPENLOCALASR_MODELS_DIR", data_directory() / "models")).expanduser()


def binary_path():
    return Path(
        os.environ.get("OPENLOCALASR_BINARY", data_directory() / "engines/websocket_server_main")
    ).expanduser()
