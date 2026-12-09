# 无桌面管理与运行环境包

[English](administration.md) | **简体中文**

OpenLocalASR 是后台/服务器进程，同一 HTTP 端口提供 `/admin` 管理页面，`/settings` 打开同一界面。服务器不需要桌面或
Node.js，关闭浏览器不影响识别。无人值守部署见 [Windows SCM、systemd 与 Docker](service-hosting.zh-CN.md)。

## 启动与连接

设置可写的 `OPENLOCALASR_DATA` 后启动，默认监听 `127.0.0.1:10095`。首次访问 `/admin`，
设置并确认 12–1024 字符的管理密码，以后使用该密码登录。30 分钟 Bearer 会话仅保留在页面/服务内存中，
不写浏览器存储；退出立即失效，重启使全部会话失效。“接入与 Key”可以修改密码并使其他管理会话失效。
服务器仅持久化加盐 scrypt 密码哈希。配置文件不放凭据，`OPENLOCALASR_API_KEY` 不再用于服务端鉴权。
管理与识别使用独立 Bearer 凭据；HTML、静态资源、`/health` 和初始化/登录入口公开，初始化使用短时页面挑战值。
远程管理使用同时转发 HTTP/WS
的 HTTPS 反向代理或 SSH 隧道。服务不会打开服务器桌面窗口。

空安装以 unconfigured 状态启动，不自动下载默认模型。先选择模型、准备配套环境，再点击“部署并启用”。
Qwen3-ASR 使用独立 Transformers 适配器；whisper.cpp 仅为设计参考，不是依赖。
当前 CPU/CUDA 包选项没有启用 AMD/Intel GPU 推理。

## 发布包选择

原生变体通过本产品公开构建入口生成：

```bash
# 内置 Python 和轻量控制服务，稍后安装所选引擎。
python scripts/build.py --deployment local --arch amd64 --engine none --bundle-python
# 内置 Python、Qwen CPU 推理依赖及离线 wheels。
python scripts/build.py --deployment local --arch amd64 --engine qwen --bundle-python
# 内置 CUDA 用户态推理依赖，宿主驱动仍需自行准备。
python scripts/build.py --deployment local --arch amd64 --engine qwen --torch-index cu128 --bundle-python
# 内置 Python 与 Whisper 推理依赖。
python scripts/build.py --deployment local --arch amd64 --engine whisper
```

引擎可选 `none`、`funasr`、`whisper`、`sherpa`、`qwen` 或逗号分隔的组合。固定 sherpa 包仅支持 CPU，
不能放入 CUDA 变体。Linux 在 Python 3.12.10 / Debian 12 容器构建，内置 Python 要求 glibc 2.36
或更新版本。解释器和非 glibc 依赖库来自隔离构建环境；glibc 与 GPU 驱动由宿主提供。
Windows 在隔离的 Python 3.12.10 环境构建，宿主仍需匹配的 Microsoft Visual C++ 运行库。
各系统/架构分别发布。权重独立于可执行环境包，可下载或导入完整本地副本。

Linux 服务交付 DEB，Windows 交付 MSI，均自带 Python 并注册自动启动服务，
无需系统 Python 或 `install.py`。安装器管理升级，卸载保留服务数据。
仅下载工具使用按系统/架构拆分的 ZIP。清单记录引擎及 CPU/CUDA，详见[服务托管](service-hosting.zh-CN.md)。

NVIDIA 需要兼容的宿主驱动。使用预编译包通常不需要完整 CUDA 开发 Toolkit。
PyTorch/torchaudio CUDA 变体使用 2.9.1/cu128。容器还需要 NVIDIA Container Toolkit 等宿主设备接入，
镜像提供用户态库。无 GPU 机器安装 CUDA 包只能算环境准备，不能算 CUDA 验收。

## 浏览器操作

- **服务状态**：查看活动模型、就绪/错误、会话、排队及 CPU/GPU 设备。
- **模型选择**：搜索目录、下载权重或进入模型配置。完整离线制品放入 `models/<目录ID>`，下载不会激活模型。
- **模型设置**：保存具名配置、选择活动模型。引擎及支持的精度、语言、热词跟随模型；CPU/CUDA
  由副本设备决定，没有独立的引擎/环境任选菜单。`runtime: "auto"` 优先使用已安装的
  `<模型引擎>-<后端>` 环境，否则使用发布包/本地解释器。没有托管安装器的模型使用其配套发布包
  或本地配置环境。安装/库导入检查不等于模型推理就绪。
- **配套环境**：在所选模型的设置中安装。在线安装下载依赖；勾选离线后 pip 仅使用发布包 wheels。
  离线包必须包含所选引擎的完整依赖。安装版需设置 `OPENLOCALASR_WHEELHOUSE` 指向发布包 wheels，
  安装版服务托管入口自动设置；源码可使用自身项目元数据。安装环境要求服务使用 Python 3.12。
- **检查环境**：检查库导入和设备可用性，不执行模型推理。没有 GPU 时，CUDA 环境可安装并显示
  `device_available: false`，以后在 GPU 主机复查。受管环境位于 `runtimes/<引擎>-<后端>/`，页面展示
  安装步骤及有长度上限的 pip 输出。失败任务创建的环境会清理。手工替换/删除环境前停止服务，
  不在机器间直接搬运 venv。
- **部署容量**：设置对外名称、制品、副本设备、支持的精度、线程、有界队列、加载超时、默认语言/热词、
  离线/下载策略。每副本同时处理一个推理会话。“部署并启用”保存配置并实际加载到所选硬件；HTTP API
  不传 `activate: true` 时仍可保存待用配置。更新/删除先排空现有会话。
  失败部署可通过编辑后保存重试。
