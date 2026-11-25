"""Model-owned execution choices shared by management and worker selection."""

from .deployments import capabilities


def engine_for(spec):
    return {"funasr": "funasr", "faster-whisper": "whisper", "sherpa-onnx": "sherpa",
            "qwen-asr": "qwen"}.get(spec.runtime)


def execution(spec):
    devices = capabilities(spec)["devices"]
    if spec.runtime == "faster-whisper":
        precisions = {"cpu": ["default", "float32", "int8", "int8_float32"],
                      "cuda": ["default", "float32", "float16", "int8", "int8_float16", "int8_float32"]}
    elif spec.runtime in {"sherpa-onnx", "funasr"}:
        precisions = {device: ["default", "float32"] for device in devices}
    elif spec.runtime == "qwen-asr":
        precisions = {"cpu": ["default", "float32", "float16", "bfloat16"],
                      "cuda": ["default", "float32", "float16", "bfloat16"]}
    else:
        precisions = {device: ["default"] for device in devices}
    return {"engine": engine_for(spec), "adapter": spec.runtime, "devices": devices,
            "precisions": {device: precisions[device] for device in devices}}


def backend(devices):
    return "cuda" if any(device.startswith("cuda:") for device in devices) else "cpu"
