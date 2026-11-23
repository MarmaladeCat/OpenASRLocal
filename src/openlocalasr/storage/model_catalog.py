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
from ..domain.model_registry import load_catalog

TREE_URL = "https://modelscope.cn/api/v1/datasets/wenet/wenet_pretrained_models/oss/tree"
MAX_ARCHIVE = 4 * 1024**3
MAX_EXTRACTED = 8 * 1024**3


def valid_weights(directory, runtime):
    root = Path(directory)
    if runtime == "faster-whisper":
        return all((root / name).is_file() for name in ("config.json", "model.bin", "tokenizer.json"))
    if runtime == "sherpa-onnx":
        return all((root / name).is_file() for name in (
            "encoder-epoch-99-avg-1.onnx", "decoder-epoch-99-avg-1.onnx",
            "joiner-epoch-99-avg-1.onnx", "tokens.txt", "bpe.vocab"))
    if runtime == "qwen-asr":
        if not all((root / name).is_file() for name in ("config.json", "preprocessor_config.json",
                                                       "tokenizer_config.json")):
            return False
        index = root / "model.safetensors.index.json"
        if index.is_file():
            try:
                shards = json.loads(index.read_text())["weight_map"].values()
                return bool(shards) and all((root / s).is_file() for s in shards)
            except (ValueError, KeyError, TypeError):
                return False
        return (root / "model.safetensors").is_file()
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
    def __init__(self, models_dir, opener=urlopen):
        self.root = Path(models_dir).resolve()
        self.opener = opener
        self.lock = threading.Lock()
        self.jobs = {}
        self.active = None

    @property
    def catalog(self):
        return load_catalog(self.root)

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
                file = next(
                    file
                    for file in ("model.pt", "final.pt", "final.quant.zip", "final.zip",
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
                    "installed": local is not None,
                    "downloadable": name in catalog,
                    "download": jobs.get(name),
                    "capabilities": capabilities(spec) if spec and spec.task == "asr" else {},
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
        with self.opener(TREE_URL, timeout=30) as response:
            raw = response.read(2 * 1024**2 + 1)
            if len(raw) > 2 * 1024**2:
                raise ValueError("模型目录响应过大")
            tree = json.loads(raw)
        entry = next(
            (item for item in tree.get("Data", []) if item.get("Key") == name + ".tar.gz"), None
        )
        if not entry or not isinstance(entry.get("Url"), str):
            raise ValueError("官方目录暂未提供此模型，请稍后重试")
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
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            destination = self.root / name
            spec = self.catalog[name]
            if destination.exists():
                raise ValueError("模型目录已存在但不完整，请移走该目录后重试")
            temporary = Path(tempfile.mkdtemp(prefix=".opennotes-download-", dir=self.root))
            if spec.source == "huggingface":
                self._download_huggingface(spec, temporary, destination)
                return
            if spec.runtime == "funasr":
                self._download_snapshot(spec, temporary, destination)
                return
            archive = temporary / "model.tar.gz"
            self._update(name, state="resolving")
            url = self._resolve(name)
            digest = hashlib.sha256()
            received = 0
            with self.opener(url, timeout=30) as response, archive.open("wb") as output:
                total = int(response.headers.get("Content-Length", "0"))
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
            (model_root / "opennotes-model.json").write_text(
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
            message = (
                str(error)
                if isinstance(error, (ValueError, PermissionError))
                else "下载或解压失败，请检查后端网络、磁盘空间后重试"
            )
            self._update(name, state="error", error=message)
        finally:
            if temporary is not None:
                shutil.rmtree(temporary, ignore_errors=True)
            with self.lock:
                self.active = None

    def _download_snapshot(self, spec, temporary, destination):
        """直接下载固定清单中的普通文件；逐文件校验 SHA-256，全部完成后原子安装。"""
        self._update(spec.name, state="resolving")
        base = "https://modelscope.cn/api/v1/models/" + quote(spec.repository, safe="/") + "/repo"
        query = urlencode({"Revision": spec.revision, "Recursive": "true"})
        with self.opener(base + "/files?" + query, timeout=30) as response:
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
            with self.opener(url, timeout=60) as response, target.open("xb") as output:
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
        (extracted / "opennotes-model.json").write_text(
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
        url = f"https://huggingface.co/api/models/{repo}/revision/{spec.revision}?blobs=true"
        with self.opener(url, timeout=30) as response:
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
            url = f"https://huggingface.co/{repo}/resolve/{spec.revision}/{quote(name, safe='/')}"
            length = 0
            with self.opener(url, timeout=60) as response, target.open("xb") as output:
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
