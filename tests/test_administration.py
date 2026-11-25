"""Persistent management and runtime preparation; no simulated GPU acceptance."""

import asyncio
import json
import os
import sys
import tempfile
import unittest
import venv
from pathlib import Path
from unittest.mock import patch

from aiohttp import ClientSession
from aiohttp.test_utils import TestServer

from openlocalasr.api.server import create_app
from openlocalasr.application.administration import Administration
from openlocalasr.application.environments import Environments, install_commands, interpreter
from openlocalasr.application.service import ServiceManager
from openlocalasr.domain.deployments import Deployment
from openlocalasr.storage.settings import Settings

RESULTS = Path(__file__).resolve().parents[1] / "test-results"


class ManagementTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        RESULTS.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=RESULTS)
        self.root = Path(self.temp.name)
        self.settings = Settings(self.root / "service.json")
        self.envs = Environments(self.root / "runtimes")
        self.manager = ServiceManager(self.root / "models", environments=self.envs)
        self.admin = Administration(self.manager, self.settings)
        self.server = TestServer(create_app(self.manager, "fixture-key", "off", self.admin, self.envs))
        await self.server.start_server()
        self.client = ClientSession(headers={"Authorization": "Bearer fixture-key"})

    async def asyncTearDown(self):
        await self.client.close()
        await self.server.close()
        await self.admin.close()
        await self.envs.close()
        await self.manager.close()
        self.temp.cleanup()

    async def test_public_page_private_management_and_restart_defaults(self):
        async with ClientSession() as anonymous:
            async with anonymous.get(self.server.make_url("/admin")) as response:
                self.assertEqual(response.status, 200)
                self.assertIn("deploymentForm", await response.text())
                self.assertIn("frame-ancestors 'none'", response.headers["Content-Security-Policy"])
            async with anonymous.get(self.server.make_url("/v1/config")) as response:
                self.assertEqual(response.status, 401)
        fields = {"name": "qwen", "model": "qwen3_asr_0_6b", "offline": True,
                  "hotwords": ["LocalASR"], "language": "Chinese"}
        # Use a known catalog ID, independent of display titles.
        from openlocalasr.domain.model_registry import load_catalog
        fields["model"] = next(s.name for s in load_catalog(self.manager.root).values() if s.runtime == "qwen-asr")
        async with self.client.post(self.server.make_url("/v1/deployments"), json=fields) as response:
            self.assertEqual(response.status, 202, await response.text())
        await self.manager.deployments["qwen"].task
        self.assertEqual(self.manager.deployments["qwen"].state, "error")
        restored = Settings(self.settings.path)
        self.assertEqual(restored.data["default"], "qwen")
        config = Deployment.parse(restored.data["deployments"][0])
        self.assertEqual(config.hotwords, ("LocalASR",))
        self.assertEqual(self.manager.options("qwen", {})["hotwords"], ["LocalASR"])
        self.assertEqual(self.manager.options("qwen", {"hotwords": []})["hotwords"], [])
        async with self.client.delete(self.server.make_url("/v1/deployments/qwen")) as response:
            self.assertEqual(response.status, 200)
        self.assertEqual(Settings(self.settings.path).data, {"deployments": [], "default": ""})

    async def test_disk_failure_and_invalid_runtime_do_not_change_live_state(self):
        value = {"name": "a", "model": "whisper_small", "offline": True}
        with patch.object(self.settings, "save", side_effect=OSError("fixture full disk")):
            with self.assertRaises(OSError):
                await self.admin.change("save", value)
        self.assertFalse(self.manager.deployments)
        with self.assertRaises(ValueError):
            await self.admin.change("save", {**value, "runtime": "missing"})
        with self.assertRaises(ValueError):
            await self.admin.change("save", {**value, "python": "/arbitrary"})
        self.assertFalse(self.settings.path.exists())

    async def test_single_mode_preserves_profiles_without_loading_or_implicit_switch(self):
        for name in ("first", "second"):
            await self.admin.change("save", {"name": name, "model": "whisper_small", "offline": True})
        self.assertEqual(set(self.manager.deployments), {"first"})
        await self.manager.deployments["first"].task
        async with self.client.post(self.server.make_url("/v1/deployments"),
                                    json={"name": "third", "model": "whisper_large_v3", "offline": True}) as r:
            self.assertEqual(r.status, 202)
        with self.assertRaises(ValueError):
            async with self.manager.acquire("second"):
                self.fail("inactive deployment accepted inference")
        self.manager.deployments["first"].waiting = 1
        with self.assertRaises(RuntimeError):
            await self.admin.change("default", "second")
        self.assertEqual(Settings(self.settings.path).data["default"], "first")
        self.manager.deployments["first"].waiting = 0
        await self.admin.change("default", "second")
        self.assertEqual(set(self.manager.deployments), {"second"})
        self.assertEqual(Settings(self.settings.path).data["default"], "second")
        self.assertEqual(len(self.settings.public()["deployments"]), 3)

    async def test_shared_mode_keeps_independent_deployments(self):
        self.admin.shared = True
        for name in ("east", "west"):
            await self.admin.change("save", {"name": name, "model": "whisper_small", "offline": True})
        await self.admin.change("default", "west")
        self.assertEqual(self.manager.active, "west")
        self.assertEqual(set(self.manager.deployments), {"east", "west"})

    async def test_service_description_tracks_only_active_deployment_and_replacement(self):
        async def describe():
            async with self.client.get(self.server.make_url("/v1/service")) as response:
                self.assertEqual(response.status, 200)
                return await response.json()
        empty = await describe()
        self.assertEqual(empty["status"], "unconfigured")
        self.assertIsNone(empty["active"])
        self.admin.shared = True
        for name in ("east", "west"):
            await self.admin.change("save", {"name": name, "model": "whisper_small", "offline": True})
            await self.manager.deployments[name].task
        east = await describe()
        self.assertEqual(east["status"], "error")
        self.assertEqual(east["active"]["name"], "east")
        self.assertNotIn("deployments", east)
        self.assertNotIn("python", json.dumps(east))
        await self.admin.change("default", "west")
        west = await describe()
        self.assertEqual(west["active"]["name"], "west")
        self.assertNotEqual(east["active"]["revision"], west["active"]["revision"])
        await self.admin.change("save", {"name": "west", "model": "whisper_small", "offline": True})
        self.assertNotEqual(west["active"]["revision"], (await describe())["active"]["revision"])

    async def test_cancelled_http_caller_finishes_persisted_operation(self):
        entered, release = asyncio.Event(), asyncio.Event()
        original = self.manager.deploy

        async def delayed(config):
            entered.set()
            await release.wait()
            return await original(config)

        with patch.object(self.manager, "deploy", delayed):
            task = asyncio.create_task(self.admin.change("save", {
                "name": "a", "model": "whisper_small", "offline": True}))
            await entered.wait()
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            release.set()
            await asyncio.gather(*self.admin.tasks)
        self.assertIn("a", self.manager.deployments)
        self.assertEqual(Settings(self.settings.path).data["default"], "a")

    async def test_runtime_job_failure_cleanup_and_bounded_output(self):
        job = {"name": "fixture", "engine": "whisper", "device": "cpu", "status": "installing", "log": ""}
        destination = self.root / "runtimes/fixture"
        destination.mkdir(parents=True)
        await self.envs._install(job, [[sys.executable, "-c", "print('x'*20000); raise SystemExit(2)"]], destination)
        self.assertEqual(job["status"], "error")
        self.assertLessEqual(len(job["log"]), 12000)
        self.assertFalse(destination.exists())

    async def test_offline_commands_and_cuda_runtime_selection(self):
        wheels = self.root / "wheels"
        wheels.mkdir()
        (wheels / "openlocalasr-0.14.0-py3-none-any.whl").touch()
        commands = install_commands(sys.executable, self.root / "qwen", "qwen", "cuda", wheels)
        self.assertTrue(all("--no-index" in command for command in commands if "install" in command))
        self.assertFalse(any("--index-url" in command for command in commands))
        with self.assertRaises(ValueError):
            install_commands(sys.executable, self.root / "sherpa", "sherpa", "cuda", wheels)
        with self.assertRaises(ValueError):
            Settings(self._invalid_settings())

    async def test_managed_interpreter_keeps_venv_path(self):
        directory = self.root / "runtimes/qwen-cpu"
        executable = interpreter(directory)
        if os.name == "nt":
            # Windows venvs use executable redirectors, not privileged symlinks.
            venv.create(directory, with_pip=False)
        else:
            executable.parent.mkdir(parents=True)
            executable.symlink_to(sys.executable)
        (directory / "runtime.json").write_text(json.dumps({"name": "qwen-cpu", "engine": "qwen",
                                                            "device": "cpu", "status": "ready"}))
        self.assertEqual(self.envs.resolve("qwen-cpu", "qwen-asr", ["cpu"]), str(executable.absolute()))
        with self.assertRaises(ValueError):
            self.envs.resolve("qwen-cpu", "qwen-asr", ["cuda:0"])

    def _invalid_settings(self):
        path = self.root / "invalid.json"
        path.write_text(json.dumps({"deployments": [], "default": "unknown"}))
        return path
