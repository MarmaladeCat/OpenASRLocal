# 下载来源与延迟

[English](download-sources.md) | **简体中文**

两个下载界面共用预置来源和任务独立网络设置。新安装默认**直连**，不继承进程代理变量；
用户明确设置的指定代理在本次运行保留，环境代理选项可持久保存。
代理地址与凭据只在内存中保存，重启后需要重新选择并填写指定代理。
已有任务及重试保留原来源快照。创建任务前须确认基本设置、来源、连接方式与输出目录；
LocalASR 选择模型后也进入同一个可编辑向导。

## 预置来源及维护者说明

PyPI 提供七项预置，另有自定义：

- 官方：`https://pypi.org/simple` — [PyPI 索引 API](https://docs.pypi.org/api/index-api/)。
- 清华大学：`https://pypi.tuna.tsinghua.edu.cn/simple` —
  [TUNA 使用说明](https://mirrors.tuna.tsinghua.edu.cn/help/pypi/)。
- 上海交通大学：`https://mirrors.sjtug.sjtu.edu.cn/pypi/web/simple` —
  [SJTUG 使用说明](https://mirrors.sjtug.sjtu.edu.cn/docs/pypi-packages/)。
- 山东大学：`https://mirrors.sdu.edu.cn/pypi/simple` —
  [山大使用说明](https://mirrors.sdu.edu.cn/help/pypi)。
- 中国科学技术大学：`https://mirrors.ustc.edu.cn/pypi/simple` —
  [科大使用说明](https://mirrors.ustc.edu.cn/help/pypi.html)。未缓存文件可能重定向到清华源。
- 北京外国语大学：`https://mirrors.bfsu.edu.cn/pypi/web/simple` —
  [北外使用说明](https://mirrors.bfsu.edu.cn/help/pypi/)。
- 阿里云：`https://mirrors.aliyun.com/pypi/simple` —
  [阿里云使用说明](https://developer.aliyun.com/mirror/pypi/)。

Hugging Face 提供官方 `https://huggingface.co`、两个独立社区入口及自定义：

- `https://hf-mirror.com` — [运营方 HF_ENDPOINT 使用说明](https://hf-mirror.com)。
- `https://hf-mirror.net` — [运营方 HF_ENDPOINT 使用说明](https://hf-mirror.net/en/docs/quick-start)。

这些是第三方网关，不是 Hugging Face 官方运营服务，也不保证覆盖全部仓库。
元数据及文件的可用性可能随仓库、revision 而不同。下载器使用公开仓库元数据和 HTTP 文件传输，
不发送 Hugging Face 登录 token。运营方关于速度、token 处理及通用兼容性的说法不是产品保证。
旧版高校有限模型归档不作为通用 HF 入口：
[清华移除通知](https://mirrors.tuna.tsinghua.edu.cn/news/remove-hugging-face)
说明了旧 S3 镜像的限制。WeNet 等 ModelScope 来源模型不使用 HF 设置。

## RTT 的含义

展开来源选择列表时，测量**后端访问 RTT，单位毫秒**，不是 IP TTL。
服务器向固定的 PyPI `pip` 索引或固定 HF 模型元数据入口发送 HEAD；
时间包括 DNS、连接/TLS 和响应头，不下载模型内容。
成功 HTTP 响应（包括未继续跟随的重定向）只表示入口可达，不代表模型下载速度或整个仓库可用。
超时和失败 HTTP 响应不显示数值 RTT。

探测使用当前任务草稿的直连/指定代理/启动环境代理策略，遵循环境 NO_PROXY。
请求由服务器发出，容器路由可能与浏览器不同。每次展开立即请求一轮，保持展开时不轮询。
重新展开刷新；等待响应期间保留上次结果，首次未测得 RTT 时留空。
成功结果始终显示真实毫秒数：≤100 为绿色、≤300 为黄色、≤800 为橙色、>800 为红色；
失败显示红色“不可达”。单选列表支持 Tab、方向键与空格；RTT 更新不移动焦点或更改选择。
Escape 收起列表并将焦点返回标题。收起、切换页面、隐藏页面或更改网络设置会取消旧请求并丢弃迟到响应；
更改网络设置时清除上一策略的观测值。
后端每五秒最多接受一批，同时最多三个请求，每个请求总超时三秒。
忙时返回 HTTP 429 和 `Retry-After`。每次展开拥有一个**最多 30 秒、最多六次准入请求**
的测量事务（含首次请求），429 按该间隔加 50–200ms 正向随机偏移，在剩余预算内自动恢复。
普通多个浏览器窗口的有限竞争、连续切换 PyPI/HF 或快速重新展开，无需再次点击即可完成测量。
成功立即结束事务，不再安排测量。
保留原有观测（没有则留空），不显示测量中/等待文案；收起、隐藏或更改网络策略
同时取消请求和待执行尝试。选择预置不会改变固定探测目标或连接策略，因此保留待完成测量。
收起、隐藏、离开页面或更改网络策略取消所有定时器和在途请求；
单调时钟的绝对截止时间也会中止尚未完成的请求。
没有周期刷新或无限重试。预算耗尽或最终 API/传输失败会简短报错，不会静默永久留空；
批次准入失败不冒充目的站点不可达。

只允许探测固定预置站点。自定义来源仍可用于下载，但不测延迟。
探测不跟随重定向、拒绝目的域名解析到私网地址，不返回传输异常原文或代理凭据。
用户明确选择的代理本身可以位于本机，语义与已有任务代理功能一致。

左下角的**后端 RTT**是另一项指标：测量浏览器到服务器的认证任务列表请求，
并非镜像访问延迟。

## WeNet 归档完整性

WeNet 从 ModelScope 数据集
[`wenet/wenet_pretrained_models`](https://modelscope.cn/datasets/wenet/wenet_pretrained_models)
解析归档。Git LFS 仓库清单替代已为空的旧 OSS 目录。
下载固定清单 revision，先校验 SHA-256，再安全解包与原子发布。
HTTP 响应没有 Content-Length 时仍使用清单大小和哈希。
清单有哈希/revision 而无精确大小时，显示未知总量、限制传输上限，仍须完整 SHA-256 匹配。
归档缺失、清单无效、缺少完整性信息、大小或校验和不符均保留为真实错误；重试沿用任务编号。
发布时记录核实清单与解包文件哈希，即使进程在下一检查点前停止，也能校验并复用完整缓存。
