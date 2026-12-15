# CPU/CUDA 共享推理服务

[English](shared-service.md) | **简体中文**

服务将模型制品、推理适配器和具名部署分开。默认可以保存多个具名部署，但只加载选中的一个；重启恢复这个选择。普通识别请求不会下载或切换模型。如需多个模型同时常驻，启动时显式使用 `--serving-mode shared`（或 `OPENLOCALASR_SERVING_MODE=shared`）。
部署的 `name` 是客户端请求中的 model，`model` 指向模型目录中的制品 ID；
`devices` 每个元素对应一个独立进程副本，每副本同时执行一个会话。

## 默认本机安装

使用 Python 3.12，Linux 准备 `libsndfile1`、`ffmpeg`、`libgomp1`。
控制服务与各引擎分别安装在本产品自己的环境中：

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install .
python3.12 scripts/install-engine.py --engine whisper --device cpu --directory .cache/engines/whisper
python3.12 scripts/install-engine.py --engine sherpa --device cpu --directory .cache/engines/sherpa
```

复制 [CPU 示例](../packaging/deployment/service.example.json) 到私有配置文件，
在各部署中增加 `python`，填写对应安装器输出的解释器绝对路径。个人路径只保存在本地配置中。
控制解释器已经安装该引擎时可省略 `python`。启动后在 `/admin` 初始化管理密码，启动前设置可写的
`OPENLOCALASR_MODELS_DIR` 后启动：

```bash
.venv/bin/python -m openlocalasr --config service.json --punctuation rule
```

`--config` / `OPENLOCALASR_CONFIG` 选择持久化配置，默认为数据目录中的 `service.json`。
空安装不自动加载模型。单部署也可用
`--model whisper_small --devices cpu --compute-type int8 --auto-download` 自动准备。
CLI 的 `--offline` 禁止该单部署自动下载；配置文件则在每个相关部署设置 `offline: true`。
工作进程始终只加载本地资源并设置 HF 离线标志，下载由控制服务在加载前完成。

systemd 可采用 [单元模板](../packaging/deployment/openlocalasr.service)：创建服务用户，
安装控制/引擎环境，在单元指定位置放置配置和 `service.env`。后者保存私有 Key 和目录设置，
服务以数据目录所有者运行。`rule` 或 `off` 不启动额外标点模型；`auto` 的 CT 标点使用
控制环境中另行安装的 FunASR CPU 依赖，其设备独立于 ASR 部署。

## 设备、精度与容量

- `cpu` 对工作进程隐藏 CUDA，包括其模型辅助步骤。
- `cuda:0`、`cuda:2` 指向**父进程可见列表中的索引**。例如父进程设置
  `CUDA_VISIBLE_DEVICES=2,5`，部署 `cuda:1` 对应物理卡 5，工作进程内重映射为 `cuda:0`。
  容器里的索引针对暴露给容器的设备。
- `cuda:GPU-...` 可选 UUID。父进程的 `CUDA_VISIBLE_DEVICES` 可按所需顺序列出完整 UUID
  或能唯一匹配的 `GPU-` 前缀。设备发现遇到歧义、未知或重复项即停止。服务在缩小 UUID 掩码前
  会核对推理解释器在原掩码下的枚举结果，不能选择列表之外的 UUID。
- `devices: ["cuda:0", "cuda:1"]` 创建两个独立副本，不是单模型张量并行。
  重复 CPU/GPU 项可创建更多副本，每个都会额外占用 RAM/VRAM。
- `compute_type`：FunASR 和当前 Zipformer 制品支持 `default`/`float32`；Whisper 使用
  CTranslate2 的精度名称，如 `int8`、`float16`、`int8_float16`；Qwen 支持
  `float32`/`float16`/`bfloat16`。硬件或精度不匹配会加载失败，不静默回退 CPU。
- `threads` 默认 4，每副本一个推理槽。`queue_size` 默认 0，满载立即拒绝；正值开启有界等待，
  `queue_timeout` 为 1–5 秒，默认 3 秒，以适应 Portal 的启动握手。
  识别只路由 ready 部署，不隐式下载或等待冷加载。

`GET /v1/devices` 提供 CPU 核数、可用时的 `nvidia-smi` 清单及父 CUDA 掩码。
设备发现不等于引擎已经能执行 CUDA。真实 CUDA 推理、多卡性能和容量必须在目标机器验收。

## 已接入适配器与制品

| 目录 ID | 适配器 / 设备 | 实时推理方式 | 会话热词 |
| --- | --- | --- | --- |
| `funasr_sensevoice_small` | FunASR，CPU/CUDA | 离线 VAD 分段、滚动预览 | 不支持 |
| `funasr_paraformer_zh`、`funasr_paraformer_en` | FunASR，CPU/CUDA | 离线 VAD 分段、滚动预览 | 不支持 |
| `funasr_seaco_paraformer` | FunASR，CPU/CUDA | 离线 VAD 分段、滚动预览 | 解码/上下文增强 |
| `whisper_small`、`whisper_large_v3` | faster-whisper/CTranslate2，CPU/CUDA | 离线分段、滚动预览 | 关键词提示 |
| `zipformer_zh_en` | sherpa-onnx，CPU | 原生增量 Transducer | modified beam search 解码加权 |
| `qwen3_asr_06b`、`qwen3_asr_17b` | Qwen-ASR Transformers，CPU/CUDA | 离线分段、滚动预览 | context 提示 |

Whisper 覆盖多语言，Zipformer 面向中英混说，Qwen 面向多语言及中文方言；
按实际准确率、延迟选择，CPU 可运行不代表所有大模型都达到实时吞吐。
固定的 sherpa wheel 为 CPU 版。尚未实现 Qwen vLLM 原生流式、单模型跨卡、动态合批、
二遍识别及 FireRed/Voxtral 适配器。共享服务仅接受此处列出的适配器，不再把请求转给旧单活动模型运行时。

## 文件与实时语义

两个公开入口继续使用 [API v1](API.zh-CN.md)。HTTP 接收完整 16 kHz 单声道 PCM16 WAV，
上限 60 秒、JSON 请求体 4 MB。离线适配器按最多 30 秒窗口识别，不进行预览重复计算；
窗口边界可能损失上下文，这不是长文件异步任务接口。
Sherpa 将文件音频逐块输入并收尾解码，HTTP 汇总最终片段。

WS 连续接收 PCM。离线适配器使用能量 VAD，片段最长 18 秒。启用预览时，音频进度与
实际经过时间都需达到 1.2 秒间隔。快速上传或解码较慢时跳过过时预览，保留音频；
分段结束和预览同时到期时优先定稿。
Sherpa 保留独立会话的流式缓存并使用模型端点。最终句 ID 递增，已发布 final 不覆写。
句级时间戳为近似值，words 数组为空。工作进程限制实时输入总长一小时、上传空闲 120 秒；
传输缓存有界，推理速度会向上传端施加背压。
断连不能立即中止正在执行的原生算子，副本会保持占用直到其结束；65 秒内不能恢复空闲的
工作进程被终止并标记异常，不自动重放失败会话。原生推理异常也会使副本失效，避免复用 OOM 或框架错误后可能受损的状态。卸载并重新创建对应部署后恢复。

`parameters.hotwords` 为最多 100 个字符串，每条 1–64 字符，总 UTF-8 不超过 4096 字节。
去重后传入引擎，拒绝权重对象、控制字符和冒号语法；Sherpa 还拒绝内部短语分隔符 `/`。
不支持热词的模型直接报错。`language` 仅在能力声明允许时使用，具体值遵循引擎：
Whisper 语言代码、Qwen 语言名称、SenseVoice 语言代码。
省略选项时继承部署默认值，显式空热词数组清空本会话热词。`hotwords_submitted` 只表示已传给引擎的条目数量，
不保证识别采用或召回提升；服务不使用文字替换模拟热词。

Portal 查询所选部署能力，在 HTTP/WS 中透传支持的无权重词条，并在 session.ready 报告应用与省略数量。

## 准备与管理

新增 Hugging Face 制品固定仓库提交，下载器核对文件大小及 LFS SHA256 / Git blob SHA1，
写入 SHA256 清单后原子安装完整目录。ModelScope 沿用逐文件 SHA256 校验；
原有内置 ModelScope 模型跟随配置修订（默认 `master`），需要不可变来源时使用固定 revision
的自定义目录。installed 只是结构判断，不是每次启动重算全部哈希。
离线复制应保留全部权重、processor、tokenizer 和清单。已有不完整目录不会被覆盖。
单服务内下载串行并去重，失败后可重试，重试从头传输；不要让多个下载器并发写同一目标。
卸载部署不会中断已经运行的下载，但下载完成也不会重新激活该部署。

带 Bearer Key 的管理入口：

- `GET /v1/deployments`：配置、能力、状态、副本设备/会话数及等待数。
- `POST /v1/deployments` 或 `PUT /v1/deployments/{name}`：持久化部署对象，返回 202，待用部署仅保存配置，活动部署在后台加载；更新前先排空旧部署。
  `python` 解释器路径只允许本地配置指定，不接受 HTTP 设置。
- `DELETE /v1/deployments/{name}`：进入 draining，拒绝新会话，等现有会话结束后卸载。
  HTTP 在排空后完成，调用方应设置足够长的超时。
- `PUT /v1/models/active`：手动选择部署或已安装的目录模型。单活动模式会先卸载前一部署；有会话或加载任务时返回 409。

状态包括 `preparing`、`loading`、`ready`、`draining`、`error`。
活动部署的所有副本加载成功后才 ready。`/health` 报告默认部署状态，其他模型应查询各自部署。
管理 API 原子保存配置并在重启后恢复。详见 [网页管理与运行环境包](administration.zh-CN.md)。

## CUDA 与容器

本机 CUDA 环境：

```bash
python3.12 scripts/install-engine.py --engine qwen --device cuda --directory .cache/engines/qwen-cuda
```

安装 PyTorch 2.9.1 CUDA 12.8 用户态 wheels，宿主需兼容的 NVIDIA 驱动。
将输出解释器写入 [CUDA 配置](../packaging/deployment/service.cuda.example.json)，
调整卡号和模型大小后用同一控制服务启动。Whisper/FunASR 使用相应 engine 选项。
工作进程启动前会设置其环境内 NVIDIA 动态库的搜索路径。

容器复用同一配置和模型目录。固定 Python 3.12 的 Dockerfile 默认 FunASR/CPU，
`ENGINE` 构建参数可选 `whisper,sherpa` 等 extras，`TORCH_INDEX` 可选 `cpu` 或 `cu128`。
CUDA 配方为 [packaging/compose.cuda.yaml](../packaging/compose.cuda.yaml)：
设置包含 `service.json` 的可写目录 `OPENLOCALASR_CONFIG_DIR`、模型目录和发布端口；宿主还需 NVIDIA Container Toolkit。
配置里的解释器路径针对容器，使用镜像自带引擎时省略 `python`。
配方存在不代表 GPU 验收通过。发行构建继续走 `scripts/build.py`；默认服务 DEB/MSI
包含控制层和私有 Python，可选推理环境单独下载/导入。

例如 `python scripts/build.py --deployment docker --arch amd64 --engine qwen --torch-index cu128`
通过产品构建流水线生成独立 CUDA 镜像/包变体。CPU Whisper/Zipformer 镜像使用
`--engine whisper,sherpa --torch-index cpu`。导出的 CUDA 包包含不依赖源码构建的
`compose.cuda.yaml`。
