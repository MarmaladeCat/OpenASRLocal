"""Build and export the product's own Docker image with an offline deployment kit."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

from release import identity

ROOT = Path(__file__).resolve().parents[1]


def full_context(context):
    """Send only source and pinned download inputs, never models, environments or credentials."""
    for name in (
        "pyproject.toml",
        "LICENSE",
        "scripts/build-wenet.sh",
        "scripts/fetch-wenet-deps.sh",
        "scripts/local-env.sh",
        "packaging/docker/Dockerfile.full",
    ):
        target = context / name
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copy2(ROOT / name, target)
    shutil.copytree(
        ROOT / "src/openlocalasr",
        context / "src/openlocalasr",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    archives = {
        "build/wenet": ["cmake.tar.gz", "boost.tar.gz", "wenet.tar.gz"],
        ".cache/wenet-deps/archives": [
            "libtorch-2.2.0-cpu.zip",
            "gflags-2.2.2.zip",
            "glog-0.4.0.zip",
            "openfst-1.7.2.1.tar.gz",
            "wetextprocessing-039007e6b819bd40c4c4a0644f3939da1da47e44.tar.gz",
        ],
    }
    for directory, names in archives.items():
        target = context / "seed" / directory
        target.mkdir(parents=True, exist_ok=True)
        for name in names:
            source = ROOT / directory / name
            if source.is_file() and not source.is_symlink():
                shutil.copyfile(source, target / name)
    wheel_dir = context / "wheels"
    wheel_dir.mkdir()
    for package, digest in [
        ("torch", "67e9b1054f435d33af6fa67343f93d73dc2d37013623672d6ffb24ce39b666c2"),
        ("torchaudio", "a5e45f4b20a8e4ea6a920792c21203cc2eb69519aa0433e081d107287c93e1c4"),
    ]:
        wheel = (
            ROOT
            / ".cache/gpu-wheels"
            / f"{package}-2.9.1+cu126-cp312-cp312-manylinux_2_28_x86_64.whl"
        )
        if wheel.is_file() and not wheel.is_symlink():
            with wheel.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                    raise ValueError(f"Invalid cached wheel {wheel.name}")
            shutil.copyfile(wheel, wheel_dir / wheel.name)


def build(arch, network=None, engine="funasr", torch_index="cpu", full=False):
    name, version = identity()
    engines = engine.split(",") if engine != "none" else []
    if set(engines) - {"funasr", "whisper", "sherpa", "qwen"}:
        raise ValueError("unknown engine extra")
    if torch_index != "cpu" and "sherpa" in engines:
        raise ValueError("the pinned sherpa runtime is CPU-only")
    flavor = "" if (engine, torch_index) == ("funasr", "cpu") else "-" + engine.replace(",", "-") + "-" + torch_index
    if full:
        engines, torch_index, flavor = ["catalog"], "cu126", "-full"
    image = f"{name.lower()}:{version}-linux-{arch}{flavor}"
    command = [
        "docker",
        "build",
        "--platform",
        "linux/" + arch,
        "-f",
        "packaging/docker/Dockerfile.full" if full else "packaging/docker/Dockerfile",
        "-t",
        image,
        "--label",
        "org.opencontainers.image.version=" + version,
        "--build-arg", "ENGINE=" + engine,
        "--build-arg", "TORCH_INDEX=" + torch_index,
    ]
    if network:
        command += ["--network", network]
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY", "http_proxy", "https_proxy", "no_proxy"):
        command += ["--build-arg", key]
    for key in ("PIP_INDEX_URL", "PIP_EXTRA_INDEX_URL", "PIP_TRUSTED_HOST", "DEBIAN_MIRROR"):
        if key in os.environ:
            command += ["--build-arg", key]
    if full:
        if "OPENLOCALASR_TORCH_INDEX" in os.environ:
            command += ["--build-arg", "OPENLOCALASR_TORCH_INDEX"]
    if full:
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache/build") as tmp:
            full_context(Path(tmp))
            subprocess.run([*command, "."], cwd=tmp, check=True)
    else:
        subprocess.run([*command, "."], cwd=ROOT, check=True)
    metadata = json.loads(subprocess.check_output(["docker", "image", "inspect", image]))[0]
    if metadata["Os"] != "linux" or metadata["Architecture"] != arch:
        raise RuntimeError("Docker image OS/architecture mismatch")
    variant = "docker-full" if full else "container" + flavor
    output = ROOT / ".cache/build/artifacts/linux" / arch / variant
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / ".cache/build") as temporary:
        payload = Path(temporary) / name
        payload.mkdir()
        for filename in ("compose.yaml", ".env.example", "README.md", "README.zh-CN.md"):
            shutil.copy2(ROOT / "packaging/deployment" / filename, payload)
        for filename in ("service.example.json", "service.cuda.example.json", "openlocalasr.service"):
            shutil.copy2(ROOT / "packaging/deployment" / filename, payload)
        shutil.copy2(ROOT / "scripts/downloader-container.sh", payload)
        if not full and torch_index != "cpu":
            compose = (ROOT / "packaging/compose.cuda.yaml").read_text()
            start, end = compose.index("    build:"), compose.index("    image:")
            compose = compose[:start] + compose[end:]
            compose = compose.replace("openlocalasr:cuda-local", image)
            (payload / "compose.cuda.yaml").write_text(compose)
        shutil.copy2(ROOT / "LICENSE", payload / "LICENSE")
        example = payload / ".env.example"
        example.write_text(example.read_text().replace("@IMAGE@", image))
        if full:
            shutil.copy2(ROOT / "packaging/deployment/compose.gpu.yaml", payload)
        subprocess.run(
            ["docker", "image", "save", "-o", str(payload / "image.tar"), image], check=True
        )
        (payload / "image.json").write_text(
            json.dumps(
                {
                    "product": name,
                    "version": version,
                    "tag": image,
                    "id": metadata["Id"],
                    "platform": "linux/" + arch,
                    "engines": engines,
                    "torchIndex": torch_index,
                },
                indent=2,
            )
            + "\n"
        )
        target = (
            output / f"{name}_{version}_linux_{arch}_{'docker-full' if full else 'docker'}.tar.gz"
        )
        with tarfile.open(target, "w:gz", compresslevel=1) as archive:
            archive.add(payload, arcname=name)
    print(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arch", choices=("amd64", "arm64"), required=True)
    parser.add_argument("--build-network")
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--engine", default="funasr")
    parser.add_argument("--torch-index", choices=("cpu", "cu128"), default="cpu")
    args = parser.parse_args()
    build(args.arch, args.build_network, args.engine, args.torch_index, args.full)
