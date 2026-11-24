"""Install the pinned FireRed frontend in a private directory for its worker only."""

import subprocess
import sys
from pathlib import Path

REVISION = "4e7d9aaf4482a47cec1724807026b9b151926eb5"
DIGEST = "bfe474062f659b999b6147652347b472546d63a8fbdcc44888a14b7d71fa6639"


def directory():
    return Path(sys.prefix) / "opt" / ("fireredasr2s-" + REVISION)


def main():
    # The upstream distribution pins the training environment, including
    # a conflicting torch. Import its AED code only in the dedicated process.
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--no-deps",
            "--target",
            str(directory()),
            f"https://codeload.github.com/FireRedTeam/FireRedASR2S/tar.gz/{REVISION}#sha256={DIGEST}",
        ],
        check=True,
    )


if __name__ == "__main__":
    main()
