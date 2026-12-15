"""Product-owned inference environments and bounded background installation jobs."""

import asyncio
import hashlib
import json
import os
import shutil
import signal
import sys
from pathlib import Path

from ..domain.environment_profiles import PROFILES, supported
from ..storage.offline_bundle import safe_name, target_platform
from .download_workspace import linked, work_lock
from .runtime_prefix import (
    atomic_json,
    conda_state,
    diagnostic,
    interpreter,
    isolated_env,
    prefix_digest,
    providers,
    record_for,
    verify_record,
)

ENGINES = {name: profile["adapters"][0] for name, profile in PROFILES.items()}
MODULES = {name: profile["modules"][0] for name, profile in PROFILES.items()}


async def disk_work(operation, *args):
    """Do not release ownership while a cancelled thread is still using a prefix."""
    task = asyncio.create_task(asyncio.to_thread(operation, *args))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        await asyncio.gather(task, return_exceptions=True)
        raise


def native_binary(directory):
    relative = ("Lib/site-packages/openlocalasr_wenet_native/websocket_server_main.exe"
                if os.name == "nt" else
                "lib/python3.12/site-packages/openlocalasr_wenet_native/websocket_server_main")
    return Path(directory) / relative


def product_requirement(wheelhouse=None):
    if wheelhouse:
        wheels = sorted(Path(wheelhouse).glob("openlocalasr-*.whl"))
        if len(wheels) != 1:
            raise ValueError("wheelhouse requires exactly one OpenLocalASR wheel")
        return str(wheels[0].resolve())
    source = Path(__file__).resolve().parents[3]
    if (source / "pyproject.toml").is_file():
        return str(source)
    raise ValueError("set OPENLOCALASR_WHEELHOUSE to the release wheels directory")


def install_commands(python, directory, engine, device, wheelhouse=None, offline=True):
    if engine not in ENGINES or device not in {"cpu", "cuda"}:
        raise ValueError("unknown engine or device")
    if PROFILES[engine].get("cpu_only") and device == "cuda":
        raise ValueError("this runtime is CPU-only")
    if not supported(engine, target_platform()):
        raise ValueError("runtime is unavailable on this OS/architecture")
    if PROFILES[engine].get("supplement"):
        raise ValueError("prepare this complete environment in Downloads, then import and install it in Offline packages")
    requirement = product_requirement(wheelhouse)
    local = wheelhouse if offline else None
    pip = [str(python), "-I", "-m", "pip", "--isolated", "--python", str(interpreter(directory))]
    commands = []
    if PROFILES[engine]["torch"] or device == "cuda":
        commands.append([*pip, "install", "torch==2.9.1", "torchaudio==2.9.1",
                         *(["--no-index", "--find-links", str(local)] if local else
                           ["--index-url", "https://download.pytorch.org/whl/" +
                            ("cu128" if device == "cuda" else "cpu")])])
    commands.append([*pip, "install", *(["--no-index", "--find-links", str(local)]
                    if local else []), requirement + "[" + engine + "]"])
    commands.append([*pip, "check"])
    return commands


