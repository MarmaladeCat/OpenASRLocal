"""Validated deployment and per-request settings; no inference framework imports."""

import os
import re
from dataclasses import asdict, dataclass

from .model_registry import ASSETS, CHECKPOINTS, NATIVE_STREAMS

NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,99}")
ENGINES = {"funasr", "faster-whisper", "sherpa-onnx", "qwen-asr", "python", "libtorch",
           *CHECKPOINTS, *ASSETS} - {"zipformer_zh_en"}


def integer(value, name, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"{name} must be an integer in {minimum}..{maximum}")
    return value


def device_environment(device, environ=None):
    """Indices refer to the parent's visible devices, never bypass its CUDA mask."""
    env = dict(os.environ if environ is None else environ)
    if device == "cpu":
        env["CUDA_VISIBLE_DEVICES"] = ""
        return env, "cpu"
    if not isinstance(device, str) or not device.startswith("cuda:"):
        raise ValueError("device must be cpu, cuda:<visible index>, or cuda:GPU-<UUID>")
    selector = device[5:]
    if not re.fullmatch(r"\d+|GPU-[A-Za-z0-9-]+|MIG-[A-Za-z0-9/-]+", selector):
        raise ValueError("invalid CUDA device selector")
    mask = env.get("CUDA_VISIBLE_DEVICES")
    if mask is not None:
        visible = []
        for part in mask.split(","):
            part = part.strip()
            if not re.fullmatch(r"\d+|GPU-[A-Za-z0-9-]+|MIG-[A-Za-z0-9/-]+", part) or part in visible:
                break
            visible.append(part)
        if selector.isdigit():
            if int(selector) >= len(visible):
                raise ValueError("CUDA index is outside CUDA_VISIBLE_DEVICES")
            selector = visible[int(selector)]
        elif selector.startswith("GPU-"):
            matches = [uuid for uuid in visible if uuid.startswith(selector)]
            if len(matches) != 1:
                raise ValueError("CUDA UUID is ambiguous or outside CUDA_VISIBLE_DEVICES")
            selector = matches[0]
        elif selector not in visible:
            raise ValueError("CUDA UUID is outside CUDA_VISIBLE_DEVICES")
    env["CUDA_VISIBLE_DEVICES"] = selector
    return env, "cuda:0"


@dataclass(frozen=True)
class Deployment:
    name: str
    model: str
    devices: tuple = ("cpu",)
    compute_type: str = "default"
    threads: int = 4
    queue_size: int = 0
    queue_timeout: int = 3
    load_timeout: int = 300
    auto_download: bool = True
    offline: bool = False
    python: str = ""
    runtime: str = "auto"
    hotwords: tuple = ()
    language: str = None

    @classmethod
    def parse(cls, data):
        if not isinstance(data, dict) or set(data) - set(cls.__dataclass_fields__):
            raise ValueError("unknown deployment fields")
        for field in ("name", "model"):
            if not isinstance(data.get(field), str) or not NAME.fullmatch(data[field]):
                raise ValueError(f"invalid deployment {field}")
        value = dict(data)
        if value.get("python"):
            value.setdefault("runtime", "")
        devices = value.get("devices", ["cpu"])
        if not isinstance(devices, (list, tuple)) or not 1 <= len(devices) <= 32:
            raise ValueError("devices must contain 1..32 replica devices")
        for device in devices:
            # A saved profile can be inspected on another host. Validate the
            # selector syntax here and the actual CUDA mask when spawning it.
            device_environment(device, {})
        value["devices"] = tuple(devices)
        result = cls(**value)
        for field, low, high in (("threads", 1, 256), ("queue_size", 0, 1024),
                                 ("queue_timeout", 1, 5), ("load_timeout", 1, 3600)):
            integer(getattr(result, field), field, low, high)
        for field in ("offline", "auto_download"):
            if type(getattr(result, field)) is not bool:
                raise ValueError(f"{field} must be boolean")
        if result.compute_type not in {"default", "float32", "float16", "bfloat16", "int8",
                                       "int8_float16", "int8_float32"}:
            raise ValueError("invalid compute_type")
        if not isinstance(result.python, str):
            raise ValueError("python must be an executable path")
        if not isinstance(result.runtime, str) or (result.runtime and not NAME.fullmatch(result.runtime)):
            raise ValueError("invalid runtime name")
        if result.runtime and result.python:
            raise ValueError("choose runtime or python, not both")
        defaults = session_options({"hotwords": list(result.hotwords)
                                   if isinstance(result.hotwords, tuple) else result.hotwords,
                                   "language": result.language})
        value.update(hotwords=tuple(defaults["hotwords"]), language=defaults["language"])
        result = cls(**value)
        return result

    def public(self):
        data = asdict(self)
        data.pop("python")
        return data


def capabilities(spec):
    native = spec.runtime in NATIVE_STREAMS
    hotwords = {"faster-whisper": "context_prompt", "qwen-asr": "context_prompt",
                "sherpa-onnx": "decoder_bias"}.get(spec.runtime, "none")
    if spec.name == "funasr_seaco_paraformer":
        hotwords = "decoder_bias"
    return {"inputs": ["file", "realtime"],
            "inference": "native_streaming" if native else "offline_segments",
            "previews": True, "hotwords": hotwords, "hotword_weights": False,
            "max_hotwords": 100 if hotwords != "none" else 0,
            "language": spec.runtime in {"faster-whisper", "qwen-asr"}
                        or spec.name == "funasr_sensevoice_small",
            "devices": ["cpu", "cuda"] if spec.runtime in ENGINES - {"sherpa-onnx", "libtorch"} else ["cpu"]}


def session_options(params, spec=None):
    words = params.get("hotwords", [])
    language = params.get("language")
    if not isinstance(words, list) or len(words) > 100:
        raise ValueError("hotwords must be an array of at most 100 strings; weights unsupported")
    normalized = []
    for word in words:
        if (not isinstance(word, str) or not 1 <= len(word.strip()) <= 64
                or any(ord(c) < 32 or c in ":\u007f" for c in word)):
            raise ValueError("invalid hotword: use 1..64 characters without controls or colon")
        if word.strip() not in normalized:
            normalized.append(word.strip())
    if sum(len(word.encode("utf-8")) for word in normalized) > 4096:
        raise ValueError("hotwords exceed 4096 UTF-8 bytes")
    if language is not None and (not isinstance(language, str)
                                or not re.fullmatch(r"[A-Za-z][A-Za-z -]{0,31}", language)):
        raise ValueError("invalid language")
    if spec:
        caps = capabilities(spec)
        if normalized and caps["hotwords"] == "none":
            raise ValueError("this model does not support hotwords")
        if language and not caps["language"]:
            raise ValueError("this model does not support language selection")
        if spec.runtime == "sherpa-onnx" and any("/" in word for word in normalized):
            raise ValueError("sherpa hotwords cannot contain the phrase delimiter /")
    return {"hotwords": normalized, "language": language}
