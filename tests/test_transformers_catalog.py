"""Checkpoint installation is bounded to published assets and works without model libraries."""

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock, patch

from openlocalasr.domain.model_registry import ASSETS, CHECKPOINTS, Checkpoint, load_catalog
from openlocalasr.runtimes.runtime_adapters import RUNTIMES
from openlocalasr.storage.model_catalog import ModelDownloads, valid_weights


class CheckpointTests(unittest.TestCase):
    def test_sharded_model_is_not_selectable_until_every_shard_is_present(self):
        # Use a small two-shard fixture, not sparse full-size weights.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "vibevoice_asr"
            folder.mkdir()
            files = {"model.safetensors.index.json": [2, ""], "part1": [3, ""], "part2": [3, ""]}
            with patch.dict(ASSETS["vibevoice_asr"], {"files": files}):
                (folder / "model.safetensors.index.json").write_bytes(b"{}")
                (folder / "part1").write_bytes(b"abc")
                (folder / "part2").write_bytes(b"ab")
                self.assertFalse(valid_weights(folder, "vibevoice_asr"))
                (folder / "part2").write_bytes(b"abc")
                self.assertTrue(valid_weights(folder, "vibevoice_asr"))

    def test_streaming_labels_describe_the_served_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows = ModelDownloads(tmp).entries([])
            self.assertEqual(sum(r["task"] == "asr" for r in rows), 19)
            native = {r["name"] for r in rows if r["streamingMode"] == "native"}
            self.assertEqual(
                native,
                {"voxtral_realtime", "nemotron_streaming", "zipformer_zh_en"}
                | {r["name"] for r in rows if r["runtime"] == "libtorch"},
            )
            for runtime, lock in ASSETS.items():
                self.assertIn(runtime, RUNTIMES)
                self.assertRegex(lock["revision"], "^[0-9a-f]{40}$")
                self.assertTrue(
                    all(len(oid) in (40, 64) and size > 0 for size, oid in lock["files"].values())
                )

    def test_atomic_snapshot_and_cache_reuse(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manager = ModelDownloads(root)
            spec = load_catalog(root)["qwen3_asr_1_7b"]
            assets = CHECKPOINTS[spec.runtime]
            checkpoint = Checkpoint(assets.files, 3, hashlib.sha256(b"ASR").hexdigest())
            cache = root / "cache"
            cache.mkdir()
            for name in assets.files:
                (cache / name).write_text("{}")
            weights = cache / "model.safetensors"
            weights.write_bytes(b"BAD")
            hub = ModuleType("huggingface_hub")
            hub.hf_hub_download = Mock(side_effect=lambda filename, **_: str(cache / filename))
            errors = ModuleType("huggingface_hub.errors")
            errors.LocalEntryNotFoundError = FileNotFoundError
            with (
                patch.dict(sys.modules, {hub.__name__: hub, errors.__name__: errors}),
                patch.dict(CHECKPOINTS, {spec.runtime: checkpoint}),
            ):

                def run():
                    manager.jobs[spec.name] = {}
                    manager._download(spec.name)
                    return manager.jobs[spec.name]["state"]

                self.assertEqual(run(), "error")
                dest = root / spec.name
                self.assertFalse(dest.exists())
                weights.write_bytes(b"ASR")
                self.assertEqual(run(), "ready")
                self.assertTrue(valid_weights(dest, spec.runtime))
                self.assertEqual(
                    json.loads((dest / "opennotes-model.json").read_text())["sha256"],
                    checkpoint.sha256,
                )
                self.assertTrue(
                    all(
                        c.kwargs["local_files_only"] and c.kwargs["revision"] == spec.revision
                        for c in hub.hf_hub_download.call_args_list
                    )
                )
                hub.hf_hub_download.reset_mock()
                self.assertEqual(manager.start(spec.name)["state"], "ready")
                hub.hf_hub_download.assert_not_called()
                row = next(r for r in manager.entries([]) if r["name"] == spec.name)
                self.assertEqual((row["installed"], row["modelFile"]), (True, "model.safetensors"))
                (dest / "chat_template.jinja").unlink()
                self.assertFalse(valid_weights(dest, spec.runtime))

    def test_runtimes_use_offline_python_worker_with_pinned_revisions(self):
        specs = [s for s in load_catalog(".").values() if s.runtime in CHECKPOINTS]
        self.assertEqual({s.runtime for s in specs}, {"parakeet", "qwen3_asr", "whisper"})
        for s in specs:
            self.assertRegex(s.revision, "^[0-9a-f]{40}$")
            command = RUNTIMES[s.runtime].command("/weights", "", 8001, "unused")
            self.assertEqual(command[command.index("--engine") + 1], s.runtime)
