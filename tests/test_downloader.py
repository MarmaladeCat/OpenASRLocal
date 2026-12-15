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

from openlocalasr import __version__
from openlocalasr.api.downloader import DownloadQueue, create_downloader_app, work_lock
from openlocalasr.application.download_plan import make_plan
from openlocalasr.application.download_workspace import cleanup_task
from openlocalasr.application.downloader_settings import cache_environment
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

    def test_cart_deduplicates_models_but_never_shares_environments(self):
        plan = make_plan({"models": ["funasr_sensevoice_small", "funasr_paraformer_zh",
                                    "whisper_small", "whisper_small", "zipformer_zh_en"],
                          "device": "cuda"}, self.root)
        self.assertEqual(len(plan["models"]), 4)
        self.assertEqual(len(plan["environments"]), 4)
        self.assertEqual(len({g["id"] for g in plan["environments"]}), 4)
        funasr = [g for g in plan["environments"] if g["recipe"]["engine"] == "funasr"]
        self.assertEqual([g["models"] for g in funasr], [["funasr_paraformer_zh"], ["funasr_sensevoice_small"]])
        sherpa = next(g for g in plan["environments"] if g["recipe"]["engine"] == "sherpa")
        self.assertEqual(sherpa["recipe"]["device"], "cpu")
        sensevoice = make_plan({"models": ["sensevoice_small"]}, self.root)
        self.assertEqual(sensevoice["environments"][0]["recipe"]["engine"], "wenet-python")
        self.assertFalse(make_plan({"models": ["sensevoice_small"], "include_environments": False},
                                   self.root)["environments"])

    def test_v2_shared_wheel_import_and_reference_validation(self):
        payload = self.root / "payload"
        wheels = payload / "wheels"
        wheels.mkdir(parents=True)
        product = fixture_wheel(wheels, "openlocalasr", __version__, "openlocalasr")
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

    def test_restart_persists_stop_and_retains_resumable_transients(self):
        identifier = "a" * 32
        directory = self.root / "tasks" / identifier
        directory.mkdir(parents=True)
        for name in (".openlocalasr-download-fixture", ".wheels-fixture", ".package-fixture"):
            stage = directory / name
            stage.mkdir()
            (stage / "partial.bin").write_bytes(b"partial")
        (directory / ".bundle-fixture").write_bytes(b"partial ZIP")
        export = directory / (identifier + ".zip")
        export.write_bytes(b"existing export")
        cached = directory / "pip-cache"
        cached.mkdir()
        (cached / "retained").write_bytes(b"cache")
        legacy = self.root / "models/.opennotes-download-unknown"
        legacy.mkdir(parents=True)
        (legacy / "retain").write_bytes(b"not owned by this task")
        job = {"id": identifier, "status": "running", "state": "downloading",
               "verification": {"file": {"state": "downloading"}},
               "components": {"done": {"state": "ready"}, "partial": {"state": "downloading"}}}
        records = self.root / "jobs"
        records.mkdir()
        path = records / (identifier + ".json")
        path.write_text(json.dumps(job), encoding="utf-8")
        restored = DownloadQueue(self.root, own_lock=True)
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(saved["status"], "stopped")
            self.assertEqual(saved["state"], "stopped")
            self.assertEqual(saved["verification"]["file"]["state"], "stopped")
            self.assertEqual(saved["components"]["partial"]["state"], "stopped")
            self.assertEqual(saved["components"]["done"]["state"], "ready")
            self.assertFalse(saved["cleanup_pending"])
            self.assertTrue((directory / ".openlocalasr-download-fixture/partial.bin").is_file())
            self.assertTrue((cached / "retained").is_file())
            self.assertTrue((legacy / "retain").is_file())
        finally:
            asyncio.run(restored.close())

    def test_cleanup_waits_for_worker_and_rejects_unowned_paths(self):
        identifier = "b" * 32
        directory = self.root / "tasks" / identifier
        stage = directory / ".openlocalasr-download-fixture"
        stage.mkdir(parents=True)
        (stage / "partial").write_bytes(b"still downloading")
        with work_lock(directory, ".worker.lock"):
            self.assertFalse(cleanup_task(self.root, identifier))
            self.assertTrue(stage.is_dir())
        self.assertFalse(cleanup_task(self.root, "../outside"))
        self.assertTrue(cleanup_task(self.root, identifier))
        self.assertFalse(stage.exists())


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
            for path in ("/", "/app.js", "/style.css", "/connection.js", "/api/catalog", "/api/jobs",
                         "/api/sources", "/api/jobs/missing/export", "/?key=wrong"):
                async with browser.get(self.server.make_url(path)) as response:
                    self.assertEqual(response.status, 401, path)
            async with browser.post(self.server.make_url("/api/quit"), json={}) as response:
                self.assertEqual(response.status, 401)
            self.assertFalse(self.shutdown.is_set())
            async with browser.post(self.server.make_url("/api/source-latency"),
                                    json={"group": "pypi", "network": {}}) as response:
                self.assertEqual(response.status, 401)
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

    async def test_source_api_validation_and_disconnect_cancel(self):
        async with self.client.get(self.server.make_url("/api/sources")) as response:
            self.assertEqual(len((await response.json())["pypi"]), 7)
        for body in [{"group": "custom", "network": {}}, {"group": {}, "network": {}},
                     {"group": "hf", "network": {}, "url": "http://localhost/private"}]:
            async with self.client.post(self.server.make_url("/api/source-latency"), json=body) as response:
                self.assertEqual(response.status, 400)
        async with self.client.post(self.server.make_url("/api/source-latency"),
                                    json={"group": "hf", "network": {}},
                                    headers={"Origin": "https://foreign.example"}) as response:
            self.assertEqual(response.status, 403)
        started, cancelled = asyncio.Event(), asyncio.Event()
        async def slow(*args):
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()
        with patch("openlocalasr.api.downloader.SourceLatency.measure", slow):
            request = asyncio.create_task(self.client.post(self.server.make_url("/api/source-latency"),
                                                          json={"group": "hf", "network": {}}))
            await asyncio.wait_for(started.wait(), 1)
            request.cancel()
            await asyncio.gather(request, return_exceptions=True)
            await asyncio.wait_for(cancelled.wait(), 2)

    async def test_source_busy_has_bounded_retry_after_without_relaxing_validation(self):
        async def busy(*args):
            return None
        with patch("openlocalasr.api.downloader.SourceLatency.measure", busy):
            async with self.client.post(self.server.make_url("/api/source-latency"),
                                        json={"group": "hf", "network": {}}) as response:
                self.assertEqual(response.status, 429)
                self.assertGreaterEqual(int(response.headers["Retry-After"]), 1)
                self.assertLessEqual(int(response.headers["Retry-After"]), 10)
                self.assertEqual(response.headers["Cache-Control"], "no-store")
                self.assertNotIn("sources", await response.json())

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
        self.assertEqual(completed["state"], "ready")
        self.assertEqual(completed["result"]["schema_version"], 2)
        self.assertEqual(len(self.queue.jobs), 1)
        self.assertTrue(completed["plan"]["prepared"])
        self.assertGreater(completed["verified_at"], completed["created_at"])
        self.assertEqual(completed["verification"]["models:whisper_small"]["state"], "ready")
        self.assertEqual(completed["components"]["models:whisper_small"]["state"], "ready")
        self.assertEqual(completed["stage"], "complete")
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
        self.assertEqual(restored.jobs[job["id"]]["verification"], completed["verification"])
        archive = Path(completed["export_directory"]) / completed["result"]["filename"]
        self.assertEqual(restored.published_archive(restored.jobs[job["id"]]), archive)
        async with self.client.get(self.server.make_url("/api/jobs")) as response:
            self.assertEqual((await response.json())["jobs"][0]["export_path"], str(archive))
        archive.unlink()
        async with self.client.get(self.server.make_url("/api/jobs")) as response:
            self.assertNotIn("export_path", (await response.json())["jobs"][0])
        await restored.close()

    async def test_legacy_export_paths_require_a_completed_download_and_intact_size(self):
        identifier = "f" * 32
        for folder in [self.queue.root / "exports", self.queue.root / "tasks" / identifier]:
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / (identifier + ".zip")
            path.write_bytes(b"old export")
            record = {"id": identifier, "status": "ready", "result": {
                "filename": path.name, "bytes": path.stat().st_size}}
            if folder.name == identifier:
                record["directory"] = str(folder)
            self.assertEqual(self.queue.published_archive(record), path)
            for status in ["paused", "error", "running", "queued", "stopped", "cancelled"]:
                self.assertIsNone(self.queue.published_archive({**record, "status": status}))
            self.assertIsNone(self.queue.published_archive({**record, "kind": "preparation"}))
            path.write_bytes(b"truncated")
            self.assertIsNone(self.queue.published_archive(record))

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
                "import sys,time,json;from pathlib import Path;"
                "from openlocalasr.application.download_workspace import work_lock;"
                "data=json.loads(sys.stdin.readline());task=Path(data['job']['directory']);"
                "lock=work_lock(task,'.worker.lock');lock.__enter__();"
                "stage=task/'.openlocalasr-download-interrupted';stage.mkdir();"
                "(stage/'partial').write_bytes(b'partial model');"
                "(task/'retained.zip').write_bytes(b'complete export');"
                "print(json.dumps(dict(phase='models',item='whisper_small',"
                "state='downloading',received=7,total=100)),flush=True);time.sleep(60)", **kwargs)
            children.append(child)
            started.set()
            return child

        with patch("openlocalasr.api.downloader.asyncio.create_subprocess_exec", spawn):
            running = self.queue.submit(selection, NETWORK)
            await asyncio.wait_for(started.wait(), 5)
            async def received_progress():
                while running["phase"] != "models":
                    await asyncio.sleep(.01)
            await asyncio.wait_for(received_progress(), 5)
            path = self.queue.root / "jobs" / (running["id"] + ".json")
            snapshot = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(snapshot["received"], 7)
            self.assertEqual(snapshot["phase"], "models")
            await self.queue.cancel(running["id"])
        self.assertEqual(running["status"], "cancelled")
        self.assertIsNotNone(children[0].returncode)
        directory = Path(running["directory"])
        self.assertFalse((directory / ".openlocalasr-download-interrupted").exists())
        self.assertTrue((directory / "retained.zip").is_file())
        self.assertFalse(running["cleanup_pending"])

    async def test_target_confirmation_snapshots_and_independent_tasks(self):
        fixture_model(self.queue.root / "models")
        selection = {"models": ["whisper_small"], "include_environments": False}
        async with self.client.post(self.server.make_url("/api/preparations"),
                                    json={"selection": selection}) as response:
            self.assertEqual(response.status, 400)
        self.queue.save_settings({**self.queue.settings, "target": "windows-amd64"})
        async with self.client.post(self.server.make_url("/api/preparations"),
                                    json={"selection": selection}) as response:
            prepared = await response.json()
            self.assertEqual(response.status, 202)
        await self.queue.tasks[prepared["id"]]
        async with self.client.post(self.server.make_url("/api/jobs"), json={
            "selection": selection, "prepared_id": prepared["id"]
        }) as response:
            first = await response.json()
            self.assertEqual(response.status, 202)
        self.queue.save_settings({**self.queue.settings, "target": "linux-arm64"})
        async with self.client.post(self.server.make_url("/api/jobs"), json={
            "selection": selection, "prepared_id": prepared["id"]
        }) as response:
            self.assertEqual(response.status, 400)
        second = self.queue.submit({**selection, "target": "linux-arm64"}, NETWORK)
        await asyncio.gather(self.queue.tasks[first["id"]], self.queue.tasks[second["id"]])
        self.assertEqual(self.queue.jobs[first["id"]]["plan"]["target"]["os"], "win32")
        self.assertEqual(second["plan"]["target"]["arch"], "aarch64")
        self.assertNotEqual(first["directory"], second["directory"])
        for job in (self.queue.jobs[first["id"]], second):
            self.assertEqual(job["status"], "ready", job.get("error"))
            self.assertTrue((Path(job["export_directory"]) / (job["id"] + ".tar.bz2")).is_file())
            self.assertEqual(job["components"]["models:whisper_small"]["state"], "ready")

    async def test_saved_settings_relocation_lock_and_credentials(self):
        async with self.client.get(self.server.make_url("/api/settings")) as response:
            initial = await response.json()
        target = self.root / "LocalASREnv with spaces"
        draft = {**initial, "mirror": "custom", "hf_source": "custom", "torch_source": "cu124",
                 "work_directory": str(target),
                 "network": {**NETWORK, "index_url": "https://example.com/simple",
                             "proxy": "http://fixture:secret-value@127.0.0.1:1"}}
        self.assertEqual(self.queue.root, self.root / "downloader")
        with work_lock(target):
            async with self.client.post(self.server.make_url("/api/settings"), json=draft) as response:
                self.assertEqual(response.status, 400)
        self.assertEqual(self.queue.settings, initial)
        async with self.client.post(self.server.make_url("/api/settings"), json=draft) as response:
            self.assertEqual(response.status, 200, await response.text())
            saved = await response.json()
        self.assertEqual(self.queue.root, target)
        self.assertTrue(saved["network"]["torch_index"].endswith("/cu124"))
        self.assertNotIn("secret-value", (target / "settings.json").read_text())
        with self.assertRaises(ValueError):
            with work_lock(target):
                self.fail("saved target is not locked")
        restored = DownloadQueue(target)
        self.assertEqual(restored.settings["network"]["proxy"], "")
        self.assertEqual(restored.settings["network"]["index_url"], "https://example.com/simple")
        await restored.close()
        env = cache_environment(target)
        for key in ("TMP", "TEMP", "TMPDIR", "PIP_CACHE_DIR", "HF_HOME", "TORCH_HOME", "XDG_CACHE_HOME"):
            self.assertTrue(Path(env[key]).is_relative_to(target), key)
        self.assertEqual(env["PYTHONDONTWRITEBYTECODE"], "1")

    async def test_directory_change_waits_for_active_job_and_save_failure_is_atomic(self):
        started = asyncio.Event()

        async def pending(*args):
            started.set()
            await asyncio.Event().wait()

        with patch.object(self.queue, "_run", side_effect=pending):
            job = self.queue.submit({"models": ["whisper_small"], "include_environments": False}, NETWORK)
            await started.wait()
            draft = {**self.queue.settings, "work_directory": str(self.root / "new")}
            with self.assertRaisesRegex(RuntimeError, "active jobs"):
                self.queue.save_settings(draft)
            await self.queue.cancel(job["id"])
        before = self.queue.settings
        with patch("pathlib.Path.replace", side_effect=OSError("fixture write failure")):
            with self.assertRaisesRegex(ValueError, "could not save"):
                self.queue.save_settings({**before, "mirror": "tsinghua"})
        self.assertEqual(self.queue.settings, before)

    async def test_preparation_long_inventory_and_stale_selection(self):
        folder = fixture_model(self.queue.root / "models")
        # The preparation result exceeds asyncio's default 64 KiB line limit.
        for index in range(500):
            (folder / f"token-{index:04}.txt").write_bytes(b"fixture")
        selection = {"models": ["whisper_small"], "include_environments": False}
        async with self.client.post(self.server.make_url("/api/preparations"),
                                    json={"selection": selection, "network": NETWORK}) as response:
            self.assertEqual(response.status, 202)
            job = await response.json()
        await asyncio.wait_for(self.queue.tasks[job["id"]], 30)
        ready = self.queue.jobs[job["id"]]
        self.assertEqual(ready["status"], "ready", ready.get("error"))
        self.assertEqual(len(ready["result"]["plan"]["models"][0]["inventory"]["files"]), 503)
        self.assertEqual(ready["result"]["plan"]["models"][0]["device"], "cuda")
        async with self.client.get(self.server.make_url(f'/api/jobs/{job["id"]}/export')) as response:
            self.assertEqual(response.status, 400)
        for selected, network in (
            ({**selection, "device": "cpu"}, NETWORK),
            (selection, {**NETWORK, "index_url": "https://example.com/simple"}),
        ):
            async with self.client.post(self.server.make_url("/api/jobs"), json={
                "selection": selected, "network": network, "prepared_id": job["id"],
            }) as response:
                self.assertEqual(response.status, 400, await response.text())
        # A previous version prepared CPU when no device was supplied. Its request
        # fingerprint is identical, but its inventory cannot serve a CUDA request.
        ready["result"]["plan"]["models"][0]["device"] = "cpu"
        async with self.client.post(self.server.make_url("/api/jobs"), json={
            "selection": selection, "network": NETWORK, "prepared_id": job["id"],
        }) as response:
            self.assertEqual(response.status, 400)
            self.assertIn("target device changed", await response.text())
