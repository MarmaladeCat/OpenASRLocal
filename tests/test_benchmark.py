"""Loopback native inference stays bounded without requiring mid-inference pong replies."""

import asyncio
import json
import unittest
from contextlib import suppress
from types import SimpleNamespace
from unittest.mock import patch

from websockets.exceptions import ConnectionClosed
from websockets.legacy.client import connect
from websockets.legacy.server import WebSocketServerProtocol, serve

from openlocalasr.application import benchmark


class BusyNativeProtocol(WebSocketServerProtocol):
    async def pong(self, data=b""):
        # A native decoder may not service control frames until inference ends.
        await asyncio.sleep(.2)
        await super().pong(data)


class BenchmarkTests(unittest.IsolatedAsyncioTestCase):
    async def test_busy_worker_finishes_and_stalled_worker_still_times_out(self):
        async def handler(socket):
            with suppress(ConnectionClosed):
                self.assertEqual(json.loads(await socket.recv())["signal"], "start")
                await socket.send('{"type":"server_ready"}')
                async for message in socket:
                    if isinstance(message, str) and json.loads(message).get("signal") == "end":
                        await asyncio.sleep(.08)
                        await socket.send('{"type":"speech_end"}')
                        return

        def accelerated_connect(*args, **kwargs):
            kwargs.setdefault("ping_interval", .01)
            kwargs.setdefault("ping_timeout", .01)
            return connect(*args, **kwargs)

        async with serve(handler, "127.0.0.1", 0, create_protocol=BusyNativeProtocol,
                         ping_interval=None) as server:
            replica = SimpleNamespace(port=server.sockets[0].getsockname()[1],
                                      native_binary=True, token="", device="cpu")
            with patch.object(benchmark, "connect", side_effect=accelerated_connect):
                elapsed = await asyncio.wait_for(benchmark.infer(replica, b"\0" * 640), 2)
                self.assertGreaterEqual(elapsed, .08)
                with self.assertRaisesRegex(RuntimeError, "speed probe failed"):
                    await benchmark.measure(replica, .03, lambda: asyncio.sleep(0))
                self.assertEqual(replica.benchmark["status"], "error")
                self.assertEqual(replica.benchmark["completed_runs"], 0)
