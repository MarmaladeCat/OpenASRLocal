"""Persistent management and runtime preparation; no simulated GPU acceptance."""

import asyncio
import json
import os
import sys
import tempfile
import unittest
import venv
from pathlib import Path
from unittest.mock import Mock, patch

from aiohttp import ClientSession
from aiohttp.test_utils import TestServer

from openlocalasr.api.server import create_app
from openlocalasr.application.administration import Administration
from openlocalasr.application.environments import Environments, install_commands, interpreter
from openlocalasr.application.service import ServiceManager
from openlocalasr.domain.deployments import Deployment
from openlocalasr.storage.access_keys import AccessKeys
from openlocalasr.storage.security import ManagementAuth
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
        self.auth = ManagementAuth(self.settings.path.with_suffix('.auth.sqlite3'))
        self.token = self.auth.setup('fixture-password-123')['token']
        self.server = TestServer(create_app(self.manager, punctuation="off", administration=self.admin,
                                           environments=self.envs, auth=self.auth))
        await self.server.start_server()
        self.client = ClientSession(headers={"Authorization": "Bearer " + self.token})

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
            async with anonymous.get(self.server.make_url("/settings")) as response:
                self.assertEqual(response.status, 200)
                self.assertIn('id="admin-nav"', await response.text())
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

    async def test_model_owned_runtime_installation_and_precision_validation(self):
        async with self.client.get(self.server.make_url('/v1/models')) as response:
            catalog = {item['name']: item for item in (await response.json())['models']}
        self.assertEqual(catalog['qwen3_asr_06b']['execution']['engine'], 'qwen')
        self.assertNotIn('qwen3_asr_0_6b', catalog)
        self.assertEqual(catalog['funasr_sensevoice_small']['execution']['precisions']['cuda'], ['default', 'float32'])
        self.assertEqual(catalog['zipformer_zh_en']['execution']['devices'], ['cpu'])
        self.assertEqual(catalog['voxtral_realtime']['execution']['precisions']['cpu'], ['default'])
        with patch.object(self.envs, 'start', Mock(return_value={'status': 'installing'})) as start:
            async with self.client.post(self.server.make_url('/v1/models/qwen3_asr_06b/runtime'),
                                        json={'device': 'cpu', 'offline': True}) as response:
                self.assertEqual(response.status, 202)
            start.assert_called_once_with('qwen', 'cpu', True, model='qwen3_asr_06b')
            for model, body in [('zipformer_zh_en', {'device': 'cuda'}), ('unknown', {}),
                                ('qwen3_asr_06b', {'device': 'cpu', 'engine': 'whisper'})]:
                async with self.client.post(self.server.make_url(f'/v1/models/{model}/runtime'), json=body) as response:
                    self.assertEqual(response.status, 400)
            self.assertEqual(start.call_count, 1)
        async with self.client.post(self.server.make_url('/v1/deployments'), json={
            'name': 'invalid', 'model': 'funasr_sensevoice_small', 'compute_type': 'int8',
        }) as response:
            self.assertEqual(response.status, 400)
        self.assertFalse(self.settings.path.exists())

    async def test_legacy_qwen_profile_keeps_its_adapter_even_with_missing_weights(self):
        legacy = "qwen3_asr_0_6b"
        await self.admin.change("save", {"name": "existing", "model": legacy, "offline": True})
        self.assertEqual(Settings(self.settings.path).data["deployments"][0]["model"], legacy)
        async with self.client.post(self.server.make_url("/v1/models/refresh")) as response:
            models = {item["name"]: item for item in (await response.json())["models"]}
        self.assertEqual(models[legacy]["execution"]["engine"], "transformers")
        self.assertFalse(models[legacy]["downloadable"])
        self.assertFalse(models[legacy]["installed"])
        self.assertEqual(models["qwen3_asr_06b"]["execution"]["engine"], "qwen")

    async def test_automatic_binding_and_local_interpreter_do_not_cross_models(self):
        directory = self.root / 'runtimes/qwen-cpu'
        executable = interpreter(directory)
        executable.parent.mkdir(parents=True)
        executable.touch()
        (directory / 'runtime.json').write_text(json.dumps({
            'name': 'qwen-cpu', 'engine': 'qwen', 'device': 'cpu', 'status': 'ready'}))
        value = {'name': 'paired', 'model': 'qwen3_asr_06b', 'runtime': 'auto', 'offline': True}
        await self.admin.change('save', value)
        config = Deployment.parse(self.settings.data['deployments'][0])
        spec = self.manager.validate(config)
        self.assertEqual(self.manager.inference_python(config, spec), str(executable.absolute()))
        self.assertEqual(Settings(self.settings.path).data['deployments'][0]['runtime'], 'auto')
        with self.assertRaises(ValueError):
            self.manager.validate(Deployment.parse({**value, 'model': 'whisper_small', 'runtime': 'qwen-cpu'}))
        self.settings.save({'deployments': [{'name': 'local', 'model': 'whisper_small',
                                           'python': sys.executable, 'offline': True}]})
        await self.admin.change('save', {'name': 'local', 'model': 'whisper_small', 'offline': True})
        self.assertEqual(self.settings.data['deployments'][0]['python'], sys.executable)
        await self.admin.change('save', {'name': 'local', 'model': 'qwen3_asr_06b', 'runtime': 'auto', 'offline': True})
        self.assertEqual(self.settings.data['deployments'][0]['python'], '')

    async def test_key_lifecycle_permissions_and_restart(self):
        async with self.client.post(self.server.make_url('/v1/keys'), json={'name': 'Portal'}) as response:
            self.assertEqual(response.status, 201)
            self.assertEqual(response.headers['Cache-Control'], 'no-store')
            issued = await response.json()
        token, identifier = issued['key'], issued['credential']['id']
        store = AccessKeys(self.settings.path.with_suffix('.auth.sqlite3'))
        self.assertTrue(store.accepts(token))
        self.assertNotIn(token.encode(), store.path.read_bytes())
        self.assertNotIn('digest', json.dumps(store.public()))
        if os.name != 'nt':
            self.assertEqual(store.path.stat().st_mode & 0o777, 0o600)
        async with ClientSession(headers={'Authorization': 'Bearer ' + token}) as recognition:
            for path in ['/v1/service', '/v1/protocol']:
                async with recognition.get(self.server.make_url(path)) as response:
                    self.assertEqual(response.status, 200)
            for method, path in [('GET', '/v1/keys'), ('POST', '/v1/keys'), ('GET', '/v1/config'),
                                 ('GET', '/v1/models'), ('PUT', '/v1/models/active'),
                                 ('POST', '/v1/models/qwen3_asr_06b/runtime'), ('DELETE', '/v1/deployments/any')]:
                async with recognition.request(method, self.server.make_url(path), json={}) as response:
                    self.assertEqual(response.status, 403)
            for enabled in [False, True]:
                async with self.client.patch(self.server.make_url('/v1/keys/' + identifier),
                                             json={'enabled': enabled, 'name': 'Renamed Portal'}) as response:
                    self.assertEqual(response.status, 200)
                async with recognition.get(self.server.make_url('/v1/service')) as response:
                    self.assertEqual(response.status, 200 if enabled else 401)
                self.assertEqual(AccessKeys(store.path).accepts(token), enabled)
            async with self.client.delete(self.server.make_url('/v1/keys/' + identifier)) as response:
                self.assertEqual(response.status, 200)
            async with recognition.get(self.server.make_url('/v1/service')) as response:
                self.assertEqual(response.status, 401)
        self.assertFalse(AccessKeys(store.path).accepts(token))
        async with self.client.patch(self.server.make_url('/v1/keys/' + identifier), json={'enabled': True}) as response:
            self.assertEqual(response.status, 400)

    async def test_key_write_failure_and_invalid_input_leave_credentials_unchanged(self):
        store = AccessKeys(self.root / 'failure.sqlite3')
        issued = store.create({'name': 'Portal'})
        with patch('openlocalasr.storage.access_keys.connection', side_effect=OSError('fixture full disk')):
            with self.assertRaises(OSError):
                store.change(issued['credential']['id'])
        self.assertTrue(store.accepts(issued['key']))
        self.assertTrue(AccessKeys(store.path).accepts(issued['key']))
        for body in [{}, {'name': ''}, {'name': []}, {'name': 'a' * 101}, {'name': 'a', 'enabled': True}]:
            async with self.client.post(self.server.make_url('/v1/keys'), json=body) as response:
                self.assertEqual(response.status, 400)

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

    async def test_shared_http_replica_lists_persist_per_model_without_false_readiness(self):
        self.admin.shared = True
        profiles = [
            {"name": "first", "model": "whisper_small", "devices": ["cpu", "cpu"]},
            {"name": "second", "model": "qwen3_asr_06b", "devices": ["cuda:1", "cuda:0"]},
        ]
        for profile in profiles:
            async with self.client.post(self.server.make_url("/v1/deployments"), json={
                **profile, "offline": True, "activate": True, "runtime": "auto"
            }) as response:
                self.assertEqual(response.status, 202)
            await self.manager.deployments[profile["name"]].task
        restored = json.loads(json.dumps(Settings(self.settings.path).public()))
        self.assertEqual(restored["default"], "second")
        async with self.client.get(self.server.make_url("/v1/models")) as response:
            state = await response.json()
        self.assertEqual(state["servingMode"], "shared")
        for records in (restored["deployments"], state["deployments"]):
            self.assertEqual([{key: item[key] for key in profiles[0]} for item in records], profiles)
        self.assertEqual([item["status"] for item in state["deployments"]], ["error", "error"])
        self.assertFalse(any(item["replicas"] for item in state["deployments"]))  # Missing weights.

    async def test_explicit_deploy_activates_hardware_profile_and_persists_selection(self):
        await self.admin.change('save', {'name':'first', 'model':'whisper_small', 'offline':True})
        await self.manager.deployments['first'].task
        async with self.client.post(self.server.make_url('/v1/deployments'), json={
            'name':'second', 'model':'qwen3_asr_06b', 'runtime':'auto', 'offline':True, 'activate':True}) as response:
            self.assertEqual(response.status, 202)
        self.assertEqual(set(self.manager.deployments), {'second'})
        self.assertEqual(self.manager.active, 'second')
        self.assertEqual(Settings(self.settings.path).data['default'], 'second')
        await self.manager.deployments['second'].task
        self.assertEqual(self.manager.status()['status'], 'error')  # Missing weights are never ready.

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
