"""Independent authenticated downloader WebUI; no LocalASR service/database required."""

import argparse
import asyncio
import copy
import hashlib
import ipaddress
import json
import os
import secrets
import shutil
import signal
import stat
import sys
import time
import uuid
import webbrowser
from pathlib import Path
from urllib.parse import urlsplit

from aiohttp import web

from .. import __version__
from ..application.download_plan import catalog_rows, make_plan
from ..application.download_sources import public_sources
from ..application.download_target import TARGETS, download_target
from ..application.download_workspace import cleanup_task, linked, work_lock
from ..application.downloader_settings import cache_environment, preferences
from ..application.source_latency import SourceLatency
from ..domain.benchmark_results import reference_results
from ..entrypoints.offline_cli import endpoint
from ..storage.offline_bundle import canonical, target_platform

DEFAULT_PORT = 10096


def network_settings(body):
    if not isinstance(body, dict) or set(body) - {"hf_endpoint", "index_url", "torch_index", "proxy", "connection"}:
        raise ValueError("invalid network settings")
    result = {"hf_endpoint": endpoint(body.get("hf_endpoint", "https://huggingface.co")),
              "index_url": endpoint(body.get("index_url", "https://pypi.org/simple")),
              "torch_index": endpoint(body["torch_index"]) if body.get("torch_index") else "",
               "proxy": body.get("proxy", ""),
               "connection": body.get("connection", "proxy" if body.get("proxy") else "direct")}
    if result["connection"] not in {"direct", "proxy", "environment"}:
        raise ValueError("invalid connection mode")
    if result["connection"] != "proxy":
        result["proxy"] = ""
    elif not result["proxy"]:
        raise ValueError("provide an HTTP(S) proxy or select direct connection")
    proxy = result["proxy"]
    if not isinstance(proxy, str) or len(proxy) > 2048:
        raise ValueError("invalid proxy")
    if proxy:
        parsed = urlsplit(proxy)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("proxy must be an HTTP(S) URL")
    return result


def live_session_group(identifier):
    """Only the session/group created for this worker; zombies cannot do work."""
    for path in Path("/proc").glob("[0-9]*/stat"):
        try:
            fields = path.read_text().rsplit(") ", 1)[1].split()
            if fields[0] not in {"Z", "X"} and int(fields[2]) == identifier and int(fields[3]) == identifier:
                return True
        except (OSError, ValueError, IndexError):
            continue
    return False


