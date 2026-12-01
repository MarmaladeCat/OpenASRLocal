"""Approved inventory integrity and complete offline environment contracts."""

import copy
import hashlib
import io
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from test_offline_bundles import fixture_model, fixture_wheel

from openlocalasr import __version__
from openlocalasr.application.download_plan import catalog_rows, make_plan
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

    def test_catalog_exact_sizes_adapter_scores_and_classification(self):
        reference = reference_results()
        rows = {r["id"]: r for r in catalog_rows(self.root)}
        for spec in BUILTINS:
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
        self.assertNotEqual(rows["qwen3_asr_06b"]["runtime"], rows["qwen3_asr_0_6b"]["runtime"])
        self.assertNotEqual(rows["qwen3_asr_06b"]["benchmark"], rows["qwen3_asr_0_6b"]["benchmark"])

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
            with self.assertRaisesRegex(ValueError, "downloader"):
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
               make_plan({"models": ["whisper_small"]}, self.root / "models")}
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
            job["plan"] = make_plan({"models": ["whisper_small"]}, self.root / "models")
            prepare(job, NETWORK, self.root, product)
        self.assertEqual(builder.call_count, 1)
        plan = events[-1]["result"]["plan"]
        self.assertTrue(plan["prepared"])
        group = plan["environments"][0]
        self.assertEqual(group["download_bytes"], sum(f["bytes"] for f in group["files"]))
        self.assertGreater(group["installed_bytes_estimate"], 0)
        return job, product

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
        next_job["plan"] = make_plan({"models": ["whisper_small"]}, self.root / "models")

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
