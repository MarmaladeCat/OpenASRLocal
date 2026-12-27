"""Resolve wheels from index/PEP 658 metadata without transferring large binaries.

The downloader already requires pip. Use its bundled packaging/resolvelib pair so
candidate semantics match the resolver shipped with the private Python runtime.
"""

import gzip
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from dataclasses import dataclass
from email.parser import BytesParser
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import URLError
from urllib.parse import parse_qs, unquote, urldefrag, urljoin, urlsplit
from urllib.request import Request, url2pathname

from pip._vendor.packaging.markers import default_environment
from pip._vendor.packaging.requirements import Requirement
from pip._vendor.packaging.specifiers import SpecifierSet
from pip._vendor.packaging.tags import sys_tags
from pip._vendor.packaging.utils import (
    canonicalize_name,
    parse_sdist_filename,
    parse_wheel_filename,
)
from pip._vendor.packaging.version import Version
from pip._vendor.resolvelib import BaseReporter, Resolver
from pip._vendor.resolvelib.providers import AbstractProvider
from pip._vendor.resolvelib.resolvers import ResolutionImpossible

from ..application.download_target import network_environment, target_markers, target_tags
from ..application.downloader_settings import cache_environment
from ..domain.environment_profiles import PROFILES, torch_requirements
from ..storage.offline_bundle import canonical, digest_file

LIMIT = 16 * 1024**2
SOURCE_LIMIT = 64 * 1024**2


def local_path(url):
    parts = urlsplit(url)
    return Path(url2pathname(("//" + parts.netloc if parts.netloc else "") + parts.path))


def foreign_source_target(target):
    """Whether a host-native build cannot establish the selected target baseline."""
    if not target:
        return False
    from ..storage.offline_bundle import target_platform
    host = target_platform()
    foreign = any(target[k] != host[k] for k in ("os", "arch"))
    if target["os"] == host["os"] == "linux":
        foreign = foreign or host["libc"][0] != target["libc"][0] or (
            Version(host["libc"][1] or "0") > Version(target["libc"][1] or "0"))
    return foreign


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.files = []

    def handle_starttag(self, tag, attrs):
        item = dict(attrs)
        if tag == "a" and "href" in item:
            url, fragment = urldefrag(item["href"])
            self.files.append({
                "filename": unquote(urlsplit(url).path.rsplit("/", 1)[-1]), "url": url,
                "hashes": {k: v[0] for k, v in parse_qs(fragment).items()},
                "requires-python": item.get("data-requires-python"),
                "yanked": "data-yanked" in item,
                "core-metadata": item.get("data-core-metadata", item.get("data-dist-info-metadata")),
            })


class RemoteWheel(io.RawIOBase):
    """A bounded seekable ZIP view; never accept a server ignoring Range."""
    def __init__(self, url, size, opener):
        self.url, self.size, self.opener = url, size, opener
        self.position = self.transferred = 0

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=0):
        self.position = offset + (self.position if whence == 1 else self.size if whence == 2 else 0)
        if self.position < 0:
            raise ValueError("invalid wheel metadata offset")
        return self.position

    def read(self, count=-1):
        count = min(self.size - self.position, count if count >= 0 else self.size)
        if count <= 0:
            return b""
        if self.transferred + count > LIMIT:
            raise ValueError("wheel metadata exceeds bounded verification transfer")
        end = self.position + count - 1
        with self.opener(Request(self.url, headers={
            "Range": f"bytes={self.position}-{end}", "Accept-Encoding": "identity",
        }), timeout=45) as response:
            if response.status != 206 or response.headers.get("Content-Range") != (
                f"bytes {self.position}-{end}/{self.size}"
            ):
                raise ValueError("package host does not provide ranged wheel metadata")
            data = response.read(count + 1)
        if len(data) != count:
            raise ValueError("incomplete wheel metadata range")
        self.position += count
        self.transferred += count
        return data


