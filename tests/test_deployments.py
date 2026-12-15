"""Device mapping, admission, draining and isolated authenticated worker protocols."""

import asyncio
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiohttp import ClientSession
from aiohttp.test_utils import TestServer
from websockets.legacy.client import connect

from openlocalasr.api.server import Recognizer
from openlocalasr.application.devices import visible_gpus
from openlocalasr.application.service import (
    Replica,
    RunningDeployment,
    ServiceManager,
    replica_environment,
)
from openlocalasr.domain.deployments import Deployment, device_environment, session_options
from openlocalasr.domain.model_registry import load_catalog
from openlocalasr.runtimes.devices import gpu_uuid
from openlocalasr.runtimes.worker import worker_app

RESULTS = Path(__file__).resolve().parents[1] / "test-results"


class ConfigTests(unittest.TestCase):
    def test_warmup_cannot_skip_decoder_via_silence_filter(self):
        from openlocalasr.engines.service_engines import OfflineEngine, load_engine

        class BrokenEngine(OfflineEngine):
            def transcribe(self, pcm, options):
                raise RuntimeError("decoder unavailable")

        with patch("openlocalasr.engines.service_engines.FunASR", return_value=BrokenEngine()):
            with self.assertRaisesRegex(RuntimeError, "decoder unavailable"):
                load_engine("funasr", ".", "cpu", "default", 1)

    def test_devices_respect_parent_mask_and_cpu_hides_cuda(self):
        env, actual = device_environment("cuda:1", {"CUDA_VISIBLE_DEVICES": "GPU-a,GPU-b"})
        self.assertEqual((env["CUDA_VISIBLE_DEVICES"], actual), ("GPU-b", "cuda:0"))
        self.assertEqual(device_environment("cpu", {"CUDA_VISIBLE_DEVICES": "0"})[0]
                         ["CUDA_VISIBLE_DEVICES"], "")
        for device, mask in (("cuda:2", "2,3"), ("cuda:0", ""), ("cuda:GPU-x", "GPU-a")):
            with self.assertRaises(ValueError):
                device_environment(device, {"CUDA_VISIBLE_DEVICES": mask})
        self.assertEqual(device_environment("cuda:2", {})[0]["CUDA_VISIBLE_DEVICES"], "2")

    def test_validation_and_capability_rejection(self):
        for fields in ({"devices": []}, {"threads": True}, {"queue_size": -1},
                       {"offline": "yes"}, {"compute_type": "fp8"}, {"extra": 1}):
            with self.assertRaises(ValueError):
                Deployment.parse({"name": "a", "model": "whisper_small", **fields})
        catalog = load_catalog("/nonexistent")
        for params in ({"hotwords": [{"text": "x", "weight": 2}]},
                       {"hotwords": ["x\ny"]}, {"hotwords": ["x:8"]},
                       {"language": 12}, {"hotwords": ["x"] * 101}):
            with self.assertRaises(ValueError):
                session_options(params)
        with self.assertRaises(ValueError):
            session_options({"hotwords": ["词语"]}, catalog["funasr_sensevoice_small"])
        self.assertEqual(session_options({"hotwords": [" term ", "term"]})["hotwords"], ["term"])


class FakeEngine:
    """Synthetic protocol behavior only; never used by product runtime selection."""

    def session(self, options, mode):
        words = list(options["hotwords"])

        class Session:
            def feed(self, pcm):
                if words == ["fail"]:
                    raise RuntimeError("simulated inference failure")
                if words == ["slow"]:
                    time.sleep(0.2)
                return [{"type": "partial_result", "nbest": [{"sentence": "preview"}]}]

            def finish(self):
                return [{"type": "final_result", "nbest": [{"sentence": ",".join(words) or "empty"}]}]

        return Session()


class WorkerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.server = TestServer(worker_app(FakeEngine(), "fixture-token"))
        await self.server.start_server()
        self.endpoint = {"url": str(self.server.make_url("/inference")).replace("http:", "ws:"),
                         "headers": {"Authorization": "Bearer fixture-token"}}

    async def asyncTearDown(self):
        await self.server.close()

    async def test_auth_capacity_file_mode_and_no_session_hotword_leak(self):
        async with ClientSession() as http:
            async with http.get(self.server.make_url("/health")) as response:
                self.assertEqual(response.status, 401)
        first = Recognizer(self.endpoint, "off", {"hotwords": ["first"], "language": None}, "file")
        await first.open()
        try:
            with self.assertRaises(Exception):
                async with connect(self.endpoint["url"], extra_headers=self.endpoint["headers"]):
                    pass
            await first.audio(b"\x00\x01" * 1600)
            preview, last = await first.receive()
            self.assertFalse(preview["sentence_end"])
            self.assertFalse(last)
            await first.finish()
            final, _ = await first.receive()
            self.assertEqual(final["text"], "first")
            self.assertTrue(final["sentence_end"])
            self.assertTrue((await first.receive())[1])
        finally:
            await first.close()
        second = Recognizer(self.endpoint, "off")
        await second.open()
        try:
            await second.finish()
            self.assertEqual((await second.receive())[0]["text"], "empty")
        finally:
            await second.close()

    async def test_disconnect_does_not_reuse_running_inference(self):
        first = Recognizer(self.endpoint, "off", {"hotwords": ["slow"], "language": None})
        await first.open()
        await first.audio(b"\0\0" * 1600)
        await asyncio.sleep(0.03)
        async with ClientSession(headers=self.endpoint["headers"]) as http:
            async with http.get(self.server.make_url("/health")) as response:
                self.assertTrue((await response.json())["busy"])
        await first.close()
        await asyncio.sleep(0.25)
        second = Recognizer(self.endpoint, "off")
        await second.open()
        await second.close()

    async def test_inference_failure_invalidates_replica_health(self):
        recognizer = Recognizer(self.endpoint, "off", {"hotwords": ["fail"], "language": None})
        await recognizer.open()
        try:
            await recognizer.audio(b"\0\0" * 1600)
            with self.assertRaises(RuntimeError):
                await recognizer.receive()
        finally:
            await recognizer.close()
        async with ClientSession(headers=self.endpoint["headers"]) as http:
            async with http.get(self.server.make_url("/health")) as response:
                self.assertFalse((await response.json())["ready"])


class SchedulingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        RESULTS.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=RESULTS)
        self.manager = ServiceManager(self.temp.name, "unused")
        self.manager._health = AsyncMock(return_value={"ready": True, "busy": False})
        self.manager._stop = AsyncMock()
        self.replicas = [Replica("cuda:0", child=SimpleNamespace(returncode=None), port=1,
                                 state="ready"),
                         Replica("cuda:2", child=SimpleNamespace(returncode=None), port=2,
                                 state="ready")]
        self.item = RunningDeployment(Deployment("shared", "whisper_small", queue_size=1),
                                      state="ready", replicas=self.replicas)
        self.manager.deployments["shared"] = self.item

    async def asyncTearDown(self):
        self.temp.cleanup()

    async def test_uuid_prefix_inventory_and_worker_follow_masked_enumeration(self):
        a = "GPU-8932f937-d72c-4106-c12f-20bd9faed9f6"
        b = "GPU-8932ffff-d72c-4106-c12f-20bd9faed9f6"
        c = "GPU-12345678-d72c-4106-c12f-20bd9faed9f6"
        rows = [{"index": str(i), "uuid": uuid} for i, uuid in enumerate((a, b, c))]
        mask = "GPU-12345678,GPU-8932f937"
        expected = [{"index": "0", "uuid": c}, {"index": "1", "uuid": a}]
        self.assertEqual(visible_gpus(rows, mask), expected)
        self.assertEqual([gpu_uuid(value) for value in (c[4:], a)], [r["uuid"] for r in expected])
        self.assertEqual(gpu_uuid("MIG-fixture"), "MIG-fixture")
        self.assertEqual(visible_gpus(rows, "GPU-8932,2"), [])
        for invalid in ("GPU-8932", "GPU-unknown", c, "2", ""):
            self.assertEqual(visible_gpus(rows, f"{c},{invalid},0"), expected[:1])
        requested = ["cuda:0", "cuda:" + a]
        with patch.dict(os.environ, CUDA_VISIBLE_DEVICES=mask), \
                patch("openlocalasr.application.service.devices", return_value=[c, a]) as probe:
            parent = await replica_environment(requested, "faster-whisper", "fixture-python")
            probe.assert_awaited_once_with("all", "faster-whisper", "fixture-python")
            for device, uuid in (("cuda:0", c), ("cuda:1", a), ("cuda:" + a, a), ("cuda:GPU-12345678", c)):
                env, resolved = device_environment(device, parent)
                self.assertEqual((env["CUDA_VISIBLE_DEVICES"], resolved), (uuid, "cuda:0"))
            with self.assertRaisesRegex(ValueError, "outside"):
                device_environment("cuda:" + b, parent)
            probe.return_value = [a, c]
            with self.assertRaisesRegex(ValueError, "enumeration"):
                await replica_environment(requested, "faster-whisper", "fixture-python")
            probe.return_value = [c]
            parent = await replica_environment(requested, "faster-whisper", "fixture-python")
            with self.assertRaisesRegex(ValueError, "outside"):
                device_environment("cuda:1", parent)
            self.assertEqual(os.environ["CUDA_VISIBLE_DEVICES"], mask)

    async def test_replicas_bounded_wait_cancellation_and_reuse(self):
        async with self.manager.acquire("shared") as first:
            async with self.manager.acquire("shared") as second:
                self.assertNotEqual(first["url"], second["url"])
                waiter = self.manager.acquire("shared")
                pending = asyncio.create_task(waiter.__aenter__())
                await asyncio.sleep(0)
                with self.assertRaisesRegex(RuntimeError, "capacity"):
                    async with self.manager.acquire("shared"):
                        pass
                pending.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await pending
                self.assertEqual(self.item.waiting, 0)
            async with self.manager.acquire("shared") as reused:
                self.assertEqual(reused["url"], second["url"])
        self.assertFalse(any(r.busy for r in self.replicas))

    async def test_draining_preserves_existing_lease_and_rejects_new(self):
        async with self.manager.acquire("shared"):
            unload = asyncio.create_task(self.manager.unload("shared"))
            await asyncio.sleep(0)
            self.assertFalse(unload.done())
            with self.assertRaisesRegex(RuntimeError, "not ready"):
                async with self.manager.acquire("shared"):
                    pass
        await unload
        self.assertNotIn("shared", self.manager.deployments)

    async def test_dead_replica_is_not_scheduled(self):
        self.replicas[0].child.returncode = 1
        async with self.manager.acquire("shared") as endpoint:
            self.assertIn(":2/", endpoint["url"])

    async def test_offline_preparation_does_not_download(self):
        with patch.object(self.manager.downloads, "start") as download:
            await self.manager.deploy(Deployment("offline", "whisper_small", offline=True))
            await self.manager.deployments["offline"].task
            self.assertEqual(self.manager.deployments["offline"].state, "error")
            download.assert_not_called()

    async def test_worker_launch_failure_cleans_process_and_reports_error(self):
        directory = Path(self.temp.name) / "whisper_small"
        directory.mkdir()
        for file in ("config.json", "model.bin", "tokenizer.json"):
            (directory / file).write_text("fixture")
        await self.manager.deploy(Deployment("broken", "whisper_small", python="/nonexistent/python"))
        await self.manager.deployments["broken"].task
        self.assertEqual(self.manager.deployments["broken"].state, "error")
        self.assertNotEqual(self.manager.deployments["broken"].error, "")

    async def test_real_child_lifecycle_and_private_settings_channel(self):
        directory = Path(self.temp.name) / "whisper_small"
        directory.mkdir()
        for file in ("config.json", "model.bin", "tokenizer.json"):
            (directory / file).write_text("fixture")
        spawn = asyncio.create_subprocess_exec
        children = []

        async def fake_engine_child(*args, **kwargs):
            self.assertNotIn("token", " ".join(args))
            self.assertEqual(kwargs["env"]["CUDA_VISIBLE_DEVICES"], "")
            self.assertTrue(kwargs["env"]["OPENLOCALASR_WORKER_PACKAGE"].endswith("openlocalasr"))
            self.assertIn("-I", args)
            self.assertNotIn("PYTHONPATH", kwargs["env"])
            kwargs["env"]["PYTHONPATH"] = os.pathsep.join(
                [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).parent.resolve())])
            code = ("import openlocalasr.engines.service_engines as e; "
                    "from test_deployments import FakeEngine; "
                    "e.load_engine=lambda *args: FakeEngine(); "
                    "from openlocalasr.runtimes.worker import main; main()")
            child = await spawn(sys.executable, "-c", code, "--libraries-ready", **kwargs)
            children.append(child)
            return child

        # Use real health/stop in this test, including shutdown of actual subprocesses.
        self.manager._health = ServiceManager._health.__get__(self.manager)
        self.manager._stop = ServiceManager._stop.__get__(self.manager)
        with patch("asyncio.create_subprocess_exec", side_effect=fake_engine_child):
            await self.manager.deploy(Deployment("process", "whisper_small", devices=("cpu", "cpu")))
            await self.manager.deployments["process"].task
        self.assertEqual(self.manager.deployments["process"].state, "ready")
        for replica in self.manager.describe()[-1]['replicas']:
            self.assertEqual(replica['benchmark']['status'], 'ready')
            self.assertEqual(replica['benchmark']['completed_runs'], 3)
            self.assertGreater(replica['load_seconds'], 0)
        try:
            async with self.manager.acquire("process") as endpoint:
                recognizer = Recognizer(endpoint, "off", {"hotwords": ["child"], "language": None})
                try:
                    await recognizer.open()
                    await recognizer.finish()
                    self.assertEqual((await recognizer.receive())[0]["text"], "child")
                finally:
                    await recognizer.close()
        finally:
            await self.manager.unload("process")
        self.assertEqual(len(children), 2)
        self.assertTrue(all(child.returncode is not None for child in children))
