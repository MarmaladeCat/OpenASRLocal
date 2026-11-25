"""Linux acceptance: fresh service, manual model switches and real concurrent HTTP/WS audio."""

import argparse
import asyncio
import contextlib
import json
import os
import secrets
import socket
import sys
import time
import uuid
from pathlib import Path

from aiohttp import ClientSession


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


async def wait_state(client, url, wanted, *, idle=False):
    deadline = time.monotonic() + 400
    while time.monotonic() < deadline:
        async with client.get(url + "/v1/models") as response:
            response.raise_for_status()
            state = await response.json()
        if state["status"] == wanted and (not idle or not state["sessions"]):
            return state
        if state["status"] == "error":
            raise RuntimeError(state["error"])
        await asyncio.sleep(0.25)
    raise TimeoutError(wanted)


async def check(args):
    args.out.mkdir(parents=True, exist_ok=False)
    home = args.out / "home"
    home.mkdir()
    port = free_port()
    url = f"http://127.0.0.1:{port}"
    env = dict(
        os.environ,
        HOME=str(home.resolve()),
        OPENLOCALASR_MODEL="",
        OPENLOCALASR_PUNCTUATION="off",
        OPENLOCALASR_DATA=str((args.out / "data").resolve()),
        PYTHONUNBUFFERED="1",
    )
    rows = []
    with (args.out / "service.log").open("w") as log:
        launcher = (
            [sys.executable, "-m", "openlocalasr"] if args.installed else ["bash", "scripts/run.sh"]
        )
        service = await asyncio.create_subprocess_exec(
            *launcher,
            "--devices",
            args.devices,
            "--models-dir",
            args.models,
            "--port",
            str(port),
            "--host",
            "127.0.0.1",
            env=env,
            stdout=log,
            stderr=log,
        )
        try:
            async with ClientSession() as client:
                for _ in range(100):
                    try:
                        async with client.get(url + "/health") as res:
                            res.raise_for_status()
                        break
                    except OSError:
                        await asyncio.sleep(0.1)
                async with client.get(url + '/v1/admin/auth/status') as res:
                    status = await res.json()
                password = secrets.token_urlsafe(32)
                async with client.post(url + '/v1/admin/auth/setup', json={'password':password,
                    'confirmPassword':password, 'setupChallenge':status['setupChallenge']}) as res:
                    res.raise_for_status()
                    client.headers['Authorization'] = 'Bearer ' + (await res.json())['token']
                async with client.post(url + '/v1/keys', json={'name':'Device matrix'}) as res:
                    res.raise_for_status()
                    recognition_key = (await res.json())['key']
                env['OPENLOCALASR_API_KEY'] = recognition_key  # Client environment only, never server configuration.
                catalog = (await wait_state(client, url, "unconfigured"))["models"]
                names = set(args.only.split(",")) if args.only else {m["name"] for m in catalog}
                if names - {m["name"] for m in catalog}:
                    raise ValueError("Unknown model filter")
                for model in catalog:
                    name = model["name"]
                    if name not in names or model["task"] != "asr":
                        continue
                    row = {"model": name, "runtime": model["runtime"], "policy": args.devices}
                    try:
                        if not model["installed"]:
                            raise RuntimeError("Weights not installed")
                        async with client.put(url + "/v1/models/active", json={"model": name}) as r:
                            r.raise_for_status()
                        state = await wait_state(client, url, "ready")
                        replicas = state["replicas"]
                        expected = (
                            ["cpu"]
                            if model["runtime"] in {"libtorch", "sherpa-onnx"}
                            else args.expect_devices
                        )
                        if [r["device"] for r in replicas] != expected or state["active"] != name:
                            raise RuntimeError(f"Wrong model/device placement: {replicas}")
                        await verify_leases(client, url, name, len(replicas), recognition_key)
                        # Closing a client does not immediately cancel an in-flight native call.
                        await wait_state(client, url, "ready", idle=True)
                        english = name in (
                            "librispeech_u2pp_conformer_libtorch",
                            "funasr_paraformer_en",
                            "parakeet_tdt_v3",
                        )
                        audio, phrase = (
                            (args.en, args.en_phrase) if english else (args.zh, args.zh_phrase)
                        )

                        async def recognize():
                            proc = await asyncio.create_subprocess_exec(
                                sys.executable,
                                str(Path(__file__).with_name("check_real_audio.py")),
                                str(audio),
                                "--expect",
                                phrase,
                                "--url",
                                url,
                                "--model",
                                name,
                                "--result-timeout",
                                "300"
                                if expected == ["cpu"]
                                and name in ("qwen3_asr_1_7b", "whisper_large_v3_turbo")
                                else "60",
                                *(["--realtime"] if args.realtime else []),
                                env=env,
                                stdout=asyncio.subprocess.PIPE,
                                stderr=asyncio.subprocess.STDOUT,
                            )
                            output, _ = await proc.communicate()
                            if proc.returncode:
                                raise RuntimeError(output.decode(errors="replace")[-3000:])
                            return json.loads(output)

                        results = await asyncio.gather(
                            *(recognize() for _ in replicas), return_exceptions=True
                        )
                        for result in results:
                            if isinstance(result, Exception):
                                raise result
                        state = await wait_state(client, url, "ready", idle=True)
                        if state["sessions"] or any(r["requests"] < 2 for r in state["replicas"]):
                            raise RuntimeError("Replica unused or session leaked")
                        row.update(status="passed", replicas=state["replicas"], samples=results)
                    except Exception as exc:
                        row.update(status="failed", error=str(exc))
                    rows.append(row)
                    (args.out / "report.json").write_text(
                        json.dumps(rows, ensure_ascii=False, indent=2)
                    )
                    print(name, row["status"], row.get("error", "")[:300], flush=True)
        finally:
            if service.returncode is None:
                service.terminate()
            with contextlib.suppress(ProcessLookupError):
                await service.wait()
    return any(row["status"] != "passed" for row in rows)


