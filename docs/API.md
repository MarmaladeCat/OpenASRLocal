# OpenLocalASR recognition and model API v1

**English** | [简体中文](API.zh-CN.md)

Current DashScope-compatible subset and product model management, not a complete cloud API. See [user guide](user-guide.md) for installation/status captures. Typical caller: Portal's upstream adapter.

## Authentication and port

Management-only `POST /v1/offline/packages/path` accepts exactly `{"path":"<absolute backend .zip or .tar.bz2 file>"}`.
It returns 202 with the same import-job schema as upload; poll `GET /v1/offline/packages`.
Invalid/missing/unreadable/non-regular/link paths return 400 without file contents; busy import
admission returns the existing service-unavailable error. The server snapshots the source before
the existing bounded validation/transactional import. Recognition keys receive 403; unauthenticated
requests receive 401. Existing `POST /v1/offline/packages` binary upload remains unchanged.

Default port 10095. All business HTTP/WS handshakes use `Authorization: Bearer <API Key>`, not Notes tokens. GET /health publicly returns service/model state.

Initialize a management password in `/admin`; configuration/environment keys do not grant access.
Management uses short-lived Bearer sessions; these cannot call recognition endpoints (403).
Issued recognition keys allow only `GET /v1/service`, `GET /v1/protocol`, the recognition WS handshake
and HTTP transcription. They receive 403 `FORBIDDEN` on management routes; invalid/disabled/revoked
keys receive 401 `UNAUTHORIZED`. Public assets and `/health` need no key.

### Recognition key management

All following routes require a management session and return `Cache-Control: no-store`:

- `GET /v1/keys` → `{"keys":[...]}` with `id`, `name`, `enabled`, `created_at`, `revoked_at` (null until revoked).
- `POST /v1/keys` with `{"name":"Portal"}` → 201 `{"key":"...","credential":{...}}`.
  The full generated token is returned only here; list/configuration never return tokens or digests.
- `PATCH /v1/keys/{id}` with `name` and/or boolean `enabled` → updated key list.
- `DELETE /v1/keys/{id}` permanently revokes the key → updated key list. Revoked records remain visible
  and cannot be re-enabled. Disable/revoke affects new requests; admitted recognition may finish.

Names contain 1–100 non-control characters. Key state is atomically persisted beside the service
configuration, survives restart and is independent of deployment changes. A storage failure does not
change the in-memory credential state. See [administration](administration.md) for storage/upgrade details.

### Browser authentication

Public `GET /v1/admin/auth/status` returns `initialized`, `passwordMinLength`, and, before setup,
`setupChallenge` (valid ten minutes, bound to peer/host and consumed once). Public JSON endpoints:

- `POST /v1/admin/auth/setup`: `password`, `confirmPassword`, `setupChallenge`; returns 201
  once. Mismatched passwords return 400. Once initialized, further attempts return 409
  (`ALREADY_INITIALIZED`), including a competing setup window with a valid challenge.
- `POST /v1/admin/auth/login`: `password`; returns 200.

Both return `token` and `expiresInMs` (1800000). Authenticated JSON endpoints:
`POST /v1/admin/auth/logout` invalidates the current session; `POST /v1/admin/auth/password` accepts
`currentPassword`, `password`, `confirmPassword`, invalidates all prior sessions and returns a new one.
Passwords require 12–1024 characters. Origin/loopback-host checks apply, and authentication attempts
are rate-limited. Sessions are memory-only and expire on restart. Credentials never enter service configuration.

### Deployment evaluation

`POST /v1/deployments` accepts boolean `activate` (default false). True atomically saves/selects the
profile and starts actual loading. Each replica runs one warmup and three timed inferences on fixed
three-second synthetic audio before ready. `GET /v1/deployments` exposes replica `load_seconds` and
`benchmark`: `status`, `kind`, `audio_seconds`, `sample_sha256`, `warmup_runs`, `runs`, `completed_runs`,
`device`, `samples_seconds`, and on success `median_seconds`, `rtf`, `speed_factor`, `measured_at`.
Errors include `error`; measurements are in memory and repeat on loading. Replica `evaluating` maps
to public service `loading`; failed probes prevent readiness.