- **自管环境**：在本地配置中以 `python` 指定解释器绝对路径，代替 `runtime`。HTTP 不接受执行路径，
  模型未变时网页编辑保留本地路径；网页更换模型或设备后改为自动配套。本地配置两者都留空则使用
  服务解释器，包括发布包已带引擎。显式指定的托管环境名称仍会校验模型兼容性。
- **外观**：Material、GitHub、Nord、Rosé Pine 主题，浅色/深色/跟随系统模式。
  语言和外观保存在当前浏览器；切换栏目或语言保留表单草稿。

### 导入环境与 GPU 选择

离线环境安装完成后，在“选择兼容环境”中选中带完整指纹的环境名称。“自动”仅匹配标准的
`<引擎>-<后端>` 名称，不会选择自定义导入环境。修改副本设备时，已明确选中的环境只要仍兼容就会保留；
切换到 CUDA 时，不兼容的纯 CPU 环境会重置为“自动”。

GPU 编号属于服务/容器内可见设备列表，不是宿主完整列表。仅暴露一张物理 GPU 的容器使用
`cuda:0`；`cuda:1` 不是同一张卡的另一种编号。状态页也显示 UUID，便于与宿主设备核对。
多个逗号分隔的 GPU 选择项会在各卡创建完整模型副本，不会将一个模型拆分到多张卡。
参见[设备与容量说明](shared-service.zh-CN.md)。

## 识别 Key 与 Portal

复制按钮优先使用浏览器 Clipboard API；普通 HTTP 地址使用由点击触发的兼容复制方式。
如果浏览器策略阻止两种方式，则选中显示的文本，便于手动复制。复制操作不会将 Key 保存到浏览器存储。

在“接入与 Key”为 Portal 创建具名 Key 并立即复制。完整凭据只在创建时返回，在隐藏、离开接入
栏目或退出前保留于页面内存，不写浏览器存储。服务器仅保存 SHA-256 摘要。支持重命名、停用、
恢复启用及永久撤销。凭据持久化到 `service.json` 旁的 `service.auth.sqlite3`（自定义配置文件使用
对应的 `.auth.sqlite3` 同目录文件）；升级时同时保留。数据库还保存管理密码哈希；数据库尚无识别 Key
记录时自动导入旧 `.keys.json` 摘要记录，成功持久化后删除旧文件。

识别 Key 允许 `GET /v1/service`、`GET /v1/protocol`、HTTP 识别和识别 WS 握手，访问管理接口返回
403。停用/撤销立即拒绝新请求，已接纳的识别会话可完成。管理会话不能调用识别；Portal 使用可独立撤销的识别 Key。

在 Portal 选择 LocalASR 实时或文件接入，填写可达服务地址和这个 Key。Portal 自动发现活动模型，
模型选择与设置在 LocalASR 完成。

## 评估结果

每个副本加载后以固定 3 秒合成信号预热 1 次、计时推理 3 次。“评估结果”展示设备、加载耗时、推理中位耗时、
RTF（推理秒数 / 音频秒数）、其倒数速度倍率和测量时间。加载耗时单独统计，测速包含内部连接/协议开销。
测速时副本为 `evaluating`，对外服务仍为 `loading`；失败不会标记就绪。测量属于当前已加载副本，
重新加载/重启重新执行，不持久化成测速历史。合成音频只反映短时负载，不代表识别准确率或持续吞吐量。

同页展示 [FLEURS 模型效果对比](fleurs-200/README.zh-CN.md)。本地分组使用最新发布的 200 条录音实测结果，
并展示测试日期、硬件和样本清单 SHA-256。历史在线档案单独分组、保留各自测试日期；
更新本地结果不表示已重测在线档案。语料集指标与当前部署的合成测速分开。
本地 HTTP RTF 不含加载，在线 RTF 包含连接和等速上传，两者不能直接排名。
本地首字/收尾延迟是单条录音的等速 WebSocket 观测，不是语料集分位数。
缺失测量显示“—”，不显示为零。模型设置只匹配完全相同的模型 ID，Qwen 工具包与 Transformers 适配器不互用分数。

## 持久化与协议

期望部署与默认选择原子写入数据目录的 `service.json`，或 `--config` / `OPENLOCALASR_CONFIG`
指定的文件，服务须有写权限。写入失败不改正在运行的部署。启动时恢复所有配置，仅加载选中部署（shared 模式加载全部）；准备失败会显示
错误，不冒充 ready。运行期间避免外部同时编辑，一份配置由一个服务拥有。

`GET /v1/config` 返回不含解释器路径的期望配置；`GET /v1/runtimes` 返回环境元数据与当前安装任务。
旧接口 `POST /v1/runtimes` 接受 `{"engine":"qwen","device":"cpu","offline":false}`，随后轮询结果。
`POST /v1/runtimes/{name}/check` 复查受管环境；`GET /v1/protocol` 返回共用识别入口和限制。
部署接口详见 [API v1](API.zh-CN.md)。
网页使用 `POST /v1/models/{目录ID}/runtime`，仅传 `device` 与 `offline`；服务端根据模型目录
确定引擎，拒绝不支持的后端或自行覆盖引擎。

所有引擎共用 HTTP 文件与 DashScope 风格 WS 协议。Portal 在识别前查询部署能力，向支持的模型
透传无权重会话词条，不支持则报告省略。请求显式传 `hotwords: []` 可清空部署默认热词；省略参数
则继承部署默认值。每会话使用独立参数快照。

浏览器、重启、包和真实引擎验收见 [测试要求](testing.zh-CN.md)。构建成功、库导入、设备发现、
真实 CPU/CUDA 识别是不同结果。
