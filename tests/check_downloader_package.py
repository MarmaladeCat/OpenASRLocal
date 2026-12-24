"""Exercise the actual downloader launcher after relocation, without source imports."""
import argparse
import hashlib
import io
import json
import os
import platform
import queue
import subprocess
import tarfile
import tempfile
import threading
import time
import zipfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit
from urllib.request import ProxyHandler, Request, build_opener
from uuid import uuid4

ROOT = Path(__file__).resolve().parent.parent


def exercise(bundle, results, bind_host="127.0.0.1", connect_host=None):
    launcher = bundle / ("downloader.cmd" if os.name == "nt" else "downloader.sh")
    environment = {**os.environ, "PYTHONPATH": str(results / "invalid-source"),
                   "PYTHONHOME": str(results / "invalid-python")}
    command = ([os.environ.get("COMSPEC", "cmd.exe"), "/d", "/c", "call", str(launcher)] if os.name == "nt"
               else ["sh", str(launcher)])
    # Exercise the actual packaged bootstrap with an offline probe in place of
    # its CLI. Linux's target below hides the host CA stores as well as Python.
    probe = (
        "import runpy,ssl; import openlocalasr.entrypoints.offline_cli as cli; "
        "cli.main=lambda args: print(ssl.create_default_context().cert_store_stats()['x509_ca']); "
        "runpy.run_path(" + repr(str(bundle / "app/launch.py")) + ",run_name='__main__')"
    )
    clean = {key: value for key, value in environment.items()
             if key not in {"PYTHONHOME", "PYTHONPATH", "SSL_CERT_FILE", "SSL_CERT_DIR"}}
    if os.name != "nt":
        clean["LD_LIBRARY_PATH"] = str(bundle / "app/python/lib")
    private_python = bundle / "app/python" / ("python.exe" if os.name == "nt" else "bin/python3.12")
    verified = subprocess.run([str(private_python), "-c", probe], env=clean, capture_output=True,
                              text=True, check=True, timeout=30)
    assert int(verified.stdout.strip()) > 0, "Packaged HTTPS has no trusted CA certificates"
    for arguments in (["--help"], ["web", "--help"], ["model", "--help"], ["bundle", "--help"]):
        help_result = subprocess.run([*command, *arguments], cwd=results, env=environment,
                                     capture_output=True, text=True, timeout=60, check=True)
        assert "usage:" in help_result.stdout
        if arguments in (["--help"], ["web", "--help"]):
            assert "--host" in help_result.stdout and "--port" in help_result.stdout
            assert "0.0.0.0" in help_result.stdout
    work = results / "download work"
    fixture = work / "models/whisper_small"
    fixture.mkdir(parents=True)
    for name in ("config.json", "tokenizer.json", "model.bin"):
        (fixture / name).write_bytes(b"package fixture, not inference weights")
    interrupted_id = uuid4().hex
    interrupted_task = work / "tasks" / interrupted_id
    stage = interrupted_task / ".openlocalasr-download-interrupted"
    stage.mkdir(parents=True)
    (stage / "partial.bin").write_bytes(b"interrupted fixture download")
    retained = interrupted_task / "retained.zip"
    retained.write_bytes(b"retained fixture export")
    record = work / "jobs" / (interrupted_id + ".json")
    record.parent.mkdir()
    plan_probe = (
        "import json,sys; from pathlib import Path; "
        "from openlocalasr.application.download_plan import make_plan; "
        "from openlocalasr.api.downloader import network_settings; "
        "print(json.dumps({'plan':make_plan({'models':['whisper_small'],"
        "'include_environments':False},Path(sys.argv[1])), 'network':network_settings({})}))"
    )
    prepared_fixture = subprocess.run([str(private_python), "-c", plan_probe, str(work / "models")],
                                      env=clean, capture_output=True, text=True, check=True, timeout=30)
    record.write_text(json.dumps({**json.loads(prepared_fixture.stdout),
                                 "id": interrupted_id, "kind": "download", "status": "running",
                                 "directory": str(interrupted_task), "export_directory": str(work / "exports"),
                                 "phase": "models", "state": "downloading", "item": "", "error": ""}),
                      encoding="utf-8")
    cache_before = {p.name: (p.stat().st_mtime_ns, hashlib.sha256(p.read_bytes()).hexdigest())
                    for p in fixture.iterdir()}
    command += ["--host", bind_host, "--port", "0", "--work-dir", str(work)]
    opener = build_opener(ProxyHandler({}))
    with (results / "stderr.log").open("w") as log:
        child = subprocess.Popen(command, cwd=results, env=environment, stdout=subprocess.PIPE,
                                 stderr=log, text=True)
        try:
            lines = queue.Queue()
            def consume():
                for line in child.stdout:
                    lines.put(line.strip())
            threading.Thread(target=consume, daemon=True).start()
            deadline = time.monotonic() + 120
            while True:
                line = lines.get(timeout=max(.1, deadline - time.monotonic()))
                if line.startswith("http"):
                    break
                if time.monotonic() >= deadline:
                    raise TimeoutError("Downloader URL not published")
            parsed = urlsplit(line)
            base = f"{parsed.scheme}://{connect_host}:{parsed.port}" if connect_host else f"{parsed.scheme}://{parsed.netloc}"
            if bind_host == "0.0.0.0":
                assert parsed.hostname == "127.0.0.1", "Wildcard bind must print a usable local URL"
            key = parse_qs(parsed.query)["key"][0]
            headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
            for route in ("/", "/app.js", "/style.css", "/connection.js", "/api/catalog", "/api/jobs"):
                try:
                    opener.open(base + route).close()
                    raise AssertionError("Downloader accepted unkeyed resource")
                except HTTPError as error:
                    assert error.code == 401
                with opener.open(Request(base + route, headers=headers), timeout=30) as response:
                    assert response.status == 200
                    if route == "/api/catalog":
                        catalog = json.load(response)
                        assert catalog["product_wheel_available"]
                        assert [m["id"] for m in catalog["models"] if m["title"].startswith("Qwen3-ASR 0.6B")] == [
                            "qwen3_asr_06b"]
                        assert [m["id"] for m in catalog["models"] if m["family"] == "qwen3_asr_17b"] == [
                            "qwen3_asr_1_7b"]
            with opener.open(Request(base + "/api/plan", headers=headers,
                             data=json.dumps({"models": ["whisper_small", "whisper_large_v3"]}).encode()), timeout=30) as response:
                groups = json.load(response)["environments"]
                assert len(groups) == 2 and all(g["recipe"]["device"] == "cuda" for g in groups)
            def request(route, body=None):
                with opener.open(Request(base + route, headers=headers,
                                         data=json.dumps(body).encode() if body is not None else None),
                                 timeout=30) as response:
                    return json.load(response)

            def wait_job(identifier):
                deadline = time.monotonic() + 120
                while time.monotonic() < deadline:
                    job = next(j for j in request("/api/jobs")["jobs"] if j["id"] == identifier)
                    if job["status"] in ("ready", "error", "cancelled"):
                        assert job["status"] == "ready", job
                        return job
                    time.sleep(.2)
                raise TimeoutError("Packaged child job did not complete")

            interrupted = next(j for j in request("/api/jobs")["jobs"] if j["id"] == interrupted_id)
            assert interrupted["status"] == "stopped"
            assert "export_path" not in interrupted
            assert json.loads(record.read_text(encoding="utf-8"))["status"] == "stopped"
            assert (stage / "partial.bin").read_bytes() == b"interrupted fixture download"
            assert retained.is_file()
            # Poll again before any control action: recovery must not resume itself.
            assert next(j for j in request("/api/jobs")["jobs"]
                        if j["id"] == interrupted_id)["status"] == "stopped"
            request("/api/jobs/" + interrupted_id + "/retry", {})
            resumed = wait_job(interrupted_id)
            assert resumed["id"] == interrupted_id
            resumed_path = work / "exports" / (interrupted_id + ".tar.bz2")
            assert resumed_path.is_file() and Path(resumed["export_path"]) == resumed_path.resolve()
            assert {p.name: (p.stat().st_mtime_ns, hashlib.sha256(p.read_bytes()).hexdigest())
                    for p in fixture.iterdir()} == cache_before
            assert retained.is_file()
            selection = {"models": ["whisper_small"], "include_environments": False}
            settings = request("/api/settings")
            settings.update(target="linux-arm64" if os.name == "nt" else "windows-amd64")
            settings["network"].update(connection="direct", proxy="")
            saved = request("/api/settings", settings)
            assert saved["target"]["os"] != ("win32" if os.name == "nt" else "linux")
            prepared = request("/api/preparations", {"selection": selection})
            assert "export_path" not in wait_job(prepared["id"])
            job = request("/api/jobs", {"selection": selection, "prepared_id": prepared["id"]})
            wait_job(job["id"])
            another = request("/api/jobs", {"selection": selection})
            finished = wait_job(another["id"])
            archive = Path(finished["export_path"])
            assert archive == Path(finished["export_directory"]) / finished["result"]["filename"]
            assert archive.stat().st_size == finished["result"]["bytes"]
            assert finished["verified_at"] and finished["verification"], finished
            assert all(item["state"] == "ready" for item in finished["verification"].values()), finished
            assert job["directory"] != another["directory"]
            assert job["plan"]["target"] == saved["target"]
            with opener.open(Request(base + "/api/jobs/" + job["id"] + "/export", headers=headers)) as response:
                exported = results / "fixture-export.tar.bz2"
                exported.write_bytes(response.read())
            with tarfile.open(exported, "r:bz2") as archive:
                members = archive.getmembers()
                assert members[0].name == "manifest.json"
                assert all(m.isfile() and not m.issparse() for m in members)
                names = [m.name for m in members]
                assert len(names) == len(set(names))
                content = {m.name: archive.extractfile(m).read() for m in members}
            manifest = json.loads(content["manifest.json"])
            assert set(content) == {"manifest.json", *manifest["files"]}
            assert any(n.endswith("/model.bin") for n in content)
            for name, metadata in manifest["files"].items():
                assert not Path(name).is_absolute() and ".." not in Path(name).parts
                assert len(content[name]) == metadata["size"]
                assert hashlib.sha256(content[name]).hexdigest() == metadata["sha256"]
            legacy = results / "legacy-fixture.zip"
            with zipfile.ZipFile(legacy, "w") as archive:
                for name, data in content.items():
                    archive.writestr(name, data)
            corrupt = results / "corrupt-fixture.tar.bz2"
            damaged = next(n for n in content if n.endswith("/model.bin"))
            with tarfile.open(corrupt, "w:bz2") as archive:
                for name, data in content.items():
                    if name == damaged:
                        data = bytes([data[0] ^ 1]) + data[1:]
                    member = tarfile.TarInfo(name)
                    member.size = len(data)
                    archive.addfile(member, io.BytesIO(data))
            import_probe = """
import json,sys
from pathlib import Path
from openlocalasr.storage.model_catalog import ModelDownloads
from openlocalasr.storage.offline_bundle import BundleStore
root, archive, legacy, corrupt = map(Path, sys.argv[1:])
store = BundleStore(root/'bundles', ModelDownloads(root/'models'))
first = store.import_bundle(archive)
assert first['models'][0]['status'] == 'imported', first
assert store.import_bundle(archive)['models'][0]['status'] == 'reused'
assert store.import_bundle(legacy)['models'][0]['status'] == 'reused'
bad = BundleStore(root/'rejected-bundles', ModelDownloads(root/'rejected-models'))
try:
    bad.import_bundle(corrupt)
except ValueError:
    assert not (root/'rejected-models/whisper_small').exists()
else:
    raise AssertionError('corrupt tar accepted')
print(json.dumps({'tar_import': first, 'repeat_and_legacy_zip': 'reused',
                  'corrupt_tar': 'rejected before publication'}))
"""
            imported = subprocess.run([str(private_python), "-c", import_probe, str(results / "import"),
                                       str(exported), str(legacy), str(corrupt)], env=clean,
                                      capture_output=True, text=True, check=True, timeout=60)
            (results / "import.json").write_text(imported.stdout)
            with opener.open(Request(base + "/api/quit", headers=headers, data=b"{}"), timeout=30) as response:
                assert response.status == 200
            assert child.wait(timeout=60) == 0
        finally:
            if child.poll() is None:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(child.pid), "/T", "/F"], check=True)
                else:
                    child.terminate()
                child.wait(timeout=60)
    (results / "checks.json").write_text(json.dumps({"status": "passed",
        "host_libc": platform.libc_ver(),
        "bind_host": bind_host, "connect_host": connect_host or "printed URL",
        "checks": ["platform-launcher", "relocated-space-path", "different-working-directory",
                    "cli-subcommands", "keyed-assets", "packaged-product-wheel", "cart-grouping",
                      "isolated-python-environment", "shared-code-child-preparation-export-fixture",
                      "single-submit-verification-export-fixture",
                       "explicit-foreign-target", "direct-mode", "independent-task-directories",
                        "restart-stopped-retains-cache", "same-id-manual-retry-reuses-cache",
                        "tar-manifest-members-hashes", "tar-import-and-legacy-zip-reuse",
                        "corrupt-tar-rejected-before-publication",
                        "trusted-HTTPS-without-host-CA-store", "clean-shutdown"]}, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path)
    parser.add_argument("--results", type=Path)
    parser.add_argument("--inside", action="store_true")
    parser.add_argument("--bind-host", default="127.0.0.1", help="Pass --host through the packaged launcher")
    parser.add_argument("--connect-host", help="Exercise HTTP via this address, e.g. a non-loopback interface")
    parser.add_argument("--host", action="store_true", help="Exercise Linux directly on the current host")
    parser.add_argument("--linux-image",
                        default="ubuntu:18.04@sha256:152dc042452c496007f07ca9127571cb9c29697f42acbfad72324b2bb2e43c98",
                        help="Minimal Linux acceptance image, independent of the build environment")
    parser.add_argument("--arch", choices=("amd64", "arm64"),
                        help="Require this Linux package architecture")
    args = parser.parse_args()
    if args.inside:
        exercise(Path("/relocated downloader"), Path("/state"), args.bind_host, args.connect_host)
        return
    if not args.package:
        parser.error("--package is required")
    results = (args.results or ROOT / "test-results" /
               ("downloader-package-" + time.strftime("%Y%m%dT%H%M%S") + "-" + uuid4().hex[:8])).resolve()
    results.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=results, prefix="unpack-") as tmp:
        bundle = Path(tmp) / "relocated downloader"
        bundle.mkdir()
        with zipfile.ZipFile(args.package) as archive:
            for entry in archive.infolist():
                target = bundle / entry.filename
                if not target.resolve().is_relative_to(bundle.resolve()):
                    raise ValueError("Unsafe archive path")
                archive.extract(entry, bundle)
                if target.is_file():
                    target.chmod((entry.external_attr >> 16) & 0o777 or 0o644)
        info = json.loads((bundle / "app/deployment.json").read_text())
        system, arch = info["platform"], info["architecture"]
        assert system in {"windows", "linux"}
        if args.arch:
            assert arch == args.arch
        launchers = {"downloader.cmd" if system == "windows" else "downloader.sh"}
        assert {p.name for p in bundle.iterdir()} == {*launchers, "README.txt", "app"}
        assert info["purpose"] == "downloader" and info["bundled_python"] and info["engine"] == "none"
        # Git may check out the README with CRLF. Preserve all other bytes, including the final newline.
        packaged = (bundle / "README.txt").read_bytes()
        expected = (ROOT / "packaging/downloader/README.txt").read_bytes()
        assert packaged.replace(b"\r\n", b"\n") == expected.replace(b"\r\n", b"\n"), "README.txt content mismatch"
        runtime = "app/python"
        assert not (bundle / "app/runtimes").exists()
        assert {(t["platform"], t["architecture"]) for t in info["native_environments"]} == {(system, arch)}
        if system == "windows":
            assert os.name == "nt"
            exercise(bundle, results, args.bind_host, args.connect_host)
        else:
            assert info["environment"]["host_baseline"] == "glibc 2.27 (Ubuntu 18.04) or newer"
            if args.host:
                exercise(bundle, results, args.bind_host, args.connect_host)
            else:
                check_container(bundle, results, arch, runtime, args.linux_image, args.bind_host, args.connect_host)
    (results / "candidate.json").write_text(json.dumps({"file": args.package.name,
        "sha256": hashlib.sha256(args.package.read_bytes()).hexdigest(), "platform": system,
        "architecture": arch, "test_host": "current" if args.host or system == "windows" else args.linux_image},
        indent=2))
    print("PASS downloader-only package:", results)


def check_container(bundle, results, arch, runtime, image, bind_host, connect_host):
    subprocess.run(["docker", "run", "--rm", "--platform", "linux/" + arch,
                    "--network", "none", "--user", f"{os.getuid()}:{os.getgid()}", "--tmpfs", "/usr/local:ro",
                    "--tmpfs", "/etc/ssl/certs:ro", "--tmpfs", "/usr/share/ca-certificates:ro",
                    "-v", f"{bundle}:/relocated downloader:ro", "-v", f"{results}:/state",
                    "-v", f"{Path(__file__).resolve()}:/check.py:ro",
                    "-e", "LD_LIBRARY_PATH=/relocated downloader/" + runtime + "/lib",
                    image, "/relocated downloader/" + runtime + "/bin/python3.12",
                    "/check.py", "--inside", "--bind-host", bind_host,
                    *(["--connect-host", connect_host] if connect_host else [])], check=True)


if __name__ == "__main__":
    main()
