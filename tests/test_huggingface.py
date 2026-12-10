"""Pinned artifact completeness and checksum failures, with offline HTTP fixtures."""

import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from openlocalasr.storage.model_catalog import ModelDownloads

RESULTS = Path(__file__).resolve().parents[1] / "test-results"


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        RESULTS.mkdir(exist_ok=True)

    def test_commit_checksums_and_atomic_install(self):
        with tempfile.TemporaryDirectory(dir=RESULTS) as temp:
            root = Path(temp)
            manager = ModelDownloads(root)
            spec = manager.catalog["whisper_small"]
            content = {name: name.encode() for name in spec.files}
            manifest = {"sha": spec.revision, "siblings": [
                {"rfilename": name, "size": len(data),
                 "blobId": hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()}
                for name, data in content.items()]}
            calls = []

            def opener(url, **kwargs):
                url = url.full_url
                calls.append(url)
                return io.BytesIO(json.dumps(manifest).encode() if "/api/" in url else
                                  content[url.rsplit("/", 1)[1]])

            manager.opener = opener
            manager.jobs[spec.name] = {}
            stage = root / "stage"
            stage.mkdir()
            manager._download_huggingface(spec, stage, root / spec.name)
            self.assertEqual(manager.jobs[spec.name]["state"], "ready")
            self.assertTrue(all(spec.revision in url for url in calls))
            self.assertTrue((root / spec.name / "openlocalasr-model.json").is_file())
            self.assertTrue(next(x for x in manager.entries([]) if x["name"] == spec.name)["installed"])

    def test_corrupt_incomplete_and_wrong_revision_never_install(self):
        for failure in ("checksum", "missing", "revision"):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory(dir=RESULTS) as temp:
                root = Path(temp)
                manager = ModelDownloads(root)
                spec = manager.catalog["whisper_small"]
                manifest = {"sha": spec.revision, "siblings": [
                    {"rfilename": name, "size": 4, "lfs": {"sha256": "0" * 64}}
                    for name in spec.files]}
                if failure == "missing":
                    manifest["siblings"].pop()
                if failure == "revision":
                    manifest["sha"] = "wrong"
                manager.opener = lambda url, **kw: io.BytesIO(
                    json.dumps(manifest).encode() if "/api/" in url.full_url else b"data")
                manager.jobs[spec.name] = {}
                stage = root / "stage"
                stage.mkdir()
                with self.assertRaises(ValueError):
                    manager._download_huggingface(spec, stage, root / spec.name)
                self.assertFalse((root / spec.name).exists())
