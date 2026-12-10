# 离线模型、下载器与依赖环境

[English](offline-packages.md) | **简体中文**

独立启动器保留显式设置的 `SSL_CERT_FILE` / `SSL_CERT_DIR` 和系统信任根。
若精简宿主没有任何信任根，则使用私有 pip 已携带的 Mozilla CA 证书包；
HTTPS 证书校验始终启用。

OpenLocalASR 0.15.1 将服务自带 Python、模型文件和独立推理环境分开管理。目标机器没有 Python
或无法联网时，Linux DEB、Windows MSI 均自带 Python。
服务内置完整下载流程；需要在另一台机器准备资源时，使用匹配准备机器系统和架构的独立下载器 ZIP。
安装后的 CLI 为 `openlocalasr-downloader`，源码入口为 `python scripts/downloader.py`。

## 下载器 WebUI（Windows / Linux）

直接联网使用 LocalASR 时，登录 `/admin` 后打开“在线下载”，保存目标平台与网络设置，选择
模型及完整环境，点击“开始下载”。同一个任务先核实清单，成功后自动继续下载。
完成后点击“导入本机”，直接导入服务器上的 ZIP，
无需先下载到浏览器再上传。在“离线导入包”查看导入结果、安装环境，并在模型设置中选择该环境后部署。

内置入口与独立下载器共用队列、解析器、传输校验和页面。内置 API 使用管理会话鉴权，
识别 Key 无权下载或导入。关闭页面不会取消任务，“返回环境安装”也不会停止识别服务。
默认下载目录为 `<服务数据目录>/downloads/`，目录设置跨重启保留。
发布包通过 `OPENLOCALASR_WHEELHOUSE` 提供匹配版本的产品 wheel。

联网下载需要可用的出站 DNS/HTTPS。Docker `--network none` 会禁止下载，即使浏览器仍能通过
转发访问服务。模型的“离线加载”设置只影响推理权重加载，不禁止管理员明确发起下载。

在联网机器解压 `OpenLocalASR-Downloader-only_0.15.1_<系统>_<架构>.zip`，
选择 `windows_amd64`、`linux_amd64` 或 `linux_arm64`。每包仅含对应平台运行时，
根目录提供 `downloader.cmd`（Windows）或 `downloader.sh`（Linux）、一份双语 `README.txt`
及存放私有 Python、依赖和许可证的 `app/`。请保留整个目录。
不需要系统 Python，也不需要先启动 LocalASR 服务。Windows 双击启动脚本，
Linux 运行 `sh downloader.sh`，默认打开浏览器；任务和缓存默认存放于启动器旁的
`LocalASREnv-0.15.0/`，也可在下载设置中保存其他绝对目标目录。
`app/python/` 只包含本平台的 Python 和依赖；三个包共用核心源码和页面，需完整解压。
下载器按需在前台运行，不应注册为 systemd/SCM 服务或配置自动重启。

Linux 下载器 ZIP 支持 **Ubuntu 18.04 / glibc 2.27 及以上**，自带 Python 3.12，
无需安装 Python 或 Docker。升级时解压到新目录，保留旧 `LocalASREnv-0.15.0/` 数据目录，
在下载设置中选择该目录即可复用任务和缓存。此主机基线用于下载，不代表可在旧系统运行导出的推理环境。

如需使用可选的容器下载器，可以先加载轻量控制 Docker 镜像，将
`scripts/downloader-container.sh` 复制到可写目录并执行 `sh downloader-container.sh`。
终端打印带 key 的 URL，仅将端口发布到回环地址，退出后自动删除容器；数据保留在脚本旁的
`LocalASREnv-0.15.0/`。可用 `OPENLOCALASR_DOWNLOAD_PORT`、`OPENLOCALASR_DOWNLOAD_DIRECTORY`
及 `OPENLOCALASR_DOWNLOADER_IMAGE` 修改默认值，镜像需匹配主机架构。
浏览器中的目标目录应保持 `/downloads`，它是容器退出后仍保留的宿主挂载目录。此入口不注册服务。

