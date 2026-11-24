# OpenLocalASR 识别与模型 API v1

[English](API.md) | **简体中文**

本文描述当前 DashScope 兼容子集与本产品模型管理，不承诺实现完整云端 API。安装和状态截图见 [使用手册](user-guide.zh-CN.md)，调用者通常是 Portal 的上游适配器。

## 认证与端口

默认端口 10095。所有业务 HTTP 和 WebSocket 握手携带 `Authorization: Bearer <API Key>`。
无需 OpenNotes token。`GET /health` 公开返回服务名及模型状态。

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
    "model": "funasr_sensevoice_small",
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
FunASR/SenseVoice 离线模型使用 VAD 与阶段性重识别提供预览；WeNet 流式模型使用自身解码结果。

### 3. 结束

```json
{
  "header": { "action": "finish-task", "task_id": "原UUID", "streaming": "duplex" },
  "payload": { "input": {} }
}
```

等待最后的 `result-generated` 和 `task-finished`，再关闭连接。
失败返回 `task-failed`，header 中包含 error_code/error_message，不会伪造正常结束。

兼容参数：format、sample_rate、punctuation_prediction_enabled；heartbeat 可传入，连接使用 WebSocket ping/pong 保活。
其他云端参数（如语义断句、热词表 ID、情感识别、说话人分离）未实现，会返回参数错误。

## HTTP WAV 转写

Python FunASR 和 SenseVoice 对完整 WAV 做一次整段识别，弱语音无需先超过流式能量门限。工作进程对较弱信号最多放大 32 倍并限制峰值，不解码数字静音或恒定直流。实时 WS 按固定 40 毫秒窗口跟踪局部音量，收到 `finish-task` 时处理剩余音频。原生 libtorch 模型使用自己的解码与端点规则。空转写表示没有识别出文字；不能据此判断服务是否就绪。

`POST /api/v1/services/aigc/multimodal-generation/generation`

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

支持 16kHz 单声道 PCM16 WAV Data URI，最长 60 秒，请求体最大 4MB。
不接受公网文件 URL、上下文消息或 SSE；需要实时返回时使用上述 WebSocket 接口。
响应为 `{"request_id":"...","output":{"text":"完整文本","sentences":[...],"sentence":{...}}}`。

## 管理接口

`GET /settings` 提供静态模型设置页。读取模型状态与切换仍需 Bearer Key。`GET /v1/models` 返回 `devicePolicy` 与 `replicas`，列出每个副本的 GPU UUID 或 `cpu`、当前会话数和本次激活以来分配的请求数。每个会话固定到同一副本；切换时先停止旧模型全部副本，再加载新模型。

- `GET /v1/models`：active/status/error/sessions 和模型目录/下载进度。每项包含 `streamingMode`：`native` 为复用解码状态的原生流式，`segmented` 为分段解码（可有预览），`not-applicable` 为辅助标点。三种值不改变 WS 消息格式。
- `POST /v1/models/download`：`{"model":"模型名称"}`，返回 202。
- `PUT /v1/models/active`：`{"model":"已安装模型名称"}`，异步加载并返回 202；会话进行中返回 409。
- 未指定模型时 health 为 unconfigured；指定模型但缺失/加载失败时为 error，加载中与 ready 状态需按响应确认。下载完成还需显式激活，202 不代表已经就绪。

HTTP 错误使用 JSON code/message；参数错误 400、鉴权错误 401、服务未就绪/模型冲突 409。
管理请求体必须是对象，model 必须为非空字符串；数组、null、错误字段类型返回 400 INVALID_PARAMETER，
不触发下载或切换。HTTP 音频消息与 WS 控制消息也逐层校验类型；WS 参数错误用 task-failed / INVALID_PARAMETER 表达。
