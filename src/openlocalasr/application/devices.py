"""Lightweight host inventory; CUDA runtime availability is checked inside workers."""

import asyncio
import csv
import os


async def inventory():
    result = {"cpu": {"logical_cores": os.cpu_count()}, "gpus": [],
              "cuda_visible_devices": os.getenv("CUDA_VISIBLE_DEVICES"),
              "inference_verified": False}
    try:
        child = await asyncio.create_subprocess_exec(
            "nvidia-smi", "--query-gpu=index,uuid,name,memory.total", "--format=csv,noheader,nounits",
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    except FileNotFoundError:
        result["discovery"] = "nvidia-smi unavailable"
        return result
    try:
        output, _ = await asyncio.wait_for(child.communicate(), 5)
        if child.returncode:
            result["discovery"] = "nvidia-smi failed"
        else:
            result["discovery"] = "nvidia-smi"
            for row in csv.reader(output.decode().splitlines()):
                if len(row) == 4:
                    index, uuid, name, memory = (value.strip() for value in row)
                    result["gpus"].append({"index": index, "uuid": uuid,
                                           "name": name, "memory_mib": memory})
    except (asyncio.TimeoutError, asyncio.CancelledError):
        child.kill()
        await child.wait()
        raise
    return result