包的架构只决定下载器自身的 Python。
模型源限流（HTTP 429/503）时，当前任务会在有限预算内等待并自动重试，
等待期间保留本任务暂存区已完成的文件。重试耗尽后，请稍后重新提交或选择其他下载来源。
请在**连接与设置**中明确选择并保存目标 OpenLocalASR 平台：Windows amd64、
Linux amd64 或 Linux arm64。Linux 目标要求 glibc 2.36 及以上，所有目标使用 CPython 3.12。
glibc 限制来自项目选择的 Debian 12 原生构建基线，DEB 安装包也声明该依赖；
它不是下载功能或 Python 本身的固有要求。
依赖标签、条件标记、原生组件及导出清单均按此目标处理，不沿用下载器主机平台。
仅提供源码的原生依赖仍需匹配目标的预构建 wheel，不能将主机二进制改名冒充其他平台。
跨平台准备 WeNet 时，先从目标平台下载器的 `app/wheels/` 复制
`openlocalasr_wenet_native-*.whl` 到当前下载器的 `app/wheels/`，再核实；
默认仅随包提供本平台的原生组件，无需复制目标 Python。
如需选择目录、监听地址或端口，可从终端启动：

```bash
# Linux
sh downloader.sh --host 127.0.0.1 --port 10096 --work-dir ./runtime/downloader
# 监听全部 IPv4 网卡，允许局域网访问
sh downloader.sh --host 0.0.0.0 --port 10096
```

```bat
rem Windows
downloader.cmd --host 127.0.0.1 --port 10096 --work-dir .\runtime\downloader
downloader.cmd --host 0.0.0.0 --port 10096
```

不指定子命令即进入 WebUI；`--help` 和 `web --help` 均列出 `--host`、`--port` 等选项，
监听地址与端口一样在每次启动时指定。`--open-browser` 自动打开生成的链接。
源码用户用 Python 3.12 执行 `python scripts/downloader.py`，准备环境时需加
`--product-wheel <同版本发布wheel>`。

默认监听 **127.0.0.1:10096**。`--host` 指定网卡 IP/主机名，`0.0.0.0` 或 `::` 监听所有网卡，
`--port 0` 自动选择空闲端口。每次启动在终端生成新的随机 `/?key=...` 链接；远程访问时只替换
主机地址，保留 key。正确链接建立 HttpOnly、SameSite=Strict 浏览器会话，并跳转清除地址栏 key。
页面、静态资源、接口和导出均要求认证；裸链接或错误 key 无法授权新浏览器。
已认证浏览器在下载器关闭前可重开干净链接。key 不持久保存，重启后旧 key 失效；
接口客户端可用 `Authorization: Bearer <启动key>`。

可按**原生 realtime**、**非 realtime · 分段识别**、标点辅助和支持语言筛选。
WebSocket 分段预览不等于原生流式推理。卡片展示运行环境名称/版本、完整语言清单、
设备/精度及热词能力；FLEURS 详情按准确模型 ID 复用设置页的记录，保留日期、硬件、
语料身份和缺失观测值。
Qwen3-ASR 1.7B 只提供 Transformers 版本（`qwen3_asr_1_7b`），与 Voxtral 共用环境；
已有 toolkit 版本部署和导入仍受支持。
Qwen 0.6B、SenseVoice 的适配器变体合并到同一模型卡。卡片内选择运行适配器，
准确模型 ID、评测、文件清单和依赖随选项展示，互不混用。
切换适配器会清除该模型族的清单选择，需明确加入所选适配器。

侧栏依次为**连接与设置、模型选择、下载任务**，点击可跳转。
任务自己的阶段条显示当前位置；导出包准备好后才完成最后一步。

