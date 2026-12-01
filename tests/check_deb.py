"""Offline dpkg lifecycle, persistent state and installed private-runtime HTTP checks."""

import argparse
import hashlib
import json
import os
import subprocess
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True)
    args = parser.parse_args()
    package = args.package.resolve()
    arch = subprocess.check_output(["dpkg-deb", "-f", str(package), "Architecture"], text=True).strip()
    results = ROOT / "test-results" / ("deb-" + arch + "-" + uuid.uuid4().hex[:8])
    results.mkdir(parents=True)
    # No host service/data is mounted. policy-rc.d correctly blocks starts without systemd.
    script = r"""
set -eu
printf '#!/bin/sh\nexit 101\n' > /usr/sbin/policy-rc.d
chmod 755 /usr/sbin/policy-rc.d
dpkg -i /candidate.deb
test -f /usr/lib/systemd/system/openlocalasr.service
test -L /etc/systemd/system/multi-user.target.wants/openlocalasr.service
printf '\n# retention fixture\n' >> /etc/openlocalasr/service.env
mkdir -p /var/lib/OpenASR/localasr/models
echo retained > /var/lib/OpenASR/localasr/models/fixture.txt
chown -R openlocalasr:openlocalasr /var/lib/OpenASR/localasr
runuser -u openlocalasr -- sh -c 'export OPENLOCALASR_DATA=/var/lib/OpenASR/localasr; exec sh /opt/openlocalasr/run.sh' > /state/service.log 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
/opt/openlocalasr/python/bin/python3.12 - <<'PY'
import json,time
from urllib.request import urlopen
deadline=time.monotonic()+120
while True:
    try:
        with urlopen("http://127.0.0.1:10095/health",timeout=5) as r:
            assert r.status==200
        with urlopen("http://127.0.0.1:10095/admin",timeout=5) as r:
            assert b"deploymentForm" in r.read()
        break
    except OSError:
        if time.monotonic()>deadline: raise
        time.sleep(.5)
PY
kill "$pid"
wait "$pid" || true
trap - EXIT
dpkg -i /candidate.deb
grep -q 'retention fixture' /etc/openlocalasr/service.env
test "$(cat /var/lib/OpenASR/localasr/models/fixture.txt)" = retained
dpkg -r openlocalasr
test ! -f /opt/openlocalasr/run.sh
test -f /etc/openlocalasr/service.env
test -f /var/lib/OpenASR/localasr/models/fixture.txt
dpkg -i /candidate.deb
grep -q 'retention fixture' /etc/openlocalasr/service.env
dpkg --purge openlocalasr
test ! -f /etc/openlocalasr/service.env
test -f /var/lib/OpenASR/localasr/models/fixture.txt
"""
    (results / "lifecycle.sh").write_text(script)
    started = time.monotonic()
    with (results / "dpkg.log").open("w") as log:
        subprocess.run(["docker", "run", "--rm", "--platform", "linux/" + arch, "--network", "none",
                        "-v", f"{package}:/candidate.deb:ro", "-v", f"{results}:/state",
                        "-e", "LD_LIBRARY_PATH=/opt/openlocalasr/python/lib",
                        "openlocalasr-native:py3.12.10-" + arch, "sh", "/state/lifecycle.sh"],
                       stdout=log, stderr=subprocess.STDOUT, check=True, timeout=900)
    (results / "report.json").write_text(json.dumps({
        "status": "passed", "architecture": arch, "sha256": hashlib.sha256(package.read_bytes()).hexdigest(),
        "checks": ["offline-dpkg-install", "systemd-enabled", "service-account-HTTP",
                   "same-version-upgrade", "remove-retains-data-config", "reinstall", "purge-retains-models"],
        "systemd_runtime": "not exercised in this non-systemd container",
        "seconds": time.monotonic() - started, "uid": os.getuid(),
    }, indent=2))
    print("PASS deb lifecycle:", results)


if __name__ == "__main__":
    main()
