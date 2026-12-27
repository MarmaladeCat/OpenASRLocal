# OpenLocalASR 使用指南

[English](user-guide.md) | **简体中文**

OpenLocalASR **1.1.0** 通过 HTTP/WS 提供本地 ASR，在 `/admin` 提供网页管理。
可运行于无桌面服务器；录音客户端和桌面输入由独立产品负责。另见
[管理与发布包](administration.zh-CN.md)、[共享推理](shared-service.zh-CN.md)、[API v1](API.zh-CN.md)。

## 安装与启动

选择匹配系统和 CPU 架构的服务安装包：Linux amd64/arm64 DEB 或 Windows amd64 MSI。
均自带 Python，模型与可选推理环境单独准备。安装前将软件包的 SHA-256 与 GitHub 上配套的
`<文件名>.sha256` 或完整发行目录中 `SHA256SUMS` 的同名条目核对。
Linux 服务基线为 Debian 12/glibc 2.36；Windows 需要匹配的 Visual C++ 运行库。
NVIDIA CUDA 还需兼容宿主驱动。
[独立下载器](offline-packages.zh-CN.md) 的主机要求独立，支持 Ubuntu 18.04/glibc 2.27 及以上。

### Linux

安装对应架构的包（ARM64 将 `amd64` 换成 `arm64`）：

```bash
sudo apt install ./OpenLocalASR_1.1.0_linux_amd64.deb
systemctl status openlocalasr
```

### Windows

双击 `OpenLocalASR_1.1.0_windows_amd64.msi`，或在管理员终端执行：

```powershell
msiexec /i OpenLocalASR_1.1.0_windows_amd64.msi
```

两种安装器均注册自动启动的系统服务。在网页初始化管理密码，并为 Portal 单独创建识别 Key。
安装新包即可升级；通过 APT/Windows 应用列表卸载，保留模型、环境、凭据和日志。
配置、重启和卸载详见[服务托管](service-hosting.zh-CN.md)。
独立[下载器 ZIP](offline-packages.zh-CN.md) 按联网准备机器的系统/架构选择。

未覆盖目录时，Linux 状态在 `/var/lib/OpenASR/localasr`，Windows 在
`%ProgramData%/OpenASR/localasr`，安装器准备目录权限。
目录包含 `service.json`、`service.auth.sqlite3`、`models/`、`cache/`、`runtimes/`；`OPENLOCALASR_MODELS_DIR` 可单独覆盖模型位置。
不读取其他产品数据库或运行时。多个服务实例不要共用一份可写配置。

## 独立窗口与浏览器配置

先启动 Windows SCM、Linux systemd 或 Docker 服务。在 Windows 开始菜单或 Linux 应用菜单搜索 OpenLocalASR。**设置页面-本地**（`openlocalasr --settings-local`）在回环端口 10295 打开窗口；**设置页面-远程**（`openlocalasr --settings-remote`）监听 `0.0.0.0:10195`。源码运行时将命令名换成 `python -m openlocalasr`。`--port` 指向主机上的服务端口（包括 Docker 映射端口），`--settings-port` 改临时端口，`--no-open` 只打印链接。

沿用现有管理密码。本机成功输入密码后，30 天内可留空点登录；修改密码会撤销记住的登录。远程每次都要密码，请选择能访问的网卡地址，复制包含 `#` 片段的完整链接。HTTP 不加密，限可信网络或私有隧道使用。点击**退出设置**或关闭原生窗口后，本次临时端口关闭，识别和下载继续运行。浏览器中请用退出按钮。原有业务端口上的管理接口仍可用。

本机窗口在 Windows 使用 WebView2（源码安装：`pip install -e ".[desktop]"`），在 Linux 使用 WebKitGTK 4.1（Debian 安装 `python3-gi` 和 `gir1.2-webkit2-4.1`）。组件不可用时尝试默认浏览器，也可设置 `OPENASR_UI=browser` 优先使用浏览器。

访问 `http://127.0.0.1:10095/admin`（或 `/settings`），首次设置并确认 12–1024 字符的管理密码，以后登录即可。
配置不放 Key，私有 SQLite 数据库仅保存凭据哈希。管理会话有效期 30 分钟，退出/重启失效。然后：

1. “服务状态”显示是否就绪、活动模型及 CPU/CUDA 索引硬件、本机已有权重的模型数、启用的下游 Key 数，
   活动识别会话单独计数。