async def verify_leases(client, url, name, count, recognition_key):
    async with contextlib.AsyncExitStack() as stack:
        for _ in range(count):
            ws = await stack.enter_async_context(client.ws_connect(url + "/api-ws/v1/inference",
                headers={'Authorization':'Bearer ' + recognition_key}))
            task = str(uuid.uuid4())
            await ws.send_json(
                {
                    "header": {"task_id": task, "action": "run-task", "streaming": "duplex"},
                    "payload": {
                        "model": name,
                        "task_group": "audio",
                        "task": "asr",
                        "function": "recognition",
                        "parameters": {"format": "pcm", "sample_rate": 16000},
                    },
                }
            )
            reply = await ws.receive_json(timeout=30)
            if reply["header"]["event"] != "task-started":
                raise ValueError(reply["header"])
        async with client.get(url + "/v1/models") as response:
            replicas = (await response.json())["replicas"]
        if [r["sessions"] for r in replicas] != [1] * count:
            raise RuntimeError("Live sessions did not occupy separate replicas")
        async with client.put(url + "/v1/models/active", json={"model": name}) as response:
            if response.status != 409:
                raise RuntimeError("Switch not blocked while sessions active")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for flag in ("models", "zh", "en", "out"):
        p.add_argument("--" + flag, type=Path, required=True)
    p.add_argument("--devices", required=True)
    p.add_argument("--expect-devices", nargs="+", required=True)
    p.add_argument("--zh-phrase", required=True)
    p.add_argument("--en-phrase", required=True)
    p.add_argument("--only")
    p.add_argument("--realtime", action="store_true", help="Pace WebSocket PCM at recording speed")
    p.add_argument(
        "--installed",
        action="store_true",
        help="Start the installed package, not the source launcher",
    )
    sys.exit(asyncio.run(check(p.parse_args())))
