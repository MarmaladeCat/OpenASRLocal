"""Build optional self-contained engine bundles in isolated Python 3.12.10 environments."""

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from release import artifact_filename, identity, source_digest

ROOT = Path(__file__).resolve().parents[1]


def run(command, **kwargs):
    subprocess.run(list(map(str, command)), check=True, **kwargs)


def wheels(work, engine="funasr", torch_index="cpu"):
    output = work / "payload/wheels"
    output.mkdir(parents=True, exist_ok=True)
    project = work / "project"
    if project.exists():
        shutil.rmtree(project)
    project.mkdir()
    shutil.copy2(ROOT / "pyproject.toml", project)
    shutil.copy2(ROOT / "LICENSE", project)
    shutil.copytree(ROOT / "src", project / "src")
    (project / "scripts").mkdir()
    for name in ("build-wenet.sh", "fetch-wenet-deps.sh", "local-env.sh"):
        shutil.copy2(ROOT / "scripts" / name, project / "scripts" / name)
    pip = [sys.executable, "-m", "pip"]
    run([*pip, "wheel", "--no-deps", "--wheel-dir", output, project])
    engines = set(engine.split(",")) if engine != "none" else set()
    if not engines <= {"funasr", "whisper", "qwen", "sherpa"}:
        raise ValueError("unknown engine extra")
    if torch_index != "cpu" and "sherpa" in engines:
        raise ValueError("sherpa is CPU-only; package it separately")
    torch = bool(engines & {"funasr", "qwen"}) or (bool(engines) and torch_index != "cpu")
    if torch:
        run(
        [
            *pip,
            "download",
            "--no-deps",
            "--only-binary=:all:",
            "--dest",
            output,
            "--index-url",
            "https://download.pytorch.org/whl/" + torch_index,
            "torch==2.9.1",
            "torchaudio==2.9.1",
        ]
        )
    selected = [next(output.glob("torch-*.whl")), next(output.glob("torchaudio-*.whl"))] if torch else []
    run(
        [
            *pip,
            "wheel",
            "--prefer-binary",
            "--wheel-dir",
            output,
            "--find-links",
            output,
            *selected,
            *(["webviewpy==1.5.1"] if os.name == "nt" else []),
            "openlocalasr" + ("[" + engine + "]" if engines else "") + "==" + identity()[1],
        ]
    )


def bundle_python(work, engine):
    """Copy the isolated interpreter, not a non-relocatable developer venv."""
    payload = work / "payload"
    target = payload / "python"
    base = Path(sys.base_prefix)
    if os.name == "nt":
        def ignore(directory, names):
            excluded = {"__pycache__", "site-packages"}
            if Path(directory) == base:
                excluded.add("Scripts")
            return [name for name in names if name in excluded]

        # Preserve Lib/venv/scripts/nt: its redirectors create managed environments.
        shutil.copytree(base, target, ignore=ignore)
        packages = target / "Lib/site-packages"
    else:
        target.mkdir()
        (target / "bin").mkdir()
        shutil.copy2(base / "bin/python3.12", target / "bin/python3.12")
        shutil.copytree(base / "lib/python3.12", target / "lib/python3.12",
                        ignore=shutil.ignore_patterns("__pycache__", "site-packages"))
        for file in (base / "lib").glob("libpython3.12.so*"):
            shutil.copy2(file, target / "lib" / file.name)
        packages = target / "lib/python3.12/site-packages"
        # Bundle non-glibc shared libraries required by Python. glibc/loader belong to the host.
        binaries = [target / "bin/python3.12", *target.rglob("*.so")]
        for pattern in ("libgomp.so.1", "libsndfile.so.1", "libstdc++.so.6", "libgcc_s.so.1"):
            for library in Path("/usr/lib").glob("*/" + pattern):
                shutil.copy2(library, target / "lib" / library.name)
                binaries.append(library)
        excluded = {"libc.so.6", "libm.so.6", "libpthread.so.0", "libdl.so.2", "librt.so.1", "libutil.so.1"}
        for binary in binaries:
            output = subprocess.run(["ldd", str(binary)], capture_output=True, text=True, check=False).stdout
            for line in output.splitlines():
                fields = line.split()
                if len(fields) >= 3 and fields[1] == "=>" and fields[2].startswith("/"):
                    library = Path(fields[2])
                    destination = target / "lib" / library.name
                    if library.name not in excluded and library.resolve() != destination.resolve():
                        shutil.copy2(library, destination)
        licenses = payload / "licenses/system"
        licenses.mkdir(parents=True)
        for directory in Path("/usr/share/doc").iterdir():
            copyright_file = directory / "copyright"
            if copyright_file.is_file():
                shutil.copy2(copyright_file, licenses / (directory.name + ".copyright"))
    gpu_dependencies = [str(file) for file in (payload / "wheels").glob("torch-*.whl")] if engine == "whisper" else []
    run([sys.executable, "-m", "pip", "install", "--no-compile", "--no-index", "--find-links", payload / "wheels",
         "--target", packages, "openlocalasr" + ("[" + engine + "]" if engine != "none" else "") +
         "==" + identity()[1], *gpu_dependencies,
         *(["webviewpy==1.5.1"] if os.name == "nt" else [])])
    # Keep pip/venv available for optional managed environments installed from the web console.
    run([sys.executable, "-m", "pip", "install", "--no-compile", "--target", packages, "pip==25.0.1"])


