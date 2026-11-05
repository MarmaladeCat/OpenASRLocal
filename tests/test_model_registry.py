"""模型接入层：自定义目录、快照下载校验、运行时选择及统一结果。"""

import hashlib
import io
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from openlocalasr.domain.model_registry import load_catalog
from openlocalasr.engines.recognition_engines import normalize_result
from openlocalasr.runtimes.runtime_adapters import RUNTIMES
from openlocalasr.storage.model_catalog import ModelDownloads


class Response(io.BytesIO):
    headers = {}


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_custom_funasr_model_without_protocol_changes(self):
        (self.root / "catalog.json").write_text(
            json.dumps(
                [
                    {
                        "name": "my_asr",
                        "title": "My model",
                        "repository": "org/model",
                        "revision": "v1.0",
                    }
                ]
            )
        )
        spec = load_catalog(self.root)["my_asr"]
        self.assertEqual((spec.runtime, spec.task, spec.repository), ("funasr", "asr", "org/model"))
        self.assertTrue(
            any(entry["name"] == "my_asr" for entry in ModelDownloads(self.root).entries([]))
        )
        for change in (
            {"name": "../outside"},
            {"repository": "file:///outside"},
            {"runtime": "shell"},
            {"revision": "../master"},
            {"name": "sensevoice_small"},
        ):
            (self.root / "catalog.json").write_text(
                json.dumps([{"name": "custom", "repository": "org/model", **change}])
            )
            with self.subTest(change=change), self.assertRaises(ValueError):
                load_catalog(self.root)

    def download(self, corrupt=False, unsafe=False):
        files = {"config.yaml": b"model: Paraformer", "model.pt": b"weights", "tokens.json": b"[]"}
        entries = [
            {
                "Path": name,
                "Size": len(data),
                "Type": "blob",
                "Mode": "33188",
                "Revision": "fixed-commit",
                "Sha256": hashlib.sha256(data).hexdigest(),
            }
            for name, data in files.items()
        ]
        if unsafe:
            entries[0]["Path"] = "../escape"
        requests = []

        def opener(url, timeout=30):
            requests.append(url)
            if "/files?" in url:
                return Response(json.dumps({"Code": 200, "Data": {"Files": entries}}).encode())
            query = parse_qs(urlparse(url).query)
            self.assertEqual(query["Revision"], ["fixed-commit"])
            body = files[query["FilePath"][0]]
            return Response(b"x" * len(body) if corrupt else body)

        manager = ModelDownloads(self.root, opener)
        manager.start("funasr_paraformer_zh")
        for _ in range(200):
            with manager.lock:
                if manager.active is None:
                    break
            time.sleep(0.01)
        return manager, requests

    def test_snapshot_is_verified_and_atomically_installed(self):
        manager, requests = self.download()
        self.assertEqual(manager.jobs["funasr_paraformer_zh"]["state"], "ready")
        self.assertEqual((self.root / "funasr_paraformer_zh/model.pt").read_bytes(), b"weights")
        entry = next(e for e in manager.entries([]) if e["name"] == "funasr_paraformer_zh")
        self.assertTrue(entry["installed"])
        self.assertEqual(entry["runtime"], "funasr")
        self.assertEqual(len(requests), 4)
        self.assertEqual(list(self.root.glob(".opennotes-download-*")), [])

    def test_corrupt_and_unsafe_snapshots_leave_no_partial_install(self):
        for kwargs in ({"corrupt": True}, {"unsafe": True}):
            manager, _ = self.download(**kwargs)
            self.assertEqual(manager.jobs["funasr_paraformer_zh"]["state"], "error")
            self.assertFalse((self.root / "funasr_paraformer_zh").exists())
            self.assertEqual(list(self.root.glob(".opennotes-download-*")), [])

    def test_runtime_selection_and_result_normalization(self):
        with patch.dict(
            os.environ,
            {"OPENLOCALASR_INFERENCE_PYTHON": "/project/python", "LD_LIBRARY_PATH": "/native/libs"},
        ):
            args = RUNTIMES["funasr"].command("/project/model", "model.pt", 1234, "unused")
            self.assertEqual(args[0], "/project/python")
            self.assertIn("funasr", args)
            self.assertNotIn("LD_LIBRARY_PATH", RUNTIMES["funasr"].environment())
            args = RUNTIMES["libtorch"].command(
                "/project/model", "final.zip", 1234, "/project/native", "/project/context"
            )
            self.assertEqual(args[0], "/project/native")
            self.assertIn("/project/context", args)
        self.assertEqual(
            normalize_result([{"text": "<|zh|><|NEUTRAL|>你好，世界。"}]), "你好，世界。"
        )
