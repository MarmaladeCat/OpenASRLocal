"""Validated downloader preferences and target-owned transient directories."""

import os
from pathlib import Path

from ..domain.environment_profiles import PROFILES
from ..entrypoints.offline_cli import endpoint
from ..storage.offline_bundle import validate_recipe
from .download_sources import HF_SOURCES, PYPI_SOURCES
from .download_target import download_target

MIRRORS = {key: row[2] for key, row in PYPI_SOURCES.items()}
TORCH_SOURCES = {"auto": "", **{key: "https://download.pytorch.org/whl/" + key
                               for key in ("cpu", "cu124", "cu128")}}


def preferences(body, root, validate_network):
    allowed = {"network", "mirror", "hf_source", "torch_source", "recipes", "work_directory", "target", "export_directory"}
    if not isinstance(body, dict) or set(body) - allowed:
        raise ValueError("invalid downloader preferences")
    network = validate_network(body.get("network", {}))
    mirror = body.get("mirror", "official")
    hf_source = body.get("hf_source", "official")
    torch_source = body.get("torch_source", "auto")
    if mirror not in {*MIRRORS, "custom"} or hf_source not in {*HF_SOURCES, "custom"}:
        raise ValueError("invalid package mirror or Hugging Face source")
    if torch_source not in {*TORCH_SOURCES, "custom"}:
        raise ValueError("invalid PyTorch source")
    network["index_url"] = MIRRORS.get(mirror, network["index_url"])
    if hf_source in HF_SOURCES:
        network["hf_endpoint"] = HF_SOURCES[hf_source][2]
    network["torch_index"] = TORCH_SOURCES.get(torch_source, network["torch_index"])
    if torch_source == "custom":
        network["torch_index"] = endpoint(network["torch_index"])
    recipes = body.get("recipes", {})
    if not isinstance(recipes, dict) or set(recipes) - set(PROFILES):
        raise ValueError("unknown environment recipe")
    for engine, overrides in recipes.items():
        if not isinstance(overrides, dict) or set(overrides) - {"requirements", "constraints"}:
            raise ValueError("recipe customization accepts requirements and constraints only")
        validate_recipe({"engine": engine, "device": "cpu", **overrides})
    directory = body.get("work_directory", str(root))
    if not isinstance(directory, str) or not directory.strip() or "\0" in directory:
        raise ValueError("provide a writable download target directory")
    path = Path(directory).expanduser()
    if not path.is_absolute():
        raise ValueError("download target directory must be absolute")
    target = body.get("target")
    if target is not None:
        target = download_target(target)
    export = Path(body.get("export_directory") or path).expanduser()
    if not export.is_absolute():
        raise ValueError("export directory must be absolute")
    return {"mirror": mirror, "hf_source": hf_source, "torch_source": torch_source, "target": target,
            "network": network, "recipes": recipes, "work_directory": str(path.resolve()),
            "export_directory": str(export.resolve())}


def cache_environment(root):
    root = Path(root).resolve()
    folders = {"TMP": "tmp", "TEMP": "tmp", "TMPDIR": "tmp", "PIP_CACHE_DIR": "pip-cache",
               "HF_HOME": "hub-cache", "HUGGINGFACE_HUB_CACHE": "hub-cache/hub",
               "HF_HUB_CACHE": "hub-cache/hub", "TRANSFORMERS_CACHE": "hub-cache/transformers",
               "TORCH_HOME": "torch-cache", "XDG_CACHE_HOME": "cache",
               "UV_CACHE_DIR": "uv-cache", "NUMBA_CACHE_DIR": "numba-cache"}
    result = {}
    for variable, relative in folders.items():
        path = root / relative
        path.mkdir(parents=True, exist_ok=True)
        result[variable] = str(path)
    return {**os.environ, **result, "PYTHONDONTWRITEBYTECODE": "1"}