def downloader_layout(payload, platform):
    """Expose one platform launcher; keep all implementation files under app/."""
    app = payload / "app"
    entries = list(payload.iterdir())
    app.mkdir()
    for entry in entries:
        shutil.move(str(entry), app / entry.name)
    shutil.copy2(ROOT / "packaging/downloader/launch.py", app / "launch.py")
    launcher = "downloader.cmd" if platform == "windows" else "downloader.sh"
    for filename in (launcher, "README.txt"):
        shutil.copy2(ROOT / "packaging/downloader" / filename, payload / filename)
    if platform == "linux":
        (payload / launcher).chmod(0o755)


def check_downloader_glibc(runtime):
    """Reject Python, extension or bundled-library wheels above the host baseline."""
    maximum = (2, 27)
    for file in runtime.rglob("*"):
        if not file.is_file():
            continue
        with file.open("rb") as stream:
            if stream.read(4) != b"\x7fELF":
                continue
        versions = subprocess.check_output(["readelf", "--version-info", file], text=True)
        required = [tuple(map(int, match.split(".")))
                    for match in re.findall(r"\bGLIBC_(\d+(?:\.\d+)+)", versions)]
        if required and max(required) > maximum:
            raise RuntimeError(f"Downloader requires glibc {max(required)} above 2.27: {file}")


