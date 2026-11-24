"""Adapters for the AED and streaming ONNX transducer checkpoints."""

import os
import threading
from pathlib import Path

import numpy as np

from .live_levels import LiveLevels


class FireRedEngine:
    def __init__(self, directory, threads):
        import hashlib
        import sys

        import torch

        from ..domain.model_registry import ASSETS
        from ..entrypoints.install_firered import directory as frontend_directory

        sys.path.insert(0, str(frontend_directory()))
        from fireredasr2s.fireredasr2 import FireRedAsr2, FireRedAsr2Config

        # The upstream loader uses torch.load(weights_only=False). Check imports
        # as well as downloads before passing this pickle to it.
        digest = hashlib.sha256()
        with (Path(directory) / "model.pth.tar").open("rb") as f:
            for block in iter(lambda: f.read(2**20), b""):
                digest.update(block)
        if digest.hexdigest() != ASSETS["firered_asr2"]["files"]["model.pth.tar"][1]:
            raise ValueError("FireRedASR2-AED checkpoint SHA-256 mismatch")
        torch.set_num_threads(max(1, threads))
        gpu = os.environ.get("OPENLOCALASR_FUNASR_DEVICE") == "cuda"
        self.model = FireRedAsr2.from_pretrained("aed", directory, FireRedAsr2Config(use_gpu=gpu))
        self.lock = threading.Lock()

    def transcribe(self, pcm):
        with self.lock:
            results = self.model.transcribe(["utterance"], [(16000, np.frombuffer(pcm, "<i2"))])
            return results[0]["text"].strip() if results else ""


class ZipformerEngine:
    def __init__(self, directory, threads):
        import sherpa_onnx

        root = Path(directory)
        self.model = sherpa_onnx.OnlineRecognizer.from_transducer(
            tokens=str(root / "tokens.txt"),
            num_threads=threads,
            **{
                name: str(root / f"{name}-epoch-99-avg-1.onnx")
                for name in ("encoder", "decoder", "joiner")
            },
        )
        self.lock = threading.Lock()

    def stream(self):
        return ZipStream(self)

    def transcribe(self, pcm):
        # The HTTP worker already normalized the complete utterance.
        session = ZipStream(self, live=False)
        session.push(pcm)
        return session.finish()


class ZipStream:
    def __init__(self, engine, live=True):
        self.engine = engine
        self.state = engine.model.create_stream()
        self.levels = LiveLevels() if live else None

    def push(self, pcm):
        if self.levels is not None:
            pcm = self.levels.process(pcm)
        if pcm:
            self._accept(pcm)
        return self._decode()

    def _accept(self, pcm):
        audio = np.frombuffer(pcm, "<i2").astype("float32")
        self.state.accept_waveform(16000, audio / 32768)

    def _decode(self):
        model = self.engine.model
        with self.engine.lock:
            while model.is_ready(self.state):
                model.decode_stream(self.state)
            return model.get_result(self.state).strip()

    def finish(self):
        if self.levels is not None:
            tail = self.levels.process(b"", finish=True)
            if tail:
                self._accept(tail)
        self.state.accept_waveform(16000, np.zeros(8000, dtype="float32"))
        self.state.input_finished()
        return self._decode()

    def close(self):
        self.state = None
