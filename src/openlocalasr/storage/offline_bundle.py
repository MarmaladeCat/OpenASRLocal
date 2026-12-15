"""Portable, hashed model/wheel bundles. Never copy virtual environments."""

import errno
import hashlib
import io
import json
import os
import platform
import re
import shutil
import stat
import sys
import tarfile
import tempfile
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from .. import __version__
from ..domain.environment_profiles import PROFILES, for_adapter, supported
from .model_catalog import valid_weights

FORMAT = "openlocalasr-offline"
MAX_UPLOAD = 32 * 1024**3
MAX_EXPANDED = 64 * 1024**3
MAX_FILES = 100000
MAX_MANIFEST = 16 * 1024**2
ENGINES = set(PROFILES)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def digest_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_name(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,99}", value):
        raise ValueError("invalid artifact identifier")
    return value


def safe_path(value):
    if not isinstance(value, str) or not value or len(value) > 1024:
        raise ValueError("invalid bundle path")
    path = PurePosixPath(value)
    if path.is_absolute() or str(path) != value or any(
        part in {".", ".."} or part.endswith((".", " "))
        or re.match(r"^(CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])(?:\.|$)", part, re.I)
        for part in path.parts
    ) or any(ord(c) < 32 or c in '\\:<>\"|?*' for c in value):
        raise ValueError("unsafe bundle path")
    return path


def target_platform():
    machine = platform.machine().lower()
    machine = {"amd64": "x86_64", "arm64": "aarch64"}.get(machine, machine)
    return {"os": sys.platform, "arch": machine, "python": "3.12",
            "implementation": "cpython", "libc": list(platform.libc_ver())}


def validate_target(target):
    current = target_platform()
    if not isinstance(target, dict) or any(target.get(k) != current[k]
                                          for k in ("os", "arch", "python", "implementation")):
        raise ValueError("dependency bundle OS/architecture/Python does not match this service")
    if sys.version_info[:2] != (3, 12):
        raise ValueError("dependency bundles require the bundled Python 3.12 runtime")
    if sys.platform == "linux":
        libc = target.get("libc", [])
        here = current["libc"]
        try:
            compatible = len(libc) == 2 and libc[0] == here[0] == "glibc" and (
                tuple(map(int, libc[1].split("."))) <= tuple(map(int, here[1].split("."))))
        except (ValueError, TypeError):
            compatible = False
        if not compatible:
            raise ValueError("dependency bundle requires a compatible Linux glibc baseline")


def validate_recipe(recipe):
    if not isinstance(recipe, dict) or set(recipe) - {"engine", "device", "requirements", "constraints"}:
        raise ValueError("invalid environment recipe")
    if recipe.get("engine") not in ENGINES or recipe.get("device") not in {"cpu", "cuda"}:
        raise ValueError("unknown environment engine/device")
    if PROFILES[recipe["engine"]].get("cpu_only") and recipe["device"] != "cpu":
        raise ValueError(recipe["engine"] + " is CPU-only")
    # Registry requirements only: no shell commands, pip switches, URLs or local paths.
    version = r"(?:==|!=|~=|>=|<=|>|<)[A-Za-z0-9.*+_-]+"
    requirement = r"[A-Za-z0-9][A-Za-z0-9._-]*(?:\[[A-Za-z0-9_,.-]+\])?" + rf"(?:{version}(?:,{version})*)?"
    result = dict(recipe)
    for field in ("requirements", "constraints"):
        values = recipe.get(field, [])
        if not isinstance(values, list) or len(values) > 200 or any(
            not isinstance(v, str) or len(v) > 256 or not re.fullmatch(requirement, v)
            for v in values
        ):
            raise ValueError("recipe requirements must be registry package/version specifiers")
        result[field] = values
    return result


def inventory(root):
    if Path(root).is_symlink() or not Path(root).is_dir():
        raise ValueError("artifact source must be a regular directory")
    result = {}
    for path in sorted(Path(root).rglob("*")):
        if path.is_symlink():
            raise ValueError("bundle source must contain regular files, not symlinks")
        if path.is_dir():
            continue
        if not path.is_file():
            raise ValueError("bundle source contains a special file")
        name = path.relative_to(root).as_posix()
        safe_path(name)
        result[name] = {"size": path.stat().st_size, "sha256": digest_file(path)}
    return result


