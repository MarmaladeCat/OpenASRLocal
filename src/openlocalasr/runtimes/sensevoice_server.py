#!/usr/bin/env python3
"""SenseVoice 识别适配：仅监听回环端口，由认证控制服务代理访问。

加载离线 CTC 模型，使用能量 VAD 分段，并模拟客户端已有的 WeNet WebSocket 协议。

The C++ libtorch runtime shipped in this image only understands streaming U2
models exported as TorchScript (final.zip). SenseVoice is published as a WeNet
training checkpoint (final.pt + train.yaml + units.txt), so this server loads
it through the WeNet Python code and emulates the websocket_server_main JSON
protocol (server_ready / partial_result / final_result / speech_end) that the
desktop client already speaks. Endpointing is done with a small energy VAD
because the offline model has no built-in streaming endpointing.

    host -> server : {"signal": "start", ...} then binary PCM16 frames
    server -> host : {"type": "server_ready" | "partial_result" |
                             "final_result" | "speech_end", ...}
"""

import argparse
import base64
import hashlib
import json
import math
import os
import socket
import struct
import sys
import threading
import time
import types
import typing

import numpy as np

# --------------------------------------------------------------------------
# compatibility shims: the pinned WeNet code predates the installed torch
# --------------------------------------------------------------------------


def _install_shims():
    import torch
    import torch.nn.modules.conv as conv_mod
    import torch.nn.modules.utils as conv_utils

    for name, value in (
        ("Union", typing.Union),
        ("Optional", typing.Optional),
        ("Tensor", torch.Tensor),
        ("_pair", conv_utils._pair),
    ):
        if not hasattr(conv_mod, name):
            setattr(conv_mod, name, value)

    if "whisper" not in sys.modules:
        whisper = types.ModuleType("whisper")
        whisper.__path__ = []
        tokenizer = types.ModuleType("whisper.tokenizer")
        tokenizer.LANGUAGES = {}
        whisper.tokenizer = tokenizer
        sys.modules["whisper"] = whisper
        sys.modules["whisper.tokenizer"] = tokenizer


def _import_wenet(star_path=None):
    """Imports WeNet submodules without executing the CLI-heavy __init__."""
    import importlib.util

    star_path = star_path or os.environ.get("WENET_PYTHON_DIR", "/opt/wenet/wenet")
    if "wenet" not in sys.modules:
        spec = importlib.util.spec_from_file_location(
            "wenet",
            os.path.join(star_path, "__init__.py"),
            submodule_search_locations=[star_path],
        )
        sys.modules["wenet"] = importlib.util.module_from_spec(spec)
    from wenet.utils.init_model import init_model

    return init_model


from types import SimpleNamespace  # noqa: E402

WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
SPECIAL_PREFIX = "<"


def log(message):
    print("[sensevoice] %s" % message, flush=True)


# --------------------------------------------------------------------------
# model
# --------------------------------------------------------------------------


class SenseVoiceEngine:
    def __init__(self, model_dir, threads=4):
        import torch
        import yaml

        _install_shims()
        init_model = _import_wenet()
        self.model_dir = model_dir
        self.lock = threading.Lock()
        torch.set_num_threads(max(1, int(threads)))

        configs = yaml.safe_load(open(os.path.join(model_dir, "train.yaml"), encoding="utf-8"))
        configs["cmvn_conf"]["cmvn_file"] = os.path.join(model_dir, "global_cmvn")
        log("building model from %s" % model_dir)
        started = time.time()
        self.model, _configs = init_model(SimpleNamespace(), configs)
        checkpoint = torch.load(os.path.join(model_dir, "final.pt"), map_location="cpu")
        state = (
            checkpoint.get("state_dict", checkpoint) if isinstance(checkpoint, dict) else checkpoint
        )
        missing, unexpected = self.model.load_state_dict(state, strict=False)
        self.model.eval()
        self.units = {}
        with open(os.path.join(model_dir, "units.txt"), encoding="utf-8") as handle:
            for line in handle:
                parts = line.rstrip("\n").split(" ")
                if len(parts) == 2 and parts[1].isdigit():
                    self.units[int(parts[1])] = parts[0]
        log(
            "model ready in %.1fs (missing=%d unexpected=%d units=%d)"
            % (time.time() - started, len(missing), len(unexpected), len(self.units))
        )

    def transcribe(self, pcm_bytes, lang="auto", itn="woitn"):
        import torch
        import torchaudio.compliance.kaldi as kaldi

        if len(pcm_bytes) < 3200:  # less than 100 ms
            return ""
        wave = torch.from_numpy(
            np.frombuffer(pcm_bytes, dtype="<i2").astype("float32") / 32768.0
        ).unsqueeze(0)
        fbank = kaldi.fbank(
            wave,
            num_mel_bins=80,
            frame_length=25,
            frame_shift=10,
            dither=0.0,
            energy_floor=0.0,
            window_type="hamming",
            sample_frequency=16000,
        )
        if fbank.size(0) < 10:
            return ""
        speech = fbank.unsqueeze(0)
        lengths = torch.tensor([speech.size(1)])
        with self.lock, torch.no_grad():
            results = self.model.decode(
                ["ctc_greedy_search"],
                speech,
                lengths,
                decoding_chunk_size=-1,
                blank_id=0,
                infos={"langs": [lang], "itns": [itn]},
            )
        tokens = results["ctc_greedy_search"][0].tokens
        pieces = []
        for token_id in tokens:
            token = self.units.get(int(token_id), "")
            if token == "" or token.startswith(SPECIAL_PREFIX):
                continue
            pieces.append(token)
        text = "".join(pieces).replace("\u2581", " ").strip()
        return text


