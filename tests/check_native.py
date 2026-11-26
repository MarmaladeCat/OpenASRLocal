"""Linux bundled ZIP acceptance with hidden system Python and optional real Qwen inference."""

import argparse
import asyncio
import base64
import json
import os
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
                   "OPENLOCALASR_MODELS_DIR": "/models", "OPENLOCALASR_MODEL": ""}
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
            for _ in range(100):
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
            for asset, marker in [('app.js', 'modelControls'), ('style.css', 'data-theme')]:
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
        bundle = Path(temporary)
        with zipfile.ZipFile(args.package) as archive:
            for entry in archive.infolist():
                target = bundle / entry.filename
                if not target.resolve().is_relative_to(bundle.resolve()):
                    raise ValueError("unsafe package path")
                archive.extract(entry, bundle)
                if target.is_file():
                    target.chmod((entry.external_attr >> 16) & 0o777 or 0o644)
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
        command += ["python:3.12.10-slim-bookworm", "/bundle/python/bin/python3.12", "/check.py", "--inside",
                    *(["--model", args.model] if args.model else []),
                    *(["--runtime-install"] if args.runtime_install else [])]
        subprocess.run(command, check=True)
    print("Acceptance report:", results / "report.json")


if __name__ == "__main__":
    main()