def environment_identity(manifest):
    environment = manifest.get("environment")
    if not environment:
        return None
    identity = hashlib.sha256(canonical({
        "environment": environment,
        "files": {k: v for k, v in manifest["files"].items() if k.startswith("wheels/")},
    })).hexdigest()
    recipe = validate_recipe(environment["recipe"])
    owner = {"model": environment["model"]} if "model" in environment else {}
    return {"name": f'{recipe["engine"]}-{recipe["device"]}-{identity[:20]}', **owner,
            "fingerprint": identity, **recipe, "target": environment["target"]}


def validate_manifest(manifest, catalog, check_target=True):
    if isinstance(manifest, dict) and manifest.get("schema_version") in (2, 3):
        return validate_collection(manifest, catalog, check_target)
    if not isinstance(manifest, dict) or manifest.get("format") != FORMAT or manifest.get("schema_version") != 1:
        raise ValueError("unsupported offline bundle format")
    if manifest.get("product_version") != __version__:
        raise ValueError("bundle product version does not match this service")
    if not isinstance(manifest.get("created_at"), str):
        raise ValueError("bundle creation time is missing")
    models = manifest.get("models")
    files = manifest.get("files")
    if not isinstance(models, list) or not isinstance(files, dict) or not 0 < len(files) <= MAX_FILES:
        raise ValueError("invalid bundle inventory")
    seen = set()
    for model in models:
        if not isinstance(model, dict):
            raise ValueError("invalid model metadata")
        name = safe_name(model.get("id"))
        spec = catalog.get(name)
        if name in seen or not spec or any(
            model.get(k) != getattr(spec, k) for k in ("runtime", "repository", "revision")
        ):
            raise ValueError("unknown, duplicate or incompatible model: " + name)
        seen.add(name)
    environment = manifest.get("environment")
    if environment is not None:
        if not isinstance(environment, dict) or set(environment) not in (
            {"recipe", "target"}, {"recipe", "target", "model"}
        ):
            raise ValueError("invalid environment metadata")
        recipe = validate_recipe(environment["recipe"])
        if "model" in environment:
            spec = catalog.get(safe_name(environment["model"]))
            if (not spec or recipe["engine"] != for_adapter(spec.runtime)
                    or seen and seen != {spec.name}):
                raise ValueError("environment does not match its catalog model")
        if check_target:
            validate_target(environment["target"])
            if not supported(recipe["engine"], environment["target"]):
                raise ValueError("unsupported engine platform")
    total = 0
    folded = set()
    for name, record in files.items():
        path = safe_path(name)
        parts = path.parts
        if name.casefold() in folded or not isinstance(record, dict):
            raise ValueError("duplicate bundle path or invalid file record")
        folded.add(name.casefold())
        if not ((len(parts) >= 3 and parts[0] == "models" and parts[1] in seen)
                or (len(parts) == 2 and parts[0] == "wheels" and environment
                    and parts[1].endswith(".whl"))):
            raise ValueError("undeclared bundle payload")
        size = record.get("size")
        if type(size) is not int or size < 0 or not re.fullmatch(r"[0-9a-f]{64}", str(record.get("sha256", ""))):
            raise ValueError("invalid file size/hash")
        total += size
    for name in files:
        if any(str(parent).casefold() in folded for parent in PurePosixPath(name).parents):
            raise ValueError("bundle file/directory collision")
    if total > MAX_EXPANDED or any(not any(k.startswith(f"models/{m}/") for k in files) for m in seen):
        raise ValueError("oversized or empty model payload")
    if environment:
        wheels = [PurePosixPath(k).name for k in files if k.startswith("wheels/")]
        if len([w for w in wheels if w.startswith(f"openlocalasr-{__version__}-")]) != 1:
            raise ValueError("environment requires exactly one matching product wheel")
    return manifest


def environment_manifests(manifest):
    """Normalize each shared-wheel environment to the existing independently installable format."""
    if manifest["schema_version"] == 1:
        return [manifest] if manifest.get("environment") else []
    return [{**manifest, "schema_version": 1, "models": [],
             "environment": {k: v for k, v in environment.items() if k != "wheels"},
             "files": {name: manifest["files"][name] for name in environment["wheels"]}}
            for environment in manifest["environments"]]