class Environments:
    def __init__(self, root, wheelhouse=None, *, in_worker=False):
        self.root = Path(root).absolute()
        self.in_worker = in_worker
        self.wheelhouse = wheelhouse
        self.jobs = {}
        self.tasks = {}
        self.preparing_bundle = False
        self.legacy = {}
        self.migration_lock = asyncio.Lock()

    def remember_imports(self, store, jobs):
        # A v2 wheelhouse alone says nothing about ownership. Only a completed
        # embedded import receipt can associate it with a specific model.
        for job in jobs:
            result = job.get("import_result")
            if (job.get("status") != "ready" or not job.get("auto_import")
                    or not isinstance(result, dict) or not isinstance(result.get("models"), list)
                    or not isinstance(result.get("environments"), list)):
                continue
            for model in result["models"]:
                if not isinstance(model, dict) or not isinstance(model.get("id"), str):
                    continue
                spec = store.downloads.catalog.get(model["id"])
                for env in result["environments"]:
                    if (not isinstance(env, dict) or not isinstance(env.get("name"), str)
                            or env.get("device") not in ("cpu", "cuda") or "model" in env):
                        continue
                    profile = PROFILES.get(str(env.get("engine")))
                    if spec and profile and spec.runtime in profile["adapters"]:
                        self.legacy.setdefault((spec.name, env["device"]), {})[env["name"]] = store

    async def migrate(self, model, device):
        async with self.migration_lock:
            name = self.binding(model, device)
            if name and ((model, device) not in self.legacy or record_for(self.root / name)):
                return
            candidates = self.legacy.get((model, device))
            if not candidates and device == "cpu":
                if (name := self.binding(model, "cuda")) and record_for(self.root / name):
                    return
                candidates = self.legacy.get((model, "cuda"))
            if not candidates:
                return
            if len(candidates) != 1:
                raise ValueError("multiple legacy environments; re-import the selected model package")
            name, store = next(iter(candidates.items()))
            job = await self.start_bundle(store, name, model=model)
            await self.wait_ready(job)

    def describe(self):
        entries = {}
        if self.root.exists():
            for path in self.root.glob("*/runtime.json"):
                item = record_for(path.parent)
                if item and item.get("status") == "ready":
                    current = item.get("model") and self.binding(item["model"], item["device"])
                    entries[item["name"]] = {**item, "preferred": current == item["name"]}
        return {"engines": [{"id": key, "adapter": value, "adapters": PROFILES[key]["adapters"],
                             "title": PROFILES[key]["title"],
                             "devices": ["cpu"] if PROFILES[key].get("cpu_only") else ["cpu", "cuda"]}
                            for key, value in ENGINES.items()],
                "runtimes": list(entries.values()), "jobs": list(self.jobs.values()),
                "offline_wheels": bool(self.wheelhouse)}

    def _pointer(self, model, device):
        return self.root / f".{safe_name(model)}-{safe_name(device)}.json"

    def binding(self, model, device):
        pointer = self._pointer(model, device)
        if linked(pointer):
            return "invalid"
        if not pointer.exists():
            return ""
        try:
            return safe_name(json.loads(pointer.read_bytes())["name"])
        except (ValueError, KeyError, TypeError, OSError):
            return "invalid"

    def automatic(self, model, engine, device):
        name = self.binding(model, device)
        if name:
            entry = record_for(self.root / name)
            if not entry or (entry.get("model"), entry.get("engine"), entry.get("device")) != (
                    model, engine, device):
                raise ValueError(f"{model}: {device} environment incomplete or moved; re-import the package")
            return name
        if any(r.get("model") == model and r["device"] == device for r in self.describe()["runtimes"]):
            raise ValueError(f"{model}: missing {device} binding; re-import the package")
        other = self.binding(model, "cpu" if device == "cuda" else "cuda")
        if other:
            # A CUDA build can also run CPU inference with an empty GPU mask.
            if device == "cpu":
                return self.automatic(model, engine, "cuda")
            raise ValueError(f"{model}: CPU environment only; download a CUDA environment for this model")
        legacy = f"{engine}-{device}"
        return legacy if record_for(self.root / legacy) else ""

    def resolve(self, name, adapter, devices, model=None):
        entry = record_for(self.root / safe_name(name))
        if not entry or entry.get("status") != "ready":
            raise ValueError("runtime is not installed and checked; import the complete model package")
        if adapter not in PROFILES.get(entry.get("engine"), {}).get("adapters", []):
            raise ValueError("runtime engine does not match model")
        if entry.get("model") and model != entry["model"]:
            raise ValueError("runtime belongs to another model")
        if any(device.startswith("cuda:") for device in devices) and entry["device"] != "cuda":
            raise ValueError("CUDA deployment requires a CUDA runtime")
        # Preserve the venv entry path: resolving its Python symlink loses pyvenv.cfg.
        return str(interpreter(self.root / name).absolute())

    async def verify(self, name):
        directory = self.root / safe_name(name)
        record = record_for(directory)
        if not record or record["status"] != "ready":
            raise ValueError("incomplete runtime; import the complete model package")
        try:
            await disk_work(verify_record, directory, record)
        except ValueError:
            atomic_json(directory / "runtime.json", {**record, "status": "error"})
            raise

    def binary(self, name, model=None):
        self.resolve(name, "libtorch", ("cpu",), model)
        path = native_binary(self.root / name)
        if not path.is_file():
            raise ValueError("installed WeNet runtime is missing its native executable")
        return path.absolute()

    def start(self, engine, device, offline=False, *, model=None):
        if engine not in ENGINES or device not in {"cpu", "cuda"}:
            raise ValueError("unknown engine or device")
        if type(offline) is not bool or (offline and not self.wheelhouse):
            raise ValueError("offline installation requires a release wheelhouse")
        name = engine + "-" + device
        if model:
            name += "-" + hashlib.sha256(safe_name(model).encode()).hexdigest()[:20]
        if name in self.tasks and not self.tasks[name].done():
            return self.jobs[name]
        if self.preparing_bundle or any(not task.done() for task in self.tasks.values()):
            raise RuntimeError("another runtime installation is running")
        directory = self.root / name
        if directory.exists():
            raise ValueError("runtime directory exists; use Check, or remove a failed install locally")
        if sys.version_info[:2] != (3, 12):
            raise ValueError("runtime installation requires the Python 3.12 service runtime")
        commands = install_commands(sys.executable, directory, engine, device, self.wheelhouse, offline)
        job = {"name": name, "engine": engine, "device": device, "status": "installing",
               "step": 0, "steps": len(commands) + 1, "log": "", "error": ""}
        if model:
            job["model"] = model
        self.jobs[name] = job
        self.tasks[name] = asyncio.create_task(self._install(job, commands, directory))
        return job

    async def start_bundle(self, store, name, model=None):
        if self.preparing_bundle or any(not task.done() for task in self.tasks.values()):
            raise RuntimeError("another runtime installation is running")
        self.preparing_bundle = True
        try:
            entry, wheelhouse = await disk_work(store.verified_environment, name, model)
            if model and self.binding(model, entry["device"]) not in ("", entry["name"]):
                raise ValueError("damaged model binding; re-import the selected model package")
            return self.start_locked(entry, wheelhouse)
        finally:
            self.preparing_bundle = False

    def start_locked(self, entry, wheelhouse):
        name = entry["name"]
        job = {**entry, "status": "installing", "step": 0, "steps": 4, "log": "", "error": ""}
        self.jobs[name] = job
        self.tasks[name] = asyncio.create_task(self._locked_install(job, Path(wheelhouse)))
        return job

    async def wait_ready(self, job):
        await self.tasks[job["name"]]
        if job["status"] != "ready":
            raise ValueError(f'{job["name"]}: {job["error"]}')
        return {key: job[key] for key in ("name", "status", "provider", "check", "reused")}

    async def _create_prefix(self, directory, job):
        for provider, command in providers(directory):
            try:
                if provider == "conda":
                    with conda_state(self.root) as state:
                        await self._run(command, job, extra_env=state)
                else:
                    await self._run(command, job)
                await self._run([str(interpreter(directory)), "-I", "-c",
                    "import sys, pathlib; assert sys.version_info[:2]==(3,12) "
                    "and pathlib.Path(sys.prefix).samefile(sys.argv[1]), 'wrong Python prefix'",
                    str(directory)], job)
                return provider
            except (RuntimeError, OSError, asyncio.TimeoutError):
                if provider == "venv":
                    raise
                if directory.exists():
                    await disk_work(shutil.rmtree, directory)
                job["log"] += f"\n{provider} unavailable offline; trying next provider\n"

    async def _locked_install(self, job, wheels):
        """Own the final path before creation. Only the checked receipt publishes it."""
        name, owner = job["name"], job.get("model")
        directory = self.root / name
        marker = self.root / ("." + name + ".owner")
        owned = False
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            with work_lock(self.root, ".install.lock"):
                pointer = self._pointer(owner, job["device"]) if owner else None
                if pointer and not pointer.exists():
                    atomic_json(pointer, {"name": name})
                if linked(directory) or linked(marker):
                    raise ValueError("runtime conflict; linked paths are not allowed")
                if directory.exists():
                    record = record_for(directory)
                    if (record and record.get("fingerprint") == job["fingerprint"]
                            and record.get("model") == owner and record.get("status") == "ready"
                            and record.get("digest")):
                        try:
                            await self.verify(name)
                        except ValueError:
                            pass
                        else:
                            if pointer:
                                atomic_json(pointer, {"name": name})
                            job.update(status="ready", step=4, reused=True,
                                       provider=record["provider"], check=record["check"])
                            return
                    if not marker.is_file() or marker.read_text() != job["fingerprint"]:
                        raise ValueError("runtime conflict; existing environment retained")
                    # Interrupted creation or a damaged, product-owned installation.
                    await disk_work(shutil.rmtree, directory)
                marker.write_text(job["fingerprint"])
                owned = True
                job.update(step=1, reused=False)
                job["provider"] = await self._create_prefix(directory, job)
                python = interpreter(directory)
                # The controller's bundled pip supports pip-less prefixes. Keep
                # argv bounded on Windows and never parse a supplied requirements file.
                pip = [sys.executable, "-I", "-m", "pip", "--isolated", "--python", str(python)]
                requirements = directory / "locked.txt"
                requirements.write_text("".join(p.absolute().as_uri() + "\n"
                                        for p in sorted(wheels.glob("*.whl"))), encoding="utf-8")
                job.update(step=2)
                await self._run([*pip, "install", "--no-index", "--no-deps", "--no-compile",
                                 "--no-cache-dir", "-r", str(requirements)], job)
                requirements.unlink()
                job.update(step=3)
                await self._run([*pip, "check"], job)
                job.update(step=4)
                if job["engine"] == "wenet-native":
                    native_binary(directory).chmod(0o755)
                job["check"] = await self.probe(python, job["engine"], job["device"])
                record = {k: v for k, v in job.items()
                          if k not in {"log", "step", "steps", "error", "reused"}}
                record.update(status="ready", prefix=str(directory),
                              digest=await disk_work(prefix_digest, directory))
                atomic_json(directory / "runtime.json", record)
                if pointer:
                    atomic_json(pointer, {"name": name})
                job.update(status="ready")
        except asyncio.CancelledError:
            job.update(status="error", error="installation cancelled")
            raise
        except Exception as error:
            job.update(status="error", error=diagnostic(str(error)) or type(error).__name__)
        finally:
            if owned and job["status"] != "ready":
                await disk_work(shutil.rmtree, directory, True)

    async def _run(self, command, job, *, extra_env=None):
        environment = isolated_env()
        if extra_env:
            environment.update(extra_env)
        environment.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                           UV_CACHE_DIR=str(self.root / ".uv-cache"))
        if self.in_worker:
            # A standalone exporter need not have the target GPU.
            environment["CUDA_VISIBLE_DEVICES"] = ""
        spawning = asyncio.create_task(asyncio.create_subprocess_exec(
            *command, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
            start_new_session=os.name != "nt" and not self.in_worker,
            env={**environment, "PIP_NO_INPUT": "1", "PYTHONUNBUFFERED": "1"}))
        child = None
        try:
            child = await asyncio.shield(spawning)
            async def read():
                while chunk := await child.stdout.read(4096):
                    job["log"] = (job["log"] + chunk.decode(errors="replace"))[-12000:]
                return await child.wait()
            result = await asyncio.wait_for(read(), 3600)
            if result:
                raise RuntimeError(f"runtime command exited with code {result}: {diagnostic(job['log'])}")
        finally:
            if child is None:
                child = await spawning
            if child.returncode is None:
                if os.name == "nt":
                    killer = await asyncio.create_subprocess_exec("taskkill", "/PID", str(child.pid), "/T", "/F",
                        stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
                    await killer.wait()
                elif self.in_worker:
                    child.terminate()
                else:
                    try:
                        os.killpg(child.pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                try:
                    await asyncio.wait_for(child.wait(), 5)
                except asyncio.TimeoutError:
                    if os.name == "nt" or self.in_worker:
                        child.kill()
                    else:
                        os.killpg(child.pid, signal.SIGKILL)
                    await child.wait()

    async def _install(self, job, commands, directory):
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            job.update(step=1)
            job["provider"] = await self._create_prefix(directory, job)
            for index, command in enumerate(commands, 2):
                job["step"] = index
                if "--python" in command:
                    command[command.index("--python") + 1] = str(interpreter(directory))
                await self._run(command, job)
            if job["engine"] == "wenet-native":
                binary = native_binary(directory)
                if not binary.is_file():
                    raise ValueError("native environment does not contain its executable")
                binary.chmod(0o755)
            result = await self.probe(interpreter(directory), job["engine"], job["device"])
            record = {key: job[key] for key in ("name", "engine", "device", "provider")}
            record.update(status="ready", check=result, prefix=str(directory),
                           digest=await disk_work(prefix_digest, directory))
            if job.get("model"):
                record["model"] = job["model"]
            atomic_json(directory / "runtime.json", record)
            if job.get("model"):
                atomic_json(self._pointer(job["model"], job["device"]), {"name": job["name"]})
            job["status"] = "ready"
        except asyncio.CancelledError:
            job.update(status="error", error="installation cancelled")
            raise
        except Exception as error:
            job.update(status="error", error=diagnostic(str(error)))
        finally:
            if job["status"] != "ready":
                # Only directories created by this job can reach here.
                shutil.rmtree(directory, ignore_errors=True)

    async def probe(self, python, engine, device):
        if engine not in ENGINES or device not in {"cpu", "cuda"}:
            raise ValueError("unknown engine or device")
        code = ("import importlib,importlib.util,json,sys; "
                + ("" if engine == "wenet-native" else "from aiohttp import web,WSMsgType; import numpy; ")
                + (f"assert importlib.util.find_spec({MODULES[engine]!r}); "
                   if engine in {"wenet-python", "wenet-native"} else
                   "".join(f"importlib.import_module({module!r}); " for module in PROFILES[engine]["modules"])) +
                 "result={'python':sys.version.split()[0],'imports':True,'inference_verified':False}; ")
        if engine == "wenet-python":
            code += ("from openlocalasr.runtimes.sensevoice_server import _install_shims,_import_wenet; "
                     "_install_shims(); _import_wenet(); ")
        if engine == "wenet-native":
            code += (
                "import os,subprocess,pathlib; "
                "root=pathlib.Path(importlib.util.find_spec('openlocalasr_wenet_native').origin).parent; "
                "env=dict(os.environ); key='PATH' if os.name=='nt' else 'LD_LIBRARY_PATH'; "
                "env[key]=str(root/'lib')+os.pathsep+env.get(key,''); "
                "binary=root/('websocket_server_main.exe' if os.name=='nt' else 'websocket_server_main'); "
                "p=subprocess.run([str(binary),'--help'],env=env,"
                "stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=30); "
                "assert p.returncode in (0,1) and 'core_number' in p.stdout, 'native executable could not load'; "
            )
        if PROFILES[engine]["torch"] or device == "cuda":
            code += "import torch,torchaudio; result['torch']=torch.__version__; result['cuda']=torch.version.cuda; "
        if device == "cuda":
            code += "assert torch.version.cuda, 'runtime has no CUDA libraries'; "
            if engine == "whisper":
                code += "import ctranslate2; result['gpu_count']=ctranslate2.get_cuda_device_count(); "
            else:
                code += "import torch; result['gpu_count']=torch.cuda.device_count(); "
            code += "result['device_available']=result['gpu_count']>0 and torch.cuda.is_available(); "
        else:
            if PROFILES[engine]["torch"]:
                code += "assert not torch.version.cuda, 'expected CPU PyTorch, found CUDA build'; "
            code += "result['device_available']=True; "
        code += "print('OPENLOCALASR_CHECK='+json.dumps(result))"
        job = {"log": ""}
        await self._run([str(python), "-I", "-B", "-c", code], job)
        for line in reversed(job["log"].splitlines()):
            if line.startswith("OPENLOCALASR_CHECK="):
                return json.loads(line.split("=", 1)[1])
        raise RuntimeError("runtime check did not return a result")

    async def check(self, name):
        entry = next((item for item in self.describe()["runtimes"] if item["name"] == name), None)
        if entry is None:
            raise ValueError("unknown runtime")
        await self.verify(name)
        try:
            entry["check"] = await self.probe(interpreter(self.root / name), entry["engine"], entry["device"])
        except Exception:
            atomic_json(self.root / name / "runtime.json", {**entry, "status": "error"})
            raise
        atomic_json(self.root / name / "runtime.json", entry)
        return entry

    async def close(self):
        for task in self.tasks.values():
            task.cancel()
        await asyncio.gather(*self.tasks.values(), return_exceptions=True)
