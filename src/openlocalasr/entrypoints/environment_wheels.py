"""Build vetted supplementary wheels on the online preparation machine."""

import base64
import csv
import hashlib
import http.client
import io
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import zipfile
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener

from .. import __version__

WENET_REVISION = "d17059667d6afe0680d19b3a4948ab825ef25105"
WENET_DIGEST = "b328889e72b78db2f33b5882b54b44af4a5665c09fcc881c5b734a0167df43ec"

TORCH_LICENSES = {
    "LICENSE": "d63aaf3622186b2a761832a5704edeef1f25d08f5b9c50ac4e435befc8e348a8",
    "NOTICE": "c2cc7bf0caec7652c2b460a8a470bea1677f241e4ab8e431df34cf17f5a9fec0",
}


def native_licenses(cache, destination, proxy=None):
    """LibTorch archives omit the upstream license files; pin and retain them separately."""
    cache, destination = Path(cache) / "torch-licenses", Path(destination)
    cache.mkdir(parents=True, exist_ok=True)
    destination.mkdir(parents=True, exist_ok=True)
    opener = build_opener(ProxyHandler({"http": proxy, "https": proxy}) if proxy else ProxyHandler())
    for name, expected in TORCH_LICENSES.items():
        path = cache / name
        if not path.is_file():
            sources = [
                f"https://raw.githubusercontent.com/pytorch/pytorch/v2.2.0/{name}",
                f"https://api.github.com/repos/pytorch/pytorch/contents/{name}?ref=v2.2.0",
            ]
            for index, url in enumerate(sources):
                try:
                    request = Request(url, headers={"User-Agent": "OpenLocalASR/" + __version__,
                                      "Accept": "application/vnd.github.raw+json"})
                    with opener.open(request, timeout=20) as response:
                        data = response.read(1024 * 1024 + 1)
                except (OSError, http.client.HTTPException):
                    if index + 1 == len(sources):
                        raise
                    continue
                # Both endpoints must provide exactly the same pinned upstream bytes.
                # A content mismatch is not a transient transport failure.
                if len(data) > 1024 * 1024 or hashlib.sha256(data).hexdigest() != expected:
                    raise ValueError("PyTorch license checksum mismatch: " + name)
                break
            path.write_bytes(data)
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("Cached PyTorch license checksum mismatch: " + name)
        shutil.copy2(path, destination / ("pytorch-2.2.0-" + name + ".txt"))


def prebuilt_native(product_wheel, cache, target=None):
    from ..storage.offline_bundle import target_platform
    target = target or target_platform()
    tag = {"win32": "win_amd64", "linux": "manylinux_2_36_" + target["arch"]}.get(target["os"])
    name = f"openlocalasr_wenet_native-0.0.0+{WENET_REVISION[:12]}-py3-none-{tag}.whl"
    for directory in (Path(cache), Path(product_wheel).parent):
        path = directory / name
        if path.is_file():
            return path.resolve()
    raise ValueError("matching prebuilt wenet-native wheel is required in the release wheelhouse")


def wheel(destination, distribution, version, files, tag="py3-none-any", metadata=None):
    """Data-only wheel: no setup.py, entry-point hooks or archive installation scripts."""
    info = f"{distribution}-{version}.dist-info"
    files = dict(files)
    files[info + "/METADATA"] = metadata if metadata is not None else (
        f"Metadata-Version: 2.1\nName: {distribution.replace('_', '-')}\nVersion: {version}\n"
    ).encode()
    files[info + "/WHEEL"] = (
        f"Wheel-Version: 1.0\nGenerator: OpenLocalASR\nRoot-Is-Purelib: true\nTag: {tag}\n"
    ).encode()
    records = io.StringIO()
    writer = csv.writer(records, lineterminator="\n")
    target = Path(destination) / f"{distribution}-{version}-{tag}.whl"
    # Publish by replacement so an interrupted rebuild cannot corrupt a prior
    # candidate or another cache entry hard-linked to that candidate.
    with tempfile.TemporaryDirectory(dir=destination, prefix=".wheel-") as temporary:
        # A full distribution filename inside the temporary directory can cross
        # Windows MAX_PATH even when the final wheel path fits (metadata caches
        # already include a source hash). The staging file needs no wheel name.
        candidate = Path(temporary) / "wheel"
        _write_wheel(candidate, files, info, records, writer)
        candidate.replace(target)
    return target


