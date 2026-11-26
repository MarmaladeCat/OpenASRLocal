"""Owned downloader child: progress over stdout; network settings only through stdin."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

from ..storage.model_catalog import ModelDownloads
from ..storage.offline_bundle import (
    canonical,
    create_collection,
    digest_file,
    inventory,
    target_platform,
)
from .offline_cli import prepare_wheels


def event(**value):
    print(json.dumps(value), flush=True)


class ProgressDownloads(ModelDownloads):
    def _update(self, name, **patch):
        super()._update(name, **patch)
        event(phase="models", item=name, **dict(self.jobs[name]))


def link_or_copy(source, destination):
    try:
        os.link(source, destination)
    except OSError:
        shutil.copyfile(source, destination)


def prepare(job, settings, root, product_wheel):
    root = Path(root)
    models_dir, shared = root / "models", root / "wheel-cache"
    shared.mkdir(parents=True, exist_ok=True)
    if settings["proxy"]:
        os.environ.update(NO_PROXY="", no_proxy="")
    opener = build_opener(ProxyHandler({"http": settings["proxy"], "https": settings["proxy"]})
                          if settings["proxy"] else ProxyHandler())
    downloads = ProgressDownloads(models_dir, opener.open, settings["hf_endpoint"])
    plan = job["plan"]
    group_total = len(plan["models"]) + len(plan["environments"]) + 1
    finished = 0
    for model in plan["models"]:
        name = model["id"]
        event(phase="models", item=name, completed=finished, steps=group_total,
              received=0, total=0, files=0, state="preparing")
        # Synchronous inside the owned process: quitting the WebUI can terminate
        # all transfers and pip children without leaving a daemon thread behind.
        if not next(row for row in downloads.entries([]) if row["name"] == name)["installed"]:
            downloads.jobs[name] = {"state": "queued", "received": 0, "total": 0, "error": ""}
            downloads._download(name)
            if downloads.jobs[name]["state"] != "ready":
                raise ValueError(downloads.jobs[name]["error"])
        else:
            event(phase="models", item=name, state="cached", received=0, total=0)
        finished += 1

    environment_sets = []
    for group in plan["environments"]:
        recipe = group["recipe"]
        event(phase="dependencies", item=recipe["engine"] + "-" + recipe["device"],
              completed=finished, steps=group_total, received=0, total=0, files=0)
        identity = hashlib.sha256(canonical({"recipe": recipe, "target": target_platform(),
                                             "product": digest_file(product_wheel)})).hexdigest()
        receipt = root / "environment-cache" / (identity + ".json")
        cached = None
        if receipt.is_file():
            record = json.loads(receipt.read_text())
            if all((shared / name).is_file() and digest_file(shared / name) == metadata["sha256"]
                   for name, metadata in record["files"].items()):
                cached = record
        reused = cached is not None
        if cached is None:
            with tempfile.TemporaryDirectory(prefix=".wheels-", dir=root) as temporary:
                destination = Path(temporary) / "wheels"
                count = 0

                def runner(command, env):
                    nonlocal count
                    # Force one product-owned HTTP/build cache for all environments.
                    command = [str(value) for value in command]
                    command[3:3] = ["--cache-dir", str(root / "pip-cache")]
                    clean = {k: v for k, v in env.items() if k not in {"PYTHONPATH", "PYTHONHOME"}}
                    with subprocess.Popen(command, env=clean, stdout=subprocess.PIPE,
                                          stderr=subprocess.STDOUT, text=True, errors="replace") as child:
                        for line in child.stdout:
                            # Never forward URLs/proxy credentials or arbitrary pip text to the browser.
                            if line.lstrip().startswith(("Collecting ", "Downloading ", "Using cached ", "Saved ", "Building wheel")):
                                count += 1
                                event(phase="dependencies", files=count, state="preparing")
                        if child.wait():
                            raise ValueError("dependency resolution/download failed; check recipe, index and proxy")

                environment = prepare_wheels(destination, recipe, product_wheel, settings["index_url"],
                    settings["torch_index"] or "https://download.pytorch.org/whl/" +
                    ("cpu" if recipe["device"] == "cpu" else "cu128"), settings["proxy"],
                    runner=runner, shared_cache=shared)
                files = inventory(destination)
                for filename, metadata in files.items():
                    target = shared / filename
                    if target.exists():
                        if digest_file(target) != metadata["sha256"]:
                            raise ValueError("shared wheel filename has different content: " + filename)
                    else:
                        link_or_copy(destination / filename, target)
                cached = {"environment": environment, "files": files}
                receipt.parent.mkdir(exist_ok=True)
                receipt.write_bytes(canonical(cached))
        event(phase="dependencies", state="cached" if reused else "ready",
              files=len(cached["files"]))
        environment_sets.append({**cached["environment"],
                                 "wheels": ["wheels/" + name for name in cached["files"]]})
        finished += 1

    event(phase="packaging", item="", completed=finished, steps=group_total,
          received=0, total=0, files=0, state="verifying")
    with tempfile.TemporaryDirectory(prefix=".package-", dir=root) as temporary:
        payload = Path(temporary)
        models = []
        for item in plan["models"]:
            source = models_dir / item["id"]
            inventory(source)  # Reject symlinks before copytree can follow them.
            shutil.copytree(source, payload / "models" / item["id"], copy_function=link_or_copy,
                            ignore=shutil.ignore_patterns(".git", ".cache", "__pycache__"))
            models.append({k: item[k] for k in ("id", "runtime", "repository", "revision")})
        wheel_names = sorted({name for env in environment_sets for name in env["wheels"]})
        if wheel_names:
            (payload / "wheels").mkdir()
            for name in wheel_names:
                link_or_copy(shared / Path(name).name, payload / name)
        received = 0
        event(phase="packaging", total=sum(p.stat().st_size for p in payload.rglob("*") if p.is_file()))

        def progress(name, size):
            nonlocal received
            received += size
            event(phase="packaging", item=name, received=received)

        output = root / "exports" / (job["id"] + ".zip")
        manifest = create_collection(payload, output, models, downloads.catalog, environment_sets, progress)
    event(status="ready", phase="complete", completed=group_total, steps=group_total,
          received=output.stat().st_size, total=output.stat().st_size,
          result={"filename": output.name, "bytes": output.stat().st_size,
                  "models": len(models), "environments": len(environment_sets),
                  "unique_wheels": len(wheel_names), "sha256": digest_file(output),
                  "schema_version": manifest["schema_version"]})


def main():
    data = json.loads(sys.stdin.readline())
    try:
        prepare(data["job"], data["settings"], data["root"], data["product_wheel"])
    except Exception as error:
        event(status="error", error=str(error) if isinstance(error, ValueError)
              else "Preparation failed; check available space, network and permissions.")
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
