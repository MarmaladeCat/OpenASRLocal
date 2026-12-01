"""Select and validate one target's native assets for a standalone downloader."""

import base64
import csv
import hashlib
import io
import json
import shutil
import zipfile
from pathlib import Path

import release


def wheel_content(data):
    with zipfile.ZipFile(io.BytesIO(data)) as wheel:
        files = {name: wheel.read(name) for name in wheel.namelist() if not name.endswith("/")}
    records = [name for name in files if len(Path(name).parts) == 2 and name.endswith(".dist-info/RECORD")]
    if len(records) != 1:
        raise ValueError("Expected one top-level wheel RECORD")
    record = records[0]
    listed = set()
    for name, digest, size in csv.reader(io.StringIO(files[record].decode())):
        listed.add(name)
        if name == record and not digest:
            continue
        expected = "sha256=" + base64.urlsafe_b64encode(hashlib.sha256(files[name]).digest()).decode().rstrip("=")
        if digest != expected or int(size) != len(files[name]):
            raise ValueError("Invalid wheel RECORD: " + name)
    if listed != set(files):
        raise ValueError("Wheel has unrecorded files")
    return files


def native_asset(path, system, arch):
    files = wheel_content(path.read_bytes())
    prefix = "openlocalasr_wenet_native/"
    provenance = json.loads(files[prefix + "provenance.json"])
    expected = {"os": "win32" if system == "windows" else "linux",
                "arch": "x86_64" if arch == "amd64" else "aarch64"}
    if any(provenance["platform"].get(key) != value for key, value in expected.items()):
        raise ValueError("Native wheel target mismatch")
    if provenance["revision"] != "d17059667d6afe0680d19b3a4948ab825ef25105":
        raise ValueError("Native wheel source revision mismatch")
    binary = "websocket_server_main.exe" if system == "windows" else "websocket_server_main"
    data = files[prefix + binary]
    if system == "windows":
        offset = int.from_bytes(data[60:64], "little")
        if data[:2] != b"MZ" or data[offset:offset + 6] != b"PE\0\0\x64\x86":
            raise ValueError("Native Windows executable architecture mismatch")
    elif data[:6] != b"\x7fELF\x02\x01" or int.from_bytes(data[18:20], "little") != (
        62 if arch == "amd64" else 183
    ):
        raise ValueError("Native Linux executable architecture mismatch")
    if not any(name.startswith(prefix + "licenses/") for name in files):
        raise ValueError("Native wheel is missing its licenses")
    return {"file": path.name, "sha256": release.digest(path), "bytes": path.stat().st_size,
            "platform": system, "architecture": arch, "revision": provenance["revision"]}


def cached_native(system, arch, supplied=None):
    """Preserve separately built, revision-verified native data across source rebuilds."""
    cache = release.ROOT / ".cache/build/native-assets" / system / arch
    candidates = ([Path(supplied)] if supplied else
                  list((release.ROOT / ".cache/build/artifacts" / system / arch / "wenet-native").glob("*.whl"))
                  or list(cache.glob("*.whl")))
    if len(candidates) != 1:
        raise ValueError("Build a target WeNet wheel first or pass --native-wheel <target-wheel>")
    source = candidates[0]
    native_asset(source, system, arch)
    cache.mkdir(parents=True, exist_ok=True)
    target = cache / source.name
    if source.resolve() != target.resolve():
        temporary = target.with_suffix(".tmp")
        shutil.copy2(source, temporary)
        temporary.replace(target)
    return target
