"""Real HTTP metadata resolution, bounded ZIP ranges and locked transfers."""

import gzip
import hashlib
import io
import json
import os
import tarfile
import tempfile
import threading
import unittest
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.request import build_opener

from openlocalasr import __version__
from openlocalasr.application.download_target import download_target, network_environment
from openlocalasr.domain.environment_profiles import torch_requirements
from openlocalasr.entrypoints.dependency_inventory import (
    Inventory,
    download_locked,
    resolve_wheels,
    wheel_metadata,
)

RESULTS = Path(__file__).resolve().parents[1] / "test-results"


def archive(name, version, requirements=(), padding=0):
    content = io.BytesIO()
    metadata = (f"Metadata-Version: 2.2\nName: {name}\nVersion: {version}\n"
                "Provides-Extra: sherpa\nProvides-Extra: audio\n" +
                "".join("Requires-Dist: " + requirement + "\n" for requirement in requirements)).encode()
    with zipfile.ZipFile(content, "w") as wheel:
        wheel.writestr(f"{name}-{version}.dist-info/METADATA", metadata)
        wheel.writestr(f"{name}/data.bin", b"0" * padding)
    return content.getvalue(), metadata


class MetadataTests(unittest.TestCase):
    def setUp(self):
        RESULTS.mkdir(exist_ok=True)
        temporary = tempfile.TemporaryDirectory(dir=RESULTS)
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.packages = {}
        self.calls = []
        self.serve_ranges = True
        parent = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_HEAD(self):
                payload, _ = parent.packages[self.path.removeprefix("/files/")]
                self.send_response(200)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()

            def do_GET(self):
                parent.calls.append((self.path, self.headers.get("Range")))
                status = 200
                if self.path.startswith("/simple/"):
                    name = self.path.split("/")[2].replace("-", "_")
                    files = []
                    for filename, (payload, metadata) in parent.packages.items():
                        if filename.startswith(name + "-"):
                            files.append({"filename": filename, "url": "/files/" + filename,
                                          "size": len(payload),
                                          "hashes": {"sha256": hashlib.sha256(payload).hexdigest()},
                                          "core-metadata": {"sha256": hashlib.sha256(metadata).hexdigest()}
                                          if name != "fixture_large" else False})
                    data = json.dumps({"files": files}).encode()
                else:
                    filename = self.path.removeprefix("/files/")
                    if filename.endswith(".metadata"):
                        data = parent.packages[filename.removesuffix(".metadata")][1]
                    else:
                        data = parent.packages[filename][0]
                        if self.headers.get("Range") and parent.serve_ranges:
                            start, end = map(int, self.headers["Range"].removeprefix("bytes=").split("-"))
                            status = 206
                            total = len(data)
                            data = data[start:end + 1]
                self.send_response(status)
                if status == 206:
                    self.send_header("Content-Range", f"bytes {start}-{end}/{total}")
                if self.path == "/files/source.tar.gz" and self.headers.get("Accept-Encoding") == "gzip":
                    data = gzip.compress(data)
                    self.send_header("Content-Encoding", "gzip")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                try:
                    self.wfile.write(data)
                except (BrokenPipeError, ConnectionResetError):
                    pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.settings = {"index_url": f"http://127.0.0.1:{self.server.server_port}/simple",
                         "torch_index": "", "proxy": ""}
        self.recipe = {"engine": "sherpa", "device": "cpu", "requirements": [], "constraints": []}

    def add_package(self, name, version, requirements=(), padding=0):
        self.packages[f"{name}-{version}-py3-none-any.whl"] = archive(name, version, requirements, padding)

    def product(self, requirements):
        path = self.root / f"openlocalasr-{__version__}-py3-none-any.whl"
        path.write_bytes(archive("openlocalasr", __version__, requirements)[0])
        return path

    def resolve(self, product):
        return resolve_wheels(self.root, self.recipe, product, self.settings,
                              build_opener().open, lambda **item: None)

    def test_compressed_source_only_published_after_stream_verification(self):
        provider = Inventory(self.root, build_opener().open, self.settings, self.recipe,
                             self.product([]), lambda **item: None)
        self.addCleanup(provider.pool.shutdown)
        data = b"file content" * 100000
        url = self.settings["index_url"].removesuffix("/simple") + "/files/source.tar.gz"
        record = {"url": url, "path": "source.tar.gz", "bytes": len(data),
                  "sha256": hashlib.sha256(data).hexdigest()}
        self.packages["source.tar.gz"] = (data[::-1], None)
        with self.assertRaisesRegex(ValueError, "mismatch"):
            provider.fetch_small(record)
        self.assertFalse(list(self.root.rglob("source.tar.gz")))
        self.packages["source.tar.gz"] = (data, None)
        self.assertEqual(provider.fetch_small(record).read_bytes(), data)

    def test_cli_bundle_selects_destination_wheels_and_preserves_target(self):
        from openlocalasr.entrypoints.offline_cli import main

        product = self.product(['windows-only==1; sys_platform == "win32"',
                                'linux-only==1; sys_platform == "linux"', 'fixture-native==1'])
        recipe = self.root / "recipe.json"
        recipe.write_text(json.dumps(self.recipe))
        self.add_package("windows_only", "1")
        self.add_package("linux_only", "1")
        targets = {"windows-amd64": "win_amd64", "linux-amd64": "manylinux_2_36_x86_64",
                   "linux-arm64": "manylinux_2_36_aarch64"}
        for tag in targets.values():
            self.packages[f"fixture_native-1-cp312-cp312-{tag}.whl"] = archive("fixture_native", "1")
        for target, tag in targets.items():
            output = self.root / (target + ".zip")
            main(["bundle", "--target", target, "--recipe", str(recipe), "--product-wheel", str(product),
                  "--work-dir", str(self.root), "--models-dir", str(self.root / "models"),
                  "--index-url", self.settings["index_url"], "--output", str(output)])
            with zipfile.ZipFile(output) as bundle:
                manifest = json.loads(bundle.read("manifest.json"))
                self.assertEqual(manifest["environment"]["target"], download_target(target))
                self.assertEqual(set(manifest["files"]), {
                    "wheels/" + product.name, f"wheels/fixture_native-1-cp312-cp312-{tag}.whl",
                    f"wheels/{target.split('-')[0]}_only-1-py3-none-any.whl",
                })

    def test_transitive_extras_markers_backtracking_and_reuse(self):
        product = self.product(['fixture-alpha[audio]>=1; extra == "sherpa"', "fixture-beta==1",
                                'windows-only; sys_platform == "win32"'])
        self.add_package("fixture_alpha", "2", ["fixture-beta>=2"])
        self.add_package("fixture_alpha", "1", ["fixture-beta<2", 'fixture-leaf==1; extra == "audio"'])
        self.add_package("fixture_beta", "1")
        self.add_package("fixture_beta", "2")
        self.add_package("fixture_leaf", "1")
        self.add_package("windows_only", "1")
        files = self.resolve(product)
        versions = {item["name"]: item["version"] for item in files}
        self.assertEqual(versions["fixture-alpha"], "1")
        self.assertEqual(versions["fixture-beta"], "1")
        self.assertEqual(versions["fixture-leaf"], "1")
        self.assertTrue(all("/simple/" in url or url.endswith(".metadata") for url, _ in self.calls))
        count = len(self.calls)
        self.assertEqual(self.resolve(product), files)
        self.assertEqual(len(self.calls), count)
        destination = self.root / "downloaded"
        download_locked(files, destination, self.root, build_opener().open, lambda **item: None)
        self.assertEqual({p.name for p in destination.iterdir()}, {item["path"] for item in files})

    def test_vendored_metadata_is_not_distribution_metadata(self):
        payload = io.BytesIO()
        with zipfile.ZipFile(payload, "w") as wheel:
            wheel.writestr("setuptools-84.2.1.dist-info/METADATA", b"Name: setuptools\nVersion: 84.2.1\n")
            wheel.writestr("setuptools/_vendor/packaging-26.3.dist-info/METADATA", b"Name: packaging\n")
        with zipfile.ZipFile(payload) as wheel:
            self.assertIn(b"Name: setuptools", wheel_metadata(wheel))
        with zipfile.ZipFile(payload, "a") as wheel:
            wheel.writestr("other-1.dist-info/METADATA", b"Name: other\n")
        with zipfile.ZipFile(payload) as wheel, self.assertRaisesRegex(ValueError, "top-level METADATA, found 2"):
            wheel_metadata(wheel)

    def test_foreign_target_tags_markers_and_offline_closure(self):
        self.settings["target"] = download_target("windows-amd64")
        product = self.product(['windows-only==1; sys_platform == "win32"',
                                'linux-only==1; sys_platform == "linux"',
                                'fixture-native==1; platform_machine == "AMD64"'])
        self.add_package("windows_only", "1")
        for tag in ("cp312-cp312-win_amd64", "cp312-cp312-manylinux_2_36_x86_64",
                    "cp311-cp311-win_amd64"):
            self.packages["fixture_native-1-" + tag + ".whl"] = archive("fixture_native", "1")
        files = self.resolve(product)
        self.assertEqual({f["name"] for f in files}, {"openlocalasr", "windows-only", "fixture-native"})
        self.assertIn("fixture_native-1-cp312-cp312-win_amd64.whl", [f["path"] for f in files])
        destination = self.root / "foreign"
        download_locked(files, destination, self.root, build_opener().open, lambda **item: None)
        count = len(self.calls)
        def forbidden(*args, **kwargs):
            self.fail("offline verification attempted networking")
        resolve_wheels(self.root, self.recipe, destination / product.name, self.settings,
                       forbidden, lambda **item: None, wheelhouse=destination)
        self.assertEqual(len(self.calls), count)
        from openlocalasr.entrypoints.download_worker import prepare
        target = self.settings["target"]
        job = {"id": "foreign-fixture", "kind": "download", "plan": {
            "models": [], "target": target, "prepared": True, "environments": [{
                "id": "sherpa", "recipe": self.recipe, "models": [], "files": files,
                "locked": True, "product_sha256": hashlib.sha256(product.read_bytes()).hexdigest()}]}}
        events = []
        with patch("openlocalasr.entrypoints.download_worker.event", side_effect=lambda **v: events.append(v)), \
             patch.dict(os.environ, {"HTTP_PROXY": "http://127.0.0.1:1", "https_proxy": "http://127.0.0.1:1",
                                     "ALL_PROXY": "http://127.0.0.1:1", "NO_PROXY": "", "no_proxy": ""}):
            prepare(job, {**self.settings, "connection": "direct",
                          "hf_endpoint": "https://huggingface.co"}, self.root, product)
        self.assertEqual(events[-1]["status"], "ready")
        with zipfile.ZipFile(self.root / "tasks/foreign-fixture/foreign-fixture.zip") as bundle:
            manifest = json.loads(bundle.read("manifest.json"))
            self.assertEqual(manifest["environments"][0]["target"], target)
        self.assertTrue(any(event.get("component_item", {}).get("received", 0) > 0 for event in events))
        (destination / "windows_only-1-py3-none-any.whl").unlink()
        with self.assertRaisesRegex(ValueError, "No compatible"):
            resolve_wheels(self.root, self.recipe, destination / product.name, self.settings,
                           forbidden, lambda **item: None, wheelhouse=destination)

    def test_one_job_verifies_before_transfer_and_retains_results(self):
        from openlocalasr.entrypoints.download_worker import run_job
        from openlocalasr.storage.offline_bundle import target_platform
        product = self.product(["fixture-dependency==1"])
        self.add_package("fixture_dependency", "1", padding=50000)
        job = {"id": "automatic", "kind": "download", "plan": {
            "models": [], "target": target_platform(), "environments": [{
                "id": "sherpa", "recipe": self.recipe, "models": []}]}}
        events = []
        with patch("openlocalasr.entrypoints.download_worker.event",
                   side_effect=lambda **v: events.append(v)):
            run_job(job, {**self.settings, "connection": "direct",
                          "hf_endpoint": "https://huggingface.co"}, self.root, product)
        boundary = next(i for i, item in enumerate(events) if "verified_plan" in item)
        self.assertTrue(events[boundary]["verified_plan"]["prepared"])
        self.assertTrue(any("verification_group" in item for item in events[:boundary]))
        self.assertFalse(any("component_item" in item for item in events[:boundary]))
        self.assertTrue(any(item.get("component_item", {}).get("received", 0) > 0
                            for item in events[boundary + 1:]))
        self.assertEqual([item["status"] for item in events if "status" in item], ["ready"])
        self.assertTrue((self.root / "tasks/automatic/automatic.zip").is_file())

    def test_failed_verification_never_transfers_or_packages(self):
        from openlocalasr.entrypoints.download_worker import run_job
        from openlocalasr.storage.offline_bundle import target_platform
        product = self.product(["missing-dependency==1"])
        job = {"id": "rejected", "kind": "download", "plan": {
            "models": [], "target": target_platform(), "environments": [{
                "id": "sherpa", "recipe": self.recipe, "models": []}]}}
        events = []
        with patch("openlocalasr.entrypoints.download_worker.event",
                   side_effect=lambda **v: events.append(v)), self.assertRaises(ValueError):
            run_job(job, {**self.settings, "connection": "direct",
                          "hf_endpoint": "https://huggingface.co"}, self.root, product)
        self.assertFalse(any("component_item" in item or "verified_plan" in item for item in events))
        self.assertFalse(list((self.root / "tasks").rglob("*.zip")))

    def test_arm64_tags_and_platform_markers(self):
        self.settings["target"] = download_target("linux-arm64")
        product = self.product(['fixture-native==1; platform_machine == "aarch64"',
                                'windows-only; sys_platform == "win32"'])
        for tag in ("cp312-cp312-manylinux_2_36_aarch64", "cp312-cp312-manylinux_2_37_aarch64",
                    "cp312-cp312-manylinux_2_36_x86_64"):
            self.packages["fixture_native-1-" + tag + ".whl"] = archive("fixture_native", "1")
        files = self.resolve(product)
        self.assertEqual(len(files), 2)
        self.assertIn("fixture_native-1-cp312-cp312-manylinux_2_36_aarch64.whl", [f["path"] for f in files])

    def test_direct_connection_removes_all_inherited_proxy_variants(self):
        inherited = {"HTTP_PROXY": "http://unused", "https_proxy": "http://unused",
                     "ALL_PROXY": "socks5://unused", "no_proxy": "*", "PATH": "fixture"}
        self.assertEqual(network_environment(inherited, {"connection": "direct", "proxy": ""}),
                         {"PATH": "fixture"})
        self.assertEqual(network_environment(inherited, {"connection": "environment", "proxy": ""}),
                         inherited)

    def test_source_native_build_cannot_claim_an_older_target_baseline(self):
        self.settings["target"] = download_target("linux-amd64")
        product = self.product(["fixture-source==1"])
        data, metadata = archive("fixture_source", "1")
        self.packages["fixture_source-1.tar.gz"] = (b"fixture source", metadata)

        def build(command, **kwargs):
            directory = Path(command[command.index("--wheel-dir") + 1])
            (directory / "fixture_source-1-cp312-cp312-linux_x86_64.whl").write_bytes(data)
            return type("Result", (), {"returncode": 0})()

        with patch("openlocalasr.entrypoints.dependency_inventory.subprocess.run", side_effect=build), \
             patch("openlocalasr.storage.offline_bundle.target_platform", return_value={
                 **download_target("linux-amd64"), "libc": ["glibc", "2.41"]}), \
             self.assertRaisesRegex(ValueError, "host-specific"):
            self.resolve(product)

    def test_large_wheel_uses_ranges_and_rejects_ignored_range(self):
        product = self.product(["fixture-large==1"])
        self.add_package("fixture_large", "1", padding=20 * 1024**2)
        files = self.resolve(product)
        requests = [(url, value) for url, value in self.calls if "/files/" in url]
        self.assertTrue(requests)
        self.assertTrue(all(value for _, value in requests))
        self.assertLess(sum(int(value.split("-")[1]) - int(value.split("=")[1].split("-")[0]) + 1
                            for _, value in requests), 128 * 1024)
        self.assertEqual(len(files), 2)
        for path in (self.root / "metadata-cache").glob("*.metadata"):
            path.unlink()
        self.serve_ranges = False
        with self.assertRaisesRegex(ValueError, "PEP 658"):
            self.resolve(product)

    def test_locked_transfer_rejects_same_size_content_change(self):
        product = self.product(["fixture-leaf==1"])
        self.add_package("fixture_leaf", "1")
        files = self.resolve(product)
        name = "fixture_leaf-1-py3-none-any.whl"
        data, metadata = self.packages[name]
        self.packages[name] = (data[:-1] + bytes([data[-1] ^ 1]), metadata)
        with self.assertRaisesRegex(ValueError, "hash differs"):
            download_locked(files, self.root / "downloaded", self.root,
                            build_opener().open, lambda **item: None)

    def test_torch_channel_versions_and_device_mismatch(self):
        self.assertEqual(torch_requirements({"device": "cuda"}, "https://download.pytorch.org/whl/cu124"),
                         ["torch==2.6.0", "torchaudio==2.6.0"])
        self.assertEqual(torch_requirements({"device": "cuda"}, ""), ["torch==2.9.1", "torchaudio==2.9.1"])
        with self.assertRaisesRegex(ValueError, "CUDA target"):
            torch_requirements({"device": "cpu"}, "https://download.pytorch.org/whl/cu128")

    def test_source_build_reused_and_changed_artifact_rejected(self):
        product = self.product(["fixture-source==1"])
        data, metadata = archive("fixture_source", "1")
        self.packages["fixture_source-1.tar.gz"] = (b"fixture source", metadata)

        def build(command, **kwargs):
            directory = Path(command[command.index("--wheel-dir") + 1])
            (directory / "fixture_source-1-py3-none-any.whl").write_bytes(data)
            return type("Result", (), {"returncode": 0})()

        with patch("openlocalasr.entrypoints.dependency_inventory.subprocess.run", side_effect=build) as runner:
            files = self.resolve(product)
            self.assertEqual(self.resolve(product), files)
            self.assertEqual(runner.call_count, 1)
            built = next((self.root / "metadata-cache").rglob("fixture_source-*.whl"))
            built.write_bytes(data + b"changed")
            with self.assertRaisesRegex(ValueError, "cached source build changed"):
                self.resolve(product)

    def crcmod_source(self):
        content = io.BytesIO()
        with tarfile.open(fileobj=content, mode="w:gz") as archive:
            files = {f"python3/crcmod/{name}": b"# portable fixture\n" for name in
                     ("__init__.py", "crcmod.py", "_crcfunpy.py", "predefined.py", "test.py")}
            files.update({"PKG-INFO": b"Metadata-Version: 1.1\nName: crcmod\nVersion: 1.7\nLicense: MIT\n",
                          "LICENSE": b"fixture license", "README": b"fixture readme",
                          "setup.py": b"raise RuntimeError('must not execute source setup')"})
            for name, data in files.items():
                entry = tarfile.TarInfo("crcmod-1.7/" + name)
                entry.size = len(data)
                archive.addfile(entry, io.BytesIO(data))
        payload = content.getvalue()
        self.packages["crcmod-1.7.tar.gz"] = (payload, files["PKG-INFO"])
        return hashlib.sha256(payload).hexdigest()

    def test_crcmod_portable_cross_target_build_reuse_and_offline_closure(self):
        digest = self.crcmod_source()
        product = self.product(["crcmod==1.7"])
        self.settings["target"] = download_target("linux-amd64")
        # An artifact from a failed old Windows preparation must not be reused.
        old = self.root / "metadata-cache" / hashlib.sha256(
            (self.settings["index_url"].removesuffix("/simple") + "/files/crcmod-1.7.tar.gz").encode()
        ).hexdigest() / "built"
        old.mkdir(parents=True)
        (old / "crcmod-1.7-cp312-cp312-win_amd64.whl").write_bytes(b"old native artifact")
        with patch("openlocalasr.storage.offline_bundle.target_platform",
                   return_value=download_target("windows-amd64")), \
             patch("openlocalasr.entrypoints.source_wheels.CRCMOD_SHA256", digest), \
             patch("openlocalasr.entrypoints.dependency_inventory.subprocess.run") as runner:
            files = self.resolve(product)
            self.assertEqual(self.resolve(product), files)
            runner.assert_not_called()
            record = next(f for f in files if f["name"] == "crcmod")
            self.assertEqual(record["path"], "crcmod-1.7-py3-none-any.whl")
            destination = self.root / "portable"
            download_locked(files, destination, self.root, build_opener().open, lambda **item: None)
            with zipfile.ZipFile(destination / record["path"]) as archive:
                self.assertEqual(archive.read("crcmod-1.7.dist-info/LICENSE"), b"fixture license")
                self.assertNotIn("setup.py", archive.namelist())
                self.assertFalse(any(name.endswith((".so", ".pyd")) for name in archive.namelist()))
            for target in ("linux-amd64", "linux-arm64", "windows-amd64"):
                settings = {**self.settings, "target": download_target(target)}
                resolve_wheels(self.root, self.recipe, product, settings,
                               lambda *a, **k: self.fail("offline network access"), lambda **item: None,
                               wheelhouse=destination)
            built = next((self.root / "metadata-cache").rglob("crcmod-1.7-py3-none-any.whl"))
            built.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "cached source build changed"):
                self.resolve(product)

    def test_crcmod_portable_build_rejects_unvetted_source(self):
        self.crcmod_source()
        self.settings["target"] = download_target("linux-amd64")
        with patch("openlocalasr.storage.offline_bundle.target_platform",
                   return_value=download_target("windows-amd64")), \
             self.assertRaisesRegex(ValueError, "vetted 1.7 source SHA256"):
            self.resolve(self.product(["crcmod==1.7"]))