2. “可用模型”中“本机可用”表示已发现模型文件，需另看模型的环境状态；“可下载”列出本机尚无文件的可选模型。
   用“查看可下载模型”和“返回本机模型”在两区间跳转，保留搜索和已选项。卡片概览显示语言、大小和配套环境摘要。
   展开“模型详情”可查推理方式、运行环境版本、语言列表和 CER/WER/RTF。展开不会选中下载，状态刷新时也不会自动折叠。
   任务卡显示唯一 ID、实际阶段、逐资源进度和终态错误；点击阶段或“任务详情”进入与下载器共用的完整核实/进度页。
   在一个或多个卡片上点击“选择下载”，先确认可编辑的基本/网络设置，再创建一个模型与环境任务，按提交顺序串行执行，成功下载后自动导入。
   下载目标默认 CUDA，下载机没有显卡也可打包。准备 CPU 包时请改选 CPU。
   离线可上传同版本下载器生成的 tar.bz2 或 ZIP。请在**导入结果**中查看最新任务：
   进度达到 100% 只表示浏览器已发送文件。若因另有导入任务正在运行而被拒绝，请等待该任务完成后重试。
   “网络与存储设置”提供与下载器一致的 PyPI、Hugging Face、PyTorch、直连/指定/启动环境代理、
   共享工作目录及导入包输出目录。非敏感默认值跨重启保存，代理凭据仅在当前会话生效。
   新任务保存独立快照，重试沿用原快照；失败任务要应用新来源，请在详情选择“用当前默认设置新建任务”。
   服务下载的平台固定匹配服务宿主，API 与界面同时检查；跨平台准备仍使用独立下载器。
    安装环境及激活模型是独立操作。容器内的代理 localhost 指向容器，不是浏览器所在机器。
    预置与后端 RTT 见[下载来源](download-sources.zh-CN.md)。新安装默认直连。
    logo 返回服务状态，版本/协议与后端 RTT 固定在左下区域。
3. “模型部署”中直接在各模型卡选设备。支持 CUDA 且探测到 `cuda:0` 时新配置默认选择它；
   仅支持 CPU 或没有可见显卡时默认 CPU。多选显卡会在每张卡运行完整副本以并发服务，不切分模型。
   各卡独立保留草稿。“高级设置”提供对外名称、精度、容量、兼容环境、重复设备、热词和同模型新建配置。
   GPU 选项明确区分索引（`cuda:0`）与稳定 UUID（`cuda:GPU-…`）绑定。编辑保留原绑定形式；
   索引变化时 UUID 仍指向对应 GPU。设备缺失时保留选择并阻止保存，直到设备恢复或明确改选。
   引擎/环境按模型与 CPU/CUDA 自动配套；按需安装配套或导入环境，Qwen 使用独立环境。
4. 点击“部署并启用”保存并加载。默认单活动模式仅加载活动配置，可用“保存但不切换”保留待机配置。
   共享模式加载所有已保存配置，启用时切换默认模型。请分辨实际副本状态和正在编辑的设备。
5. 等待 `ready`，每个副本先完成 1 次预热和 3 次合成音频计时推理。“评估结果”分别展示加载耗时、
   推理中位耗时、RTF 和历史 FLEURS 参考。合成测速不是语音准确率，历史结果不代表本机性能。
6. “下游管理”新增、重命名、停用、恢复、撤销识别 Key。“评估结果”缺失指标明确保留未知，
   不用合成测速冒充真实语音准确率。

默认可以保存多个具名部署，但只加载选中的一个；重启恢复这个选择。普通识别请求不会下载或切换模型。如需多个模型同时常驻，启动时显式使用 `--serving-mode shared`（或 `OPENLOCALASR_SERVING_MODE=shared`）。

网页修改原子保存，重启后恢复。更新/删除先等待现有会话结束；关闭浏览器不影响服务和推理。
空安装以 unconfigured 启动，不自动下载模型。页面支持中英文。
“外观”提供 Material/GitHub/Nord/Rosé Pine 主题及浅色/深色/跟随系统模式；偏好保存在浏览器，
不改变模型配置。详见[管理说明](administration.zh-CN.md)。

`cpu` 选择 CPU；`cuda:0` 或 `cuda:GPU-...` 选择可见 NVIDIA 设备。逗号分隔多个设备创建独立副本，
不是单模型跨卡切分。详见 [设备映射与限制](shared-service.zh-CN.md)。CPU 可运行不保证大模型实时延迟。
AMD/Intel GPU 推理尚未实现，whisper.cpp 仅作参考，不是引擎依赖。

