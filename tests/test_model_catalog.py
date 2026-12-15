"""离线测试模型下载、进度、失败重试与归档路径隔离，不下载真实权重。"""

import hashlib
import io
import json
import os
import tarfile
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from openlocalasr.domain.model_registry import LEGACY_MODELS, load_catalog
from openlocalasr.storage.model_catalog import ModelDownloads, safe_extract
from openlocalasr.storage.model_inventory import WENET_REPO, wenet_inventory

TREE_URL = WENET_REPO + "/tree?Revision=master&Root="

NAME = "aishell2_u2pp_conformer_libtorch"


def archive_bytes(files):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as bundle:
        for name, content in files.items():
            entry = tarfile.TarInfo(name)
            entry.size = len(content)
            bundle.addfile(entry, io.BytesIO(content))
    return buffer.getvalue()


class Response(io.BytesIO):
    def __init__(self, content, declared_size=None):
        super().__init__(content)
        self.headers = {
            "Content-Length": str(len(content) if declared_size is None else declared_size)
        }


def manifest(name, content, **overrides):
    item = {"Path": name + ".tar.gz", "Type": "blob", "Mode": "33188",
            "Revision": "b" * 40, "Size": len(content), "Sha256": hashlib.sha256(content).hexdigest(),
            **overrides}
    return Response(json.dumps({"Code": 200, "Data": {"Files": [item]}}).encode())


