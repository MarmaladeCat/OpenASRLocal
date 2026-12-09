"""Start the isolated local service or download a model."""

import os
import subprocess
import sys
from pathlib import Path

from openlocalasr.foundation.certificates import configure_certificates

configure_certificates()
root = Path(__file__).resolve().parent
python = root / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
if (root / "python").is_dir():
    python = root / "python" / ("python.exe" if os.name == "nt" else "bin/python3.12")
if not python.is_file():
    raise SystemExit("Run Python 3.12 install.py first")
arguments = sys.argv[1:]
download = arguments[:1] == ["download"]
service = arguments[:1] == ["service"]
module = ("openlocalasr.entrypoints.windows_service" if service else
          "openlocalasr.entrypoints.download_cli" if download else "openlocalasr")
environment = dict(os.environ)
environment.pop("PYTHONHOME", None)
environment.pop("PYTHONPATH", None)
environment["PYTHONDONTWRITEBYTECODE"] = "1"
environment.setdefault("OPENLOCALASR_WHEELHOUSE", str(root / "wheels"))
command = [str(python), "-m", module, *(arguments[1:] if download or service else arguments)]
if os.name != "nt":
    os.execve(str(python), command, environment)
raise SystemExit(
    subprocess.call(
        command, env=environment
    )
)
