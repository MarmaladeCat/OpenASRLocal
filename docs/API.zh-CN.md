# OpenLocalASR 识别与模型 API v1

[English](API.md) | **简体中文**

本文描述当前 DashScope 兼容子集与本产品模型管理，不承诺实现完整云端 API。安装和状态截图见 [使用手册](user-guide.zh-CN.md)，调用者通常是 Portal 的上游适配器。

## 离线模型与环境管理

仅管理会话可调用 `POST /v1/offline/packages/path`，JSON 必须为
`{"path":"<后端 .zip 或 .tar.bz2 文件绝对路径>"}`。返回 202，使用与上传一致的导入任务结构，
通过 `GET /v1/offline/packages` 查询。无效/不存在/不可读/非普通文件/链接路径返回 400，
不返回文件内容；已有导入时沿用服务不可用错误。源文件先复制为快照，再走现有受限校验及
事务导入。识别 Key 返回 403，未鉴权返回 401。原有 `POST /v1/offline/packages` 二进制上传不变。

服务内置下载 API 位于 `/admin/downloads/api`：`GET catalog`、`GET/POST settings`、
`POST plan`、`POST preparations`、`GET/POST jobs`、`POST jobs/{id}/cancel`、
`GET jobs/{id}/export`，请求和响应沿用下文独立下载器协议。
这些接口均使用现有管理 Bearer 会话，拒绝识别 Key。
`POST /admin/downloads/api/jobs/{id}/import` 接受已完成下载的任务 ID，返回 202 导入任务；
通过 `/v1/offline/packages` 查看结果，再按正常流程安装环境。
不接受任意本地文件路径，导出包保留以供复用。内置入口没有 `quit` API。
静态页面和资源与 `/admin` 一样公开，但全部数据与操作都需要鉴权。

内置设置始终返回当前服务宿主目标；设置、规划、预核实及任务提交对异平台目标返回 400，
包括显式传入网络设置的请求；省略目标时固定使用宿主。新任务复制已保存默认值，之后修改
设置不会改变活动/排队任务来源。重试保留原快照，要应用新来源应新建任务。服务两处 UI
创建入口均请求 `auto_import:true`；API 仍可省略此字段创建仅导出任务。导入持续占用 FIFO，
仅发布成功才出现 `import_result`；导出端点保留真实完成的归档。

以下接口均要求管理会话，识别 Key 访问返回 403：

- `GET /v1/models` 和 `POST /v1/models/refresh` 返回即时本地模型状态及
  `models_directory` 服务端路径；刷新不下载、不启用模型。
- `GET /v1/models/{name}/download-commands` 返回 `model`、`directory`、`repository`、
  `revision`、`note` 和 `commands`；每条命令包含 `tool`、`posix`、`powershell`、`cmd`。
- `POST /v1/offline/packages` 流式接收原始 `application/zip` 请求体，最多 32 GiB，
  返回 202 `{id,status:"verifying",error:"",bytes}`；同时只允许一个上传/导入。
- `GET /v1/offline/packages` 返回 `environments`、`jobs`、`max_upload_bytes`。
  导入完成后任务为 `ready`，`result.models` 包含 `id` 和 `status: imported|reused`，
  及 `result.environments`（全部依赖集）；恰好一个环境时保留 `result.environment`，否则为 null。
  失败为 `error` 并带原因。最近 20 条任务保存在内存至重启。
- `POST /v1/offline/environments/{name}/install` 开始安装已导入依赖集并返回 202，
  通过现有 `GET /v1/runtimes` 跟踪。已就绪环境包含 `fingerprint`、`target`、
  配方依赖/约束和模块检查；重复安装相同环境会重新校验后复用。

