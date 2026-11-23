"""Explicit real CPU acceptance: downloads public weights/audio into test-results only.

Run with the selected engine's Python 3.12 environment. This is not a protocol mock.
"""

import argparse
import asyncio
import base64
import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
import time
import uuid
import wave
from pathlib import Path
from urllib.request import urlopen

from aiohttp import ClientSession, ClientTimeout, web

from openlocalasr.api.server import HTTP_PATH, WS_PATH, create_app
from openlocalasr.application.service import ServiceManager
from openlocalasr.domain.deployments import Deployment
from openlocalasr.storage.model_catalog import ModelDownloads

ROOT = Path(__file__).resolve().parents[1]
REPO = "csukuangfj/sherpa-onnx-streaming-zipformer-bilingual-zh-en-2023-02-20"
REVISION = "98590b7ed6443e77b714204da2757d75e1a642f4"


def prepare(directory, model):
    directory.mkdir(parents=True, exist_ok=True)
    downloads = ModelDownloads(directory / "models")
    job = downloads.start(model)
    while job["state"] not in {"ready", "error"}:
        time.sleep(1)
        with downloads.lock:
            job = dict(downloads.jobs[model])
    if job["state"] != "ready":
        raise RuntimeError(job["error"])
    audio = directory / "0.wav"
    if not audio.exists():
        url = f"https://huggingface.co/{REPO}/resolve/{REVISION}/test_wavs/0.wav"
        with urlopen(url, timeout=60) as response:
            audio.write_bytes(response.read())
    if hashlib.sha256(audio.read_bytes()).hexdigest() != "7d93384ca14702cc584a7a33fe2fed92e89e708549161cb12ea38c916882103b":
        raise ValueError("public audio checksum mismatch")
    return audio


async def check(args, audio):
    manager = ServiceManager(args.directory / "models", "unused")
    started = time.monotonic()
    await manager.deploy(Deployment("acceptance", args.model, offline=True,
                                     threads=4, compute_type=args.compute_type,
                                     python=args.engine_python))
    await manager.deployments["acceptance"].task
    load_seconds = time.monotonic() - started
    if manager.status()["status"] != "ready":
        await manager.close()
        raise RuntimeError(manager.status())
    runner = web.AppRunner(create_app(manager, "isolated-acceptance-key", "off"))
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    base = f"http://127.0.0.1:{runner.addresses[0][1]}"
    report = {"model": args.model, "device": "cpu", "load_seconds": load_seconds,
              "audio_sha256": hashlib.sha256(audio.read_bytes()).hexdigest(), "runs": []}
    report["python"] = platform.python_version()
    report["platform"] = platform.platform()
    report["control_packages"] = {}
    for package in ("funasr", "torch", "qwen-asr", "transformers", "faster-whisper",
                    "ctranslate2", "sherpa-onnx", "numpy"):
        try:
            report["control_packages"][package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            pass
    if args.engine_python:
        report["engine_packages"] = json.loads(subprocess.check_output([
            args.engine_python, "-c",
            "import importlib.metadata as m,json; names={d.metadata['Name'] for d in m.distributions()}; print(json.dumps({name: m.version(name) for name in names if name.lower().replace('_','-') in {'torch','funasr','qwen-asr','transformers','huggingface-hub','tokenizers','numpy','faster-whisper','ctranslate2','sherpa-onnx'}}))",
        ], text=True))
    else:
        report["engine_packages"] = dict(report["control_packages"])
    try:
        with wave.open(str(audio), "rb") as wav:
            assert (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) == (16000, 1, 2)
            pcm = wav.readframes(wav.getnframes())
        words = ["开放语音"] if args.model != "funasr_sensevoice_small" else []
        async with ClientSession(headers={"Authorization": "Bearer isolated-acceptance-key"},
                                 timeout=ClientTimeout(total=180)) as client:
            started = time.monotonic()
            async with client.post(base + HTTP_PATH, json={
                "model": "acceptance", "parameters": {"format": "wav", "hotwords": words},
                "input": {"messages": [{"role": "user", "content": [{"input_audio": {
                    "data": "data:audio/wav;base64," + base64.b64encode(audio.read_bytes()).decode()
                }}]}]}}) as response:
                body = await response.json()
                assert response.status == 200, body
                assert body["output"]["text"].strip(), body
                report["runs"].append({"mode": "file", "seconds": time.monotonic() - started,
                                       "text": body["output"]["text"]})
            started = time.monotonic()
            async with client.ws_connect(base + WS_PATH) as ws:
                task = str(uuid.uuid4())
                await ws.send_json({"header": {"action": "run-task", "task_id": task,
                                               "streaming": "duplex"},
                                    "payload": {"task_group": "audio", "task": "asr",
                                                "function": "recognition", "model": "acceptance",
                                                "parameters": {"format": "pcm", "sample_rate": 16000,
                                                               "hotwords": words}}})
                message = await ws.receive_json()
                assert message["header"]["event"] == "task-started", message
                async def send():
                    for offset in range(0, len(pcm), 6400):
                        await ws.send_bytes(pcm[offset:offset + 6400])
                    await ws.send_json({"header": {"action": "finish-task", "task_id": task}})
                upload = asyncio.create_task(send())
                finals, previews = [], 0
                while True:
                    message = await asyncio.wait_for(ws.receive_json(), 90)
                    kind = message["header"]["event"]
                    assert kind != "task-failed", message
                    if kind == "task-finished":
                        break
                    if kind == "result-generated":
                        sentence = message["payload"]["output"]["sentence"]
                        if sentence["sentence_end"]:
                            assert sentence["sentence_id"] == len(finals) + 1
                            finals.append(sentence["text"])
                        else:
                            previews += 1
                await upload
                assert finals
                report["runs"].append({"mode": "realtime-fast-upload",
                                       "seconds": time.monotonic() - started,
                                       "previews": previews, "text": "".join(finals)})
        report["audio_seconds"] = len(pcm) / 32000
        report["note"] = "Real CPU inference; fast upload is not live latency or accuracy certification."
        path = args.directory / (args.model + "-report.json")
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=2))
    finally:
        await runner.cleanup()
        await manager.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--compute-type", default="default")
    parser.add_argument("--engine-python", default="")
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--directory", type=Path, default=ROOT / "test-results/engines")
    args = parser.parse_args()
    os.environ["OPENLOCALASR_DATA"] = str(args.directory / "data")
    audio = prepare(args.directory, args.model)
    if not args.prepare_only:
        asyncio.run(check(args, audio))


if __name__ == "__main__":
    main()