async def terminate_worker(child):
    if sys.platform == "linux":
        # A prompt leader exit does not mean descendants exited. PGID/session ID
        # remains reserved while group members exist; stop checking once empty.
        if live_session_group(child.pid):
            try:
                os.killpg(child.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            deadline = asyncio.get_running_loop().time() + 5
            while live_session_group(child.pid):
                if asyncio.get_running_loop().time() >= deadline:
                    try:
                        os.killpg(child.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                await asyncio.sleep(.05)
        await child.wait()
    elif child.returncode is None:
        if os.name == "nt":
            killer = await asyncio.create_subprocess_exec("taskkill", "/PID", str(child.pid), "/T", "/F",
                stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
            await killer.wait()
        else:
            os.killpg(child.pid, signal.SIGTERM)
        try:
            await asyncio.wait_for(child.wait(), 5)
        except asyncio.TimeoutError:
            child.kill()
            await child.wait()


class DownloadQueue:
    def __init__(self, root, product_wheel=None, *, locator=None, own_lock=False):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.product_wheel = str(Path(product_wheel).resolve()) if product_wheel else ""
        self.jobs = {}
        self.tasks = {}
        self.children = {}
        self.job_settings = {}
        self.controls = {}
        self.imports = None
        self.closed = False
        self.locator = Path(locator) if locator else None
        self.lock = work_lock(self.root) if own_lock else None
        if self.lock:
            self.lock.__enter__()
        self.settings = preferences({}, self.root, network_settings)
        settings_path = self.root / "settings.json"
        try:
            if settings_path.is_file():
                self.settings = preferences({**json.loads(settings_path.read_text(encoding="utf-8")),
                                             "work_directory": str(self.root)}, self.root, network_settings)
        except (OSError, ValueError, TypeError):
            if self.lock:
                self.lock.__exit__(None, None, None)
            raise ValueError("saved downloader settings are invalid") from None
        # Results are credentials-free and survive a downloader restart.
        for path in sorted((self.root / "jobs").glob("*.json"), key=lambda p: p.stat().st_mtime):
            try:
                job = json.loads(path.read_text(encoding="utf-8"))
                if (path.stem != job["id"] or len(job["id"]) != 32
                        or any(c not in "0123456789abcdef" for c in job["id"])):
                    continue
                interrupted = job["status"] in {"queued", "running"}
                if interrupted:
                    job.update(status="stopped", state="stopped",
                               error="Downloader stopped before completion", cleanup_pending=False)
                    self.finish_components(job)
                    self.save(job)
                if self.lock and job["status"] not in {"stopped", "paused", "error"}:
                    pending = not cleanup_task(self.root, job["id"])
                    changed = job.get("cleanup_pending", False) != pending
                    job["cleanup_pending"] = pending
                    if interrupted or changed:
                        self.save(job)
                self.jobs[job["id"]] = job
            except (OSError, ValueError, KeyError, TypeError):
                continue
        self.semaphore = asyncio.Semaphore(1)

    def published_archive(self, job):
        """Use the worker's destination, including both historical ZIP layouts."""
        if not job or job["status"] != "ready" or job.get("kind") == "preparation":
            return None
        identifier = job["id"]
        path = (Path(job["export_directory"]) / (identifier + ".tar.bz2") if job.get("export_directory")
                else self.root / "tasks" / identifier / (identifier + ".zip") if job.get("directory")
                else self.root / "exports" / (identifier + ".zip"))
        try:
            info = path.lstat()
        except OSError:
            return None
        result = job.get("result") or {}
        if (not stat.S_ISREG(info.st_mode) or not info.st_size
                or result.get("bytes", info.st_size) != info.st_size
                or result.get("filename", path.name) != path.name):
            return None
        return path

    def save_settings(self, body):
        settings = preferences(body, self.root, network_settings)
        target = Path(settings["work_directory"])
        changed_directory = target != self.root
        if changed_directory and any(not task.done() for task in self.tasks.values()):
            raise RuntimeError("wait for active jobs before changing the download target directory")
        candidate = None
        previous = None
        path = target / "settings.json"
        written = False
        try:
            if changed_directory:
                candidate = DownloadQueue(target, self.product_wheel, own_lock=True)
            persisted = copy.deepcopy(settings)
            # A Save action applies credentials for this session only.
            persisted["network"]["proxy"] = ""
            if persisted["network"]["connection"] == "proxy":
                persisted["network"]["connection"] = "direct"
            previous = path.read_bytes() if path.is_file() else None
            temporary = path.with_suffix(".tmp")
            temporary.write_bytes(canonical(persisted))
            temporary.replace(path)
            written = True
            if changed_directory and self.locator:
                pointer = self.locator.with_suffix(".tmp")
                pointer.write_bytes(canonical({"work_directory": str(target)}))
                pointer.replace(self.locator)
        except (OSError, ValueError):
            if written:
                if previous is None:
                    path.unlink(missing_ok=True)
                else:
                    path.write_bytes(previous)
            if candidate and candidate.lock:
                candidate.lock.__exit__(None, None, None)
            raise ValueError("could not save settings in the selected download directory") from None
        if candidate:
            if self.lock:
                self.lock.__exit__(None, None, None)
            self.root, self.lock, self.jobs = candidate.root, candidate.lock, candidate.jobs
            self.tasks = {}
        self.settings = settings
        return copy.deepcopy(settings)

    def save(self, job):
        directory = self.root / "jobs"
        directory.mkdir(exist_ok=True)
        path = directory / (job["id"] + ".json")
        temporary = path.with_suffix(".tmp")
        temporary.write_bytes(canonical(job))
        temporary.replace(path)

    @staticmethod
    def finish_components(job):
        for item in job.get("verification", {}).values():
            if item["state"] not in {"ready", "error"}:
                item["state"] = job["status"]
        for item in job.get("components", {}).values():
            if item.get("state") not in {"ready", "cached", "error"}:
                item["state"] = job["status"]

    def submit(self, selection, settings, *, preparation=False, prepared_id=None, export_directory=None,
               auto_import=False):
        if self.closed:
            raise RuntimeError("downloader is closing")
        if sum(not task.done() for task in self.tasks.values()) >= 8:
            raise RuntimeError("download queue is full")
        plan = make_plan(selection, self.root / "models", settings["torch_index"])
        settings = {**settings, "target": plan["target"]}
        settings_id = hashlib.sha256(canonical(settings)).hexdigest()
        selection_id = hashlib.sha256(canonical(selection)).hexdigest()
        if prepared_id is not None and (not isinstance(prepared_id, str) or not prepared_id):
            raise ValueError("invalid prepared inventory ID")
        if prepared_id:
            previous = self.jobs.get(prepared_id)
            if (not previous or previous.get("kind") != "preparation" or previous["status"] != "ready"
                    or previous.get("selection_id") != selection_id
                    or previous.get("settings_id") != settings_id):
                raise ValueError("selection or network settings changed; prepare the download inventory again")
            prepared = previous["result"]["plan"]
            # A pre-upgrade selection may omit the device and have resolved to CPU.
            # Do not silently reuse that inventory for a new CUDA task.
            if [(m["id"], m.get("device")) for m in prepared["models"]] != [
                (m["id"], m["device"]) for m in plan["models"]
            ]:
                raise ValueError("target device changed; prepare the download inventory again")
            plan = copy.deepcopy(prepared)
        if plan["environments"] and (not self.product_wheel or not Path(self.product_wheel).is_file()):
            raise ValueError("Start with --product-wheel or a native release containing wheels/")
        export_directory = Path(export_directory or self.settings["export_directory"]).expanduser()
        if not export_directory.is_absolute():
            raise ValueError("export directory must be absolute")
        export_directory = export_directory.resolve()
        protected = ("tasks", "models", "runtimes", "wheel-cache", "environment-cache", "resolution-cache",
                     "frontend-cache", "pip-cache", "hub-cache", "torch-cache", "jobs")
        if any(export_directory.is_relative_to(self.root / name) for name in protected):
            raise ValueError("choose an export directory outside internal task/model/cache directories")
        identifier = uuid.uuid4().hex
        directory = self.root / "tasks" / identifier
        directory.mkdir(parents=True)
        public_settings = {**settings, "proxy": ""}
        if settings.get("proxy"):
            public_settings["connection"] = "proxy"
        job = {"id": identifier, "status": "queued", "phase": "queued", "plan": plan,
               "stage": "verification", "created_at": time.time(),
               "directory": str(directory),
               "kind": "preparation" if preparation else "download",
               "selection_id": selection_id, "settings_id": settings_id,
               "received": 0, "total": 0, "completed": 0,
               "steps": len(plan["models"]) + len(plan["environments"]) + 1,
               "error": "", "item": "", "network": public_settings,
               "export_directory": str(export_directory.resolve()), "auto_import": auto_import}
        self.jobs[identifier] = job
        self.job_settings[identifier] = settings
        self.save(job)
        self.tasks[identifier] = asyncio.create_task(self._run(job, settings))
        return job

    async def _run(self, job, settings):
        # Retain the FIFO slot through process-tree termination and atomic import.
        async with self.semaphore:
            await self._execute_job(job, settings)

    async def _execute_job(self, job, settings):
        child = None
        spawning = None
        worker_ready = False
        requested_status = None
        try:
            if job["status"] == "queued":
                job.update(status="running", phase="starting")
                self.save(job)
                spawning = asyncio.create_task(asyncio.create_subprocess_exec(
                    sys.executable, "-B", "-u", "-m", "openlocalasr.entrypoints.download_worker",
                    stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.DEVNULL, start_new_session=os.name != "nt",
                    limit=16 * 1024**2,
                    env={**cache_environment(self.root),
                         "PYTHONPATH": str(Path(__file__).resolve().parents[2])}))
                child = await asyncio.shield(spawning)
                self.children[job["id"]] = child
                data = {"job": job, "settings": settings, "root": str(self.root),
                        "product_wheel": self.product_wheel}
                child.stdin.write(canonical(data) + b"\n")
                await child.stdin.drain()
                child.stdin.close()
                saved_at = time.monotonic()
                while line := await child.stdout.readline():
                    update = json.loads(line)
                    if not isinstance(update, dict):
                        raise ValueError("invalid worker progress")
                    if "status" in update:
                        worker_ready = update["status"] == "ready"
                    if worker_ready and job.get("auto_import") and self.imports:
                        update = {**update, "status": "running", "stage": "import",
                                  "phase": "import", "state": "importing"}
                    if "verification_item" in update:
                        item = update["verification_item"]
                        job.setdefault("verification", {})[item["key"]] = item
                    if "verification_group" in update:
                        group = update["verification_group"]
                        verified = job.setdefault("verification", {})
                        for name in list(verified):
                            if verified[name]["group"] == group["group"]:
                                del verified[name]
                        verified.update({item["key"]: item for item in group["items"]})
                    if "verified_plan" in update:
                        job["plan"] = update["verified_plan"]
                        job["verified_at"] = time.time()
                    if "component_item" in update:
                        item = update["component_item"]
                        job.setdefault("components", {})[item["key"]] = item
                    if update.get("phase") == "models" and update.get("item"):
                        name = update["item"]
                        component = job.setdefault("components", {}).setdefault(
                            "models:" + name, {"name": name, "group": "models"})
                        component.update({k: v for k, v in update.items()
                                          if k in {"state", "received", "total", "error"}})
                    previous = (job["status"], job["phase"], job["item"], job.get("stage"))
                    job.update({k: v for k, v in update.items() if k in {
                        "status", "phase", "item", "completed", "steps", "received", "total",
                        "state", "files", "error", "result", "stage"}})
                    now = time.monotonic()
                    if (previous != (job["status"], job["phase"], job["item"], job.get("stage"))
                            or "verified_plan" in update or now - saved_at >= 2):
                        self.save(job)
                        saved_at = now
                code = await child.wait()
                if code or not worker_ready:
                    job.update(status="error", error=job["error"] or "Downloader worker failed")
                elif job.get("auto_import") and self.imports:
                    # Keep the FIFO slot until transactional import finishes.
                    job.update(status="running", stage="import", phase="import", state="importing")
                    self.save(job)
                    result = await self.imports.install_archive(
                        Path(job["export_directory"]) / (job["id"] + ".tar.bz2"))
                    job.update(status="ready", stage="complete", phase="complete", state="ready",
                               import_result=result)
        except asyncio.CancelledError:
            requested_status = job.pop("requested_status", "stopped")
        except Exception as error:
            from ..foundation.download_errors import download_error_message
            job.update(status="error", error=download_error_message(error))
        finally:
            if child is None and spawning is not None:
                try:
                    child = await spawning
                except Exception:
                    pass
            if child:
                cleanup = asyncio.create_task(terminate_worker(child))
                try:
                    await asyncio.shield(cleanup)
                except asyncio.CancelledError:
                    await cleanup
            self.children.pop(job["id"], None)
            if requested_status:
                job.update(status=requested_status, error="")
            if job["status"] in {"error", "cancelled", "stopped", "paused"}:
                job["state"] = job["status"]
                self.finish_components(job)
            # Pausing/stopping/failure retain resumable task files. Only explicit
            # legacy cancellation or successful completion cleans transient files.
            job["cleanup_pending"] = (not cleanup_task(self.root, job["id"])
                                      if job["status"] in {"ready", "cancelled"} else False)
            self.save(job)

    async def control(self, identifier, operation):
        async with self.controls.setdefault(identifier, asyncio.Lock()):
            return await self._control(identifier, operation)

    async def _control(self, identifier, operation):
        job = self.jobs.get(identifier)
        if job is None:
            raise ValueError("unknown job")
        task = self.tasks.get(identifier)
        if operation in {"pause", "stop", "delete"}:
            if task and not task.done():
                job["requested_status"] = "paused" if operation == "pause" else "stopped"
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
            if operation != "delete":
                if job["status"] != "ready":
                    state = "paused" if operation == "pause" else "stopped"
                    job.pop("requested_status", None)
                    job.update(status=state, state=state, error="")
                    self.finish_components(job)
                    self.save(job)
                return job
            directory = self.root / "tasks" / identifier
            if linked(directory.parent) or linked(directory):
                raise ValueError("unsafe task directory")
            if directory.exists():
                with work_lock(directory, ".worker.lock"):
                    # Exports are user artifacts, even for legacy in-task ZIPs.
                    for path in directory.iterdir():
                        if path.name == ".worker.lock" or path.suffix == ".zip" or path.name.endswith(".tar.bz2"):
                            continue
                        if path.is_symlink():
                            path.unlink()
                        elif path.is_dir():
                            shutil.rmtree(path)
                        else:
                            path.unlink()
                (directory / ".worker.lock").unlink(missing_ok=True)
                if not any(directory.iterdir()):
                    directory.rmdir()
            if job.get("export_directory"):
                # The producer reserves this ID-specific temporary-file namespace.
                for path in Path(job["export_directory"]).glob(".bundle-" + identifier + ".tar.bz2-*"):
                    if path.is_file() or path.is_symlink():
                        path.unlink()
            (self.root / "jobs" / (identifier + ".json")).unlink(missing_ok=True)
            self.jobs.pop(identifier)
            self.tasks.pop(identifier, None)
            self.job_settings.pop(identifier, None)
            return {"id": identifier, "status": "deleted"}
        if operation not in {"resume", "retry"}:
            raise ValueError("unknown task action")
        if job["status"] not in {"paused", "stopped", "error", "cancelled"}:
            raise RuntimeError("task is not resumable")
        if task and not task.done():
            raise RuntimeError("wait for the current task execution to stop")
        if self.closed:
            raise RuntimeError("downloader is closing")
        if sum(not task.done() for task in self.tasks.values()) >= 8:
            raise RuntimeError("download queue is full")
        settings = self.job_settings.get(identifier) or job.get("network")
        if not settings:
            raise ValueError("legacy task has no saved sources; create a new task")
        if settings.get("connection") == "proxy" and not settings.get("proxy"):
            if not self.settings["network"].get("proxy"):
                raise ValueError("restore the session proxy in Settings before retrying")
            settings = {**settings, "proxy": self.settings["network"]["proxy"]}
        job.update(status="queued", error="", state="queued")
        job.pop("requested_status", None)
        self.save(job)
        self.tasks[identifier] = asyncio.create_task(self._run(job, settings))
        return job

    async def cancel(self, identifier):
        async with self.controls.setdefault(identifier, asyncio.Lock()):
            return await self._cancel(identifier)

    async def _cancel(self, identifier):
        if identifier not in self.jobs:
            raise ValueError("unknown job")
        task = self.tasks.get(identifier)
        if task and not task.done():
            self.jobs[identifier]["requested_status"] = "cancelled"
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            self.jobs[identifier].update(status="cancelled", error="Cancelled by user")
            self.save(self.jobs[identifier])
        return self.jobs[identifier]

    async def close(self):
        self.closed = True
        await asyncio.gather(*(self.control(name, "stop") for name, task in self.tasks.items()
                               if not task.done()), return_exceptions=True)
        if self.lock:
            self.lock.__exit__(None, None, None)
            self.lock = None


def create_downloader_app(queue, key, shutdown):
    session = secrets.token_urlsafe(32)
    cookie = "olad_" + secrets.token_hex(6)
    @web.middleware
    async def authentication(request, handler):
        try:
            supplied = request.query.get("key", "")
            if request.path == "/" and request.method == "GET" and supplied:
                if not secrets.compare_digest(supplied.encode(), key.encode()):
                    raise web.HTTPUnauthorized(text="Invalid downloader key")
                response = web.HTTPSeeOther("/")
                response.set_cookie(cookie, session, httponly=True, samesite="Strict",
                                    secure=request.secure, path="/")
            else:
                bearer = request.headers.get("Authorization", "").removeprefix("Bearer ")
                authorized = secrets.compare_digest(request.cookies.get(cookie, "").encode(), session.encode())
                authorized = authorized or secrets.compare_digest(bearer.encode(), key.encode())
                if not authorized:
                    raise web.HTTPUnauthorized(text="Open the keyed URL printed by the downloader")
                if request.method != "GET":
                    origin = request.headers.get("Origin")
                    if (origin and origin != f"{request.scheme}://{request.host}") or request.headers.get("Sec-Fetch-Site") == "cross-site":
                        raise web.HTTPForbidden(text="Cross-origin downloader request rejected")
                    if request.content_type != "application/json":
                        raise ValueError("expected application/json")
                response = await handler(request)
        except (ValueError, KeyError, TypeError) as error:
            response = web.json_response({"error": str(error)}, status=400)
        except RuntimeError as error:
            response = web.json_response({"error": str(error)}, status=409)
        except web.HTTPException as error:
            response = error
        response.headers.update({"Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff", "Content-Security-Policy":
            "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; "
            "media-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"})
        return response

    app = web.Application(middlewares=[authentication], client_max_size=128 * 1024)
    register_download_routes(app, queue, shutdown=shutdown)
    return app


def register_download_routes(app, queue, *, prefix="", shutdown=None, imports=None):
    """Share the download workflow; the hosting application owns authentication."""
    assets = Path(__file__).with_name("downloader_web")
    latency = SourceLatency()
    embedded = imports is not None
    queue.imports = imports
    host = target_platform()
    host_target = next((name for name, pair in TARGETS.items()
                        if pair == (host["os"], host["arch"])), None)
    service_target = download_target(host_target) if embedded and host_target else None
    if embedded:
        # Service downloads are for this host, never a previously saved foreign
        # standalone target. Persist this default with the next explicit Save.
        queue.settings["target"] = service_target

    def local_selection(selection):
        if not isinstance(selection, dict):
            raise ValueError("expected a model selection object")
        selection = copy.deepcopy(selection)
        if embedded:
            if not service_target:
                raise ValueError("this service host has no supported download target")
            if selection.get("target") and download_target(selection["target"]) != service_target:
                raise ValueError("service downloads must target this service host")
            selection["target"] = copy.deepcopy(service_target)
        return selection

    async def page(request):
        filename = {prefix + "/": "index.html", prefix + "/app.js": "app.js",
                    prefix + "/style.css": "style.css", prefix + "/themes.js": "themes.js",
                    prefix + "/connection.js": "connection.js", prefix + "/model-labels.js": "model-labels.js"}[request.path]
        asset = assets.parent / "web" / filename if filename in ("connection.js", "themes.js", "model-labels.js") else assets / filename
        return web.FileResponse(asset, headers={
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; "
            "connect-src 'self'; frame-ancestors 'self'; base-uri 'none'; form-action 'self'",
        })

    async def catalog(request):
        return web.json_response({"version": __version__,
                                  "models": catalog_rows(queue.root / "models", queue.settings["network"]["torch_index"],
                                                         queue.settings["target"]),
                                  "benchmark_reference": reference_results(),
                                   "product_wheel_available": bool(queue.product_wheel),
                                   "host_target": host_target,
                                  "work_directory": str(queue.root), "embedded": embedded})

    async def plan(request):
        selection = local_selection(await request.json())
        if queue.settings["target"] and "target" not in selection:
            selection["target"] = queue.settings["target"]
        return web.json_response(make_plan(selection, queue.root / "models",
                                            queue.settings["network"]["torch_index"]))

    async def settings(request):
        if request.method == "GET":
            return web.json_response(queue.settings)
        body = await request.json()
        if not isinstance(body, dict):
            raise ValueError("expected downloader settings")
        if embedded:
            body = {**body, "target": local_selection({"target": body.get("target")})["target"]}
        return web.json_response(queue.save_settings(body))

    async def sources(request):
        return web.json_response(public_sources())

    async def source_latency(request):
        body = await request.json()
        if not isinstance(body, dict) or set(body) != {"group", "network"}:
            raise ValueError("expected preset group and task network")
        network = network_settings(body["network"])
        task = asyncio.create_task(latency.measure(body["group"], network))
        try:
            while not task.done():
                await asyncio.wait({task}, timeout=.1)
                if request.transport is None or request.transport.is_closing():
                    raise asyncio.CancelledError
            result = await task
            if result is None:
                return web.json_response({"error": "source measurement busy"}, status=429,
                                         headers={"Retry-After": str(latency.retry_after()),
                                                  "Cache-Control": "no-store"})
            return web.json_response({"sources": result}, headers={"Cache-Control": "no-store"})
        finally:
            if not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    def task_settings(body):
        selection = local_selection(body["selection"])
        # The standalone/shared wizard can supply a task-local draft. Model-page
        # submissions omit it and consume the last successful Save instead.
        if "network" in body:
            return selection, network_settings(body["network"])
        selection["recipes"] = copy.deepcopy(queue.settings["recipes"])
        if not queue.settings["target"]:
            raise ValueError("save the target OpenLocalASR OS/architecture before verification")
        selection["target"] = copy.deepcopy(queue.settings["target"])
        return selection, copy.deepcopy(queue.settings["network"])

    async def preparation(request):
        body = await request.json()
        if not isinstance(body, dict) or set(body) - {"selection", "network"} or "selection" not in body:
            raise ValueError("expected selection and network settings")
        selection, network = task_settings(body)
        return web.json_response(queue.submit(selection, network,
                                             preparation=True), status=202)

    async def jobs(request):
        if request.method == "GET":
            # Exports can be moved or deleted independently. Never persist this
            # observation or stat a potentially slow mounted directory on the loop.
            rows = [dict(job) for job in queue.jobs.values()]
            paths = await asyncio.to_thread(lambda: [queue.published_archive(job) for job in rows])
            for row, path in zip(rows, paths):
                if path:
                    row.update(export_path=str(path), export_directory=str(path.parent))
            return web.json_response({"jobs": rows})
        body = await request.json()
        if not isinstance(body, dict) or set(body) - {"selection", "network", "prepared_id", "export_directory", "auto_import"} or "selection" not in body:
            raise ValueError("expected selection and network settings")
        selection, network = task_settings(body)
        return web.json_response(queue.submit(selection, network,
                                             prepared_id=body.get("prepared_id"),
                                             export_directory=body.get("export_directory"),
                                             auto_import=embedded and body.get("auto_import") is True), status=202)

    async def cancel(request):
        return web.json_response(await queue.cancel(request.match_info["id"]))

    async def control(request):
        return web.json_response(await queue.control(request.match_info["id"], request.match_info["action"]))

    def export_path(identifier):
        job = queue.jobs.get(identifier)
        if not job or job["status"] != "ready" or job.get("kind") == "preparation":
            raise ValueError("package is not ready")
        path = queue.published_archive(job)
        if not path:
            raise ValueError("export was removed locally or changed")
        return path

    async def export(request):
        identifier = request.match_info["id"]
        path = export_path(identifier)
        return web.FileResponse(path, headers={"Content-Disposition":
            f'attachment; filename="OpenLocalASR-offline-{path.name}"'})

    async def import_local(request):
        # Only completed, queue-owned exports can be imported; never accept a browser path.
        return web.json_response(imports.start_local(export_path(request.match_info["id"])),
                                 status=202)

    async def quit_downloader(request):
        queue.closed = True
        # Give the response a chance to reach the browser before stopping the listener.
        asyncio.get_running_loop().call_later(.2, shutdown.set)
        return web.json_response({"status": "closing"})

    async def cleanup(app):
        await queue.close()

    for path in ("/", "/app.js", "/style.css", "/connection.js", "/themes.js", "/model-labels.js"):
        app.router.add_get(prefix + path, page)
    app.router.add_get(prefix + "/api/catalog", catalog)
    app.router.add_get(prefix + "/api/settings", settings)
    app.router.add_post(prefix + "/api/settings", settings)
    app.router.add_get(prefix + "/api/sources", sources)
    app.router.add_post(prefix + "/api/source-latency", source_latency)
    app.router.add_post(prefix + "/api/plan", plan)
    app.router.add_post(prefix + "/api/preparations", preparation)
    app.router.add_get(prefix + "/api/jobs", jobs)
    app.router.add_post(prefix + "/api/jobs", jobs)
    app.router.add_post(prefix + "/api/jobs/{id}/cancel", cancel)
    app.router.add_post(prefix + "/api/jobs/{id}/{action:pause|resume|stop|retry|delete}", control)
    app.router.add_get(prefix + "/api/jobs/{id}/export", export)
    if embedded:
        app.router.add_post(prefix + "/api/jobs/{id}/import", import_local)
    elif shutdown is not None:
        app.router.add_post(prefix + "/api/quit", quit_downloader)
    app.on_cleanup.append(cleanup)


def product_wheel(wheelhouse=None):
    root = Path(wheelhouse or os.getenv(
        "OPENLOCALASR_WHEELHOUSE", Path(sys.base_prefix).parent / "wheels"))
    candidates = list(root.glob(f"openlocalasr-{__version__}-*.whl"))
    return candidates[0] if len(candidates) == 1 else None


def open_queue(directory, wheel=None):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    locator = directory / "location.json"
    if locator.is_file():
        directory = Path(json.loads(locator.read_text(encoding="utf-8"))["work_directory"])
        if not directory.is_absolute():
            raise ValueError("saved download target must be absolute")
    return DownloadQueue(directory, wheel, locator=locator, own_lock=True)


def add_arguments(parser):
    parser.add_argument("--host", default="127.0.0.1",
                        help="interface IP/hostname to bind (default: 127.0.0.1; all IPv4 interfaces: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT,
                        help=f"listening port (default: {DEFAULT_PORT}; 0 selects a free port)")
    parser.add_argument("--work-dir", type=Path, default=Path.cwd() / ("LocalASREnv-" + __version__))
    parser.add_argument("--product-wheel", type=Path, help="matching release product wheel")
    ui = parser.add_mutually_exclusive_group()
    ui.add_argument("--open-browser", action="store_true")
    ui.add_argument("--desktop", action="store_true", help="open a system WebView with browser fallback")


async def serve(args):
    if not 0 <= args.port <= 65535:
        raise ValueError("port must be in 0..65535")
    wheel = args.product_wheel or product_wheel()
    if wheel and not wheel.is_file():
        raise ValueError("product wheel does not exist")
    key, shutdown = secrets.token_urlsafe(32), asyncio.Event()
    queue = open_queue(args.work_dir, wheel)
    runner = web.AppRunner(create_downloader_app(queue, key, shutdown), access_log=None)
    windows = []
    await runner.setup()
    try:
        site = web.TCPSite(runner, args.host, args.port)
        await site.start()
        port = runner.addresses[0][1]
        host = args.host
        if host in {"0.0.0.0", "::"}:
            host = "127.0.0.1" if host == "0.0.0.0" else "::1"
        try:
            if ipaddress.ip_address(host).version == 6:
                host = f"[{host}]"
        except ValueError:
            pass
        url = f"http://{host}:{port}/?key={key}"
        print(f"OpenLocalASR downloader · {args.host}:{port}\n{url}\n"
              "Use Quit downloader in the page or Ctrl+C to stop.", flush=True)
        if args.host in {"0.0.0.0", "::"}:
            print("LAN access: replace the loopback address in the URL with this machine's LAN IP; "
                  "keep the port and key.", flush=True)
        if args.desktop:
            from ..desktop_window import open_window
            if not await asyncio.to_thread(open_window, url, "OpenLocalASR Downloader", None, windows.append):
                await asyncio.to_thread(webbrowser.open, url)
        elif args.open_browser:
            await asyncio.to_thread(webbrowser.open, url)
        if os.name != "nt":
            asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, shutdown.set)
        await shutdown.wait()
        if windows:
            from ..desktop_window import window_command

            window_command(windows[0], "close")
    finally:
        if os.name != "nt":
            asyncio.get_running_loop().remove_signal_handler(signal.SIGTERM)
        await runner.cleanup()


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="OpenLocalASR downloader WebUI",
        epilog="Example: --host 0.0.0.0 --port 10096. "
               "CLI subcommands: model --help or bundle --help.")
    add_arguments(parser)
    args = parser.parse_args(argv)
    try:
        asyncio.run(serve(args))
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError) as error:
        parser.exit(1, f"Downloader could not start: {error}\n")


if __name__ == "__main__":
    main()
