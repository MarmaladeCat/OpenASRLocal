"""Single-host deployments, bounded admission and isolated one-session replicas."""

import asyncio
import json
import secrets
import sys
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, field
from pathlib import Path

from aiohttp import ClientSession, ClientTimeout

from ..domain.deployments import (
    ENGINES,
    Deployment,
    capabilities,
    device_environment,
    session_options,
)
from ..domain.model_registry import load_catalog
from ..foundation.worker_bootstrap import BOOTSTRAP
from ..storage.model_catalog import ModelDownloads, valid_weights


@dataclass
class Replica:
    device: str
    child: object = None
    port: int = 0
    token: str = field(default_factory=lambda: secrets.token_urlsafe(32))
    busy: bool = False
    state: str = "loading"


@dataclass
class RunningDeployment:
    config: Deployment
    state: str = "preparing"
    error: str = ""
    replicas: list = field(default_factory=list)
    waiting: int = 0
    task: object = None
    draining: object = None


class ServiceManager:
    def __init__(self, root, binary=None, environments=None):
        self.root = Path(root).resolve()
        self.downloads = ModelDownloads(self.root)
        self.environments = environments
        self.deployments = {}
        self.active, self.state, self.error = "", "unconfigured", ""
        self.condition = asyncio.Condition()
        self.download_lock = asyncio.Lock()
        self.closing = False
        self.releasing = set()

    def describe(self):
        result = []
        catalog = load_catalog(self.root)
        for item in self.deployments.values():
            for replica in item.replicas:
                if replica.child and replica.child.returncode is not None:
                    replica.state = "error"
            if item.state == "ready" and not any(r.state == "ready" for r in item.replicas):
                item.state, item.error = "error", "all inference workers exited"
            result.append({**item.config.public(), "status": item.state, "error": item.error,
                           "waiting": item.waiting,
                           "capabilities": capabilities(catalog[item.config.model]),
                           "replicas": [{"device": r.device, "status": r.state,
                                         "sessions": int(r.busy)} for r in item.replicas]})
        return result

    def status(self):
        entries = self.describe()
        selected = self.deployments.get(self.active)
        return {"active": self.active, "status": selected.state if selected else self.state,
                "error": selected.error if selected else self.error,
                "sessions": sum(int(r.busy) for d in self.deployments.values() for r in d.replicas),
                "deployments": entries}

    def options(self, model, params):
        item = self.deployments.get(model)
        spec = load_catalog(self.root).get(item.config.model if item else model)
        if spec is None:
            raise ValueError("unknown served model")
        defaults = {"hotwords": list(item.config.hotwords), "language": item.config.language} if item else {}
        return session_options({**defaults, **params}, spec)

    async def start(self, name):
        """Select an existing deployment or prepare a catalog model."""
        if name in self.deployments:
            self.active = name
            return
        spec = load_catalog(self.root).get(name)
        if not spec or spec.task != "asr":
            raise ValueError("unknown ASR model")
        await self.deploy(Deployment(name=name, model=name))
        self.active = name

    def validate(self, config, check_runtime=True):
        spec = load_catalog(self.root).get(config.model)
        if not spec or spec.runtime not in ENGINES or spec.task != "asr":
            raise ValueError("deployment requires a supported ASR engine")
        if any(d.startswith("cuda:") for d in config.devices) and "cuda" not in capabilities(spec)["devices"]:
            raise ValueError("this pinned engine runtime supports CPU only")
        session_options({"hotwords": list(config.hotwords), "language": config.language}, spec)
        if config.runtime and check_runtime:
            if self.environments is None:
                raise ValueError("runtime management is unavailable")
            self.environments.resolve(config.runtime, spec.runtime, config.devices)
        return spec

    async def deploy(self, config):
        spec = self.validate(config, check_runtime=False)
        async with self.condition:
            if self.closing or config.name in self.deployments:
                raise RuntimeError("deployment already exists or service closing; unload before replacing")
            item = RunningDeployment(config)
            self.deployments[config.name] = item
            if not self.active:
                self.active = config.name
            item.task = asyncio.create_task(self._prepare(item, spec))
        return config.name

    async def _prepare(self, item, spec):
        try:
            config = item.config
            if not valid_weights(self.root / spec.name, spec.runtime):
                if config.offline or not config.auto_download:
                    raise ValueError("model missing in offline/local-only deployment")
                async with self.download_lock:
                    # The public downloader may already have a different job running.
                    while self.downloads.active not in (None, spec.name):
                        await asyncio.sleep(0.2)
                    job = self.downloads.start(spec.name)
                    while job["state"] not in {"ready", "error"}:
                        await asyncio.sleep(0.2)
                        with self.downloads.lock:
                            job = dict(self.downloads.jobs[spec.name])
                    if job["state"] != "ready":
                        raise ValueError(job["error"])
            item.state = "loading"
            for device in config.devices:
                replica = Replica(device)
                item.replicas.append(replica)
                env, resolved = device_environment(device)
                env.update({"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
                            "HF_HUB_DISABLE_TELEMETRY": "1", "OMP_NUM_THREADS": str(config.threads)})
                # Source checkout and installed package both work in a product-owned engine venv.
                env["OPENLOCALASR_WORKER_PACKAGE"] = str(Path(__file__).resolve().parents[1])
                python = self.environments.resolve(config.runtime, spec.runtime, config.devices) \
                    if config.runtime else config.python or sys.executable
                spawning = asyncio.create_task(asyncio.create_subprocess_exec(
                    python, "-c", BOOTSTRAP,
                    stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, env=env))
                try:
                    replica.child = await asyncio.shield(spawning)
                except asyncio.CancelledError:
                    replica.child = await spawning
                    await self._stop(replica)
                    raise
                settings = {"runtime": spec.runtime, "directory": str(self.root / spec.name),
                            "device": resolved, "compute_type": config.compute_type,
                            "threads": config.threads, "token": replica.token}
                replica.child.stdin.write(json.dumps(settings).encode() + b"\n")
                await replica.child.stdin.drain()
                line = await asyncio.wait_for(replica.child.stdout.readline(), config.load_timeout)
                if not line:
                    raise RuntimeError("worker exited during loading; inspect service stderr")
                replica.port = json.loads(line)["port"]
                await self._health(replica)
                replica.state = "ready"
            item.state = "ready"
        except asyncio.CancelledError:
            raise
        except Exception as error:
            item.state, item.error = "error", str(error) or type(error).__name__
            await asyncio.gather(*(self._stop(r) for r in item.replicas))
        finally:
            async with self.condition:
                self.condition.notify_all()

    async def _health(self, replica):
        async with ClientSession(timeout=ClientTimeout(total=2)) as session:
            async with session.get(f"http://127.0.0.1:{replica.port}/health",
                                   headers={"Authorization": "Bearer " + replica.token}) as response:
                response.raise_for_status()
                body = await response.json()
                if body.get("ready") is not True:
                    raise RuntimeError("worker not ready")
                return body

    @asynccontextmanager
    async def acquire(self, model):
        self.describe()
        async with self.condition:
            item = self.deployments.get(model)
            if item is None:
                raise ValueError("unknown served model")
            if item.state != "ready" or self.closing:
                raise RuntimeError("deployment is not ready")

            def available():
                return next((r for r in item.replicas if r.state == "ready" and not r.busy
                             and r.child.returncode is None), None)

            replica = available()
            if replica is None:
                if item.waiting >= item.config.queue_size:
                    raise RuntimeError("deployment capacity exhausted")
                item.waiting += 1
                try:
                    await asyncio.wait_for(self.condition.wait_for(
                        lambda: available() is not None or item.state != "ready" or self.closing),
                        item.config.queue_timeout)
                finally:
                    item.waiting -= 1
                replica = available()
                if item.state != "ready" or self.closing or replica is None:
                    raise RuntimeError("deployment unavailable")
            replica.busy = True
        try:
            yield {"url": f"ws://127.0.0.1:{replica.port}/inference",
                   "headers": {"Authorization": "Bearer " + replica.token}}
        finally:
            # Cancellation releases admission only after inference has really stopped.
            task = asyncio.create_task(self._release(replica))
            self.releasing.add(task)
            task.add_done_callback(self.releasing.discard)
            await asyncio.shield(task)

    async def _release(self, replica):
        try:
            async def idle():
                while (await self._health(replica))["busy"]:
                    await asyncio.sleep(0.05)
            await asyncio.wait_for(idle(), 65)
        except Exception:
            replica.state = "error"
            await self._stop(replica)
        finally:
            async with self.condition:
                replica.busy = False
                self.condition.notify_all()

    async def unload(self, name):
        async with self.condition:
            item = self.deployments.get(name)
            if item is None:
                raise ValueError("unknown deployment")
            if item.draining is None:
                item.state = "draining"
                self.condition.notify_all()
                item.draining = asyncio.create_task(self._unload(name, item))
        await asyncio.shield(item.draining)

    async def _unload(self, name, item):
        if item.task:
            item.task.cancel()
            await asyncio.gather(item.task, return_exceptions=True)
        async with self.condition:
            await self.condition.wait_for(lambda: not any(r.busy for r in item.replicas))
        await asyncio.gather(*(self._stop(r) for r in item.replicas))
        self.deployments.pop(name, None)
        if self.active == name:
            self.active = next(iter(self.deployments), "")

    async def _stop(self, replica):
        child = replica.child
        if child and child.returncode is None:
            with suppress(ProcessLookupError):
                child.terminate()
            try:
                await asyncio.wait_for(child.wait(), 5)
            except asyncio.TimeoutError:
                with suppress(ProcessLookupError):
                    child.kill()
                await child.wait()
        replica.state = "stopped" if replica.state != "error" else "error"

    async def close(self):
        self.closing = True
        async with self.condition:
            self.condition.notify_all()
        for item in self.deployments.values():
            item.task.cancel()
        await asyncio.gather(*(d.task for d in self.deployments.values()), return_exceptions=True)
        await asyncio.gather(*(self._stop(r) for d in self.deployments.values() for r in d.replicas))
        await asyncio.gather(*self.releasing, return_exceptions=True)
        draining = [d.draining for d in self.deployments.values() if d.draining is not None]
        for task in draining:
            task.cancel()
        await asyncio.gather(*draining, return_exceptions=True)
