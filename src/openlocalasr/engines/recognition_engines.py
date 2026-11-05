"""统一离线识别接口：16kHz PCM16 -> 文本；分段、认证和传输不依赖模型库。"""

import re
import threading
from typing import Protocol


class RecognitionEngine(Protocol):
    def transcribe(self, pcm_bytes: bytes) -> str: ...


class FunASREngine:
    def __init__(self, model_dir, threads=4):
        import torch
        from funasr import AutoModel

        torch.set_num_threads(max(1, threads))
        self.lock = threading.Lock()
        self.model = AutoModel(
            model=model_dir,
            device="cpu",
            ncpu=threads,
            disable_update=True,
            trust_remote_code=False,
        )

    def transcribe(self, pcm_bytes):
        import numpy as np

        if len(pcm_bytes) < 3200:
            return ""
        audio = np.frombuffer(pcm_bytes, dtype="<i2").astype("float32") / 32768.0
        with self.lock:
            results = self.model.generate(
                input=audio, fs=16000, cache={}, disable_pbar=True, batch_size=1
            )
        return normalize_result(results)


def normalize_result(results):
    """移除 SenseVoice 的语言/情绪标签，保留识别文字和已有标点。"""
    if not isinstance(results, list):
        raise ValueError("识别引擎返回了不支持的结果格式")
    return "".join(
        re.sub(r"<\|[^|]*\|>", "", str(item.get("text", "")))
        for item in results
        if isinstance(item, dict)
    ).strip()


def create_engine(provider, model_dir, threads):
    if provider == "sensevoice":
        from ..runtimes.sensevoice_server import SenseVoiceEngine

        return SenseVoiceEngine(model_dir, threads)
    if provider == "funasr":
        return FunASREngine(model_dir, threads)
    raise ValueError("未知的识别接入引擎：" + provider)
