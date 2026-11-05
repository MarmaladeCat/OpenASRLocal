"""Start the isolated local service or download a model."""

import os
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
python = root / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
if not python.is_file():
    raise SystemExit("Run Python 3.12 install.py first")
arguments = sys.argv[1:]
download = arguments[:1] == ["download"]
module = "openlocalasr.entrypoints.download_cli" if download else "openlocalasr"
environment = dict(os.environ)
environment.setdefault("OPENLOCALASR_MODELS_DIR", str(root / "runtime/models"))
raise SystemExit(
    subprocess.call(
        [str(python), "-m", module, *(arguments[1:] if download else arguments)], env=environment
    )
)