将模型卡片加入**下载清单**，选择 CPU/CUDA，点击一次**开始下载**。
同一任务依次显示**核实清单、下载资源、校验打包**。核实结果保留在详情中，
核实成功后自动继续，离开页面也无需再次确认；核实失败则停止该任务。
核实通过包索引、核心元数据和有界 ZIP Range 查询解析版本及文件大小，
不预先下载完整的大型二进制依赖。小型仅源码依赖可能需要单独在线构建，逐项展示该阶段。
源缺少元数据和 Range 支持时明确提示，不静默下载大型 wheel。
跨目标准备时，`crcmod==1.7` 使用上游自带的纯 Python 实现：
下载器校验固定源码 SHA-256 后打包为通用 wheel，无需编译器，也适用于 Windows 下载 Linux 环境。
旧的本机原生构建缓存不会被复用。CRC 计算比可选 C 扩展慢；
其他仅支持原生编译的源码依赖仍需匹配目标平台的 wheel，不会将本机二进制改名冒充目标文件。
模型和依赖逐项显示名称、版本/revision、GB 大小及核实状态。
模型卡只展示全部模型文件大小，另有专门的 Realtime/分段标识；下载清单也使用模型卡。
大小统一为十进制 GB（1 GB = 1,000,000,000 字节），共享依赖只计一次。
已有完整本地环境缓存时可展示展开占用估计，该估计不含基础 Python、字节码和临时空间。
WeNet 归档大小指上游压缩归档，缓存模型大小按本地实际文件计算。

在**下载设置**选择官方 PyPI、清华或自定义镜像；仅选择“自定义”才能编辑 PyPI/HF URL。
连接方式可选**直连**（禁用继承的 HTTP/HTTPS/ALL 代理变量）、**指定 HTTP(S) 代理**
或**使用启动环境的代理**。
PyTorch 提供自动、CPU、cu124、cu128 和自定义来源；cu124 选择配套的 Torch/Torchaudio 2.6.0，
自动 CPU/cu128 使用 2.9.1。仍需解析各模型传递依赖及平台文件；选择来源不等于模型/GPU 已兼容。
可用 JSON 按引擎定制依赖，例如 `{"whisper":{"constraints":["numpy==2.2.6"]}}`。
编辑内容先保留为草稿，**保存设置**成功后才生效；“恢复已保存值”放弃草稿。
非敏感设置跨重启保存，代理仅在当前下载器会话内生效；指定代理在重启后恢复为直连，需重新输入。
已运行任务保持原设置；修改目录需等待任务结束并获得新目录锁，旧数据保留，不自动搬移。

目标目录统一容纳模型、共享 wheel、元数据/解析缓存、前端 wheel、pip/Hub/Torch 缓存、
临时文件、任务记录和导出包。切换目标后，原启动目录只需保留目录定位信息。
刷新浏览器不会自动保存草稿。

核实成功后，同一个工作进程自动下载已核实的 wheel 文件、检查哈希、禁网解析完整性后导出；复用元数据和完整缓存。
每个新任务核实自己的选择与来源快照；修改选择或保存新设置不会取消或改变已提交任务。
准备后的模型/依赖缓存发生变化时会拒绝任务，避免静默导出不同内容。
同引擎、设备和兼容配方共享一个环境，仅支持 CPU 的模型保留 CPU 环境。
准备进度展示真实的清单核实/依赖阶段，依赖解析期间不伪造百分比。共享 wheel 及 pip 缓存
减少相同制品重复传输；元数据解析仍可能访问配置的源。

提交后进入任务详情。“返回任务列表”展示任务数量，并可筛选进行中、完成、失败或取消的任务。
立方体图标代表模型，服务器叠层图标代表环境，同时保留文字标签。
每个任务在 `<工作目录>/tasks/<任务ID>/` 中独立存放临时工作文件及 ZIP。
点击任务标题查看保留的核实结果、模型和环境依赖的组件进度、目标平台、目录、错误及校验值。
核实完成不会将组件标为下载完成。字节进度明确标注当前操作，未知总量时不伪造百分比。
**新建下载任务**开始新的选择，已有任务继续排队执行。经校验的共享缓存保留在工作根目录；
取消一个任务不会取消其他任务或覆盖其导出。

