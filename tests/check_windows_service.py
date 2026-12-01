"""Actual SCM acceptance; optional packaged runtime and real CPU/CUDA HTTP/WS recognition."""

import argparse
import asyncio
import base64
import ctypes
import hashlib
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import time
import uuid
import wave
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path)
    parser.add_argument("--model")
    parser.add_argument("--models-dir", type=Path)
    parser.add_argument("--audio", type=Path)
    parser.add_argument("--device", default="cpu", help="Replica device: cpu or cuda:0")
    parser.add_argument("--engine-python", type=Path, help="Product-owned inference interpreter")
    parser.add_argument("--expect", help="Known phrase required in both real recognition paths")
    parser.add_argument("--runtime-install", choices=("funasr", "whisper", "sherpa", "qwen"))
    parser.add_argument("--ui", action="store_true", help="Run prepared product Playwright checks against SCM")
    parser.add_argument("--node", default="node", help="Node executable for optional browser checks")
    parser.add_argument("--elevated-output", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if os.name != "nt":
        parser.error("requires elevated Windows")
    if args.model and not (args.models_dir and args.audio):
        parser.error("--model requires --models-dir and --audio")
    if args.engine_python and args.runtime_install:
        parser.error("choose --engine-python or --runtime-install")
    if args.device != "cpu" and (not args.model or args.runtime_install):
        parser.error("CUDA requires --model and a prepared engine, not CPU runtime installation")
    import win32api
    import win32event
    import win32process
    import win32service
    import win32serviceutil
    from win32com.client import GetObject
    from win32com.shell import shell, shellcon

    if not shell.IsUserAnAdmin():
        assert not args.elevated_output, "elevation did not produce an administrator token"
        if not args.package:
            subprocess.run([sys.executable, "-m", "pip", "install", "--no-deps", str(ROOT)], check=True)
        output = ROOT / "test-results" / ("service-elevated-" + uuid.uuid4().hex[:10] + ".log")
        output.parent.mkdir(exist_ok=True)
        process = shell.ShellExecuteEx(
            fMask=shellcon.SEE_MASK_NOCLOSEPROCESS, lpVerb="runas", lpFile=sys.executable,
            lpParameters=subprocess.list2cmdline([str(Path(__file__).absolute()), *sys.argv[1:],
                                                  "--node", shutil.which(args.node) or args.node,
                                                  "--elevated-output", str(output)]), lpDirectory=str(ROOT))
        try:
            assert win32event.WaitForSingleObject(process["hProcess"], 1800000) == win32event.WAIT_OBJECT_0
            code = win32process.GetExitCodeProcess(process["hProcess"])
            print(output.read_text(encoding="utf-8", errors="replace") if output.exists() else "No elevated test output")
            raise SystemExit(code)
        finally:
            win32api.CloseHandle(process["hProcess"])
    if args.elevated_output:
        import msvcrt
        log = args.elevated_output.open("w", encoding="utf-8", buffering=1)
        os.dup2(log.fileno(), 1)
        os.dup2(log.fileno(), 2)
        win32api.SetStdHandle(-11, msvcrt.get_osfhandle(1))
        win32api.SetStdHandle(-12, msvcrt.get_osfhandle(2))
        sys.stdout = sys.stderr = log
    os.environ["PYTHONUTF8"] = "1"
    os.environ["PYTHONIOENCODING"] = "utf-8"

    root = ROOT / "test-results" / ("windows-service-" + uuid.uuid4().hex[:10])
    root.mkdir(parents=True)
    python = Path(sys.executable)
    wheelhouse = None
    if args.package:
        bundle = root / "relocated package"
        if args.package.suffix.lower() != ".msi":
            parser.error("--package requires the Windows MSI")
        # MSI property values need MSI quoting, rather than CRT whole-argument quoting.
        result = subprocess.run(
            f'msiexec.exe /a "{args.package.resolve()}" /qn /norestart '
            f'TARGETDIR="{bundle.resolve()}" /l*v! "{root / "extract.log"}"', timeout=600)
        assert result.returncode in (0, 3010)
        candidates = list(bundle.rglob("deployment.json"))
        assert len(candidates) == 1
        bundle = candidates[0].parent
        python = bundle / "python/python.exe"
        assert python.is_file(), "requires bundled Windows MSI"
        wheelhouse = bundle / "wheels"
    elif not args.elevated_output:
        subprocess.run([sys.executable, "-m", "pip", "install", "--no-deps", str(ROOT)], check=True)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    name = "OpenLocalASRTest_" + uuid.uuid4().hex[:10]
    password, admin_token, recognition_key = "isolated-service-password", "", ""
    env = {"OPENLOCALASR_DATA": str(root / "data"),
           "OPENLOCALASR_MODELS_DIR": str(args.models_dir.absolute() if args.models_dir else root / "models"),
           "OPENLOCALASR_PORT": str(port), "OPENLOCALASR_MODEL": "", "OPENLOCALASR_PUNCTUATION": "off"}
    if wheelhouse:
        env["OPENLOCALASR_WHEELHOUSE"] = str(wheelhouse)
    if args.engine_python:
        env["OPENLOCALASR_INFERENCE_PYTHON"] = str(args.engine_python.resolve())
    config = root / "host.json"
    config.write_text(json.dumps({"environment": env}), encoding="utf-8")
    command = [str(python), "-m", "openlocalasr.entrypoints.windows_service"]
    report = {"checks": [], "package": str(args.package) if args.package else None,
              "platform": platform.platform(), "python": platform.python_version(),
              "device": args.device, "recognitions": []}
    if args.package:
        with args.package.open("rb") as stream:
            report["package_sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
    if args.audio:
        report["audio_sha256"] = hashlib.sha256(args.audio.read_bytes()).hexdigest()

    def control(action, *extra):
        subprocess.run([*command, action, "--name", name, *extra], check=True, timeout=150)

    def request(path, method="GET", body=None, key=None):
        message = Request(f"http://127.0.0.1:{port}" + path, method=method,
                          data=json.dumps(body).encode() if body is not None else None,
                           headers={"Authorization": "Bearer " + (admin_token if key is None else key), "Content-Type": "application/json"})
        with urlopen(message, timeout=300) as response:
            return json.load(response)

    def login():
        nonlocal admin_token
        admin_token = request('/v1/admin/auth/login', 'POST', {'password': password})['token']

    def wait_ready():
        deadline = time.monotonic() + 600
        while True:
            service = request("/v1/service")
            assert service["status"] != "error", request("/v1/deployments")
            if service["status"] == "ready":
                deployments = request('/v1/deployments')['deployments']
                real = next(item for item in deployments if item['name'] == 'real')
                assert all(item['benchmark']['status'] == 'ready' for item in real['replicas'])
                return service
            assert time.monotonic() < deadline, service
            time.sleep(.5)

    def service_pid():
        scm = win32service.OpenSCManager(None, None, win32service.SC_MANAGER_CONNECT)
        handle = win32service.OpenService(scm, name, win32service.SERVICE_QUERY_STATUS)
        try:
            return win32service.QueryServiceStatusEx(handle)["ProcessId"]
        finally:
            win32service.CloseServiceHandle(handle)
            win32service.CloseServiceHandle(scm)

    def process_handles():
        processes = [(int(p.ProcessId), int(p.ParentProcessId)) for p in
                     GetObject("winmgmts:").ExecQuery("SELECT ProcessId, ParentProcessId FROM Win32_Process")]
        owned = {service_pid()}
        while True:
            expanded = owned | {pid for pid, parent in processes if parent in owned}
            if expanded == owned:
                break
            owned = expanded
        return [win32api.OpenProcess(0x100001, False, pid) for pid in owned]

    def assert_reaped(handles):
        orphan = False
        try:
            for handle in handles:
                if win32event.WaitForSingleObject(handle, 15000) != win32event.WAIT_OBJECT_0:
                    orphan = True
                    win32process.TerminateProcess(handle, 98)
                    win32event.WaitForSingleObject(handle, 5000)
            assert not orphan, "orphan service process (test fixture reclaimed it)"
        finally:
            for handle in handles:
                win32api.CloseHandle(handle)

    async def recognize(service):
        import aiohttp
        audio = args.audio.read_bytes()
        result = request("/api/v1/services/aigc/multimodal-generation/generation", "POST", {
            "expected_revision": service["active"]["revision"], "parameters": {"format": "wav"},
            "input": {"messages": [{"role": "user", "content": [{"input_audio": {
                 "data": "data:audio/wav;base64," + base64.b64encode(audio).decode()}}]}]}}, key=recognition_key)
        assert result["output"]["text"].strip(), result
        with wave.open(str(args.audio), "rb") as wav:
            assert (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) == (1, 2, 16000)
            pcm = wav.readframes(wav.getnframes())
        async with aiohttp.ClientSession(headers={"Authorization": "Bearer " + recognition_key}) as client:
            async with client.ws_connect(f"http://127.0.0.1:{port}/api-ws/v1/inference") as ws:
                task = str(uuid.uuid4())
                await ws.send_json({"header": {"action": "run-task", "task_id": task, "streaming": "duplex"},
                                   "payload": {"task_group": "audio", "task": "asr", "function": "recognition",
                                               "expected_revision": service["active"]["revision"],
                                               "parameters": {"format": "pcm", "sample_rate": 16000}}})
                assert (await ws.receive_json())["header"]["event"] == "task-started"
                for offset in range(0, len(pcm), 6400):
                    await ws.send_bytes(pcm[offset:offset + 6400])
                await ws.send_json({"header": {"action": "finish-task", "task_id": task}})
                finals = []
                while True:
                    event = await ws.receive_json(timeout=300)
                    kind = event["header"]["event"]
                    assert kind != "task-failed", event
                    if kind == "task-finished":
                        break
                    if kind == "result-generated" and event["payload"]["output"]["sentence"]["sentence_end"]:
                        finals.append(event["payload"]["output"]["sentence"]["text"])
                assert "".join(finals).strip()
                if args.expect:
                    def normalized(text):
                        return "".join(c for c in text.casefold() if c.isalnum())
                    expected = normalized(args.expect)
                    assert expected and all(expected in normalized(text) for text in
                                            (result["output"]["text"], "".join(finals)))
                report["recognitions"].append({"service": service, "file": result,
                                               "realtime": finals,
                                               "deployments": request("/v1/deployments")})

    installed = False
    try:
        control("install", "--config", str(config))
        installed = True
        control("start")
        scm = win32service.OpenSCManager(None, None, win32service.SC_MANAGER_CONNECT)
        handle = win32service.OpenService(scm, name, win32service.SERVICE_QUERY_STATUS | win32service.SERVICE_QUERY_CONFIG)
        try:
            state = win32service.QueryServiceStatusEx(handle)
            session = ctypes.c_ulong()
            assert ctypes.windll.kernel32.ProcessIdToSessionId(state["ProcessId"], ctypes.byref(session))
            assert session.value == 0
            assert win32service.QueryServiceConfig(handle)[1] == win32service.SERVICE_AUTO_START
            report["session"] = 0
        finally:
            win32service.CloseServiceHandle(handle)
            win32service.CloseServiceHandle(scm)
        status = request('/v1/admin/auth/status')
        assert status['initialized'] is False
        admin_token = request('/v1/admin/auth/setup', 'POST', {'password': password,
            'confirmPassword': password, 'setupChallenge': status['setupChallenge']})['token']
        recognition_key = request('/v1/keys', 'POST', {'name': 'SCM recognition'})['key']
        assert request("/v1/service")["status"] == "unconfigured"
        for path in ("/v1/service", "/v1/models", "/v1/devices", "/v1/runtimes", "/v1/config"):
            request(path)
        with urlopen(f"http://127.0.0.1:{port}/admin") as response:
            assert b"deploymentForm" in response.read()
        try:
            request("/v1/service", key="wrong")
            raise AssertionError("wrong key accepted")
        except HTTPError as error:
            assert error.code == 401
        request("/v1/deployments", "POST", {"name": "saved", "model": "whisper_small", "offline": True})
        control("restart")
        login()
        assert request("/v1/config")["deployments"][0]["name"] == "saved"
        request("/v1/deployments/saved", "DELETE")
        report["checks"] += ["scm-session-zero", "auto-start-config", "admin-assets", "auth", "public-management", "restart-persistence"]
        if args.ui:
            subprocess.run([args.node, "tests/check_admin.cjs"], cwd=ROOT, check=True, timeout=120,
                           env={**os.environ, "OPENLOCALASR_TEST_URL": f"http://127.0.0.1:{port}",
                                 "OPENLOCALASR_TEST_PASSWORD": password})
            password = 'changed-browser-password'
            login()
            report["checks"].append("scm-bilingual-browser-management")
        if args.runtime_install:
            request("/v1/runtimes", "POST", {"engine": args.runtime_install, "device": "cpu", "offline": True})
            deadline = time.monotonic() + 900
            while True:
                job = request("/v1/runtimes")["jobs"][-1]
                if job["status"] != "installing":
                    assert job["status"] == "ready", job
                    break
                assert time.monotonic() < deadline, job
                time.sleep(1)
            runtime = args.runtime_install + "-cpu"
            assert request(f"/v1/runtimes/{runtime}/check", "POST", {})["check"]["imports"]
            report["checks"].append("offline-managed-runtime")
        if args.model:
            request("/v1/deployments", "POST", {"name": "real", "model": args.model, "offline": True,
                    "devices": [args.device],
                    "runtime": args.runtime_install + "-cpu" if args.runtime_install else ""})
            before = wait_ready()
            replicas = request("/v1/deployments")["deployments"]
            real = next(item for item in replicas if item["name"] == "real")
            assert [item["device"] for item in real["replicas"]] == [args.device], real
            asyncio.run(recognize(before))
            control("restart")
            login()
            after = wait_ready()
            assert after["active"]["revision"] != before["active"]["revision"]
            asyncio.run(recognize(after))
            report["checks"].append("real-" + args.device + "-http-ws-before-after-restart")
        handles = process_handles()
        if args.model:
            assert len(handles) >= 2, "expected a real inference worker"
        process = win32api.OpenProcess(1, False, service_pid())
        try:
            win32process.TerminateProcess(process, 99)
        finally:
            win32api.CloseHandle(process)
        assert_reaped(handles)
        win32serviceutil.WaitForServiceStatus(name, win32service.SERVICE_STOPPED, 15)
        control("start")
        login()
        if args.model:
            asyncio.run(recognize(wait_ready()))
        else:
            assert request("/health")["service"] == "OpenLocalASR"
        report["checks"].append("crash-reaps-process-tree-and-recovers")
        handles = process_handles()
        control("stop")
        assert_reaped(handles)
        with socket.socket() as sock:
            assert sock.connect_ex(("127.0.0.1", port)) != 0
        assert "Service cleanup completed" in (root / "data/service.log").read_text(encoding="utf-8")
        with socket.socket() as occupied:
            occupied.bind(("127.0.0.1", port))
            occupied.listen()
            failed = subprocess.run([*command, "start", "--name", name], timeout=90)
            assert failed.returncode != 0
            assert win32serviceutil.QueryServiceStatus(name)[1] == win32service.SERVICE_STOPPED
        report["checks"].append("occupied-port-start-fails")
        control("remove")
        installed = False
        assert (root / "data/service.json").exists()
        report["checks"] += ["graceful-stop", "port-released", "uninstall-keeps-data"]
        report["status"] = "passed"
    finally:
        if installed:
            control("remove")
        if sys.exc_info()[0] and (root / "data/service.log").exists():
            print((root / "data/service.log").read_text(encoding="utf-8")[-16000:])
        report.setdefault("status", "failed")
        (root / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=2))
        print("Report:", root / "report.json")


if __name__ == "__main__":
    main()