def build(args):
    name, version = identity()
    if args.platform == "windows" and (
        os.name != "nt" or args.arch != "amd64" or sys.version_info[:3] != (3, 12, 10)
    ):
        raise RuntimeError("Build Windows amd64 in the isolated Windows Python 3.12.10 environment")
    if not args.bundle_python:
        raise ValueError("Native installers and downloader ZIPs require private Python")
    fingerprint = source_digest()
    variant = ("downloader-" if args.downloader else "") + ("bundled-" if args.bundle_python else "wheels-") + args.engine.replace(",", "-") + "-" + args.torch_index
    work = ROOT / ".cache/build/native" / (args.platform + "-" + args.arch + "-" + variant)
    payload = work / "payload"
    if payload.exists():
        # Framework bytecode from earlier bundles can exceed legacy Win32 MAX_PATH.
        shutil.rmtree("\\\\?\\" + str(payload) if os.name == "nt" else payload)
    payload.mkdir(parents=True)
    if args.platform == "linux":
        image = ("openlocalasr-downloader:py3.12.10-bionic-" if args.downloader
                 else "openlocalasr-native:py3.12.10-") + args.arch
        mirror_key = "UBUNTU_MIRROR" if args.downloader else "DEBIAN_MIRROR"
        run(["docker", "build", "--platform", "linux/" + args.arch,
             *(["--network", args.build_network] if args.build_network else []),
             *(["--build-arg", mirror_key + "=" + os.environ[mirror_key]]
               if mirror_key in os.environ else []),
             "-t", image, ROOT / ("packaging/downloader" if args.downloader else "packaging/native")])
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
        for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY", "PIP_INDEX_URL",
                    "PIP_EXTRA_INDEX_URL", "PIP_TRUSTED_HOST"):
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
                "--engine", args.engine, "--torch-index", args.torch_index,
                *(["--bundle-python"] if args.bundle_python else []),
                *(["--downloader"] if args.downloader else []),
            ]
        )
        environment = {"image": image, "platform": "linux/" + args.arch,
                       "image_id": subprocess.check_output(["docker", "image", "inspect", image,
                                                            "--format", "{{.Id}}"], text=True).strip(),
                       "host_baseline": ("glibc 2.27 (Ubuntu 18.04) or newer" if args.downloader
                                         else "glibc 2.36 (Debian 12) or newer")}
    else:
        wheels(work, args.engine, args.torch_index)
        if args.bundle_python:
            bundle_python(work, args.engine)
        environment = {"python": platform.python_version(), "os": "windows"}
    if not args.downloader:
        for filename in ("run.py", "run.cmd" if args.platform == "windows" else "run.sh"):
            shutil.copy2(ROOT / "packaging/native" / filename, payload)
        for filename in ("README.md", "README.zh-CN.md"):
            shutil.copy2(ROOT / "packaging/native" / filename, payload / filename)
    native_assets = []
    if args.downloader:
        from downloader_assets import native_asset
        asset = Path(args.native_wheel)
        native_assets.append(native_asset(asset, args.platform, args.arch))
        shutil.copy2(asset, payload / "wheels" / asset.name)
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
                "engine": args.engine,
                "torch_index": args.torch_index,
                "bundled_python": args.bundle_python,
                "purpose": "downloader" if args.downloader else "service",
                "wheels": rows,
                "native_environments": native_assets,
            },
            indent=2,
        )
        + "\n"
    )
    if args.downloader:
        downloader_layout(payload, args.platform)
    if source_digest() != fingerprint:
        raise RuntimeError("Sources changed while building the native bundle")
    output = ROOT / ".cache/build/artifacts" / args.platform / args.arch / variant
    output.mkdir(parents=True, exist_ok=True)
    if args.downloader:
        native_output = output.parent / "wenet-native"
        native_output.mkdir(exist_ok=True)
        shutil.copy2(args.native_wheel, native_output / Path(args.native_wheel).name)
    extension = ".zip" if args.downloader else ".msi" if args.platform == "windows" else ".deb"
    for suffix in (".zip", ".msi", ".deb"):
        for old in output.glob("*" + suffix):
            old.unlink()
    destination = output / artifact_filename(name, version, args.platform, args.arch, variant, extension)
    if args.downloader:
        with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
            for file in sorted(payload.rglob("*")):
                if file.is_file():
                    archive.write(file, file.relative_to(payload).as_posix())
    else:
        from build_installers import deb, msi
        if args.platform == "linux":
            deb(payload, destination, version, args.arch, image)
        else:
            msi(payload, destination, version, args.wix_bin)
    print(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", choices=("linux", "windows"), default="linux")
    parser.add_argument("--arch", choices=("amd64", "arm64"), default="amd64")
    parser.add_argument("--build-network")
    parser.add_argument("--engine", default="funasr")
    parser.add_argument("--torch-index", choices=("cpu", "cu128"), default="cpu")
    parser.add_argument("--bundle-python", action="store_true")
    parser.add_argument("--downloader", action="store_true", help="Label the private-Python package as the standalone downloader")
    parser.add_argument("--native-wheel", type=Path)
    parser.add_argument("--wix-bin", type=Path)
    parser.add_argument("--inside", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--work", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.inside:
        wheels(args.work, args.engine, args.torch_index)
        if args.bundle_python:
            bundle_python(args.work, args.engine)
            if args.downloader:
                check_downloader_glibc(args.work / "payload/python")
    else:
        build(args)