def wheel_metadata(archive, filename=None):
    names = [name for name in archive.namelist()
             if name.count("/") == 1 and name.endswith(".dist-info/METADATA")]
    filename = filename or Path(str(archive.filename or "remote wheel")).name
    if len(names) != 1:
        raise ValueError(f"{filename}: invalid wheel metadata: expected one top-level METADATA, found {len(names)}")
    if archive.getinfo(names[0]).file_size > LIMIT:
        raise ValueError(f"{filename}: wheel metadata exceeds verification limit")
    return archive.read(names[0])


@dataclass(frozen=True)
class Candidate:
    name: str
    version: Version
    extras: frozenset
    key: str


class Inventory(AbstractProvider):
    def __init__(self, root, opener, settings, recipe, product, progress):
        self.root, self.opener, self.settings, self.recipe = Path(root), opener, settings, recipe
        self.progress = progress
        self.records, self.metadata, self.indices = {}, {}, {}
        self.pending = {}
        self.offline = False
        self.pool = ThreadPoolExecutor(max_workers=4)
        target = settings.get("target")
        self.tags = {tag: index for index, tag in enumerate(target_tags(target) if target else sys_tags())}
        self.markers = target_markers(target) if target else default_environment()
        self.constraints = {}
        for text in recipe["constraints"]:
            req = Requirement(text)
            self.constraints.setdefault(canonicalize_name(req.name), []).append(req.specifier)
        self.product = Path(product).resolve()
        with zipfile.ZipFile(self.product) as archive:
            data = wheel_metadata(archive)
        self.add_local(self.product, data)

    def add_local(self, path, metadata=None):
        path = Path(path)
        name, version, _, tags = parse_wheel_filename(path.name)
        if not set(tags).intersection(self.tags):
            raise ValueError(path.name + ": wheel does not match the selected target")
        key = path.as_uri()
        self.records[key] = {"path": path.name, "name": name, "version": str(version),
                             "bytes": path.stat().st_size, "sha256": digest_file(path), "url": key}
        if metadata is None:
            with zipfile.ZipFile(path) as archive:
                metadata = wheel_metadata(archive)
        parsed = BytesParser().parsebytes(metadata)
        if (canonicalize_name(parsed["Name"] or "") != name
                or not parsed["Version"] or Version(parsed["Version"]) != version):
            raise ValueError(path.name + ": package core metadata identity mismatch")
        self.metadata[key] = parsed
        return key

    def read(self, request, limit=LIMIT):
        request = Request(request) if isinstance(request, str) else request
        request.add_header("Accept-Encoding", "gzip")
        for attempt in range(3):
            try:
                with self.opener(request, timeout=20) as response:
                    data = response.read(limit + 1)
                    compressed = response.headers.get("Content-Encoding") == "gzip"
                break
            except (OSError, URLError):
                if attempt == 2:
                    raise
        if compressed:
            with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
                data = stream.read(limit + 1)
        if len(data) > limit:
            raise ValueError("package metadata exceeds verification transfer limit")
        return data

    def prime(self, name):
        if self.offline:
            return
        if name != "openlocalasr" and name not in self.pending:
            self.pending[name] = self.pool.submit(self.fetch_index, name)

    def index(self, name):
        if self.offline:
            return self.indices.get(name, [])
        self.prime(name)
        return self.pending[name].result()

    def fetch_index(self, name):
        if name in self.indices:
            return self.indices[name]
        torch = name in {"torch", "torchaudio"}
        source = (self.settings["torch_index"] or "https://download.pytorch.org/whl/" +
                  ("cpu" if self.recipe["device"] == "cpu" else "cu128")) if torch else self.settings["index_url"]
        url = source.rstrip("/") + "/" + name + "/"
        self.progress(name=name, version="", state="checking", bytes=None)
        cache = self.root / "metadata-cache" / (hashlib.sha256(url.encode()).hexdigest() + ".json")
        payload = None
        if cache.exists() and time.time() - cache.stat().st_mtime < 900:
            payload = json.loads(cache.read_text())
        if payload is None:
            data = self.read(Request(url, headers={"Accept":
                "application/vnd.pypi.simple.v1+json, text/html;q=0.1"}))
            try:
                payload = json.loads(data)["files"]
            except (ValueError, KeyError, TypeError):
                parser = Links()
                parser.feed(data.decode("utf-8"))
                payload = parser.files
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_bytes(canonical(payload))
        files = []
        for item in payload:
            filename = item["filename"]
            try:
                if filename.endswith(".whl"):
                    package, version, _, tags = parse_wheel_filename(filename)
                    rank = min((self.tags[tag] for tag in tags if tag in self.tags), default=None)
                    if rank is None:
                        continue
                else:
                    package, version = parse_sdist_filename(filename)
                    rank = len(self.tags) + 1
                if canonicalize_name(package) != name or item.get("yanked"):
                    continue
                if item.get("requires-python") and not SpecifierSet(item["requires-python"]).contains(
                    self.markers["python_full_version"], prereleases=True
                ):
                    continue
                address = urljoin(url, item["url"])
                parsed = urlsplit(address)
                if parsed.scheme not in {"https", "http"} or parsed.username or parsed.password:
                    raise ValueError("index contains an unsafe package URL")
                self.records[address] = {"path": filename, "name": name, "version": str(version),
                                         "bytes": item.get("size"), "sha256": item.get("hashes", {}).get("sha256"),
                                         "url": address, "metadata": item.get("core-metadata",
                                                                            item.get("dist-info-metadata"))}
                files.append((version, rank, address))
            except (ValueError, TypeError):
                continue
        files.sort(key=lambda item: (item[0], -item[1]), reverse=True)
        self.indices[name] = files
        return files

    def identify(self, requirement_or_candidate):
        item = requirement_or_candidate
        return canonicalize_name(item.name) + ("[" + ",".join(sorted(item.extras)) + "]" if item.extras else "")

    def get_preference(self, identifier, resolutions, candidates, information, backtrack_causes):
        pinned = any(any(spec.operator in {"==", "==="} for spec in info.requirement.specifier)
                     for info in information[identifier])
        return (0 if identifier.startswith("openlocalasr") else 1 if pinned else 2, identifier)

    def find_matches(self, identifier, requirements, incompatibilities):
        requested = list(requirements[identifier])
        first = requested[0]
        name = canonicalize_name(first.name)
        extras = frozenset(first.extras)
        excluded = set(incompatibilities[identifier])
        if name == "openlocalasr":
            entries = [(Version(self.records[self.product.as_uri()]["version"]), 0, self.product.as_uri())]
        else:
            entries = self.index(name)
        for version, _, key in entries:
            candidate = Candidate(name, version, extras, key)
            if candidate not in excluded and all(self.is_satisfied_by(req, candidate) for req in requested):
                yield candidate

    def is_satisfied_by(self, requirement, candidate):
        return (canonicalize_name(requirement.name) == candidate.name
                and requirement.extras <= candidate.extras
                and requirement.specifier.contains(candidate.version)
                and all(rule.contains(candidate.version) for rule in self.constraints.get(candidate.name, [])))

    def size(self, record):
        if type(record["bytes"]) is not int:
            path = self.root / "metadata-cache" / (hashlib.sha256(canonical(
                [record["url"], record.get("sha256")])).hexdigest() + ".size.json")
            if path.exists() and time.time() - path.stat().st_mtime < 900:
                record["bytes"] = json.loads(path.read_text())
            else:
                with self.opener(Request(record["url"], method="HEAD",
                                         headers={"Accept-Encoding": "identity"}), timeout=20) as response:
                    record["bytes"] = int(response.headers["Content-Length"])
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(canonical(record["bytes"]))
        if record["bytes"] <= 0:
            raise ValueError("package host did not provide a file size")
        return record["bytes"]

    def get_metadata(self, candidate):
        key = candidate.key
        if key in self.metadata:
            return self.metadata[key]
        record = self.records[key]
        self.progress(name=candidate.name, version=str(candidate.version), state="checking", bytes=record["bytes"])
        size = self.size(record)
        cache = self.root / "metadata-cache" / (hashlib.sha256(
            canonical([key, record["sha256"], size])).hexdigest() + ".metadata")
        if cache.is_file():
            data = cache.read_bytes()
        elif record["path"].endswith(".whl"):
            declared = record.get("metadata")
            if declared:
                data = self.read(key + ".metadata")
                digest = declared.get("sha256") if isinstance(declared, dict) else (
                    declared.removeprefix("sha256=") if str(declared).startswith("sha256=") else None)
                if digest and hashlib.sha256(data).hexdigest() != digest:
                    raise ValueError("package core metadata checksum mismatch")
            else:
                try:
                    with zipfile.ZipFile(RemoteWheel(key, size, self.opener)) as archive:
                        data = wheel_metadata(archive, record["path"])
                except (ValueError, OSError, zipfile.BadZipFile):
                    if size > LIMIT:
                        raise ValueError(candidate.name + ": host has no metadata/Range support; "
                                         "choose an index with PEP 658 metadata") from None
                    path = self.fetch_small(record)
                    with zipfile.ZipFile(path) as archive:
                        data = wheel_metadata(archive)
        else:
            self.progress(name=candidate.name, version=str(candidate.version), state="building", bytes=size)
            source = self.fetch_small(record, limit=SOURCE_LIMIT)
            foreign = foreign_source_target(self.settings.get("target"))
            portable_crcmod = foreign and candidate.name == "crcmod" and candidate.version == Version("1.7")
            # Separate the vetted portable recipe from old host-native build caches.
            output = source.parent / ("built-crcmod-python-v1" if portable_crcmod else "built")
            output.mkdir(exist_ok=True)
            receipt = output / "receipt.json"
            reused = False
            if receipt.is_file():
                saved = json.loads(receipt.read_text())
                built_path = output / saved["file"]
                if (Path(saved["file"]).name != saved["file"]
                        or not built_path.is_file()
                        or digest_file(built_path) != saved["sha256"]
                        or digest_file(source) != saved["source_sha256"]):
                    raise ValueError(candidate.name + ": cached source build changed")
                _, _, _, tags = parse_wheel_filename(built_path.name)
                reused = bool(set(tags).intersection(self.tags))
            env = network_environment(cache_environment(self.root), self.settings)
            command = [sys.executable, "-m", "pip", "--isolated", "--cache-dir",
                       str(self.root / "pip-cache"), "wheel", "--no-deps", "--wheel-dir", str(output),
                       "--index-url", self.settings["index_url"], str(source)]
            if not reused and portable_crcmod:
                from .source_wheels import crcmod_wheel
                built_path = crcmod_wheel(source, output)
            elif not reused:
                result = subprocess.run(command, env=env, stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, timeout=300)
                wheels = list(output.glob("*.whl"))
                if result.returncode or len(wheels) != 1:
                    diagnostic = result.stdout.decode("utf-8", errors="replace")
                    if self.settings["proxy"]:
                        diagnostic = diagnostic.replace(self.settings["proxy"], "<proxy>")
                    diagnostic = re.sub(r"https?://[^\s]+", "<package-source>", diagnostic)
                    (output / "build-error.log").write_text(diagnostic, encoding="utf-8")
                    raise ValueError(candidate.name + ": source-only dependency could not produce a wheel")
                built_path = wheels[0]
            # Never relabel host-built native extensions for a foreign target.
            if foreign:
                _, _, _, tags = parse_wheel_filename(built_path.name)
                if any(
                    tag.platform != "any" or tag.abi != "none" for tag in tags
                ):
                    raise ValueError(candidate.name + ": source build is host-specific; "
                                     "provide a prebuilt wheel for the selected target")
            built = self.add_local(built_path.resolve())
            if (self.records[built]["name"] != candidate.name
                    or Version(self.records[built]["version"]) != candidate.version):
                raise ValueError("built source wheel identity differs from the resolved package")
            receipt.write_bytes(canonical({"file": built_path.name, "sha256": digest_file(built_path),
                                           "source_sha256": digest_file(source)}))
            # Preserve the resolver identity while locking the resulting wheel.
            self.records[key] = dict(self.records[built])
            self.metadata[key] = self.metadata[built]
            return self.metadata[key]
        parsed = BytesParser().parsebytes(data)
        if canonicalize_name(parsed["Name"] or "") != candidate.name or Version(parsed["Version"]) != candidate.version:
            raise ValueError("package core metadata identity mismatch")
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(data)
        self.metadata[key] = parsed
        return parsed

    def fetch_small(self, record, limit=LIMIT):
        if self.size(record) > limit:
            raise ValueError(record["name"] + ": source/metadata fallback exceeds bounded verification limit")
        directory = self.root / "metadata-cache" / hashlib.sha256(record["url"].encode()).hexdigest()
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / record["path"]
        if not path.exists():
            # Source fallbacks can be 64 MiB. Stream into a private file and
            # publish only after verification, including on Windows.
            with tempfile.TemporaryDirectory(dir=directory) as temporary:
                pending = Path(temporary) / "source"
                request = Request(record["url"], headers={"Accept-Encoding": "gzip"})
                for attempt in range(3):
                    try:
                        with self.opener(request, timeout=20) as response:
                            compressed = response.headers.get("Content-Encoding") == "gzip"
                            stream = gzip.GzipFile(fileobj=response) if compressed else nullcontext(response)
                            with stream as source, pending.open("wb") as output:
                                size = 0
                                digest = hashlib.sha256()
                                while chunk := source.read(1024**2):
                                    size += len(chunk)
                                    if size > record["bytes"] or size > limit:
                                        raise ValueError("package source size/hash mismatch")
                                    digest.update(chunk)
                                    output.write(chunk)
                        break
                    except (OSError, URLError, EOFError):
                        if attempt == 2:
                            raise
                if size != record["bytes"] or (
                    record["sha256"] and digest.hexdigest() != record["sha256"]
                ):
                    raise ValueError("package source size/hash mismatch")
                os.replace(pending, path)
            return path
        if path.stat().st_size != record["bytes"] or (
            record["sha256"] and digest_file(path) != record["sha256"]
        ):
            raise ValueError("cached package source changed")
        return path

    def get_dependencies(self, candidate):
        metadata = self.get_metadata(candidate)
        python = metadata.get("Requires-Python")
        if python and not SpecifierSet(python).contains(self.markers["python_full_version"]):
            # An unsatisfiable self requirement lets resolvelib backtrack.
            return [Requirement(candidate.name + "===" + "unavailable-python")]
        result = []
        if candidate.extras:
            result.append(Requirement(candidate.name + "==" + str(candidate.version)))
        for text in metadata.get_all("Requires-Dist", []):
            requirement = Requirement(text)
            if requirement.url:
                raise ValueError(candidate.name + ": direct-URL dependency needs an explicit registry recipe")
            if not requirement.marker or any(requirement.marker.evaluate({**self.markers, "extra": extra})
                                              for extra in (candidate.extras or {""})):
                result.append(requirement)
        self.progress(name=candidate.name, version=str(candidate.version), state="ready",
                      bytes=self.records[candidate.key]["bytes"])
        for requirement in result:
            self.prime(canonicalize_name(requirement.name))
        return result


