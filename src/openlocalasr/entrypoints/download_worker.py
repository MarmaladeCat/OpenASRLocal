"""Owned downloader child: progress over stdout; network settings only through stdin."""

import asyncio
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from email.parser import BytesParser
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

from ..storage.model_catalog import ModelDownloads, valid_weights
from ..storage.model_inventory import resolve_inventory
from ..storage.offline_bundle import (
    canonical,
    create_collection,
    digest_file,
    environment_identity,
    inventory,
    target_platform,
    validate_manifest,
    validate_target,
)
from .offline_cli import prepare_wheels

EVENT_LOCK = threading.Lock()


def event(**value):
    with EVENT_LOCK:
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


def model_files(directory):
    return {name: record for name, record in inventory(directory).items()
            if not {".git", ".cache", "__pycache__"}.intersection(Path(name).parts)}


def cached_wheel(shared, name, metadata):
    content_addressed = shared / metadata["sha256"] / name
    return content_addressed if content_addressed.is_file() else shared / name


async def prepare_local(root, environments, sources, stage, *, in_worker=True):
    """Exercise the same offline installer as service import before export.

    The prefix stays in the downloader workspace. The portable representation is
    the exact locked wheel set, never Python symlinks or absolute script paths.
    """
    from ..application.environments import Environments
    manager = Environments(root / "runtimes", in_worker=in_worker)
    results = []
    for environment in environments:
        if "model" not in environment:
            continue
        owner = environment["model"]
        try:
            validate_target(environment["target"])
        except ValueError:
            results.append({"model": owner, "status": "target_install_required"})
            continue
        if in_worker:
            event(phase="dependencies", item=owner, state="installing")
        with tempfile.TemporaryDirectory(prefix=".wheels-", dir=stage) as temp:
            wheels = Path(temp)
            for name in environment["wheels"]:
                filename = Path(name).name
                link_or_copy(sources[filename], wheels / filename)
            entry = environment_identity({
                "environment": {k: v for k, v in environment.items() if k != "wheels"},
                "files": {"wheels/" + k: v for k, v in inventory(wheels).items()},
            })
            job = manager.start_locked(entry, wheels)
            results.append({"model": owner, **await manager.wait_ready(job)})
    return results


def supplemental_file(root, engine, product_wheel, proxy, target=None):
    from ..domain.environment_profiles import PROFILES
    from .dependency_inventory import wheel_metadata
    from .environment_wheels import prebuilt_native, source_wheel
    supplement = PROFILES[engine].get("supplement")
    if not supplement:
        return None
    distribution = {"firered": "openlocalasr_fireredasr2s", "wenet-python": "openlocalasr_wenet",
                    "wenet-native": "openlocalasr_wenet_native"}[supplement]
    directory = Path(root) / "frontend-cache"
    directory.mkdir(exist_ok=True)
    candidates = ([prebuilt_native(product_wheel, directory, target)] if supplement == "wenet-native" else
                  sorted(directory.glob(distribution + "-*-any.whl")))
    if not candidates:
        candidates = sorted(Path(product_wheel).parent.glob(distribution + "-*-any.whl"))
    if not candidates and supplement != "wenet-native":
        candidates = [source_wheel(directory, supplement, proxy)]
    if len(candidates) != 1:
        raise ValueError("matching prebuilt " + supplement + " wheel is required in the release wheelhouse")
    path = candidates[0].resolve()
    with zipfile.ZipFile(path) as archive:
        metadata = BytesParser().parsebytes(wheel_metadata(archive))
    return {"path": path.name, "name": metadata["Name"], "version": metadata["Version"],
            "bytes": path.stat().st_size, "sha256": digest_file(path), "url": path.as_uri()}


