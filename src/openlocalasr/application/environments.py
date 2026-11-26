"""Product-owned inference environments and bounded background installation jobs."""

import asyncio
import json
import os
import shutil
import signal
import sys
from pathlib import Path

ENGINES = {"funasr": "funasr", "whisper": "faster-whisper", "sherpa": "sherpa-onnx",
           "qwen": "qwen-asr"}
MODULES = {"funasr": "funasr", "whisper": "faster_whisper", "sherpa": "sherpa_onnx",
           "qwen": "qwen_asr"}


def interpreter(directory):
    return Path(directory) / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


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
    if engine == "sherpa" and device == "cuda":
        raise ValueError("the pinned sherpa runtime is CPU-only")
    requirement = product_requirement(wheelhouse)
    local = wheelhouse if offline else None
    pip = [str(interpreter(directory)), "-m", "pip"]
    commands = [[str(python), "-m", "venv", str(directory)]]
    if engine in {"funasr", "qwen"} or device == "cuda":
        commands.append([*pip, "install", "torch==2.9.1", "torchaudio==2.9.1",
                         *(["--no-index", "--find-links", str(local)] if local else
                           ["--index-url", "https://download.pytorch.org/whl/" +
                            ("cu128" if device == "cuda" else "cpu")])])
    commands.append([*pip, "install", *(["--no-index", "--find-links", str(local)]
                    if local else []), requirement + "[" + engine + "]"])
    commands.append([*pip, "check"])
    return commands


