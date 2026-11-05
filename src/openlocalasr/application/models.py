"""独立服务的模型目录和进程生命周期，不引用 OpenNotes。"""

import asyncio
import os
import socket
from contextlib import asynccontextmanager
from pathlib import Path

from ..domain.model_registry import load_catalog
from ..runtimes.runtime_adapters import RUNTIMES
from ..storage.model_catalog import ModelDownloads, valid_weights


class ModelManager:
    def __init__(self, root, binary):
        self.root = Path(root).resolve()
        self.binary = str(Path(binary).resolve())
        self.downloads = ModelDownloads(self.root)
        self.active = ""
        self.state = "unconfigured"
        self.error = ""
        self.child = None
        self.port = 0
        self.sessions = 0
        self.lock = asyncio.Lock()
        self.loading = None

    def status(self):
        if self.child and self.child.returncode is not None and self.state == "ready":
            self.state, self.error = "error", "识别运行时已退出"
        return {
            "active": self.active,
            "status": self.state,
            "error": self.error,
            "sessions": self.sessions,
        }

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
            model_file = next(
                name
                for name in ("model.pt", "final.quant.zip", "final.zip", "final.pt")
                if (directory / name).is_file()
            )
            with socket.socket() as reservation:
                reservation.bind(("127.0.0.1", 0))
                self.port = reservation.getsockname()[1]
            adapter = RUNTIMES[spec.runtime]
            env = adapter.environment()
            if spec.runtime == "libtorch":
                env["LD_LIBRARY_PATH"] = (
                    str(Path(self.binary).parent / "lib")
                    + os.pathsep
                    + env.get("LD_LIBRARY_PATH", "")
                )
            self.child = await asyncio.create_subprocess_exec(
                *adapter.command(str(directory), model_file, self.port, self.binary), env=env
            )
            for _ in range(720):
                if self.child.returncode is not None:
                    raise RuntimeError("推理进程启动失败，请检查依赖、模型与服务日志")
                try:
                    _, writer = await asyncio.wait_for(
                        asyncio.open_connection("127.0.0.1", self.port), 1
                    )
                    writer.close()
                    await writer.wait_closed()
                    self.state = "ready"
                    return
                except (OSError, asyncio.TimeoutError):
                    await asyncio.sleep(0.25)
            raise RuntimeError("模型加载超时")
        except Exception as error:
            self.state, self.error = "error", str(error)
            await self._stop_child()

    @asynccontextmanager
    async def acquire(self, model):
        if self.status()["status"] != "ready":
            raise RuntimeError("ASR 模型尚未就绪")
        async with self.lock:
            if self.state != "ready" or model != self.active:
                raise ValueError("请求模型与当前服务模型不一致，当前模型：" + self.active)
            self.sessions += 1
        try:
            yield "ws://127.0.0.1:%d" % self.port
        finally:
            async with self.lock:
                self.sessions -= 1

    async def _stop_child(self):
        if self.child and self.child.returncode is None:
            self.child.terminate()
            try:
                await asyncio.wait_for(self.child.wait(), 10)
            except asyncio.TimeoutError:
                self.child.kill()
                await self.child.wait()
        self.child = None

    async def close(self):
        if self.loading:
            self.loading.cancel()
            await asyncio.gather(self.loading, return_exceptions=True)
        await self._stop_child()