def resolve_wheels(root, recipe, product, settings, opener, progress, *, wheelhouse=None):
    resolver = Inventory(root, opener, settings, recipe, product, progress)
    requirements = [Requirement("openlocalasr[" + recipe["engine"] + "]"),
                    *map(Requirement, recipe["requirements"])]
    if PROFILES[recipe["engine"]]["torch"] or recipe["device"] == "cuda":
        requirements += list(map(Requirement, torch_requirements(recipe, settings["torch_index"])))
    try:
        if wheelhouse is not None:
            resolver.offline = True
            for path in sorted(Path(wheelhouse).glob("*.whl")):
                key = resolver.add_local(path.resolve())
                record = resolver.records[key]
                resolver.indices.setdefault(record["name"], []).append((Version(record["version"]), 0, key))
                requirements.append(Requirement(record["name"] + "==" + record["version"]))
        result = Resolver(resolver, BaseReporter()).resolve(requirements, max_rounds=1000)
    except ResolutionImpossible as error:
        causes = sorted({str(item.requirement) for item in error.causes})
        raise ValueError("No compatible dependency set for this platform/source: " + "; ".join(causes)) from None
    finally:
        resolver.pool.shutdown(wait=True, cancel_futures=True)
    files = {}
    for candidate in result.mapping.values():
        record = dict(resolver.records[candidate.key])
        record.pop("metadata", None)
        if not re.fullmatch("[0-9a-f]{64}", record.get("sha256") or ""):
            path = resolver.fetch_small(record)
            record["sha256"] = digest_file(path)
            record["url"] = path.resolve().as_uri()
        files[record["path"]] = record
    files = sorted(files.values(), key=lambda record: record["name"])
    for record in files:
        progress(name=record["name"], version=record["version"], bytes=record["bytes"], state="ready")
    return files


