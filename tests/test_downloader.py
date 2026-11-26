"""Cart planning, v2 interoperability and authenticated downloader process lifecycle."""

import asyncio
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from aiohttp import ClientSession, CookieJar
from aiohttp.test_utils import TestServer
from test_offline_bundles import fixture_model, fixture_wheel

from openlocalasr.api.downloader import DownloadQueue, create_downloader_app, work_lock
from openlocalasr.application.download_plan import make_plan
from openlocalasr.storage.model_catalog import ModelDownloads
from openlocalasr.storage.offline_bundle import (
    BundleStore,
    create_collection,
    target_platform,
    validate_manifest,
)

RESULTS = Path(__file__).resolve().parents[1] / "test-results"
NETWORK = {"hf_endpoint": "https://huggingface.co", "index_url": "https://pypi.org/simple",
           "torch_index": "", "proxy": ""}


class CollectionTests(unittest.TestCase):
    def setUp(self):
        RESULTS.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=RESULTS)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_cart_deduplicates_models_and_compatible_environments(self):
        plan = make_plan({"models": ["funasr_sensevoice_small", "funasr_paraformer_zh",
                                    "whisper_small", "whisper_small", "zipformer_zh_en"],
                          "device": "cuda"}, self.root)
        self.assertEqual(len(plan["models"]), 4)
        self.assertEqual(len(plan["environments"]), 3)
        funasr = next(g for g in plan["environments"] if g["recipe"]["engine"] == "funasr")
        self.assertEqual(len(funasr["models"]), 2)
        sherpa = next(g for g in plan["environments"] if g["recipe"]["engine"] == "sherpa")
        self.assertEqual(sherpa["recipe"]["device"], "cpu")
        with self.assertRaisesRegex(ValueError, "specialized"):
            make_plan({"models": ["sensevoice_small"]}, self.root)
        self.assertFalse(make_plan({"models": ["sensevoice_small"], "include_environments": False},
                                   self.root)["environments"])

    def test_v2_shared_wheel_import_and_reference_validation(self):
        payload = self.root / "payload"
        wheels = payload / "wheels"
        wheels.mkdir(parents=True)
        product = fixture_wheel(wheels, "openlocalasr", "0.14.0", "openlocalasr")
        whisper = fixture_wheel(wheels, "faster_whisper", "1.2.1", "faster_whisper")
        sherpa = fixture_wheel(wheels, "sherpa_onnx", "2.0.3", "sherpa_onnx")
        envs = [{"recipe": {"engine": engine, "device": "cpu", "requirements": [], "constraints": []},
                 "target": target_platform(), "wheels": ["wheels/" + product.name, "wheels/" + wheel.name]}
                for engine, wheel in (("whisper", whisper), ("sherpa", sherpa))]
        downloads = ModelDownloads(self.root / "models")
        archive = self.root / "collection.zip"
        manifest = create_collection(payload, archive, [], downloads.catalog, envs)
        with zipfile.ZipFile(archive) as bundle:
            self.assertEqual(len(bundle.namelist()), 4)  # Shared product wheel appears once.
        store = BundleStore(self.root / "bundles", downloads)
        result = store.import_bundle(archive)
        self.assertEqual(len(result["environments"]), 2)
        self.assertIsNone(result["environment"])
        for environment in result["environments"]:
            entry, installed = store.verified_environment(environment["name"])
            self.assertEqual(len(list(installed.glob("*.whl"))), 2)
            self.assertEqual(entry["name"], environment["name"])
        self.assertEqual(store.import_bundle(archive), result)
        manifest["environments"][0]["wheels"].append("wheels/missing.whl")
        with self.assertRaisesRegex(ValueError, "references"):
            validate_manifest(manifest, downloads.catalog)

    def test_directory_ownership(self):
        with work_lock(self.root):
            with self.assertRaises(ValueError):
                with work_lock(self.root):
                    self.fail("two downloaders acquired the same cache")


class DownloaderHttpTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        RESULTS.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=RESULTS)
        self.root = Path(self.temp.name)
        self.queue = DownloadQueue(self.root / "downloader")
        self.shutdown = asyncio.Event()
        self.server = TestServer(create_downloader_app(self.queue, "fixture-key", self.shutdown))
        await self.server.start_server()
        self.client = ClientSession(headers={"Authorization": "Bearer fixture-key"})

    async def asyncTearDown(self):
        await self.client.close()
        await self.server.close()
        self.temp.cleanup()

    async def test_key_protects_page_assets_api_exports_and_quit(self):
        async with ClientSession(cookie_jar=CookieJar(unsafe=True)) as browser:
            for path in ("/", "/app.js", "/style.css", "/api/catalog", "/api/jobs",
                         "/api/jobs/missing/export", "/?key=wrong"):
                async with browser.get(self.server.make_url(path)) as response:
                    self.assertEqual(response.status, 401, path)
            async with browser.post(self.server.make_url("/api/quit"), json={}) as response:
                self.assertEqual(response.status, 401)
            self.assertFalse(self.shutdown.is_set())
            async with browser.get(self.server.make_url("/?key=fixture-key"), allow_redirects=False) as response:
                self.assertEqual(response.status, 303)
                self.assertEqual(response.headers["Location"], "/")
                self.assertIn("HttpOnly", response.headers["Set-Cookie"])
                self.assertIn("SameSite=Strict", response.headers["Set-Cookie"])
            async with browser.get(self.server.make_url("/")) as response:
                self.assertEqual(response.status, 200)
                self.assertNotIn("fixture-key", await response.text())
                self.assertEqual(response.headers["Referrer-Policy"], "no-referrer")
            async with browser.post(self.server.make_url("/api/quit"), json={},
                                    headers={"Origin": "https://foreign.example"}) as response:
                self.assertEqual(response.status, 403)
            self.assertFalse(self.shutdown.is_set())
        async with self.client.post(self.server.make_url("/api/quit"), json={}) as response:
            self.assertEqual(response.status, 200)
        await asyncio.wait_for(self.shutdown.wait(), 1)

    async def test_real_worker_cached_model_export_import_and_restart(self):
        fixture_model(self.queue.root / "models")
        selection = {"models": ["whisper_small", "whisper_small"], "include_environments": False}
        async with self.client.post(self.server.make_url("/api/plan"), json=selection) as response:
            self.assertEqual(len((await response.json())["models"]), 1)
        # Use a proxy containing a fictional secret: this cached/model-only job makes no requests.
        network = {**NETWORK, "proxy": "http://fixture:secret-value@127.0.0.1:1"}
        async with self.client.post(self.server.make_url("/api/jobs"),
                                    json={"selection": selection, "network": network}) as response:
            self.assertEqual(response.status, 202, await response.text())
            job = await response.json()
        await asyncio.wait_for(self.queue.tasks[job["id"]], 30)
        completed = self.queue.jobs[job["id"]]
        self.assertEqual(completed["status"], "ready", completed)
        self.assertEqual(completed["result"]["schema_version"], 2)
        self.assertNotIn("secret-value", json.dumps(completed))
        record = self.queue.root / "jobs" / (job["id"] + ".json")
        self.assertNotIn("secret-value", record.read_text())
        async with self.client.get(self.server.make_url(f'/api/jobs/{job["id"]}/export')) as response:
            self.assertEqual(response.status, 200)
            target = self.root / "transfer.zip"
            target.write_bytes(await response.read())
        store = BundleStore(self.root / "imported", ModelDownloads(self.root / "localasr-models"))
        self.assertEqual(store.import_bundle(target)["models"][0]["status"], "imported")
        restored = DownloadQueue(self.queue.root)
        self.assertEqual(restored.jobs[job["id"]]["status"], "ready")
        await restored.close()

    async def test_immediate_cancel_and_active_child_cleanup(self):
        fixture_model(self.queue.root / "models")
        selection = {"models": ["whisper_small"], "include_environments": False}
        queued = self.queue.submit(selection, NETWORK)
        await self.queue.cancel(queued["id"])
        self.assertEqual(queued["status"], "cancelled")
        original = asyncio.create_subprocess_exec
        started = asyncio.Event()
        children = []

        async def spawn(*args, **kwargs):
            if args[0] == "taskkill":
                return await original(*args, **kwargs)
            child = await original(sys.executable, "-u", "-c",
                "import sys,time;sys.stdin.readline();print('{}',flush=True);time.sleep(60)", **kwargs)
            children.append(child)
            started.set()
            return child

        with patch("openlocalasr.api.downloader.asyncio.create_subprocess_exec", spawn):
            running = self.queue.submit(selection, NETWORK)
            await asyncio.wait_for(started.wait(), 5)
            await self.queue.cancel(running["id"])
        self.assertEqual(running["status"], "cancelled")
        self.assertIsNotNone(children[0].returncode)
