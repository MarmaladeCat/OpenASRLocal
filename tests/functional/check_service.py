"""Black-box startup/model-management journey against the actual service process."""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]


def main():
    results = ROOT / "test-results"
    results.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="functional-service-", dir=results) as temporary:
        directory = Path(temporary)
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]

        admin_token = ''
        def request(path, method="GET", body=None, key=None):
            message = Request(
                f"http://127.0.0.1:{port}" + path,
                method=method,
                data=None if body is None else json.dumps(body).encode(),
                headers={"Authorization": "Bearer " + (admin_token if key is None else key), "Content-Type": "application/json"},
            )
            try:
                response = urlopen(message, timeout=3)
            except HTTPError as error:
                response = error
            with response:
                return response.status, json.load(response)

        for iteration in range(2):
            with (directory / f"service-{iteration}.log").open("w+") as log:
                process = subprocess.Popen(
                    [
                        sys.executable,
                        "-m",
                        "openlocalasr",
                        "--host",
                        "127.0.0.1",
                        "--port",
                        str(port),
                        "--models-dir",
                        str(directory / "models"),
                        "--model",
                        "",
                    ],
                    cwd=ROOT,
                    env={
                        **os.environ,
                        "PYTHONPATH": str(ROOT / "src"),
                        "OPENLOCALASR_DATA": str(directory / "data"),
                    },
                    stdout=log,
                    stderr=log,
                )
                try:
                    deadline = time.monotonic() + 30
                    while True:
                        try:
                            status, health = request("/health")
                            assert status == 200 and health["service"] == "OpenLocalASR"
                            assert health["status"] != "ready", "Empty models must not claim ready"
                            break
                        except URLError:
                            if process.poll() is not None or time.monotonic() >= deadline:
                                raise RuntimeError("Service failed to become healthy") from None
                            time.sleep(0.1)
                    assert request("/v1/models", key="wrong")[0] == 401
                    if iteration == 0:
                        auth = request('/v1/admin/auth/status')[1]
                        assert auth['initialized'] is False
                        code, session = request('/v1/admin/auth/setup', 'POST', {
                            'password': 'functional-password-123', 'confirmPassword': 'functional-password-123',
                            'setupChallenge': auth['setupChallenge']})
                        assert code == 201
                    else:
                        assert request('/v1/admin/auth/status')[1]['initialized'] is True
                        assert request('/v1/config')[0] == 401, 'restart must invalidate sessions'
                        code, session = request('/v1/admin/auth/login', 'POST', {'password': 'functional-password-123'})
                        assert code == 200
                    admin_token = session['token']
                    status, catalog = request("/v1/models")
                    assert status == 200 and catalog["models"]
                    assert all(not model["installed"] for model in catalog["models"])
                    if iteration == 0:
                        assert request("/v1/deployments")[1] == {"deployments": []}
                        status, issued = request('/v1/keys', 'POST', {'name': 'Portal restart fixture'})
                        assert status == 201
                        client_key, key_id = issued['key'], issued['credential']['id']
                    else:
                        assert request('/v1/service', key=client_key)[0] == 200
                        assert request('/v1/config', key=client_key)[0] == 403
                        assert request('/v1/keys/' + key_id, 'DELETE')[0] == 200
                        assert request('/v1/service', key=client_key)[0] == 401
                        assert request("/v1/config")[1]["deployments"][0]["name"] == "persisted"
                        assert request("/v1/deployments/persisted", "DELETE")[0] == 200
                    assert request("/v1/deployments", "POST", {
                        "name": "test", "model": "whisper_small", "python": "arbitrary",
                    })[0] == 400
                    assert request("/v1/deployments", "POST", {
                        "name": "offline", "model": "whisper_small", "offline": True,
                    })[0] == 202
                    for _ in range(30):
                        deployment = request("/v1/deployments")[1]["deployments"][0]
                        if deployment["status"] == "error":
                            break
                        time.sleep(0.05)
                    assert deployment["status"] == "error"
                    assert deployment["capabilities"]["hotwords"] == "context_prompt"
                    assert request("/v1/deployments/offline", "DELETE")[0] == 200
                    assert request("/v1/deployments")[1] == {"deployments": []}
                    for method, path in (
                        ("PUT", "/v1/models/active"),
                        ("POST", "/v1/models/download"),
                    ):
                        status, error = request(path, method, {"model": "not-a-model"})
                        assert status == 400 and error["code"] == "INVALID_PARAMETER"
                    assert all(
                        not model["download"] for model in request("/v1/models")[1]["models"]
                    )
                    if iteration == 0:
                        assert request("/v1/deployments", "POST", {
                            "name": "persisted", "model": "whisper_small", "offline": True,
                            "hotwords": ["OpenLocalASR"],
                        })[0] == 202
                except BaseException:
                    log.seek(0)
                    print(log.read(), file=sys.stderr)
                    raise
                finally:
                    if os.name == "nt" and process.poll() is None:
                        # A Windows venv python.exe can be a redirector with a real
                        # Python child. Killing only the redirector leaves the HTTP
                        # server and its log handle alive, invalidating restart tests.
                        subprocess.run(
                            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                            check=True,
                            stdout=subprocess.DEVNULL,
                        )
                    elif process.poll() is None:
                        process.terminate()
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=5)
                    deadline = time.monotonic() + 5
                    while True:
                        with socket.socket() as probe:
                            closed = probe.connect_ex(("127.0.0.1", port)) != 0
                        if closed:
                            break
                        if time.monotonic() >= deadline:
                            raise RuntimeError("Service still accepts connections after shutdown")
                        time.sleep(0.05)
        print("PASS: actual service startup/restart, health, auth and empty-model management")


if __name__ == "__main__":
    main()