完整模型包的 `ready` 包括逐模型离线安装（`--no-index --no-deps`）、`pip check` 和导入检查。
`result.runtimes[]` 包含 `model`、`name`、`device`、`provider`、`reused`、`status` 和 `check`。
仅权重或未绑定的纯依赖包返回空数组。导入不会启用模型。
平台、版本、清单校验错误显示在后台任务；上传请求非法返回 400，繁忙返回 409。
原有 JSON/识别请求的 4 MiB 限制不变。详见[导入包格式与冲突规则](offline-packages.zh-CN.md)。

## 认证与端口

默认端口 10095。所有业务 HTTP 和 WebSocket 握手携带 `Authorization: Bearer <API Key>`。
无需 OpenNotes token。`GET /health` 公开返回服务名及模型状态。

在 `/admin` 初始化管理密码，配置/环境中的 Key 不授予权限。管理使用短时 Bearer 会话，不能调用识别接口（403）。识别 Key 仅允许
`GET /v1/service`、`GET /v1/protocol`、识别 WS 握手和 HTTP 转写；访问管理接口返回 403
`FORBIDDEN`。无效、停用或撤销的 Key 返回 401 `UNAUTHORIZED`。公开资源及 `/health` 无需密钥。

### 识别 Key 管理

以下接口均要求管理会话，返回 `Cache-Control: no-store`：

- `GET /v1/keys` → `{"keys":[...]}`，字段为 `id`、`name`、`enabled`、`created_at`、`revoked_at`（撤销前为 null）。
- `POST /v1/keys`，请求 `{"name":"Portal"}` → 201 `{"key":"...","credential":{...}}`。
  完整生成凭据只在此返回；列表和配置不返回原文或摘要。
- `PATCH /v1/keys/{id}`，传 `name` 和/或布尔 `enabled` → 更新后的 Key 列表。
- `DELETE /v1/keys/{id}` 永久撤销 → 更新后的 Key 列表。撤销记录保留显示且不能恢复启用。
  停用/撤销影响新请求，已接纳的识别可以完成。

名称要求 1–100 个非控制字符。Key 状态在服务配置旁原子保存，重启保留，独立于部署配置。
磁盘写入失败不改变内存中的凭据状态。存储与升级详见[管理说明](administration.zh-CN.md)。

### 浏览器鉴权

公开 `GET /v1/admin/auth/status` 返回 `initialized`、`passwordMinLength`，未初始化时另含
`setupChallenge`（十分钟有效、绑定来源与 Host、使用一次即消耗）。公开 JSON 接口：

- `POST /v1/admin/auth/setup`：`password`、`confirmPassword`、`setupChallenge`，仅首次成功返回 201。
  两次密码不一致返回 400。初始化后再次提交返回 409（`ALREADY_INITIALIZED`），包括持有有效挑战值的并发窗口。
- `POST /v1/admin/auth/login`：`password`，成功返回 200。

两者返回 `token`、`expiresInMs`（1800000）。需管理会话的 JSON 接口：
`POST /v1/admin/auth/logout` 使当前会话失效；`POST /v1/admin/auth/password` 接受
`currentPassword`、`password`、`confirmPassword`，使旧会话全部失效并返回新会话。
密码要求 12–1024 字符，检查 Origin/回环 Host 并限制鉴权尝试速率。会话只存内存，重启失效；凭据不进入服务配置。

### 部署评估

`POST /v1/deployments` 接受布尔 `activate`（默认 false）；true 原子保存并选中配置，启动实际加载。
每个副本用固定 3 秒合成音频预热 1 次、计时推理 3 次，成功后才就绪。`GET /v1/deployments` 的副本
包含 `load_seconds` 和 `benchmark`：`status`、`kind`、`audio_seconds`、`sample_sha256`、
`warmup_runs`、`runs`、`completed_runs`、`device`、`samples_seconds`；成功时另含
`median_seconds`、`rtf`、`speed_factor`、`measured_at`，错误含 `error`。
测量只存内存，每次加载重测。副本 `evaluating` 对外仍为服务 `loading`，测速失败不会就绪。

