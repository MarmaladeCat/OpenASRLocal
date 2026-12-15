"""Approved inventory integrity and complete offline environment contracts."""

import copy
import hashlib
import io
import json
import shutil
import tempfile
import threading
import unittest
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.request import ProxyHandler, build_opener

from test_offline_bundles import fixture_model, fixture_wheel

from openlocalasr import __version__
from openlocalasr.application.download_plan import HIDDEN_DOWNLOAD_MODELS, catalog_rows, make_plan
from openlocalasr.application.environments import install_commands
from openlocalasr.domain.benchmark_results import reference_results
from openlocalasr.domain.model_registry import BUILTINS, NATIVE_STREAMS
from openlocalasr.entrypoints.download_worker import prepare
from openlocalasr.entrypoints.environment_wheels import wheel
from openlocalasr.entrypoints.offline_cli import prepare_wheels
from openlocalasr.storage.model_inventory import file_record, summarize, transfer_files
from openlocalasr.storage.offline_bundle import digest_file, target_platform

RESULTS = Path(__file__).resolve().parents[1] / "test-results"
NETWORK = {"hf_endpoint": "https://huggingface.co", "index_url": "https://pypi.org/simple",
           "torch_index": "", "proxy": ""}


class InventoryTests(unittest.TestCase):
    def setUp(self):
        RESULTS.mkdir(exist_ok=True)
        self.temporary = tempfile.TemporaryDirectory(dir=RESULTS)
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def test_portable_wheel_staging_fits_a_long_windows_cache_path(self):
        base = self.root.resolve()
        destination = base / ("x" * (228 - len(str(base)) - 1))
        destination.mkdir()
        artifact = wheel(destination, "crcmod", "1.7", {"crcmod/__init__.py": b""})
        self.assertLess(len(str(artifact)), 260)
        with zipfile.ZipFile(artifact) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(archive.read("crcmod/__init__.py"), b"")
            self.assertIn("crcmod-1.7.dist-info/RECORD", archive.namelist())
        self.assertFalse(list(destination.glob(".wheel-*")))

    def test_catalog_exact_sizes_adapter_scores_and_classification(self):
        reference = reference_results()
        rows = {r["id"]: r for r in catalog_rows(self.root)}
        for spec in BUILTINS:
            if spec.name in HIDDEN_DOWNLOAD_MODELS:
                self.assertNotIn(spec.name, rows)
                continue
            with self.subTest(model=spec.name):
                row = rows[spec.name]
                inventory = row["inventory"]
                self.assertGreater(inventory["download_bytes"], 0)
                self.assertEqual(inventory["download_bytes"], sum(f["bytes"] for f in inventory["files"]))
                if spec.task == "asr":
                    self.assertEqual(row["category"] == "realtime", spec.runtime in NATIVE_STREAMS)
                expected = next((r for r in reference["asr"] if r[0] == spec.name), None)
                self.assertEqual(row["benchmark"], dict(zip(reference["columns"], expected)) if expected else None)
                self.assertTrue(row["languages"]["codes"])
        self.assertNotIn("qwen3_asr_0_6b", {r[0] for r in reference["asr"]})
        self.assertEqual([r["id"] for r in rows.values() if r["title"].startswith("Qwen3-ASR 0.6B")],
                         ["qwen3_asr_06b"])

    def test_qwen_download_targets_and_explicit_legacy_identity(self):
        current, legacy = "qwen3_asr_06b", "qwen3_asr_0_6b"
        for name, engine, repo, size in (
            (current, "qwen", "Qwen/Qwen3-ASR-0.6B", 1876091704),
            (legacy, "transformers", "Qwen/Qwen3-ASR-0.6B-hf", 1564928088),
        ):
            plan = make_plan({"models": [name, name], "target": "windows-amd64"}, self.root)
            model, = plan["models"]
            env, = plan["environments"]
            self.assertEqual((model["id"], model["repository"], model["known_weight_bytes"]), (name, repo, size))
            self.assertEqual((env["models"], env["recipe"]["engine"], env["recipe"]["device"]),
                             ([name], engine, "cuda"))
        with self.assertRaisesRegex(ValueError, "only one model format"):
            make_plan({"models": [current, legacy]}, self.root)
        for body, source in (({"device": "cpu"}, ""), ({}, "https://download.pytorch.org/whl/cpu")):
            plan = make_plan({"models": [current], **body}, self.root, source)
            self.assertEqual(plan["environments"][0]["recipe"]["device"], "cpu")
        mixed = make_plan({"models": [current, "zipformer_zh_en", "aishell2_u2pp_conformer_libtorch"]}, self.root)
        self.assertEqual({m["id"]: m["device"] for m in mixed["models"]},
                         {current: "cuda", "zipformer_zh_en": "cpu", "aishell2_u2pp_conformer_libtorch": "cpu"})

    def test_archive_atomic_publication_recovers_before_worker_checkpoint(self):
        from test_model_catalog import NAME, TREE_URL, Response, archive_bytes, manifest

        from openlocalasr.storage.model_catalog import ModelDownloads
        from openlocalasr.storage.model_inventory import wenet_inventory
        archive = archive_bytes({"model/units.txt": b"a 1", "model/final.zip": b"fixture"})
        def opener(url, **kwargs):
            return (manifest(NAME, archive) if getattr(url, "full_url", url) == TREE_URL else Response(archive))
        downloads = ModelDownloads(self.root / "models", opener)
        spec = downloads.catalog[NAME]
        approved = wenet_inventory(spec, opener)
        downloads.inventories[NAME] = approved
        downloads.jobs[NAME] = {}
        downloads._download(NAME)
        self.assertEqual(downloads.jobs[NAME]["state"], "ready")
        plan = make_plan({"models": [NAME], "include_environments": False}, self.root / "models")
        plan["prepared"] = True
        plan["models"][0]["inventory"] = approved
        job = {"id": "b" * 32, "plan": plan, "export_directory": str(self.root / "exports")}
        (self.root / "exports").mkdir()
        with patch("openlocalasr.entrypoints.download_worker.event"), patch(
            "openlocalasr.storage.model_catalog.ModelDownloads._open", side_effect=AssertionError("unexpected network")
        ):
            prepare(copy.deepcopy(job), NETWORK, self.root, None)
            self.assertTrue((self.root / "exports" / (job["id"] + ".tar.bz2")).is_file())
            (self.root / "models" / NAME / "final.zip").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "archive model failed"):
                prepare(copy.deepcopy(job), NETWORK, self.root, None)

    def test_unknown_archive_size_prepares_transfers_and_exports_without_inventing_total(self):
        from types import SimpleNamespace

        from test_model_catalog import NAME, TREE_URL, Response, archive_bytes, manifest

        archive = archive_bytes({"model/units.txt": b"a 1", "model/final.zip": b"fixture"})
        def opener(url, **kwargs):
            if getattr(url, "full_url", url) == TREE_URL:
                return manifest(NAME, archive, Size=None)
            response = Response(archive)
            response.headers.clear()
            return response
        plan = make_plan({"models": [NAME], "include_environments": False}, self.root / "models")
        job = {"id": "e" * 32, "kind": "preparation", "plan": plan,
               "export_directory": str(self.root / "exports")}
        (self.root / "exports").mkdir()
        with patch("openlocalasr.entrypoints.download_worker.event"), patch(
            "openlocalasr.entrypoints.download_worker.build_opener", return_value=SimpleNamespace(open=opener)
        ):
            prepared = prepare(job, NETWORK, self.root, None)
            self.assertTrue(prepared["prepared"])
            self.assertIsNone(prepared["model_download_bytes"])
            self.assertIsNone(prepared["download_bytes"])
            job.pop("kind")
            prepare(job, NETWORK, self.root, None)
        self.assertTrue((self.root / "exports" / (job["id"] + ".tar.bz2")).is_file())
        receipt = json.loads((self.root / "models" / NAME / "openlocalasr-model.json").read_text())
        self.assertEqual(receipt["size"], len(archive))
        self.assertEqual(receipt["sha256"], hashlib.sha256(archive).hexdigest())

    def test_qwen_17b_has_one_download_choice_and_owns_transformers_environment(self):
        rows = [r for r in catalog_rows(self.root) if r["family"] == "qwen3_asr_17b"]
        self.assertEqual([r["id"] for r in rows], ["qwen3_asr_1_7b"])
        plan = make_plan({"models": ["fun_asr_nano", rows[0]["id"], "voxtral_realtime"],
                          "target": "linux-amd64", "device": "cuda"}, self.root)
        self.assertEqual(len(plan["environments"]), 3)
        self.assertEqual([e["models"] for e in plan["environments"]
                          if e["recipe"]["engine"] == "transformers"],
                         [["qwen3_asr_1_7b"], ["voxtral_realtime"]])
        # Existing explicit IDs/imports remain valid.
        self.assertEqual(make_plan({"models": ["qwen3_asr_17b"]}, self.root)["models"][0]["id"],
                         "qwen3_asr_17b")

    def test_unsupported_native_platform_and_supplement_install_guidance(self):
        with patch("openlocalasr.application.download_plan.target_platform",
                   return_value={**target_platform(), "os": "win32", "arch": "aarch64"}):
            with self.assertRaisesRegex(ValueError, "unavailable"):
                make_plan({"models": ["wenetspeech_u2pp_conformer_libtorch"]}, self.root)
        with patch("openlocalasr.application.download_plan.target_platform",
                   return_value={**target_platform(), "os": "linux", "arch": "aarch64"}):
            self.assertEqual(len(make_plan({"models": ["wenetspeech_u2pp_conformer_libtorch"]},
                                           self.root)["environments"]), 1)
        for engine in ("firered", "wenet-python"):
            with self.assertRaisesRegex(ValueError, "Downloads"):
                install_commands("python", self.root / "env", engine, "cpu", offline=False)

    def test_transfer_uses_approved_size_hash_and_git_blob_hash(self):
        spec = next(s for s in BUILTINS if s.name == "whisper_small")
        data = b"exact bytes"
        for algorithm in ("sha256", "git-sha1"):
            digest = (hashlib.sha256(data) if algorithm == "sha256" else
                      hashlib.sha1(b"blob 11\0" + data)).hexdigest()
            record = file_record("config.json", len(data), digest)
            inventory = summarize(spec, [record])
            destination = self.root / algorithm
            destination.mkdir()
            transfer_files(spec, inventory, destination, lambda *a, **k: io.BytesIO(data),
                           NETWORK["hf_endpoint"], lambda *a: None)
            self.assertEqual((destination / "config.json").read_bytes(), data)
            (destination / "config.json").unlink()
            with self.assertRaisesRegex(ValueError, "approved"):
                transfer_files(spec, inventory, destination, lambda *a, **k: io.BytesIO(data + b"!"),
                               NETWORK["hf_endpoint"], lambda *a: None)
        with self.assertRaisesRegex(ValueError, "unsafe"):
            file_record("../outside", 1, "0" * 64)

    def preparation(self):
        fixture_model(self.root / "models")
        product_dir = self.root / "product"
        product_dir.mkdir()
        product = fixture_wheel(product_dir, "openlocalasr", __version__, "openlocalasr")
        job = {"kind": "download", "id": "fixture", "plan":
               make_plan({"models": ["whisper_small"], "device": "cpu"}, self.root / "models")}
        events = []

        def wheels(destination, recipe, *args, **kwargs):
            destination.mkdir(parents=True)
            shutil.copyfile(product, destination / product.name)
            fixture_wheel(destination, "faster_whisper", "1.2.1", "faster_whisper")
            return {"recipe": recipe, "target": target_platform()}

        with patch("openlocalasr.entrypoints.download_worker.prepare_wheels", side_effect=wheels) as builder, \
             patch("openlocalasr.entrypoints.download_worker.event", side_effect=lambda **v: events.append(v)):
            prepare(job, NETWORK, self.root, product)
            job["kind"] = "preparation"
            job["plan"] = make_plan({"models": ["whisper_small"], "device": "cpu"}, self.root / "models")
            prepare(job, NETWORK, self.root, product)
        self.assertEqual(builder.call_count, 1)
        plan = events[-1]["result"]["plan"]
        self.assertTrue(plan["prepared"])
        group = plan["environments"][0]
        self.assertEqual(group["download_bytes"], sum(f["bytes"] for f in group["files"]))
        self.assertGreater(group["installed_bytes_estimate"], 0)
        return job, product

    def test_retry_reuses_only_hash_verified_files_after_transfer_failure(self):
        spec = next(s for s in BUILTINS if s.name == "whisper_small")
        data = b"verified file"
        records = [file_record(name, len(data), hashlib.sha256(data).hexdigest())
                   for name in ("config.json", "tokenizer.json")]
        approved = summarize(spec, records)
        destination = self.root / "resume"
        destination.mkdir()
        requests = []

        def open_file(request, **kwargs):
            requests.append(request.full_url)
            if len(requests) == 2:
                raise OSError("fixture connection interrupted")
            return io.BytesIO(data)

        with self.assertRaises(OSError):
            transfer_files(spec, approved, destination, open_file, NETWORK["hf_endpoint"],
                           lambda *a: None, reuse=True)
        self.assertEqual((destination / "config.json").read_bytes(), data)
        requests.clear()
        transfer_files(spec, approved, destination, open_file, NETWORK["hf_endpoint"],
                       lambda *a: None, reuse=True)
        self.assertEqual(len(requests), 1)
        self.assertIn("tokenizer.json", requests[0])
        (destination / "config.json").write_bytes(b"x" * len(data))
        requests.clear()
        transfer_files(spec, approved, destination, open_file, NETWORK["hf_endpoint"],
                       lambda *a: None, reuse=True)
        self.assertEqual(len(requests), 1)
        self.assertIn("config.json", requests[0])

    def test_mirror_redirect_keeps_product_agent_and_reports_http_error_without_secrets(self):
        data = b"verified mirror content"
        agents = []

        class Mirror(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                agents.append(self.headers.get("User-Agent"))
                if "/resolve/" in self.path:
                    self.send_response(307)
                    self.send_header("Location", "/cache?signature=private-token")
                    self.end_headers()
                elif self.headers.get("User-Agent") == "OpenLocalASR/" + __version__:
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(data)
                else:
                    self.send_response(403)
                    self.end_headers()
                    self.wfile.write(b"private response")

        server = ThreadingHTTPServer(("127.0.0.1", 0), Mirror)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            spec = next(s for s in BUILTINS if s.name == "fun_asr_nano")
            record = file_record("Qwen3-0.6B/merges.txt", len(data), hashlib.sha256(data).hexdigest())
            approved = summarize(spec, [record])
            endpoint = f"http://127.0.0.1:{server.server_port}"
            opener = build_opener(ProxyHandler({}))
            transfer_files(spec, approved, self.root, opener.open, endpoint, lambda *a: None)
            self.assertEqual((self.root / record["path"]).read_bytes(), data)
            self.assertEqual(agents, ["OpenLocalASR/" + __version__] * 2)

            def rejected(request, **kwargs):
                request.add_header("User-Agent", "Python-urllib/test")
                return opener.open(request, **kwargs)

            with self.assertRaises(ValueError) as failure:
                transfer_files(spec, approved, self.root, rejected, endpoint, lambda *a: None)
            self.assertEqual(str(failure.exception),
                             "model download failed (HTTP 403): Qwen3-0.6B/merges.txt")
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def test_multiple_uncached_environments_keep_the_explicit_target(self):
        fixture_model(self.root / "models")
        fixture_model(self.root / "models", "whisper_large_v3")
        product_dir = self.root / "product"
        product_dir.mkdir()
        product = fixture_wheel(product_dir, "openlocalasr", __version__, "openlocalasr")
        plan = make_plan({"models": ["whisper_small", "whisper_large_v3"], "device": "cpu"}, self.root / "models")
        plan["environments"][1]["recipe"]["requirements"] = ["faster-whisper==1.2.1"]
        job = {"kind": "download", "id": "multiple", "plan": plan}
        targets = []

        def wheels(destination, recipe, *args, **kwargs):
            destination.mkdir(parents=True)
            shutil.copyfile(product, destination / product.name)
            fixture_wheel(destination, "faster_whisper", "1.2.1", "faster_whisper")
            return {"recipe": recipe, "target": target_platform()}

        def supplement(root, engine, product, proxy, target):
            targets.append(copy.deepcopy(target))

        with patch("openlocalasr.entrypoints.download_worker.prepare_wheels", side_effect=wheels), \
             patch("openlocalasr.entrypoints.download_worker.supplemental_file", side_effect=supplement), \
             patch("openlocalasr.entrypoints.download_worker.event") as emit:
            prepare(job, NETWORK, self.root, product)
        self.assertEqual(targets, [plan["target"], plan["target"]])
        self.assertEqual(emit.call_args.kwargs["result"]["environments"], 2)

    def test_prepared_cached_model_mutation_is_rejected_before_export(self):
        job, product = self.preparation()
        job["kind"] = "download"
        (self.root / "models/whisper_small/config.json").write_text("changed")
        with patch("openlocalasr.entrypoints.download_worker.event"), \
             self.assertRaisesRegex(ValueError, "cached model changed"):
            prepare(job, NETWORK, self.root, product)

    def test_prepared_environment_mutation_is_rejected(self):
        job, product = self.preparation()
        job["kind"] = "download"
        next((self.root / "wheel-cache").rglob("*.whl")).write_bytes(b"tampered")
        with patch("openlocalasr.entrypoints.download_worker.event"), \
             self.assertRaisesRegex(ValueError, "environment cache changed"):
            prepare(job, NETWORK, self.root, product)

    def test_changed_source_can_prepare_same_wheel_name_without_overwriting_approved_cache(self):
        job, product = self.preparation()
        old = next((self.root / "wheel-cache").rglob("faster_whisper-*.whl"))
        digest = digest_file(old)
        next_job = copy.deepcopy(job)
        next_job["kind"] = "download"
        next_job["id"] = "changed-source"
        next_job["plan"] = make_plan({"models": ["whisper_small"], "device": "cpu"}, self.root / "models")

        def replacement(destination, recipe, *args, **kwargs):
            destination.mkdir(parents=True)
            shutil.copyfile(product, destination / product.name)
            wheel(destination, "faster_whisper", "1.2.1", {"faster_whisper/__init__.py": b"# changed source\n"})
            return {"recipe": recipe, "target": target_platform()}

        with patch("openlocalasr.entrypoints.download_worker.prepare_wheels", side_effect=replacement), \
             patch("openlocalasr.entrypoints.download_worker.event"):
            prepare(next_job, {**NETWORK, "index_url": "https://example.com/simple"}, self.root, product)
        self.assertEqual(digest_file(old), digest)
        self.assertEqual(len(list((self.root / "wheel-cache").rglob("*.whl"))), 3)

    def test_supplementary_wheels_are_reproducible_and_in_offline_resolution(self):
        target = wheel(self.root, "frontend", "1.0", {"frontend/__init__.py": b""})
        before = digest_file(target)
        wheel(self.root, "frontend", "1.0", {"frontend/__init__.py": b""})
        self.assertEqual(before, digest_file(target))
        with zipfile.ZipFile(target) as archive:
            self.assertIn("frontend-1.0.dist-info/RECORD", archive.namelist())
        product = fixture_wheel(self.root, "openlocalasr", __version__, "openlocalasr")
        commands = []

        def supplement(destination, engine, proxy):
            return wheel(destination, "openlocalasr_wenet", "1.0", {"wenet/__init__.py": b""})

        with patch("openlocalasr.entrypoints.environment_wheels.source_wheel", side_effect=supplement):
            prepare_wheels(self.root / "wheels", {"engine": "wenet-python", "device": "cpu"},
                           product, NETWORK["index_url"], "https://download.pytorch.org/whl/cpu",
                           runner=lambda command, env: commands.append(list(map(str, command))))
        self.assertIn("--no-index", commands[-1])
        self.assertIn("--ignore-installed", commands[-1])
        self.assertTrue(any("openlocalasr_wenet-" in p for p in commands[-1]))
