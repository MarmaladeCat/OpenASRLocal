"""Offline transfer integrity, conflicts, HTTP admission and real isolated venv mechanics."""

import asyncio
import errno
import io
import json
import os
import stat
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from aiohttp import ClientSession
from aiohttp.test_utils import TestServer

from openlocalasr import __version__
from openlocalasr.api.server import create_app
from openlocalasr.application.devices import visible_gpus
from openlocalasr.application.download_instructions import instructions
from openlocalasr.application.environments import Environments
from openlocalasr.application.offline_imports import OfflineImports
from openlocalasr.application.runtime_prefix import diagnostic, isolated_env, providers
from openlocalasr.application.service import ServiceManager
from openlocalasr.domain.deployments import Deployment
from openlocalasr.domain.model_registry import ASSETS, load_catalog
from openlocalasr.entrypoints.download_worker import prepare_local
from openlocalasr.entrypoints.offline_cli import main
from openlocalasr.storage.model_catalog import ModelDownloads, valid_weights
from openlocalasr.storage.offline_bundle import (
    BundleStore,
    create_bundle,
    create_collection,
    environment_identity,
    target_platform,
    validate_manifest,
    validate_recipe,
    write_bundle,
)

RESULTS = Path(__file__).resolve().parents[1] / "test-results"


def fixture_model(root, name="whisper_small"):
    folder = root / name
    folder.mkdir(parents=True)
    for file in ("config.json", "tokenizer.json", "model.bin"):
        (folder / file).write_bytes(b"fixture, not inference weights")
    return folder


