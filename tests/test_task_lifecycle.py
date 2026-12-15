"""Current task controls and tar.bz2 interchange, using fixture data only."""

import asyncio
import errno
import hashlib
import io
import json
import shutil
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_downloader import NETWORK, RESULTS
from test_offline_bundles import fixture_model, fixture_wheel

from openlocalasr import __version__
from openlocalasr.api.downloader import DownloadQueue, live_session_group
from openlocalasr.application.download_plan import make_plan
from openlocalasr.application.environments import Environments
from openlocalasr.application.offline_imports import OfflineImports
from openlocalasr.entrypoints.dependency_inventory import download_locked
from openlocalasr.entrypoints.download_worker import prepare
from openlocalasr.entrypoints.environment_wheels import wheel
from openlocalasr.storage.model_catalog import ModelDownloads
from openlocalasr.storage.offline_bundle import BundleStore, create_collection, target_platform


class TaskLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        RESULTS.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=RESULTS)
        self.root = Path(self.temp.name)
        self.queue = DownloadQueue(self.root / "queue")
        fixture_model(self.queue.root / "models")
        self.selection = {"models": ["whisper_small"], "include_environments": False}

    async def asyncTearDown(self):
        await self.queue.close()
        self.temp.cleanup()

    async def test_pause_stop_retry_delete_and_fifo_with_real_children(self):
        original = asyncio.create_subprocess_exec
        children = []

        async def spawn(*args, **kwargs):
            if args[0] == "taskkill":
                return await original(*args, **kwargs)
            child = await original(sys.executable, "-u", "-c",
                "import sys,json,time;from pathlib import Path;"
                "from openlocalasr.application.download_workspace import work_lock;"
                "data=json.loads(sys.stdin.readline());p=Path(data['job']['directory']);"
                "lock=work_lock(p,'.worker.lock');lock.__enter__();"
                "(p/'verified-file').write_bytes(b'reusable');"
                "print(json.dumps({'phase':'models','state':'downloading'}),flush=True);time.sleep(60)",
                **kwargs)
            children.append(child)
            return child

        async def wait_phase(job):
            async with asyncio.timeout(10):
                while job["phase"] != "models":
                    await asyncio.sleep(.01)

        with patch("openlocalasr.api.downloader.asyncio.create_subprocess_exec", spawn):
            first = self.queue.submit(self.selection, NETWORK)
            second = self.queue.submit(self.selection, NETWORK)
            await wait_phase(first)
            self.assertEqual(second["status"], "queued")
            await self.queue.control(first["id"], "pause")
            self.assertEqual(first["status"], "paused")
            self.assertIsNotNone(children[0].returncode)
            self.assertEqual((Path(first["directory"]) / "verified-file").read_bytes(), b"reusable")
            await wait_phase(second)
            await self.queue.control(second["id"], "stop")
            self.assertEqual(second["status"], "stopped")
        await self.queue.control(first["id"], "resume")
        await self.queue.tasks[first["id"]]
        self.assertEqual(first["status"], "ready", first.get("error"))
        exported = Path(first["export_directory"]) / (first["id"] + ".tar.bz2")
        self.assertTrue(tarfile.is_tarfile(exported))
        await self.queue.control(first["id"], "delete")
        self.assertTrue(exported.is_file())
        self.assertTrue((self.queue.root / "models/whisper_small/model.bin").is_file())
        self.assertFalse((Path(first["directory"]) / "verified-file").exists())
        self.assertFalse(Path(first["directory"]).exists())
        self.assertNotIn(first["id"], self.queue.jobs)
        self.assertEqual(second["status"], "stopped")  # Stop never schedules itself.

    async def test_export_cannot_be_owned_by_another_tasks_cleanup(self):
        for directory in (self.queue.root / "tasks" / ("a" * 32) / "exports",
                          self.queue.root / "models" / "whisper_small"):
            with self.assertRaisesRegex(ValueError, "internal"):
                self.queue.submit(self.selection, NETWORK, export_directory=directory)
        self.assertEqual(self.queue.jobs, {})

    async def test_export_failure_retries_without_network_and_auto_imports(self):
        output = self.root / "not-a-directory"
        output.write_bytes(b"obstruction")
        job = self.queue.submit(self.selection, NETWORK, export_directory=output, auto_import=True)
        self.queue.imports = OfflineImports(self.root / "bundles", ModelDownloads(self.root / "installed"))
        await self.queue.tasks[job["id"]]
        self.assertEqual(job["status"], "error")
        self.assertEqual(job["stage"], "packaging")
        self.assertTrue(job["plan"]["prepared"])
        output.unlink()
        await self.queue.control(job["id"], "retry")
        await self.queue.tasks[job["id"]]
        self.assertEqual(job["status"], "ready", job.get("error"))
        self.assertEqual(job["import_result"]["models"][0]["status"], "imported")
        self.assertTrue((output / (job["id"] + ".tar.bz2")).is_file())
        await self.queue.imports.close()

    async def test_published_export_recovered_after_pause_stop_and_restart(self):
        original = asyncio.create_subprocess_exec
        wrapper = """
import time
from openlocalasr.entrypoints import download_worker as w
original = w.digest_file
def delayed(path):
    if str(path).endswith('.tar.bz2'):
        w.event(phase='packaging', item='published')
        time.sleep(60)
    return original(path)
w.digest_file = delayed
w.main()
"""
        async def spawn(*args, **kwargs):
            if args[0] == "taskkill":
                return await original(*args, **kwargs)
            return await original(sys.executable, "-B", "-u", "-c", wrapper, **kwargs)
        for operation in ("pause", "stop", "stop-before-publication"):
            before_publish = operation == "stop-before-publication"
            if before_publish:
                wrapper = wrapper.replace("w.main()", """
from openlocalasr.storage import offline_bundle as b
def interrupted_publish(*args):
    w.event(phase='packaging', item='published')
    time.sleep(60)
b.publish_bundle = interrupted_publish
w.main()
""")
            with self.subTest(operation=operation):
                with patch("openlocalasr.api.downloader.asyncio.create_subprocess_exec", spawn):
                    job = self.queue.submit(self.selection, NETWORK)
                    async with asyncio.timeout(15):
                        while job["item"] != "published":
                            await asyncio.sleep(.02)
                    await self.queue.control(job["id"], "stop" if before_publish else operation)
                output = Path(job["export_directory"]) / (job["id"] + ".tar.bz2")
                before = output.read_bytes() if output.exists() else None
                self.assertEqual(output.exists(), not before_publish)
                self.assertNotIn("result", job)
                await self.queue.close()
                self.queue = DownloadQueue(self.queue.root)
                await self.queue.control(job["id"], "retry")
                await self.queue.tasks[job["id"]]
                self.assertEqual(self.queue.jobs[job["id"]]["status"], "ready")
                if before is not None:
                    self.assertEqual(output.read_bytes(), before)
                self.assertTrue(tarfile.is_tarfile(output))

    @unittest.skipUnless(sys.platform == "linux", "Linux process-group ownership")
    async def test_fifo_reaps_term_resistant_descendant_even_after_leader_exit(self):
        original = asyncio.create_subprocess_exec
        outsider = await original(sys.executable, "-c", "import time;time.sleep(60)",
                                  start_new_session=True)
        self.addAsyncCleanup(self._reap_outsider, outsider)
        for exit_leader in (False, True):
            pidfile = self.root / ("pid-" + str(exit_leader))
            descendant = ("import signal,time;from pathlib import Path;"
                          "signal.signal(signal.SIGTERM,signal.SIG_IGN);"
                          f"Path({str(pidfile)!r}).write_text(str(__import__('os').getpid()));time.sleep(60)")
            wrapper = f"""
import subprocess,sys,time,json
from pathlib import Path
p=subprocess.Popen([sys.executable,'-c',{descendant!r}],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
while not Path({str(pidfile)!r}).exists(): time.sleep(.01)
print(json.dumps({{'phase':'models','item':'descendant'}}),flush=True)
{"sys.exit(0)" if exit_leader else "time.sleep(60)"}
"""
            calls = []
            async def spawn(*args, **kwargs):
                if calls:
                    self.assertFalse(live_session_group(calls[0].pid), "FIFO released before group exit")
                    return await original(*args, **kwargs)
                child = await original(sys.executable, "-u", "-c", wrapper, **kwargs)
                calls.append(child)
                return child
            with patch("openlocalasr.api.downloader.asyncio.create_subprocess_exec", spawn):
                first = self.queue.submit(self.selection, NETWORK)
                second = self.queue.submit(self.selection, NETWORK)
                async with asyncio.timeout(15):
                    while first["item"] != "descendant":
                        await asyncio.sleep(.01)
                    if not exit_leader:
                        await self.queue.control(first["id"], "stop")
                    await self.queue.tasks[first["id"]]
                    await self.queue.tasks[second["id"]]
                self.assertEqual(second["status"], "ready")
                self.assertFalse(live_session_group(calls[0].pid))
                self.assertIsNone(outsider.returncode)

    async def _reap_outsider(self, child):
        child.kill()
        await child.wait()

    async def test_auto_import_conflict_is_actionable_and_terminal(self):
        existing = fixture_model(self.root / "installed")
        (existing / "model.bin").write_bytes(b"different")
        self.queue.imports = OfflineImports(self.root / "bundles", ModelDownloads(existing.parent))
        self.addAsyncCleanup(self.queue.imports.close)
        job = self.queue.submit(self.selection, NETWORK, auto_import=True)
        await self.queue.tasks[job["id"]]
        self.assertEqual((job["status"], job["state"], job["stage"]), ("error", "error", "import"))
        self.assertIn("whisper_small", job["error"])
        self.assertIn("conflict", job["error"])
        self.assertEqual((existing / "model.bin").read_bytes(), b"different")

    async def test_partial_environment_retries_only_missing_verified_wheels(self):
        wheels = self.root / "upstream"
        wheels.mkdir()
        first = fixture_wheel(wheels, "openlocalasr", __version__, "openlocalasr")
        second = fixture_wheel(wheels, "faster_whisper", "1.2.1", "faster_whisper")
        records = [{"path": p.name, "name": p.name.split("-")[0], "version": "fixture",
                    "url": "https://fixture.invalid/" + p.name, "bytes": p.stat().st_size,
                    "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in (first, second)]
        requests = []
        fail = True
        def opener(url, **kwargs):
            requests.append(url)
            if fail and url.endswith(second.name):
                raise OSError("second wheel failed")
            return io.BytesIO((wheels / url.rsplit("/", 1)[1]).read_bytes())
        with self.assertRaises(OSError):
            download_locked(records, self.root / "attempt-one", self.queue.root, opener, lambda **item: None)
        shutil.rmtree(self.root / "attempt-one")
        fail = False
        download_locked(records, self.root / "attempt-two", self.queue.root, opener, lambda **item: None)
        self.assertEqual(sum(url.endswith(first.name) for url in requests), 1)
        cached = self.queue.root / "wheel-cache" / records[0]["sha256"] / first.name
        self.assertEqual(cached.read_bytes(), first.read_bytes())
        cached.write_bytes(b"damaged")
        with self.assertRaisesRegex(ValueError, "cached dependency changed"):
            download_locked(records, self.root / "attempt-three", self.queue.root, opener, lambda **item: None)

    async def test_tar_models_and_multiple_environments_and_link_rejection(self):
        payload = self.root / "payload"
        model = fixture_model(payload / "models")
        wheels = payload / "wheels"
        wheels.mkdir()
        product = fixture_wheel(wheels, "openlocalasr", __version__, "openlocalasr")
        engine = fixture_wheel(wheels, "faster_whisper", "1.2.1", "faster_whisper")
        downloads = ModelDownloads(self.root / "imported")
        spec = downloads.catalog[model.name]
        models = [{"id": spec.name, "runtime": spec.runtime, "repository": spec.repository, "revision": spec.revision}]
        envs = [{"recipe": {"engine": "whisper", "device": "cpu", "requirements": [], "constraints": []},
                  "target": target_platform(), "wheels": ["wheels/" + product.name, "wheels/" + engine.name]}]
        envs.append({**envs[0], "recipe": {**envs[0]["recipe"], "device": "cuda"}})
        output = self.root / "collection.tar.bz2"
        create_collection(payload, output, models, downloads.catalog, envs)
        store = BundleStore(self.root / "bundles", downloads)
        result = store.import_bundle(output)
        self.assertEqual(result["models"][0]["status"], "imported")
        self.assertEqual(len(result["environments"]), 2)
        self.assertEqual(store.import_bundle(output)["models"][0]["status"], "reused")
        invalid = self.root / "unsafe.tar.bz2"
        with tarfile.open(invalid, "w:bz2") as archive:
            item = tarfile.TarInfo("manifest.json")
            item.type = tarfile.SYMTYPE
            item.linkname = "/outside"
            archive.addfile(item, io.BytesIO())
        with self.assertRaisesRegex(ValueError, "links"):
            store.import_bundle(invalid)

        # Atomic no-clobber fallback: cross-device/hardlink-unavailable errors
        # never copy partially into the public final name.
        alternate = self.root / "atomic.tar.bz2"
        with patch("openlocalasr.storage.offline_bundle.os.link", side_effect=OSError(errno.EXDEV, "fixture")):
            try:
                create_collection(payload, alternate, models, downloads.catalog, envs)
            except ValueError as error:
                # ZFS kernels without RENAME_NOREPLACE must fail safely, rather
                # than exposing a partial public file or overwriting a user file.
                self.assertIn("cannot publish atomically", str(error))
                self.assertFalse(alternate.exists())
        if not alternate.exists():
            create_collection(payload, alternate, models, downloads.catalog, envs)
        self.assertEqual(store.import_bundle(alternate)["models"][0]["status"], "reused")
        original_bytes = alternate.read_bytes()
        with self.assertRaisesRegex(ValueError, "already exists"):
            create_collection(payload, alternate, models, downloads.catalog, envs)
        self.assertEqual(alternate.read_bytes(), original_bytes)

        with tarfile.open(output) as archive:
            content = [(m.name, archive.extractfile(m).read()) for m in archive.getmembers()]
        for attack in ("duplicate", "traversal", "extra", "missing", "hash", "sparse", "truncated", "oversize"):
            invalid = self.root / (attack + ".tar.bz2")
            with tarfile.open(invalid, "w:bz2") as archive:
                entries = content[:-1] if attack == "missing" else content
                if attack == "duplicate":
                    entries = [*entries, entries[-1]]
                if attack == "extra":
                    entries = [*entries, ("extra", b"extra")]
                for index, (name, data) in enumerate(entries):
                    if attack == "traversal" and index == 1:
                        name = "../escaped"
                    if attack == "hash" and index == 1:
                        data = bytes([data[0] ^ 1]) + data[1:]
                    item = tarfile.TarInfo(name)
                    item.size = len(data)
                    if attack == "sparse" and index == 1:
                        item.type = tarfile.GNUTYPE_SPARSE
                    if attack == "oversize" and index == 0:
                        item.size = 16 * 1024**2 + 1
                        data = data.ljust(item.size, b" ")
                    archive.addfile(item, io.BytesIO(data))
            if attack == "truncated":
                invalid.write_bytes(invalid.read_bytes()[:len(invalid.read_bytes()) // 2])
            with self.subTest(attack=attack), self.assertRaises(ValueError):
                store.import_bundle(invalid)
            self.assertFalse((self.root / "escaped").exists())

    async def test_cuda_target_exports_without_visible_devices(self):
        # Real child and offline prefix; tiny module fixtures, not GPU inference.
        model = "qwen3_asr_06b"
        source = self.queue.root / "models" / model
        source.mkdir()
        for name in ("config.json", "tokenizer_config.json", "preprocessor_config.json", "model.safetensors"):
            (source / name).write_bytes(b"fixture")
        product = fixture_wheel(self.root, "openlocalasr", __version__, "openlocalasr")
        self.queue.product_wheel = str(product)
        selection = {"models": [model]}

        def fixture_wheels(destination, recipe, product_wheel, index, torch_index, *args, **kwargs):
            self.assertEqual(torch_index, "https://download.pytorch.org/whl/cu128")
            destination.mkdir(parents=True)
            shutil.copyfile(product, destination / product.name)
            fixture_wheel(destination, "qwen_asr", "0.0.6", "qwen_asr")
            fixture_wheel(destination, "torchaudio", "2.9.1", "torchaudio")
            wheel(destination, "torch", "2.9.1", {"torch/__init__.py": (
                b"import os\nfrom types import SimpleNamespace\n"
                b"assert os.environ['CUDA_VISIBLE_DEVICES'] == ''\n"
                b"__version__ = '2.9.1+fixture'\nversion = SimpleNamespace(cuda='12.8')\n"
                b"cuda = SimpleNamespace(device_count=lambda: 0, is_available=lambda: False)\n")})
            return {"recipe": recipe, "target": target_platform()}

        seed = {"id": "a" * 32, "kind": "download", "plan": make_plan(selection, self.queue.root / "models")}
        with patch("openlocalasr.entrypoints.download_worker.prepare_wheels", fixture_wheels), \
                patch("openlocalasr.entrypoints.download_worker.event"):
            prepare(seed, NETWORK, self.queue.root, product)
        job = self.queue.submit(selection, NETWORK)
        await self.queue.tasks[job["id"]]
        self.assertEqual(job["status"], "ready", job.get("error"))
        runtime, = job["result"]["runtimes"]
        self.assertFalse(runtime["check"]["device_available"])
        self.assertFalse(runtime["check"]["inference_verified"])
        with tarfile.open(Path(job["export_directory"]) / job["result"]["filename"]) as archive:
            env, = json.load(archive.extractfile("manifest.json"))["environments"]
        self.assertEqual((env["model"], env["recipe"]["engine"], env["recipe"]["device"]),
                         (model, "qwen", "cuda"))

    async def test_real_worker_batch_models_and_environment_auto_import(self):
        fixture_model(self.queue.root / "models", "whisper_large_v3")
        wheelhouse = self.root / "wheelhouse"
        wheelhouse.mkdir()
        product = fixture_wheel(wheelhouse, "openlocalasr", __version__, "openlocalasr")
        self.queue.product_wheel = str(product)
        selection = {"models": ["whisper_small", "whisper_large_v3"], "include_environments": True, "device": "cpu"}

        def fixture_wheels(destination, recipe, *args, **kwargs):
            destination.mkdir(parents=True)
            shutil.copyfile(product, destination / product.name)
            fixture_wheel(destination, "faster_whisper", "1.2.1", "faster_whisper")
            return {"recipe": recipe, "target": target_platform()}

        # Seed a validated tiny wheel cache, not genuine inference dependencies.
        seed = {"id": "f" * 32, "kind": "download",
                "plan": make_plan(selection, self.queue.root / "models")}
        with patch("openlocalasr.entrypoints.download_worker.prepare_wheels", fixture_wheels), \
                patch("openlocalasr.entrypoints.download_worker.event"):
            prepare(seed, NETWORK, self.queue.root, product)
        standalone = self.queue.submit(selection, NETWORK)
        await self.queue.tasks[standalone["id"]]
        self.assertEqual(standalone["status"], "ready", standalone["error"])
        local = standalone["result"]["runtimes"]
        self.assertEqual({r["model"] for r in local}, set(selection["models"]))
        self.assertTrue(all(r["status"] == "ready" and not r["reused"] for r in local))
        # The destination must be able to install without any source prefix.
        shutil.rmtree(self.queue.root / "runtimes")
        self.queue.imports = OfflineImports(self.root / "bundles", ModelDownloads(self.root / "installed"))
        archive = Path(standalone["export_directory"]) / standalone["result"]["filename"]
        transferred = await self.queue.imports.install_archive(archive)
        self.assertEqual({r["name"] for r in transferred["runtimes"]}, {r["name"] for r in local})
        job = self.queue.submit(selection, NETWORK, auto_import=True)
        original_import = self.queue.imports.store.import_bundle

        def importing(*args):
            self.assertEqual(job["status"], "running")
            self.assertEqual(job["stage"], "import")
            return original_import(*args)

        with patch.object(self.queue.imports.store, "import_bundle", importing):
            await self.queue.tasks[job["id"]]
        self.assertEqual(job["status"], "ready", job.get("error"))
        self.assertEqual(len(job["import_result"]["models"]), 2)
        self.assertEqual(len(job["import_result"]["environments"]), 2)
        self.assertEqual(job["result"]["schema_version"], 3)
        runtimes = job["import_result"]["runtimes"]
        self.assertEqual({r["model"] for r in runtimes}, set(selection["models"]))
        self.assertEqual(len({r["name"] for r in runtimes}), 2)
        self.assertTrue(all(r["status"] == "ready" and r["check"]["imports"] for r in runtimes))
        self.assertTrue(all(r["reused"] for r in runtimes))
        restarted = Environments(self.queue.imports.environments.root)
        first, second = runtimes
        with self.assertRaisesRegex(ValueError, "another model"):
            restarted.resolve(first["name"], "faster-whisper", ["cpu"], second["model"])
        for runtime in runtimes:
            self.assertEqual(restarted.automatic(runtime["model"], "whisper", "cpu"), runtime["name"])
        module = next((restarted.root / first["name"]).rglob("faster_whisper/__init__.py"))
        module.write_text("raise RuntimeError('damaged')")
        with self.assertRaisesRegex(ValueError, "integrity"):
            await restarted.verify(first["name"])
        await restarted.verify(second["name"])
        with self.assertRaisesRegex(ValueError, "incomplete"):
            restarted.automatic(first["model"], "whisper", "cpu")
        repaired = await self.queue.imports.install_archive(archive)
        self.assertEqual({r["model"] for r in repaired["runtimes"] if not r["reused"]}, {first["model"]})
        self.assertEqual(job["result"]["unique_wheels"], 2)
        self.assertTrue(all(item["installed"] for item in self.queue.imports.store.downloads.entries([])
                            if item["name"] in selection["models"]))
        await self.queue.imports.close()
