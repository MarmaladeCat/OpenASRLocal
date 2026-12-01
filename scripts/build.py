"""Build local, Docker or Windows deployment in a dedicated environment and release it."""

import argparse
import subprocess
import sys
from pathlib import Path

from release import collect, prepare_candidates, source_digest

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--deployment", choices=("local", "docker", "docker-full", "windows", "downloader-linux", "downloader-windows"),
        required=True
    )
    parser.add_argument("--arch", choices=("amd64", "arm64"), default="amd64")
    parser.add_argument("--build-network")
    parser.add_argument("--engine", help="Engine extras; default none for installers, funasr for Docker")
    parser.add_argument("--bundle-python", action="store_true", help="Compatibility flag; native packages always include Python")
    parser.add_argument("--wix-bin", type=Path, help="Windows WiX 3.14.1 binaries")
    parser.add_argument("--native-wheel", type=Path, help="Target-specific prebuilt WeNet data wheel for the downloader")
    parser.add_argument("--torch-index", choices=("cpu", "cu128"), default="cpu")
    args = parser.parse_args()
    if args.deployment == "docker-full" and args.arch != "amd64":
        parser.error("docker-full requires Linux amd64")
    container = args.deployment.startswith("docker")
    args.engine = args.engine or ("funasr" if container else "none")
    downloader = args.deployment.startswith("downloader-")
    target = "windows" if args.deployment in {"windows", "downloader-windows"} else "linux"
    if target == "windows" and args.arch != "amd64":
        parser.error("Windows supports amd64")
    native_wheel = None
    if downloader:
        from downloader_assets import cached_native
        native_wheel = cached_native(target, args.arch, args.native_wheel)
    before = prepare_candidates(target, args.arch)
    command = [
        sys.executable,
        "scripts/" + ("build_image.py" if container else "build_native.py"),
        "--arch",
        args.arch,
    ]
    if args.deployment == "docker-full":
        command += ["--full"]
    if not container:
        command += ["--platform", target]
        command += ["--engine", "none" if downloader else args.engine, "--torch-index", args.torch_index]
        command += ["--bundle-python"]
        if downloader:
            command += ["--downloader", "--native-wheel", str(native_wheel)]
        if args.wix_bin:
            command += ["--wix-bin", str(args.wix_bin)]
    else:
        command += ["--engine", args.engine, "--torch-index", args.torch_index]
    if args.build_network:
        command += ["--build-network", args.build_network]
    subprocess.run(command, cwd=ROOT, check=True)
    if source_digest() != before:
        raise RuntimeError("Product sources changed during build")
    collect(target, args.arch)


if __name__ == "__main__":
    main()
