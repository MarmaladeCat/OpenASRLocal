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
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from aiohttp import WSMsgType, web
from websockets.exceptions import ConnectionClosed
from websockets.legacy.client import connect

from ..application.administration import Administration
from ..application.devices import inventory
from ..application.download_instructions import instructions
from ..application.environments import Environments
from ..application.offline_imports import OfflineImports
from ..application.service import ServiceManager
from ..domain.deployments import ENGINES, Deployment
from ..domain.model_registry import load_catalog
from ..domain.model_settings import execution
from ..foundation.paths import data_directory, models_directory
from ..processing.punctuator import punctuate
from ..runtimes.punctuation_runtime import funasr_punctuation
from ..storage.access_keys import AccessKeys
from ..storage.security import AuthError, ManagementAuth
from ..storage.settings import Settings
from .authentication import PREFIX, PUBLIC, BrowserAuth

WS_PATH = "/api-ws/v1/inference"
HTTP_PATH = "/api/v1/services/aigc/multimodal-generation/generation"


class ServiceChanged(RuntimeError):
    """The caller's active-service snapshot no longer identifies this task."""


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
    if set(params) - {"format", "sample_rate", "punctuation_prediction_enabled", "heartbeat",
                      "hotwords", "language"}:
        raise ValueError("此兼容接口不支持所传扩展参数，详见 API.md")
    if type(params.get("punctuation_prediction_enabled", True)) is not bool:
        raise ValueError("punctuation_prediction_enabled 必须为布尔值")
    return task, params


class Recognizer:
    def __init__(self, url, punctuation, options=None, mode="realtime"):
        self.url = url["url"] if isinstance(url, dict) else url
        self.headers = url.get("headers") if isinstance(url, dict) else None
        self.options = options or {"hotwords": [], "language": None}
        self.mode = mode
        self.punctuation = punctuation
        self.socket = None
        self.sentence_id = 1
        self.duration = 0

    async def open(self):
        self.socket = await connect(
            self.url, open_timeout=5, close_timeout=1, max_size=4 * 1024 * 1024,
            extra_headers=self.headers, max_queue=8, ping_interval=None
        )
        await self.socket.send(
            json.dumps({"signal": "start", "nbest": 1, "continuous_decoding": True,
                        "options": self.options, "mode": self.mode,
                        **({"openlocalasr_mode": "utterance"} if self.mode == "file" else {})})
        )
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