def installation_manifests(manifest):
    """Split old shared recipes only when each model/backend has one possible lock."""
    result, assigned = [], set()
    for item in environment_manifests(manifest):
        env = item["environment"]
        engine, device = env["recipe"]["engine"], env["recipe"]["device"]
        owners = [m["id"] for m in manifest["models"] if for_adapter(m["runtime"]) == engine]
        if "model" in env or not owners:
            # Explicit owner or dependencies-only archive (manual installation).
            result.append(item)
            continue
        for owner in owners:
            if (owner, device) in assigned:
                raise ValueError(f"ambiguous legacy environments for {owner} ({engine}/{device}); "
                                 "re-export with model bindings or one recipe per engine and device")
            assigned.add((owner, device))
            result.append({**item, "environment": {**env, "model": owner}})
    return result


def validate_collection(manifest, catalog, check_target=True):
    environments = manifest.get("environments")
    files = manifest.get("files")
    bound = manifest["schema_version"] == 3
    if (not isinstance(environments, list) or len(environments) > (100 if bound else 32)
            or not isinstance(files, dict) or not 0 < len(files) <= MAX_FILES):
        raise ValueError("invalid multi-environment bundle")
    # Validate model paths and common metadata through the same v1 validator.
    model_files = {k: v for k, v in files.items() if k.startswith("models/")}
    if manifest.get("models"):
        validate_manifest({**manifest, "schema_version": 1, "environment": None,
                           "files": model_files}, catalog, check_target)
    elif model_files or manifest.get("models") != []:
        raise ValueError("invalid collection models")
    referenced, identities, owners = set(), set(), set()
    fields = {"recipe", "target", "wheels"} | ({"model"} if bound else set())
    for environment in environments:
        if not isinstance(environment, dict) or set(environment) != fields:
            raise ValueError("invalid collection environment")
        if bound:
            owner = safe_name(environment["model"])
            if owner in owners:
                raise ValueError("duplicate model environment")
            owners.add(owner)
        names = environment["wheels"]
        if not isinstance(names, list) or not names or any(
            not isinstance(n, str) or not n.startswith("wheels/") or n not in files for n in names
        ) or len(set(names)) != len(names):
            raise ValueError("invalid environment wheel references")
        referenced.update(names)
    if bound and (not owners or owners != {model["id"] for model in manifest["models"]}):
        raise ValueError("collection requires exactly one environment per model")
    for submanifest in environment_manifests(manifest):
        validate_manifest(submanifest, catalog, check_target)
        identity = environment_identity(submanifest)["fingerprint"]
        if identity in identities:
            raise ValueError("duplicate environment in collection")
        identities.add(identity)
    if not environments and not model_files:
        raise ValueError("empty collection")
    if set(files) != set(model_files) | referenced:
        raise ValueError("unreferenced collection files")
    if sum(record["size"] for record in files.values()) > MAX_EXPANDED:
        raise ValueError("collection exceeds expanded size limit")
    # Catch cross-environment/case collisions as well as per-environment collisions.
    folded = [name.casefold() for name in files]
    if len(set(folded)) != len(folded):
        raise ValueError("duplicate collection path")
    return manifest


def create_bundle(payload, output, models, catalog, environment=None):
    payload, output = Path(payload), Path(output)
    manifest = {"format": FORMAT, "schema_version": 1, "product_version": __version__,
                "created_at": datetime.now(timezone.utc).isoformat(), "models": models,
                "environment": environment, "files": inventory(payload)}
    validate_manifest(manifest, catalog, check_target=False)
    for model in models:
        if not valid_weights(payload / "models" / model["id"], model["runtime"]):
            raise ValueError("incomplete model: " + model["id"])
    return write_bundle(payload, output, manifest)


def create_collection(payload, output, models, catalog, environments, progress=None, receipt=None):
    payload, output = Path(payload), Path(output)
    version = 3 if any("model" in entry for entry in environments) else 2
    manifest = {"format": FORMAT, "schema_version": version, "product_version": __version__,
                "created_at": datetime.now(timezone.utc).isoformat(), "models": models,
                "environments": environments, "files": inventory(payload)}
    validate_manifest(manifest, catalog, check_target=False)
    for model in models:
        if not valid_weights(payload / "models" / model["id"], model["runtime"]):
            raise ValueError("incomplete model: " + model["id"])
    return write_bundle(payload, output, manifest, progress, receipt)


