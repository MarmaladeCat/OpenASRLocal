# OpenLocalASR 使用指南

[English](user-guide.md) | **简体中文**

OpenLocalASR **0.14.0** 通过 HTTP/WS 提供本地 ASR，在 `/admin` 提供网页管理。
可运行于无桌面服务器；录音客户端和桌面输入由独立产品负责。另见
[管理与发布包](administration.zh-CN.md)、[共享推理](shared-service.zh-CN.md)、[API v1](API.zh-CN.md)。

## 安装与启动

选择匹配系统、CPU 架构和引擎的发布包。变体名含 `bundled` 的原生 ZIP 自带 Python 与所选引擎；
`wheels` 变体需要 Python 3.12。权重单独准备。解压前核对 `SHA256SUMS`。
Linux 基线为 Debian 12/glibc 2.36；Windows 需要匹配的 Visual C++ 运行库。
NVIDIA CUDA 还需兼容宿主驱动。

### Linux

内置 Python 的 Linux 包设置可写目录与自己的随机密钥后启动：

```bash
export OPENLOCALASR_DATA="$HOME/.local/share/OpenASR/localasr"
export OPENLOCALASR_API_KEY='replace-with-your-private-random-key'
sh run.sh
```

### Windows

Windows 内置 Python 包在解压目录的 PowerShell 执行：

```powershell
$env:OPENLOCALASR_DATA = "$env:LOCALAPPDATA\OpenASR\localasr"
$env:OPENLOCALASR_API_KEY = 'replace-with-your-private-random-key'
.\run.cmd
```

保留密钥供后续启动和 Portal 使用。前台命令按 Ctrl+C 停止，长期运行交给 systemd 等服务管理器。
仅 wheels 的包先执行 `python3.12 install.py` / `py -3.12 install.py`，安装器校验依赖哈希并建立
产品自己的 `.venv`。源码安装使用 `scripts/setup.sh` 和本产品解释器。

未覆盖目录时，Linux 状态在 `/var/lib/OpenASR/localasr`，Windows 在
`%ProgramData%/OpenASR/localasr`。先准备目录权限，再以普通服务用户运行。
目录包含 `service.json`、`models/`、`cache/`、`runtimes/`；`OPENLOCALASR_MODELS_DIR` 可单独覆盖模型位置。
不读取其他产品数据库或运行时。多个服务实例不要共用一份可写配置。

## 浏览器配置

访问 `http://127.0.0.1:10095/admin`，输入服务 API Key：

1. 使用包内引擎，或安装受管推理环境，或在本地配置自管解释器。Qwen 使用独立 Transformers 环境。
2. 下载模型，或把完整制品放入 `models/<目录ID>`。
3. 创建部署，选择对外模型名称、制品、环境、设备、精度与容量；非离线模式可自动下载缺失模型。
4. 等待活动部署所有副本加载完成后的 `ready`；失败时查看错误。
5. 默认可以保存多个具名部署，但只加载选中的一个；重启恢复这个选择。普通识别请求不会下载或切换模型。如需多个模型同时常驻，启动时显式使用 `--serving-mode shared`（或 `OPENLOCALASR_SERVING_MODE=shared`）。

网页修改原子保存，重启后恢复。更新/删除先等待现有会话结束；关闭浏览器不影响服务和推理。
空安装以 unconfigured 启动，不自动下载模型。页面支持中英文。

`cpu` 选择 CPU；`cuda:0` 或 `cuda:GPU-...` 选择可见 NVIDIA 设备。逗号分隔多个设备创建独立副本，
不是单模型跨卡切分。详见 [设备映射与限制](shared-service.zh-CN.md)。CPU 可运行不保证大模型实时延迟。
AMD/Intel GPU 推理尚未实现，whisper.cpp 仅作参考，不是引擎依赖。

## 连接 Portal

在 Portal 新增 LocalASR 实时或完整录音上游，填写可达地址、相同 API Key、**已就绪部署的对外名称**，
不是权重路径。实时使用 `ws://127.0.0.1:10095/api-ws/v1/inference`；文件使用
`http://127.0.0.1:10095/api/v1/services/aigc/multimodal-generation/generation`。
远程服务使用 TLS 和实际主机名。容器里的回环地址指容器自身。

Portal 在识别前查询 `/v1/deployments`，反向代理需同时转发此鉴权 HTTP 入口和识别路径。
支持热词时发送无权重词条，不支持时报告省略。部署可配置默认识别语言；Portal 网页语言不是识别语言。
LocalASR 不提供真实 Token 计费，使用音频时长额度。

所有模型共用协议，通过能力声明区分原生流式和离线分段预览。已发布最终文本不改写。
文件请求接受 16 kHz 单声道 PCM16 WAV，最长 60 秒，JSON 最大 4 MB。
不提供长文件异步任务、说话人分离或逐词时间戳。

## 容器、升级与排错

以下真实健康响应截图说明未配置时 API 存活，不是管理页或当前包验收。
截图来源版本记录于 [测试要求](testing.zh-CN.md)。

![Linux 健康响应](images/linux-health.png)
![Windows 健康响应](images/windows-health.png)

Docker 包包含 `image.tar` 和手写 Compose 说明。加载镜像，配置私有密钥、持久数据/模型卷和端口后启动。
CPU/CUDA 引擎分变体，CUDA 需要宿主设备接入。网页修改要求配置卷可写。