仅管理会话可访问 `GET /v1/benchmarks/reference`，返回带日期的 FLEURS 元数据、`columns` 和
`asr`/`online` 行数组。`date` 为本地评测日期，`online_date` 为历史在线评测日期；
`hardware` 包含中英文硬件说明，`manifest_sha256` 标识冻结语料。缺失数值为 null。
这些是随包语料集实测记录，与实时部署测速分开，解释见[管理说明](administration.zh-CN.md)。

## 独立下载器

下载器独立监听，默认 `127.0.0.1:10096`。全部资源需启动 key 链接/浏览器会话，
或 `Authorization: Bearer <启动key>`；LocalASR 管理/识别凭据不能用于下载器。
POST 使用 JSON，并检查同源。

- `GET /api/catalog`：模型目录、产品 wheel 可用性、工作目录。
  每个模型包含用于单卡适配器分组的 `family`、分类、语言、能力、运行环境、固定文件清单及准确模型 ID 对应的评测值；
  `benchmark_reference` 与设置页使用同一份人工维护的记录。
- `GET /api/settings`：已生效的 `network`、`mirror`、`hf_source`、`torch_source`、
  `recipes`、`work_directory`、`export_directory`、`target`。目标接受 `windows-amd64`、`linux-amd64`、`linux-arm64`
  或返回的平台对象（CPython 3.12、Linux glibc 2.36）；null 表示尚未选择。
  `network.connection` 为 `direct`、`proxy` 或 `environment`；直连移除继承的全部代理变量。
  `POST /api/settings` 校验并保存同一对象，后续任务才使用新值。
  非敏感字段持久保存，代理仅在当前会话生效。任务运行时切换目录返回 409；
  无效、不可写或被占用的目录返回 400。
- `POST /api/plan`：`{models:[...],device:"cpu"|"cuda",include_environments:true,recipes:{...}}`，
  可传 `target`，否则使用已保存目标（旧接口回退到本机）；返回模型资源/参数、逐模型环境（如选中）及所选目标平台。
  两端省略 `device` 时默认 CUDA，明确指定 CPU 版 PyTorch 来源则默认 CPU。仅支持 CPU 的模型使用 CPU 配方。
  核实、创建任务的选择参数遵守相同规则。目录提供 `qwen3_asr_06b`，显式 `qwen3_asr_0_6b` 仍指独立的
  Transformers 权重；同时选择两种格式返回 400。目录和评估视图不再列出旧项，原始数据保留在[语料报告](fleurs-200/README.zh-CN.md)。
- `POST /api/preparations`：`{selection:<计划输入>}` 使用已保存的设置和配方；
  使用已保存设置的请求必须先选择目标平台，任务将其绑定到核实清单。
  旧客户端仍可显式传入单任务 `network:{hf_endpoint,index_url,torch_index,proxy}`。
  返回 202、`kind:"preparation"`；轮询任务至 ready 后，`result.plan` 包含准确模型/依赖
   文件和去重字节总量；`locked:true` 环境表示元数据已解析的 wheels，
   仅在已知时提供展开占用估计。该兼容接口不再用于单次提交的界面流程。
- `POST /api/jobs`：`{selection:<计划输入>}` 使用已保存设置，
  或显式单任务 `network` 对象。可选绝对路径 `export_directory` 覆盖该任务的导出默认值，
  不搬移缓存。内置调用方可设 `auto_import:true`，导出后在同一串行槽位中导入，
  在 `import_result.runtimes` 返回安装检查结果。完整包在兼容下载机上必须逐模型检查通过，
  独立下载器的 `result.runtimes` 对应项为 `ready`。异目标（包括仅下载机 glibc 过旧）
  返回 `target_install_required`，延后到兼容的目标机导入时安装。
  接口返回 202 排队任务；最多八个排队/执行任务，依次执行。
   工作进程在同一任务 ID 下先核实完整清单，再自动下载和打包。
   可选 `prepared_id` 复用已核实的选择和来源，不一致时拒绝。仅核实的准备任务没有可下载的 ZIP。