def prepare(job, settings, root, product_wheel, *, auto_continue=False):
    from ..application.download_target import network_environment
    root = Path(root)
    task_root = root / "tasks" / job["id"]
    task_root.mkdir(parents=True, exist_ok=True)
    environment = network_environment(os.environ, settings)
    for key in list(os.environ):
        if key.lower() in {"http_proxy", "https_proxy", "all_proxy", "no_proxy"}:
            del os.environ[key]
    os.environ.update(environment)
    models_dir, shared = root / "models", root / "wheel-cache"
    shared.mkdir(parents=True, exist_ok=True)
    if settings["proxy"]:
        os.environ.update(NO_PROXY="", no_proxy="")
    mode = settings.get("connection", "proxy" if settings["proxy"] else "direct")
    proxies = ({"http": settings["proxy"], "https": settings["proxy"]} if mode == "proxy"
               else {} if mode == "direct" else None)
    opener = build_opener(ProxyHandler(proxies))
    plan = job["plan"]
    target = plan.get("target") or target_platform()
    settings = {**settings, "target": target}
    downloads = ProgressDownloads(models_dir, opener.open, settings["hf_endpoint"],
                                  {m["id"]: m["inventory"] for m in plan["models"] if m.get("inventory")},
                                  staging_root=task_root)
    preparing = job.get("kind") == "preparation"
    group_total = len(plan["models"]) + len(plan["environments"]) + 1
    finished = 0
    def verification(group, **item):
        field = "verification_item" if preparing else "component_item"
        progress = {} if preparing else {
            "phase": "dependencies", "item": item["name"], "state": item["state"],
            "received": item.get("received", item.get("bytes", 0) if item["state"] == "ready" else 0),
            "total": item.get("bytes") or 0,
        }
        event(**{field: {"key": group + ":" + item["name"], "group": group, **item}}, **progress)

    for model in plan["models"]:
        name = model["id"]
        if preparing:
            verification("models", name=name, version=model["revision"], state="checking", bytes=None)
            event(phase="inventory", item=name, completed=finished, steps=group_total,
                  received=0, total=0, state="checking")
            if valid_weights(models_dir / name, downloads.catalog[name].runtime):
                local = model_files(models_dir / name)
                files = [{"path": path, "bytes": record["size"], "digest": record["sha256"],
                          "algorithm": "sha256"} for path, record in local.items()]
                model["inventory"] = {"kind": "cached", "files": files,
                                      "download_bytes": sum(file["bytes"] for file in files),
                                      "weight_bytes": sum(file["bytes"] for file in files
                                                          if file["path"].endswith((".bin", ".pt", ".onnx", ".safetensors")))}
            else:
                model["inventory"] = resolve_inventory(
                    downloads.catalog[name], settings["hf_endpoint"], opener.open,
                    refresh=(model.get("inventory") or {}).get("kind") == "archive")
            finished += 1
            verification("models", name=name, version=model["revision"], state="ready",
                         bytes=model["inventory"]["download_bytes"])
            continue
        event(phase="models", item=name, completed=finished, steps=group_total,
              received=0, total=0, files=0, state="preparing")
        # Synchronous inside the owned process: quitting the WebUI can terminate
        # all transfers and pip children without leaving a daemon thread behind.
        approved = model.get("inventory")
        if plan.get("prepared") and approved["kind"] == "cached" and not valid_weights(
            models_dir / name, downloads.catalog[name].runtime
        ):
            raise ValueError("cached model changed; prepare the download inventory again")
        if not valid_weights(models_dir / name, downloads.catalog[name].runtime):
            downloads.jobs[name] = {"state": "queued", "received": 0, "total": 0, "error": ""}
            downloads._download(name)
            if downloads.jobs[name]["state"] != "ready":
                raise ValueError(downloads.jobs[name]["error"])
        else:
            # A previous attempt may have finished this model before a later
            # dependency/export failure. Validate and reuse that exact inventory.
            if plan.get("prepared") and approved["kind"] != "cached":
                receipt = models_dir / name / "openlocalasr-model.json"
                saved = json.loads(receipt.read_text()) if receipt.is_file() else {}
                if approved["kind"] == "archive":
                    actual = model_files(models_dir / name)
                    actual.pop("openlocalasr-model.json", None)
                    if saved.get("approved_inventory") != approved or actual != saved.get("extracted_files"):
                        raise ValueError("cached archive model failed inventory validation")
                elif saved != approved:
                    raise ValueError("model cache changed; prepare the download inventory again")
                else:
                    from ..storage.model_inventory import transfer_files
                    def no_network(*args, **kwargs):
                        raise ValueError("cached model failed inventory validation")
                    transfer_files(downloads.catalog[name], approved, models_dir / name,
                                   no_network, settings["hf_endpoint"], lambda *args: None, reuse=True, verify_only=True)
            if approved and approved["kind"] == "cached":
                actual = model_files(models_dir / name)
                expected = {f["path"]: {"size": f["bytes"], "sha256": f["digest"]} for f in approved["files"]}
                if actual != expected:
                    raise ValueError("cached model changed; prepare the download inventory again")
            event(phase="models", item=name, state="cached", received=0, total=0)
        event(phase="models", item=name, state="ready")
        if approved and approved["kind"] != "cached":
            local = model_files(models_dir / name)
            model["inventory"] = {"kind": "cached", "files": [
                {"path": path, "bytes": record["size"], "digest": record["sha256"], "algorithm": "sha256"}
                for path, record in local.items()],
                "download_bytes": sum(record["size"] for record in local.values())}
            # Persist the verified local snapshot before later environments or export
            # can fail, including archive-source models without individual file hashes.
            event(verified_plan=plan)
        finished += 1

    environment_sets, wheel_sources = [], {}
    for group in plan["environments"]:
        recipe = group["recipe"]
        event(phase="dependencies", item=recipe["engine"] + "-" + recipe["device"],
              completed=finished, steps=group_total, received=0, total=0, files=0,
              state="checking" if preparing else "downloading")
        supplement = supplemental_file(root, recipe["engine"], product_wheel, settings["proxy"], target)
        identity = hashlib.sha256(canonical({"recipe": recipe, "target": target,
                                              "product": digest_file(product_wheel),
                                              "supplement": supplement["sha256"] if supplement else None,
                                             "network": hashlib.sha256(canonical(settings)).hexdigest()})).hexdigest()
        receipt = root / "environment-cache" / (identity + ".json")
        cached = None
        if receipt.is_file():
            record = json.loads(receipt.read_text())
            if all(cached_wheel(shared, name, metadata).is_file()
                   and digest_file(cached_wheel(shared, name, metadata)) == metadata["sha256"]
                   for name, metadata in record["files"].items()):
                cached = record
        approved = group.get("fingerprint")
        if approved and (cached is None or hashlib.sha256(canonical(cached)).hexdigest() != approved):
            raise ValueError("prepared environment cache changed; prepare the download inventory again")
        reused = cached is not None
        if cached and group.get("locked"):
            expected = {item["path"]: {"size": item["bytes"], "sha256": item["sha256"]}
                        for item in group["files"]}
            if cached["files"] != expected:
                cached = None
                reused = False
        if cached is None and preparing:
            from .dependency_inventory import local_path, resolve_wheels
            def progress(**item):
                verification(group["id"], **item)
            resolution = root / "resolution-cache" / (identity + ".json")
            files = None
            if resolution.exists() and time.time() - resolution.stat().st_mtime < 900:
                records = json.loads(resolution.read_text())
                if all(not record["url"].startswith("file:") or (
                    local_path(record["url"]).is_file() and
                    digest_file(local_path(record["url"])) == record["sha256"]) for record in records):
                    files = records
            if files is None:
                files = resolve_wheels(root, recipe, product_wheel, settings, opener.open, progress)
                if supplement:
                    files.append(supplement)
                resolution.parent.mkdir(exist_ok=True)
                resolution.write_bytes(canonical(files))
            group["files"] = files
            event(verification_group={"group": group["id"], "items": [
                {"key": group["id"] + ":" + item["name"], "group": group["id"],
                 "name": item["name"], "version": item["version"], "bytes": item["bytes"], "state": "ready"}
                for item in files]})
            group["download_bytes"] = sum(item["bytes"] for item in group["files"])
            group["locked"] = True
            group["product_sha256"] = digest_file(product_wheel)
            finished += 1
            continue
        if cached is None:
            with tempfile.TemporaryDirectory(prefix=".wheels-", dir=task_root) as temporary:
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

                if group.get("locked"):
                    from .dependency_inventory import download_locked, resolve_wheels
                    if digest_file(product_wheel) != group["product_sha256"]:
                        raise ValueError("product wheel changed; verify the inventory again")
                    download_locked(group["files"], destination, root, opener.open,
                                    lambda **item: verification(group["id"], **item))
                    # Resolve installed metadata with target markers, without networking
                    # or executing a foreign wheel on the downloader host.
                    resolve_wheels(root, recipe, destination / Path(product_wheel).name,
                                   settings, opener.open, lambda **item: None, wheelhouse=destination)
                    environment = {"recipe": recipe, "target": target}
                else:
                    if any(target[k] != target_platform()[k] for k in ("os", "arch")):
                        raise ValueError("cross-platform download requires a verified inventory")
                    environment = prepare_wheels(destination, recipe, product_wheel, settings["index_url"],
                        settings["torch_index"] or "https://download.pytorch.org/whl/" +
                        ("cpu" if recipe["device"] == "cpu" else "cu128"), settings["proxy"],
                        runner=runner, shared_cache=shared)
                files = inventory(destination)
                for filename, metadata in files.items():
                    cache_target = shared / metadata["sha256"] / filename
                    cache_target.parent.mkdir(exist_ok=True)
                    if cache_target.exists():
                        if digest_file(cache_target) != metadata["sha256"]:
                            raise ValueError("shared wheel filename has different content: " + filename)
                    else:
                        link_or_copy(destination / filename, cache_target)
                from urllib.parse import urlsplit
                sources = {}
                for item in group.get("files", []):
                    url = urlsplit(item.get("url", ""))
                    sources[item["path"]] = ("file:" if url.scheme == "file" else
                        url.scheme + "://" + (url.hostname or "") + (":" + str(url.port) if url.port else "")
                        if url.scheme in {"http", "https"} else "cache")
                cached = {"environment": environment, "files": files, "sources": sources}
                receipt.parent.mkdir(exist_ok=True)
                receipt.write_bytes(canonical(cached))
        event(phase="dependencies", state="cached" if reused else "ready",
               files=len(cached["files"]))
        group["fingerprint"] = hashlib.sha256(canonical(cached)).hexdigest()
        group["files"] = [{"path": name, "name": name.split("-")[0], "version": name.split("-")[1],
                           "bytes": item["size"], "sha256": item["sha256"],
                           "source": cached.get("sources", {}).get(name, "cache")}
                          for name, item in sorted(cached["files"].items())]
        for item in group["files"]:
            verification(group["id"], name=item["name"], version=item["version"], state="ready",
                         bytes=item["bytes"])
        group["download_bytes"] = sum(item["bytes"] for item in group["files"])
        group["installed_bytes_estimate"] = 0
        for name, metadata in cached["files"].items():
            source = cached_wheel(shared, name, metadata)
            previous = wheel_sources.setdefault(name, source)
            if previous != source and digest_file(previous) != metadata["sha256"]:
                raise ValueError("selected environments require conflicting wheel content: " + name)
            with zipfile.ZipFile(source) as archive:
                group["installed_bytes_estimate"] += sum(item.file_size for item in archive.infolist())
        # Also split verified pre-upgrade jobs which grouped several owners.
        for owner in group["models"] or [None]:
            environment_sets.append({**cached["environment"], **({"model": owner} if owner else {}),
                                     "wheels": ["wheels/" + name for name in cached["files"]]})
        finished += 1

    if preparing:
        shared_files = {}
        for group in plan["environments"]:
            for file in group["files"]:
                previous = shared_files.setdefault(file["path"], file)
                if (previous["bytes"], previous.get("sha256")) != (file["bytes"], file.get("sha256")):
                    raise ValueError("environment wheel filename conflicts across selected environments")
        sizes = [m["inventory"]["download_bytes"] for m in plan["models"]]
        plan["model_download_bytes"] = sum(sizes) if all(size is not None for size in sizes) else None
        plan["environment_download_bytes"] = sum(file["bytes"] for file in shared_files.values())
        plan["download_bytes"] = (plan["model_download_bytes"] + plan["environment_download_bytes"]
                                  if plan["model_download_bytes"] is not None else None)
        plan["prepared"] = True
        if auto_continue:
            event(verified_plan=plan, stage="download", phase="prepared", state="starting",
                  completed=0, received=0, total=0, item="")
        else:
            event(status="ready", state="ready", phase="prepared", completed=group_total, steps=group_total,
                  received=0, total=0, result={"plan": plan})
        return plan

    runtimes = []
    if environment_sets and job.get("install_local"):
        runtimes = asyncio.run(prepare_local(root, environment_sets, wheel_sources, task_root))
    event(stage="packaging", phase="packaging", item="", completed=finished, steps=group_total,
          received=0, total=0, files=0, state="verifying")
    with tempfile.TemporaryDirectory(prefix=".package-", dir=task_root) as temporary:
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
                link_or_copy(wheel_sources[Path(name).name], payload / name)
        received = 0
        event(phase="packaging", total=sum(p.stat().st_size for p in payload.rglob("*") if p.is_file()))

        def progress(name, size):
            nonlocal received
            received += size
            event(phase="packaging", state="building", item=name, received=received)

        output = (Path(job["export_directory"]) / (job["id"] + ".tar.bz2")
                  if job.get("export_directory") else task_root / (job["id"] + ".zip"))
        manifest = create_collection(payload, output, models, downloads.catalog, environment_sets, progress,
                                     receipt=task_root / "export-receipt.json")
    event(status="ready", state="ready", stage="complete", phase="complete", completed=group_total, steps=group_total,
          received=output.stat().st_size, total=output.stat().st_size,
          result={"filename": output.name, "bytes": output.stat().st_size,
                  "models": len(models), "environments": len(environment_sets),
                  "unique_wheels": len(wheel_names), "sha256": digest_file(output),
                  "schema_version": manifest["schema_version"], "runtimes": runtimes})


