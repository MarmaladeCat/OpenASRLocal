"""Install the real hash-pinned crcmod fallback offline and run its upstream tests."""

import argparse
import json
import os
import subprocess
import venv
from pathlib import Path

from openlocalasr.entrypoints.source_wheels import CRCMOD_SHA256, crcmod_wheel
from openlocalasr.storage.offline_bundle import digest_file


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Original crcmod-1.7.tar.gz")
    parser.add_argument("--output", type=Path, required=True, help="New test-results directory")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    artifact = crcmod_wheel(args.source, output)
    environment = {k: v for k, v in os.environ.items() if k not in {"PYTHONPATH", "PYTHONHOME"}}
    venv.EnvBuilder(with_pip=True).create(output / "venv")
    python = output / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    commands = [
        [str(python), "-I", "-m", "pip", "--isolated", "install", "--no-index", "--no-deps", str(artifact)],
        [str(python), "-I", "-m", "pip", "check"],
        [str(python), "-I", "-c",
         "from importlib import import_module; m=import_module('crcmod.crcmod'); "
         "assert not m._usingExtension; "
         "assert m.mkCrcFun(0x142F0E1EBA9EA3693, initCrc=0, rev=True, xorOut=0xffffffffffffffff)"
         "(b'123456789') == 0x995dc9bbdf1939fa"],
        [str(python), "-I", "-m", "crcmod.test"],
    ]
    with (output / "checks.log").open("w", encoding="utf-8") as log:
        for command in commands:
            subprocess.run(command, cwd=output, env=environment, stdout=log,
                           stderr=subprocess.STDOUT, timeout=120, check=True)
    (output / "report.json").write_text(json.dumps({
        "passed": True, "source_sha256": CRCMOD_SHA256, "wheel": artifact.name,
        "wheel_sha256": digest_file(artifact),
        "checks": ["no-index installation", "pip check", "Python fallback active",
                   "CRC-64/XZ reference vector", "upstream crcmod.test"],
        "scope": "Actual crcmod computation; not ASR environment/inference acceptance.",
    }, indent=2), encoding="utf-8")
    print("Portable crcmod acceptance passed: " + str(output))


if __name__ == "__main__":
    main()
