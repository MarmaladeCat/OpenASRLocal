"""Linux DEB payload acceptance with hidden system Python and optional real Qwen inference."""

import argparse
import asyncio
import base64
import json
import os
import shutil
import subprocess
import tempfile
import time
import uuid
import wave
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


async def inside(args):
    import aiohttp

    base, password = "http://127.0.0.1:10095", "native-fixture-password"
    environment = {**os.environ, "OPENLOCALASR_DATA": "/state/data",
                   "OPENLOCALASR_MODELS_DIR": "/models", "OPENLOCALASR_MODEL": "",
                   "OPENLOCALASR_WHEELHOUSE": "/bundle/wheels"}
    downloader_command = ["/bundle/python/bin/python3.12", "-B", "-m", "openlocalasr.entrypoints.offline_cli"]
    process = None
    log = open("/state/service.log", "ab")
    report = {"system_python_hidden": not Path("/usr/local/bin/python").exists(), "checks": []}
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=300)) as client:
        async def request(path, method="GET", body=None, headers=None):
            async with client.request(method, base + path, json=body, headers=headers) as response:
                value = await response.json()
                assert response.status < 300, (response.status, value)
                return value

        async def start():
            child = subprocess.Popen(["sh", "/bundle/run.sh", "--punctuation", "off"],
                                     env=environment, stdout=log, stderr=log)
            deadline = time.monotonic() + args.startup_timeout
            while time.monotonic() < deadline:
                assert child.poll() is None, "service exited"
                try:
                    await request("/health")
                    return child
                except aiohttp.ClientError:
                    await asyncio.sleep(.1)
            child.terminate()
            child.wait(timeout=10)
            raise RuntimeError("service startup timed out")

        try:
            process = await start()
            status = await request('/v1/admin/auth/status')
            assert status['initialized'] is False
            session = await request('/v1/admin/auth/setup', 'POST', {
                'password': password, 'confirmPassword': password, 'setupChallenge': status['setupChallenge']})
            client.headers['Authorization'] = 'Bearer ' + session['token']
            async with client.get(base + "/admin") as response:
                assert response.status == 200 and "deploymentForm" in await response.text()
            async with client.get(base + "/settings") as response:
                assert response.status == 200 and 'id="admin-nav"' in await response.text()
            for asset, marker in [('app.js', 'renderDeployments'), ('style.css', 'data-theme'),
                                  ('connection.js', 'pageConnection')]:
                async with client.get(base + '/admin/' + asset) as response:
                    assert response.status == 200 and marker in await response.text()
            async with client.get(base + "/v1/config", headers={"Authorization": "Bearer wrong"}) as response:
                assert response.status == 401
            issued = await request('/v1/keys', 'POST', {'name': 'Portal native fixture'})
            recognition_headers = {'Authorization': 'Bearer ' + issued['key']}
            key_path = '/v1/keys/' + issued['credential']['id']
            await request("/v1/deployments", "POST", {"name": "saved", "model": "whisper_small", "offline": True, "runtime": "auto"})
            process.terminate()
            process.wait(timeout=15)
            process = await start()
            async with client.get(base + '/v1/config') as response:
                assert response.status == 401
            session = await request('/v1/admin/auth/login', 'POST', {'password': password})
            client.headers['Authorization'] = 'Bearer ' + session['token']
            reference = await request('/v1/benchmarks/reference')
            from importlib.resources import files
            packaged = json.loads(files("openlocalasr.domain").joinpath("benchmark_reference.json").read_text())
            packaged['asr'] = [row for row in packaged['asr'] if row[0] != 'qwen3_asr_0_6b']
            assert reference == packaged
            assert reference['asr'] and reference['online'] and reference['manifest_sha256']
            assert (await request("/v1/config"))["deployments"][0]["name"] == "saved"
            async with client.get(base + '/v1/service', headers=recognition_headers) as response:
                assert response.status == 200
            async with client.get(base + '/v1/keys', headers=recognition_headers) as response:
                assert response.status == 403
            await request(key_path, 'PATCH', {'enabled': False})
            async with client.get(base + '/v1/service', headers=recognition_headers) as response:
                assert response.status == 401
            await request(key_path, 'PATCH', {'enabled': True})
            await request(key_path, 'DELETE')
            async with client.get(base + '/v1/service', headers=recognition_headers) as response:
                assert response.status == 401
            await request("/v1/deployments/saved", "DELETE")
            report["checks"] += ["relocated-readonly-bundle", "assets", "browser-setup-login", "config-restart", "key-lifecycle-restart", "reference-results", "graceful-stop"]
            subprocess.run([*downloader_command, "--help"], env=environment, check=True,
                           stdout=log, stderr=log)
            report["checks"].append("packaged-downloader-private-python")
            downloader = await asyncio.create_subprocess_exec(
                *downloader_command, "--port", "0", "--work-dir", "/state/web-downloader",
                env=environment, stdout=asyncio.subprocess.PIPE, stderr=log)
            try:
                await asyncio.wait_for(downloader.stdout.readline(), args.startup_timeout)
                keyed_url = (await asyncio.wait_for(downloader.stdout.readline(), args.startup_timeout)).decode().strip()
                from urllib.parse import parse_qs, urlsplit
                parsed = urlsplit(keyed_url)
                download_base = f"{parsed.scheme}://{parsed.netloc}"
                download_headers = {"Authorization": "Bearer " + parse_qs(parsed.query)["key"][0]}
                for route in ("/", "/app.js", "/style.css", "/connection.js", "/api/catalog", "/api/jobs"):
                    async with client.get(download_base + route) as response:
                        assert response.status == 401
                    async with client.get(download_base + route, headers=download_headers) as response:
                        assert response.status == 200
                        if route == "/api/catalog":
                            assert (await response.json())["product_wheel_available"]
                async with client.post(download_base + "/api/plan", headers=download_headers,
                                       json={"models": ["whisper_small", "whisper_large_v3"]}) as response:
                    plan = await response.json()
                    assert response.status == 200 and len(plan["environments"]) == 2, plan
                    assert all(g["recipe"]["device"] == "cuda" for g in plan["environments"])
                async with client.post(download_base + "/api/quit", headers=download_headers,
                                       json={}) as response:
                    assert response.status == 200
                assert await asyncio.wait_for(downloader.wait(), 10) == 0
                report["checks"].append("packaged-keyed-webui-assets-cart-shutdown")
            finally:
                if downloader.returncode is None:
                    downloader.terminate()
                    await downloader.wait()
            if not args.model:
                # Real file transfer and pip/venv, with deliberately non-inference fixture weights/module.
                from openlocalasr.domain.model_registry import load_catalog
                from openlocalasr.storage.offline_bundle import create_collection, target_platform
                source = Path("/state/offline-source/whisper_small")
                source.mkdir(parents=True)
                for name in ("config.json", "tokenizer.json", "model.bin"):
                    (source / name).write_text("native transfer fixture, not a real model")
                archive = Path("/state/model-fixture.zip")
                subprocess.run([*downloader_command, "bundle", "--model", "whisper_small",
                                "--models-dir", str(source.parent), "--local-only", "--work-dir",
                                "/state/download-work", "--output", str(archive)],
                               env=environment, check=True, stdout=log, stderr=log)

                async def import_archive(path):
                    with path.open("rb") as body:
                        async with client.post(base + "/v1/offline/packages", data=body,
                                               headers={"Content-Type": "application/zip"}) as response:
                            job = await response.json()
                            assert response.status == 202, job
                    deadline = time.monotonic() + 60
                    result = job
                    while True:
                        remaining = deadline - time.monotonic()
                        assert remaining > 0, ("import timed out", result)
                        try:
                            state = await asyncio.wait_for(request("/v1/offline/packages"), remaining)
                        except asyncio.TimeoutError as error:
                            raise AssertionError(("import timed out", result)) from error
                        result = next(j for j in state["jobs"] if j["id"] == job["id"])
                        if result["status"] == "ready":
                            return result
                        assert result["status"] != "error", result
                        assert result["status"] in {"verifying", "importing"}, result
                        assert time.monotonic() < deadline, ("import timed out", result)
                        await asyncio.sleep(.1)

                await import_archive(archive)
                assert (await import_archive(archive))["result"]["models"][0]["status"] == "reused"
                assert next(m for m in (await request("/v1/models/refresh", "POST"))["models"]
                            if m["name"] == "whisper_small")["installed"]
                payload = Path("/state/dependency-payload")
                wheels = payload / "wheels"
                shutil.copytree("/bundle/wheels", wheels)
                # The bundled product wheel and control dependencies are genuine; this engine module is a fixture.
                with zipfile.ZipFile(wheels / "faster_whisper-1.2.1-py3-none-any.whl", "w") as wheel:
                    info = "faster_whisper-1.2.1.dist-info"
                    wheel.writestr("faster_whisper/__init__.py", "# native fixture only\n")
                    if not list(wheels.glob("numpy-*.whl")):
                        wheel.writestr("numpy/__init__.py", "# native fixture only\n")
                    wheel.writestr(info + "/METADATA", "Metadata-Version: 2.1\nName: faster-whisper\nVersion: 1.2.1\n")
                    wheel.writestr(info + "/WHEEL", "Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
                    wheel.writestr(info + "/RECORD", "")
                dependency_archive = Path("/state/dependency-fixture.zip")
                shutil.copytree(source, payload / "models" / source.name)
                catalog = load_catalog("/models")
                spec = catalog[source.name]
                models = [{"id": source.name, "runtime": spec.runtime, "repository": spec.repository,
                           "revision": spec.revision}]
                create_collection(payload, dependency_archive, models, catalog, [{
                    "model": source.name,
                    "recipe": {"engine": "whisper", "device": "cpu", "requirements": [], "constraints": []},
                    "target": target_platform(), "wheels": ["wheels/" + p.name for p in wheels.glob("*.whl")]}])
                installed = await import_archive(dependency_archive)
                runtime = installed["result"]["environment"]["name"]
                assert installed["result"]["runtimes"][0]["name"] == runtime
                assert installed["result"]["runtimes"][0]["status"] == "ready"
                await request(f"/v1/offline/environments/{runtime}/install", "POST")
                deadline = time.monotonic() + 300
                while True:
                    state = await request("/v1/runtimes")
                    job = next(j for j in state["jobs"] if j["name"] == runtime)
                    if job["status"] != "installing":
                        assert job["status"] == "ready", job
                        break
                    assert time.monotonic() < deadline, "offline fixture install timed out"
                    await asyncio.sleep(.2)
                report["checks"] += ["offline-model-export-import-reuse", "offline-fingerprint-venv-fixture"]
            if args.runtime_install:
                await request("/v1/runtimes", "POST", {"engine": "qwen", "device": "cpu", "offline": True})
                deadline = time.monotonic() + 300
                while True:
                    state = await request("/v1/runtimes")
                    job = state["jobs"][0]
                    if job["status"] != "installing":
                        assert job["status"] == "ready", job
                        break
                    assert time.monotonic() < deadline, "runtime install deadline"
                    await asyncio.sleep(.5)
                checked = await request("/v1/runtimes/qwen-cpu/check", "POST", {})
                assert checked["check"]["imports"] and checked["check"]["device_available"]
                report["checks"].append("offline-managed-qwen-install-and-check")
            if args.model:
                real_key = await request('/v1/keys', 'POST', {'name': 'Real inference fixture'})
                real_headers = {'Authorization': 'Bearer ' + real_key['key']}
                await request("/v1/deployments", "POST", {"name": "real", "model": args.model,
                    "offline": True, "runtime": "qwen-cpu" if args.runtime_install else ""})
                deadline = time.monotonic() + 300
                while True:
                    deployed = (await request("/v1/deployments"))["deployments"][0]
                    assert deployed["status"] != "error", deployed
                    if deployed["status"] == "ready":
                        break
                    assert time.monotonic() < deadline, "model load deadline"
                    await asyncio.sleep(.2)
                audio = Path("/audio.wav").read_bytes()
                result = await request("/api/v1/services/aigc/multimodal-generation/generation", "POST", {
                    "model": "real", "parameters": {"format": "wav", "hotwords": ["开放语音"]},
                    "input": {"messages": [{"role": "user", "content": [{"input_audio": {
                        "data": "data:audio/wav;base64," + base64.b64encode(audio).decode()}}]}]}}, headers=real_headers)
                assert result["output"]["text"].strip(), result
                report["file"] = result
                with wave.open("/audio.wav", "rb") as wav:
                    pcm = wav.readframes(wav.getnframes())
                async with client.ws_connect(base + "/api-ws/v1/inference", headers=real_headers) as ws:
                    task = str(uuid.uuid4())
                    await ws.send_json({"header": {"action": "run-task", "task_id": task, "streaming": "duplex"},
                        "payload": {"task_group": "audio", "task": "asr", "function": "recognition", "model": "real",
                                    "parameters": {"format": "pcm", "sample_rate": 16000, "hotwords": ["开放语音"]}}})
                    assert (await ws.receive_json())["header"]["event"] == "task-started"
                    for offset in range(0, len(pcm), 6400):
                        await ws.send_bytes(pcm[offset:offset + 6400])
                    await ws.send_json({"header": {"action": "finish-task", "task_id": task}})
                    finals = []
                    while True:
                        event = await ws.receive_json(timeout=120)
                        kind = event["header"]["event"]
                        assert kind != "task-failed", event
                        if kind == "task-finished":
                            break
                        if kind == "result-generated" and event["payload"]["output"]["sentence"]["sentence_end"]:
                            finals.append(event["payload"]["output"]["sentence"]["text"])
                    assert "".join(finals).strip()
                    report["realtime"] = finals
                report["checks"].append("real-cpu-http-ws-smoke")
        finally:
            if process and process.poll() is None:
                process.terminate()
                process.wait(timeout=15)
            log.close()
    Path("/state/report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps(report, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path)
    parser.add_argument("--model", default="")
    parser.add_argument("--runtime-install", action="store_true")
    parser.add_argument("--inside", action="store_true")
    parser.add_argument("--startup-timeout", type=float, default=10,
                        help="Startup allowance in seconds; use 120 under ARM64 emulation")
    args = parser.parse_args()
    if args.inside:
        asyncio.run(inside(args))
        return
    if not args.package:
        parser.error("--package is required")
    cache = ROOT / ".cache/native-acceptance"
    cache.mkdir(parents=True, exist_ok=True)
    results = ROOT / "test-results" / ("native-" + time.strftime("%Y%m%dT%H%M%S"))
    results.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=cache) as temporary:
        subprocess.run(["dpkg-deb", "-x", str(args.package.resolve()), temporary], check=True)
        bundle = Path(temporary) / "opt/openlocalasr"
        manifest = json.loads((bundle / "deployment.json").read_text())
        if manifest["platform"] != "linux" or not manifest["bundled_python"]:
            raise ValueError("acceptance requires a Linux bundled-Python package")
        command = ["docker", "run", "--rm", "--platform", "linux/" + manifest["architecture"],
                   "--network", "none", "--user", f"{os.getuid()}:{os.getgid()}",
                   "--tmpfs", "/usr/local:ro", "-v", f"{bundle}:/bundle:ro", "-v", f"{results}:/state",
                   "-v", f"{Path(__file__).resolve()}:/check.py:ro", "-e", "LD_LIBRARY_PATH=/bundle/python/lib"]
        if args.model:
            command += ["-v", f"{ROOT / 'test-results/engines/models'}:/models:ro",
                        "-v", f"{ROOT / 'test-results/engines/0.wav'}:/audio.wav:ro"]
        else:
            command += ["--tmpfs", "/models:mode=1777"]
        command += ["openlocalasr-native:py3.12.10-" + manifest["architecture"],
                    "/bundle/python/bin/python3.12", "/check.py", "--inside",
                    "--startup-timeout", str(args.startup_timeout),
                    *(["--model", args.model] if args.model else []),
                    *(["--runtime-install"] if args.runtime_install else [])]
        subprocess.run(command, check=True)
    print("Acceptance report:", results / "report.json")


if __name__ == "__main__":
    main()
