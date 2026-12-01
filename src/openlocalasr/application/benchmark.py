"""Short synthetic-audio inference probe on a loaded replica, not an accuracy benchmark."""

import asyncio
import hashlib
import json
import math
import statistics
import struct
import time
from datetime import datetime, timezone
from functools import lru_cache

from websockets.legacy.client import connect


@lru_cache(maxsize=1)
def workload():
    # Changing, zero-mean signal avoids silence/DC shortcuts in the audio pipeline.
    samples = []
    for index in range(48000):
        t = index / 16000
        envelope = .45 + .35 * math.sin(2 * math.pi * 3 * t) ** 2
        value = envelope * (math.sin(2 * math.pi * (180 * t + 40 * t * t))
                            + .3 * math.sin(2 * math.pi * 890 * t))
        samples.append(int(value * 12000))
    return struct.pack("<48000h", *samples)


async def infer(replica, pcm):
    url = f"ws://127.0.0.1:{replica.port}" + ("" if replica.native_binary else "/inference")
    headers = None if replica.native_binary else {"Authorization": "Bearer " + replica.token}
    started = time.perf_counter()
    # Native workers may process a whole chunk before servicing control frames.
    # measure() already bounds inference; match the API's loopback worker transport.
    async with connect(url, extra_headers=headers, open_timeout=5, close_timeout=2,
                       max_queue=32, ping_interval=None) as socket:
        await socket.send(json.dumps({"signal": "start", "nbest": 1, "continuous_decoding": True,
                                      "mode": "file", "openlocalasr_mode": "utterance",
                                      "options": {"language": None, "hotwords": []}}))
        if json.loads(await socket.recv()).get("type") != "server_ready":
            raise RuntimeError("speed probe worker not ready")
        # Consume results while sending: native streaming engines may emit per-chunk previews.
        async def send():
            for offset in range(0, len(pcm), 6400):
                await socket.send(pcm[offset:offset + 6400])
            await socket.send('{"signal":"end"}')
        sender = asyncio.create_task(send())
        try:
            async for raw in socket:
                event = json.loads(raw)
                if event.get("status") == "failed" or event.get("type") == "error":
                    raise RuntimeError("speed probe inference failed")
                if event.get("type") == "speech_end":
                    await sender
                    return time.perf_counter() - started
            raise RuntimeError("speed probe connection ended before completion")
        finally:
            sender.cancel()
            await asyncio.gather(sender, return_exceptions=True)


async def measure(replica, timeout, wait_idle):
    pcm = workload()
    result = {"status": "running", "kind": "synthetic_audio", "audio_seconds": len(pcm) / 32000,
              "sample_sha256": hashlib.sha256(pcm).hexdigest(), "warmup_runs": 1,
              "runs": 3, "completed_runs": 0, "device": replica.device, "samples_seconds": []}
    replica.benchmark = result
    try:
        for index in range(4):
            elapsed = await asyncio.wait_for(infer(replica, pcm), timeout)
            await wait_idle()
            if index:
                result["samples_seconds"].append(elapsed)
                result["completed_runs"] = index
        median = statistics.median(result["samples_seconds"])
        result.update(status="ready", median_seconds=median, rtf=median / result["audio_seconds"],
                      speed_factor=result["audio_seconds"] / max(median, 1e-9),
                      measured_at=datetime.now(timezone.utc).isoformat())
    except asyncio.CancelledError:
        result.update(status="cancelled")
        raise
    except Exception as error:
        result.update(status="error", error=str(error) or type(error).__name__)
        raise RuntimeError("synthetic inference speed probe failed: " + result["error"]) from error