def failure_message(error):
    from ..foundation.download_errors import download_error_message

    return download_error_message(error)


def run_job(job, settings, root, product_wheel):
    output = Path(job.get("export_directory", Path(root) / "tasks" / job["id"])) / (
        job["id"] + (".tar.bz2" if job.get("export_directory") else ".zip"))
    receipt = Path(root) / "tasks" / job["id"] / "export-receipt.json"
    if output.is_file() and not output.is_symlink() and receipt.is_file():
        saved = json.loads(receipt.read_text())
        if (saved["output"] == str(output.resolve()) and output.stat().st_size == saved["bytes"]
                and digest_file(output) == saved["sha256"]):
            manifest = saved["manifest"]
            runtimes = []
            if manifest["schema_version"] == 3 and not job.get("auto_import"):
                validate_manifest(manifest, ModelDownloads(Path(root) / "models").catalog, check_target=False)
                sources = {}
                for name, metadata in manifest["files"].items():
                    if name.startswith("wheels/"):
                        filename = Path(name).name
                        source = cached_wheel(Path(root) / "wheel-cache", filename, metadata)
                        if not source.is_file() or digest_file(source) != metadata["sha256"]:
                            raise ValueError("exported environment cache changed; prepare a new task")
                        sources[filename] = source
                runtimes = asyncio.run(prepare_local(Path(root), manifest["environments"], sources, receipt.parent))
            result = {"filename": output.name, "bytes": saved["bytes"], "sha256": saved["sha256"],
                      "models": len(manifest["models"]), "environments": len(manifest["environments"]),
                      "unique_wheels": sum(name.startswith("wheels/") for name in manifest["files"]),
                      "schema_version": manifest["schema_version"], "runtimes": runtimes}
            event(status="ready", state="ready", stage="complete", phase="complete", result=result)
            return
    if job.get("result", {}).get("sha256") and output.is_file():
        if digest_file(output) == job["result"]["sha256"]:
            event(status="ready", state="ready", stage="complete", phase="complete", result=job["result"])
            return
    if job.get("kind") != "preparation" and not job["plan"].get("prepared"):
        event(stage="verification", phase="inventory", state="checking")
        job["plan"] = prepare({**job, "kind": "preparation"}, settings, root,
                              product_wheel, auto_continue=True)
    elif job.get("kind") != "preparation":
        event(stage="download", verified_plan=job["plan"])
    prepare({**job, "install_local": not job.get("auto_import")}, settings, root, product_wheel)


def main():
    data = json.loads(sys.stdin.readline())
    try:
        from ..application.download_workspace import work_lock
        from ..application.downloader_settings import cache_environment
        task_root = Path(data["root"]) / "tasks" / data["job"]["id"]
        with work_lock(task_root, ".worker.lock"):
            os.environ.update(cache_environment(task_root))
            tempfile.tempdir = os.environ["TMPDIR"]
            run_job(data["job"], data["settings"], data["root"], data["product_wheel"])
    except Exception as error:
        event(status="error", error=failure_message(error))
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