- `GET /api/jobs`：进度及保留结果，状态 `queued`、`running`、`paused`、`stopped`、
   `ready`、`error` 或旧版 `cancelled`；`stage` 为 `verification`、`download`、`packaging`、`import` 或 `complete`；
   `phase` 及接收/总字节数表示当前操作，不代表整个任务的百分比。
   `verification` 保留 group/name/version/bytes/state 核实结果；
   `components` 独立保留模型及环境文件的传输状态和 received 字节，避免核实结果被下载覆盖。
   查询索引时版本和大小可能尚未知。`plan.prepared` 和 `verified_at` 记录核实成功；
   `created_at` 为提交时间（Unix 秒）。`directory` 指向此任务唯一的 `tasks/<id>/` 目录；
  导出文件与其他任务及共享缓存分开存放。下载成功且最终文件仍为与记录名称、大小相符的普通文件时，
  返回下载器所在机器上的 `export_path`（绝对文件路径）和 `export_directory`，兼容保留的 ZIP 任务。
  轮询不重复计算哈希；没有 `export_path` 表示当前无可用导出文件。
- `POST /api/jobs/{id}/cancel`：取消自有工作进程树。
- `GET /api/sources`：返回共用 PyPI/HF 预置的固定 ID、双语名称及 URL。
- `POST /api/source-latency`：接收 `{group: "pypi" | "hf", network: <任务网络设置>}`，
  返回 `sources`，每项含 `id`、`status`、可空 `rtt_ms`，HTTP 响应另含 `http_status`。
  只探测固定预置，不接受自定义目的 URL。忙时响应携带 `Retry-After` 秒数，计入活动批次
  有界结束所需时间；界面每次展开最多 30 秒/六次准入请求，遵循 Retry-After 并增加少量
  正向随机偏移；成功或取消即结束事务。
  每五秒一批、最多三个并发 HEAD、每个总超时三秒；
  忙时返回 429。连接关闭取消剩余探测，不持久化结果或凭据。
  服务内沿用管理鉴权/同源边界及 `/admin/downloads` 前缀，见[来源语义](download-sources.zh-CN.md)。
  已核实归档若有固定 revision/哈希而无精确长度，`download_bytes` 为 null，汇总总量也保留 null。
- `POST /api/jobs/{id}/pause|stop`：回收工作进程树、保留可复用缓存，写为暂停/停止，不自动继续。
- `POST /api/jobs/{id}/resume|retry`：同 ID 的暂停/停止/失败任务重新排队，保留来源和已核实文件；
  导出失败后重试不重下有效内容。
- `POST /api/jobs/{id}/delete`：等待执行停止，删除记录与专属缓存；保留共享模型/wheel 和导出产物。
- `GET /api/jobs/{id}/export`：鉴权下载已完成 tar.bz2（旧任务仍可为 ZIP）。
- `POST /api/quit`：关闭监听并取消未完成任务。

这些下载器内部路由不改变识别协议 v1；详见[下载器及文件格式](offline-packages.zh-CN.md)。

`POST /v1/offline/packages` 接受 `application/x-bzip2`、`application/zip` 或
`application/octet-stream`，不依赖扩展名信任内容。tar 以 manifest 为首个成员，
只允许普通非稀疏文件，支持 v1/v2/v3 清单和哈希契约。

## 当前服务发现

鉴权 `GET /v1/service` 返回 `service: "OpenLocalASR"`、`protocolVersion: 1`、
`selection: "active"`、`servingMode`（`single` / `shared`）、`status` 和 `active`。
未配置时 `active` 为 null；否则包含部署名 `name`、目录模型 ID `model`、不透明版本标记
`revision` 和 `capabilities`。这是只读当前服务快照，不是可选模型列表。
只有 `status: "ready"` 可以识别；加载或错误状态仍返回 HTTP 200，便于显示真实状态。
响应禁止缓存，不暴露执行路径或凭据。

