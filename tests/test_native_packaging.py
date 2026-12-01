"""Native package naming and downloader layout contracts."""
import importlib.util
import json
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from openlocalasr.entrypoints.environment_wheels import wheel

ROOT = Path(__file__).resolve().parents[1]


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


release = load("native_release", "release.py")
with patch.dict(sys.modules, {"release": release}):
    native = load("native_build", "build_native.py")
    assets = load("downloader_assets", "downloader_assets.py")
    installers = load("installer_build", "build_installers.py")


class NativePackagingTests(unittest.TestCase):
    def test_rebuilt_data_wheel_preserves_hardlinked_previous_candidate(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "test-results") as tmp:
            path = wheel(tmp, "fixture", "1.0", {"fixture/data": b"original"})
            previous = Path(tmp) / "previous.whl"
            os.link(path, previous)
            original = previous.read_bytes()
            wheel(tmp, "fixture", "1.0", {"fixture/data": b"replacement"})
            self.assertEqual(previous.read_bytes(), original)
            self.assertNotEqual(path.read_bytes(), original)
            with patch("openlocalasr.entrypoints.environment_wheels.zipfile.ZipFile.writestr",
                       side_effect=OSError("failed write")):
                with self.assertRaisesRegex(OSError, "failed write"):
                    wheel(tmp, "fixture", "1.0", {"fixture/data": b"partial"})
            with zipfile.ZipFile(path) as archive:
                self.assertEqual(archive.read("fixture/data"), b"replacement")

    def test_public_names_describe_the_application_not_internal_dependency_flags(self):
        for system, arch in (("windows", "amd64"), ("linux", "amd64"), ("linux", "arm64")):
            extension = ".msi" if system == "windows" else ".deb"
            self.assertEqual(release.artifact_filename("OpenLocalASR", "0.15.0", system, arch,
                "bundled-none-cpu", extension), f"OpenLocalASR_0.15.0_{system}_{arch}{extension}")
            self.assertEqual(release.artifact_filename("OpenLocalASR", "0.15.0", system, arch,
                "downloader-bundled-none-cpu", ".zip"), f"OpenLocalASR-Downloader-only_0.15.0_{system}_{arch}.zip")
        self.assertEqual(release.artifact_filename("OpenLocalASR", "0.15.0", "linux", "amd64",
            "container", ".tar.gz"), "OpenLocalASR_0.15.0_linux_amd64_docker.tar.gz")

    def test_native_payload_rejects_mislabeled_architecture(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "test-results") as tmp:
            header = bytearray(64)
            header[:6] = b"\x7fELF\x02\x01"
            header[18:20] = (62).to_bytes(2, "little")
            files = {
                "openlocalasr_wenet_native/provenance.json": json.dumps({
                    "revision": "d17059667d6afe0680d19b3a4948ab825ef25105",
                    "platform": {"os": "linux", "arch": "aarch64"},
                }).encode(),
                "openlocalasr_wenet_native/websocket_server_main": bytes(header),
                "openlocalasr_wenet_native/licenses/LICENSE": b"fixture license",
            }
            path = wheel(tmp, "openlocalasr_wenet_native", "0.0.0+d17059667d6a",
                         files, "py3-none-manylinux_2_36_aarch64")
            with self.assertRaisesRegex(ValueError, "architecture mismatch"):
                assets.native_asset(path, "linux", "arm64")
            header[18:20] = (183).to_bytes(2, "little")
            files["openlocalasr_wenet_native/websocket_server_main"] = bytes(header)
            wheel(tmp, "openlocalasr_wenet_native", "0.0.0+d17059667d6a",
                  files, "py3-none-manylinux_2_36_aarch64")
            self.assertEqual(assets.native_asset(path, "linux", "arm64")["architecture"], "arm64")

    def test_downloader_has_one_platform_launcher_and_one_authored_readme(self):
        (ROOT / "test-results").mkdir(exist_ok=True)
        for system in ("windows", "linux"):
            with self.subTest(system=system), tempfile.TemporaryDirectory(dir=ROOT / "test-results") as tmp:
                payload = Path(tmp) / "payload"
                (payload / "python").mkdir(parents=True)
                (payload / "wheels").mkdir()
                (payload / "LICENSE").write_text("license fixture")
                info = {"product": "OpenLocalASR", "purpose": "downloader", "engine": "none", "bundled_python": True}
                (payload / "deployment.json").write_text(json.dumps(info))
                native.downloader_layout(payload, system)
                launcher = "downloader.cmd" if system == "windows" else "downloader.sh"
                self.assertEqual({p.name for p in payload.iterdir()}, {launcher, "README.txt", "app"})
                self.assertEqual((payload / "README.txt").read_bytes(), (ROOT / "packaging/downloader/README.txt").read_bytes())
                archive = Path(tmp) / "candidate.zip"
                with zipfile.ZipFile(archive, "w") as z:
                    for path in payload.rglob("*"):
                        if path.is_file():
                            z.write(path, path.relative_to(payload))
                with zipfile.ZipFile(archive) as z:
                    self.assertEqual(release.native_metadata(z, "downloader-bundled-none-cpu", system), info)
                with zipfile.ZipFile(archive, "a") as z:
                    z.writestr("run.cmd", "unexpected service entry")
                with zipfile.ZipFile(archive) as z:
                    with self.assertRaisesRegex(ValueError, "expose only"):
                        release.native_metadata(z, "downloader-bundled-none-cpu", system)


if __name__ == "__main__":
    unittest.main()
