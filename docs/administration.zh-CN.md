# 无桌面管理与运行环境包

[English](administration.md) | **简体中文**

OpenLocalASR 是后台/服务器进程，同一 HTTP 端口提供 `/admin` 管理页面。服务器不需要桌面或
Node.js，关闭浏览器不影响识别。无人值守部署见 [Windows SCM、systemd 与 Docker](service-hosting.zh-CN.md)。

## 启动与连接

设置私有 `OPENLOCALASR_API_KEY` 和可写的 `OPENLOCALASR_DATA` 后启动。默认监听
`127.0.0.1:10095`，浏览器访问 `/admin` 并输入 Key。页面仅在内存保存密钥，不写浏览器存储。
管理和识别请求均需 Bearer 鉴权；HTML、静态资源和 `/health` 公开。远程管理使用同时转发 HTTP/WS
的 HTTPS 反向代理或 SSH 隧道。服务不会打开服务器桌面窗口。

空安装以 unconfigured 状态启动，不自动下载默认模型。先准备引擎、选择模型制品，再创建部署。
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
# 仅 wheels，使用用户提供的 Python 3.12。
python scripts/build.py --deployment local --arch amd64 --engine whisper
```

引擎可选 `none`、`funasr`、`whisper`、`sherpa`、`qwen` 或逗号分隔的组合。固定 sherpa 包仅支持 CPU，
不能放入 CUDA 变体。Linux 在 Python 3.12.10 / Debian 12 容器构建，内置 Python 要求 glibc 2.36
或更新版本。解释器和非 glibc 依赖库来自隔离构建环境；glibc 与 GPU 驱动由宿主提供。
Windows 在隔离的 Python 3.12.10 环境构建，宿主仍需匹配的 Microsoft Visual C++ 运行库。
各系统/架构分别发布。权重独立于可执行环境包，可下载或导入完整本地副本。

内置 Python 的 Linux ZIP 解压后使用 `sh run.sh`，Windows 使用 `run.cmd`；不需要系统 Python
或执行 `install.py`。启动前把数据目录设为可写位置。仅 wheels 的包先执行
`python3.12 install.py`（Windows 为 `py -3.12 install.py`），再用同样的启动器。
清单记录引擎、CPU/CUDA 和是否内置 Python。升级时保留外部数据与配置，重新解压发布包。

NVIDIA 需要兼容的宿主驱动。使用预编译包通常不需要完整 CUDA 开发 Toolkit。
PyTorch/torchaudio CUDA 变体使用 2.9.1/cu128。容器还需要 NVIDIA Container Toolkit 等宿主设备接入，
镜像提供用户态库。无 GPU 机器安装 CUDA 包只能算环境准备，不能算 CUDA 验收。

## 浏览器操作

- **推理环境**：选择引擎/后端后安装。在线安装下载依赖；勾选离线后 pip 仅使用发布包 wheels。
  离线包必须包含所选引擎的完整依赖。安装版需设置 `OPENLOCALASR_WHEELHOUSE` 指向发布包 wheels，
  ZIP 启动器自动设置；源码可使用自身项目元数据。安装环境要求服务使用 Python 3.12。
- **检查环境**：检查库导入和设备可用性，不执行模型推理。没有 GPU 时，CUDA 环境可安装并显示
  `device_available: false`，以后在 GPU 主机复查。受管环境位于 `runtimes/<引擎>-<后端>/`，页面展示
  安装步骤及有长度上限的 pip 输出。失败任务创建的环境会清理。手工替换/删除环境前停止服务，
  不在机器间直接搬运 venv。
- **模型目录**：下载并查看进度，或将完整制品放到 `models/<目录ID>`。缺失/不完整会报告，
  下载完成不等于部署已就绪。
- **部署**：设置对外名称、制品、环境、副本设备、精度、线程、有界队列、加载超时、默认语言/热词、
  离线/下载策略。每副本同时处理一个推理会话。保存首个部署会启动它，其他部署保存为待用配置；更新/删除先排空现有会话。
  失败部署可通过编辑后保存重试。
- **自管环境**：在本地配置中以 `python` 指定解释器绝对路径，代替 `runtime`。HTTP 不接受执行路径，
  网页编辑会保留本地指定路径，直到选用受管环境。两者都留空则使用服务解释器，包括发布包已带引擎。

## 持久化与协议

期望部署与默认选择原子写入数据目录的 `service.json`，或 `--config` / `OPENLOCALASR_CONFIG`
指定的文件，服务须有写权限。写入失败不改正在运行的部署。启动时恢复所有配置，仅加载选中部署（shared 模式加载全部）；准备失败会显示
错误，不冒充 ready。运行期间避免外部同时编辑，一份配置由一个服务拥有。

`GET /v1/config` 返回不含解释器路径的期望配置；`GET /v1/runtimes` 返回环境元数据与当前安装任务。
`POST /v1/runtimes` 接受 `{"engine":"qwen","device":"cpu","offline":false}`，随后轮询结果。
`POST /v1/runtimes/{name}/check` 复查受管环境；`GET /v1/protocol` 返回共用识别入口和限制。
部署接口详见 [API v1](API.zh-CN.md)。

所有引擎共用 HTTP 文件与 DashScope 风格 WS 协议。Portal 在识别前查询部署能力，向支持的模型
透传无权重会话词条，不支持则报告省略。请求显式传 `hotwords: []` 可清空部署默认热词；省略参数
则继承部署默认值。每会话使用独立参数快照。

浏览器、重启、包和真实引擎验收见 [测试要求](testing.zh-CN.md)。构建成功、库导入、设备发现、
真实 CPU/CUDA 识别是不同结果。
