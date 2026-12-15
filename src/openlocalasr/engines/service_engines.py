"""Process-local adapters. Constructors and inference run only in worker processes."""

import logging
from pathlib import Path
from time import monotonic
from types import SimpleNamespace

from ..domain.model_registry import NATIVE_STREAMS
from .recognition_engines import normalize_result


def samples(pcm):
    import numpy as np

    return np.frombuffer(pcm, dtype="<i2").astype("float32") / 32768.0


def result(kind, text, begin, end):
    return {"type": kind, "nbest": [{"sentence": text, "word_pieces": [
        {"word": text, "start": int(begin), "end": int(end)}]}]}


class OfflineSession:
    def __init__(self, engine, options, mode):
        from ..runtimes.sensevoice_server import Segmenter

        self.engine, self.options, self.mode = engine, options, mode
        self.buffer = bytearray()
        self.total = 0
        self.segmenter = Segmenter(self, SimpleNamespace(
            speech_db=-52, min_speech_ms=260, min_segment_ms=600,
            partial_interval_ms=1200, final_silence_ms=800, max_segment_ms=18000),
            preview_clock=monotonic)

    def transcribe(self, pcm):
        return self.engine.transcribe(pcm, self.options)

    def feed(self, pcm):
        if self.mode == "file":
            self.buffer.extend(pcm)
            return []
        events = []
        # VAD/segment limits must be independent of the sender's frame size.
        for offset in range(0, len(pcm), 640):
            events.extend(self.segmenter.feed(pcm[offset:offset + 640]))
        return events

    def finish(self):
        if self.mode == "file":
            # Bound inference windows; there are no preview re-decodes in file mode.
            events = []
            for offset in range(0, len(self.buffer), 30 * 32000):
                pcm = bytes(self.buffer[offset:offset + 30 * 32000])
                from ..runtimes.sensevoice_server import decode_pcm
                text = decode_pcm(self, pcm)
                if text:
                    events.append(result("final_result", text, offset / 32,
                                         (offset + len(pcm)) / 32))
            self.buffer.clear()
            return events
        text, begin, end = self.segmenter.flush()
        return [result("final_result", text, begin, end)] if text else []


class OfflineEngine:
    def session(self, options, mode):
        return OfflineSession(self, options, mode)


class FunASR(OfflineEngine):
    def __init__(self, directory, device, precision, threads):
        import torch
        from funasr import AutoModel

        if precision not in {"default", "float32"}:
            raise ValueError("FunASR adapter currently supports float32 only")
        if device != "cpu" and not torch.cuda.is_available():
            raise RuntimeError("CUDA requested but unavailable in FunASR runtime")
        torch.set_num_threads(threads)
        self.model = AutoModel(model=str(directory), device=device, ncpu=threads,
                               disable_update=True, trust_remote_code=False)
        actual = next(self.model.model.parameters()).device
        if actual.type != ("cpu" if device == "cpu" else "cuda"):
            raise RuntimeError(f"FunASR requested {device}, but model weights are on {actual}")
        logging.info("FunASR model weights loaded on %s", actual)

    def transcribe(self, pcm, options):
        if len(pcm) < 3200:
            return ""
        # AutoModel retains kwargs: always explicitly clear prior session options.
        output = self.model.generate(input=samples(pcm), fs=16000, cache={},
                                     disable_pbar=True, batch_size=1,
                                     hotword=" ".join(options["hotwords"]),
                                     language=options["language"] or "auto")
        return normalize_result(output)


class Whisper(OfflineEngine):
    def __init__(self, directory, device, precision, threads):
        from faster_whisper import WhisperModel

        self.model = WhisperModel(str(directory), device="cpu" if device == "cpu" else "cuda",
                                  device_index=0, compute_type=precision, cpu_threads=threads,
                                  num_workers=1, local_files_only=True)

    def transcribe(self, pcm, options):
        segments, _ = self.model.transcribe(samples(pcm), language=options["language"],
                                            hotwords=" ".join(options["hotwords"]) or None,
                                            condition_on_previous_text=False, beam_size=5)
        return "".join(segment.text for segment in segments).strip()


class Qwen(OfflineEngine):
    def __init__(self, directory, device, precision, threads):
        import torch
        from qwen_asr import Qwen3ASRModel

        if device != "cpu" and not torch.cuda.is_available():
            raise RuntimeError("CUDA requested but unavailable in Qwen runtime")
        if precision == "default":
            precision = "float32" if device == "cpu" else "float16"
        if precision not in {"float32", "float16", "bfloat16"}:
            raise ValueError("Qwen supports float32/float16/bfloat16")
        torch.set_num_threads(threads)
        self.model = Qwen3ASRModel.from_pretrained(
            str(directory), dtype=getattr(torch, precision), device_map=device,
            local_files_only=True, max_inference_batch_size=1, max_new_tokens=512)

    def transcribe(self, pcm, options):
        output = self.model.transcribe(audio=(samples(pcm), 16000),
                                       context="\n".join(options["hotwords"]),
                                       language=options["language"])
        return "".join(item.text for item in output).strip()


