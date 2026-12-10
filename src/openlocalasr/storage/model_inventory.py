"""Exact download inventories, shared by catalogue display and model transfer."""

import hashlib
import json
import re
from pathlib import Path, PurePosixPath
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from .. import __version__
from ..domain.model_registry import ASSETS, CHECKPOINTS
from ..foundation.model_http import open_model_url

MAX_METADATA = 8 * 1024**2


def read_json(url, opener):
    with open_model_url(opener, url, timeout=45) as response:
        data = response.read(MAX_METADATA + 1)
    if len(data) > MAX_METADATA:
        raise ValueError("model file inventory exceeds metadata limit")
    return json.loads(data)


def file_record(name, size, digest, revision=None):
    path = PurePosixPath(name)
    if (not name or path.is_absolute() or ".." in path.parts or str(path) != name
            or any(ord(c) < 32 or c in '\\:<>\"|?*' for c in name)):
        raise ValueError("unsafe model inventory filename")
    if type(size) is not int or size < 0:
        raise ValueError("model inventory is missing an exact byte size")
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", digest):
        raise ValueError("model inventory is missing file integrity metadata")
    return {"path": name, "bytes": size, "digest": digest,
            "algorithm": "sha256" if len(digest) == 64 else "git-sha1",
            **({"revision": revision} if revision else {})}


def summarize(spec, files, kind="files"):
    names = [f["path"].casefold() for f in files]
    if not files or len(names) != len(set(names)) or len(files) > 30000:
        raise ValueError("empty or duplicate model file inventory")
    weights = (".safetensors", ".pt", ".pth", ".pth.tar", ".bin", ".onnx", ".zip")
    return {"model": spec.name, "repository": spec.repository, "revision": spec.revision,
            "kind": kind, "files": files, "download_bytes": sum(f["bytes"] for f in files),
            "weight_bytes": (sum(f["bytes"] for f in files if f["path"].endswith(weights))
                             if kind == "files" else None)}


def pinned_inventory(spec):
    if spec.name in ASSETS:
        lock = ASSETS[spec.name]
        return summarize(spec, [file_record(path, size, digest)
                                for path, (size, digest) in lock["files"].items()])
    path = Path(__file__).parents[1] / "domain/model_files.json"
    if path.is_file():
        item = json.loads(path.read_text(encoding="utf-8")).get(spec.name)
        if item and (item["repository"], item["revision"]) == (spec.repository, spec.revision):
            return item
    return None


def resolve_inventory(spec, hf_endpoint="https://huggingface.co", opener=urlopen, *, refresh=False):
    locked = pinned_inventory(spec) if not refresh or spec.name in ASSETS else None
    if locked:
        return locked
    if spec.runtime == "funasr":
        base = "https://modelscope.cn/api/v1/models/" + quote(spec.repository, safe="/") + "/repo"
        payload = read_json(base + "/files?" + urlencode({"Revision": spec.revision, "Recursive": "true"}), opener)
        if payload.get("Code") != 200:
            raise ValueError("ModelScope could not provide the model file inventory")
        files = []
        for item in payload.get("Data", {}).get("Files", []):
            if item.get("Type") != "blob":
                continue
            path = item.get("Path", "")
            if not path:
                raise ValueError("missing model file path")
            if path.split("/")[0].startswith(".") or path.split("/")[0] in {"fig", "examples"}:
                continue
            if item.get("Mode") not in ("33188", "33261", None):
                raise ValueError("model repository contains a non-regular file")
            files.append(file_record(path, item.get("Size"), item.get("Sha256", ""),
                                     item.get("Revision") or spec.revision))
        return summarize(spec, files)
    if spec.source == "huggingface" or spec.runtime in CHECKPOINTS:
        repo = quote(spec.repository, safe="/")
        payload = read_json(f"{hf_endpoint}/api/models/{repo}/revision/{spec.revision}?blobs=true", opener)
        if payload.get("sha") != spec.revision:
            raise ValueError("model file inventory revision mismatch")
        required = set(spec.files)
        if spec.runtime in CHECKPOINTS:
            required = {*CHECKPOINTS[spec.runtime].files, "model.safetensors"}
        files = []
        for item in payload.get("siblings", []):
            name = item.get("rfilename", "")
            selected = name in required if required else (
                "/" not in name and name.endswith((".json", ".safetensors", ".txt", ".model", ".tiktoken")))
            if selected:
                files.append(file_record(name, item.get("size"),
                                         item.get("lfs", {}).get("sha256") or item.get("blobId", "")))
        if required and required != {f["path"] for f in files}:
            raise ValueError("model file inventory does not contain every required file")
        return summarize(spec, files)
    # WeNet upstream distributes one compressed archive rather than a file API.
    from .model_catalog import TREE_URL
    tree = read_json(TREE_URL, opener)
    item = next((item for item in tree.get("Data", []) if item.get("Key") == spec.name + ".tar.gz"), None)
    if not item or type(item.get("Size")) is not int or item["Size"] <= 0:
        raise ValueError("WeNet archive directory did not provide an exact download size")
    return summarize(spec, [{"path": spec.name + ".tar.gz", "bytes": item["Size"],
                              "modified": item.get("LastModified"), "algorithm": "upstream-archive"}],
                     "archive")


