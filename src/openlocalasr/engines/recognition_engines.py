"""统一离线识别接口：16kHz PCM16 -> 文本；分段、认证和传输不依赖模型库。"""

import os
import re
import threading
from typing import Protocol

from ..domain.model_registry import CHECKPOINTS


class RecognitionEngine(Protocol):
    def transcribe(self, pcm_bytes: bytes) -> str: ...


class FunASREngine:
    def __init__(self, model_dir, threads=4, *, tensor_audio=False):
        import torch
        from funasr import AutoModel

        torch.set_num_threads(max(1, threads))
        self.lock = threading.Lock()
        self.tensor_audio = tensor_audio
        device = os.getenv("OPENLOCALASR_FUNASR_DEVICE", "cpu")
        if device not in ("cpu", "cuda"):
            raise ValueError("OPENLOCALASR_FUNASR_DEVICE must be cpu or cuda")
        if device == "cuda" and not torch.cuda.is_available():
            raise RuntimeError(
                "FunASR requires CUDA: check the PyTorch build, driver and visible GPU"
            )
        self.model = AutoModel(
            model=model_dir,
            device=device,
            ncpu=threads,
            disable_update=True,
            trust_remote_code=False,
        )
        actual = next(self.model.model.parameters()).device
        if actual.type != device:
            raise RuntimeError(f"FunASR requested {device}, but model weights are on {actual}")
        print(f"[funasr] ASR model device: {actual}", flush=True)

    def transcribe(self, pcm_bytes):
        import numpy as np

        if len(pcm_bytes) < 3200:
            return ""
        audio = np.frombuffer(pcm_bytes, dtype="<i2").astype("float32") / 32768.0
        if self.tensor_audio:
            import torch

            audio = torch.from_numpy(audio)
        with self.lock:
            results = self.model.generate(
                input=audio,
                cache={},
                disable_pbar=True,
                batch_size=1,
                **({} if self.tensor_audio else {"fs": 16000}),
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
    if provider == "firered_asr2":
        from .specialized_asr import FireRedEngine

        return FireRedEngine(model_dir, threads)
    if provider == "zipformer_zh_en":
        from .specialized_asr import ZipformerEngine

        return ZipformerEngine(model_dir, threads)
    if provider == "fun_asr_nano":
        return FunASREngine(model_dir, threads, tensor_audio=True)
    if provider in CHECKPOINTS or provider in (
        "voxtral_realtime",
        "nemotron_streaming",
        "qwen3_asr_0_6b",
        "vibevoice_asr",
    ):
        from .transformers_asr import TransformersEngine

        return TransformersEngine(
            "qwen3_asr" if provider == "qwen3_asr_0_6b" else provider, model_dir, threads
        )
    if provider == "sensevoice":
        from ..runtimes.sensevoice_server import SenseVoiceEngine

        return SenseVoiceEngine(model_dir, threads)
    if provider == "funasr":
        return FunASREngine(model_dir, threads)
    raise ValueError("未知的识别接入引擎：" + provider)
