"""受控模型目录与后台下载：流式写入、进度查询、安全解包和同盘原子安装。"""

import hashlib
import json
import os
import shutil
import tarfile
import tempfile
import threading
import time
from pathlib import Path, PurePosixPath
from urllib.parse import quote, urlencode, urlparse
from urllib.request import urlopen

from ..domain.deployments import capabilities
from ..domain.model_registry import ASSETS, CHECKPOINTS, NATIVE_STREAMS, load_catalog
from ..foundation.download_errors import download_error_message
from ..foundation.model_http import open_model_url

TREE_URL = "https://modelscope.cn/api/v1/datasets/wenet/wenet_pretrained_models/oss/tree"
MAX_ARCHIVE = 4 * 1024**3
MAX_EXTRACTED = 8 * 1024**3


def primary_asset(runtime):
    if runtime in ASSETS:
        files = ASSETS[runtime]["files"]
        return max(files, key=lambda path: files[path][0])
    return None


def local_capabilities(spec, directory):
    result = capabilities(spec)
    # Older four-file Zipformer installations use the greedy decoder; never
    # advertise decoder bias to Portal for an installation that cannot apply it.
    if spec.runtime == "sherpa-onnx" and Path(directory).is_dir() and not (Path(directory) / "bpe.vocab").is_file():
        result.update(hotwords="none", max_hotwords=0)
    return result


def valid_weights(directory, runtime):
    root = Path(directory)
    if not root.is_dir():
        return False
    # Manual git downloads may contain LFS pointer text rather than actual weights.
    for file in root.iterdir():
        if file.is_file() and file.suffix in {".pt", ".bin", ".onnx", ".safetensors", ".zip"}:
            size = file.stat().st_size
            if not size or (size < 1024 and file.read_bytes().startswith(b"version https://git-lfs.github.com/spec/")):
                return False
    if runtime == "faster-whisper":
        return all((root / name).is_file() for name in ("config.json", "model.bin", "tokenizer.json"))
    if runtime == "sherpa-onnx":
        return all((root / path).is_file() and (root / path).stat().st_size == size
                   for path, (size, _) in ASSETS["zipformer_zh_en"]["files"].items()
                   if not path.startswith("bpe."))
    if runtime == "qwen-asr":
        if not all((root / name).is_file() for name in ("config.json", "preprocessor_config.json",
                                                       "tokenizer_config.json")):
            return False
        index = root / "model.safetensors.index.json"
        if index.is_file():
            try:
                shards = json.loads(index.read_text())["weight_map"].values()
                return bool(shards) and all(
                    isinstance(s, str) and not PurePosixPath(s).is_absolute()
                    and ".." not in PurePosixPath(s).parts and "\\" not in s and ":" not in s
                    and (root / s).is_file() for s in shards)
            except (ValueError, KeyError, TypeError):
                return False
        return (root / "model.safetensors").is_file()
    if runtime in ASSETS:
        return all(
            (root / path).is_file() and (root / path).stat().st_size == size
            for path, (size, _) in ASSETS[runtime]["files"].items()
        )
    if runtime in CHECKPOINTS:
        assets = CHECKPOINTS[runtime]
        weights = root / "model.safetensors"
        return (
            weights.is_file()
            and weights.stat().st_size == assets.weight_bytes
            and all(
                (root / name).is_file() and (root / name).stat().st_size for name in assets.files
            )
        )
    if runtime == "funasr":
        return (root / "config.yaml").is_file() and (root / "model.pt").is_file()
    if not (root / "units.txt").is_file():
        return False
    if runtime == "python":
        return (root / "final.pt").is_file() and (root / "train.yaml").is_file()
    return any((root / name).is_file() for name in ("final.quant.zip", "final.zip"))