class DownloadTests(unittest.TestCase):
    def setUp(self):
        results = Path(__file__).resolve().parents[1] / "test-results"
        results.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=results)
        self.root = Path(self.temp.name) / "models"
        self.archive = archive_bytes(
            {"model/units.txt": b"a 1", "model/final.zip": b"test weights"}
        )
        self.calls = []

    def tearDown(self):
        self.temp.cleanup()

    def opener(self, url, timeout=30):
        url = getattr(url, "full_url", url)
        self.calls.append(url)
        if url == TREE_URL:
            return manifest(NAME, self.archive)
        return Response(self.archive)

    def wait(self, downloads):
        for _ in range(200):
            with downloads.lock:
                if downloads.active is None:
                    return downloads.jobs[NAME]
            time.sleep(0.01)
        self.fail("下载任务没有结束")

    def test_download_installs_atomically_and_reports_progress(self):
        downloads = ModelDownloads(str(self.root), self.opener)
        snapshots = []
        original = downloads._update

        def record(name, **patch):
            snapshots.append(patch)
            original(name, **patch)

        downloads._update = record
        self.assertEqual(
            {entry["name"] for entry in downloads.entries([])}, set(load_catalog(self.root)) - LEGACY_MODELS.keys()
        )
        self.assertFalse(downloads.entries([])[0]["installed"])
        downloads.start(NAME)
        job = self.wait(downloads)
        self.assertEqual(job["state"], "ready")
        self.assertEqual(job["received"], len(self.archive))
        self.assertTrue(any(patch.get("state") == "extracting" for patch in snapshots))
        self.assertTrue((self.root / NAME / "units.txt").is_file())
        self.assertEqual(len(list(self.root.glob(".openlocalasr-download-*"))), 0)
        self.assertTrue((self.root / NAME / "openlocalasr-model.json").is_file())
        self.assertEqual(downloads.start(NAME)["state"], "ready")
        self.assertEqual(len(self.calls), 2, "已安装模型不得重复下载")

    def test_incomplete_download_can_retry_without_partial_installation(self):
        def broken(url, timeout=30):
            url = getattr(url, "full_url", url)
            return (
                self.opener(url, timeout)
                if url == TREE_URL
                else Response(self.archive, len(self.archive) + 1)
            )

        downloads = ModelDownloads(str(self.root), broken)
        downloads.start(NAME)
        self.assertEqual(self.wait(downloads)["state"], "error")
        self.assertFalse((self.root / NAME).exists())
        downloads.opener = self.opener
        downloads.start(NAME)
        self.assertEqual(self.wait(downloads)["state"], "ready")

    def test_manifest_unknown_size_and_no_content_length_still_verifies_sha256(self):
        def opener(url, **kwargs):
            if getattr(url, "full_url", url) == TREE_URL:
                return manifest(NAME, self.archive, Size=None)
            response = Response(self.archive)
            response.headers.clear()
            return response
        spec = load_catalog(self.root)[NAME]
        inventory = wenet_inventory(spec, opener)
        self.assertIsNone(inventory["download_bytes"])
        self.assertEqual(inventory["size_status"], "unknown")
        downloads = ModelDownloads(self.root, opener, inventories={NAME: inventory})
        downloads.start(NAME)
        self.assertEqual(self.wait(downloads)["state"], "ready")
        self.assertEqual(downloads.jobs[NAME]["received"], len(self.archive))

    def test_archive_digest_rejects_equal_size_corruption_and_retry_recovers(self):
        original = self.archive
        def opener(url, **kwargs):
            if getattr(url, "full_url", url) == TREE_URL:
                return manifest(NAME, original)
            return Response(b"x" + original[1:])
        downloads = ModelDownloads(self.root, opener)
        downloads.start(NAME)
        self.assertIn("SHA-256", self.wait(downloads)["error"])
        self.assertFalse((self.root / NAME).exists())
        downloads.opener = self.opener
        downloads.start(NAME)
        self.assertEqual(self.wait(downloads)["state"], "ready")

    def test_empty_directory_missing_integrity_and_invalid_size_are_distinct(self):
        spec = load_catalog(self.root)[NAME]
        for payload, message in [
            ({"Code": 200, "Data": {"Files": []}}, "missing"),
            ({"Code": 500}, "unavailable"),
            ({"Code": 200, "Data": []}, "invalid file list"),
        ]:
            with self.subTest(payload=payload), self.assertRaisesRegex(ValueError, message):
                wenet_inventory(spec, lambda *a, **k: Response(json.dumps(payload).encode()))
        for override, message in [({"Size": -1}, "size"), ({"Size": True}, "size"),
                                  ({"Sha256": ""}, "SHA-256"), ({"Revision": "master"}, "revision"),
                                  ({"Sha256": None}, "SHA-256"), ({"Revision": None}, "revision"),
                                  ({"Type": "tree"}, "invalid")]:
            with self.subTest(override=override), self.assertRaisesRegex(ValueError, message):
                wenet_inventory(spec, lambda *a, **k: manifest(NAME, self.archive, **override))

    def test_task_owned_staging_installs_atomically_outside_model_root(self):
        stage_root = Path(self.temp.name) / "tasks" / ("c" * 32)
        observed = []
        def opener(url, timeout=30):
            stages = list(stage_root.glob(".openlocalasr-download-*"))
            observed.extend(stages)
            self.assertEqual(len(stages), 1)
            self.assertEqual(list(self.root.iterdir()), [])
            return self.opener(url, timeout)
        downloads = ModelDownloads(self.root, opener, staging_root=stage_root)
        downloads.start(NAME)
        self.assertEqual(self.wait(downloads)["state"], "ready")
        self.assertTrue(observed)
        self.assertEqual(list(stage_root.iterdir()), [])
        self.assertTrue((self.root / NAME / "final.zip").is_file())

    def test_unsafe_archive_and_unknown_model_are_rejected(self):
        downloads = ModelDownloads(str(self.root), self.opener)
        with self.assertRaises(ValueError):
            downloads.start("../escape")
        for name in ("../escape", "/absolute", "C:/escape", "a\\escape"):
            bundle = Path(self.temp.name) / "unsafe.tar.gz"
            bundle.write_bytes(archive_bytes({name: b"bad"}))
            with self.subTest(name=name), self.assertRaises(ValueError):
                safe_extract(bundle, self.root)
        bundle = Path(self.temp.name) / "link.tar.gz"
        with tarfile.open(bundle, "w:gz") as archive:
            link = tarfile.TarInfo("link")
            link.type = tarfile.SYMTYPE
            link.linkname = "../escape"
            archive.addfile(link)
        with self.assertRaises(ValueError):
            safe_extract(bundle, self.root)

    def test_existing_incomplete_directory_is_preserved(self):
        target = self.root / NAME
        target.mkdir(parents=True)
        (target / "my-file").write_text("user work")
        downloads = ModelDownloads(str(self.root), self.opener)
        downloads.start(NAME)
        self.assertEqual(self.wait(downloads)["state"], "error")
        self.assertEqual((target / "my-file").read_text(), "user work")
        self.assertEqual(self.calls, [])

    def test_sensevoice_download_materializes_forward_weight_alias(self):
        name = "sensevoice_small"
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
            alias = tarfile.TarInfo(name + "/final.pt")
            alias.type = tarfile.SYMTYPE
            alias.linkname = "wenet_sensevoice_small.pt"
            archive.addfile(alias)
            for file, content in {
                "wenet_sensevoice_small.pt": b"weights",
                "units.txt": b"a 1",
                "train.yaml": b"model: sensevoice_small",
                "global_cmvn": b"cmvn",
            }.items():
                entry = tarfile.TarInfo(name + "/" + file)
                entry.size = len(content)
                archive.addfile(entry, io.BytesIO(content))

        def opener(url, timeout=30):
            url = getattr(url, "full_url", url)
            if url == TREE_URL:
                return manifest(name, buffer.getvalue())
            return Response(buffer.getvalue())

        downloads = ModelDownloads(self.root, opener)
        downloads.start(name)
        for _ in range(200):
            with downloads.lock:
                if downloads.active is None:
                    break
            time.sleep(0.01)
        self.assertEqual(downloads.jobs[name]["state"], "ready")
        weight = self.root / name / "final.pt"
        self.assertFalse(weight.is_symlink())
        self.assertEqual(weight.read_bytes(), b"weights")

    def test_internal_hardlink_and_symlink_chain_become_regular_files(self):
        bundle = Path(self.temp.name) / "links.tar.gz"
        with tarfile.open(bundle, "w:gz") as archive:
            for name, target, kind in [
                ("m/weights", "m/alias", tarfile.LNKTYPE),
                ("m/alias", "original", tarfile.SYMTYPE),
            ]:
                entry = tarfile.TarInfo(name)
                entry.type, entry.linkname = kind, target
                archive.addfile(entry)
            entry = tarfile.TarInfo("m/original")
            entry.size = 4
            archive.addfile(entry, io.BytesIO(b"data"))
        safe_extract(bundle, self.root)
        for name in ("weights", "alias", "original"):
            target = self.root / "m" / name
            self.assertFalse(target.is_symlink())
            self.assertEqual(target.read_bytes(), b"data")
        with (
            patch("openlocalasr.storage.model_catalog.MAX_EXTRACTED", 8),
            self.assertRaises(ValueError),
        ):
            safe_extract(bundle, Path(self.temp.name) / "limited")

    def test_invalid_links_and_special_files_are_rejected(self):
        cases = [
            [("m/link", "../outside", tarfile.SYMTYPE)],
            [("m/link", "/absolute", tarfile.SYMTYPE)],
            [("m/link", "missing", tarfile.SYMTYPE)],
            [("m/link", "link", tarfile.SYMTYPE)],
            [("m/a", "b", tarfile.SYMTYPE), ("m/b", "a", tarfile.SYMTYPE)],
            [("m/link", "C:/outside", tarfile.LNKTYPE)],
            [("m/link", "a\\b", tarfile.SYMTYPE)],
            [("m/dir", "", tarfile.DIRTYPE), ("m/link", "dir", tarfile.SYMTYPE)],
            [
                ("m/link", "target", tarfile.SYMTYPE),
                ("m/link/child", "", tarfile.REGTYPE),
                ("m/target", "", tarfile.REGTYPE),
            ],
            [("m/pipe", "", tarfile.FIFOTYPE)],
        ]
        for index, entries in enumerate(cases):
            bundle = Path(self.temp.name) / "invalid.tar.gz"
            with tarfile.open(bundle, "w:gz") as archive:
                for name, target, kind in entries:
                    entry = tarfile.TarInfo(name)
                    entry.type, entry.linkname = kind, target
                    archive.addfile(entry)
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                safe_extract(bundle, self.root / str(index))

    def test_existing_destination_symlink_is_not_followed(self):
        outside = Path(self.temp.name) / "outside"
        outside.mkdir()
        self.root.mkdir()
        try:
            (self.root / "model").symlink_to(outside, target_is_directory=True)
        except OSError as error:
            if os.name == "nt" and error.winerror == 1314:
                self.skipTest("Windows account lacks symbolic-link privilege")
            raise
        bundle = Path(self.temp.name) / "model.tar.gz"
        bundle.write_bytes(self.archive)
        with self.assertRaises(ValueError):
            safe_extract(bundle, self.root)
        self.assertEqual(list(outside.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
