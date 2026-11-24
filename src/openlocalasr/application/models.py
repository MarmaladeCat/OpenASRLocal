"""独立服务的模型目录和进程生命周期，不引用 OpenNotes。"""

import asyncio
import os
import socket
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path

from ..domain.model_registry import load_catalog
from ..runtimes.devices import devices
from ..runtimes.runtime_adapters import RUNTIMES
from ..storage.model_catalog import ModelDownloads, primary_asset, valid_weights


@dataclass
class Replica:
    child: asyncio.subprocess.Process
    port: int
    device: str
    sessions: int = 0
    requests: int = 0


class ModelManager:
    def __init__(self, root, binary, policy="cpu"):
        self.root = Path(root).resolve()
        self.binary = str(Path(binary).resolve())
        self.downloads = ModelDownloads(self.root)
        self.active = ""
        self.state = "unconfigured"
        self.error = ""
        self.policy = policy
        self.replicas = []
        self.sessions = 0
        self.lock = asyncio.Lock()
        self.loading = None

    def status(self):
        if self.state == "ready" and any(r.child.returncode is not None for r in self.replicas):
            self.state, self.error = "error", "识别运行时已退出"
        return {
            "active": self.active,
            "status": self.state,
            "error": self.error,
            "sessions": self.sessions,
            "devicePolicy": self.policy,
            "replicas": [
                {"device": r.device, "sessions": r.sessions, "requests": r.requests}
                for r in self.replicas
            ],
        }

    @property
    def result_timeout(self):
        # These autoregressive models can take >60s on a CPU for a valid 60s
        # recording. Keep a finite deadline, and preserve the fast-worker default.
        if (
            self.active
            in (
                "qwen3_asr_1_7b",
                "whisper_large_v3_turbo",
                "qwen3_asr_0_6b",
                "vibevoice_asr",
                "voxtral_realtime",
                "fun_asr_nano",
            )
            and self.policy == "cpu"
        ):
            return 300
        return 60

    async def start(self, name):
        spec = load_catalog(self.root).get(name)
        if not spec or spec.task != "asr" or not valid_weights(self.root / name, spec.runtime):
            raise ValueError("模型未安装或不是 ASR 模型，请先下载：" + str(name))
        async with self.lock:
            if self.sessions or self.state == "loading":
                raise RuntimeError("有识别任务或加载任务进行中，请稍后切换")
            self.active, self.state, self.error = name, "loading", ""
            self.loading = asyncio.create_task(self._load(spec))

    async def _load(self, spec):
        try:
            await self._stop_child()
            directory = self.root / spec.name
            model_file = primary_asset(spec.runtime) or next(
                name
                for name in (
                    "model.safetensors",
                    "model.pt",
                    "final.quant.zip",
                    "final.zip",
                    "final.pt",
                )
                if (directory / name).is_file()
            )
            for device in await devices(self.policy, spec.runtime):
                with socket.socket() as reservation:
                    reservation.bind(("127.0.0.1", 0))
                    port = reservation.getsockname()[1]
                adapter = RUNTIMES[spec.runtime]
                env = adapter.environment()
                env["CUDA_VISIBLE_DEVICES"] = "" if device == "cpu" else device
                env["OPENLOCALASR_FUNASR_DEVICE"] = "cpu" if device == "cpu" else "cuda"
                if spec.runtime == "libtorch":
                    env["LD_LIBRARY_PATH"] = (
                        str(Path(self.binary).parent / "lib")
                        + os.pathsep
                        + env.get("LD_LIBRARY_PATH", "")
                    )
                child = await asyncio.create_subprocess_exec(
                    *adapter.command(str(directory), model_file, port, self.binary), env=env
                )
                self.replicas.append(Replica(child, port, device))
                for _ in range(720):
                    if child.returncode is not None:
                        raise RuntimeError(f"{device}: 推理进程启动失败，请检查服务日志")
                    try:
                        _, writer = await asyncio.wait_for(
                            asyncio.open_connection("127.0.0.1", port), 1
                        )
                        writer.close()
                        await writer.wait_closed()
                        break
                    except (OSError, asyncio.TimeoutError):
                        await asyncio.sleep(0.25)
                else:
                    raise RuntimeError("模型加载超时")
            self.state = "ready"
        except Exception as error:
            await self._stop_child()
            self.state, self.error = "error", str(error)

    @asynccontextmanager
    async def acquire(self, model):
        if self.status()["status"] != "ready":
            raise RuntimeError("ASR 模型尚未就绪")
        async with self.lock:
            if self.state != "ready" or model != self.active:
                raise ValueError("请求模型与当前服务模型不一致，当前模型：" + self.active)
            self.sessions += 1
            replica = min(self.replicas, key=lambda r: (r.sessions, r.requests))
            replica.sessions += 1
            replica.requests += 1
        try:
            yield "ws://127.0.0.1:%d" % replica.port
        finally:
            async with self.lock:
                self.sessions -= 1
                replica.sessions -= 1

    async def _stop_child(self):
        for replica in self.replicas:
            child = replica.child
            if child.returncode is None:
                child.terminate()
                try:
                    await asyncio.wait_for(child.wait(), 10)
                except asyncio.TimeoutError:
                    child.kill()
                    await child.wait()
        self.replicas.clear()

    async def close(self):
        if self.loading:
            self.loading.cancel()
            await asyncio.gather(self.loading, return_exceptions=True)
        await self._stop_child()
