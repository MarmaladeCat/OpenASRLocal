"""Owned listener: replace only outbound HEAD transport, retain real admission/API."""
import asyncio
from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
import runpy
import sys
import time
from types import SimpleNamespace

from aiohttp import ClientSession

state = Path(os.environ["OPENLOCALASR_DATA"])
state.mkdir(parents=True, exist_ok=True)
active = 0


def record(**fields):
    with (state / "heads.jsonl").open("a") as stream:
        stream.write(json.dumps({"at": time.monotonic(), **fields}) + "\n")


@asynccontextmanager
async def head(self, url, **kwargs):
    global active
    active += 1
    record(event="start", method="HEAD", url=url, active=active,
           redirects=kwargs["allow_redirects"])
    try:
        config = state / "fixture.json"
        delay = json.loads(config.read_text()).get("delay", .03) if config.exists() else .03
        await asyncio.sleep(delay)
        yield SimpleNamespace(status=200)
    finally:
        active -= 1
        record(event="end", active=active)


ClientSession.head = head
kind = sys.argv.pop(1)
source = Path(os.environ.get("ADMISSION_SOURCE_ROOT", Path(__file__).resolve().parents[1]))
if kind == "service":
    runpy.run_module("openlocalasr", run_name="__main__")
else:
    runpy.run_path(str(source / "scripts/downloader.py"), run_name="__main__")