def download_locked(files, destination, root, opener, progress):
    """Materialize exactly the approved wheels; never run a second online solve."""
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    shared = Path(root) / "wheel-cache"
    for record in files:
        filename = record["path"]
        if Path(filename).name != filename or not filename.endswith(".whl"):
            raise ValueError("invalid locked wheel filename")
        progress(name=record["name"], version=record["version"], state="downloading", bytes=record["bytes"])
        expected = record.get("sha256")
        cached = shared / expected / filename if expected else None
        if cached and cached.is_file():
            if cached.stat().st_size != record["bytes"] or digest_file(cached) != expected:
                raise ValueError("cached dependency changed; verify the inventory again")
            source = cached
        else:
            target = destination / filename
            if record["url"].startswith("file:"):
                source = local_path(record["url"])
                data = source.open("rb")
            else:
                data = opener(record["url"], timeout=90)
            try:
                digest = hashlib.sha256()
                size = 0
                with target.open("wb") as stream:
                    while chunk := data.read(1024**2):
                        size += len(chunk)
                        if size > record["bytes"]:
                            raise ValueError("dependency exceeds approved size")
                        digest.update(chunk)
                        stream.write(chunk)
                        progress(name=record["name"], version=record["version"], state="downloading",
                                 bytes=record["bytes"], received=size)
                if size != record["bytes"] or expected and digest.hexdigest() != expected:
                    raise ValueError("dependency size/hash differs from approved inventory")
            finally:
                data.close()
            source = target
            # Publish each complete approved wheel immediately. A later transfer
            # or closure failure must not discard large, already verified files.
            if expected:
                cached.parent.mkdir(parents=True, exist_ok=True)
                temporary = cached.with_suffix(".partial")
                from .download_worker import link_or_copy
                temporary.unlink(missing_ok=True)
                link_or_copy(source, temporary)
                os.replace(temporary, cached)
        if source != destination / filename:
            from .download_worker import link_or_copy
            link_or_copy(source, destination / filename)
        progress(name=record["name"], version=record["version"], state="ready",
                 bytes=record["bytes"], received=record["bytes"])
