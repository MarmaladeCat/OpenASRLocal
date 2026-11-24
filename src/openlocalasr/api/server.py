"""DashScope-compatible ASR service on port 10095; no notes, accounts or desktop code."""

import argparse
import asyncio
import base64
import binascii
import io
import json
import logging
import os
import secrets
import uuid
import wave
from contextlib import suppress
from pathlib import Path

from aiohttp import WSMsgType, web
from websockets.exceptions import ConnectionClosed
from websockets.legacy.client import connect

from ..application.models import ModelManager
from ..domain.model_registry import DEFAULT_MODEL
from ..foundation.paths import binary_path, models_directory
from ..processing.punctuator import punctuate
from ..runtimes.punctuation_runtime import funasr_punctuation
from .settings import settings

WS_PATH = "/api-ws/v1/inference"
HTTP_PATH = "/api/v1/services/aigc/multimodal-generation/generation"


def event(task, kind, payload=None, **error):
    return {
        "header": {"task_id": task, "event": kind, "attributes": {}, **error},
        "payload": payload or {},
    }


def parameters(message):
    if not isinstance(message, dict):
        raise ValueError("run-task 必须为 JSON 对象")
    header, payload = message.get("header", {}), message.get("payload", {})
    if not isinstance(header, dict) or not isinstance(payload, dict):
        raise ValueError("无效的任务结构")
    task = header.get("task_id", "")
    try:
        uuid.UUID(task)
    except (ValueError, TypeError, AttributeError):
        raise ValueError("task_id 必须为 UUID") from None
    if header.get("action") != "run-task" or header.get("streaming") != "duplex":
        raise ValueError("需要 run-task / duplex")
    if (payload.get("task_group"), payload.get("task"), payload.get("function")) != (
        "audio",
        "asr",
        "recognition",
    ):
        raise ValueError("需要 audio / asr / recognition")
    params = payload.get("parameters", {})
    if (
        not isinstance(params, dict)
        or params.get("format") != "pcm"
        or params.get("sample_rate") != 16000
    ):
        raise ValueError("实时接口支持 16kHz 单声道 PCM16（format=pcm）")
    # 不静默接受未实现的模型能力。
    if set(params) - {"format", "sample_rate", "punctuation_prediction_enabled", "heartbeat"}:
        raise ValueError("此兼容接口不支持所传扩展参数，详见 API.md")
    if type(params.get("punctuation_prediction_enabled", True)) is not bool:
        raise ValueError("punctuation_prediction_enabled 必须为布尔值")
    if not isinstance(payload.get("model"), str) or not payload["model"]:
        raise ValueError("model 不能为空")
    return task, payload["model"], params


class Recognizer:
    def __init__(self, url, punctuation):
        self.url = url
        self.punctuation = punctuation
        self.socket = None
        self.sentence_id = 1
        self.duration = 0

    async def open(self, *, whole_utterance=False):
        # Local workers decode synchronously and cannot pong mid-inference.
        # Client WS heartbeat and explicit recognition deadlines are separate.
        self.socket = await connect(
            self.url, open_timeout=5, close_timeout=1, ping_interval=None, max_size=4 * 1024 * 1024
        )
        start = {"signal": "start", "nbest": 1, "continuous_decoding": True}
        if whole_utterance:
            start["openlocalasr_mode"] = "utterance"
        await self.socket.send(json.dumps(start))
        response = json.loads(await asyncio.wait_for(self.socket.recv(), 10))
        if response.get("type") != "server_ready":
            raise RuntimeError("内部识别运行时未就绪")

    async def audio(self, pcm):
        if len(pcm) % 2:
            raise ValueError("PCM16 音频字节数必须为偶数")
        self.duration += len(pcm) / 32
        await self.socket.send(pcm)

    async def finish(self):
        await self.socket.send('{"signal":"end"}')

    async def receive(self):
        message = json.loads(await self.socket.recv())
        if message.get("status") == "failed":
            raise RuntimeError("识别运行时返回错误")
        kind = message.get("type")
        if kind == "speech_end":
            return None, True
        if kind not in ("partial_result", "final_result"):
            return None, False
        nbest = message.get("nbest", [])
        if isinstance(nbest, str):
            nbest = json.loads(nbest)
        best = (nbest or [{}])[0]
        text = best.get("sentence", "")
        final = kind == "final_result"
        if final and text and self.punctuation != "off":
            result = await asyncio.to_thread(
                punctuate, text, "end", self.punctuation, False, "auto"
            )
            text = result["text"]
        pieces = best.get("word_pieces") or []
        starts = [
            piece["start"] for piece in pieces if isinstance(piece.get("start"), (int, float))
        ]
        ends = [piece["end"] for piece in pieces if isinstance(piece.get("end"), (int, float))]
        sentence = {
            "sentence_id": self.sentence_id,
            "text": text,
            "sentence_end": final,
            "heartbeat": False,
            "begin_time": int(min(starts)) if starts else 0,
            "end_time": int(max(ends)) if ends else int(self.duration),
            "words": [],
        }
        if final:
            self.sentence_id += 1
        return sentence, False

    async def close(self):
        if self.socket:
            # A local worker may close its TCP socket immediately after speech_end.
            # Cleanup must not turn a completed transcript into a 502 (or replace
            # the original receive error if the stream ended prematurely).
            with suppress(ConnectionClosed, ConnectionError):
                await self.socket.close()