def fixture_wheel(root, name, version, module):
    """Tiny test-only wheel: exercises real pip/venv, never claims an engine is real."""
    info = f"{name}-{version}.dist-info"
    path = root / f"{name}-{version}-py3-none-any.whl"
    with zipfile.ZipFile(path, "w") as wheel:
        wheel.writestr(module + "/__init__.py", "# test-only module\n")
        if module == "openlocalasr":
            wheel.writestr("aiohttp/__init__.py", "web = WSMsgType = None\n")
            wheel.writestr("numpy/__init__.py", "# test-only module\n")
        wheel.writestr(info + "/METADATA", f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n")
        wheel.writestr(info + "/WHEEL", "Wheel-Version: 1.0\nGenerator: offline-fixture\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
        wheel.writestr(info + "/RECORD", "")
    return path


class BundleTests(unittest.TestCase):
    def test_tar_progress_during_member_and_atomic_publication(self):
        payload = self.root / "progress"
        payload.mkdir()
        content = os.urandom(1024 * 1024 + 37)
        (payload / "a.json").write_bytes(b"{}")
        (payload / "z.bin").write_bytes(content)
        output = self.root / "progress.tar.bz2"
        manifest = {"files": {"a.json": {"size": 2}, "z.bin": {"size": len(content)}}}
        events = []
        def progress(name, count):
            self.assertFalse(output.exists(), "progress must not expose a partial final archive")
            events.append((name, count))
        ticks = iter(range(1000))
        with patch("openlocalasr.storage.offline_bundle.time.monotonic", side_effect=lambda: next(ticks)):
            write_bundle(payload, output, manifest, progress)
        large = [count for name, count in events if name == "z.bin"]
        self.assertEqual(large[0], 0)
        self.assertTrue(any(0 < count < len(content) for count in large))
        self.assertEqual(sum(large), len(content))
        self.assertEqual(sum(count for _, count in events), len(content) + 2)
        with tarfile.open(output) as archive:
            self.assertEqual(archive.getnames(), ["manifest.json", "a.json", "z.bin"])
            self.assertEqual(archive.extractfile("z.bin").read(), content)
        interrupted = self.root / "interrupted.tar.bz2"
        def fail(name, count):
            if count:
                raise RuntimeError("fixture interruption")
        with self.assertRaisesRegex(RuntimeError, "fixture interruption"):
            write_bundle(payload, interrupted, manifest, fail)
        self.assertFalse(interrupted.exists())
        self.assertFalse(list(self.root.glob(".bundle-*")))

    def setUp(self):
        RESULTS.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=RESULTS)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.downloads = ModelDownloads(self.root / "installed-models")
        self.catalog = load_catalog(self.root)
        self.store = BundleStore(self.root / "bundles", self.downloads)

    def bundle(self, names=("whisper_small",), environment=False, filename="package.zip"):
        payload = self.root / ("payload-" + filename)
        payload.mkdir()
        models = []
        for name in names:
            fixture_model(payload / "models", name)
            spec = self.catalog[name]
            models.append({"id": name, "runtime": spec.runtime, "repository": spec.repository,
                           "revision": spec.revision})
        env = None
        if environment:
            wheels = payload / "wheels"
            wheels.mkdir()
            fixture_wheel(wheels, "openlocalasr", __version__, "openlocalasr")
            fixture_wheel(wheels, "faster_whisper", "1.2.1", "faster_whisper")
            env = {"recipe": {"engine": "whisper", "device": "cpu", "requirements": [], "constraints": []},
                   "target": target_platform()}
        output = self.root / filename
        manifest = create_bundle(payload, output, models, self.catalog, env)
        return output, manifest

    def rewrite(self, archive, change):
        with zipfile.ZipFile(archive) as source:
            content = {name: source.read(name) for name in source.namelist()}
        change(content)
        with zipfile.ZipFile(archive, "w") as output:
            for name, value in content.items():
                output.writestr(name, value)

    def test_roundtrip_idempotence_conflict_and_discovery(self):
        archive, _ = self.bundle()
        result = self.store.import_bundle(archive)
        self.assertEqual(result["models"], [{"id": "whisper_small", "status": "imported"}])
        self.assertTrue(next(m for m in self.downloads.entries([]) if m["name"] == "whisper_small")["installed"])
        self.assertEqual(self.store.import_bundle(archive)["models"][0]["status"], "reused")
        destination = self.downloads.root / "whisper_small/model.bin"
        destination.write_bytes(b"existing user weights")
        with self.assertRaisesRegex(ValueError, "conflict"):
            self.store.import_bundle(archive)
        self.assertEqual(destination.read_bytes(), b"existing user weights")

    def test_export_to_filesystem_without_hardlinks(self):
        with patch("openlocalasr.storage.offline_bundle.os.link",
                   side_effect=OSError(errno.EOPNOTSUPP, "fixture exFAT")):
            try:
                archive, _ = self.bundle()
            except ValueError as error:
                self.assertIn("cannot publish atomically", str(error))
                self.assertFalse((self.root / "package.zip").exists(), "must not leave a partial final archive")
                return
        self.assertEqual(self.store.import_bundle(archive)["models"][0]["status"], "imported")

    def test_legacy_qwen_zip_reuses_only_the_original_checkpoint(self):
        legacy, current = "qwen3_asr_0_6b", "qwen3_asr_06b"
        payload = self.root / "payload"
        source = payload / "models" / legacy
        source.mkdir(parents=True)
        files = {name: [3, ""] for name in ASSETS[legacy]["files"]}
        for name in files:
            (source / name).write_bytes(b"old")
        archive = self.root / "legacy.zip"
        spec = self.catalog[legacy]
        metadata = {"id": legacy, "runtime": spec.runtime, "repository": spec.repository, "revision": spec.revision}
        with patch.dict(ASSETS[legacy], files=files):
            manifest = create_bundle(payload, archive, [metadata], self.catalog)
            for status in ("imported", "reused"):
                self.assertEqual(self.store.import_bundle(archive)["models"], [{"id": legacy, "status": status}])
            installed = {m["name"]: m for m in self.downloads.entries([]) if m["installed"]}
            self.assertEqual(set(installed), {legacy})
            self.assertFalse(installed[legacy]["downloadable"])
            self.assertFalse(valid_weights(self.downloads.root / legacy, self.catalog[current].runtime))
            self.assertEqual(self.downloads.start(legacy)["state"], "ready")
            self.assertFalse((self.downloads.root / current).exists())
            manifest["models"][0]["id"] = current
            with self.assertRaisesRegex(ValueError, "incompatible"):
                validate_manifest(manifest, self.catalog)

    def test_checksum_traversal_extras_symlinks_and_target_rejected(self):
        def corrupt(content):
            content["models/whisper_small/model.bin"] = b"broken"

        def traversal(content):
            content["../escape"] = b"outside"

        def wrong_target(content):
            manifest = json.loads(content["manifest.json"])
            manifest["environment"]["target"]["arch"] = "wrong"
            content["manifest.json"] = json.dumps(manifest).encode()

        for index, mutation in enumerate((corrupt, traversal, wrong_target)):
            archive, _ = self.bundle(environment=True, filename=f"invalid-{index}.zip")
            self.rewrite(archive, mutation)
            with self.assertRaises(ValueError):
                self.store.import_bundle(archive)
            self.assertFalse((self.downloads.root / "whisper_small").exists())
            self.assertFalse(self.store.describe())
        archive, _ = self.bundle(filename="link.zip")
        with zipfile.ZipFile(archive) as source:
            content = {name: source.read(name) for name in source.namelist()}
        with zipfile.ZipFile(archive, "w") as output:
            for name, value in content.items():
                entry = zipfile.ZipInfo(name)
                entry.external_attr = (stat.S_IFLNK | 0o777) << 16
                output.writestr(entry, value)
        with self.assertRaisesRegex(ValueError, "links"):
            self.store.import_bundle(archive)

    def test_late_publication_failure_rolls_back_only_new_models(self):
        archive, _ = self.bundle(names=("whisper_small", "whisper_large_v3"))
        original = Path.rename

        def rename(source, target):
            if Path(target).name == "whisper_large_v3":
                raise OSError("fixture disk failure")
            return original(source, target)

        with patch.object(Path, "rename", rename), self.assertRaises(OSError):
            self.store.import_bundle(archive)
        self.assertFalse((self.downloads.root / "whisper_small").exists())
        self.assertFalse(list(self.downloads.root.glob(".import-*")))

    def test_different_environments_are_isolated_and_tampering_is_detected(self):
        first, manifest = self.bundle(names=(), environment=True)
        one = self.store.import_bundle(first)["environment"]
        other, _ = self.bundle(names=(), environment=True, filename="other.zip")

        def constraints(content):
            m = json.loads(content["manifest.json"])
            m["environment"]["recipe"]["constraints"] = ["numpy==2.2.6"]
            content["manifest.json"] = json.dumps(m).encode()

        self.rewrite(other, constraints)
        two = self.store.import_bundle(other)["environment"]
        self.assertNotEqual(one["name"], two["name"])
        self.assertEqual(environment_identity(manifest)["fingerprint"], one["fingerprint"])
        self.assertEqual(len(self.store.describe()), 2)
        entry, wheels = self.store.verified_environment(one["name"])
        self.assertEqual(entry["name"], one["name"])
        next(wheels.glob("*.whl")).write_bytes(b"corrupted")
        with self.assertRaisesRegex(ValueError, "checksum"):
            self.store.verified_environment(one["name"])

    def test_commands_recipe_and_local_only_downloader(self):
        commands = instructions(self.catalog["whisper_small"], self.root / "a space's models")
        self.assertEqual({c["tool"] for c in commands["commands"]},
                         {"openlocalasr-downloader", "hf download", "curl", "wget"})
        self.assertIn(self.catalog["whisper_small"].revision, str(commands))
        for malicious in ("--index-url=bad", "package @ https://example.org/a.whl", "../foo", "$(touch bad)"):
            with self.assertRaises(ValueError):
                validate_recipe({"engine": "whisper", "device": "cpu", "requirements": [malicious]})
        models = self.root / "manual"
        fixture_model(models)
        main(["bundle", "--model", "whisper_small", "--models-dir", str(models), "--local-only",
              "--work-dir", str(self.root / "work"), "--output", str(self.root / "cli.zip")])
        self.store.import_bundle(self.root / "cli.zip")
        (models / "whisper_small/model.bin").write_text("version https://git-lfs.github.com/spec/v1\n")
        self.assertFalse(valid_weights(models / "whisper_small", "faster-whisper"))

    def test_checkpoint_downloader_needs_no_hub_or_engine_and_honors_endpoint(self):
        import hashlib

        from openlocalasr.domain.model_registry import CHECKPOINTS, Checkpoint
        manager = ModelDownloads(self.root / "download", hf_endpoint="https://model-mirror.example")
        spec = manager.catalog["qwen3_asr_1_7b"]
        assets = CHECKPOINTS[spec.runtime]
        content = {name: b"{}" for name in assets.files}
        content["model.safetensors"] = b"ASR"
        calls = []

        def opener(url, **kwargs):
            url = url.full_url
            calls.append(url)
            return io.BytesIO(content[url.rsplit("/", 1)[1]])

        manager.opener = opener
        manager.jobs[spec.name] = {}
        with patch.dict(sys.modules, {"huggingface_hub": None}), patch.dict(CHECKPOINTS, {
            spec.runtime: Checkpoint(assets.files, 3, hashlib.sha256(b"ASR").hexdigest())
        }):
            manager._download(spec.name)
        self.assertEqual(manager.jobs[spec.name]["state"], "ready")
        self.assertTrue(all(url.startswith("https://model-mirror.example/") for url in calls))

    def test_import_reserves_downloads_without_blocking_catalog_reads(self):
        archive, _ = self.bundle()
        original = self.store._publish

        def publish(*args):
            # A caller can list models while the importer performs disk work.
            self.assertTrue(self.downloads.lock.acquire(blocking=False))
            self.downloads.lock.release()
            self.assertTrue(self.downloads.entries([]))
            with self.assertRaises(RuntimeError):
                self.downloads.start("whisper_large_v3")
            return original(*args)

        with patch.object(self.store, "_publish", publish):
            self.store.import_bundle(archive)
        self.assertIsNone(self.downloads.active)


class OfflineHttpTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.fixture = BundleTests()
        self.fixture.setUp()
        self.root = self.fixture.root
        self.envs = Environments(self.root / "runtimes")
        self.manager = ServiceManager(self.root / "models", environments=self.envs)
        self.server = TestServer(create_app(self.manager, api_key="fixture-management", environments=self.envs))
        await self.server.start_server()
        self.client = ClientSession(headers={"Authorization": "Bearer fixture-management"})

    async def asyncTearDown(self):
        await self.client.close()
        await self.server.close()
        await self.envs.close()
        await self.manager.close()
        self.fixture.doCleanups()

    async def upload(self, archive):
        with archive.open("rb") as body:
            async with self.client.post(self.server.make_url("/v1/offline/packages"), data=body,
                                        headers={"Content-Type": "application/zip"}) as response:
                self.assertEqual(response.status, 202, await response.text())
                job = await response.json()
        for _ in range(3000):
            async with self.client.get(self.server.make_url("/v1/offline/packages")) as response:
                state = await response.json()
            current = next(item for item in state["jobs"] if item["id"] == job["id"])
            if current["status"] in {"ready", "error"}:
                return current
            await asyncio.sleep(.01)
        self.fail("import job did not finish")

    async def test_http_import_refresh_commands_and_real_offline_venv(self):
        archive, _ = self.fixture.bundle(environment=True)
        async with ClientSession() as anonymous:
            async with anonymous.post(self.server.make_url("/v1/offline/packages"), data=b"bad") as response:
                self.assertEqual(response.status, 401)
        job = await self.upload(archive)
        self.assertEqual(job["status"], "ready", job)
        name = job["result"]["environment"]["name"]
        self.assertEqual(job["result"]["runtimes"][0]["name"], name)
        self.assertFalse(job["result"]["runtimes"][0]["reused"])
        self.assertEqual(self.envs.automatic("whisper_small", "whisper", "cpu"), name)
        async with self.client.post(self.server.make_url("/v1/models/refresh")) as response:
            models = await response.json()
            self.assertEqual(response.status, 200)
            self.assertTrue(next(m for m in models["models"] if m["name"] == "whisper_small")["installed"])
        async with self.client.get(self.server.make_url("/v1/models/whisper_small/download-commands")) as response:
            self.assertEqual(response.status, 200)
            self.assertTrue((await response.json())["commands"])
        async with self.client.post(self.server.make_url(f"/v1/offline/environments/{name}/install")) as response:
            self.assertEqual(response.status, 202, await response.text())
        await self.envs.tasks[name]
        self.assertEqual(self.envs.jobs[name]["status"], "ready", self.envs.jobs[name])
        installed = self.envs.describe()["runtimes"][0]
        self.assertTrue(installed["check"]["imports"])
        self.assertFalse(installed["check"]["inference_verified"])
        self.assertEqual(installed["fingerprint"], job["result"]["environment"]["fingerprint"])
        with self.assertRaises(ValueError):
            self.envs.resolve(name, "qwen-asr", ["cpu"])
        # Re-import and reinstall reuse the environment, including after a store reload.
        self.assertEqual((await self.upload(archive))["result"]["models"][0]["status"], "reused")
        store = BundleStore(self.envs.root.parent / "offline-bundles", self.manager.downloads)
        repeated = await self.envs.wait_ready(await self.envs.start_bundle(store, name))
        self.assertTrue(repeated["reused"])

    async def test_legacy_receipt_rebuild_and_cpu_cuda_policy(self):
        wheels, _ = self.fixture.bundle(names=(), environment=True)
        store = self.fixture.store
        env = store.import_bundle(wheels)["environment"]
        model = "whisper_small"
        receipt = {"status": "ready", "auto_import": True,
                   "import_result": {"models": [{"id": model}], "environments": [env]}}
        self.envs.remember_imports(store, [receipt])
        await self.envs.migrate(model, "cpu")
        name = self.envs.automatic(model, "whisper", "cpu")
        self.assertNotEqual(name, env["name"])
        spec = self.manager.downloads.catalog[model]
        for config in [Deployment("direct", model), Deployment.parse({"name": "http", "model": model})]:
            self.assertIn(name, self.manager.inference_python(config, spec))
        with self.assertRaisesRegex(ValueError, "CPU environment only"):
            self.envs.automatic(model, "whisper", "cuda")
        self.envs._pointer(model, "cpu").unlink()
        with self.assertRaisesRegex(ValueError, "missing cpu binding"):
            self.envs.automatic(model, "whisper", "cpu")
        prefix = self.envs.root / name
        (prefix / "runtime.json").write_text("not a receipt")
        self.envs._pointer(model, "cpu").write_text(json.dumps({"name": name}))
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.manager.inference_python(Deployment("direct", model), spec)
        self.envs.legacy[(model, "cpu")]["another"] = store
        with self.assertRaisesRegex(ValueError, "multiple legacy"):
            await self.envs.migrate(model, "cpu")

    async def test_v2_ambiguous_recipes_never_publish_or_replace_bindings(self):
        names = ("whisper_small", "whisper_large_v3")
        _, manifest = self.fixture.bundle(names, environment=True)
        payload = self.root / "payload-package.zip"
        first = {**manifest["environment"], "wheels": sorted(k for k in manifest["files"] if k.startswith("wheels/"))}
        unique = self.root / "unique.zip"
        create_collection(payload, unique, manifest["models"], self.fixture.catalog, [first])
        other = fixture_wheel(payload / "wheels", "faster_whisper", "1.2.2", "faster_whisper")
        second = {**first, "wheels": [p if "openlocalasr-" in p else "wheels/" + other.name
                                      for p in first["wheels"]]}
        imports = OfflineImports(self.fixture.store.root, self.manager.downloads, self.envs)
        for index, recipes in enumerate(([first, second], [second, first])):
            archive = self.root / ("forward.zip" if not index else "reverse.tar.bz2")
            create_collection(payload, archive, manifest["models"], self.fixture.catalog, recipes)
            before = imports.store.describe()
            with patch.object(self.envs, "start_bundle") as install:
                with self.assertRaisesRegex(ValueError, "ambiguous legacy.*whisper_small.*whisper/cpu"):
                    await imports.install_archive(archive)
                install.assert_not_called()
            self.assertEqual(imports.store.describe(), before)
            if not index:
                self.assertFalse(self.envs.root.exists())
                self.assertFalse(any(self.manager.root.iterdir()))
                result = await imports.install_archive(unique)
                bindings = {row["model"]: row["name"] for row in result["runtimes"]}
                self.assertEqual(set(bindings), set(names))
                self.assertEqual(len(set(bindings.values())), 2)
            for name in names:
                self.assertEqual(self.envs.automatic(name, "whisper", "cpu"), bindings[name])
        self.assertEqual(len(self.envs.jobs), 2)

    async def test_weights_only_never_selects_unrelated_interpreter(self):
        archive, _ = self.fixture.bundle()
        job = await self.upload(archive)
        self.assertEqual(job["result"]["runtimes"], [])
        with patch.dict(os.environ, {"OPENLOCALASR_INFERENCE_PYTHON": ""}), \
                patch("openlocalasr.application.service.PathFinder") as finder, \
                patch.object(self.manager, "_spawn") as spawn:
            finder.find_spec.return_value = None
            await self.manager.deploy(Deployment("only-weights", "whisper_small", offline=True))
            item = self.manager.deployments["only-weights"]
            await item.task
            self.assertEqual(item.state, "error")
            self.assertIn("complete package", item.error)
            spawn.assert_not_called()

    async def test_worker_diagnostic_retains_missing_module_and_redacts_secrets(self):
        archive, _ = self.fixture.bundle()
        await self.upload(archive)
        original = asyncio.create_subprocess_exec

        async def failing_child(*args, **kwargs):
            return await original(sys.executable, "-I", "-c", (
                "import json,sys; data=json.loads(sys.stdin.readline()); "
                "print(data['token'], 'https://private.invalid/secret', file=sys.stderr); "
                "print(\"ModuleNotFoundError: No module named 'torch'\", file=sys.stderr); sys.exit(7)"
            ), **kwargs)

        with patch("asyncio.create_subprocess_exec", side_effect=failing_child):
            await self.manager.deploy(Deployment("missing", "whisper_small", offline=True, python=sys.executable))
            item = self.manager.deployments["missing"]
            await item.task
        self.assertEqual(item.state, "error")
        self.assertIn("No module named 'torch'", item.error)
        self.assertNotIn("private.invalid", item.error)
        self.assertNotIn(item.replicas[0].token, item.error)

    async def test_cancel_and_failed_import_are_retryable_without_host_packages(self):
        archive, _ = self.fixture.bundle(environment=True)
        imports = OfflineImports(self.fixture.store.root, self.manager.downloads, self.envs)
        entered = asyncio.Event()

        async def block(directory, job):
            directory.mkdir()
            entered.set()
            await asyncio.Event().wait()

        with patch.object(self.envs, "_create_prefix", block):
            pending = asyncio.create_task(imports.install_archive(archive))
            await asyncio.wait_for(entered.wait(), 10)
            pending.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await pending
        name = next(iter(self.envs.jobs))
        self.assertFalse((self.envs.root / name).exists())
        self.assertFalse(self.envs.describe()["runtimes"])
        with patch.object(self.envs, "probe", side_effect=RuntimeError("token=never-echo-me")):
            with self.assertRaisesRegex(ValueError, "redacted") as error:
                await imports.install_archive(archive)
            self.assertNotIn("never-echo-me", str(error.exception))
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.envs.automatic("whisper_small", "whisper", "cpu")
        result = await imports.install_archive(archive)
        self.assertEqual(result["runtimes"][0]["status"], "ready")
        with patch.dict(os.environ, {"PYTHONPATH": str(self.root / "payload-package.zip")}):
            with self.assertRaisesRegex(RuntimeError, "sherpa_onnx"):
                await self.envs.probe(self.envs.resolve(name, "faster-whisper", ["cpu"], "whisper_small"),
                                      "sherpa", "cpu")

    async def test_foreign_target_and_v3_owner_validation(self):
        _, manifest = self.fixture.bundle(environment=True)
        env = {**manifest.pop("environment"), "model": "whisper_small",
               "wheels": [k for k in manifest["files"] if k.startswith("wheels/")]}
        manifest.update(schema_version=3, environments=[env])
        validate_manifest(manifest, self.fixture.catalog)
        for invalid in [[], [env, env], [{**env, "model": "whisper_large_v3"}],
                        [{**env, "recipe": {"engine": "sherpa", "device": "cpu"}}]]:
            with self.assertRaises(ValueError):
                validate_manifest({**manifest, "environments": invalid}, self.fixture.catalog)
        foreign = {**env, "target": {**env["target"], "arch": "other"}}
        self.assertEqual(await prepare_local(self.root, [foreign], {}, self.root),
                         [{"model": "whisper_small", "status": "target_install_required"}])
        linux = {**env["target"], "os": "linux", "libc": ["glibc", "2.36"]}
        with patch("openlocalasr.storage.offline_bundle.sys") as system, \
                patch("openlocalasr.storage.offline_bundle.target_platform",
                      return_value={**linux, "libc": ["glibc", "2.31"]}):
            system.platform, system.version_info = "linux", (3, 12)
            self.assertEqual(await prepare_local(self.root, [{**env, "target": linux}], {}, self.root),
                             [{"model": "whisper_small", "status": "target_install_required"}])
        self.assertFalse(self.envs.root.exists())
        wheels = self.root / "payload-package.zip" / "wheels"
        with patch.object(Environments, "probe", side_effect=RuntimeError("fixture check failed")):
            with self.assertRaisesRegex(ValueError, "fixture check failed"):
                await prepare_local(self.root, [env], {p.name: p for p in wheels.iterdir()}, self.root,
                                    in_worker=False)
        self.assertFalse(self.envs.describe()["runtimes"])

    async def test_offline_provider_order_fallback_and_gpu_mask(self):
        with patch("shutil.which", side_effect=lambda tool: tool):
            self.assertEqual([key for key, _ in providers(self.root)], ["uv", "conda", "venv"])
        self.envs.root.mkdir()
        directory = self.envs.root / "prefix"
        attempts = []

        async def run(command, job, *, extra_env=None):
            attempts.append(command[0])
            if command[0] == "uv":
                directory.mkdir()
                raise RuntimeError("unavailable offline")
            if command[0] == "conda":
                self.assertFalse(directory.exists())
                self.assertIn("--offline", command)
                self.assertEqual(Path(extra_env["HOME"]).parent, self.envs.root)

        with patch("shutil.which", side_effect=lambda tool: tool), patch.object(self.envs, "_run", run):
            self.assertEqual(await self.envs._create_prefix(directory, {"log": ""}), "conda")
        self.assertEqual(attempts[:2], ["uv", "conda"])
        self.assertNotIn("PYTHONPATH", isolated_env({"PYTHONPATH": "foreign"}))
        self.assertNotIn("private", diagnostic("https://private/path?token=private"))
        rows = [{"index": str(i), "uuid": f"GPU-{i}"} for i in range(4)]
        self.assertEqual(visible_gpus(rows, "3,1"), [{"index": "0", "uuid": "GPU-3"},
                                                     {"index": "1", "uuid": "GPU-1"}])
        self.assertEqual(visible_gpus(rows, "-1"), [])

    async def test_old_conda_registration_and_cache_are_private_even_on_fallback(self):
        self.envs.root.mkdir()
        directory = self.envs.root / "prefix"
        home = self.root / "caller"
        home.mkdir()
        evidence = self.root / "child.json"
        # Simulate an old conda that ignores CONDA_REGISTER_ENVS and writes before failing.
        fixture = """
import json, os, sys
from pathlib import Path
registry = Path.home() / '.conda' / 'environments.txt'
registry.parent.mkdir()
registry.write_text(sys.argv[2])
cache = Path(os.environ['CONDA_PKGS_DIRS'])
(cache / 'fixture').write_text('cache')
Path(sys.argv[1]).write_text(json.dumps([str(registry), str(cache), os.environ['CONDA_ENVS_PATH'],
    os.environ['USERPROFILE'], os.environ['CONDARC']]))
sys.exit(1)
"""
        commands = [("conda", [sys.executable, "-I", "-c", fixture, str(evidence), str(directory)]),
                    ("venv", [sys.executable, "-I", "-m", "venv", "--without-pip", str(directory)])]
        with patch.dict(os.environ, dict.fromkeys(("HOME", "USERPROFILE", "CONDA_PKGS_DIRS",
                                                   "CONDA_ENVS_PATH", "CONDARC"), str(home))), \
                patch("openlocalasr.application.environments.providers", return_value=commands):
            self.assertEqual(await self.envs._create_prefix(directory, {"log": ""}), "venv")
        registry, cache, envs, profile, config = map(Path, json.loads(evidence.read_text()))
        self.assertTrue(all(p.is_relative_to(self.envs.root) for p in (registry, cache, envs, profile, config)))
        self.assertFalse(profile.exists())
        self.assertTrue((cache / "fixture").is_file())
        self.assertFalse(any(home.iterdir()))

    async def test_damaged_upload_reports_failure_without_install(self):
        path = self.root / "bad.zip"
        path.write_bytes(b"not a zip")
        job = await self.upload(path)
        self.assertEqual(job["status"], "error")
        self.assertEqual(self.envs.describe()["runtimes"], [])

    async def test_backend_path_admission_snapshot_and_reuse(self):
        archive, _ = self.fixture.bundle()
        endpoint = self.server.make_url("/v1/offline/packages/path")
        async with ClientSession() as anonymous:
            async with anonymous.post(endpoint, json={"path": str(archive)}) as response:
                self.assertEqual(response.status, 401)
        for value in ("relative.zip", str(self.root / "missing.zip"), str(self.root), "", None):
            async with self.client.post(endpoint, json={"path": value}) as response:
                self.assertEqual(response.status, 400, await response.text())
        for expected in ("imported", "reused"):
            async with self.client.post(endpoint, json={"path": str(archive)}) as response:
                self.assertEqual(response.status, 202, await response.text())
                job = await response.json()
            for _ in range(200):
                async with self.client.get(self.server.make_url("/v1/offline/packages")) as response:
                    current = next(item for item in (await response.json())["jobs"] if item["id"] == job["id"])
                if current["status"] in {"ready", "error"}:
                    break
                await asyncio.sleep(.01)
            self.assertEqual(current["status"], "ready", current)
            self.assertEqual(current["result"]["models"][0]["status"], expected)
            self.assertTrue(archive.is_file())
            self.assertEqual(list((self.root / "offline-bundles").glob(".path-import-*")), [])

    @unittest.skipUnless(os.name == "posix", "POSIX descriptor and permission semantics")
    async def test_backend_path_rejects_links_special_files_and_unreadable_source(self):
        archive, _ = self.fixture.bundle()
        imports = OfflineImports(self.root / "path-bundles", self.fixture.downloads)
        link = self.root / "link.zip"
        link.symlink_to(archive)
        directory = self.root / "directory.zip"
        directory.mkdir()
        fifo = self.root / "pipe.zip"
        os.mkfifo(fifo)
        parent = self.root / "linked-parent"
        parent.symlink_to(self.root, target_is_directory=True)
        for path in (link, directory, fifo, parent / archive.name):
            with self.assertRaises(ValueError):
                await imports.import_path(str(path))
        archive.chmod(0)
        try:
            if os.geteuid() != 0:
                with self.assertRaisesRegex(ValueError, "cannot read"):
                    await imports.import_path(str(archive))
            else:
                # Root bypasses mode bits: verify the actual permission failure
                # branch here; unprivileged process acceptance runs separately.
                with patch("os.open", side_effect=PermissionError):
                    with self.assertRaisesRegex(ValueError, "cannot read"):
                        await imports.import_path(str(archive))
        finally:
            archive.chmod(0o600)
        self.assertFalse(imports.uploading)
        self.assertFalse(imports.tasks)

    def assert_no_path_publication(self, imports):
        self.assertFalse(imports.uploading)
        self.assertFalse(imports.tasks)
        self.assertEqual(list(imports.store.root.glob(".path-import-*")), [])
        self.assertFalse((self.fixture.downloads.root / "whisper_small").exists())

    async def test_backend_path_changed_while_copying_never_publishes(self):
        archive, _ = self.fixture.bundle()
        imports = OfflineImports(self.root / "path-bundles", self.fixture.downloads)
        read = os.read
        changed = False

        def change_during_copy(fd, count):
            nonlocal changed
            chunk = read(fd, count)
            if chunk and not changed:
                if os.name == "nt":
                    # The Windows handle denies writes but permits timestamp changes.
                    with self.assertRaises(PermissionError), archive.open("ab") as stream:
                        stream.write(b"changed")
                    info = os.fstat(fd)
                    os.utime(archive, ns=(info.st_atime_ns, info.st_mtime_ns + 10_000_000_000))
                else:
                    with archive.open("ab") as stream:
                        stream.write(b"changed")
                changed = True
            return chunk

        with patch("os.read", side_effect=change_during_copy):
            with self.assertRaisesRegex(ValueError, "changed while copying"):
                await imports.import_path(str(archive))
        self.assertTrue(changed)
        self.assertFalse(imports.jobs)
        self.assert_no_path_publication(imports)

    async def test_backend_path_read_failure_never_publishes(self):
        archive, _ = self.fixture.bundle()
        imports = OfflineImports(self.root / "path-bundles", self.fixture.downloads)
        read = os.read

        def fail_after_first_byte(fd, count):
            if os.lseek(fd, 0, os.SEEK_CUR):
                raise PermissionError("private contents")
            return read(fd, 1)

        with patch("os.read", side_effect=fail_after_first_byte) as reader:
            with self.assertRaises(ValueError) as error:
                await imports.import_path(str(archive))
        self.assertEqual(reader.call_count, 2)
        self.assertEqual(str(error.exception), "The service process cannot read this package path.")
        self.assertFalse(imports.jobs)
        self.assert_no_path_publication(imports)

    async def test_backend_path_corruption_never_publishes(self):
        archive = self.root / "bad.zip"
        imports = OfflineImports(self.root / "path-bundles", self.fixture.downloads)
        archive.write_bytes(b"private contents must never appear in a response")
        job = await imports.import_path(str(archive))
        await imports.close()
        self.assertEqual(job["status"], "error")
        self.assertEqual(job["error"], "invalid or damaged offline bundle")
        self.assertNotIn("private contents", job["error"])
        self.assert_no_path_publication(imports)

    async def test_builtin_download_export_and_server_local_import(self):
        fixture_model(self.root / "downloads" / "models")
        prefix = "/admin/downloads/api"
        async with ClientSession() as anonymous:
            for path in ("/catalog", "/settings", "/jobs", "/jobs/missing/export"):
                async with anonymous.get(self.server.make_url(prefix + path)) as response:
                    self.assertEqual(response.status, 401)
        async with self.client.get(self.server.make_url(prefix + "/catalog")) as response:
            catalog = await response.json()
            self.assertTrue(catalog["embedded"])
            self.assertNotIn("qwen3_asr_0_6b", {m["id"] for m in catalog["models"]})
        async with self.client.post(self.server.make_url(prefix + "/plan"),
                                    json={"models": ["qwen3_asr_06b"]}) as response:
            recipe = (await response.json())["environments"][0]["recipe"]
            self.assertEqual((recipe["engine"], recipe["device"]), ("qwen", "cuda"))
        async with self.client.post(self.server.make_url(prefix + "/quit"), json={}) as response:
            self.assertEqual(response.status, 404)  # Embedded UI cannot stop recognition.
        async with self.client.get(self.server.make_url(prefix + "/settings")) as response:
            settings = await response.json()
        settings["target"] = "linux-amd64" if sys.platform != "win32" else "windows-amd64"
        async with self.client.post(self.server.make_url(prefix + "/settings"), json=settings) as response:
            self.assertEqual(response.status, 200)

        async def wait_job(path, identifier):
            for _ in range(1000):
                async with self.client.get(self.server.make_url(path)) as response:
                    current = next(j for j in (await response.json())["jobs"] if j["id"] == identifier)
                if current["status"] in {"ready", "error", "cancelled"}:
                    self.assertEqual(current["status"], "ready", current)
                    return current
                await asyncio.sleep(.02)
            self.fail("background work did not complete")

        selection = {"models": ["whisper_small"], "include_environments": False}
        async with self.client.post(self.server.make_url(prefix + "/jobs"), json={
            "selection": selection
        }) as response:
            self.assertEqual(response.status, 202, await response.text())
            download = await response.json()
        completed = await wait_job(prefix + "/jobs", download["id"])
        self.assertEqual(completed["plan"]["models"][0]["device"], "cuda")
        self.assertTrue(completed["plan"]["prepared"])
        self.assertEqual(completed["verification"]["models:whisper_small"]["state"], "ready")
        path = prefix + "/jobs/" + download["id"]
        for expected in ("imported", "reused"):
            async with self.client.post(self.server.make_url(path + "/import"), json={}) as response:
                self.assertEqual(response.status, 202, await response.text())
                imported = await response.json()
            result = await wait_job("/v1/offline/packages", imported["id"])
            self.assertEqual(result["result"]["models"][0]["status"], expected)
        archive = Path(completed["export_directory"]) / (download["id"] + ".tar.bz2")
        self.assertTrue(archive.is_file())
        self.assertEqual(completed["export_path"], str(archive))
        async with self.client.get(self.server.make_url(path + "/export")) as response:
            self.assertEqual(response.status, 200)

    async def test_service_network_defaults_snapshots_and_host_target(self):
        from openlocalasr.api.downloader import DownloadQueue
        prefix = "/admin/downloads/api"
        fixture_model(self.root / "downloads" / "models")
        async with self.client.get(self.server.make_url(prefix + "/settings")) as response:
            settings = await response.json()
        self.assertIsNotNone(settings["target"])
        original_target = settings["target"]
        settings.update(mirror="custom", hf_source="custom")
        settings["network"].update(index_url="https://packages.example/simple",
                                   hf_endpoint="https://models.example",
                                   connection="proxy", proxy="http://fixture:private-test@127.0.0.1:9")
        async with self.client.post(self.server.make_url(prefix + "/settings"), json=settings) as response:
            self.assertEqual(response.status, 200, await response.text())
        persisted = (self.root / "downloads/settings.json").read_text()
        self.assertNotIn("private-test", persisted)
        self.assertNotIn("fixture:", persisted)
        async with self.client.post(self.server.make_url(prefix + "/jobs"), json={
            "selection": {"models": ["whisper_small"], "include_environments": False},
            "auto_import": True,
        }) as response:
            self.assertEqual(response.status, 202, await response.text())
            job = await response.json()
        # Defaults change after submission; the real worker must still complete
        # the cached fixture and retain its original immutable source snapshot.
        settings["network"].update(index_url="https://new-packages.example/simple",
                                   hf_endpoint="https://new-models.example", connection="direct", proxy="")
        async with self.client.post(self.server.make_url(prefix + "/settings"), json=settings) as response:
            self.assertEqual(response.status, 200)
        for _ in range(1000):
            async with self.client.get(self.server.make_url(prefix + "/jobs")) as response:
                current = next(item for item in (await response.json())["jobs"] if item["id"] == job["id"])
            if current["status"] in {"ready", "error"}:
                break
            await asyncio.sleep(.02)
        self.assertEqual(current["status"], "ready", current)
        self.assertEqual(current["network"]["hf_endpoint"], "https://models.example")
        self.assertEqual(current["network"]["index_url"], "https://packages.example/simple")
        self.assertEqual(current["network"]["connection"], "proxy")
        self.assertEqual(current["network"]["proxy"], "")
        self.assertEqual(current["plan"]["target"], original_target)
        self.assertEqual(current["import_result"]["models"][0]["status"], "imported")
        self.assertNotIn("private-test", json.dumps(current))
        self.assertNotIn("private-test", (self.root / "downloads/jobs" / (job["id"] + ".json")).read_text())
        restored = DownloadQueue(self.root / "downloads")
        self.assertEqual(restored.settings["network"]["hf_endpoint"], "https://new-models.example")
        await restored.close()
        foreign = "windows-amd64" if sys.platform != "win32" else "linux-amd64"
        for path, body in (
            ("/settings", {**settings, "target": foreign}),
            ("/plan", {"models": ["whisper_small"], "target": foreign}),
            ("/jobs", {"selection": {"models": ["whisper_small"], "target": foreign},
                       "network": settings["network"]}),
            ("/preparations", {"selection": {"models": ["whisper_small"], "target": foreign}}),
        ):
            async with self.client.post(self.server.make_url(prefix + path), json=body) as response:
                self.assertEqual(response.status, 400, await response.text())
                self.assertIn("service host", await response.text())
