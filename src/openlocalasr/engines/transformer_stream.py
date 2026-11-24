"""Per-utterance mel iterator for cache-aware Transformers generation."""

import threading

import numpy as np

from .live_levels import LiveLevels


class TransformerStream:
    def __init__(self, engine):
        self.engine = engine
        self.levels = LiveLevels() if engine.provider == "voxtral_realtime" else None
        self.condition = threading.Condition()
        # Worker sessions roll over at max_segment_ms; this audio buffer is bounded.
        self.pcm = bytearray()
        self.ended = self.cancelled = False
        self.text = ""
        self.error = None
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def push(self, pcm):
        with self.condition:
            if self.error:
                raise self.error
            self.pcm.extend(self.levels.process(pcm) if self.levels is not None else pcm)
            self.condition.notify_all()
            return self.text

    def finish(self):
        with self.condition:
            if self.levels is not None:
                self.pcm.extend(self.levels.process(b"", finish=True))
            self.ended = True
            self.condition.notify_all()
        self.thread.join()
        if self.error:
            raise self.error
        return self.text

    def close(self):
        with self.condition:
            self.cancelled = True
            self.condition.notify_all()
        self.thread.join()

    def _audio(self, start, size, pad):
        with self.condition:
            if not self.condition.wait_for(
                lambda: self.cancelled or self.ended or len(self.pcm) >= 2 * (start + size),
                timeout=60,
            ):
                raise TimeoutError("原生流式解码等待音频超时")
            if self.cancelled or (
                self.ended and (not self.pcm or start >= len(self.pcm) // 2 + pad)
            ):
                return None
            data = bytes(self.pcm[start * 2 : (start + size) * 2])
        audio = np.frombuffer(data, "<i2").astype("float32") / 32768
        return np.pad(audio, (0, size - len(audio))) if len(audio) < size else audio

    def _run(self):
        try:
            self._generate()
        except Exception as exc:
            self.error = exc

    def _generate(self):
        import torch
        from transformers import TextStreamer

        engine = self.engine
        proc = engine.processor
        vox = engine.provider == "voxtral_realtime"
        pad = (
            proc.num_right_pad_tokens * proc.raw_audio_length_per_tok
            if vox
            else proc.num_samples_per_audio_chunk
        )
        audio = self._audio(0, proc.num_samples_first_audio_chunk, pad)
        if audio is None:
            return

        def inputs(audio, first):
            return proc(
                audio,
                sampling_rate=16000,
                is_streaming=True,
                is_first_audio_chunk=first,
                return_tensors="pt",
            ).to(engine.device, engine.dtype)

        first = inputs(audio, True)

        def features():
            frame = proc.num_mel_frames_first_audio_chunk
            yield first.input_features if vox else first.input_features[:, :frame, :]
            window = proc.feature_extractor.win_length if vox else proc.feature_extractor.n_fft
            while True:
                start = frame * proc.feature_extractor.hop_length - window // 2
                chunk = self._audio(start, proc.num_samples_per_audio_chunk, pad)
                if chunk is None:
                    return
                yield inputs(chunk, False).input_features
                frame += proc.audio_length_per_tok if vox else proc.num_mel_frames_per_audio_chunk

        session = self

        class Streamer(TextStreamer):
            def on_finalized_text(self, text, stream_end=False):
                with session.condition:
                    session.text += text

        kwargs = {
            k: v
            for k, v in first.items()
            if k in ("input_ids", "num_delay_tokens", "prompt_ids", "num_lookahead_tokens")
        }
        with engine.lock, torch.inference_mode():
            if not self.cancelled:
                engine.model.generate(
                    **kwargs,
                    input_features=features(),
                    streamer=Streamer(
                        proc.tokenizer,
                        skip_special_tokens=True,
                        skip_prompt=True,
                        **({} if vox else {"group_tokens": False}),
                    ),
                )
