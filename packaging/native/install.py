"""Install this offline release into its own Python 3.12 environment."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import venv
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path(__file__).resolve().parent / ".venv")
    parser.add_argument("--data-owner", default=os.environ.get("SUDO_UID"), help="Linux user/UID or Windows SID")
    parser.add_argument("--migrate-data-from", type=Path, help="old data root; stop LocalASR first")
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
            *(["torch==2.9.1", "torchaudio==2.9.1"] if manifest.get("torch_index") == "cu128" else []),
            "openlocalasr" + ("[" + manifest["engine"] + "]" if manifest["engine"] != "none" else "") + "==" + manifest["version"],
        ],
        check=True,
    )
    subprocess.run([str(python), "-m", "pip", "check"], check=True)
    subprocess.run([str(python), "-m", "openlocalasr.entrypoints.data",
                    *(["--owner", args.data_owner] if args.data_owner else []),
                    *(["--source", str(args.migrate_data_from)] if args.migrate_data_from else [])], check=True)
    print(
        "Installed. Run the environment's python -m openlocalasr or python -m openlocalasr.entrypoints.download_cli."
    )


if __name__ == "__main__":
    main()
