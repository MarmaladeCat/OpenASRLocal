# OpenLocalASR 使用手册

[English](user-guide.md) | **简体中文**

适用版本：**0.14.0**。OpenLocalASR 在本机运行模型，通过 HTTP/WebSocket 提供识别，在 `/settings` 手动选择活动模型。协议细节见 [API](API.zh-CN.md)。项目原创部分采用 [GPL v3](../LICENSE)，权重与框架另见 [第三方说明](../third_party/README.zh-CN.md)。

## 1. 软件的逻辑架构

### 1.1 控制服务、模型目录和推理进程

```text
录音客户端 → Portal → LocalASR 的认证与协议接口（默认 10095）
                           ├─ 模型目录与下载任务
                           ├─ 当前活动 ASR 推理子进程
                           └─ 可选标点处理
```

LocalASR 不采集麦克风、不管理笔记、不向系统输入文字。通常由 Portal 适配到 Input、Notes、Drafts；开发者也可以直接调用其 DashScope 兼容子集。

控制 API 可在模型未准备好时启动。模型权重保存在独立目录，激活模型后创建本机推理子进程；**服务可访问、模型已下载、模型已加载、真实识别成功是四个不同状态**。

### 1.2 一个实例的活动模型

一个服务实例同一时刻使用一个活动 ASR 模型，所有调用者的请求模型名必须与它匹配。模型切换为服务级操作，有活动识别会话或加载任务时不能切换。需要同时使用不同模型时部署不同端口、运行目录与资源配额的实例。

默认模型是 `funasr_sensevoice_small`。模型列表中的“已安装”只表示权重结构存在，不表示对应运行时已可用。FunASR、WeNet Python 与 WeNet libtorch 是不同运行时，默认 CPU 包主要准备 FunASR。

## 2. 安装与配置

### 2.1 包型、空间和依赖

**CPU ZIP**包含产品服务、离线 wheels、校验清单、`install.py` 与 `run.py`，不含 Python、系统动态库或模型。**Docker 包**包含镜像和部署配方，自带 CPU 运行环境，仍不含模型权重。选择一种部署即可。

Windows 选 amd64，Linux 按 CPU 选 amd64/arm64。磁盘需同时容纳解压包、虚拟环境、模型和下载临时文件；可用内存取决于模型，不把安装包大小当作加载内存需求。核对发行清单 `SHA256SUMS`：Windows `Get-FileHash -Algorithm SHA256 <文件>`，Linux `sha256sum <文件>`。

### 2.2 Windows：安装 CPU ZIP

