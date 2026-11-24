"""Resolve service-relative GPU ordinals to stable identities in the inference environment."""

import asyncio
import json
import os
import sys


def select_devices(policy, visible):
    if policy == "cpu":
        return ["cpu"]
    if not visible:
        raise ValueError("CUDA requested but no GPU is visible to inference Python")
    if policy == "single":
        return visible[:1]
    if policy == "all":
        return visible
    selected = []
    for token in policy.split(","):
        if token in visible:
            device = token
        elif token.isascii() and token.isdecimal() and int(token) < len(visible):
            device = visible[int(token)]
        else:
            raise ValueError(f"Invalid or invisible GPU: {token}")
        if device in selected:
            raise ValueError(f"Duplicate GPU: {token}")
        selected.append(device)
    return selected


async def devices(policy, runtime, python=None):
    if runtime in {"libtorch", "zipformer_zh_en"} or policy == "cpu":
        return ["cpu"]
    probe = await asyncio.create_subprocess_exec(
        python or os.environ.get("OPENLOCALASR_INFERENCE_PYTHON", sys.executable),
        "-c",
        "import torch,json;print(json.dumps(['GPU-'+str(torch.cuda.get_device_properties(i).uuid)"
        " for i in range(torch.cuda.device_count())]))",
        stdout=asyncio.subprocess.PIPE,
    )
    try:
        output, _ = await asyncio.wait_for(probe.communicate(), 30)
    finally:
        if probe.returncode is None:
            probe.kill()
            await probe.wait()
    if probe.returncode:
        raise RuntimeError("Cannot enumerate CUDA devices in inference Python")
    return select_devices(policy, json.loads(output))
