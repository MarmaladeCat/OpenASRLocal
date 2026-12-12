"""Real downloader with a test-only pause after publishing its fixture export."""

import asyncio
import sys
from pathlib import Path

from openlocalasr.api.downloader import main

if __name__ == "__main__":
    release = Path(sys.argv.pop(1))
    original = asyncio.create_subprocess_exec
    wrapper = f"""
import time
from pathlib import Path
from openlocalasr.entrypoints import download_worker as w
original = w.digest_file
def delayed(path):
    if str(path).endswith('.tar.bz2'):
        w.event(phase='packaging', item='fixture-published')
        while not Path({str(release)!r}).exists():
            time.sleep(.05)
    return original(path)
w.digest_file = delayed
w.main()
"""

    async def spawn(*args, **kwargs):
        if args[0] == "taskkill":
            return await original(*args, **kwargs)
        with (release.parent / "fixture-worker.log").open("ab") as log:
            kwargs["stderr"] = log
            return await original(sys.executable, "-B", "-u", "-c", wrapper, **kwargs)

    asyncio.create_subprocess_exec = spawn
    main()
