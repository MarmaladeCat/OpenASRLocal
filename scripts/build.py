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
        "--deployment", choices=("local", "docker", "docker-full", "windows", "downloader-linux", "downloader-windows"), required=True
    )
    parser.add_argument("--arch", choices=("amd64", "arm64"), default="amd64")
    parser.add_argument("--build-network")
    parser.add_argument("--engine", default="funasr", help="Engine extras, comma-separated; none for control-only")
    parser.add_argument("--bundle-python", action="store_true", help="Include a private Python and installed engine in native ZIP")
    parser.add_argument("--torch-index", choices=("cpu", "cu128"), default="cpu")
    args = parser.parse_args()
    if args.deployment == "docker-full" and args.arch != "amd64":
        parser.error("docker-full requires Linux amd64")
    container = args.deployment.startswith("docker")
    downloader = args.deployment.startswith("downloader-")
    target = "windows" if args.deployment in {"windows", "downloader-windows"} else "linux"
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
        if args.bundle_python or downloader:
            command += ["--bundle-python"]
        if downloader:
            command += ["--downloader"]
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
