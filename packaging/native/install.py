"""Install this offline release into its own Python 3.12 environment."""

import argparse
import hashlib
import json
import subprocess
import sys
import venv
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path(__file__).resolve().parent / ".venv")
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 12):
        parser.error("Use Python 3.12 (build baseline: 3.12.10)")
    root = Path(__file__).resolve().parent
    manifest = json.loads((root / "deployment.json").read_text())
    import platform

    system = "windows" if sys.platform == "win32" else "linux"
    arch = {"AMD64": "amd64", "x86_64": "amd64", "aarch64": "arm64", "ARM64": "arm64"}.get(
        platform.machine()
    )
    if (system, arch) != (manifest["platform"], manifest["architecture"]):
        parser.error("This release does not match the current OS/CPU")
    for item in manifest["wheels"]:
        file = root / "wheels" / item["file"]
        if (
            file.parent != root / "wheels"
            or hashlib.sha256(file.read_bytes()).hexdigest() != item["sha256"]
        ):
            raise RuntimeError("Wheel checksum mismatch")
    venv.create(args.directory, with_pip=True)
    python = args.directory / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    subprocess.run(
        [
            str(python),
            "-m",
            "pip",
            "install",
            "--no-index",
            "--find-links",
            str(root / "wheels"),
            "openlocalasr[funasr]==" + manifest["version"],
        ],
        check=True,
    )
    subprocess.run([str(python), "-m", "pip", "check"], check=True)
    print(
        "Installed. Run the environment's python -m openlocalasr or python -m openlocalasr.entrypoints.download_cli."
    )


if __name__ == "__main__":
    main()