`capabilities.inputs` 列出 `realtime` 和/或 `file`；`inference` 区分 `native_streaming`
（原生流式）与 `offline_segments`（离线分段），不能仅从 WebSocket 推断算法。
`previews`、`hotwords`、`max_hotwords`、`language` 描述模型能力。
`interfaces.realtime.path` 和 `interfaces.file.path` 提供下文的入口；
`interfaces.file.maxRecordingMs` 为 60000。`audio` 表示 PCM16、16000 Hz、单声道；
`recognitionTimeoutMs` 表示最终结果预算，兼顾较慢的 CPU 部署。

新客户端省略 `model`，跟随 LocalASR 当前启用部署。将查询所得 `active.revision` 作为
`expected_revision` 放入 WS run-task 的 payload 或 HTTP 请求体顶层。此字段只校验快照，
**不会选择或激活模型**。当前部署改变、部署替换或服务重启会使标记失效，在推理前返回
HTTP 409 `SERVICE_CHANGED` 或 WS `task-failed` / `SERVICE_CHANGED`；排队准入后再次校验。
已经准入的任务保持原模型至结束。文件客户端在录音前绑定版本、录音后随文件提交。
冲突后不自动重放录音，应重新查询并开始新任务。旧客户端仍可显式传部署 `model`，
Portal 不使用此选择机制；模型的管理与切换由 LocalASR 负责。

## 实时 WebSocket

