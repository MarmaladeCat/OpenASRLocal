"""Check both public recognition paths of a running service against a known recording."""

import argparse
import asyncio
import base64
import hashlib
import io
import json
import os
import time
import uuid
import wave
from pathlib import Path

from aiohttp import ClientSession, ClientTimeout


def normalized(text):
    return "".join(c for c in text.casefold() if c.isalnum())


async def check(args):
    wav = args.wav.read_bytes()
    with wave.open(io.BytesIO(wav)) as audio:
        if (audio.getframerate(), audio.getnchannels(), audio.getsampwidth()) != (16000, 1, 2):
            raise ValueError("Expected 16 kHz mono PCM16 WAV")
        pcm = audio.readframes(audio.getnframes())
    base = args.url.rstrip("/")
    headers = {"Authorization": "Bearer " + os.environ["OPENLOCALASR_API_KEY"]}
    async with ClientSession(
        headers=headers, timeout=ClientTimeout(total=args.result_timeout + 60)
    ) as client:
        uri = "data:audio/wav;base64," + base64.b64encode(wav).decode()
        body = {
            "model": args.model,
            "input": {
                "messages": [
                    {
                        "role": "user",
                        "content": [{"type": "input_audio", "input_audio": {"data": uri}}],
                    }
                ]
            },
            "parameters": {"format": "wav", "sample_rate": 16000},
        }
        started = time.monotonic()
        path = "/api/v1/services/aigc/multimodal-generation/generation"
        async with client.post(base + path, json=body) as response:
            response.raise_for_status()
            http = (await response.json())["output"]["text"]
        http_seconds = time.monotonic() - started
        task = str(uuid.uuid4())
        header = {"task_id": task, "streaming": "duplex"}
        started = time.monotonic()
        async with client.ws_connect(base + "/api-ws/v1/inference") as ws:
            await ws.send_json(
                {
                    "header": {**header, "action": "run-task"},
                    "payload": {
                        "task_group": "audio",
                        "task": "asr",
                        "function": "recognition",
                        "model": args.model,
                        "parameters": {"format": "pcm", "sample_rate": 16000},
                        "input": {},
                    },
                }
            )
            first = (await ws.receive_json(timeout=60))["header"]
            if (first["event"], first["task_id"]) != ("task-started", task):
                raise ValueError(first)
            first_audio = time.monotonic()
            finish_sent = None

            async def send_audio():
                nonlocal finish_sent
                for offset in range(0, len(pcm), 6400):
                    packet = pcm[offset : offset + 6400]
                    if args.realtime:
                        await asyncio.sleep(
                            max(0, first_audio + (offset + len(packet)) / 32000 - time.monotonic())
                        )
                    await ws.send_bytes(packet)
                finish_sent = time.monotonic()
                await ws.send_json(
                    {"header": {**header, "action": "finish-task"}, "payload": {"input": {}}}
                )

            sender = asyncio.create_task(send_audio())
            finals = []
            partials = 0
            first_text = None
            last_final = None
            while True:
                msg = await ws.receive_json(timeout=args.result_timeout)
                event = msg["header"]["event"]
                if msg["header"]["task_id"] != task:
                    raise ValueError("Wrong task ID")
                if event == "task-finished":
                    break
                if event != "result-generated":
                    raise ValueError(msg["header"])
                sentence = msg["payload"]["output"]["sentence"]
                if first_text is None and sentence["text"].strip():
                    first_text = time.monotonic()
                if sentence["sentence_end"]:
                    finals.append(sentence["text"])
                    last_final = time.monotonic()
                else:
                    partials += 1
            await sender
    ws_text = " ".join(finals)
    print(
        json.dumps(
            {
                "audio_sha256": hashlib.sha256(wav).hexdigest(),
                "audio_seconds": len(pcm) / 32000,
                "http_text": http,
                "http_seconds": http_seconds,
                "ws_final": ws_text,
                "ws_seconds": time.monotonic() - started,
                "ws_partials": partials,
                "realtime_paced": args.realtime,
                "first_text_s": first_text - first_audio if first_text is not None else None,
                "final_after_finish_s": max(0, last_final - finish_sent)
                if last_final is not None and finish_sent is not None
                else None,
            },
            ensure_ascii=False,
        ),
        flush=True,
    )
    expected = normalized(args.expect)
    if not expected or not all(expected in normalized(text) for text in (http, ws_text)):
        raise ValueError("Reference phrase missing from HTTP text or WS final")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav", type=Path)
    parser.add_argument("--expect", required=True, help="Known phrase in the recording")
    parser.add_argument("--url", default="http://127.0.0.1:10095")
    parser.add_argument("--model", default="funasr_sensevoice_small")
    parser.add_argument("--result-timeout", type=int, default=60)
    parser.add_argument("--realtime", action="store_true")
    asyncio.run(check(parser.parse_args()))