def model_name(body):
    if not isinstance(body, dict):
        raise ValueError("请求体必须为 JSON 对象")
    model = body.get("model")
    if not isinstance(model, str) or not model.strip():
        raise ValueError("model 必须为非空字符串")
    return model


def transcript(sentences):
    """Keep English words separate across VAD endpoints; do not space Chinese characters."""
    parts = []
    for sentence in sentences:
        text = sentence["text"]
        if not text:
            continue
        if parts and parts[-1][-1].isascii() and not parts[-1][-1].isspace():
            if text[0].isascii() and text[0].isalnum():
                parts.append(" ")
        parts.append(text)
    return "".join(parts)


def create_app(manager, api_key, punctuation="auto"):
    @web.middleware
    async def authentication(request, handler):
        if request.path not in ("/health", "/settings"):
            if not secrets.compare_digest(
                request.headers.get("Authorization", "").encode(), ("Bearer " + api_key).encode()
            ):
                return web.json_response(
                    {"code": "UNAUTHORIZED", "message": "invalid API key"}, status=401
                )
        try:
            return await handler(request)
        except (ValueError, KeyError, TypeError) as error:
            return web.json_response(
                {"code": "INVALID_PARAMETER", "message": str(error)}, status=400
            )
        except RuntimeError as error:
            return web.json_response(
                {"code": "SERVICE_UNAVAILABLE", "message": str(error)}, status=409
            )
        except web.HTTPException:
            raise
        except asyncio.TimeoutError:
            return web.json_response(
                {"code": "RECOGNITION_TIMEOUT", "message": "识别响应超时"}, status=504
            )
        except Exception:
            logging.getLogger(__name__).exception("Local recognition request failed")
            return web.json_response(
                {"code": "ASR_ERROR", "message": "识别连接或运行时异常"}, status=502
            )

    app = web.Application(middlewares=[authentication], client_max_size=4 * 1024 * 1024)

    async def health(request):
        return web.json_response({"service": "OpenLocalASR", "status": manager.status()["status"]})

    async def models(request):
        return web.json_response({**manager.status(), "models": manager.downloads.entries([])})

    async def activate(request):
        await manager.start(model_name(await request.json()))
        return web.json_response(manager.status(), status=202)

    async def download(request):
        job = manager.downloads.start(model_name(await request.json()))
        return web.json_response({"download": job}, status=202)

    async def websocket(request):
        client = web.WebSocketResponse(max_msg_size=1024 * 1024, heartbeat=20)
        await client.prepare(request)
        task_id, recognizer, tasks = "", None, []
        try:
            first = await asyncio.wait_for(client.receive(), 10)
            if first.type != WSMsgType.TEXT:
                raise ValueError("请先发送 run-task")
            message = json.loads(first.data)
            if isinstance(message, dict) and isinstance(message.get("header"), dict):
                candidate = message["header"].get("task_id")
                task_id = candidate if isinstance(candidate, str) else ""
            task_id, model, params = parameters(message)
            async with manager.acquire(model) as upstream:
                recognizer = Recognizer(
                    upstream,
                    punctuation if params.get("punctuation_prediction_enabled", True) else "off",
                )
                await recognizer.open()
                await client.send_json(event(task_id, "task-started"))
                ended = asyncio.Event()

                async def upload():
                    async for message in client:
                        if message.type == WSMsgType.BINARY:
                            await recognizer.audio(message.data)
                        elif message.type == WSMsgType.TEXT:
                            control = json.loads(message.data)
                            if not isinstance(control, dict) or not isinstance(
                                control.get("header"), dict
                            ):
                                raise ValueError("finish-task 必须为含 header 的 JSON 对象")
                            finish = control["header"]
                            if (
                                finish.get("action") != "finish-task"
                                or finish.get("task_id") != task_id
                            ):
                                raise ValueError("finish-task 必须与当前 task_id 一致")
                            ended.set()
                            await recognizer.finish()
                            return
                        elif message.type == WSMsgType.ERROR:
                            raise ConnectionError("client disconnected")
                    raise ConnectionError("client disconnected")

                async def receive():
                    while True:
                        sentence, last = await recognizer.receive()
                        if sentence is not None:
                            await client.send_json(
                                event(
                                    task_id,
                                    "result-generated",
                                    {"output": {"sentence": sentence}, "usage": None},
                                )
                            )
                        if last:
                            if not ended.is_set():
                                raise RuntimeError("推理连接提前结束")
                            await client.send_json(event(task_id, "task-finished"))
                            return

                async def deadline():
                    await ended.wait()
                    await asyncio.sleep(manager.result_timeout)
                    raise RuntimeError("等待最终识别结果超时")

                sender = asyncio.create_task(upload())
                receiver = asyncio.create_task(receive())
                timer = asyncio.create_task(deadline())
                tasks = [sender, receiver, timer]
                try:
                    done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                    for task in done:
                        task.result()
                    if receiver not in done:
                        done, _ = await asyncio.wait(
                            [receiver, timer], return_when=asyncio.FIRST_COMPLETED
                        )
                        for task in done:
                            task.result()
                finally:
                    for task in tasks:
                        task.cancel()
                    await asyncio.gather(*tasks, return_exceptions=True)
                    await recognizer.close()
        except Exception as error:
            if not client.closed:
                message = (
                    str(error)
                    if isinstance(error, (ValueError, RuntimeError))
                    else "识别连接中断或协议错误"
                )
                with suppress(ConnectionError, RuntimeError):
                    await client.send_json(
                        event(
                            task_id,
                            "task-failed",
                            error_code="INVALID_PARAMETER"
                            if isinstance(error, ValueError)
                            else "ASR_ERROR",
                            error_message=message,
                        )
                    )
        finally:
            if recognizer:
                await recognizer.close()
            await client.close()
        return client

    async def http_asr(request):
        body = await request.json()
        if not isinstance(body, dict):
            raise ValueError("HTTP 请求体必须为对象")
        model = model_name(body)
        if request.headers.get("X-DashScope-SSE", "disable") != "disable":
            raise ValueError("本地 HTTP 接口使用完整 JSON 响应，实时识别请使用 WebSocket")
        source = body.get("input", {})
        params = body.get("parameters", {})
        if not isinstance(source, dict) or not isinstance(params, dict):
            raise ValueError("input 和 parameters 必须为对象")
        if (
            params.get("format") != "wav"
            or params.get("sample_rate", "16000") not in (16000, "16000")
            or set(params) - {"format", "sample_rate"}
        ):
            raise ValueError("HTTP 接口支持 format=wav、sample_rate=16000")
        messages = source.get("messages", [])
        try:
            if (
                not isinstance(messages, list)
                or len(messages) != 1
                or not isinstance(messages[0], dict)
                or messages[0].get("role") != "user"
                or not isinstance(messages[0].get("content"), list)
                or len(messages[0]["content"]) != 1
                or not isinstance(messages[0]["content"][0], dict)
                or not isinstance(messages[0]["content"][0].get("input_audio"), dict)
            ):
                raise ValueError("需要一条 user 音频消息")
            uri = messages[0]["content"][0]["input_audio"]["data"]
            if not isinstance(uri, str) or not uri.startswith("data:audio/wav;base64,"):
                raise ValueError("HTTP 接口仅接受 WAV Base64 Data URI")
            with wave.open(
                io.BytesIO(base64.b64decode(uri.split(",", 1)[1], validate=True)), "rb"
            ) as wav:
                if (wav.getframerate(), wav.getsampwidth(), wav.getnchannels()) != (16000, 2, 1):
                    raise ValueError("需要 16kHz 单声道 PCM16 WAV")
                if wav.getnframes() > 16000 * 60:
                    raise ValueError("HTTP 音频最长 60 秒")
                pcm = wav.readframes(wav.getnframes())
                if len(pcm) != wav.getnframes() * 2:
                    raise ValueError("WAV 音频不完整")
        except (IndexError, KeyError, binascii.Error, wave.Error, EOFError):
            raise ValueError("无效的 WAV 音频") from None
        async with manager.acquire(model) as upstream:
            recognizer = Recognizer(upstream, punctuation)
            try:
                await recognizer.open(whole_utterance=True)

                async def send():
                    for offset in range(0, len(pcm), 6400):
                        await recognizer.audio(pcm[offset : offset + 6400])
                    await recognizer.finish()

                sender = asyncio.create_task(send())
                sentences = []
                try:
                    while True:
                        sentence, last = await asyncio.wait_for(
                            recognizer.receive(), manager.result_timeout
                        )
                        if sentence and sentence["sentence_end"]:
                            sentences.append(sentence)
                        if last:
                            break
                    await sender
                finally:
                    sender.cancel()
                    await asyncio.gather(sender, return_exceptions=True)
                text = transcript(sentences)
                return web.json_response(
                    {
                        "request_id": str(uuid.uuid4()),
                        "output": {
                            "text": text,
                            "sentences": sentences,
                            "sentence": sentences[-1] if sentences else None,
                        },
                    }
                )
            finally:
                await recognizer.close()

    app.router.add_get("/health", health)
    app.router.add_get("/settings", settings)
    app.router.add_get("/v1/models", models)
    app.router.add_put("/v1/models/active", activate)
    app.router.add_post("/v1/models/download", download)
    app.router.add_get(WS_PATH, websocket)
    app.router.add_post(HTTP_PATH, http_asr)
    return app