1. 安装 **Python 3.12 x64** 和微软官方 [Visual C++ x64 Redistributable](https://aka.ms/vs/17/release/vc_redist.x64.exe)。确认 `py -3.12 --version`。
2. 解压 `OpenLocalASR_0.14.0_windows_amd64_local.zip` 到可写目录，在含 `install.py` 的目录打开 PowerShell。
3. 执行离线依赖安装，再联网下载默认模型：

```powershell
py -3.12 install.py
py -3.12 run.py download funasr_sensevoice_small
```

4. 为服务生成随机 ASCII Key，并保存到自己的秘密配置中供后续启动与 Portal 使用。以下命令只在当前终端环境设置；新开窗口不会自动继承：

```powershell
$env:OPENLOCALASR_API_KEY = py -3.12 -c "import secrets; print(secrets.token_urlsafe(32))"
py -3.12 run.py --model funasr_sensevoice_small
```

5. 保持服务窗口运行，另开 PowerShell 检查公开状态：

```powershell
Invoke-RestMethod http://127.0.0.1:10095/health
```

![Windows 浏览器中的 LocalASR 健康状态](images/windows-health.png)

图为 Windows Edge 打开真实 `/health` 响应，演示服务刻意未激活模型，显示 `unconfigured`。它不是桌面管理程序，也不代表已完成模型推理；实际使用必须等到 `ready`。

### 2.3 Linux：安装 CPU ZIP

准备 Python 3.12 与 venv、`libsndfile1`、`ffmpeg`、`libgomp1`（其他发行版使用对应包名）。固定构建基线为 Debian 12 / glibc 2.36；较旧发行版先确认 wheels 与系统库兼容。

进入匹配 CPU 的 ZIP 解压目录：

```bash
python3.12 install.py
python3.12 run.py download funasr_sensevoice_small
export OPENLOCALASR_API_KEY="$(python3.12 -c 'import secrets; print(secrets.token_urlsafe(32))')"
python3.12 run.py --model funasr_sensevoice_small
```

另开终端查询 `curl http://127.0.0.1:10095/health`。保存自己的服务 Key，下一次启动沿用；每次重新生成就需要同步更新 Portal。

![Linux 浏览器中的 LocalASR 健康状态](images/linux-health.png)

图为 Linux Chrome 打开真实服务响应，同样使用未加载模型的演示状态，帮助辨别 API 存活和模型就绪。

`install.py` 校验 OS/CPU、Python 与 wheel 哈希，将包内依赖安装到 `.venv/`。数据默认放在 Windows `%ProgramData%/OpenASR/localasr` 或 Linux `/var/lib/OpenASR/localasr`，下设 `models/` 和 `cache/`。安装时提权准备权限；Linux sudo 默认将数据交给调用者，也可用 `--data-owner USER` 指定（Windows 接受 SID）。识别服务以该普通用户启动。源码安装可用本产品 Python 执行 `python -m openlocalasr.entrypoints.data --owner USER` 准备目录。`OPENASR_DATA_ROOT` 覆盖公共根，`OPENLOCALASR_DATA` 覆盖本产品根；仍支持显式模型与框架缓存覆盖。下载和服务共享默认模型目录，`--models-dir` 不再必填。

迁移前先停服。`install.py --migrate-data-from OLD_DATA_ROOT` 或 `python -m openlocalasr.entrypoints.data --source OLD_DATA_ROOT --owner USER` 通过私有暂存复制完整旧根，保留原件，不覆盖已有目标。旧 ZIP 的 `runtime/` 若含 `models/` 可作为来源。确认模型正常后再删除旧副本。之后只删除 `localasr/` 即可一并移除模型、框架缓存和状态。自定义 `install.py --directory` 后仍需直接调用该环境的 Python。

### 2.4 Linux：Docker 镜像包

解压对应架构的 `*_docker.tar.gz`，进入包内 `OpenLocalASR`：

```bash
docker load -i image.tar
cp .env.example .env
```

编辑 `.env`，至少把 `OPENLOCALASR_API_KEY` 改为自己的随机值；设置模型宿主目录、端口和模型名。再执行：

```bash
docker compose run --rm asr openlocalasr-download funasr_sensevoice_small --models-dir /models
docker compose up -d
docker compose ps
docker compose logs --tail 50 asr
```

没有 Compose 插件时使用独立的 `docker-compose` v2。容器内模型目录是 `/models`，通过卷映射到 `.env` 指定的宿主目录；不用在容器里安装第二份 Python。容器 `healthy` 只表示 API 可用，仍需查询状态为 ready。

### 2.5 接入 Portal 并完成第一轮识别

1. 确认 `/health` 返回 ready，带 Key 的 `/v1/models` 显示正确 active 模型。
2. 在 Portal 新增 OpenLocalASR 上游，端点填 `ws://127.0.0.1:10095/api-ws/v1/inference`（同机非容器示例），模型填 `funasr_sensevoice_small`，上游 Key 与服务一致。
3. 保存并测试档案，在录音客户端选中它，用一句短语开始、停止并等待定稿。
4. 检查输出和服务错误，再使用较长录音。健康查询本身不消耗一次识别任务。

Portal 在另一台机器或容器中时，填从其环境可达的地址；容器 `127.0.0.1` 是容器自身。客户端仍填 Portal 的 HTTP(S) 地址与 ASR Key，不直接填 LocalASR Key。

### 2.6 Linux x86-64：从源码启用 NVIDIA GPU

在产品源码目录用 Python 3.12 安装 CUDA 版 PyTorch。需要兼容 CUDA 12.6 wheels 的 NVIDIA 驱动。CPU 离线包与 Docker 镜像不含此运行时。

```bash
OPENLOCALASR_PYTHON=python3.12 bash scripts/setup.sh --cuda
export OPENLOCALASR_DATA="$PWD/runtime/localasr"
bash scripts/download-model.sh funasr_sensevoice_small
export OPENLOCALASR_API_KEY="$(.venv/bin/python -c 'import secrets; print(secrets.token_urlsafe(32))')"
CUDA_VISIBLE_DEVICES=0 OPENLOCALASR_FUNASR_DEVICE=cuda bash scripts/run.sh --model funasr_sensevoice_small
```

将 `0` 替换为所选 GPU 的 UUID（`nvidia-smi -L` 可查）或 CUDA 序号。每个进程只暴露一张卡，进程内编号为 `cuda:0`。就绪前日志显示实际的 `ASR model device`，`/v1/models` 的 `replicas` 显示对应物理 UUID 和请求数。显式选 GPU 但无可用设备时，Python 识别模型加载失败。

### 2.7 从干净 Linux 系统运行与打包

从 Debian/Ubuntu x86-64 的产品源码目录运行（需要网络、Bash、apt 和安装系统包的权限）。脚本准备独立 Python 3.12.10、推理依赖、原生编译工具、WeNet 运行时和选中模型。GPU 模式需要主机已安装兼容的 NVIDIA 驱动；CPU 模式无需驱动。

```bash
bash scripts/bootstrap-linux.sh run --devices cpu --model funasr_sensevoice_small
# 双卡示例：使用服务可见设备列表中的第 0、1 张
bash scripts/bootstrap-linux.sh run --devices 0,1 --model funasr_paraformer_zh
```

启动前按第 2.3 节设置业务 Key。`prepare` 只准备环境；`run` 准备后启动服务。`--devices` 或 `OPENLOCALASR_DEVICES` 支持 `cpu`（默认）、`single`（第一张可见卡）、`all`（所有可见卡）和指定序号或完整 GPU UUID 列表。序号是 `CUDA_VISIBLE_DEVICES` 过滤后的序号。多卡时只加载当前活动模型，每张选中卡一个副本，并发请求优先发给会话最少的卡。原生 WeNet libtorch 的四个目录项使用一个 CPU 工作进程；WeNet Python SenseVoice 和四个 FunASR ASR 目录项支持 GPU。CT 标点是 CPU 辅助模型，不作为活动 ASR。

`bash scripts/bootstrap-linux.sh build --deployment docker-full --arch amd64` 准备打包工具并在固定 Linux 环境中生成含 CPU/CUDA 推理依赖和 WeNet 运行时的镜像包。构建用户需可访问 Docker daemon；使用 GPU 容器还需要主机 NVIDIA Container Toolkit。解压加载后按第 2.4 节配置；CPU 使用 `compose.yaml`，GPU 使用 `docker compose -f compose.yaml -f compose.gpu.yaml up -d`。GPU 副本由 `OPENLOCALASR_DEVICES` 选择。权重独立存放，不随包分发。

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

## 3. 配置入口与具体使用

### 3.1 手动切换活动模型

浏览器访问 `http://127.0.0.1:10095/settings`，输入服务 Key、读取状态，选择已安装的识别模型并点“切换”。等 `status: ready` 再发送音频。未激活模型的请求会被拒绝，不会触发自动切换；切换前先结束现有识别会话。

参数通过启动命令、环境变量和公开模型接口管理。启动参数与环境的更改需重启服务，模型接口的激活操作则作用于当前实例。服务不会将运行时选中的模型自动写回你的启动配置。

| 配置项           | 入口与默认值                                                                  |
| ---------------- | ----------------------------------------------------------------------------- |
| 监听地址         | `--host` / `OPENLOCALASR_HOST`，本地默认 `127.0.0.1`；容器内为 `0.0.0.0`      |
| 监听端口         | `--port` / `OPENLOCALASR_PORT`，默认 `10095`                                  |
| 模型根目录       | `--models-dir` / `OPENLOCALASR_MODELS_DIR`；默认 `OpenASR/localasr/models`     |
| 启动模型         | `--model` / `OPENLOCALASR_MODEL`，默认 `funasr_sensevoice_small`              |
| 业务 Key         | `OPENLOCALASR_API_KEY`，未设置时为 `local-asr`；实际部署显式使用随机 ASCII 值 |
| 标点模式         | `--punctuation` / `OPENLOCALASR_PUNCTUATION`，`auto`（默认）、`rule`、`off`   |
| WeNet 可执行文件 | `--binary`，仅准备相应原生运行时后使用                                        |

Docker 的 `OPENLOCALASR_BIND/PORT` 控制宿主端口发布；`.env` 中模型目录是宿主路径，容器内仍为 `/models`。不要把宿主文件路径填到 Portal 的“模型名称”。

### 3.2 读取状态

`GET /health` 无需 Key，只显示服务名和状态。业务与模型接口都要 `Authorization: Bearer <Key>`，同一个业务 Key 也拥有下载和切换模型能力。

在已配置同一 Key 的 PowerShell 中：

```powershell
$headers = @{ Authorization = "Bearer $env:OPENLOCALASR_API_KEY" }
Invoke-RestMethod http://127.0.0.1:10095/v1/models -Headers $headers
```

Linux 在持有同一环境变量的终端：

```bash
curl --fail-with-body -H "Authorization: Bearer $OPENLOCALASR_API_KEY" \
  http://127.0.0.1:10095/v1/models
```

查看 `status`、`active`、`error`、`sessions` 和 `models`。模型项的 `installed`、`runtime`、`task`、`download` 帮助判断权重与任务进度。

| 状态         | 含义与下一步                                   |
| ------------ | ---------------------------------------------- |
| unconfigured | 没有活动模型；下载并激活 ASR 模型              |
| loading      | 推理进程加载中；等待完成，不重复切换           |
| ready        | 当前模型运行时已就绪；可进行真实音频验证       |
| error        | 读取 `error` 和服务日志，修复模型/依赖后再激活 |

### 3.3 下载模型与激活是两步

需要只启动管理 API 时，启动前将 `OPENLOCALASR_MODEL` 设为空字符串；Docker 可在 `.env` 使用 `OPENLOCALASR_MODEL=`。这与未设置变量、采用默认模型不同。

例如改用中文 Paraformer，在 PowerShell 中提交下载：

```powershell
$body = @{ model = 'funasr_paraformer_zh' } | ConvertTo-Json
Invoke-RestMethod http://127.0.0.1:10095/v1/models/download -Method Post `
  -Headers $headers -ContentType 'application/json' -Body $body
```

Linux 对应：

```bash
curl --fail-with-body -X POST -H "Authorization: Bearer $OPENLOCALASR_API_KEY" \
  -H 'Content-Type: application/json' -d '{"model":"funasr_paraformer_zh"}' \
  http://127.0.0.1:10095/v1/models/download
```

返回 **202**只表示受理。随后查询 `/v1/models`，观察该模型的下载进度、错误与 `installed`，下载完成后再激活：

```powershell
Invoke-RestMethod http://127.0.0.1:10095/v1/models/active -Method Put `
  -Headers $headers -ContentType 'application/json' -Body $body
```

```bash
curl --fail-with-body -X PUT -H "Authorization: Bearer $OPENLOCALASR_API_KEY" \
  -H 'Content-Type: application/json' -d '{"model":"funasr_paraformer_zh"}' \
  http://127.0.0.1:10095/v1/models/active
```

再次返回 202 仍不是 ready；等加载结束后，同步修改 Portal 档案的模型名称。若需要重启后继续用它，修改启动参数或 `OPENLOCALASR_MODEL`。一次只下载一个模型，活动识别和加载期间禁止切换。

### 3.4 如何选择模型

默认 FunASR SenseVoice Small 支持多语种；中文或英文可分别尝试 `funasr_paraformer_zh`、`funasr_paraformer_en`；`funasr_seaco_paraformer` 属于另一 FunASR 模型。先用固定短录音比较语言、准确率、速度与内存，再决定。

`funasr_ct_punc` 是标点模型，task 为 punctuation，**不能作为 ASR 活动模型激活**。`sensevoice_small` 与 `funasr_sensevoice_small` 是不同运行时的不同 ID，不能因名称接近互换。WeNet libtorch 系列需要额外的原生运行时，默认 FunASR ZIP 不包含它。

模型具备某种上游能力不代表本服务已暴露对应接口：当前不支持会话级个人热词，也不提供真实 Token 用量。不要把 Portal 的热词保存成功或 Token 空值当作本地模型已采用。

### 3.5 标点与音频格式

`off` 跳过服务额外标点处理，保留识别引擎返回内容；`rule` 使用规则，`auto` 尝试可用标点模型并在不可用时回退。可另下载 `funasr_ct_punc` 到同一模型目录，auto 模式按需加载；它不会替换当前 ASR 模型，首次加载可能增加等待。

通过 Portal 使用时由客户端处理采样与协议。直接调用 WS 时发送 16 kHz、单声道 PCM16 little-endian，先 run-task，等 task-started 再发二进制音频，最后 finish-task 并等 task-finished。HTTP 接口接受最长 60 秒的 16 kHz 单声道 PCM16 WAV Base64 Data URI，不接受普通文件路径、MP3、任意音频 URL 或 SSE。完整请求及事件样例见 [API](API.zh-CN.md)。

## 4. 额外配置与复杂使用

### 4.1 离线模型和自定义目录

可在联网机器下载完整模型目录后复制到离线机器相同的模型根下，保留模型文件、配置、词表和下载清单。不要仅拷贝 `model.pt`，更不要把整个模型根多套一层目录。`installed` 的结构判断不等于推理完整性检查，复制后仍需加载并识别固定音频。

已有同名目录但不完整时，下载器会报错以免覆盖；确认里面没有需要保留的内容后移到备份位置，再重试下载。下载临时目录不要当作完成模型交给另一实例。

熟悉 FunASR 的使用者可在模型根放 `catalog.json`，数组中新增唯一 name、title、description、repository 和固定 revision；自定义项当前只支持 `runtime="funasr"`、`task="asr"`。不要复用内置名称。自定义仓库的依赖、模型接口与许可需与运行时匹配，登记成功不表示任意模型都能推理。

### 4.2 远程、容器和多实例

本机私用保留回环监听；远端使用明确的网卡地址，并由代理提供 HTTPS/WSS。业务 Key 同时允许模型管理，通常只交给 Portal 管理者，不作为普通客户端识别 Key 分发。

Portal 与 LocalASR 同一 Docker 网络时可用服务名；不同 Compose 项目需共享网络或使用可达宿主地址。只修改 Portal URL 不会改变 LocalASR 的监听接口。

多实例使用独立端口和可写目录，避免多个进程同时下载到同一模型目标。若启用 CT 标点，还需分开 `OPENLOCALASR_PUNCTUATION_PORT`（默认 10097）。CPU 与内存有限时并发增加会延长等待；按真实音频测量后分配实例和线程，不以请求能建立作为吞吐保证。

### 4.3 停止、备份和升级

前台运行按 Ctrl+C 正常停止，Docker 在对应部署目录 `docker compose down`；宿主模型卷仍保留。先让调用者结束录音，再停服；断开的识别任务需新建，不续传旧连接。

备份模型目录、`catalog.json`、自己的启动配置/`.env` 和 Key。升级解压新 ZIP，重新执行 install.py 建立对应系统的环境，再指向原模型目录；不要跨 OS/CPU 复制 `.venv`。Docker 加载新镜像并更新 IMAGE，保留模型挂载，重建后验证 active 与 ready。

改变 Key、端口或活动模型都要同步 Portal 档案。只重装依赖不能修复上游填写的错误模型名。

## 5. 常见问题与解答

### Windows 报 `c10.dll`、WinError 126？

确认 Python 3.12 x64、包的 amd64 架构和官方 VC++ x64 运行库，再看更具体的依赖加载错误。不要从不明网站下载单个 DLL 放进系统目录。

### Linux 缺 `libgomp.so.1` 或音频库？

安装系统 OpenMP、sndfile 和 ffmpeg 依赖，检查 glibc 基线。ZIP wheels 不替代系统动态库；Docker 镜像和宿主本地包的环境也不同。

### 下载命令提示必须提供 `--models-dir`？

当前源码的 `--models-dir` 可省略，并与服务共享默认目录。旧安装包仍要求此参数，使用旧包时明确指定实际统一模型目录。

### 下载 ready，但服务还是 unconfigured/error？

下载只落盘，还要激活。核对下载目录与服务目录一致、模型 task 为 asr、运行时依赖正确；`error` 时看日志，不因返回 202 就开始录音。

### 401、400、409、502、504 分别怎么处理？

401 检查业务 Key；400 检查模型名、请求字段和音频格式，模型不匹配也可能出现；409 常见于模型未就绪或切换被活动任务阻止；502 查推理连接/进程；504 表示识别等待超时。WS 建连后的失败会使用任务事件，不都表现为 HTTP 状态码。

### 只在说完后出字，或者耗时很长？

不同模型的流式/分段预览能力不同，不能把所有 FunASR 模型当成同样的实时引擎。固定音频比较总耗时、首字和稳定定稿时间，检查 CPU、内存与并发；首次加载和后续热运行分开记录。

### 热词、标点模型或模型名称设置后没有效果？

当前没有会话级热词；标点模型不能激活为 ASR；改配置后核对运行实例而不是只看文件内容。Portal 的模型名称必须和 `/v1/models` 的 active 完全一致。

反馈附 OS/CPU、Python、模型 ID、部署方式、状态和脱敏日志。真实录音、模型准确率与包级检查要求见 [测试约束](testing.zh-CN.md)。
