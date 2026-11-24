# OpenLocalASR recognition and model API v1

**English** | [简体中文](API.zh-CN.md)

Current DashScope-compatible subset and product model management, not a complete cloud API. See [user guide](user-guide.md) for installation/status captures. Typical caller: Portal's upstream adapter.

## Authentication and port

Default port 10095. All business HTTP/WS handshakes use `Authorization: Bearer <API Key>`, not Notes tokens. GET /health publicly returns service/model state.

## Realtime WebSocket

Path: /api-ws/v1/inference. One connection/task; close after completion. References: DashScope [client events](https://help.aliyun.com/zh/model-studio/paraformer-client-events), [server events](https://help.aliyun.com/zh/model-studio/paraformer-server-events).

### 1. Start

```json
{
  "header": { "action": "run-task", "task_id": "generated-UUID", "streaming": "duplex" },
  "payload": {
    "task_group": "audio",
    "task": "asr",
    "function": "recognition",
    "model": "funasr_sensevoice_small",
    "parameters": { "format": "pcm", "sample_rate": 16000, "punctuation_prediction_enabled": true },
    "input": {}
  }
}
```

Await header.event=task-started before audio. All responses retain task_id.

### 2. Upload and results

Binary little-endian PCM16, 16000 Hz, mono. Recommended chunks: 200 ms / 6400 bytes. Continuous responses:

```json
{
  "header": { "event": "result-generated", "task_id": "generated-UUID", "attributes": {} },
  "payload": {
    "output": {
      "sentence": {
        "sentence_id": 1,
        "begin_time": 100,
        "end_time": 1200,
        "text": "recognized text",
        "sentence_end": false,
        "heartbeat": false,
        "words": []
      }
    },
    "usage": null
  }
}
```

Replace intermediate results for the same sentence_id; only sentence_end=true finalizes. Times are milliseconds relative to task audio. This subset supplies sentence-level timing and empty words arrays. Offline FunASR/SenseVoice uses VAD/periodic re-recognition previews; streaming WeNet uses its own decoding.

### 3. Finish

```json
{
  "header": { "action": "finish-task", "task_id": "generated-UUID", "streaming": "duplex" },
  "payload": { "input": {} }
}
```

Await final result-generated/task-finished before closing. Failure uses task-failed with header.error_code/error_message, never fabricated success.

Supported parameters: format, sample_rate, punctuation_prediction_enabled. heartbeat may be supplied; WS ping/pong maintains connections. Other cloud parameters, including semantic segmentation, hotword-table IDs, emotion, and speaker diarization, are unimplemented and return parameter errors.

## HTTP WAV transcription

The Python FunASR and SenseVoice workers decode each complete WAV as one utterance; quiet speech does not have to cross a streaming energy threshold. The worker can boost a quiet signal by up to 32× while limiting peaks; digital silence and constant DC are not decoded. In live WS mode the same workers track local signal level in fixed 40 ms windows and flush residual audio on `finish-task`. Native libtorch models use their own decoder and endpoint rules. An empty transcript means no text was recognized; it is not a readiness test.

POST /api/v1/services/aigc/multimodal-generation/generation:

```json
{
  "model": "funasr_sensevoice_small",
  "input": {
    "messages": [
      {
        "role": "user",
        "content": [
          {
            "type": "input_audio",
            "input_audio": { "data": "data:audio/wav;base64,..." }
          }
        ]
      }
    ]
  },
  "parameters": { "format": "wav", "sample_rate": "16000" }
}
```

Supports 16 kHz mono PCM16 WAV Data URI, ≤60 seconds, body ≤4 MB. No public file URLs, context messages, or SSE; use WS for realtime results. Response: `{"request_id":"...","output":{"text":"complete text","sentences":[...],"sentence":{...}}}`.

## Management

`GET /settings` serves a static browser client. Reading model state and switching still require the Bearer key. `GET /v1/models` includes `devicePolicy` and `replicas` (device UUID or `cpu`, current sessions and requests assigned since activation). A session stays on its assigned replica until closed. Switching stops every previous replica before loading the new active model.

- GET /v1/models: active/status/error/sessions, catalog/download progress. Each entry has `streamingMode`: `native` for incremental decoder state, `segmented` for offline segment decoding (with optional previews), `not-applicable` for punctuation. It does not change the WS message format.
- POST /v1/models/download: `{"model":"model-name"}` → 202.
- PUT /v1/models/active: `{"model":"installed-model-name"}` → asynchronous 202, or 409 during sessions.
- No configured model: unconfigured. Missing/failed requested model: error. Inspect loading/ready explicitly. Download requires separate activation; 202 is not readiness.

HTTP errors use JSON code/message: parameters 400, authentication 401, not-ready/model-conflict 409. Management bodies must be objects with nonempty string model; arrays/null/wrong types give 400 INVALID_PARAMETER without downloading/switching. HTTP audio/WS controls validate nested types too; WS errors use task-failed / INVALID_PARAMETER.