模型下载暂存于与 `models/` 同盘的 `tasks/<任务ID>/.openlocalasr-download-*`，
全部文件校验完成后才发布为正式模型。这些是临时文件，不是另一份已安装模型。
取消时先回收 worker 再清理暂存文件；重启后将中断任务的“已取消”状态写回磁盘，
并重新清理非活动任务所属的模型、wheel 和打包暂存内容。worker 锁保护仍在工作的下载进程。
已完成导出与共享缓存会保留。阶段变化时保存进度，同阶段的进度落盘间隔至少两秒。

旧版在强制退出后可能留下 `models/.opennotes-download-*`，这是历史沿用的临时目录名。
这类目录没有可靠的任务归属，不自动删除；先停止原下载任务，核实完整模型或导出包，
再移除已确认冗余的未完成目录。未完成模型文件不会自动断点续传。
新下载的模型收据使用 `openlocalasr-model.json`；既有 `opennotes-model.json` 收据与已完成导出包仍可使用。

已核实模型的文件请求使用 `OpenLocalASR/<版本>` 标识，包括配置镜像的重定向请求。
HTTP 失败会显示状态码及模型内相对文件名，不泄露签名 URL。清单解析完成不代表文件一定可访问；
实际下载仍逐个验证已核实的大小和校验值。

制包完成后浏览器“滴”一声，并显示**保存导入包**及 ZIP 的 SHA-256。先点击**试听提示音**
启用并检查声音；浏览器自动播放策略或标签页静音可能阻止提示音，需保留页面打开。

**退出下载器**关闭服务并取消未完成任务及其子进程，Ctrl+C 同样退出。只关闭浏览器标签页
不会中断下载，可重新打开带 key 的链接。已完成导出和任务记录保存在
`<工作目录>/tasks/<任务ID>`、`<工作目录>/jobs`，中断任务重启后标记为已取消。
同一工作目录仅允许一个下载器占用；网络/代理凭据不进入任务记录或导入包。

依赖按保存的目标平台准备，与下载器主机平台无关；
纯模型包可跨平台。WebUI 生成的 schema-v2 多环境包由配套 LocalASR 0.15.1 导入，
导入器也兼容此前 schema-v1 CLI 包。使用 v2 包前请同步更新同次发布的服务。

## 发现磁盘上的模型

在设置 → 模型选择中查看**服务端模型目录**，将完整文件放到
`<模型目录>/<目录中的模型 ID>/`，例如 `whisper_small`，点击**刷新本地模型**即可。
刷新只读磁盘，不联网、不重启。修改根目录时，在本机启动服务前设置
`OPENLOCALASR_MODELS_DIR`。远程浏览器的磁盘与服务器不同，应使用 ZIP 上传传输文件。

可用状态依据必要文件、以及固定制品的文件大小判断；拒绝空权重和 Git LFS 指针。
发现模型不等于完整哈希审计或推理验收。自定义 FunASR ID 需要先在服务器本地
`catalog.json` 注册；导入不会改写该文件，也不会猜测未知目录对应的模型。

每个模型保留**下载权重**按钮，并增加**下载命令**，可选择 POSIX sh、PowerShell 或 Windows cmd。
Hugging Face 模型提供 `hf download`，以及按文件生成的 `curl`、`wget` 命令；
选择一种工具后执行该组全部命令，命令包含目录版本和目标位置。HF 命令设置 `HF_ENDPOINT`，
专用下载器还校验上游哈希。ModelScope 文件清单、压缩包解包、多资源模型交给专用下载器。
不把单独的 `git clone` 当作完整下载方案，因为还需要拉取 Git LFS 实体并切换指定修订。
手动使用 Git 准备时，移除 `.git`，确认放入真实权重后再刷新或打包。

## 在联网机器准备

下载单个模型：

```bash
python scripts/downloader.py model whisper_small --models-dir ./runtime/downloaded-models
```

不联网，将已有模型制作成导入包：