路径：`/api-ws/v1/inference`。一个连接对应一个任务，任务结束后关闭连接。
参考阿里 DashScope 的 [客户端事件](https://help.aliyun.com/zh/model-studio/paraformer-client-events) 和
[服务端事件](https://help.aliyun.com/zh/model-studio/paraformer-server-events)。

### 1. 启动

```json
{
  "header": { "action": "run-task", "task_id": "生成的UUID", "streaming": "duplex" },
  "payload": {
    "task_group": "audio",
    "task": "asr",
    "function": "recognition",
    "expected_revision": "来自-v1-service-的版本标记",
    "parameters": { "format": "pcm", "sample_rate": 16000, "punctuation_prediction_enabled": true },
    "input": {}
  }
}
```

等待 `header.event=task-started` 后再发送音频，所有返回携带原 task_id。

### 2. 上传和结果

发送二进制 PCM16 little-endian，16000 Hz、单声道。推荐每包 200ms（6400 字节）。
服务持续返回：

```json
{
  "header": { "event": "result-generated", "task_id": "原UUID", "attributes": {} },
  "payload": {
    "output": {
      "sentence": {
        "sentence_id": 1,
        "begin_time": 100,
        "end_time": 1200,
        "text": "识别文字",
        "sentence_end": false,
        "heartbeat": false,
        "words": []
      }
    },
    "usage": null
  }
}
```

相同 sentence_id 的中间结果应原位替换，`sentence_end=true` 才定稿。
时间戳单位为毫秒、相对于本次任务；当前子集提供分句级时间戳，`words` 为空数组。
快速上传或推理较慢时，离线适配器可跳过分段预览，直接返回定稿。sherpa-onnx 使用增量解码。
句级时间戳为近似值，已发布定稿不可改写。

### 3. 结束

```json
{
  "header": { "action": "finish-task", "task_id": "原UUID", "streaming": "duplex" },
  "payload": { "input": {} }
}
```

等待最后的 `result-generated` 和 `task-finished`，再关闭连接。
失败返回 `task-failed`，header 中包含 error_code/error_message，不会伪造正常结束。

兼容参数：format、sample_rate、punctuation_prediction_enabled，以及可选 hotwords（字符串数组）、language（引擎规定的语言字符串）。[能力与限制](shared-service.zh-CN.md) 按部署声明，不支持的选项报错。task-started 的 payload.hotwords_submitted 表示去重后传给引擎的条目数。heartbeat 可传入，连接使用 WebSocket ping/pong 保活。
其他云端参数（如语义断句、热词表 ID、情感识别、说话人分离）未实现，会返回参数错误。

## HTTP WAV 转写

`POST /api/v1/services/aigc/multimodal-generation/generation`

```json
{
  "expected_revision": "来自-v1-service-的版本标记",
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

支持 16kHz 单声道 PCM16 WAV Data URI，最长 60 秒，请求体最大 4MB。
不接受公网文件 URL、上下文消息或 SSE；需要实时返回时使用上述 WebSocket 接口。
响应为 `{"request_id":"...","output":{"text":"完整文本","sentences":[...],"sentence":{...}}}`。

## 管理接口

HTTP 识别也接受 parameters.hotwords、parameters.language，响应增加 hotwords_submitted。离线文件识别避免预览重复计算，原生流式适配器在内部逐块输入文件并收尾。

- `GET /v1/deployments`：各部署状态、配置、能力和副本容量。
- `POST /v1/deployments`：部署对象，返回 202 并后台准备，例如 `{"name":"live","model":"zipformer_zh_en","devices":["cpu"],"auto_download":true}`。
- `DELETE /v1/deployments/{name}`：排空已有会话后卸载，排空完成后返回。
- `GET /v1/devices`：CPU/NVIDIA 清单与 CUDA 可见范围，不代表推理验收。

- `GET /v1/models`：active/status/error/sessions 和模型目录/下载进度。
- 目录条目增加 `execution`：模型所属的 `engine`（没有托管安装器时为 null）、`adapter`、
  `devices` 和按后端划分的 `precisions`。不支持的设备/精度组合在保存或准备部署前拒绝；
  语言/热词选项遵循已有 `capabilities`。
- `POST /v1/models/{目录ID}/runtime`，请求 `{"device":"cpu","offline":false}` → 202 安装任务。
  引擎由模型确定，不支持的后端或额外字段被拒绝。
- `POST /v1/models/download`：`{"model":"模型名称"}`，返回 202。
- `PUT /v1/models/active`：`{"model":"部署名称"}`，返回 200，持久化选择部署或已安装模型。单活动模式下切换期间卸载旧部署；有会话或正在加载时返回 409。

`POST /v1/deployments` 创建或替换部署；`PUT /v1/deployments/{name}` 要求请求体名称与路径一致。
更新先排空现有会话，删除同时移除期望配置。配置先持久化再应用，重启恢复。
`GET /v1/config` 不返回执行路径。`runtime: "auto"`（默认）优先使用本模型、引擎及后端匹配的绑定，
绑定的环境缺失或损坏会使加载失败。显式环境名须与模型和设备兼容。副本返回 `runtime` 和 `placement`：
Python worker 显示实际设备，CUDA 探测和加载成功后还返回卡名、与设备清单格式一致的 UUID
（含 `GPU-` 前缀）和 CUDA 版本。网页更换模型不会继承
另一个模型的本地解释器覆盖。部署可指定默认 `hotwords` / `language`；请求参数
覆盖默认值，包括显式空热词数组。`python` 执行路径仅允许本地文件设置。
`GET /v1/protocol` 描述共用入口及限制，所有模型使用相同协议。`/admin`、`/settings`（同一界面）和静态资源公开，
API 仍需 Bearer 鉴权。`/v1/runtimes` 环境安装与检查见 [网页管理](administration.zh-CN.md)。
- 未指定模型时 health 为 unconfigured；指定模型但缺失/加载失败时为 error，加载中与 ready 状态需按响应确认。下载完成还需显式激活，202 不代表已经就绪。

HTTP 错误使用 JSON code/message；参数错误 400、鉴权错误 401、服务未就绪/模型冲突 409。
管理请求体必须是对象，model 必须为非空字符串；数组、null、错误字段类型返回 400 INVALID_PARAMETER，
不触发下载或切换。HTTP 音频消息与 WS 控制消息也逐层校验类型；WS 参数错误用 task-failed / INVALID_PARAMETER 表达。