class Sherpa:
    def __init__(self, directory, device, precision, threads):
        import sherpa_onnx

        if precision not in {"default", "float32"}:
            raise ValueError("this Zipformer artifact supports float32 only")
        provider = "cpu" if device == "cpu" else "cuda"
        if provider == "cuda":
            raise ValueError("the pinned sherpa-onnx runtime is CPU-only")
        root = Path(directory)
        self.model = sherpa_onnx.OnlineRecognizer.from_transducer(
            tokens=str(root / "tokens.txt"),
            encoder=str(root / "encoder-epoch-99-avg-1.onnx"),
            decoder=str(root / "decoder-epoch-99-avg-1.onnx"),
            joiner=str(root / "joiner-epoch-99-avg-1.onnx"),
            num_threads=threads, provider=provider, device=0,
            decoding_method="modified_beam_search", modeling_unit="cjkchar+bpe",
            bpe_vocab=str(root / "bpe.vocab"), enable_endpoint_detection=True)

    def session(self, options, mode):
        return SherpaSession(self.model, options)


class SherpaSession:
    def __init__(self, model, options):
        self.model = model
        self.stream = model.create_stream(hotwords="/".join(options["hotwords"]) or None)
        self.total, self.begin, self.previous = 0, 0, ""

    def decode(self, final=False):
        while self.model.is_ready(self.stream):
            self.model.decode_stream(self.stream)
        text = self.model.get_result(self.stream).strip()
        endpoint = final or self.model.is_endpoint(self.stream)
        events = []
        if text and (endpoint or text != self.previous):
            events.append(result("final_result" if endpoint else "partial_result", text,
                                 self.begin, self.total))
        self.previous = text
        if endpoint:
            self.model.reset(self.stream)
            self.begin, self.previous = self.total, ""
        return events

    def feed(self, pcm):
        events = []
        for offset in range(0, len(pcm), 3200):
            chunk = pcm[offset:offset + 3200]
            self.total += len(chunk) / 32
            self.stream.accept_waveform(16000, samples(chunk))
            events.extend(self.decode())
        return events

    def finish(self):
        import numpy as np

        self.stream.accept_waveform(16000, np.zeros(8000, dtype="float32"))
        self.stream.input_finished()
        return self.decode(final=True)


class CatalogSession:
    def __init__(self, decoder):
        self.decoder = decoder

    def feed(self, pcm):
        return self.decoder.feed(pcm)

    def finish(self):
        text, begin, end = self.decoder.flush()
        return [result("final_result", text, begin, end)] if text else []

    def close(self):
        if hasattr(self.decoder, "close"):
            self.decoder.close()


class CatalogEngine:
    def __init__(self, runtime, directory, device, precision, threads):
        from .recognition_engines import create_engine

        if precision != "default":
            raise ValueError("this adapter selects its own model precision")
        self.runtime = runtime
        self.model = create_engine("sensevoice" if runtime == "python" else runtime,
                                   directory, threads)
        slow = device == "cpu" and runtime in {"qwen3_asr", "qwen3_asr_0_6b", "whisper",
                                              "vibevoice_asr", "fun_asr_nano"}
        self.args = SimpleNamespace(speech_db=-52, min_speech_ms=260, min_segment_ms=600,
                                    partial_interval_ms=float("inf") if slow else 1200,
                                    final_silence_ms=800, max_segment_ms=18000)

    def session(self, options, mode):
        from ..runtimes.sensevoice_server import NativeStream, Segmenter, Utterance

        if options["hotwords"] or options["language"]:
            raise ValueError("this adapter has no per-session language or hotword support")
        if mode == "file":
            return CatalogSession(Utterance(self.model))
        if self.runtime in NATIVE_STREAMS:
            return CatalogSession(NativeStream(self.model, self.args))
        return CatalogSession(Segmenter(self.model, self.args, preview_clock=monotonic))


def load_engine(runtime, directory, device, precision, threads):
    engines = {"funasr": FunASR, "faster-whisper": Whisper, "sherpa-onnx": Sherpa, "qwen-asr": Qwen}
    if runtime == "sherpa-onnx" and not (Path(directory) / "bpe.vocab").is_file():
        runtime = "zipformer_zh_en"
    if runtime not in engines:
        return CatalogEngine(runtime, directory, device, precision, threads)
    engine = engines[runtime](directory, device, precision, threads)
    # Real inference warmup must succeed before the worker announces readiness.
    # Use a changing PCM signal: silence/DC is deliberately short-circuited by
    # quiet-audio handling before the decoder.
    session = engine.session({"hotwords": [], "language": None}, "file")
    session.feed((b"\xe8\x03" * 40 + b"\x18\xfc" * 40) * 200)
    session.finish()
    return engine