def safe_extract(archive, destination):
    """只写普通文件和目录；包内文件链接解析为副本，不创建文件系统链接。"""
    root = Path(destination).resolve()
    expanded = 0

    def archive_path(value):
        name = PurePosixPath(value)
        if (
            name.is_absolute()
            or ".." in name.parts
            or any(char in value for char in ("\\", ":", "\0"))
        ):
            raise ValueError("模型压缩包包含不安全路径")
        return name

    def output_path(name):
        target = root.joinpath(*name.parts)
        # 调用方通常提供全新临时目录，但也不能跟随目标目录中已有的链接。
        current = root
        for part in name.parts:
            current = current / part
            if current.is_symlink():
                raise ValueError("模型解压目标包含链接")
        return target

    with tarfile.open(archive, "r:gz") as bundle:
        entries = {}
        links = {}
        for count, member in enumerate(bundle, 1):
            name = archive_path(member.name)
            if not (member.isdir() or member.isfile() or member.issym() or member.islnk()):
                raise ValueError("模型压缩包不允许包含特殊文件")
            expanded += member.size
            if member.size < 0 or expanded > MAX_EXTRACTED or count > 30000:
                raise ValueError("模型压缩包超出大小或文件数量限制")
            if any(part.startswith("._") or part == "__MACOSX" for part in name.parts):
                continue
            if name in entries:
                raise ValueError("模型压缩包包含重复路径")
            entries[name] = member
            if member.issym() or member.islnk():
                link = archive_path(member.linkname)
                links[name] = name.parent / link if member.issym() else link

        # 先校验完整引用关系，兼容目标在链接之后出现的归档。
        resolved = {}
        for name in links:
            source_name = name
            seen = set()
            while source_name in links:
                if source_name in seen:
                    raise ValueError("模型压缩包包含循环链接")
                seen.add(source_name)
                source_name = links[source_name]
            source = entries.get(source_name)
            if source is None or not source.isfile():
                raise ValueError("模型压缩包链接必须指向包内普通文件")
            expanded += source.size
            if expanded > MAX_EXTRACTED:
                raise ValueError("模型压缩包超出大小或文件数量限制")
            resolved[name] = source

        for name in entries:
            if any(parent in entries and not entries[parent].isdir() for parent in name.parents):
                raise ValueError("模型压缩包不能通过文件或链接创建子目录")
            output_path(name)

        for name, member in entries.items():
            target = output_path(name)
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                source = bundle.extractfile(resolved.get(name, member))
                if source is None:
                    raise ValueError("模型压缩包文件无法读取")
                with source, target.open("xb") as output:
                    shutil.copyfileobj(source, output)


