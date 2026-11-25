# OpenLocalASR 识别与模型 API v1

[English](API.md) | **简体中文**

本文描述当前 DashScope 兼容子集与本产品模型管理，不承诺实现完整云端 API。安装和状态截图见 [使用手册](user-guide.zh-CN.md)，调用者通常是 Portal 的上游适配器。

## 认证与端口

默认端口 10095。所有业务 HTTP 和 WebSocket 握手携带 `Authorization: Bearer <API Key>`。
无需 OpenNotes token。`GET /health` 公开返回服务名及模型状态。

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
离线适配器提供分段预览；sherpa-onnx 使用增量解码。句级时间戳为近似值，已发布定稿不可改写。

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
- `POST /v1/models/download`：`{"model":"模型名称"}`，返回 202。
- `PUT /v1/models/active`：`{"model":"部署名称"}`，返回 200，持久化选择部署或已安装模型。单活动模式下切换期间卸载旧部署；有会话或正在加载时返回 409。

`POST /v1/deployments` 创建或替换部署；`PUT /v1/deployments/{name}` 要求请求体名称与路径一致。
更新先排空现有会话，删除同时移除期望配置。配置先持久化再应用，重启恢复。
`GET /v1/config` 不返回执行路径。部署可指定受管 `runtime`、默认 `hotwords` / `language`；请求参数
覆盖默认值，包括显式空热词数组。`python` 执行路径仅允许本地文件设置。
`GET /v1/protocol` 描述共用入口及限制，所有模型使用相同协议。`/admin` 和静态资源公开，
API 仍需 Bearer 鉴权。`/v1/runtimes` 环境安装与检查见 [网页管理](administration.zh-CN.md)。
- 未指定模型时 health 为 unconfigured；指定模型但缺失/加载失败时为 error，加载中与 ready 状态需按响应确认。下载完成还需显式激活，202 不代表已经就绪。

HTTP 错误使用 JSON code/message；参数错误 400、鉴权错误 401、服务未就绪/模型冲突 409。
管理请求体必须是对象，model 必须为非空字符串；数组、null、错误字段类型返回 400 INVALID_PARAMETER，
不触发下载或切换。HTTP 音频消息与 WS 控制消息也逐层校验类型；WS 参数错误用 task-failed / INVALID_PARAMETER 表达。