class Environments:
    def __init__(self, root, wheelhouse=None):
        self.root = Path(root)
        self.wheelhouse = wheelhouse
        self.jobs = {}
        self.tasks = {}
        self.preparing_bundle = False

    def describe(self):
        entries = {}
        if self.root.exists():
            for path in self.root.glob("*/runtime.json"):
                try:
                    item = json.loads(path.read_text(encoding="utf-8"))
                    if item["name"] == path.parent.name and interpreter(path.parent).is_file():
                        entries[item["name"]] = item
                except (OSError, ValueError, KeyError, TypeError):
                    continue
        return {"engines": [{"id": key, "adapter": value,
                             "devices": ["cpu"] if key == "sherpa" else ["cpu", "cuda"]}
                            for key, value in ENGINES.items()],
                "runtimes": list(entries.values()), "jobs": list(self.jobs.values()),
                "offline_wheels": bool(self.wheelhouse)}

    def resolve(self, name, adapter, devices):
        entry = next((item for item in self.describe()["runtimes"] if item["name"] == name), None)
        if not entry or entry.get("status") != "ready":
            raise ValueError("runtime is not installed and checked")
        if ENGINES.get(entry.get("engine")) != adapter:
            raise ValueError("runtime engine does not match model")
        if any(device.startswith("cuda:") for device in devices) and entry["device"] != "cuda":
            raise ValueError("CUDA deployment requires a CUDA runtime")
        # Preserve the venv entry path: resolving its Python symlink loses pyvenv.cfg.
        return str(interpreter(self.root / name).absolute())

    def start(self, engine, device, offline=False):
        if engine not in ENGINES or device not in {"cpu", "cuda"}:
            raise ValueError("unknown engine or device")
        if type(offline) is not bool or (offline and not self.wheelhouse):
            raise ValueError("offline installation requires a release wheelhouse")
        name = engine + "-" + device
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
               "step": 0, "steps": len(commands), "log": "", "error": ""}
        self.jobs[name] = job
        self.tasks[name] = asyncio.create_task(self._install(job, commands, directory))
        return job

    async def start_bundle(self, store, name):
        if self.preparing_bundle or any(not task.done() for task in self.tasks.values()):
            raise RuntimeError("another runtime installation is running")
        self.preparing_bundle = True
        try:
            entry, wheelhouse = await asyncio.to_thread(store.verified_environment, name)
            directory = self.root / entry["name"]
            if directory.exists() or directory.is_symlink():
                record = next((r for r in self.describe()["runtimes"] if r["name"] == name), None)
                if record and record.get("fingerprint") == entry["fingerprint"] and record.get("status") == "ready":
                    return record
                raise ValueError("runtime conflict; existing environment retained")
            # Install all resolved wheels without dependency resolution or index access.
            commands = [
                [sys.executable, "-m", "venv", str(directory)],
                [str(interpreter(directory)), "-m", "pip", "--isolated", "install", "--no-index",
                 "--no-deps", *map(str, sorted(wheelhouse.glob("*.whl")))],
                [str(interpreter(directory)), "-m", "pip", "--isolated", "check"],
            ]
            job = {**entry, "status": "installing", "step": 0, "steps": len(commands),
                   "log": "", "error": ""}
            self.jobs[name] = job
            self.tasks[name] = asyncio.create_task(self._install(job, commands, directory))
            return job
        finally:
            self.preparing_bundle = False

    async def _run(self, command, job):
        environment = {key: value for key, value in os.environ.items()
                       if key not in {"PYTHONPATH", "PYTHONHOME"}}
        spawning = asyncio.create_task(asyncio.create_subprocess_exec(
            *command, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
            start_new_session=os.name != "nt",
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
                raise RuntimeError(f"runtime command exited with code {result}; inspect job log")
        finally:
            if child is None:
                child = await spawning
            if child.returncode is None:
                if os.name == "nt":
                    killer = await asyncio.create_subprocess_exec("taskkill", "/PID", str(child.pid), "/T", "/F",
                        stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
                    await killer.wait()
                else:
                    try:
                        os.killpg(child.pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                try:
                    await asyncio.wait_for(child.wait(), 5)
                except asyncio.TimeoutError:
                    if os.name == "nt":
                        child.kill()
                    else:
                        os.killpg(child.pid, signal.SIGKILL)
                    await child.wait()

    async def _install(self, job, commands, directory):
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            for index, command in enumerate(commands, 1):
                job["step"] = index
                await self._run(command, job)
            result = await self.probe(interpreter(directory), job["engine"], job["device"])
            record = {key: job[key] for key in ("name", "engine", "device")}
            if "fingerprint" in job:
                record.update({key: job[key] for key in ("fingerprint", "target", "requirements", "constraints")})
            record.update(status="ready", check=result)
            (directory / "runtime.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
            job["status"] = "ready"
        except asyncio.CancelledError:
            job.update(status="error", error="installation cancelled")
            raise
        except Exception as error:
            job.update(status="error", error=str(error))
        finally:
            if job["status"] != "ready":
                # Only directories created by this job can reach here.
                shutil.rmtree(directory, ignore_errors=True)

    async def probe(self, python, engine, device):
        if engine not in ENGINES or device not in {"cpu", "cuda"}:
            raise ValueError("unknown engine or device")
        code = ("import importlib,json,sys; importlib.import_module(" + repr(MODULES[engine]) + "); "
                "result={'python':sys.version.split()[0],'imports':True,'inference_verified':False}; ")
        if device == "cuda":
            code += "import torch; assert torch.version.cuda, 'runtime has no CUDA libraries'; "
            if engine == "whisper":
                code += "import ctranslate2; result['gpu_count']=ctranslate2.get_cuda_device_count(); "
            else:
                code += "import torch; result['gpu_count']=torch.cuda.device_count(); "
            code += "result['device_available']=result['gpu_count']>0; "
        else:
            code += "result['device_available']=True; "
        code += "print('OPENLOCALASR_CHECK='+json.dumps(result))"
        job = {"log": ""}
        await self._run([str(python), "-c", code], job)
        for line in reversed(job["log"].splitlines()):
            if line.startswith("OPENLOCALASR_CHECK="):
                return json.loads(line.split("=", 1)[1])
        raise RuntimeError("runtime check did not return a result")

    async def check(self, name):
        entry = next((item for item in self.describe()["runtimes"] if item["name"] == name), None)
        if entry is None:
            raise ValueError("unknown runtime")
        result = await self.probe(interpreter(self.root / name), entry["engine"], entry["device"])
        entry["check"] = result
        (self.root / name / "runtime.json").write_text(json.dumps(entry, indent=2), encoding="utf-8")
        return entry

    async def close(self):
        for task in self.tasks.values():
            task.cancel()
        await asyncio.gather(*self.tasks.values(), return_exceptions=True)
