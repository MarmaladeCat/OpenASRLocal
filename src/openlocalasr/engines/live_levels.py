"""Bounded causal gain for quiet PCM; state belongs to a single live decoder."""

import numpy as np


class LiveLevels:
    frame_bytes = 1280  # 40 ms of 16 kHz mono PCM16

    def __init__(self):
        self.pending = bytearray()
        self.mean_square = 0.0

    def process(self, pcm, *, finish=False):
        self.pending.extend(pcm)
        end = len(self.pending)
        if not finish:
            end -= end % self.frame_bytes
        out = bytearray()
        for start in range(0, end, self.frame_bytes):
            audio = np.frombuffer(
                self.pending[start : min(start + self.frame_bytes, end)], "<i2"
            ).astype("float32")
            self.mean_square = 0.92 * self.mean_square + 0.08 * float(audio.var())
            gain = min(
                32.0,
                800 / max(1.0, self.mean_square**0.5),
                32767 / max(1.0, float(np.abs(audio).max())),
            )
            out.extend(np.rint(audio * max(1.0, gain)).astype("<i2").tobytes())
        del self.pending[:end]
        return out
