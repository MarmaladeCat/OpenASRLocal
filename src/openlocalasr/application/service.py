"""Single-host deployments, bounded admission and isolated one-session replicas."""

import asyncio
import json
import logging
import os
import secrets
import socket
import sys
import sysconfig
import time
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, field
from importlib.machinery import PathFinder
from pathlib import Path

from aiohttp import ClientSession, ClientTimeout

from ..domain.deployments import (
    ENGINES,
    Deployment,
    capabilities,
    device_environment,
    session_options,
)
from ..domain.environment_profiles import PROFILES
from ..domain.model_registry import load_catalog
from ..domain.model_settings import backend, engine_for, execution
from ..foundation.paths import binary_path
from ..foundation.worker_bootstrap import BOOTSTRAP
from ..runtimes.devices import devices
from ..runtimes.runtime_adapters import LibTorchRuntime
from ..storage.model_catalog import ModelDownloads, local_capabilities, valid_weights
from .benchmark import measure
from .runtime_prefix import diagnostic, isolated_env


async def replica_environment(requested, runtime, python):
    """Expand UUID prefixes in the parent's order before narrowing any replica mask."""
    parent = isolated_env()
    mask = [part.strip() for part in parent.get("CUDA_VISIBLE_DEVICES", "").split(",")]
    masked_uuids = any(t.startswith("GPU-") for t in mask) and any(d.startswith("cuda:") for d in requested)
    masked_indices = any(t.isdigit() for t in mask) and any(d.startswith("cuda:GPU-") for d in requested)
    if not (masked_uuids or masked_indices):
        return parent
    # Narrowing the raw mask first could expose a card after an invalid token.
    try:
        visible = await devices("all", runtime, python)
    except (ValueError, RuntimeError, asyncio.TimeoutError) as error:
        raise ValueError("Cannot enumerate CUDA devices; check the CUDA build, CUDA_VISIBLE_DEVICES, "
                         "driver and Docker --gpus") from error
    if len(visible) > len(mask) or len(set(visible)) != len(visible):
        raise ValueError("CUDA enumeration does not match CUDA_VISIBLE_DEVICES")
    for token, uuid in zip(mask, visible):
        if token.isdigit():
            continue
        if not (token.startswith("GPU-") and len(token) > 4 and uuid.startswith(token)):
            raise ValueError("CUDA enumeration does not match CUDA_VISIBLE_DEVICES")
    parent["CUDA_VISIBLE_DEVICES"] = ",".join(visible)
    return parent


@dataclass
class Replica:
    device: str
    child: object = None
    port: int = 0
    token: str = field(default_factory=lambda: secrets.token_urlsafe(32))
    busy: bool = False
    state: str = "loading"
    requests: int = 0
    native_binary: bool = False
    stderr_task: object = None
    stderr_tail: str = ""
    runtime: str = ""
    placement: dict = field(default_factory=dict)
    load_seconds: float = None
    benchmark: dict = field(default_factory=lambda: {"status": "pending"})


@dataclass
class RunningDeployment:
    config: Deployment
    revision: str = field(default_factory=lambda: secrets.token_hex(16))
    state: str = "preparing"
    error: str = ""
    replicas: list = field(default_factory=list)
    waiting: int = 0
    task: object = None
    draining: object = None