def publish_bundle(temporary, output):
    """Publish on the destination filesystem, atomically and without clobbering."""
    try:
        os.link(temporary, output)
    except OSError as error:
        if error.errno not in {errno.EXDEV, errno.EPERM, errno.EOPNOTSUPP, errno.ENOSYS}:
            raise
        if os.name == "nt":
            os.rename(temporary, output)  # Windows rename refuses an existing target.
        else:
            import ctypes
            libc = ctypes.CDLL(None, use_errno=True)
            rename = getattr(libc, "renameat2", None)
            if rename is None:
                # Ubuntu 18.04 libc lacks the wrapper; its Linux kernel may still
                # provide renameat2. Only the two shipped Linux targets are used.
                number = {"x86_64": 316, "aarch64": 276}.get(platform.machine())
                if number is None:
                    raise ValueError("Export filesystem cannot publish atomically; choose another export directory") from error
                result = libc.syscall(ctypes.c_long(number), ctypes.c_int(-100),
                                      ctypes.c_char_p(os.fsencode(temporary)), ctypes.c_int(-100),
                                      ctypes.c_char_p(os.fsencode(output)), ctypes.c_uint(1))
            else:
                rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
                result = rename(-100, os.fsencode(temporary), -100, os.fsencode(output), 1)
            if result:
                code = ctypes.get_errno()
                if code in {errno.ENOSYS, errno.EINVAL, errno.EOPNOTSUPP}:
                    raise ValueError("Export filesystem cannot publish atomically without replacing existing files; choose another export directory") from error
                raise OSError(code, os.strerror(code), str(output))


class _ProgressReader:
    """Bounded byte deltas while tar compresses a member, at most twice per second."""
    def __init__(self, source, name, progress):
        self.source, self.name, self.progress = source, name, progress
        self.pending = 0
        self.reported_at = time.monotonic()
        progress(name, 0)  # Select this member before its first compression write.

    def read(self, size):
        chunk = self.source.read(size)
        self.pending += len(chunk)
        if time.monotonic() - self.reported_at >= .5:
            self.flush()
        return chunk

    def flush(self):
        if self.pending:
            self.progress(self.name, self.pending)
            self.pending = 0
            self.reported_at = time.monotonic()


def write_bundle(payload, output, manifest, progress=None, receipt=None):
    if output.exists():
        raise ValueError("output package already exists")
    output.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(prefix=".bundle-" + output.name + "-", dir=output.parent)
    os.close(handle)
    try:
        if output.name.endswith(".tar.bz2"):
            with tarfile.open(temporary, "w:bz2", dereference=True) as archive:
                data = canonical(manifest)
                info = tarfile.TarInfo("manifest.json")
                info.size = len(data)
                archive.addfile(info, io.BytesIO(data))
                for name in manifest["files"]:
                    with (payload / name).open("rb") as source:
                        info = archive.gettarinfo(arcname=name, fileobj=source)
                        if not info.isfile() or info.size != manifest["files"][name]["size"]:
                            raise ValueError("bundle source changed before packaging")
                        reader = _ProgressReader(source, name, progress) if progress else source
                        archive.addfile(info, reader)
                        if progress:
                            reader.flush()
        else:
            with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_STORED, allowZip64=True) as archive:
                archive.writestr("manifest.json", canonical(manifest))
                for name in manifest["files"]:
                    archive.write(payload / name, name)
                    if progress:
                        progress(name, manifest["files"][name]["size"])
        if Path(temporary).stat().st_size > MAX_UPLOAD:
            raise ValueError("bundle exceeds upload limit; split models and dependencies")
        # Persist a verifiable receipt BEFORE publication, so interruption after
        # publication (including final progress/hash delivery) is recoverable.
        # Windows requires write access to flush the completed archive.
        with open(temporary, "r+b") as stream:
            os.fsync(stream.fileno())
        if receipt is not None:
            receipt = Path(receipt)
            pending = receipt.with_suffix(".tmp")
            with pending.open("wb") as stream:
                stream.write(canonical({"output": str(output.resolve()), "manifest": manifest,
                                        "bytes": Path(temporary).stat().st_size,
                                        "sha256": digest_file(Path(temporary))}))
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(pending, receipt)
        # No copy into the final name: even FAT/EXDEV fallback cannot expose a
        # partial archive. The temporary lives beside the final file.
        publish_bundle(temporary, output)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return manifest