# --------------------------------------------------------------------------
# websocket framing
# --------------------------------------------------------------------------


class WSReader:
    def __init__(self, connection, initial=b""):
        self.connection = connection
        self.buffer = bytearray(initial)

    def _read(self, count):
        while len(self.buffer) < count:
            chunk = self.connection.recv(65536)
            if not chunk:
                raise ConnectionError("websocket closed")
            self.buffer += chunk
        data = bytes(self.buffer[:count])
        del self.buffer[:count]
        return data

    def message(self):
        fin, opcode, payload = self._frame()
        while not fin:
            fin, _opcode, more = self._frame()
            payload += more
        return opcode, payload

    def _frame(self):
        first, second = self._read(2)
        fin = (first & 0x80) != 0
        opcode = first & 0x0F
        masked = (second & 0x80) != 0
        length = second & 0x7F
        if length == 126:
            length = struct.unpack(">H", self._read(2))[0]
        elif length == 127:
            length = struct.unpack(">Q", self._read(8))[0]
        mask = self._read(4) if masked else None
        payload = bytearray(self._read(length))
        if mask is not None:
            for index in range(length):
                payload[index] ^= mask[index & 3]
        return fin, opcode, bytes(payload)


def ws_send(connection, opcode, payload=b""):
    header = bytearray([0x80 | opcode])
    length = len(payload)
    if length < 126:
        header.append(length)
    elif length < 65536:
        header.append(126)
        header += struct.pack(">H", length)
    else:
        header.append(127)
        header += struct.pack(">Q", length)
    connection.sendall(bytes(header) + payload)


def ws_send_json(connection, message):
    ws_send(connection, 0x1, json.dumps(message, ensure_ascii=False).encode("utf-8"))


def ws_handshake(connection):
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = connection.recv(4096)
        if not chunk:
            raise ConnectionError("handshake closed")
        data += chunk
    head, _, rest = data.partition(b"\r\n\r\n")
    key = ""
    for line in head.decode("latin-1").split("\r\n"):
        if line.lower().startswith("sec-websocket-key:"):
            key = line.split(":", 1)[1].strip()
    accept = base64.b64encode(hashlib.sha1((key + WS_GUID).encode("ascii")).digest()).decode(
        "ascii"
    )
    connection.sendall(
        (
            "HTTP/1.1 101 Switching Protocols\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            "Sec-WebSocket-Accept: %s\r\n\r\n" % accept
        ).encode("ascii")
    )
    return rest


# --------------------------------------------------------------------------
# endpointing + recognition loop
# --------------------------------------------------------------------------


def result_message(kind, text, start_ms, end_ms):
    return {
        "type": kind,
        "nbest": [
            {
                "sentence": text,
                "word_pieces": [{"word": text, "start": int(start_ms), "end": int(end_ms)}],
            }
        ],
    }