class ModelDownloads:
    def __init__(self, models_dir, opener=urlopen, hf_endpoint=None, inventories=None, *, staging_root=None):
        self.root = Path(models_dir).resolve()
        self.opener = opener
        self.hf_endpoint = (hf_endpoint or os.getenv("HF_ENDPOINT", "https://huggingface.co")).rstrip("/")
        parsed = urlparse(self.hf_endpoint)
        if (parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.query
                or parsed.fragment or parsed.username or parsed.password):
            raise ValueError("invalid Hugging Face endpoint")
        self.lock = threading.Lock()
        self.jobs = {}
        self.active = None
        self.inventories = inventories or {}
        self.staging_root = Path(staging_root).resolve() if staging_root else self.root

    @property
    def catalog(self):
        return load_catalog(self.root)

    def _open(self, url, **kwargs):
        name = getattr(self, "_request_model", None)
        previous = self.jobs.get(name, {}).get("state", "downloading")
        retried = False

        def waiting(attempt, delay, status):
            nonlocal retried
            retried = True
            if name in self.jobs:
                self._update(name, state="retrying")

        response = open_model_url(self.opener, url, on_retry=waiting, **kwargs)
        if retried and name in self.jobs:
            self._update(name, state=previous)
        return response

    def entries(self, installed):
        installed_by_name = {item["name"]: item for item in installed}
        with self.lock:
            jobs = {name: dict(job) for name, job in self.jobs.items()}
        result = []
        catalog = self.catalog
        for name in dict.fromkeys([*catalog, *installed_by_name]):
            local = installed_by_name.get(name)
            spec = catalog.get(name)
            if local is None and spec and valid_weights(self.root / name, spec.runtime):
                file = primary_asset(spec.runtime) or next(
                    file
                    for file in ("model.safetensors", "model.pt", "final.pt", "final.quant.zip", "final.zip",
                                 "model.bin", "config.json", "tokens.txt")
                    if (self.root / name / file).is_file()
                )
                local = {
                    "name": name,
                    "modelFile": file,
                    "size": (self.root / name / file).stat().st_size,
                }
            result.append(
                {
                    **(local or {"name": name, "modelFile": "", "size": 0}),
                    "title": spec.title if spec else name,
                    "description": spec.description if spec else "本地导入的识别模型",
                    "runtime": spec.runtime if spec else "",
                    "task": spec.task if spec else "asr",
                    "streamingMode": (
                        "not-applicable"
                        if spec and spec.task != "asr"
                        else "native"
                        if spec and spec.runtime in NATIVE_STREAMS
                        else "segmented"
                    ),
                    "installed": local is not None,
                    "downloadable": name in catalog,
                    "download": jobs.get(name),
                    "capabilities": local_capabilities(spec, self.root / name) if spec and spec.task == "asr" else {},
                    "revision": spec.revision if spec else "",
                }
            )
        return result

    def start(self, name):
        spec = self.catalog.get(name)
        if spec is None:
            raise ValueError("不支持下载此模型")
        with self.lock:
            if self.active == name:
                return dict(self.jobs[name])
            if self.active is not None:
                raise RuntimeError("已有模型正在下载，请等待当前任务完成")
            if valid_weights(self.root / name, spec.runtime):
                return {"state": "ready", "received": 0, "total": 0, "error": ""}
            self.active = name
            self.jobs[name] = {"state": "queued", "received": 0, "total": 0, "error": ""}
            job = dict(self.jobs[name])
        threading.Thread(target=self._download, args=(name,), daemon=True).start()
        return job

    def _update(self, name, **patch):
        with self.lock:
            self.jobs[name].update(patch)

    def _resolve(self, name):
        with self._open(TREE_URL, timeout=30) as response:
            raw = response.read(2 * 1024**2 + 1)
            if len(raw) > 2 * 1024**2:
                raise ValueError("模型目录响应过大")
            tree = json.loads(raw)
        entry = next(
            (item for item in tree.get("Data", []) if item.get("Key") == name + ".tar.gz"), None
        )
        if not entry or not isinstance(entry.get("Url"), str):
            raise ValueError("官方目录暂未提供此模型，请稍后重试")
        approved = self.inventories.get(name)
        if approved and approved["kind"] == "archive":
            record = approved["files"][0]
            if entry.get("Size") != record["bytes"] or entry.get("LastModified") != record.get("modified"):
                raise ValueError("model archive changed; prepare a new download inventory")
        url = entry["Url"]
        parsed = urlparse(url)
        host = parsed.hostname or ""
        if parsed.scheme != "https" or not (
            host == "modelscope.cn"
            or host.endswith(".modelscope.cn")
            or host.endswith(".aliyuncs.com")
        ):
            raise ValueError("官方目录返回了不受支持的下载地址")
        return url

    def _download(self, name):
        temporary = None
        self._request_model = name
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            destination = self.root / name
            spec = self.catalog[name]
            if destination.exists():
                raise ValueError("模型目录已存在但不完整，请移走该目录后重试")
            self.staging_root.mkdir(parents=True, exist_ok=True)
            approved = self.inventories.get(name)
            resumable = self.staging_root != self.root and approved and approved["kind"] == "files"
            if resumable:
                temporary = self.staging_root / (".openlocalasr-download-" + name)
                temporary.mkdir(exist_ok=True)
            else:
                temporary = Path(tempfile.mkdtemp(prefix=".openlocalasr-download-", dir=self.staging_root))
            if approved and approved["kind"] == "files":
                from .model_inventory import transfer_files
                self._update(name, state="downloading", total=approved["download_bytes"])
                transfer_files(spec, approved, temporary, self._open, self.hf_endpoint,
                               lambda received, total: self._update(name, received=received, total=total),
                               reuse=resumable)
                if not valid_weights(temporary, spec.runtime):
                    raise ValueError("approved file inventory does not contain a complete model")
                (temporary / "openlocalasr-model.json").write_text(json.dumps(approved), encoding="utf-8")
                os.rename(temporary, destination)
                self._update(name, state="ready")
                return
            if spec.runtime == "sherpa-onnx" and spec.name == "zipformer_zh_en":
                self._install_locked(spec, temporary, destination)
                return
            if spec.source == "huggingface":
                self._download_huggingface(spec, temporary, destination)
                return
            if spec.runtime in ASSETS:
                self._install_locked(spec, temporary, destination)
                return
            if spec.runtime in CHECKPOINTS:
                self._download_checkpoint(spec, temporary, destination)
                return
            if spec.runtime == "funasr":
                self._download_snapshot(spec, temporary, destination)
                return
            archive = temporary / "model.tar.gz"
            self._update(name, state="resolving")
            url = self._resolve(name)
            digest = hashlib.sha256()
            received = 0
            with self._open(url, timeout=30) as response, archive.open("wb") as output:
                total = int(response.headers.get("Content-Length", "0"))
                if approved:
                    expected = approved["download_bytes"]
                    if total and total != expected:
                        raise ValueError("model archive size differs from the approved inventory")
                    total = expected
                if total < 0 or total > MAX_ARCHIVE:
                    raise ValueError("模型下载大小超出限制")
                self._update(name, state="downloading", total=total)
                while True:
                    chunk = response.read(512 * 1024)
                    if not chunk:
                        break
                    received += len(chunk)
                    if received > MAX_ARCHIVE:
                        raise ValueError("模型下载大小超出限制")
                    output.write(chunk)
                    digest.update(chunk)
                    self._update(name, received=received)
                if total and received != total:
                    raise ValueError("模型下载不完整，请重试")
            self._update(name, state="extracting")
            extracted = temporary / "extracted"
            extracted.mkdir()
            safe_extract(archive, extracted)
            # 上游归档可能多包一层目录，只在有限深度内寻找真实模型根目录。
            candidates = [extracted, *extracted.iterdir()]
            for child in list(candidates[1:]):
                if child.is_dir():
                    candidates.extend(child.iterdir())
            model_root = next(
                (
                    candidate
                    for candidate in candidates
                    if candidate.is_dir() and valid_weights(candidate, spec.runtime)
                ),
                None,
            )
            if model_root is None:
                raise ValueError("解压内容不包含完整的模型权重与词表")
            (model_root / "openlocalasr-model.json").write_text(
                json.dumps(
                    {
                        "model": name,
                        "source": "modelscope://wenet/wenet_pretrained_models/" + name + ".tar.gz",
                        "sha256": digest.hexdigest(),
                        "size": received,
                        "downloadedAt": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
            if destination.exists():
                raise ValueError("目标模型目录已被其他任务创建")
            os.rename(model_root, destination)
            self._update(name, state="ready")
        except Exception as error:
            # 不向界面暴露可能含签名参数的上游 URL。
            self._update(name, state="error", error=download_error_message(error))
        finally:
            if temporary is not None and not (self.staging_root != self.root and
                    (self.inventories.get(name) or {}).get("kind") == "files"):
                shutil.rmtree(temporary, ignore_errors=True)
            with self.lock:
                self.active = None
            self._request_model = None

    def _install_locked(self, spec, temporary, destination):
        """Pinned files, including all shards, using the configured endpoint/proxy."""
        try:
            from huggingface_hub import try_to_load_from_cache
        except ImportError:
            try_to_load_from_cache = None

        lock = ASSETS[spec.name]
        files = lock["files"]
        received = 0
        self._update(spec.name, state="downloading", total=sum(size for size, _ in files.values()))
        for path, (size, oid) in files.items():
            cached = try_to_load_from_cache(spec.repository, path, revision=spec.revision) if try_to_load_from_cache else None
            target = temporary / path
            target.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(cached, str):
                source = open(cached, "rb")
            else:
                if os.getenv("HF_HUB_OFFLINE", "").lower() in {"1", "on", "true", "yes"}:
                    raise ValueError("离线缓存缺少文件：" + path)
                url = f"{self.hf_endpoint}/{spec.repository}/resolve/{spec.revision}/{path}"
                source = self._open(url, timeout=90)
            digest = hashlib.sha256() if len(oid) == 64 else hashlib.sha1(f"blob {size}\0".encode())
            with source, target.open("xb") as output:
                for chunk in iter(lambda: source.read(1024 * 1024), b""):
                    if output.tell() + len(chunk) > size:
                        raise ValueError("模型文件超过锁定大小：" + path)
                    digest.update(chunk)
                    output.write(chunk)
                    received += len(chunk)
                    self._update(spec.name, received=received)
            if digest.hexdigest() != oid or target.stat().st_size != size:
                raise ValueError("模型文件校验失败：" + path)
        (temporary / "openlocalasr-model.json").write_text(
            json.dumps({"model": spec.name, **lock})
        )
        os.rename(temporary, destination)
        self._update(spec.name, state="ready")

    def _download_checkpoint(self, spec, temporary, destination):
        try:
            from huggingface_hub import try_to_load_from_cache
        except ImportError:
            try_to_load_from_cache = None
        assets = CHECKPOINTS[spec.runtime]
        received = 0
        self._update(spec.name, state="downloading", total=assets.weight_bytes)
        for name in (*assets.files, "model.safetensors"):
            target = temporary / name
            cached = try_to_load_from_cache(spec.repository, name, revision=spec.revision) if try_to_load_from_cache else None
            if not isinstance(cached, str):
                if os.getenv("HF_HUB_OFFLINE", "").lower() in {"1", "on", "true", "yes"}:
                    raise ValueError("离线缓存缺少文件：" + name) from None
                url = f"{self.hf_endpoint}/{spec.repository}/resolve/{spec.revision}/{name}"
                with (
                    self._open(url, timeout=90) as source,
                    target.open("xb") as output,
                ):
                    limit = assets.weight_bytes if name == "model.safetensors" else 16 * 1024**2
                    while chunk := source.read(1024 * 1024):
                        if output.tell() + len(chunk) > limit:
                            raise ValueError("checkpoint file exceeds allowed size")
                        output.write(chunk)
            else:
                shutil.copyfile(cached, target)
            if name == "model.safetensors":
                digest = hashlib.sha256()
                with target.open("rb") as stream:
                    for block in iter(lambda: stream.read(1024 * 1024), b""):
                        digest.update(block)
                if digest.hexdigest() != assets.sha256:
                    raise ValueError("模型权重 SHA-256 不匹配")
            received += target.stat().st_size
            self._update(spec.name, received=received)
        if not valid_weights(temporary, spec.runtime):
            raise ValueError("模型权重或处理器文件不完整")
        (temporary / "openlocalasr-model.json").write_text(
            json.dumps(
                {
                    "model": spec.name,
                    "repository": spec.repository,
                    "revision": spec.revision,
                    "sha256": assets.sha256,
                    "runtime": spec.runtime,
                },
                indent=2,
            )
        )
        os.rename(temporary, destination)
        self._update(spec.name, state="ready", total=received)

    def _download_snapshot(self, spec, temporary, destination):
        """直接下载固定清单中的普通文件；逐文件校验 SHA-256，全部完成后原子安装。"""
        self._update(spec.name, state="resolving")
        base = "https://modelscope.cn/api/v1/models/" + quote(spec.repository, safe="/") + "/repo"
        query = urlencode({"Revision": spec.revision, "Recursive": "true"})
        with self._open(base + "/files?" + query, timeout=30) as response:
            raw = response.read(4 * 1024**2 + 1)
        if len(raw) > 4 * 1024**2:
            raise ValueError("模型文件清单过大")
        payload = json.loads(raw)
        if payload.get("Code") != 200:
            raise ValueError("无法获取 ModelScope 模型文件清单")
        files = []
        paths = set()
        for item in payload.get("Data", {}).get("Files", []):
            if item.get("Type") != "blob":
                continue
            name = item.get("Path", "")
            path = PurePosixPath(name)
            if (
                not name
                or path.is_absolute()
                or ".." in path.parts
                or any(c in name for c in ("\\", ":", "\0"))
            ):
                raise ValueError("模型文件清单包含不安全路径")
            if item.get("Mode") not in ("33188", "33261", None):
                raise ValueError("模型仓库包含非普通文件")
            if name in paths:
                raise ValueError("模型文件清单包含重复路径")
            paths.add(name)
            if path.parts[0].startswith(".") or path.parts[0] in ("fig", "examples"):
                continue
            size = item.get("Size", 0)
            digest = item.get("Sha256", "")
            if not isinstance(size, int) or size < 0 or len(digest) != 64:
                raise ValueError("模型文件清单缺少大小或校验信息")
            files.append((name, size, digest, item.get("Revision") or spec.revision))
        total = sum(item[1] for item in files)
        if not files or total > MAX_EXTRACTED or len(files) > 30000:
            raise ValueError("模型文件数量或大小超出限制")
        self._update(spec.name, state="downloading", total=total)
        extracted = temporary / "model"
        extracted.mkdir()
        received = 0
        for name, size, expected, revision in files:
            target = extracted.joinpath(*PurePosixPath(name).parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            url = base + "?" + urlencode({"Revision": revision, "FilePath": name})
            digest = hashlib.sha256()
            length = 0
            with self._open(url, timeout=60) as response, target.open("xb") as output:
                while True:
                    chunk = response.read(512 * 1024)
                    if not chunk:
                        break
                    length += len(chunk)
                    if length > size:
                        raise ValueError("模型文件超过清单大小")
                    output.write(chunk)
                    digest.update(chunk)
                    received += len(chunk)
                    self._update(spec.name, received=received)
            if length != size or digest.hexdigest() != expected:
                raise ValueError("模型文件下载不完整或 SHA-256 不匹配")
        if not valid_weights(extracted, "funasr"):
            raise ValueError("FunASR 模型需要 config.yaml 和 model.pt")
        (extracted / "openlocalasr-model.json").write_text(
            json.dumps(
                {
                    "model": spec.name,
                    "runtime": "funasr",
                    "task": spec.task,
                    "repository": spec.repository,
                    "revision": spec.revision,
                    "files": {name: digest for name, _, digest, _ in files},
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        if destination.exists():
            raise ValueError("目标模型目录已被其他任务创建")
        os.rename(extracted, destination)
        self._update(spec.name, state="ready")

    def _download_huggingface(self, spec, temporary, destination):
        """Resolve a pinned commit; verify LFS SHA256 or Git blob SHA1 for every file."""
        self._update(spec.name, state="resolving")
        repo = quote(spec.repository, safe="/")
        direct = self._open
        url = f"{self.hf_endpoint}/api/models/{repo}/revision/{spec.revision}?blobs=true"
        with direct(url, timeout=30) as response:
            raw = response.read(4 * 1024**2 + 1)
        if len(raw) > 4 * 1024**2:
            raise ValueError("model manifest exceeds size limit")
        metadata = json.loads(raw)
        if metadata.get("sha") != spec.revision:
            raise ValueError("model revision mismatch")
        files = []
        seen = set()
        for item in metadata.get("siblings", []):
            name = item["rfilename"]
            if spec.files:
                selected = name in spec.files
            else:
                selected = "/" not in name and name.endswith((".json", ".safetensors", ".txt",
                                                               ".model", ".tiktoken"))
            if not selected:
                continue
            path = PurePosixPath(name)
            if (path.is_absolute() or ".." in path.parts or name in seen
                    or any(c in name for c in ("\\", ":", "\0"))):
                raise ValueError("unsafe model file")
            seen.add(name)
            size = item.get("size")
            digest = item.get("lfs", {}).get("sha256") or item.get("blobId", "")
            if type(size) is not int or size < 0 or len(digest) not in (40, 64):
                raise ValueError("missing model file integrity metadata")
            files.append((name, size, digest))
        total = sum(size for _, size, _ in files)
        if (not files or total > MAX_EXTRACTED or len(files) > 30000
                or (spec.files and set(spec.files) != seen)):
            raise ValueError("incomplete or oversized model manifest")
        self._update(spec.name, state="downloading", total=total)
        extracted = temporary / "model"
        extracted.mkdir()
        received = 0
        checksums = {}
        for name, size, expected in files:
            target = extracted / name
            target.parent.mkdir(parents=True, exist_ok=True)
            digest = hashlib.sha256() if len(expected) == 64 else hashlib.sha1()
            sha256 = hashlib.sha256()
            if len(expected) == 40:
                digest.update(f"blob {size}\0".encode())
            url = f"{self.hf_endpoint}/{repo}/resolve/{spec.revision}/{quote(name, safe='/')}"
            try:
                from huggingface_hub import try_to_load_from_cache
                cached = try_to_load_from_cache(spec.repository, name, revision=spec.revision)
            except ImportError:
                cached = None
            length = 0
            with (open(cached, "rb") if isinstance(cached, str) else direct(url, timeout=60)) as response, target.open("xb") as output:
                while chunk := response.read(512 * 1024):
                    length += len(chunk)
                    if length > size:
                        raise ValueError("model file exceeds manifest size")
                    digest.update(chunk)
                    sha256.update(chunk)
                    output.write(chunk)
                    received += len(chunk)
                    self._update(spec.name, received=received)
            if length != size or digest.hexdigest() != expected:
                raise ValueError("model file integrity mismatch")
            checksums[name] = sha256.hexdigest()
        if not valid_weights(extracted, spec.runtime):
            raise ValueError("incomplete model weights")
        (extracted / "openlocalasr-model.json").write_text(json.dumps({
            "repository": spec.repository, "revision": spec.revision, "files": checksums,
        }, indent=2), encoding="utf-8")
        if destination.exists():
            raise ValueError("model destination already exists")
        os.rename(extracted, destination)
        self._update(spec.name, state="ready")
