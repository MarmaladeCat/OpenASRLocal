"""Initialize installer-owned hosting configuration without replacing user settings."""

import json
import subprocess
import sys
from pathlib import Path


def prepare(data):
    data.mkdir(parents=True, exist_ok=True)
    # SID forms work on localized Windows. LocalSystem hosts the SCM service.
    subprocess.run(["icacls.exe", str(data), "/inheritance:r", "/grant:r",
                    "*S-1-5-18:(OI)(CI)F", "*S-1-5-32-544:(OI)(CI)F"], check=True)
    config = data / "host.json"
    if not config.exists():
        with config.open("x", encoding="utf-8") as stream:
            json.dump({"environment": {
                "OPENLOCALASR_DATA": str(data),
                "OPENLOCALASR_HOST": "127.0.0.1",
                "OPENLOCALASR_PORT": "10095",
            }}, stream, indent=2)
    # An existing invalid configuration must fail the install, not be overwritten.
    from openlocalasr.entrypoints.windows_service import configuration
    configuration(config)


if __name__ == "__main__":
    prepare(Path(sys.argv[1]).resolve())
