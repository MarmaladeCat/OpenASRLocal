"""独立客户端示例，不依赖 OpenNotes：python examples/transcribe.py audio.wav。"""

import argparse
import asyncio
import json
import os
import uuid
import wave

from websockets.legacy.client import connect


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("file")
    parser.add_argument("--url", default="ws://127.0.0.1:10095/api-ws/v1/inference")
    parser.add_argument("--model", default="funasr_sensevoice_small")
    args = parser.parse_args()
    with wave.open(args.file, "rb") as wav:
        if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (16000, 1, 2):
            raise ValueError("需要 16kHz 单声道 PCM16 WAV")
        pcm = wav.readframes(wav.getnframes())
    task = str(uuid.uuid4())
    async with connect(
        args.url,
        extra_headers={"Authorization": "Bearer " + os.getenv("OPENLOCALASR_API_KEY", "local-asr")},
    ) as ws:
        await ws.send(
            json.dumps(
                {
                    "header": {"action": "run-task", "task_id": task, "streaming": "duplex"},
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
        )
        started = json.loads(await ws.recv())
        if started["header"]["event"] != "task-started":
            raise RuntimeError(started)

        async def sender():
            for offset in range(0, len(pcm), 6400):
                await ws.send(pcm[offset : offset + 6400])
                await asyncio.sleep(0.2)
            await ws.send(
                json.dumps(
                    {
                        "header": {"action": "finish-task", "task_id": task, "streaming": "duplex"},
                        "payload": {"input": {}},
                    }
                )
            )

        sending = asyncio.create_task(sender())
        try:
            async for raw in ws:
                event = json.loads(raw)
                print(json.dumps(event, ensure_ascii=False), flush=True)
                if event["header"]["event"] == "task-failed":
                    raise RuntimeError("ASR task failed")
                if event["header"]["event"] == "task-finished":
                    break
        finally:
            sending.cancel()
            await asyncio.gather(sending, return_exceptions=True)


if __name__ == "__main__":
    asyncio.run(main())