def create_app(manager, api_key=None, punctuation="auto", administration=None, environments=None,
               access_keys=None, auth=None, listen_host="127.0.0.1"):
    # Explicit injected credentials are for embedded protocol fixtures. CLI/service hosting always uses browser auth.
    if access_keys is None and administration:
        access_keys = AccessKeys(administration.settings.path.with_suffix(".auth.sqlite3"),
                                 administration.settings.path.with_suffix(".keys.json"))
    if auth is None and administration:
        auth = ManagementAuth(administration.settings.path.with_suffix(".auth.sqlite3"))
    browser_auth = BrowserAuth(auth, listen_host) if auth else None
    imports = OfflineImports(environments.root.parent / "offline-bundles", manager.downloads,
                             environments) if environments else None
    def service_description():
        state = manager.status()
        current = next((item for item in state.get("deployments", [])
                        if item["name"] == state["active"]), None)
        active = ({key: current[key] for key in ("name", "model", "revision", "capabilities")}
                  if current else None)
        return {"service": "OpenLocalASR", "protocolVersion": 1, "selection": "active",
                "servingMode": "shared" if administration and administration.shared else "single",
                "status": state["status"], "active": active,
                "audio": {"encoding": "pcm_s16le", "sampleRate": 16000, "channels": 1},
                "interfaces": {"realtime": {"path": WS_PATH},
                               "file": {"path": HTTP_PATH, "maxRecordingMs": 60000}},
                "recognitionTimeoutMs": manager.timeout(state["active"]) * 1000}

    def resolve_model(body):
        model = model_name(body) if "model" in body else manager.status()["active"]
        revision = body.get("expected_revision")
        if "expected_revision" in body and (not isinstance(revision, str) or not 1 <= len(revision) <= 128):
            raise ValueError("expected_revision must be a nonempty service revision")
        if not model:
            raise RuntimeError("no active model; configure the recognition service first")
        check_revision(model, revision)
        return model, revision

    def check_revision(model, revision):
        if revision is not None:
            active = service_description()["active"]
            if not active or active["name"] != model or active["revision"] != revision:
                raise ServiceChanged("active service changed; query /v1/service and start a new task")

    @asynccontextmanager
    async def recognition(model, punctuation_mode, selected_options, mode="realtime", revision=None):
        check_revision(model, revision)
        async with manager.acquire(model) as upstream:
            # Admission may wait for capacity while an administrator changes the default.
            check_revision(model, revision)
            recognizer = Recognizer(upstream, punctuation_mode, selected_options, mode)
            try:
                await recognizer.open()
                yield recognizer
            finally:
                await recognizer.close()

    @web.middleware
    async def authentication(request, handler):
        try:
            if request.path not in PUBLIC | {"/health", "/settings", "/admin", "/admin/", "/admin/app.js", "/admin/style.css", "/",
                                            "/admin/connection.js", "/admin/themes.js", "/admin/settings-access.js", "/admin/model-labels.js",
                                            "/admin/downloads/", "/admin/downloads/app.js",
                                            "/admin/downloads/style.css", "/admin/downloads/themes.js", "/admin/downloads/connection.js",
                                            "/admin/downloads/model-labels.js"}:
                authorization = request.headers.get("Authorization", "")
                token = authorization[7:] if authorization.startswith("Bearer ") else ""
                management = auth.authorized(token) if auth else bool(api_key and secrets.compare_digest(token.encode(), api_key.encode()))
                recognition_routes = {("GET", "/v1/service"), ("GET", "/v1/protocol"),
                                      ("GET", WS_PATH), ("POST", HTTP_PATH)}
                if management:
                    if browser_auth:
                        browser_auth.origin(request)
                    if auth and request.path in {WS_PATH, HTTP_PATH}:
                        raise AuthError("Use a recognition key for inference", 403, "FORBIDDEN")
                elif access_keys and access_keys.accepts(token):
                    if (request.method, request.path) not in recognition_routes:
                        raise AuthError("Management session required", 403, "FORBIDDEN")
                else:
                    raise AuthError("Invalid or expired credentials", 401, "UNAUTHORIZED")
            response = await handler(request)
            if not response.prepared:
                response.headers["Cache-Control"] = "no-store"
            return response
        except AuthError as error:
            return web.json_response({"code": error.code, "message": str(error)}, status=error.status,
                                     headers={"Cache-Control": "no-store"})
        except (ValueError, KeyError, TypeError) as error:
            return web.json_response(
                {"code": "INVALID_PARAMETER", "message": str(error)}, status=400
            )
        except RuntimeError as error:
            return web.json_response(
                {"code": "SERVICE_CHANGED" if isinstance(error, ServiceChanged) else "SERVICE_UNAVAILABLE",
                 "message": str(error)}, status=409
            )
        except web.HTTPException:
            raise
        except asyncio.TimeoutError:
            return web.json_response(
                {"code": "RECOGNITION_TIMEOUT", "message": "识别响应超时"}, status=504
            )
        except Exception:
            return web.json_response(
                {"code": "ASR_ERROR", "message": "识别连接或运行时异常"}, status=502
            )

    app = web.Application(middlewares=[authentication], client_max_size=4 * 1024 * 1024)
    if imports:
        from .downloader import open_queue, product_wheel, register_download_routes

        queue = open_queue(environments.root.parent / "downloads", product_wheel(environments.wheelhouse))
        environments.remember_imports(imports.store, queue.jobs.values())
        register_download_routes(app, queue, prefix="/admin/downloads", imports=imports)
        async def close_imports(app):
            await imports.close()
        app.on_cleanup.append(close_imports)
    if browser_auth:
        app.router.add_get(PREFIX + "/{action:status}", browser_auth.handle)
        app.router.add_post(PREFIX + "/{action:setup|login|logout|password}", browser_auth.handle)

    async def health(request):
        return web.json_response({"service": "OpenLocalASR", "status": manager.status()["status"]})

    async def devices(request):
        return web.json_response(await inventory())

    async def models(request):
        catalog = load_catalog(manager.root) if hasattr(manager, "root") else {}
        referenced = {d["model"] for d in administration.settings.data["deployments"]} if administration else set()
        entries = manager.downloads.entries([], referenced=referenced)
        return web.json_response({**manager.status(), "servingMode": "shared" if administration and administration.shared else "single",
                                  "models_directory": str(getattr(manager.downloads, "root", "")),
                                  "models": [{**item, "execution": execution(catalog[item["name"]])} for item in entries
                                   if item["runtime"] in ENGINES and item["task"] == "asr"]})

    async def download_commands(request):
        spec = manager.downloads.catalog.get(request.match_info["name"])
        if spec is None:
            raise ValueError("unknown model")
        return web.json_response(instructions(spec, manager.downloads.root, manager.downloads.hf_endpoint))

    async def offline_packages(request):
        if imports is None:
            raise RuntimeError("offline import requires runtime management")
        if request.method == "POST":
            return web.json_response(await imports.upload(request), status=202)
        return web.json_response(imports.describe())

    async def install_offline_environment(request):
        if imports is None:
            raise RuntimeError("offline import requires runtime management")
        return web.json_response(await environments.start_bundle(imports.store, request.match_info["name"]), status=202)

    async def offline_path(request):
        if imports is None:
            raise RuntimeError("offline import requires runtime management")
        body = await request.json()
        if not isinstance(body, dict) or set(body) != {"path"}:
            raise ValueError("expected a backend package path")
        return web.json_response(await imports.import_path(body["path"]), status=202)

    async def keys(request):
        if access_keys is None:
            raise RuntimeError("key management requires a persistent settings file")
        if request.method == "POST":
            return web.json_response(access_keys.create(await request.json()), status=201)
        if request.method in {"PATCH", "DELETE"}:
            access_keys.change(request.match_info["identifier"],
                               await request.json() if request.method == "PATCH" else None)
        return web.json_response({"keys": access_keys.public()})

    async def model_runtime(request):
        if environments is None:
            raise RuntimeError("runtime management is not configured")
        spec = load_catalog(manager.root).get(request.match_info["name"])
        if spec is None or spec.runtime not in ENGINES or spec.task != "asr":
            raise ValueError("unknown ASR model")
        body = await request.json()
        if not isinstance(body, dict) or set(body) - {"device", "offline"}:
            raise ValueError("expected model backend and offline policy")
        profile = execution(spec)
        device = body.get("device", "cpu")
        if device not in profile["devices"] or profile["engine"] is None:
            raise ValueError("this model requires its packaged or locally configured runtime")
        return web.json_response(environments.start(profile["engine"], device, body.get("offline", False),
                                                    model=spec.name), status=202)

    async def activate(request):
        if administration:
            return web.json_response(await administration.change("default", model_name(await request.json())))
        await manager.start(model_name(await request.json()))
        return web.json_response(manager.status(), status=202)

    async def download(request):
        job = manager.downloads.start(model_name(await request.json()))
        return web.json_response({"download": job}, status=202)

    async def deployments(request):
        if request.method == "GET":
            return web.json_response({"deployments": manager.describe()})
        data = await request.json()
        activate = data.pop("activate", False) if isinstance(data, dict) else False
        if type(activate) is not bool:
            raise ValueError("activate must be boolean")
        if request.method == "PUT" and (not isinstance(data, dict) or data.get("name") != request.match_info["name"]):
            raise ValueError("deployment name must match URL")
        if administration:
            return web.json_response(await administration.change("deploy" if activate else "save", data), status=202)
        if isinstance(data, dict) and "python" in data:
            raise ValueError("engine executable paths can only be set in the local config")
        config = Deployment.parse(data)
        await manager.deploy(config)
        return web.json_response({"deployment": config.name, "status": "preparing"}, status=202)

    async def unload(request):
        if administration:
            return web.json_response(await administration.change("delete", request.match_info["name"]))
        await manager.unload(request.match_info["name"])
        return web.json_response({"status": "unloaded"})

    async def configuration(request):
        if administration is None:
            raise RuntimeError("persistent management requires a settings file")
        return web.json_response(administration.settings.public())

    async def runtimes(request):
        if environments is None:
            raise RuntimeError("runtime management is not configured")
        if request.method == "GET":
            return web.json_response(environments.describe())
        body = await request.json()
        if not isinstance(body, dict) or set(body) - {"engine", "device", "offline"} or not {"engine", "device"} <= set(body):
            raise ValueError("expected engine and device")
        return web.json_response(environments.start(body["engine"], body["device"], body.get("offline", False)), status=202)

    async def check_runtime(request):
        if environments is None:
            raise RuntimeError("runtime management is not configured")
        return web.json_response(await environments.check(request.match_info["name"]))

    async def protocol(request):
        return web.json_response({"version": "v1", "websocket": WS_PATH, "file": HTTP_PATH,
                                  "service": "/v1/service",
                                  "deployments": "/v1/deployments", "sample_rate": 16000,
                                  "encoding": "pcm_s16le", "channels": 1,
                                   "file_max_seconds": 60, "finals_immutable": True})

    async def benchmarks(request):
        from ..domain.benchmark_results import reference_results
        return web.json_response(reference_results())

    async def service(request):
        return web.json_response(service_description(), headers={"Cache-Control": "no-store"})

    async def admin_page(request):
        assets = Path(__file__).with_name("web")
        filename = {"/admin/app.js": "app.js", "/admin/style.css": "style.css", "/admin/settings-access.js": "settings-access.js",
                    "/admin/connection.js": "connection.js", "/admin/themes.js": "themes.js",
                    "/admin/model-labels.js": "model-labels.js"}.get(request.path, "index.html")
        response = web.FileResponse(assets / filename)
        response.headers.update({"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
                                 "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; "
                                 "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"})
        return response

    async def websocket(request):
        client = web.WebSocketResponse(max_msg_size=1024 * 1024, heartbeat=20)
        await client.prepare(request)
        task_id = ""
        try:
            first = await asyncio.wait_for(client.receive(), 10)
            if first.type != WSMsgType.TEXT:
                raise ValueError("请先发送 run-task")
            message = json.loads(first.data)
            if isinstance(message, dict) and isinstance(message.get("header"), dict):
                candidate = message["header"].get("task_id")
                task_id = candidate if isinstance(candidate, str) else ""
            task_id, params = parameters(message)
            model, revision = resolve_model(message["payload"])
            selected_options = manager.options(model, params)
            async with recognition(
                model, punctuation if params.get("punctuation_prediction_enabled", True) else "off",
                selected_options, revision=revision,
            ) as recognizer:
                await client.send_json(event(task_id, "task-started", {
                    "hotwords_submitted": len(selected_options["hotwords"])}))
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
                            return

                async def deadline():
                    await ended.wait()
                    await asyncio.sleep(manager.timeout(model))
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
            # A client may start the next utterance immediately after this event.
            # Wait for lease release, including worker-side disconnect cleanup.
            await client.send_json(event(task_id, "task-finished"))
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
                            error_code="SERVICE_CHANGED" if isinstance(error, ServiceChanged) else "INVALID_PARAMETER"
                            if isinstance(error, ValueError)
                            else "ASR_ERROR",
                            error_message=message,
                        )
                    )
        finally:
            await client.close()
        return client

    async def http_asr(request):
        body = await request.json()
        if not isinstance(body, dict):
            raise ValueError("HTTP 请求体必须为对象")
        model, revision = resolve_model(body)
        if request.headers.get("X-DashScope-SSE", "disable") != "disable":
            raise ValueError("本地 HTTP 接口使用完整 JSON 响应，实时识别请使用 WebSocket")
        source = body.get("input", {})
        params = body.get("parameters", {})
        if not isinstance(source, dict) or not isinstance(params, dict):
            raise ValueError("input 和 parameters 必须为对象")
        if (
            params.get("format") != "wav"
            or params.get("sample_rate", "16000") not in (16000, "16000")
            or set(params) - {"format", "sample_rate", "hotwords", "language"}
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
        selected_options = manager.options(model, params)
        async with recognition(model, punctuation, selected_options, mode="file", revision=revision) as recognizer:
            async def send():
                for offset in range(0, len(pcm), 6400):
                    await recognizer.audio(pcm[offset : offset + 6400])
                await recognizer.finish()

            async def receive():
                sentences = []
                while True:
                    sentence, last = await asyncio.wait_for(recognizer.receive(), manager.timeout(model))
                    if sentence and sentence["sentence_end"]:
                        sentences.append(sentence)
                    if last:
                        return sentences

            sender = asyncio.create_task(send())
            receiver = asyncio.create_task(receive())
            try:
                _, sentences = await asyncio.gather(sender, receiver)
            finally:
                sender.cancel()
                receiver.cancel()
                await asyncio.gather(sender, receiver, return_exceptions=True)
            return web.json_response({
                "request_id": str(uuid.uuid4()),
                "hotwords_submitted": len(selected_options["hotwords"]),
                "output": {"text": transcript(sentences), "sentences": sentences,
                           "sentence": sentences[-1] if sentences else None},
            })

    app.router.add_get("/health", health)
    for path in ("/", "/settings", "/admin", "/admin/", "/admin/app.js", "/admin/style.css",
                 "/admin/connection.js", "/admin/themes.js", "/admin/settings-access.js", "/admin/model-labels.js"):
        app.router.add_get(path, admin_page)
    app.router.add_get("/v1/keys", keys)
    app.router.add_post("/v1/keys", keys)
    app.router.add_patch("/v1/keys/{identifier}", keys)
    app.router.add_delete("/v1/keys/{identifier}", keys)
    app.router.add_get("/v1/protocol", protocol)
    app.router.add_get("/v1/benchmarks/reference", benchmarks)
    app.router.add_get("/v1/service", service)
    app.router.add_get("/v1/config", configuration)
    app.router.add_get("/v1/runtimes", runtimes)
    app.router.add_post("/v1/runtimes", runtimes)
    app.router.add_post("/v1/runtimes/{name}/check", check_runtime)
    app.router.add_get("/v1/devices", devices)
    app.router.add_get("/v1/models", models)
    app.router.add_put("/v1/models/active", activate)
    app.router.add_post("/v1/models/download", download)
    app.router.add_post("/v1/models/refresh", models)
    app.router.add_get("/v1/models/{name}/download-commands", download_commands)
    app.router.add_get("/v1/offline/packages", offline_packages)
    app.router.add_post("/v1/offline/packages", offline_packages)
    app.router.add_post("/v1/offline/packages/path", offline_path)
    app.router.add_post("/v1/offline/environments/{name}/install", install_offline_environment)
    app.router.add_post("/v1/models/{name}/runtime", model_runtime)
    app.router.add_get("/v1/deployments", deployments)
    app.router.add_post("/v1/deployments", deployments)
    app.router.add_put("/v1/deployments/{name}", deployments)
    app.router.add_delete("/v1/deployments/{name}", unload)
    app.router.add_get(WS_PATH, websocket)
    app.router.add_post(HTTP_PATH, http_asr)
    return app


def main(stop_event=None, started=None):
    from ..foundation.paths import configure_caches

    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description="Independent local ASR service")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--settings-local", action="store_true")
    mode.add_argument("--settings-remote", action="store_true")
    parser.add_argument("--settings-port", type=int)
    parser.add_argument("--no-open", action="store_true")
    mode.add_argument("--open-admin", action="store_true",
                        help="open the existing local service in a desktop window, then exit")
    parser.add_argument("--host", default=os.getenv("OPENLOCALASR_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.getenv("OPENLOCALASR_PORT", "10095")))
    parser.add_argument("--models-dir", default=str(models_directory()))
    parser.add_argument("--model", default=os.getenv("OPENLOCALASR_MODEL", ""))
    parser.add_argument("--config", default=os.getenv("OPENLOCALASR_CONFIG", str(data_directory() / "service.json")),
                        help="JSON file with a deployments array and optional default")
    parser.add_argument("--binary", help="path to the native WeNet websocket_server_main")
    parser.add_argument("--serving-mode", choices=("single", "shared"),
                        default=os.getenv("OPENLOCALASR_SERVING_MODE", "single"))
    parser.add_argument("--devices", default=os.getenv("OPENLOCALASR_DEVICES",
                        "single" if os.getenv("OPENLOCALASR_FUNASR_DEVICE") == "cuda" else "cpu"),
                        help="comma-separated replica devices, e.g. cpu or cuda:0,cuda:1")
    parser.add_argument("--compute-type", default="default")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--auto-download", action="store_true",
                        help="prepare missing startup model before loading")
    parser.add_argument(
        "--punctuation",
        choices=["off", "rule", "auto"],
        default=os.getenv("OPENLOCALASR_PUNCTUATION", "auto"),
    )
    args = parser.parse_args([] if stop_event is not None else None)
    if args.settings_local or args.settings_remote:
        from ..settings_proxy import launch

        port = args.settings_port if args.settings_port is not None else (10195 if args.settings_remote else 10295)
        if not 1 <= args.port <= 65535 or not 0 <= port <= 65535:
            parser.error("Invalid service or settings port")
        return launch("OpenLocalASR", f"http://127.0.0.1:{args.port}", args.settings_remote, port, not args.no_open)
    if args.open_admin:
        import webbrowser

        from ..desktop_window import open_window
        if not 1 <= args.port <= 65535:
            parser.error("--open-admin requires an existing service port (1..65535)")
        url = f"http://127.0.0.1:{args.port}/admin"
        if not open_window(url, "OpenLocalASR"):
            webbrowser.open(url)
        return
    configure_caches()
    os.environ["OPENLOCALASR_MODELS_DIR"] = str(Path(args.models_dir).resolve())
    environments = Environments(data_directory() / "runtimes", os.getenv("OPENLOCALASR_WHEELHOUSE"))
    manager = ServiceManager(args.models_dir, args.binary, environments, args.devices)
    try:
        settings = Settings(args.config)
        if args.model and not settings.data["deployments"]:
            from ..domain.model_registry import load_catalog
            spec = load_catalog(manager.root).get(args.model)
            if spec is None or spec.task != "asr":
                raise ValueError("unknown startup model")
            settings.save({"deployments": [{"name": args.model, "model": args.model,
                "devices": asyncio.run(manager.replica_devices(spec)), "compute_type": args.compute_type,
                "offline": args.offline, "auto_download": args.auto_download}]})
        configurations = [Deployment.parse(item) for item in settings.data["deployments"]]
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    administration = Administration(manager, settings, shared=args.serving_mode == "shared")
    app = create_app(manager, punctuation=args.punctuation, administration=administration,
                     environments=environments, listen_host=args.host)

    async def startup(app):
        if configurations:
            for config in configurations:
                if administration.shared or config.name == settings.data["default"]:
                    await manager.deploy(config)
            manager.active = settings.data["default"]

    async def cleanup(app):
        await administration.close()
        await environments.close()
        await manager.close()
        await asyncio.to_thread(funasr_punctuation.close)

    app.on_startup.append(startup)
    app.on_cleanup.append(cleanup)
    if stop_event is None:
        web.run_app(app, host=args.host, port=args.port, access_log=None)
    else:
        async def supervised():
            runner = web.AppRunner(app, handle_signals=False)
            try:
                await runner.setup()
                await web.TCPSite(runner, args.host, args.port).start()
                if started:
                    started()
                while not stop_event.is_set():
                    await asyncio.sleep(.1)
            finally:
                await runner.cleanup()
        asyncio.run(supervised())
