"""Import actual prepared wheels into a fresh environment; run inside a network-disabled target."""

import argparse
import asyncio
import json
import os
import shutil
from pathlib import Path

from openlocalasr.application.environments import Environments
from openlocalasr.storage.model_catalog import ModelDownloads
from openlocalasr.storage.offline_bundle import BundleStore, create_collection, target_platform


async def check(args):
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    payload = root / "payload"
    wheels = payload / "wheels"
    wheels.mkdir(parents=True)
    for source in args.wheelhouse.resolve().glob("*.whl"):
        os.link(source, wheels / source.name)
    downloads = ModelDownloads(root / "models")
    recipe = {"engine": args.engine, "device": args.device, "requirements": [], "constraints": []}
    archive = root / "environment.zip"
    manifest = create_collection(payload, archive, [], downloads.catalog, [{
        "recipe": recipe, "target": target_platform(),
        "wheels": ["wheels/" + p.name for p in sorted(wheels.glob("*.whl"))],
    }])
    store = BundleStore(root / "bundles", downloads)
    result = store.import_bundle(archive)
    environments = Environments(root / "runtimes")
    job = await environments.start_bundle(store, result["environments"][0]["name"])
    await environments.tasks[job["name"]]
    (root / "install.log").write_text(job["log"], encoding="utf-8")
    report = {"engine": args.engine, "device": args.device, "target": target_platform(),
              "wheels": len(manifest["files"]), "status": job["status"], "error": job["error"],
              "runtimes": environments.describe()["runtimes"], "inference_verified": False}
    (root / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    await environments.close()
    print(json.dumps(report, indent=2))
    if job["status"] != "ready":
        raise RuntimeError("prepared environment failed offline installation/import; inspect install.log")
    for name in ("payload", "bundles"):
        shutil.rmtree(root / name)
    archive.unlink()
    if not args.keep_runtime:
        shutil.rmtree(root / "runtimes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheelhouse", required=True, type=Path)
    parser.add_argument("--engine", required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--keep-runtime", action="store_true", help="retain the venv for separate real inference checks")
    asyncio.run(check(parser.parse_args()))