class ServiceManager:
    def __init__(self, root, binary=None, environments=None, policy="cpu"):
        self.root = Path(root).resolve()
        self.binary = Path(binary or binary_path()).resolve()
        self.policy = policy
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
                           "revision": item.revision,
                           "waiting": item.waiting,
                           "capabilities": local_capabilities(catalog[item.config.model], self.root / item.config.model),
                            "replicas": [{"device": r.device, "status": r.state,
                                          "sessions": int(r.busy), "requests": r.requests,
                                          "runtime": r.runtime, "placement": r.placement,
                                          "load_seconds": r.load_seconds, "benchmark": r.benchmark}
                                         for r in item.replicas]})
        return result

    def status(self):
        entries = self.describe()
        selected = self.deployments.get(self.active)
        return {"active": self.active, "status": selected.state if selected else self.state,
                "devicePolicy": self.policy,
                "replicas": [{**r, "device": r["device"].removeprefix("cuda:")}
                             for d in entries if d["name"] == self.active for r in d["replicas"]],
                "error": selected.error if selected else self.error,
                "sessions": sum(int(r.busy) for d in self.deployments.values() for r in d.replicas),
                "deployments": entries}

    def options(self, model, params):
        item = self.deployments.get(model)
        spec = load_catalog(self.root).get(item.config.model if item else model)
        if spec is None:
            raise ValueError("unknown served model")
        defaults = {"hotwords": list(item.config.hotwords), "language": item.config.language} if item else {}
        options = session_options({**defaults, **params}, spec)
        if (options["hotwords"] and spec.runtime == "sherpa-onnx"
                and not (self.root / spec.name / "bpe.vocab").is_file()):
            raise ValueError("Zipformer hotwords require bpe.vocab from the pinned checkpoint")
        return options

    async def catalog_config(self, name):
        spec = load_catalog(self.root).get(name)
        if not spec or spec.task != "asr" or not valid_weights(self.root / name, spec.runtime):
            raise ValueError("select an installed ASR model")
        return Deployment(name=name, model=name, devices=await self.replica_devices(spec),
                          auto_download=False, runtime="auto")

    async def replica_devices(self, spec):
        if "cuda" not in capabilities(spec)["devices"]:
            return ("cpu",)
        tokens = self.policy.split(",")
        if all(d == "cpu" or d.startswith("cuda:") for d in tokens):
            return tuple(tokens)
        config = Deployment(spec.name, spec.name, devices=("cuda:0",), runtime="auto")
        if self.environments:
            await self.environments.migrate(spec.name, "cuda")
            if runtime := self.runtime_name(config, spec):
                await self.environments.verify(runtime)
        python = self.inference_python(config, spec)
        return tuple("cuda:" + d for d in await devices(self.policy, spec.runtime, python))

    def timeout(self, name):
        item = self.deployments.get(name)
        if item and all(d == "cpu" for d in item.config.devices) and item.config.model in {
            "qwen3_asr_1_7b", "whisper_large_v3_turbo", "qwen3_asr_0_6b",
            "vibevoice_asr", "voxtral_realtime", "fun_asr_nano",
        }:
            return 300
        return 60

    async def start(self, name):
        """Select an existing deployment or prepare a catalog model."""
        if name in self.deployments:
            self.active = name
            return
        spec = load_catalog(self.root).get(name)
        if not spec or spec.task != "asr":
            raise ValueError("unknown ASR model")
        await self.deploy(Deployment(name=name, model=name, runtime="auto"))
        self.active = name

    def validate(self, config, check_runtime=True):
        spec = load_catalog(self.root).get(config.model)
        if not spec or spec.runtime not in ENGINES or spec.task != "asr":
            raise ValueError("deployment requires a supported ASR engine")
        if any(d.startswith("cuda:") for d in config.devices) and "cuda" not in capabilities(spec)["devices"]:
            raise ValueError("this pinned engine runtime supports CPU only")
        for device in {backend([device]) for device in config.devices}:
            if config.compute_type not in execution(spec)["precisions"][device]:
                raise ValueError("precision does not match model and replica devices")
        session_options({"hotwords": list(config.hotwords), "language": config.language}, spec)
        if config.runtime and config.runtime != "auto" and check_runtime:
            if self.environments is None:
                raise ValueError("runtime management is unavailable")
            self.environments.resolve(config.runtime, spec.runtime, config.devices, spec.name)
        return spec

    def runtime_name(self, config, spec):
        if config.runtime not in ("auto", ""):
            if self.environments is None:
                raise ValueError("runtime management is unavailable")
            return config.runtime
        if config.runtime == "auto" and not config.python and self.environments:
            return self.environments.automatic(spec.name, engine_for(spec), backend(config.devices))
        return ""

    def inference_python(self, config, spec):
        name = self.runtime_name(config, spec)
        if name:
            return self.environments.resolve(name, spec.runtime, config.devices, spec.name)
        return self.local_python(config, spec)

    def local_python(self, config, spec):
        explicit = config.python or os.getenv("OPENLOCALASR_INFERENCE_PYTHON")
        if explicit:
            return explicit
        if config.runtime == "auto" and self.environments:
            # Retain deliberately engine-equipped Docker/native installations.
            # Never use a user-site or PYTHONPATH hit to authorize fallback.
            paths = [sysconfig.get_path(k) for k in ("purelib", "platlib")]
            profile = PROFILES.get(engine_for(spec))
            modules = list(profile["modules"]) if profile else []
            if profile and (profile["torch"] or backend(config.devices) == "cuda"):
                modules.extend(["torch", "torchaudio"])
            available = (self.binary.is_file() if spec.runtime == "libtorch" else
                         modules and all(PathFinder.find_spec(module, paths) for module in modules))
            if not available:
                raise ValueError(f"{spec.name}: no checked {backend(config.devices)} environment. "
                                 "Download or import the complete package including dependencies.")
        return sys.executable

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
            if config.runtime == "auto" and not config.python and self.environments:
                await self.environments.migrate(spec.name, backend(config.devices))
            runtime = self.runtime_name(config, spec)
            if runtime:
                await self.environments.verify(runtime)
                python = self.environments.resolve(runtime, spec.runtime, config.devices, spec.name)
            else:
                python = self.local_python(config, spec)
            item.state = "loading"
            parent = await replica_environment(config.devices, spec.runtime, python)
            for device in config.devices:
                loading_started = time.perf_counter()
                replica = Replica(device, runtime=runtime)
                item.replicas.append(replica)
                env, resolved = device_environment(device, parent)
                env["OPENLOCALASR_FUNASR_DEVICE"] = "cpu" if resolved == "cpu" else "cuda"
                env.update({"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
                            "HF_HUB_DISABLE_TELEMETRY": "1", "OMP_NUM_THREADS": str(config.threads)})
                # Source checkout and installed package both work in a product-owned engine venv.
                env["OPENLOCALASR_WORKER_PACKAGE"] = str(Path(__file__).resolve().parents[1])
                if spec.runtime == "libtorch":
                    await self._prepare_binary(replica, spec, config, env)
                    replica.load_seconds = time.perf_counter() - loading_started
                    replica.state = "evaluating"
                    await measure(replica, self.timeout(config.name), lambda: asyncio.sleep(.05))
                    replica.state = "ready"
                    continue
                await self._spawn(replica, [python, "-I", "-B", "-c", BOOTSTRAP], env,
                                  stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE)
                settings = {"runtime": spec.runtime, "directory": str(self.root / spec.name),
                            "device": resolved, "compute_type": config.compute_type,
                            "threads": config.threads, "token": replica.token}
                try:
                    replica.child.stdin.write(json.dumps(settings).encode() + b"\n")
                    await replica.child.stdin.drain()
                    line = await asyncio.wait_for(replica.child.stdout.readline(), config.load_timeout)
                except (BrokenPipeError, ConnectionResetError):
                    line = b""
                if not line:
                    raise await self._load_failure(replica, spec)
                ready = json.loads(line)
                replica.port = ready["port"]
                replica.placement = ready.get("placement", {})
                await self._health(replica)
                replica.load_seconds = time.perf_counter() - loading_started
                replica.state = "evaluating"
                await measure(replica, self.timeout(config.name), lambda: self._wait_idle(replica))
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

    async def _prepare_binary(self, replica, spec, config, env):
        directory = self.root / spec.name
        weight = next(n for n in ("final.quant.zip", "final.zip") if (directory / n).is_file())
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            replica.port = probe.getsockname()[1]
        replica.native_binary = True
        binary = self.binary
        if replica.runtime:
            binary = self.environments.binary(replica.runtime, spec.name)
        library_path = "PATH" if os.name == "nt" else "LD_LIBRARY_PATH"
        env[library_path] = str(binary.parent / "lib") + os.pathsep + env.get(library_path, "")
        command = LibTorchRuntime().command(str(directory), weight, replica.port, str(binary))
        command[command.index("--core_number") + 1] = str(config.threads)
        await self._spawn(replica, command, env, stdout=asyncio.subprocess.DEVNULL)
        async def listen():
            while replica.child.returncode is None:
                try:
                    _, writer = await asyncio.open_connection("127.0.0.1", replica.port)
                except OSError:
                    await asyncio.sleep(.1)
                    continue
                writer.close()
                await writer.wait_closed()
                return
            raise await self._load_failure(replica, spec)
        await asyncio.wait_for(listen(), config.load_timeout)
        replica.state = "ready"

    async def _spawn(self, replica, command, env, **pipes):
        spawning = asyncio.create_task(asyncio.create_subprocess_exec(
            *command, env=env, stderr=asyncio.subprocess.PIPE, **pipes))
        try:
            replica.child = await asyncio.shield(spawning)
            replica.stderr_task = asyncio.create_task(self._diagnostics(replica))
        except asyncio.CancelledError:
            replica.child = await spawning
            await self._stop(replica)
            raise

    async def _load_failure(self, replica, spec):
        await asyncio.wait([replica.stderr_task], timeout=2)
        detail = diagnostic(replica.stderr_tail.replace(replica.token, "[redacted]"))
        hint = " Check the CUDA build, GPU mask, driver and Docker --gpus." if replica.device != "cpu" else ""
        if not replica.runtime or "ModuleNotFoundError" in detail:
            hint += " Import the complete model package including dependencies."
        return RuntimeError(f"{spec.name} ({replica.device}, {replica.runtime or 'local Python'}): "
                            f"worker exited during loading (code {replica.child.returncode}): "
                            f"{detail or 'no diagnostic output'}.{hint}")

    async def _diagnostics(self, replica):
        # A service has no console; give frameworks a real stderr pipe and drain it continuously.
        while chunk := await replica.child.stderr.read(4096):
            text = chunk.decode("utf-8", errors="replace")
            replica.stderr_tail = (replica.stderr_tail + text)[-4096:]
            logging.getLogger("openlocalasr.worker").info(diagnostic(text.replace(replica.token, "[redacted]")))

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
                return min((r for r in item.replicas if r.state == "ready" and not r.busy
                            and r.child.returncode is None), key=lambda r: r.requests, default=None)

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
            replica.requests += 1
        try:
            if replica.native_binary:
                yield f"ws://127.0.0.1:{replica.port}"
            else:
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
            if replica.native_binary:
                return
            await self._wait_idle(replica)
        except Exception:
            replica.state = "error"
            await self._stop(replica)
        finally:
            async with self.condition:
                replica.busy = False
                self.condition.notify_all()

    async def _wait_idle(self, replica):
        async def idle():
            while (await self._health(replica))["busy"]:
                await asyncio.sleep(0.05)
        await asyncio.wait_for(idle(), 65)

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
        if child and replica.stderr_task is None and getattr(child, "stderr", None) is not None:
            replica.stderr_task = asyncio.create_task(self._diagnostics(replica))
        if child and child.returncode is None:
            if os.name == "nt":
                # venv python.exe can be a redirector: terminate the complete owned tree.
                killer = await asyncio.create_subprocess_exec(
                    "taskkill", "/PID", str(child.pid), "/T", "/F",
                    stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
                await killer.wait()
            else:
                with suppress(ProcessLookupError):
                    child.terminate()
            try:
                await asyncio.wait_for(child.wait(), 5)
            except asyncio.TimeoutError:
                with suppress(ProcessLookupError):
                    child.kill()
                await child.wait()
        if replica.stderr_task:
            try:
                await asyncio.wait_for(replica.stderr_task, 5)
            except asyncio.TimeoutError:
                pass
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
