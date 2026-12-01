"""Run the product downloader from a source checkout with Python 3.12."""

import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openlocalasr.entrypoints.offline_cli import main  # noqa: E402

if __name__ == "__main__":
    main()
