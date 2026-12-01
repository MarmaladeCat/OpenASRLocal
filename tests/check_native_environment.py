"""Real native-model downloader export, managed import and CPU HTTP/WS acceptance."""

import argparse
import asyncio
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

from check_engines import REPO, REVISION, check

from openlocalasr.application.download_plan import make_plan
from openlocalasr.application.environments import Environments
from openlocalasr.storage.model_catalog import ModelDownloads
from openlocalasr.storage.offline_bundle import BundleStore, digest_file


def worker(job, root, product, settings):
    started = time.monotonic()
    result = None
    with (root / (job["id"] + ".jsonl")).open("w", encoding="utf-8") as log:
        with subprocess.Popen(
            [sys.executable, "-B", "-m", "openlocalasr.entrypoints.download_worker"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8",
        ) as child:
            child.stdin.write(json.dumps({"job": job, "root": str(root),
                                         "product_wheel": str(product), "settings": settings}) + "\n")
            child.stdin.close()
            for line in child.stdout:
                log.write(line)
                log.flush()
                event = json.loads(line)
                if event.get("status") == "error":
                    print(event, flush=True)
                if event.get("status") == "ready":
                    result = event["result"]
            if child.wait() or result is None:
                raise RuntimeError("downloader worker failed; inspect " + log.name)
    return result, time.monotonic() - started


async def main(args):
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=True)
    download = root / "downloader"
    (download / "frontend-cache").mkdir(parents=True, exist_ok=True)
    shutil.copy2(args.native_wheel, download / "frontend-cache" / args.native_wheel.name)
    settings = {"hf_endpoint": "https://huggingface.co", "index_url": "https://pypi.org/simple",
                "torch_index": "", "proxy": ""}
    job = {"id": "verify", "kind": "preparation",
           "plan": make_plan({"models": [args.model]}, download / "models")}
    verified, verify_seconds = worker(job, download, args.product_wheel.resolve(), settings)
    (root / "inventory.json").write_text(json.dumps(verified, indent=2), encoding="utf-8")
    job = {"id": "transfer", "kind": "download", "plan": verified["plan"]}
    (download / "exports/transfer.zip").unlink(missing_ok=True)
    transferred, transfer_seconds = worker(job, download, args.product_wheel.resolve(), settings)
    service = root / "service"
    service.mkdir(exist_ok=True)
    # Recreate only this acceptance run's installations; model/download caches
    # and prior failure logs are retained. Never point this test at user state.
    if (root / "install.log").exists():
        shutil.copy2(root / "install.log", root / ("install-" + str(time.time_ns()) + ".log"))
        for name in ("bundles", "runtimes"):
            if (service / name).exists():
                shutil.rmtree(service / name)
    audio = service / "0.wav"
    if not audio.exists():
        with urlopen(f"https://huggingface.co/{REPO}/resolve/{REVISION}/test_wavs/0.wav",
                     timeout=60) as response:
            audio.write_bytes(response.read())
    assert digest_file(audio) == "7d93384ca14702cc584a7a33fe2fed92e89e708549161cb12ea38c916882103b"
    archive = download / "exports" / transferred["filename"]
    downloads = ModelDownloads(service / "models")
    store = BundleStore(service / "bundles", downloads)
    imported = store.import_bundle(archive)
    environments = Environments(service / "runtimes")
    try:
        install = await environments.start_bundle(store, imported["environments"][0]["name"])
        await environments.tasks[install["name"]]
        (root / "install.log").write_text(install["log"], encoding="utf-8")
        assert install["status"] == "ready", install["error"]
        args.directory = service
        args.engine_python = ""
        args.compute_type = "default"
        args.runtime = install["name"]
        os.environ["OPENLOCALASR_DATA"] = str(service / "data")
        await check(args, audio)
        report = {"status": "passed", "model": args.model, "verify_seconds": verify_seconds,
                  "transfer_seconds": transfer_seconds, "export": transferred,
                  "runtime": install["name"], "native_sha256": digest_file(args.native_wheel),
                  "scope": "Real CPU HTTP/WS; pip --no-index install and offline model loading. "
                           "Network is not disabled at OS level; no live-latency/accuracy claim."}
        (root / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, indent=2), flush=True)
    finally:
        await environments.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--product-wheel", type=Path, required=True)
    parser.add_argument("--native-wheel", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", default="sos5537_wenetspeech_u2pp_conformer_libtorch")
    asyncio.run(main(parser.parse_args()))