def file_url(spec, record, hf_endpoint):
    if spec.runtime == "funasr":
        return ("https://modelscope.cn/api/v1/models/" + quote(spec.repository, safe="/") +
                "/repo?" + urlencode({"Revision": record.get("revision", spec.revision),
                                      "FilePath": record["path"]}))
    return (f"{hf_endpoint}/{quote(spec.repository, safe='/')}/resolve/"
            f"{quote(spec.revision, safe='')}/{quote(record['path'], safe='/')}")


def transfer_files(spec, inventory, destination, opener, hf_endpoint, progress, *, reuse=False, verify_only=False):
    """Transfer exactly the approved paths, lengths and digests; never re-resolve a branch."""
    destination = Path(destination)
    received = 0
    for record in inventory["files"]:
        verified = file_record(record["path"], record["bytes"], record["digest"], record.get("revision"))
        target = destination / verified["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        digest = (hashlib.sha256() if verified["algorithm"] == "sha256" else
                  hashlib.sha1(f"blob {verified['bytes']}\0".encode()))
        if target.is_symlink():
            raise ValueError("model staging contains a link")
        if reuse and target.is_file():
            cached = digest.copy()
            with target.open("rb") as existing:
                for chunk in iter(lambda: existing.read(1024**2), b""):
                    cached.update(chunk)
            if target.stat().st_size == verified["bytes"] and cached.hexdigest() == verified["digest"]:
                received += verified["bytes"]
                progress(received, inventory["download_bytes"])
                continue
            if verify_only:
                raise ValueError("cached model failed inventory validation")
            target.unlink()
        if verify_only:
            raise ValueError("cached model file is missing")
        request = Request(file_url(spec, verified, hf_endpoint),
                          headers={"User-Agent": "OpenLocalASR/" + __version__})
        try:
            source = opener(request, timeout=90)
        except HTTPError as error:
            # Redirect URLs and response bodies can contain signed credentials.
            error.close()
            if error.code == 429:
                raise ValueError(f"model source rate limited (HTTP 429); retry later: {verified['path']}") from None
            raise ValueError(f"model download failed (HTTP {error.code}): {verified['path']}") from None
        with source, target.open("xb") as out:
            for chunk in iter(lambda: source.read(1024**2), b""):
                if out.tell() + len(chunk) > verified["bytes"]:
                    raise ValueError("model file exceeds its approved size: " + verified["path"])
                out.write(chunk)
                digest.update(chunk)
                received += len(chunk)
                progress(received, inventory["download_bytes"])
        if target.stat().st_size != verified["bytes"] or digest.hexdigest() != verified["digest"]:
            raise ValueError("model file size or checksum differs from the approved inventory: " + verified["path"])
