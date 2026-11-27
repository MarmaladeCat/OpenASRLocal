# OpenLocalASR 0.15.0 版本说明

[English](release.md) | **简体中文**

独立共享 ASR 服务 **0.15.0**，公开协议 v1，各产品版本独立。

## 能力

- Windows/Linux 独立下载器 WebUI：启动随机 key 链接、可配监听地址/端口、模型购物车、
  自动匹配并合并兼容环境、共享 wheel、多阶段进度、浏览器完成提示音及显式退出。
  LocalASR 支持 schema-v2 多环境导入并兼容 schema-v1，公开 HTTP/WS 仍为 v1。

- 本地模型目录刷新、可复制下载命令及独立可配置下载器；支持 PyPI/清华镜像、
  Hugging Face 地址和代理，将模型/依赖制成 ZIP。在设置导入时校验清单、目标平台和 SHA-256，
  相同内容复用、模型冲突拒绝覆盖。定制 wheel 环境按内容指纹隔离，离线安装后可按模型选择。
  详见[离线导入包](offline-packages.zh-CN.md)。

- 首次在网页初始化管理密码，30 分钟内存会话、退出及改密；配置不放凭据，私有 SQLite 数据库
  保存加盐密码哈希和识别 Key 摘要，自动迁移旧摘要文件。
- “部署并启用”实际加载各副本到所选硬件，预热 1 次、合成音频计时推理 3 次后才就绪。
  评估设置分别展示本机加载/RTF 测量和带日期的 FLEURS 语料集结果；本地模型对比包含测试硬件和语料标识，
  历史在线档案保留独立评测日期。

- Windows SCM 托管支持自动启动注册、Session 0、正常停止/重启、进程树回收和卸载保留数据。
  与 Linux 原生/Docker 共用同一应用和公开功能，见[服务托管](service-hosting.zh-CN.md)。

- 鉴权 `/v1/service` 描述当前模型、就绪状态及文件/实时能力；识别可省略模型选择。
  可选版本校验在推理前拒绝过期服务快照，旧具名部署客户端仍可使用既有 v1 接口。

- 无桌面后台服务，中英文 `/admin` 管理页；鉴权管理、部署/默认选择持久化、模型下载、
  运行环境安装/检查、设备与状态查询。
- `/admin` 与 `/settings` 共用侧边栏管理界面：服务状态、模型选择/设置、接入与 Key、外观。
  四种主题支持浅色/深色/跟随系统；环境及精度选项跟随模型，配套环境安装由所选模型决定。
- 为 Portal 创建具名识别 Key，完整凭据仅显示一次、只持久化摘要，支持重命名、停用/恢复与永久撤销；
  识别 Key 无权管理服务。
- CPU/CUDA 具名多模型部署、独立单会话工作进程、多副本、有界准入与排空，修改保存并在重启恢复。
- FunASR、faster-whisper/CTranslate2、CPU sherpa-onnx、Qwen-ASR Transformers 适配器。
  Qwen 使用独立引擎；whisper.cpp 仅为设计参考。
- 所有引擎共用 HTTP 文件与 DashScope 风格 WS 协议，定稿不可变，按能力处理语言/热词。
  Portal 查询部署能力并透传支持的无权重词条。
- 模型制品、控制进程和推理环境独立，支持自动准备、本地加载、鉴权回环工作进程与明确就绪状态。

## 发布包

原生 ZIP 可选择引擎组合、CPU/cu128，并通过 `--bundle-python` 内置 Python。
内置变体使用 `run.sh`/`run.cmd`，仅 wheels 变体需要 Python 3.12 与 install.py。
Linux 基于 Python 3.12.10 / Debian 12，glibc 2.36 为基线；Windows 需要匹配的 VC++ 运行库。
CUDA 需要兼容宿主驱动，GPU 容器还需设备接入。模型权重单独准备，详见 [网页管理](administration.zh-CN.md)。

基础交付覆盖 Windows amd64 与 Linux amd64/arm64：每个平台提供自带 Python 的轻量服务 ZIP
和独立下载器 ZIP；Linux 另提供 FunASR CPU Docker 部署包。模型权重与模型专用环境通过下载器
准备，轻量服务 ZIP 不内置推理引擎和权重。

发行目录 `release/0.15.0/` 平铺软件包、中英文原始文档、清单与 SHA256SUMS。
升级保留数据/配置，依赖改变时重建受管环境，不跨机器/系统复制 venv。

## 范围

未配置、权重已安装、库导入、设备发现都不等于推理就绪。CUDA 与多 GPU 需要目标硬件验收。
尚未实现 AMD/Intel GPU 适配、Qwen vLLM 原生流式、动态合批或单模型跨卡切分。
HTTP 文件限制仍为 60 秒。模型能力和验收规则见 [共享服务](shared-service.zh-CN.md) 与 [测试要求](testing.zh-CN.md)。
