"""公共协议回归：真实 HTTP/WS，模拟内层模型，不需要模型权重。"""

import asyncio
import base64
import io
import json
import tempfile
import unittest
import uuid
import wave
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from aiohttp import ClientSession, WSServerHandshakeError
from aiohttp.test_utils import TestServer
from websockets.exceptions import ConnectionClosedError
from websockets.legacy.client import WebSocketClientProtocol
from websockets.legacy.server import serve

from openlocalasr.api.server import HTTP_PATH, WS_PATH, Recognizer, create_app, transcript
from openlocalasr.domain.deployments import session_options
from openlocalasr.storage.access_keys import AccessKeys


class EndpointTranscriptTests(unittest.TestCase):
    def test_final_segments_preserve_word_boundaries(self):
        for parts, expected in [
            (["ask not", "", "what you can do"], "ask not what you can do"),
            (["Good.", "Next sentence"], "Good. Next sentence"),
            (["hello ", "world"], "hello world"),
            (["我认为", "跑步很重要"], "我认为跑步很重要"),
        ]:
            self.assertEqual(transcript([{"text": part} for part in parts]), expected)


class ApiTests(unittest.IsolatedAsyncioTestCase):
    async def test_failed_file_upload_cancels_pending_results_and_releases_lease(self):
        cancelled = asyncio.Event()

        async def stalled(recognizer):
            try:
                await asyncio.Future()
            finally:
                cancelled.set()

        wav = io.BytesIO()
        with wave.open(wav, "wb") as audio:
            audio.setparams((1, 2, 16000, 0, "NONE", ""))
            audio.writeframes(bytes(3200))
        body = {"model": "test", "parameters": {"format": "wav", "sample_rate": 16000},
                "input": {"messages": [{"role": "user", "content": [{"input_audio": {
                    "data": "data:audio/wav;base64," + base64.b64encode(wav.getvalue()).decode()}}]}]}}
        with patch.object(Recognizer, "audio", AsyncMock(side_effect=ConnectionError("upload failed"))), \
                patch.object(Recognizer, "receive", stalled):
            async with self.client.post(self.server.make_url(HTTP_PATH), json=body,
                                        headers={"Authorization": "Bearer test-key"}, timeout=2) as response:
                self.assertEqual(response.status, 502)
        self.assertTrue(cancelled.is_set())
        self.assertEqual(self.manager.sessions, 0)

    async def test_http_final_survives_worker_disconnect_during_cleanup(self):
        close_socket = WebSocketClientProtocol.close

        async def peer_closed(socket, *args, **kwargs):
            await close_socket(socket, *args, **kwargs)
            raise ConnectionClosedError(None, None)

        with patch.object(WebSocketClientProtocol, "close", peer_closed):
            await self.test_http_wav_contract()
        self.assertEqual(self.manager.sessions, 0)

    async def asyncSetUp(self):
        self.received = bytearray()

        async def worker(socket):
            self.worker_start = json.loads(await socket.recv())
            self.assertEqual(self.worker_start["signal"], "start")
            await socket.send('{"type":"server_ready"}')
            async for data in socket:
                if isinstance(data, bytes):
                    self.received.extend(data)
                    await socket.send(
                        json.dumps({"type": "partial_result", "nbest": [{"sentence": "错词"}]})
                    )
                else:
                    await socket.send(
                        json.dumps(
                            {
                                "type": "final_result",
                                "nbest": [
                                    {
                                        "sentence": "最终正确文本。",
                                        "word_pieces": [{"start": 100, "end": 900}],
                                    }
                                ],
                            }
                        )
                    )
                    await socket.send('{"type":"speech_end"}')
                    break

        self.worker = await serve(worker, "127.0.0.1", 0)
        outer = self

        class Manager:
            sessions = 0
            active = "test"
            revision = "revision-one"
            downloads = SimpleNamespace(entries=lambda _, **kwargs: [])

            def timeout(self, model):
                return 60

            def options(self, model, params):
                parsed = session_options(params)
                if parsed["hotwords"] or parsed["language"]:
                    raise ValueError("fixture model does not support session options")
                return parsed

            def status(self):
                return {"status": "ready", "active": self.active, "sessions": self.sessions,
                        "deployments": [{"name": self.active, "model": "fixture-model", "revision": self.revision,
                                         "capabilities": {"inputs": ["file", "realtime"],
                                                          "inference": "offline_segments", "previews": True}}]}

            @asynccontextmanager
            async def acquire(self, model):
                if model != "test":
                    raise ValueError("unknown model")
                self.sessions += 1
                try:
                    yield "ws://127.0.0.1:%d" % outer.worker.sockets[0].getsockname()[1]
                finally:
                    self.sessions -= 1

        self.manager = Manager()
        results = Path(__file__).resolve().parents[1] / 'test-results'
        results.mkdir(exist_ok=True)
        self.key_directory = tempfile.TemporaryDirectory(dir=results)
        self.keys = AccessKeys(Path(self.key_directory.name) / 'auth.sqlite3')
        self.server = TestServer(create_app(self.manager, "test-key", "off", access_keys=self.keys))
        await self.server.start_server()
        self.client = ClientSession()

    async def asyncTearDown(self):
        await self.client.close()
        await self.server.close()
        self.worker.close()
        await self.worker.wait_closed()
        self.key_directory.cleanup()

    async def test_recognition_key_http_ws_and_revocation(self):
        issued = self.keys.create({'name': 'Portal fixture'})
        headers = {'Authorization': 'Bearer ' + issued['key']}
        body = self.wav_body()
        body.pop('model')
        async with self.client.post(self.server.make_url(HTTP_PATH), json=body, headers=headers) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual((await response.json())['output']['text'], '最终正确文本。')
        task = str(uuid.uuid4())
        async with self.client.ws_connect(self.server.make_url(WS_PATH), headers=headers) as ws:
            message = self.run_task(task)
            message['payload'].pop('model')
            await ws.send_json(message)
            self.assertEqual((await ws.receive_json())['header']['event'], 'task-started')
            self.keys.change(issued['credential']['id'])
            await ws.send_bytes(bytes(6400))
            await ws.receive_json()
            await ws.send_json({'header': {'action': 'finish-task', 'task_id': task}})
            self.assertEqual((await ws.receive_json())['payload']['output']['sentence']['text'], '最终正确文本。')
            self.assertEqual((await ws.receive_json())['header']['event'], 'task-finished')
        async with self.client.post(self.server.make_url(HTTP_PATH), json=body, headers=headers) as response:
            self.assertEqual(response.status, 401)
        with self.assertRaises(WSServerHandshakeError) as failure:
            await self.client.ws_connect(self.server.make_url(WS_PATH), headers=headers)
        self.assertEqual(failure.exception.status, 401)
        self.assertEqual(self.manager.sessions, 0)

    def run_task(self, task):
        return {
            "header": {"action": "run-task", "task_id": task, "streaming": "duplex"},
            "payload": {
                "task_group": "audio",
                "task": "asr",
                "function": "recognition",
                "model": "test",
                "parameters": {"format": "pcm", "sample_rate": 16000},
                "input": {},
            },
        }

    async def test_authentication_and_public_health(self):
        async with self.client.get(self.server.make_url("/health")) as response:
            self.assertEqual(response.status, 200)
        async with self.client.get(self.server.make_url("/v1/models")) as response:
            self.assertEqual(response.status, 401)
        with self.assertRaises(WSServerHandshakeError):
            await self.client.ws_connect(self.server.make_url(WS_PATH))
        async with self.client.get(self.server.make_url("/v1/service")) as response:
            self.assertEqual(response.status, 401)

    async def test_service_discovery_and_server_selected_ws_model(self):
        async with self.client.get(self.server.make_url("/v1/service"),
                                   headers={"Authorization": "Bearer test-key"}) as response:
            self.assertEqual(response.status, 200)
            data = await response.json()
            self.assertEqual(data["active"]["model"], "fixture-model")
            self.assertEqual(data["selection"], "active")
            self.assertEqual(data["interfaces"]["file"]["maxRecordingMs"], 60000)
            self.assertEqual(response.headers["Cache-Control"], "no-store")
        async with self.client.ws_connect(self.server.make_url(WS_PATH),
                                          headers={"Authorization": "Bearer test-key"}) as ws:
            message = self.run_task(str(uuid.uuid4()))
            message["payload"].pop("model")
            message["payload"]["expected_revision"] = data["active"]["revision"]
            await ws.send_json(message)
            self.assertEqual((await ws.receive_json())["header"]["event"], "task-started")

    async def test_changed_service_revision_rejects_http_and_ws_before_inference(self):
        body = self.wav_body()
        body.pop("model")
        body["expected_revision"] = "old-revision"
        async with self.client.post(self.server.make_url(HTTP_PATH), json=body,
                                    headers={"Authorization": "Bearer test-key"}) as response:
            self.assertEqual(response.status, 409)
            self.assertEqual((await response.json())["code"], "SERVICE_CHANGED")
        async with self.client.ws_connect(self.server.make_url(WS_PATH),
                                          headers={"Authorization": "Bearer test-key"}) as ws:
            message = self.run_task(str(uuid.uuid4()))
            message["payload"].pop("model")
            message["payload"]["expected_revision"] = "old-revision"
            await ws.send_json(message)
            error = (await ws.receive_json())["header"]
            self.assertEqual(error["event"], "task-failed")
            self.assertEqual(error["error_code"], "SERVICE_CHANGED")
        self.assertEqual(self.received, b"")
        self.assertEqual(self.manager.sessions, 0)

    async def test_revision_is_checked_again_after_waiting_for_admission(self):
        @asynccontextmanager
        async def switched_during_admission(model):
            self.manager.revision = "replacement-during-admission"
            yield "ws://127.0.0.1:1"
        body = self.wav_body()
        body.pop("model")
        body["expected_revision"] = self.manager.revision
        with patch.object(self.manager, "acquire", switched_during_admission):
            async with self.client.post(self.server.make_url(HTTP_PATH), json=body,
                                        headers={"Authorization": "Bearer test-key"}) as response:
                self.assertEqual(response.status, 409)
                self.assertEqual((await response.json())["code"], "SERVICE_CHANGED")
        self.assertEqual(self.received, b"")

    async def test_server_selected_http_model_and_invalid_revision(self):
        body = self.wav_body()
        body.pop("model")
        body["expected_revision"] = self.manager.revision
        async with self.client.post(self.server.make_url(HTTP_PATH), json=body,
                                    headers={"Authorization": "Bearer test-key"}) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual((await response.json())["output"]["text"], "最终正确文本。")
        for value in (None, 0, [], ""):
            body["expected_revision"] = value
            async with self.client.post(self.server.make_url(HTTP_PATH), json=body,
                                        headers={"Authorization": "Bearer test-key"}) as response:
                self.assertEqual(response.status, 400)

    async def test_invalid_management_json_is_rejected_before_model_work(self):
        self.manager.start = AsyncMock()
        self.manager.downloads.start = Mock()
        for body in ([], None, 1, True, "bad", {}, {"model": []}, {"model": " "}):
            for method, route in (("PUT", "/v1/models/active"), ("POST", "/v1/models/download")):
                async with self.client.request(
                    method,
                    self.server.make_url(route),
                    data=json.dumps(body),
                    headers={
                        "Authorization": "Bearer test-key",
                        "Content-Type": "application/json",
                    },
                ) as response:
                    self.assertEqual(response.status, 400, body)
                    self.assertEqual((await response.json())["code"], "INVALID_PARAMETER")
        self.manager.start.assert_not_called()
        self.manager.downloads.start.assert_not_called()

    async def test_nested_http_and_ws_control_types_are_parameter_errors(self):
        for messages in ([None], [1], "x", {"0": {}}, [{"role": "user", "content": [None]}]):
            async with self.client.post(
                self.server.make_url(HTTP_PATH),
                json={
                    "model": "test",
                    "parameters": {"format": "wav"},
                    "input": {"messages": messages},
                },
                headers={"Authorization": "Bearer test-key"},
            ) as response:
                self.assertEqual(response.status, 400)
        async with self.client.ws_connect(
            self.server.make_url(WS_PATH), headers={"Authorization": "Bearer test-key"}
        ) as ws:
            await ws.send_json(self.run_task(str(uuid.uuid4())))
            self.assertEqual((await ws.receive_json())["header"]["event"], "task-started")
            await ws.send_json([])
            self.assertEqual((await ws.receive_json())["header"]["error_code"], "INVALID_PARAMETER")
        self.assertEqual(self.manager.sessions, 0)

    async def test_dashscope_streaming_contract(self):
        task = str(uuid.uuid4())
        async with self.client.ws_connect(
            self.server.make_url(WS_PATH), headers={"Authorization": "Bearer test-key"}
        ) as ws:
            await ws.send_json(self.run_task(task))
            started = await ws.receive_json()
            self.assertEqual(
                started["header"], {"event": "task-started", "task_id": task, "attributes": {}}
            )
            await ws.send_bytes(bytes(6400))
            partial = await ws.receive_json()
            self.assertFalse(partial["payload"]["output"]["sentence"]["sentence_end"])
            await ws.send_json(
                {
                    "header": {"action": "finish-task", "task_id": task, "streaming": "duplex"},
                    "payload": {"input": {}},
                }
            )
            final = await ws.receive_json()
            self.assertEqual(final["payload"]["output"]["sentence"]["text"], "最终正确文本。")
            self.assertTrue(final["payload"]["output"]["sentence"]["sentence_end"])
            self.assertEqual(final["payload"]["output"]["sentence"]["begin_time"], 100)
            self.assertEqual((await ws.receive_json())["header"]["event"], "task-finished")
        self.assertEqual(len(self.received), 6400)
        self.assertNotIn("openlocalasr_mode", self.worker_start)
        self.assertEqual(self.manager.sessions, 0)

    async def test_invalid_format_or_task_id_fails_and_releases_session(self):
        for bad_format in (True, False):
            task = str(uuid.uuid4())
            async with self.client.ws_connect(
                self.server.make_url(WS_PATH), headers={"Authorization": "Bearer test-key"}
            ) as ws:
                message = self.run_task(task)
                if bad_format:
                    message["payload"]["parameters"]["format"] = "mp3"
                await ws.send_json(message)
                event = await ws.receive_json()
                if not bad_format:
                    self.assertEqual(event["header"]["event"], "task-started")
                    await ws.send_json(
                        {"header": {"action": "finish-task", "task_id": str(uuid.uuid4())}}
                    )
                    event = await ws.receive_json()
                self.assertEqual(event["header"]["event"], "task-failed")
            self.assertEqual(self.manager.sessions, 0)

    def wav_body(self):
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(16000)
            wav.writeframes(bytes(6400))
        return {
            "model": "test",
            "input": {
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "input_audio",
                                "input_audio": {
                                    "data": "data:audio/wav;base64,"
                                    + base64.b64encode(buffer.getvalue()).decode()
                                },
                            }
                        ],
                    }
                ]
            },
            "parameters": {"format": "wav", "sample_rate": "16000"},
        }
    async def test_http_wav_contract(self):
        body = self.wav_body()
        async with self.client.post(
            self.server.make_url(HTTP_PATH), json=body, headers={"Authorization": "Bearer test-key"}
        ) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual((await response.json())["output"]["text"], "最终正确文本。")
            self.assertEqual(self.worker_start["openlocalasr_mode"], "utterance")