Management-only `GET /v1/benchmarks/reference` returns packaged FLEURS metadata, `columns`,
and `asr`/`online` row arrays. `date` identifies the local evaluation; `online_date` identifies the
historical online evaluation. `hardware` contains English/Chinese descriptions, and `manifest_sha256`
identifies the frozen corpus. Missing numeric measurements are null. These are recorded corpus
results, separate from live deployment speed probes;
see [evaluation interpretation](administration.md#evaluation-results).

## Offline model and environment management

All routes below require a management session; recognition keys receive 403.

- `GET /v1/models` and `POST /v1/models/refresh` return fresh local model availability and
  `models_directory` (server path); refreshing does not download or activate models.
- `GET /v1/models/{name}/download-commands` returns `model`, `directory`, `repository`, `revision`,
  `note` and `commands`, each with `tool`, `posix`, `powershell` and `cmd` strings.
- `POST /v1/offline/packages` streams a raw `application/zip` body, up to 32 GiB, and returns
  202 `{id,status:"verifying",error:"",bytes}`. It accepts one upload/import at a time.
- `GET /v1/offline/packages` returns `environments`, `jobs` and `max_upload_bytes`. Import jobs
  settle to `ready` with `result.models` (`id`, `status: imported|reused`) and optional
  `result.environments` (all imported sets). `result.environment` is retained when there is exactly
  one set, otherwise null. Failures settle to `error` with an explanation. Completed jobs are memory-only (latest 20).
- `POST /v1/offline/environments/{name}/install` starts installation of an imported dependency set
  and returns 202. Track installation through existing `GET /v1/runtimes`; ready environments include
  their `fingerprint`, `target`, recipe requirements/constraints and module check. Repeating an
  identical installation rechecks the existing prefix before reuse.

For complete model packages `ready` includes per-model offline installation (`--no-index --no-deps`),
`pip check` and import probes. `result.runtimes[]` includes `model`, `name`, `device`, `provider`,
`reused`, `status` and `check`. Weights-only and unbound dependency sets return an empty array.
Import does not activate a model. Import target/version/inventory errors surface in the background job;
invalid upload requests return 400 and busy admission returns 409. Existing 4 MiB JSON/recognition
limits are unchanged. See the [bundle format and conflict rules](offline-packages.md).

## Standalone downloader

The service also exposes the shared download API at `/admin/downloads/api`: `GET catalog`,
`GET/POST settings`, `POST plan`, `POST preparations`, `GET/POST jobs`,
`POST jobs/{id}/cancel` and `GET jobs/{id}/export`, with the standalone schemas below.
These require the existing management Bearer session; recognition keys are rejected.
`POST /admin/downloads/api/jobs/{id}/import` accepts a completed download ID and returns
202 with an offline-import job. Monitor `/v1/offline/packages`, then install its environments normally.
Arbitrary filesystem paths are not accepted, and completed exports remain reusable.
No embedded `quit` endpoint exists. The static embedded page/assets are public like `/admin`;
all data and operations remain authenticated.

Embedded settings always expose the current service host target. Settings, plan, preparation and
job submissions reject foreign targets with 400, including explicit-network submissions; omitted
targets resolve to the host. Saved defaults are copied into each new task. Subsequent settings
changes cannot modify active/queued task sources. Retry retains that snapshot; create a new task
to apply changed sources. Both service UI creation paths request `auto_import:true`; API clients
can still create export-only tasks by omitting it. Import remains within FIFO ownership and only
successful publication adds `import_result`. Export endpoints retain real completed archives.

The downloader is a separate listener, default `127.0.0.1:10096`. Every resource requires its
startup key via the keyed entry URL/browser cookie or `Authorization: Bearer <startup-key>`;
LocalASR management and recognition keys cannot authorize it. POST bodies use JSON and same-origin checks.

- `GET /api/catalog`: catalog, wheel availability, work directory.
  Each model includes `family` for one-card adapter grouping, category, languages, capabilities, runtime profile, fixed file inventory and
  exact model-ID benchmark. `benchmark_reference` is the same authored record as Settings.
- `GET /api/settings`: applied preferences: `network`, `mirror`, `hf_source`, `torch_source`,
  `recipes`, `work_directory`, `export_directory`, `target`. Target accepts `windows-amd64`, `linux-amd64`, `linux-arm64`
  or their returned platform objects (CPython 3.12, Linux glibc 2.36). Null means not yet selected.
  `network.connection` is `direct`, `proxy` or `environment`; direct removes all inherited proxy variables.
  `POST /api/settings` validates/saves the same object atomically for
  subsequent jobs. Non-sensitive fields persist; the proxy is session-only. Changing directory
  while jobs are active returns 409; invalid/unwritable/locked targets return 400.
- `POST /api/plan`: `{models:[...],device:"cpu"|"cuda",include_environments:true,recipes:{...}}`;
  accepts optional `target`, otherwise uses the saved target (legacy fallback: host).
  In both hosts, omitting `device` targets CUDA unless the PyTorch source specifies CPU.
  CPU-only models get CPU recipes. The same rules apply to preparation and job selections.
  The catalog offers `qwen3_asr_06b`; explicit `qwen3_asr_0_6b` still means the separate
  Transformers checkpoint. Requesting both formats together returns 400. Historical measurements
  stay in the [corpus report](fleurs-200/README.md); catalog and reference views omit the legacy row.
  Returns model assets/parameters, one environment per selected model when requested, and the selected target.
- `POST /api/preparations`: `{selection:<plan-input>}` uses saved settings and recipes.
  Saved-settings requests require a selected target; jobs bind it to the verified inventory.
  Legacy clients may supply an explicit per-task `network:{hf_endpoint,index_url,torch_index,proxy}`.
  returns 202 with `kind:"preparation"`. Poll jobs until ready; `result.plan` then contains exact
  model/dependency files and deduplicated byte totals. `locked:true` environment groups contain
   metadata-resolved wheels; expanded estimates exist only when known. This compatibility endpoint
   is not used by the single-action UI.
- `POST /api/jobs`: `{selection:<plan-input>}` uses saved settings,
  or an explicit per-task `network` object. Optional absolute `export_directory` overrides the
  default without relocating caches. Embedded callers may set `auto_import:true`; export then
  imports locally within the same FIFO slot, including checks in `import_result.runtimes`.
  For complete packages, standalone `result.runtimes` requires a checked `ready` entry per
  model on a compatible host. `target_install_required` means installation is deferred to a
  compatible destination, including when only the host glibc is too old. The endpoint
  returns 202 with a queued job. At most eight queued/running jobs, processed sequentially.
   The worker verifies the full inventory and automatically transfers/packages under the same job ID.
   Optional `prepared_id` reuses a compatible verified selection and sources; mismatches fail.
   Preparation-only jobs have no downloadable ZIP.
- `GET /api/jobs`: progress and retained results. Status is `queued`, `running`, `paused`, `stopped`,
   `ready`, `error` or legacy `cancelled`. `stage` is `verification`, `download`, `packaging`, `import` or `complete`;
   `phase` and received/total bytes describe the current operation, not overall task percentage.
   `verification` retains group/name/version/bytes/state results separately from `components`,
   which holds model and environment-file transfer states and received bytes.
   Index discovery may precede a known version or size. `plan.prepared` and `verified_at` record
   successful verification; `created_at` is the submission timestamp (Unix seconds).
   `directory` identifies this task's unique
  `tasks/<id>/` directory; its export is separate from other jobs and the shared cache.
  Completed downloads expose `export_path` (absolute filename) and `export_directory` on the
  downloader host while the final regular file exists and matches the recorded size and name.
  This includes retained ZIP tasks. Polling does not rehash archives. Absence of `export_path`
  means there is no currently usable export; `directory` is the task workspace.
- `POST /api/jobs/{id}/cancel`: cancels the owned worker tree.
- `GET /api/sources`: shared PyPI/HF presets with stable IDs, bilingual labels and URLs.
- `POST /api/source-latency`: `{group: "pypi" | "hf", network: <task network>}`.
  Returns `sources` with `id`, `status`, nullable `rtt_ms` and, for HTTP responses, `http_status`.
  Only fixed presets are contacted; custom destination URLs are never probed. Busy responses include
  `Retry-After` (delta seconds, including an active batch's bounded completion allowance).
  The UI bounds each opening to 30 seconds/six admission requests, honoring Retry-After with
  small positive jitter; success or cancellation ends the transaction. One batch/five seconds,
  three concurrent HEAD requests, three seconds each; a busy server returns 429.
  Disconnect cancels outstanding probes. Results and credentials are not persisted.
  Same authentication/origin boundary and `/admin/downloads` prefix apply in the service.
  See [source semantics](download-sources.md). Verified archive `download_bytes` may be null when
  the source supplies a pinned digest/revision without an exact length; aggregate totals then remain null.
- `POST /api/jobs/{id}/pause|stop`: terminate the owned worker tree and retain resumable caches.
  Persist `paused`/`stopped`; neither resumes automatically.
- `POST /api/jobs/{id}/resume|retry`: enqueue the same paused/stopped/failed task, retaining its ID,
  sources and verified files. Export retries do not redownload valid content.
- `POST /api/jobs/{id}/delete`: stop execution, remove the record and private cache, retaining shared
  models/wheels and exported artifacts.
- `GET /api/jobs/{id}/export`: authenticated completed tar.bz2 (legacy tasks retain ZIP).
- `POST /api/quit`: stops the listener and unfinished jobs.

These private downloader routes do not change the recognition protocol v1. See
[downloader use and file schemas](offline-packages.md).

`POST /v1/offline/packages` accepts `application/x-bzip2`, `application/zip` or
`application/octet-stream`; content is validated independently of its extension. Tar archives use
manifest-first regular files and the v1/v2/v3 manifest/hash contract.

## Active-service discovery

Authenticated `GET /v1/service` returns `service: "OpenLocalASR"`, `protocolVersion: 1`,
`selection: "active"`, `servingMode` (`single` or `shared`), `status`, and `active`.
`active` is null when unconfigured; otherwise it contains deployment `name`, catalog `model`,
opaque `revision`, and `capabilities`. This is a read-only snapshot, not a selectable model list.
Only `status: "ready"` permits recognition. Loading/error states still return HTTP 200 for display.
Responses are not cached and contain no executable paths or credentials.

`capabilities.inputs` lists `realtime` and/or `file`; `inference` distinguishes `native_streaming`
from `offline_segments`. WebSocket alone does not imply native incremental inference.
`previews`, `hotwords`, `max_hotwords`, and `language` describe model-specific behavior.
`interfaces.realtime.path` and `interfaces.file.path` advertise the endpoints below;
`interfaces.file.maxRecordingMs` is 60000. `audio` describes PCM16/16000 Hz/mono;
`recognitionTimeoutMs` gives the final-result budget, including slower CPU deployments.

New clients omit `model` and follow LocalASR's active deployment. Send `active.revision` as
`expected_revision` in the WS run-task payload or top-level HTTP body. This guards the snapshot;
it does **not** select or activate a model. A different active deployment, replacement or restart
invalidates it: HTTP 409 `SERVICE_CHANGED`, or WS `task-failed` / `SERVICE_CHANGED`, before inference.
The check is repeated after queued admission. Admitted tasks retain their model until completion.
File clients bind the revision before recording and submit it after recording. Do not automatically
replay audio after a conflict; discover again for a new task. Legacy clients may still send an explicit
deployment `model`; Portal does not use that selection mechanism. Administration stays in LocalASR.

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
    "expected_revision": "revision-from-v1-service",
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

Replace intermediate results for the same sentence_id; only sentence_end=true finalizes. Times are milliseconds relative to task audio. This subset supplies approximate sentence-level timing and empty words arrays. Offline adapters may skip previews during burst uploads or slow inference; a final can arrive without a preview. sherpa-onnx uses its incremental decoder. Published finals are immutable.

### 3. Finish

```json
{
  "header": { "action": "finish-task", "task_id": "generated-UUID", "streaming": "duplex" },
  "payload": { "input": {} }
}
```

Await final result-generated/task-finished before closing. Failure uses task-failed with header.error_code/error_message, never fabricated success.

Supported parameters: format, sample_rate, punctuation_prediction_enabled, optional hotwords (string array) and language (engine-specific string). See [capabilities and limits](shared-service.md); unsupported options fail. task-started includes payload.hotwords_submitted, the deduplicated count passed to the engine. heartbeat may be supplied; WS ping/pong maintains connections. Other cloud parameters, including semantic segmentation, hotword-table IDs, emotion, and speaker diarization, are unimplemented and return parameter errors.

## HTTP WAV transcription

POST /api/v1/services/aigc/multimodal-generation/generation:

```json
{
  "expected_revision": "revision-from-v1-service",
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

HTTP recognition also accepts parameters.hotwords and parameters.language and returns hotwords_submitted. Offline file inference avoids preview re-decodes; native streaming adapters consume and finish files internally.

- GET /v1/deployments: per-deployment states, configs, capabilities and replica capacity.
- POST /v1/deployments: a deployment object → asynchronous preparation (202), e.g. `{"name":"live","model":"zipformer_zh_en","devices":["cpu"],"auto_download":true}`.
- DELETE /v1/deployments/{name}: drain existing sessions, then unload; completes after draining.
- GET /v1/devices: CPU/NVIDIA inventory and CUDA visibility, not inference verification.

- GET /v1/models: active/status/error/sessions, catalog/download progress.
- Each catalog entry includes `execution`: model-owned `engine` (null when no managed installer),
  `adapter`, `devices` and backend-indexed `precisions`. Unsupported device/precision combinations fail
  before saving or preparing a deployment. Language/hotwords follow the existing `capabilities`.
- POST /v1/models/{catalog-id}/runtime: `{"device":"cpu","offline":false}` → 202 installation job.
  The engine is derived from the model; unsupported backends or extra fields are rejected.
- POST /v1/models/download: `{"model":"model-name"}` → 202.
- PUT /v1/models/active: `{"model":"deployment-name"}` → 200, persist a deployment name or installed catalog ID. Single mode unloads the previous deployment; switching during an active session or load returns 409.
- No configured model: unconfigured. Missing/failed requested model: error. Inspect loading/ready explicitly. Download requires separate activation; 202 is not readiness.

HTTP errors use JSON code/message: parameters 400, authentication 401, not-ready/model-conflict 409. Management bodies must be objects with nonempty string model; arrays/null/wrong types give 400 INVALID_PARAMETER without downloading/switching. HTTP audio/WS controls validate nested types too; WS errors use task-failed / INVALID_PARAMETER.

`POST /v1/deployments` creates or replaces; `PUT /v1/deployments/{name}` requires a matching body name.
Updates drain existing sessions before replacement. Deletes also remove desired state. Config is
persisted before applying changes, and restored on restart. `GET /v1/config` omits executable paths.
`runtime: "auto"` (default) prefers the exact model, engine and backend binding. A missing or damaged
bound runtime fails loading. Explicit runtime names must match the model and device. Replicas report
`runtime` and `placement` (Python workers report the device, plus GPU name, UUID in inventory
format including the `GPU-` prefix, and CUDA version
after a successful CUDA probe and load). Browser changes of model do not inherit another model's local
interpreter override. Deployments can set default `hotwords`/`language`; request options override
defaults, including an explicit empty hotword array. Executable `python` paths are local-file-only.
`GET /v1/protocol` describes common wire paths and limits. All models use these same endpoints.
`/admin`, `/settings` (the same console) and static assets are public; API access still needs Bearer auth. For runtime installation
and checks (`/v1/runtimes`), see [administration](administration.md).