## 连接 Portal

在“下游管理”为 Portal 创建识别 Key 并立即复制（只显示一次），可按客户端重命名、停用、恢复或
永久撤销；这些 Key 无权修改管理设置。在 Portal 新增 LocalASR 实时或完整录音上游，填写可达地址
及这个识别 Key，Portal 自动发现**当前活动模型**。实时使用 `ws://127.0.0.1:10095/api-ws/v1/inference`；文件使用
`http://127.0.0.1:10095/api/v1/services/aigc/multimodal-generation/generation`。
远程服务使用 TLS 和实际主机名。容器里的回环地址指容器自身。

Portal 在识别前查询 `/v1/service`，反向代理需同时转发此鉴权 HTTP 入口和识别路径。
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

Docker 包包含 `image.tar` 和手写 Compose 说明。加载镜像，配置持久数据/模型卷和端口，启动后在网页初始化密码。
CPU/CUDA 引擎分变体，CUDA 需要宿主设备接入。网页修改要求配置卷可写。

升级前停止服务、保留数据目录，再解压匹配的新包。Python/依赖改变时重建受管环境，
不要跨机器/系统复制 venv。可选数据迁移使用 `python -m openlocalasr.entrypoints.data --source OLD_ROOT`，
目标须为新目录；保留源目录，不覆盖已有数据。

- 连接拒绝：检查进程、监听地址、发布端口和网络路由。
- 鉴权失败：Portal 使用 LocalASR 创建的识别 Key，管理页使用首次在网页设置的管理密码。
  检查识别 Key 是否停用/撤销；Portal 自己签发的客户端 Key 不适用于这里。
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
| `qwen3_asr_06b` | 分段 | Qwen-ASR 工具包，支持上下文热词和指定语言 |
| `vibevoice_asr` | 分段 | VibeVoice-ASR，仅返回转写文本；HTTP 仍限 60 秒，不返回说话人轨道 |

Qwen3-ASR 0.6B 请使用[下载器](offline-packages.zh-CN.md)准备。已有 Transformers 配置与导入包
保留原 `qwen3_asr_0_6b` ID 即可，文件不可混用。
其余六款首次安装优先读取已有的固定版本 Hub 缓存；未命中时从 `https://hf-mirror.com` 直连下载，不经过系统代理。仅安装推理所需文件并逐个校验，之后可离线使用。WeNet 的四款 U2 模型也属于原生流式；SenseVoice、Paraformer、Parakeet TDT v3、Whisper turbo 和 Qwen3-ASR 1.7B 在本服务中使用分段路径。

Linux x86-64 模型目录使用 `bash scripts/setup.sh --cuda`（CPU 省略 `--cuda`）；四款原生 WeNet 模型需要 `bash scripts/build-wenet.sh` 构建的运行时。CLI 设备策略为 `cpu`、`single`、`all` 或逗号分隔的可见卡序号/UUID。每张选中卡加载一个独立副本，可并行服务不同请求。`/settings` 选择已安装 ASR；`/admin` 还可配置部署与队列。Qwen 的 `06b`/`17b` ID 使用独立 qwen-asr 引擎与权重，而 `_0_6b`/`_1_7b` 使用模型目录的 Transformers 环境。Zipformer 原有四个核心文件仍可识别，解码热词还需固定版本的 `bpe.vocab`。

## 主题商店

商店提供经典蓝、GitHub、冰川蓝、松木玫瑰、常青、宣纸、潮墨、竹影和紫藤。经典蓝对应 LocalASR 管理页的默认配色。将同一份 `.json.openasr_theme` 文件分别安装到独立下载器、Input 和 Portal，即可在这些界面上使用相同的亮暗配色。

从“管理页 → 外观，或独立下载器顶部”打开“主题商店”。点“预览”试色，关闭商店取消预览；点“安装”立即启用。也可以选择“从文件安装”，导入官网主题或自制的 OpenASR v1 JSON（最大 16 KiB，最多 32 款）。同名不同配色需改名。“使用”切换，“移除”卸载，“恢复内置配色”保留已安装主题。亮暗模式独立切换。主题保存在当前浏览器或系统 WebView 的站点数据中；更换端口或清理数据后需要重新安装。
