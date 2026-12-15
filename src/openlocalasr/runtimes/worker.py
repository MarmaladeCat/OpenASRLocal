"""Authenticated loopback worker. Settings arrive over stdin, never process arguments."""

import asyncio
import json
import os
import secrets
import sys
import sysconfig
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from pathlib import Path

from aiohttp import WSMsgType, web

from ..domain.deployments import session_options
from ..foundation.worker_bootstrap import BOOTSTRAP
from .devices import gpu_uuid


def worker_app(engine, token):
    executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="inference")
    busy = False
    healthy = True

    @web.middleware
    async def auth(request, handler):
        if not secrets.compare_digest(request.headers.get("Authorization", "").encode(),
                                      ("Bearer " + token).encode()):
            raise web.HTTPUnauthorized()
        return await handler(request)

    app = web.Application(middlewares=[auth])

    async def health(request):
        return web.json_response({"ready": healthy, "busy": busy})

    async def inference(request):
        nonlocal busy
        if busy or not healthy:
            raise web.HTTPServiceUnavailable(text="replica busy")
        busy = True
        ws = web.WebSocketResponse(max_msg_size=1024 * 1024, heartbeat=20)
        pending = None
        session = None

        async def call(function, *args):
            nonlocal pending, healthy
            pending = asyncio.get_running_loop().run_in_executor(executor, function, *args)
            try:
                return await asyncio.shield(pending)
            except Exception:
                # A failed native call (including OOM) can leave framework state unsafe.
                # Health makes the controller retire this replica instead of reusing it.
                healthy = False
                raise

        try:
            await ws.prepare(request)
            first = await asyncio.wait_for(ws.receive_json(), 5)
            if not isinstance(first, dict) or first.get("signal") != "start":
                raise ValueError("start required")
            options = session_options(first.get("options", {}))
            mode = first.get("mode", "realtime")
            if mode not in {"file", "realtime"}:
                raise ValueError("invalid recognition mode")
            session = await call(engine.session, options, mode)
            await ws.send_json({"type": "server_ready"})
            total = 0
            while True:
                message = await asyncio.wait_for(ws.receive(), 120)
                if message.type == WSMsgType.BINARY:
                    pcm = message.data
                    total += len(pcm)
                    if len(pcm) % 2 or total > (60 if mode == "file" else 3600) * 32000:
                        raise ValueError("invalid PCM or session audio limit exceeded")
                    events = await call(session.feed, pcm)
                elif message.type == WSMsgType.TEXT:
                    control = json.loads(message.data)
                    if not isinstance(control, dict) or control.get("signal") != "end":
                        raise ValueError("end required")
                    events = await call(session.finish)
                    for event in events:
                        await ws.send_json(event)
                    await ws.send_json({"type": "speech_end"})
                    break
                else:
                    break
                for event in events:
                    await ws.send_json(event)
        except (Exception, asyncio.CancelledError):
            if not ws.closed and ws.prepared:
                try:
                    await ws.send_json({"status": "failed", "type": "error"})
                except ConnectionError:
                    pass
        finally:
            # Never reuse model state while a cancelled inference thread is still running.
            if pending is not None:
                await asyncio.shield(asyncio.gather(pending, return_exceptions=True))
            try:
                if session is not None and hasattr(session, "close"):
                    await call(session.close)
                await ws.close()
            finally:
                busy = False
        return ws

    async def cleanup(app):
        executor.shutdown(wait=True, cancel_futures=True)

    app.router.add_get("/health", health)
    app.router.add_get("/inference", inference)
    app.on_cleanup.append(cleanup)
    return app


async def run(settings):
    from ..engines.service_engines import load_engine

    with redirect_stdout(sys.stderr):
        placement = {"device": settings["device"]}
        if settings["device"] != "cpu":
            import torch

            if not torch.version.cuda or not torch.cuda.is_available():
                raise RuntimeError("CUDA unavailable in selected Python; verify PyTorch build, driver and visibility")
            # Run a kernel under the final mask. Driver discovery or a positive
            # device count alone is insufficient for CUDA readiness.
            if (torch.ones(1, device="cuda:0") + 1).item() != 2:
                raise RuntimeError("CUDA computation failed")
            props = torch.cuda.get_device_properties(0)
            placement.update(cuda=torch.version.cuda, name=props.name, uuid=gpu_uuid(props.uuid))
        engine = await asyncio.to_thread(load_engine, settings["runtime"], settings["directory"],
                                         settings["device"], settings["compute_type"],
                                         settings["threads"])
    runner = web.AppRunner(worker_app(engine, settings["token"]), shutdown_timeout=10, access_log=None)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = runner.addresses[0][1]
    print(json.dumps({"port": port, "placement": placement}), flush=True)
    sys.stdout = sys.stderr
    try:
        # Parent closes stdin on shutdown; also exits if the parent dies.
        await asyncio.to_thread(sys.stdin.buffer.read)
    finally:
        await runner.cleanup()


def main():
    # CUDA wheels carry user-space libraries in this engine environment. The dynamic
    # loader needs their paths before process startup; never import torch to find them.
    if "--libraries-ready" not in sys.argv:
        libraries = sorted((Path(sysconfig.get_path("purelib")) / "nvidia").glob("*/lib"))
        if libraries:
            env = dict(os.environ)
            env["LD_LIBRARY_PATH"] = os.pathsep.join([*map(str, libraries),
                *filter(None, env.get("LD_LIBRARY_PATH", "").split(os.pathsep))])
            env.setdefault("OPENLOCALASR_WORKER_PACKAGE", str(Path(__file__).resolve().parents[1]))
            os.execvpe(sys.executable, [sys.executable, "-I", "-B", "-c", BOOTSTRAP, "--libraries-ready"], env)
    settings = json.loads(sys.stdin.buffer.readline(65536))
    asyncio.run(run(settings))


if __name__ == "__main__":
    main()