升级前停止服务、保留数据目录，再解压匹配的新包。Python/依赖改变时重建受管环境，
不要跨机器/系统复制 venv。可选数据迁移使用 `python -m openlocalasr.entrypoints.data --source OLD_ROOT`，
目标须为新目录；保留源目录，不覆盖已有数据。

- 连接拒绝：检查进程、监听地址、发布端口和网络路由。
- 鉴权失败：使用 LocalASR 服务 Key，不是 Portal Key 或密码。
- 环境安装失败：检查任务输出、网络/离线依赖完整性、磁盘和 Python 3.12。
- 部署失败：检查权重、所选环境、设备、精度及服务标准错误日志。
- 识别慢：固定音频比较线程数、模型大小和副本数；扩容前实测准确率与延迟。
- 热词未采用：检查能力与请求参数；提示支持不保证召回改善。显式空数组覆盖部署默认热词。

`GET /health` 是公开存活/默认状态信息。设备发现、权重安装、库导入和真实识别是不同检查。
[测试要求](testing.zh-CN.md) 按平台验收，CPU 成功不推定 GPU 成功。
框架和权重保留各自 [许可证](../third_party/README.zh-CN.md)。

### 2.8 更多多语种识别模型

| 模型 ID | 上游模型 | 语言与用途 | 权重下载量 |
|---|---|---|---:|
| `parakeet_tdt_v3` | NVIDIA Parakeet TDT 0.6B v3 | 25 种欧洲语言，包括英语，**不含普通话** | 2.51 GB |
| `qwen3_asr_1_7b` | Qwen3-ASR 1.7B（官方 Transformers 权重） | 普通话、英语等多语种，自动检测语言 | 4.08 GB |
| `whisper_large_v3_turbo` | OpenAI Whisper large-v3-turbo | 多语种，按录音原语言转写 | 1.62 GB |

先使用更新后的推理环境（GPU 例如 `scripts/setup.sh --cuda`），再执行 `bash scripts/download-model.sh qwen3_asr_1_7b`，或通过 `POST /v1/models/download` 提交模型 ID。其他两个模型按需替换 ID 下载。服务固定 Hugging Face 仓库版本，只下载推理所需文件，并校验权重 SHA-256。磁盘须同时容纳下载缓存和安装目录；离线迁移时将**整个已安装模型目录**复制到模型根目录。下载不会切换模型，在 `/settings` 手动激活，或启动时指定 `--model` 和 `--devices`。三者支持 CPU 和每张选中 GPU 一个副本；WS 预览使用缓存语音重新解码，不是原生流式模型。

CPU 上的 Qwen 和 Whisper 在停顿、分段或任务结束时给出定稿，不反复解码中间预览。慢速 CPU 上客户端应允许最多五分钟等待定稿，HTTP 音频长度上限仍为 60 秒。

### 2.9 扩展模型与流式模式（Linux x86-64）

使用 `openlocalasr-download --help` 查看安装参数。下载完成后，在 `/settings` 刷新并选择模型。`GET /v1/models` 中的 `streamingMode` 表示本服务的实际解码方式：`native` 按块更新模型状态；`segmented` 对整段或逐步增长的片段解码；`not-applicable` 是辅助标点模型。两类 ASR 均支持 HTTP 和 WebSocket，能显示中间文字并不代表原生流式。

| 设置项（模型 ID） | 本服务的实时路径 | 选择依据 |
|---|---|---|
| `voxtral_realtime` | 原生流式 | Voxtral Mini 4B，多语种听写 |
| `nemotron_streaming` | 原生流式 | Nemotron 3.5 ASR 0.6B，多语种听写 |
| `zipformer_zh_en` | 原生流式 | CPU，中英双语 |
| `firered_asr2` | 分段 | FireRedASR2-AED，中文方言及中英混说 |
| `fun_asr_nano` | 分段 | Fun-ASR-Nano-2512，中英日 |
| `qwen3_asr_0_6b` | 分段 | Qwen3-ASR 轻量版 |
| `vibevoice_asr` | 分段 | VibeVoice-ASR，仅返回转写文本；HTTP 仍限 60 秒，不返回说话人轨道 |

上述七款首次安装优先读取已有的固定版本 Hub 缓存；未命中时从 `https://hf-mirror.com` 直连下载，不经过系统代理。仅安装推理所需文件并逐个校验，之后可离线使用。WeNet 的四款 U2 模型也属于原生流式；SenseVoice、Paraformer、Parakeet TDT v3、Whisper turbo 和 Qwen3-ASR 1.7B 在本服务中使用分段路径。

Linux x86-64 模型目录使用 `bash scripts/setup.sh --cuda`（CPU 省略 `--cuda`）；四款原生 WeNet 模型需要 `bash scripts/build-wenet.sh` 构建的运行时。CLI 设备策略为 `cpu`、`single`、`all` 或逗号分隔的可见卡序号/UUID。每张选中卡加载一个独立副本，可并行服务不同请求。`/settings` 选择已安装 ASR；`/admin` 还可配置部署与队列。Qwen 的 `06b`/`17b` ID 使用独立 qwen-asr 引擎与权重，而 `_0_6b`/`_1_7b` 使用模型目录的 Transformers 环境。Zipformer 原有四个核心文件仍可识别，解码热词还需固定版本的 `bpe.vocab`。