def main():
    from ..foundation.paths import configure_caches

    configure_caches()
    parser = argparse.ArgumentParser(description="Independent local ASR service")
    parser.add_argument("--host", default=os.getenv("OPENLOCALASR_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.getenv("OPENLOCALASR_PORT", "10095")))
    parser.add_argument("--models-dir", default=str(models_directory()))
    parser.add_argument(
        "--devices",
        default=os.getenv("OPENLOCALASR_DEVICES"),
        help="cpu, single, all, or comma-separated visible GPU indices/UUIDs",
    )
    parser.add_argument("--model", default=os.getenv("OPENLOCALASR_MODEL", DEFAULT_MODEL))
    parser.add_argument("--binary", default=str(binary_path()))
    parser.add_argument(
        "--punctuation",
        choices=["off", "rule", "auto"],
        default=os.getenv("OPENLOCALASR_PUNCTUATION", "auto"),
    )
    args = parser.parse_args()
    key = os.getenv("OPENLOCALASR_API_KEY", "local-asr")
    if not key or not key.isascii() or any(ord(char) < 32 for char in key):
        parser.error("OPENLOCALASR_API_KEY 不能为空或包含控制字符")
    os.environ["OPENLOCALASR_MODELS_DIR"] = str(Path(args.models_dir).resolve())
    legacy = os.getenv("OPENLOCALASR_FUNASR_DEVICE", "cpu")
    policy = args.devices if args.devices is not None else {"cuda": "single"}.get(legacy, legacy)
    manager = ModelManager(args.models_dir, args.binary, policy)
    app = create_app(manager, key, args.punctuation)

    async def startup(app):
        if args.model:
            try:
                await manager.start(args.model)
            except ValueError as error:
                manager.state, manager.error = "error", str(error)

    async def cleanup(app):
        await manager.close()
        await asyncio.to_thread(funasr_punctuation.close)

    app.on_startup.append(startup)
    app.on_cleanup.append(cleanup)
    web.run_app(app, host=args.host, port=args.port, access_log=None)
