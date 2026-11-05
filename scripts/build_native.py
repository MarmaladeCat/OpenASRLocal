"""Build offline Linux/Windows CPU deployment bundles in Python 3.12.10 environments."""

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from release import identity, source_digest

ROOT = Path(__file__).resolve().parents[1]


def run(command, **kwargs):
    subprocess.run(list(map(str, command)), check=True, **kwargs)


def wheels(work):
    output = work / "payload/wheels"
    output.mkdir(parents=True, exist_ok=True)
    project = work / "project"
    if project.exists():
        shutil.rmtree(project)
    project.mkdir()
    shutil.copy2(ROOT / "pyproject.toml", project)
    shutil.copy2(ROOT / "LICENSE", project)
    shutil.copytree(ROOT / "src", project / "src")
    pip = [sys.executable, "-m", "pip"]
    run([*pip, "wheel", "--no-deps", "--wheel-dir", output, project])
    run(
        [
            *pip,
            "download",
            "--no-deps",
            "--only-binary=:all:",
            "--dest",
            output,
            "--index-url",
            "https://download.pytorch.org/whl/cpu",
            "torch==2.9.1",
            "torchaudio==2.9.1",
        ]
    )
    cpu = [next(output.glob("torch-*.whl")), next(output.glob("torchaudio-*.whl"))]
    run(
        [
            *pip,
            "wheel",
            "--prefer-binary",
            "--wheel-dir",
            output,
            "--find-links",
            output,
            *cpu,
            "openlocalasr[funasr]==" + identity()[1],
        ]
    )


def build(args):
    name, version = identity()
    if args.platform == "windows" and (
        os.name != "nt" or args.arch != "amd64" or sys.version_info[:3] != (3, 12, 10)
    ):
        raise RuntimeError("Build Windows amd64 in the isolated Windows Python 3.12.10 environment")
    fingerprint = source_digest()
    work = ROOT / ".cache/build/native" / (args.platform + "-" + args.arch)
    payload = work / "payload"
    if payload.exists():
        shutil.rmtree(payload)
    payload.mkdir(parents=True)
    if args.platform == "linux":
        image = "python:3.12.10-slim-bookworm"
        command = [
            "docker",
            "run",
            "--rm",
            "--platform",
            "linux/" + args.arch,
            "--user",
            f"{os.getuid()}:{os.getgid()}",
        ]
        if args.build_network:
            command += ["--network", args.build_network]
        for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY"):
            command += ["-e", key]
        cache = ROOT / ".cache/build/pip"
        cache.mkdir(parents=True, exist_ok=True)
        run(
            [
                *command,
                "-e",
                "HOME=/work",
                "-e",
                "PIP_CACHE_DIR=/pip-cache",
                "-v",
                f"{ROOT}:/source:ro",
                "-v",
                f"{work}:/work",
                "-v",
                f"{cache}:/pip-cache",
                image,
                "python",
                "/source/scripts/build_native.py",
                "--inside",
                "--work",
                "/work",
            ]
        )
        environment = {"image": image, "platform": "linux/" + args.arch}
    else:
        wheels(work)
        environment = {"python": platform.python_version(), "os": "windows"}
    for filename in ("install.py", "run.py", "README.md", "README.zh-CN.md"):
        shutil.copy2(ROOT / "packaging/native" / filename, payload)
    shutil.copy2(ROOT / "LICENSE", payload / "LICENSE")
    rows = [
        {"file": file.name, "sha256": hashlib.sha256(file.read_bytes()).hexdigest()}
        for file in sorted((payload / "wheels").glob("*.whl"))
    ]
    (payload / "deployment.json").write_text(
        json.dumps(
            {
                "product": name,
                "version": version,
                "platform": args.platform,
                "architecture": args.arch,
                "environment": environment,
                "wheels": rows,
            },
            indent=2,
        )
        + "\n"
    )
    if source_digest() != fingerprint:
        raise RuntimeError("Sources changed while building the native bundle")
    output = ROOT / ".cache/build/artifacts" / args.platform / args.arch / "local"
    output.mkdir(parents=True, exist_ok=True)
    for old in output.glob("*.zip"):
        old.unlink()
    destination = output / f"{name}_{version}_{args.platform}_{args.arch}_local.zip"
    with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
        for file in sorted(payload.rglob("*")):
            if file.is_file():
                archive.write(file, file.relative_to(payload).as_posix())
    print(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", choices=("linux", "windows"), default="linux")
    parser.add_argument("--arch", choices=("amd64", "arm64"), default="amd64")
    parser.add_argument("--build-network")
    parser.add_argument("--inside", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--work", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.inside:
        wheels(args.work)
    else:
        build(args)