def _write_wheel(target, files, info, records, writer):
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, source in sorted(files.items()):
            data = source.read_bytes() if isinstance(source, Path) else source
            entry = zipfile.ZipInfo(name, (2020, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data)
            digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
            writer.writerow((name, "sha256=" + digest, len(data)))
        writer.writerow((info + "/RECORD", "", ""))
        entry = zipfile.ZipInfo(info + "/RECORD", (2020, 1, 1, 0, 0, 0))
        entry.compress_type = zipfile.ZIP_DEFLATED
        entry.external_attr = 0o100644 << 16
        archive.writestr(entry, records.getvalue())


def source_wheel(destination, engine, proxy=None):
    from .install_firered import DIGEST, REVISION
    firered = engine == "firered"
    repo, revision, expected, package = (
        ("FireRedTeam/FireRedASR2S", REVISION, DIGEST, "fireredasr2s") if firered else
        ("wenet-e2e/wenet", WENET_REVISION, WENET_DIGEST, "wenet"))
    opener = build_opener(ProxyHandler({"http": proxy, "https": proxy}) if proxy else ProxyHandler())
    with opener.open(f"https://codeload.github.com/{repo}/tar.gz/{revision}", timeout=90) as response:
        data = response.read(64 * 1024**2 + 1)
    if len(data) > 64 * 1024**2 or hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("supplementary frontend source SHA256 mismatch")
    files = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for entry in archive:
            parts = Path(entry.name).parts[1:]
            if not parts or parts[0] not in {package, "LICENSE", "LICENSE.txt"}:
                continue
            # This CLI alias is unrelated to our imported inference frontend.
            if firered and parts == ("fireredasr2s", "fireredasr2s-cli") and entry.issym():
                continue
            if not entry.isfile():
                if not entry.isdir():
                    raise ValueError("frontend source contains a link or special file")
                continue
            if ".." in parts or entry.size > 32 * 1024**2:
                raise ValueError("invalid frontend source file")
            name = "/".join(parts)
            if parts[0].startswith("LICENSE"):
                name = package + "/UPSTREAM_LICENSE"
            files[name] = archive.extractfile(entry).read()
    if package + "/__init__.py" not in files:
        raise ValueError("frontend source package is incomplete")
    return wheel(destination, "openlocalasr_" + package, "0.0.0+" + revision[:12], files)


def native_wheel(destination, product_wheel, cache, proxy=None, target=None, inputs=None):
    """Build Linux WeNet with the product's pinned, architecture-matched recipe."""
    from ..storage.offline_bundle import target_platform
    target = target or target_platform()
    if target["os"] != "linux" or target["arch"] not in {"x86_64", "aarch64"}:
        raise ValueError("use the matching prebuilt Windows WeNet wheel")
    platform = "linux/" + ("amd64" if target["arch"] == "x86_64" else "arm64")
    if not shutil.which("docker"):
        raise ValueError("WeNet native preparation needs Docker on the online machine; the offline service does not")
    cache = Path(cache).resolve()
    cache.mkdir(parents=True, exist_ok=True)
    work = cache / "work"
    work.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache, prefix="native-build-") as temporary:
        context = Path(temporary)
        scripts = context / "scripts"
        scripts.mkdir()
        required = {"build-wenet.sh", "fetch-wenet-deps.sh", "local-env.sh"}
        with zipfile.ZipFile(product_wheel) as archive:
            for filename in required:
                names = [name for name in archive.namelist()
                         if name.endswith("/share/openlocalasr/native/" + filename)]
                if len(names) != 1:
                    raise ValueError("product wheel is missing its pinned native build recipe")
                (scripts / filename).write_bytes(archive.read(names[0]))
        # local-env.sh locates the project with pyproject.toml.
        (context / "pyproject.toml").write_text("[project]\nname='openlocalasr-native-build'\n")
        shutil.copytree(scripts, work / "scripts", dirs_exist_ok=True)
        shutil.copy2(context / "pyproject.toml", work / "pyproject.toml")
        arch = target["arch"]
        build = work / "build" / ("wenet" if arch == "x86_64" else "wenet-aarch64")
        dependencies = work / ".cache/wenet-deps"
        if arch == "aarch64":
            dependencies /= "aarch64"
        if inputs:
            inputs = Path(inputs)
            build.mkdir(parents=True, exist_ok=True)
            (dependencies / "archives").mkdir(parents=True, exist_ok=True)
            for name in ("wenet.tar.gz", "boost.tar.gz",
                         "cmake.tar.gz" if arch == "x86_64" else "cmake-aarch64.tar.gz"):
                if (inputs / name).is_file():
                    shutil.copy2(inputs / name, build / ("cmake.tar.gz" if name.startswith("cmake") else name))
            for source in (inputs / "dependencies").glob("*"):
                if source.is_file() and not (arch == "aarch64" and source.name == "libtorch-2.2.0-cpu.zip"):
                    shutil.copy2(source, dependencies / "archives" / source.name)
        (context / "Dockerfile").write_text(
            "FROM python:3.12.10-slim-bookworm\n"
            "RUN apt-get update && apt-get install -y --no-install-recommends "
            "build-essential curl unzip ca-certificates && rm -rf /var/lib/apt/lists/*\n"
            "WORKDIR /work\n"
        )
        image = "openlocalasr-wenet-build:py3.12.10-" + arch
        environment = dict(os.environ)
        if proxy:
            environment.update(HTTP_PROXY=proxy, HTTPS_PROXY=proxy, http_proxy=proxy, https_proxy=proxy,
                               NO_PROXY="", no_proxy="")
        proxy_names = [name for name in ("HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "http_proxy", "https_proxy", "no_proxy")
                       if name in environment]
        proxy_args = [arg for name in proxy_names for arg in ("--build-arg", name)]
        subprocess.run(["docker", "build", "--platform", platform, "--network", "host", *proxy_args,
                        "-t", image, str(context)], env=environment, check=True, stdout=subprocess.DEVNULL)
        # Keep downloaded archives, extracted sources and compiler outputs across
        # retries. BuildKit failure layers would otherwise lose those downloads.
        script = (
            "OPENLOCALASR_PYTHON=python bash scripts/build-wenet.sh && "
            "LD_LIBRARY_PATH=/work/runtime/lib ldd /work/runtime/websocket_server_main > /work/runtime/linked-libraries.txt && "
            "! grep -q 'not found' /work/runtime/linked-libraries.txt && "
            "mkdir -p /work/runtime/licenses && "
            "find /usr/share/doc -name copyright -exec cp --parents '{}' /work/runtime/licenses/ ';' && "
            "find /work/.cache/wenet-deps /work/third_party/sources "
            "-type f \\( -iname '*license*' -o -iname 'copying*' -o -iname 'notice*' \\) "
            "-exec cp --parents '{}' /work/runtime/licenses/ ';' && "
            "awk '$2 == \"=>\" && $3 ~ /^\\// {print $3}' /work/runtime/linked-libraries.txt | "
            "while read -r library; do case \"${library##*/}\" in "
            "libc.so.6|libm.so.6|libpthread.so.0|libdl.so.2|librt.so.1) ;; "
            "*) cp -n -L \"$library\" /work/runtime/lib/ ;; esac; done"
        )
        subprocess.run(["docker", "run", "--rm", "--platform", platform, "--network", "host",
                        "--user", f"{os.getuid()}:{os.getgid()}", "-v", str(work) + ":/work",
                        *[arg for name in proxy_names for arg in ("-e", name)],
                        image, "bash", "-ec", script], env=environment, check=True)
        runtime = work / "runtime"
        native_licenses(cache, runtime / "licenses", proxy)
        shutil.copy2(build / "boost_1_75_0/LICENSE_1_0.txt", runtime / "licenses/boost-1.75.0.txt")
        if arch == "aarch64":
            with zipfile.ZipFile(dependencies / "archives/torch-2.2.0-aarch64.whl") as archive:
                for name in ("LICENSE", "NOTICE"):
                    (runtime / "licenses" / ("torch-wheel-" + name + ".txt")).write_bytes(
                        archive.read("torch-2.2.0.dist-info/" + name))
        files = {"openlocalasr_wenet_native/__init__.py": b"# Pinned native runtime assets.\n"}
        for path in runtime.rglob("*"):
            if path.is_file() and "wenet" not in path.relative_to(runtime).parts:
                files["openlocalasr_wenet_native/" + path.relative_to(runtime).as_posix()] = path.resolve()
        files["openlocalasr_wenet_native/provenance.json"] = json.dumps({
            "revision": WENET_REVISION, "source_sha256": WENET_DIGEST,
            "platform": target, "glibc": "2.36", "binary": "websocket_server_main",
        }).encode()
        return wheel(destination, "openlocalasr_wenet_native", "0.0.0+" + WENET_REVISION[:12],
                     files, "py3-none-manylinux_2_36_" + target["arch"])
