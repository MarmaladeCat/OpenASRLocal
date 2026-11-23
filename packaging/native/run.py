"""Start the isolated local service or download a model."""

import os
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
python = root / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
if (root / "python").is_dir():
    python = root / "python" / ("python.exe" if os.name == "nt" else "bin/python3.12")
if not python.is_file():
    raise SystemExit("Run Python 3.12 install.py first")
arguments = sys.argv[1:]
download = arguments[:1] == ["download"]
module = "openlocalasr.entrypoints.download_cli" if download else "openlocalasr"
environment = dict(os.environ)
environment.setdefault("OPENLOCALASR_WHEELHOUSE", str(root / "wheels"))
command = [str(python), "-m", module, *(arguments[1:] if download else arguments)]
if os.name != "nt":
    os.execve(str(python), command, environment)
raise SystemExit(
    subprocess.call(
        command, env=environment
    )
)