class Segmenter:
    def __init__(self, engine, args):
        self.engine = engine
        self.args = args
        self.buffer = bytearray()
        self.total_ms = 0.0
        self.segment_start_ms = 0.0
        self.speech_ms = 0.0
        self.silence_ms = 0.0
        self.speaking = False
        self.last_partial_ms = 0.0
        self.last_partial_text = ""

    def feed(self, pcm):
        events = []
        self.buffer += pcm
        frame_ms = len(pcm) / 2.0 / 16.0
        self.total_ms += frame_ms
        samples = np.frombuffer(pcm, dtype="<i2")
        if samples.size > 0:
            rms = float(np.sqrt(np.mean(samples.astype("float32") ** 2)))
            level_db = 20.0 * math.log10(rms / 32768.0 + 1e-9)
        else:
            level_db = -100.0

        if level_db >= self.args.speech_db:
            self.speaking = True
            self.speech_ms += frame_ms
            self.silence_ms = 0.0
        elif self.speaking:
            self.silence_ms += frame_ms

        if not self.speaking and len(self.buffer) > 32000:
            self.buffer = self.buffer[-32000:]
            self.segment_start_ms = self.total_ms - len(self.buffer) / 32.0

        duration_ms = self.total_ms - self.segment_start_ms
        if (
            self.speaking
            and self.speech_ms >= self.args.min_speech_ms
            and duration_ms >= self.args.min_segment_ms
            and self.total_ms - self.last_partial_ms >= self.args.partial_interval_ms
        ):
            self.last_partial_ms = self.total_ms
            text = self.engine.transcribe(bytes(self.buffer))
            if text != "" and text != self.last_partial_text:
                self.last_partial_text = text
                events.append(
                    result_message("partial_result", text, self.segment_start_ms, self.total_ms)
                )

        if (
            self.speaking
            and self.speech_ms >= self.args.min_speech_ms
            and (
                self.silence_ms >= self.args.final_silence_ms
                or duration_ms >= self.args.max_segment_ms
            )
        ):
            text = self.engine.transcribe(bytes(self.buffer))
            if text != "":
                events.append(
                    result_message(
                        "final_result",
                        text,
                        self.segment_start_ms,
                        self.total_ms - self.silence_ms,
                    )
                )
            self._reset()
        return events

    def flush(self):
        text = (
            self.engine.transcribe(bytes(self.buffer))
            if self.buffer and self.speech_ms >= self.args.min_speech_ms
            else ""
        )
        start_ms = self.segment_start_ms
        end_ms = self.total_ms
        self._reset()
        return text, start_ms, end_ms

    def _reset(self):
        self.buffer = bytearray()
        self.segment_start_ms = self.total_ms
        self.speech_ms = 0.0
        self.silence_ms = 0.0
        self.speaking = False
        self.last_partial_ms = 0.0
        self.last_partial_text = ""


def handle_connection(connection, engine, args):
    try:
        reader = WSReader(connection, ws_handshake(connection))
    except (ConnectionError, OSError):
        connection.close()
        return
    segmenter = None
    try:
        while True:
            opcode, payload = reader.message()
            if opcode == 0x8:
                break
            if opcode == 0x9:
                ws_send(connection, 0xA, payload)
                continue
            if opcode == 0xA:
                continue
            if opcode == 0x1:
                try:
                    message = json.loads(payload.decode("utf-8"))
                except Exception:
                    continue
                signal = message.get("signal")
                if signal == "start":
                    segmenter = Segmenter(engine, args)
                    ws_send_json(connection, {"type": "server_ready"})
                elif signal == "end":
                    if segmenter is not None:
                        text, start_ms, end_ms = segmenter.flush()
                        if text != "":
                            ws_send_json(
                                connection,
                                result_message("final_result", text, start_ms, end_ms),
                            )
                    ws_send_json(connection, {"type": "speech_end"})
                    break
            elif opcode == 0x2 and segmenter is not None:
                for event in segmenter.feed(payload):
                    ws_send_json(connection, event)
    except (ConnectionError, OSError):
        pass
    finally:
        try:
            connection.close()
        except OSError:
            pass


def main():
    from ..engines.recognition_engines import create_engine

    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", choices=["sensevoice", "funasr"], default="sensevoice")
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--model_dir", required=True)
    parser.add_argument(
        "--threads", type=int, default=int(os.environ.get("WENET_CORE_NUMBER", "4"))
    )
    parser.add_argument("--speech-db", type=float, default=-52.0)
    parser.add_argument("--min-speech-ms", type=float, default=260.0)
    parser.add_argument("--min-segment-ms", type=float, default=600.0)
    parser.add_argument("--partial-interval-ms", type=float, default=1200.0)
    parser.add_argument("--final-silence-ms", type=float, default=800.0)
    parser.add_argument("--max-segment-ms", type=float, default=18000.0)
    args = parser.parse_args()

    # 完成模型加载后才监听端口，控制服务的 ready 表示真正可识别。
    engine = create_engine(args.engine, args.model_dir, args.threads)
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("127.0.0.1", args.port))
    server.listen(4)
    log("%s ready on port %d" % (args.engine, args.port))

    while True:
        connection, _address = server.accept()
        threading.Thread(
            target=handle_connection, args=(connection, engine, args), daemon=True
        ).start()


if __name__ == "__main__":
    main()
