"""Install one engine into a product-owned native Python 3.12 environment."""

import argparse
import os
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=("funasr", "whisper", "sherpa", "qwen"), required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 12):
        parser.error("use Python 3.12")
    if args.engine == "sherpa" and args.device == "cuda":
        parser.error("the pinned sherpa wheel is CPU-only")
    if (args.directory / "pyvenv.cfg").exists():
        parser.error("choose a new engine environment directory")
    venv.create(args.directory, with_pip=True)
    python = args.directory / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    pip = [str(python), "-m", "pip"]
    if args.engine in {"funasr", "qwen"} or args.device == "cuda":
        index = "cpu" if args.device == "cpu" else "cu128"
        subprocess.run([*pip, "install", "torch==2.9.1", "torchaudio==2.9.1",
                        "--index-url", "https://download.pytorch.org/whl/" + index], check=True)
    subprocess.run([*pip, "install", f"{ROOT}[{args.engine}]"], check=True)
    subprocess.run([*pip, "check"], check=True)
    print("Set deployment.python to:", python.resolve())


if __name__ == "__main__":
    main()
