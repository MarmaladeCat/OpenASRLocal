"""A relocatable wheel lock produces a machine-local, never relocated prefix."""

import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

from ..domain.environment_profiles import PROFILES
from ..storage.offline_bundle import canonical, digest_file, safe_name
from .download_workspace import linked


def interpreter(directory):
    directory = Path(directory)
    if os.name == "nt" and (directory / "conda-meta").is_dir():
        return directory / "python.exe"
    return directory / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def providers(directory):
    # Neither package manager is allowed to fetch Python or packages. An offline
    # conda cache may not contain CPython 3.12; the bundled interpreter always can.
    if uv := shutil.which("uv"):
        yield "uv", [uv, "--offline", "--no-config", "venv", "--no-python-downloads",
                     "--python", sys.executable, str(directory)]
    if conda := shutil.which("conda"):
        yield "conda", [conda, "create", "--yes", "--offline", "--copy", "--no-default-packages",
                        "--prefix", str(directory), "python=3.12"]
    yield "venv", [sys.executable, "-I", "-m", "venv", "--without-pip", str(directory)]


@contextmanager
def conda_state(root):
    """Old conda writes ~/.conda/environments.txt even with register_envs disabled."""
    cache = root / ".conda-pkgs"
    # Conda treats these settings as lists and expands environment variables.
    if linked(cache) or any(c in str(root) for c in (os.pathsep, ",", "$", "%")):
        raise RuntimeError("cannot isolate conda state")
    cache.mkdir(mode=0o700, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root, prefix=".conda-home-") as home:
        directory = Path(home)
        config = directory / ".condarc"
        config.write_text("{}\n", encoding="utf-8")
        yield {
            "HOME": home, "USERPROFILE": home, "HOMEDRIVE": directory.drive,
            "HOMEPATH": home[len(directory.drive):],
            "APPDATA": home, "LOCALAPPDATA": home,
            "XDG_CONFIG_HOME": home, "XDG_CACHE_HOME": home, "XDG_DATA_HOME": home,
            "TMPDIR": home, "TEMP": home, "TMP": home,
            "CONDARC": str(config), "CONDA_PKGS_DIRS": str(cache),
            "CONDA_ENVS_PATH": str(directory / "envs"),
        }


def isolated_env(base=None):
    env = {k: v for k, v in (os.environ if base is None else base).items()
           if not k.upper().startswith(("PYTHON", "PIP_", "UV_", "CONDA_", "VIRTUAL_ENV"))
           and k.upper() not in {"__PYVENV_LAUNCHER__", "LD_PRELOAD"}}
    env.update(PIP_CONFIG_FILE=os.devnull, PIP_DISABLE_PIP_VERSION_CHECK="1",
               PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1", PYTHONSAFEPATH="1",
               UV_OFFLINE="1", CONDA_OFFLINE="true", CONDA_NO_PLUGINS="true",
               CONDA_SOLVER="classic", CONDA_REGISTER_ENVS="false")
    if "LD_LIBRARY_PATH" in env:
        # Keep the private Python launcher and NVIDIA Container Toolkit mounts,
        # never the invoking shell's other Python/CUDA framework libraries.
        allowed = {str(Path(sys.base_prefix) / "lib"), "/usr/local/nvidia/lib", "/usr/local/nvidia/lib64"}
        paths = [p for p in env.pop("LD_LIBRARY_PATH").split(os.pathsep) if p.rstrip("/") in allowed]
        if paths:
            env["LD_LIBRARY_PATH"] = os.pathsep.join(paths)
    return env


def diagnostic(text):
    """Bound details exposed in management responses, never pass through a traceback."""
    text = re.sub(r"\x1b\[[0-9;]*m", "", text)
    text = re.sub(r"(?i)(?:https?|file)://\S+", "[URL]", text)
    text = re.sub(r"(?i)\b(?:bearer|authorization|password|passwd|token|secret|api[_-]?key|proxy)"
                  r"\b.*", "[redacted]", text)
    return "\n".join(text.strip().splitlines()[-2:])[-480:]


def atomic_json(path, value):
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(canonical(value))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def prefix_digest(directory):
    """Catch missing, replaced and injected modules (including .pth and native libraries)."""
    site = directory / ("Lib/site-packages" if os.name == "nt" else "lib/python3.12/site-packages")
    if not site.is_dir() or linked(site) or not site.resolve().is_relative_to(directory.resolve()):
        raise ValueError("invalid runtime site-packages")
    digest = hashlib.sha256()
    python = interpreter(directory)
    digest.update(canonical([str(python.resolve()), digest_file(python)]))
    cfg = directory / "pyvenv.cfg"
    if cfg.exists():
        digest.update(cfg.read_bytes())
    for path in sorted(site.rglob("*")):
        if linked(path):
            raise ValueError("linked runtime dependency")
        if path.is_dir() or "__pycache__" in path.parts:
            continue
        if not path.is_file():
            raise ValueError("invalid runtime dependency")
        digest.update(canonical([path.relative_to(site).as_posix(), digest_file(path)]))
    return digest.hexdigest()


def record_for(directory):
    path = directory / "runtime.json"
    if linked(directory) or linked(path):
        return None
    try:
        record = json.loads(path.read_bytes())
        if (safe_name(record["name"]) != directory.name or not interpreter(directory).is_file()
                or record["engine"] not in PROFILES or record["device"] not in {"cpu", "cuda"}
                or record["status"] != "ready"):
            return None
        if "model" in record:
            safe_name(record["model"])
        if "model" in record or "digest" in record or "prefix" in record:
            if (record["prefix"] != str(directory.absolute()) or not re.fullmatch("[0-9a-f]{64}", record["digest"])
                    or record["check"]["imports"] is not True or record["provider"] not in {"uv", "conda", "venv"}):
                return None
        return record
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def verify_record(directory, record):
    if record.get("digest"):
        try:
            if prefix_digest(directory) == record["digest"]:
                return
        except (OSError, ValueError):
            pass
        raise ValueError("runtime integrity check failed; re-import the model package")