```bash
python scripts/downloader.py bundle \
  --model whisper_small --models-dir ./runtime/downloaded-models --local-only \
  --work-dir ./.cache/offline-work --output ./runtime/whisper-model.zip
```

省略 `--local-only` 会先下载缺失模型；重复 `--model` 可包含多个模型。
模型目录中也可以放通过其他工具手动下载的完整文件。

### 定制依赖环境

依赖准备使用**与目标同系统、同架构的 CPython 3.12**。Linux 准备环境的 glibc 基线不能高于目标。
推荐使用匹配的原生发布包及其自带 Python。目前不支持依赖跨平台解析。

配置示例（另见[示例文件](../examples/offline-whisper-cpu.json)）：

```json
{
  "engine": "whisper",
  "device": "cpu",
  "requirements": [],
  "constraints": ["numpy==2.2.6"]
}
```

配方支持 `funasr`、`whisper`、`sherpa`、`qwen`、`transformers`、`funasr-nano`、
`firered`、`wenet-python`、`wenet-native`；设备支持 `cpu`、`cuda`，其中
`sherpa`、`wenet-native` 仅 CPU。`requirements` 添加包，可指定 extras 和版本；`constraints` 限定依赖版本。
两者接受包名/版本表达式，不接受脚本、URL、本地路径或 pip 参数。
产品引擎的固定版本继续生效，冲突约束会导致解析失败，不会悄悄替换引擎。

FireRed、WeNet Python 包含固定修订的前端 wheel；请通过下载器准备后，在设置页导入安装，
直接安装引擎的入口会提示使用这条完整路径。WeNet 原生环境使用平台专用预构建 wheel，
包含可执行文件、动态库、许可证及源码来源。Windows 使用原生 MSVC/LibTorch 程序，
Linux 使用对应架构的 ELF 程序。下载器从发布 wheelhouse 或目标 `frontend-cache/`
查找固定修订载荷；核实和离线导入均不需要 Docker 或编译器。
缺少匹配载荷表示发布资源不完整，不能静默更换模型或退化成分段识别。
目录返回已开放的平台；新平台需通过安装和真实推理检查后再开放。

使用**发布包 `wheels/` 中版本匹配的 OpenLocalASR wheel**：

```bash
python scripts/downloader.py bundle \
  --model whisper_small --models-dir ./runtime/downloaded-models \
  --recipe examples/offline-whisper-cpu.json \
  --product-wheel ./wheels/openlocalasr-0.15.1-py3-none-any.whl \
  --work-dir ./.cache/offline-work --output ./runtime/whisper-with-dependencies.zip \
  --tsinghua
```

原生发布包将 `python scripts/downloader.py` 换为 `sh downloader.sh` 或 `downloader.cmd`，
并将自己的 JSON 配方放在包旁边。省略 `--model` 可制作纯依赖包。
CLI `bundle` 输出 schema v1，包含至多一个环境；WebUI 输出 schema v2，包含多个环境和共享 wheel。
纯模型包不受平台限制。

下载器解析依赖，在联网机器上为仅源码发布的包构建 wheel，并验证完整 wheel 集合可离线解析。
因此准备机可能需要构建工具。传到服务的只有 wheel，不复制 venv 或用户 site-packages。
Python 及基础系统库由原生发布包提供，CUDA 仍需目标机器兼容驱动。
ZIP 导入不安装任意系统库、驱动或原生工具链。

### 镜像与代理

- `--tsinghua`：清华 **PyPI** 镜像，不会自动替代模型源或 PyTorch 源。
- `--index-url https://.../simple`：自定义 Python 包索引。
- `--torch-index https://download.pytorch.org/whl/cu128`：指定 PyTorch 源；
  默认按配方选择 `cpu` / `cu128`，Torch、Torchaudio 仍使用产品固定版本。
- `--hf-endpoint https://huggingface.co`：HF 模型地址，也读取 `HF_ENDPOINT`。
- `--proxy http://127.0.0.1:7890`：模型与依赖下载共用代理；
  未指定时读取标准 `HTTP_PROXY` / `HTTPS_PROXY` / `NO_PROXY`。

