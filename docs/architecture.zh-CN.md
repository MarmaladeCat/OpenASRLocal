# OpenLocalASR 架构与设计

[English](architecture.md) | **简体中文**

服务专注于模型准备和推理；Portal 承担下游统一协议、账号、热词与配额。LocalASR 不依赖 Notes token，不打开用户桌面或麦克风。

## 源码分层

主服务内置完整模型与环境下载流程；独立下载器是同一队列、解析器、传输和界面的另一运行入口，
不是主服务的依赖。联网下载后的本机导入与离线上传导入共用校验后的包存储及隔离环境安装器。
下载、导入和安装均不自动启用模型。

`src/openlocalasr/entrypoints` 负责 CLI、下载与启动；`api` 暴露 HTTP/WS；`application` 管理部署和会话；`domain` 定义模型与结果结构；`engines` 连接 FunASR 等引擎；`runtimes` 封装原生运行时；`processing` 处理音频/文本；`storage` 管理模型目录；`foundation` 放置产品内部基础设施。

模型权重在独立可写目录，运行环境与权重均不应写入安装资源。模型注册与当前激活模型是两件事：下载成功不等于加载成功，服务存活不等于 ready。

## 模型与会话

具名部署绑定制品、引擎环境、精度与副本设备。默认可以保存多个具名部署，但只加载选中的一个；重启恢复这个选择。普通识别请求不会下载或切换模型。如需多个模型同时常驻，启动时显式使用 `--serving-mode shared`（或 `OPENLOCALASR_SERVING_MODE=shared`）。模型在准备阶段下载，不在识别握手中下载。网页修改先原子保存再应用，启动恢复期望状态。详见 [共享服务](shared-service.zh-CN.md)。

`domain/model_settings.py` 定义模型配套的引擎、后端及精度选项，管理接口公开这些选项，在持久化前
验证，并从模型 ID 推导安装引擎。自动环境绑定仅选择匹配的引擎/后端，网页没有任意引擎选择器。
`/admin` 和 `/settings` 共用双语侧边栏管理界面，主题偏好属于浏览器。

`application/service.py` 统一拥有部署与工作进程生命周期。HTTP 与 WS 复用同一识别租约和连接清理；上传或结果失败时先取消另一侧任务，再释放准入槽位。Python 与 LibTorch 共用支持取消回收的进程创建逻辑。

WS 一个连接对应一个任务：run-task → task-started → PCM → finish-task → 稳定结果 → task-finished。HTTP 音频识别复用同一引擎与模型约束。预览和定稿语义由适配层转换，Portal 再统一为客户端 v1 账本，两层协议名称不可混用。

## 运行时与隔离

发布包可选内置 Python 与 CPU/CUDA 引擎，也可向用户提供的 Python 安装离线 wheels。受管环境由本产品拥有，本地配置可指定外部解释器。Qwen 等适配器不依赖 whisper.cpp。详见 [网页管理](administration.zh-CN.md)。

业务接口使用 Bearer Key，健康与网页资源公开。Python 工作进程使用临时鉴权回环端点，通过 stdin 传私有配置。每副本一个槽位、准入有界、会话参数/缓存独立；断连等原生推理结束后才释放，排空保留已有会话。框架导入前固定 CUDA 可见设备。热词按能力实施解码增强或上下文提示，不支持的直接参数报错；Portal 查询公开能力并透传支持的词条。

`storage/access_keys.py` 拥有独立识别凭据，以 SQLite 事务保存随机令牌摘要及生命周期元数据。
`storage/security.py` 在同一私有凭据数据库保存网页初始化的加盐 scrypt 密码哈希；管理会话只存内存，
30 分钟过期，与识别分权。服务配置不包含凭据。管理会话管理识别凭据，识别 Key 只允许发现服务和识别；HTTP 处理或 WS 升级前鉴权。
撤销阻止新请求，不中断已接纳会话。Portal 只调用公开发现/识别接口，不读取本产品的 Key 存储。

`application/benchmark.py` 在每个副本加载后以固定合成音频预热 1 次、计时推理 3 次，完成前不接纳识别。
加载耗时与推理测量分开，仅存内存；随包历史 FLEURS 参考与本机测量分开展示。

## 验证边界

模拟引擎验证协议、资源回收和错误路径；真实模型验证定稿、准确率与 RTF；目标 OS/CPU 上的依赖安装和动态库加载单独验证。镜像构建或 wheel 下载成功不能替代推理测试。具体要求见 [测试约束](testing.zh-CN.md)，字段见 [API](API.zh-CN.md)。
