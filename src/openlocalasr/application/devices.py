"""Lightweight host inventory; CUDA runtime availability is checked inside workers."""

import asyncio
import csv
import os


def visible_gpus(rows, mask):
    """Expose service-relative ordinals rather than unrestricted host indices."""
    if mask is None:
        return rows
    visible = []
    for token in mask.split(","):
        token = token.strip()
        if token.startswith("GPU-") and len(token) > 4:
            matches = [r for r in rows if r["uuid"].startswith(token)]
        else:
            matches = [r for r in rows if token in {r["index"], r["uuid"]}]
        # Never skip an invalid position and shift a later device into its slot.
        if len(matches) != 1 or any(r["uuid"] == matches[0]["uuid"] for r in visible):
            break
        visible.append({**matches[0], "index": str(len(visible))})
    return visible


async def inventory():
    result = {"cpu": {"logical_cores": os.cpu_count()}, "gpus": [],
              "cuda_visible_devices": os.getenv("CUDA_VISIBLE_DEVICES"),
              "inference_verified": False}
    try:
        child = await asyncio.create_subprocess_exec(
            "nvidia-smi", "--query-gpu=index,uuid,name,memory.total", "--format=csv,noheader,nounits",
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    except OSError:
        result["discovery"] = "nvidia-smi unavailable; check driver and Docker --gpus / utility access"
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
    except (asyncio.TimeoutError, asyncio.CancelledError) as error:
        if child.returncode is None:
            child.kill()
        await child.wait()
        if isinstance(error, asyncio.CancelledError):
            raise
        result["discovery"] = "nvidia-smi timed out"
    result["gpus"] = visible_gpus(result["gpus"], result["cuda_visible_devices"])
    return result