服务端一键下载同样遵循 `HF_ENDPOINT` 和标准代理变量，不再硬编码绕过代理。
带凭据代理建议通过环境变量设置，避免进入命令历史。索引/模型地址不接受内嵌凭据。
网络设置和代理凭据不会写入导入包清单；显式代理覆盖继承的 `NO_PROXY` 绕过列表，
TLS 校验保持启用。

## 在设置中导入和安装

1. 打开**离线导入包**，选择下载器 ZIP，点击**导入包**。上传采用流式传输并显示进度，
   服务器随后在后台校验和导入。
2. 结果显示新增/复用的模型及依赖环境身份，非法包显示错误，模型刷新后即可发现。
3. 对依赖包点击**离线安装环境**：服务使用自带 Python 创建新 venv，只安装导入的 wheel，
   执行 `pip check` 和引擎模块导入检查。失败只清理本次新环境，保留依赖集供重试。
4. 在**模型设置 → 选择兼容环境**中选择带内容指纹的环境名称。原有自动匹配策略保留，
   已有部署不会自动切到导入的定制环境；部署并启用时才真正加载模型。

上传上限 32 GiB，解包上限 64 GiB、100,000 文件；大型集合可拆成纯模型包和纯依赖包。
磁盘需容纳 ZIP、暂存文件、目标模型副本及安装环境。反向代理可能需要提高请求大小/超时。
同一时刻接纳一个上传/导入任务和一个环境安装任务。刷新页面会断开尚未完成的上传；
已接纳的后台任务保留至服务重启，最多显示最近 20 条。模型和依赖集跨重启保留，
导入本身不会启用部署。

## 清单、冲突策略与信任边界

ZIP 包含 `manifest.json`、`models/<id>/...` 和可选的 `wheels/*.whl`，清单记录：

- 格式 `openlocalasr-offline`、文件格式版本 `1`（CLI）或 `2`（WebUI 集合）、产品版本、
  UTC 创建时间；文件格式升级不改变公开 HTTP 协议 v1；
- 模型 ID、适配器/运行时、来源仓库及目录修订；
- 可选的引擎、设备、附加依赖、约束配方及系统/架构/Python/glibc 目标；
- 每个文件的相对路径、字节数、SHA-256。

schema v2 用 `environments` 数组替代单个 `environment`，每项包含 `recipe`、`target`、
`wheels`（指向共享文件清单）。导入时归一化为各自独立可安装、带内容指纹的依赖集；
发布前校验全部环境，导入结果列出所有环境，再为各模型安装并选择对应环境。

发布文件前检查产品版本、已知模型元数据、依赖平台、完整文件清单、文件类型、大小和哈希。
拒绝链接、路径穿越、重复/大小写碰撞路径、特殊文件和未声明文件。
只能导入服务器目录中已知的模型，协议中不接受可执行安装脚本。

同 ID 模型文件与哈希完全一致时复用；存在任何内容差异时，整包在发布前失败，保留当前模型。
没有强制覆盖功能；需要在本地考虑已有部署后处理冲突，不要随意重命名目录模型 ID 或已安装环境。

环境配方、目标平台、完整 wheel 清单共同生成 SHA-256 指纹，名称为
`<引擎>-<设备>-<前20位十六进制>`；复用时仍比较完整指纹/内容，不同依赖可并存。
通过同文件系统目录重命名发布，正常捕获的失败回滚本次新增目录。
突然断电可能留下暂存目录或已发布的完整目录，重试可安全复用完全相同制品；
不宣称跨文件系统的崩溃原子事务。确认没有导入任务后，可在本地清理残留
`.upload-*` / `.import-*` 隐藏文件。

哈希证明传输完整性，不证明发布者身份。只导入可信来源包，wheel 在安装/导入时是可执行软件。
环境检查不等于模型质量、GPU 可用性、原生库兼容性或真实推理验收；
这些需按[测试要求](testing.zh-CN.md)分别验证。