def unpack_bundle(archive, destination, catalog, on_manifest=None):
    if not zipfile.is_zipfile(archive):
        return unpack_tar_bundle(archive, destination, catalog, on_manifest)
    try:
        with zipfile.ZipFile(archive) as bundle:
            entries = bundle.infolist()
            names = [entry.filename for entry in entries]
            if len(entries) > MAX_FILES + 1 or len(set(names)) != len(names) or names.count("manifest.json") != 1:
                raise ValueError("duplicate or excessive bundle entries")
            info = bundle.getinfo("manifest.json")
            if info.file_size > MAX_MANIFEST:
                raise ValueError("bundle manifest exceeds limit")
            manifest = validate_manifest(json.loads(bundle.read(info)), catalog)
            if on_manifest:
                on_manifest(manifest)
            if set(names) != {"manifest.json", *manifest["files"]}:
                raise ValueError("bundle contents differ from manifest")
            for entry in entries:
                mode = entry.external_attr >> 16
                if entry.is_dir() or stat.S_IFMT(mode) not in {0, stat.S_IFREG} or entry.flag_bits & 1:
                    raise ValueError("bundle links, special files and encryption are unsupported")
                if entry.filename == "manifest.json":
                    continue
                record = manifest["files"][entry.filename]
                if entry.file_size != record["size"]:
                    raise ValueError("bundle file size mismatch")
                target = Path(destination) / entry.filename
                target.parent.mkdir(parents=True, exist_ok=True)
                digest, length = hashlib.sha256(), 0
                with bundle.open(entry) as source, target.open("xb") as output:
                    while chunk := source.read(1024 * 1024):
                        length += len(chunk)
                        if length > record["size"]:
                            raise ValueError("expanded bundle exceeds declared size")
                        digest.update(chunk)
                        output.write(chunk)
                if length != record["size"] or digest.hexdigest() != record["sha256"]:
                    raise ValueError("bundle checksum mismatch: " + entry.filename)
            return manifest
    except (zipfile.BadZipFile, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError("invalid or damaged offline bundle") from error


def unpack_tar_bundle(archive, destination, catalog, on_manifest=None):
    """Read only bounded regular members; never invoke tar extraction/link handling."""
    try:
        with tarfile.open(archive, "r|bz2") as bundle:
            entries = iter(bundle)
            info = next(entries, None)
            if info is None or not info.isfile() or info.issparse():
                raise ValueError("bundle links and special files are unsupported")
            if info.name != "manifest.json":
                raise ValueError("tar bundle must start with manifest.json")
            if not 0 <= info.size <= MAX_MANIFEST:
                raise ValueError("bundle manifest exceeds limit")
            with bundle.extractfile(info) as source:
                manifest = validate_manifest(json.loads(source.read(MAX_MANIFEST + 1)), catalog)
            if on_manifest:
                on_manifest(manifest)
            names = {"manifest.json"}
            for entry in entries:
                if entry.name in names or len(names) >= MAX_FILES + 1:
                    raise ValueError("duplicate or excessive bundle entries")
                if not entry.isfile() or entry.issparse():
                    raise ValueError("bundle links and special files are unsupported")
                safe_path(entry.name)
                if entry.name not in manifest["files"]:
                    raise ValueError("bundle contents differ from manifest")
                names.add(entry.name)
                record = manifest["files"][entry.name]
                if entry.size != record["size"]:
                    raise ValueError("bundle file size mismatch")
                target = Path(destination) / entry.name
                target.parent.mkdir(parents=True, exist_ok=True)
                digest, length = hashlib.sha256(), 0
                with bundle.extractfile(entry) as source, target.open("xb") as output:
                    while chunk := source.read(1024 * 1024):
                        length += len(chunk)
                        if length > record["size"]:
                            raise ValueError("expanded bundle exceeds declared size")
                        digest.update(chunk)
                        output.write(chunk)
                if length != record["size"] or digest.hexdigest() != record["sha256"]:
                    raise ValueError("bundle checksum mismatch: " + entry.name)
            if names != {"manifest.json", *manifest["files"]}:
                raise ValueError("bundle contents differ from manifest")
            return manifest
    except (tarfile.TarError, EOFError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError("invalid or damaged offline bundle") from error


class BundleStore:
    def __init__(self, root, downloads):
        self.root = Path(root)
        self.downloads = downloads

    def describe(self):
        result = []
        for path in sorted(self.root.glob("*/environment.json")):
            try:
                entry = json.loads(path.read_text(encoding="utf-8"))
                if entry["name"] == path.parent.name:
                    result.append(entry)
            except (OSError, ValueError, KeyError, TypeError):
                continue
        return result

    def import_bundle(self, archive, on_manifest=None):
        self.root.mkdir(parents=True, exist_ok=True)
        models_root = self.downloads.root
        models_root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".import-", dir=self.root) as temporary:
            stage = Path(temporary)
            submanifests = []

            def plan(manifest):
                if on_manifest:
                    on_manifest(manifest)
                submanifests.extend(installation_manifests(manifest))

            manifest = unpack_bundle(archive, stage, self.downloads.catalog, plan)
            # Reserve admission, but never hold a threading lock during multi-GB disk work:
            # model-list HTTP requests briefly take this same lock on the event loop.
            with self.downloads.lock:
                if self.downloads.active is not None:
                    raise RuntimeError("wait for the active model download before importing")
                self.downloads.active = ".offline-import"
            try:
                return self._publish(manifest, stage, models_root, submanifests)
            finally:
                with self.downloads.lock:
                    self.downloads.active = None

    def _publish(self, manifest, stage, models_root, submanifests):
        environments = [environment_identity(m) for m in submanifests]
        created, staged, result = [], [], {"models": [], "environments": environments,
            "environment": environments[0] if len(environments) == 1 else None}
        prepared = []
        try:
            for model in manifest["models"]:
                name = model["id"]
                source, target = stage / "models" / name, models_root / name
                if not valid_weights(source, model["runtime"]):
                    raise ValueError("incomplete model: " + name)
                if target.is_symlink():
                    raise ValueError("model destination is a symlink: " + name)
                if target.exists():
                    if inventory(target) != inventory(source):
                        raise ValueError("model conflict; existing files retained: " + name)
                    result["models"].append({"id": name, "status": "reused"})
                else:
                    holder = Path(tempfile.mkdtemp(prefix=".import-", dir=models_root))
                    staged.append(holder)
                    shutil.copytree(source, holder / name)
                    result["models"].append({"id": name, "status": "imported"})
            for environment, submanifest in zip(environments, submanifests):
                env_target = self.root / environment["name"]
                expected = {k.removeprefix("wheels/"): v for k, v in submanifest["files"].items()
                            if k.startswith("wheels/")}
                if env_target.exists() or env_target.is_symlink():
                    if env_target.is_symlink() or json.loads(
                        (env_target / "environment.json").read_text()
                    ) != environment or inventory(env_target / "wheels") != expected:
                        raise ValueError("environment content conflict; existing files retained")
                else:
                    directory = stage / "prepared" / environment["name"]
                    (directory / "wheels").mkdir(parents=True)
                    for filename in expected:
                        source, target = stage / "wheels" / filename, directory / "wheels" / filename
                        try:
                            os.link(source, target)
                        except OSError:
                            shutil.copyfile(source, target)
                    stored = {**submanifest, "models": [], "files": {
                        "wheels/" + name: record for name, record in expected.items()}}
                    stored.pop("environments", None)
                    (directory / "manifest.json").write_bytes(canonical(stored))
                    (directory / "environment.json").write_bytes(canonical(environment))
                    prepared.append((directory, env_target))
            for holder in staged:
                source = next(holder.iterdir())
                target = models_root / source.name
                if target.exists() or target.is_symlink():
                    raise ValueError("model destination changed during import")
                source.rename(target)
                created.append(target)
            for directory, env_target in prepared:
                if env_target.exists() or env_target.is_symlink():
                    raise ValueError("environment destination changed during import")
                directory.rename(env_target)
                created.append(env_target)
            return result
        except BaseException:
            for path in reversed(created):
                shutil.rmtree(path)
            raise
        finally:
            for path in staged:
                shutil.rmtree(path, ignore_errors=True)

    def verified_environment(self, name, model=None):
        safe_name(name)
        directory = self.root / name
        if directory.is_symlink():
            raise ValueError("environment store cannot be a symlink")
        manifest = validate_manifest(json.loads((directory / "manifest.json").read_text()),
                                     self.downloads.catalog)
        entry = environment_identity(manifest)
        if (not entry or entry["name"] != name
                or json.loads((directory / "environment.json").read_bytes()) != entry):
            raise ValueError("invalid environment identity")
        expected = {k.removeprefix("wheels/"): v for k, v in manifest["files"].items()
                    if k.startswith("wheels/")}
        if inventory(directory / "wheels") != expected:
            raise ValueError("stored dependency checksum mismatch")
        if model is not None:
            if entry.get("model") or for_adapter(self.downloads.catalog[model].runtime) != entry["engine"]:
                raise ValueError("legacy environment does not match model")
            manifest["environment"]["model"] = model
            entry = environment_identity(manifest)
        return entry, directory / "wheels"
