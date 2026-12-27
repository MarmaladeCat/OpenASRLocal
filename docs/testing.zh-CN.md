# OpenLocalASR 测试约束

[English](testing.md) | **简体中文**

`ui/desktop-window` 要求 Windows WebView2，或 Linux Xvfb 下的系统 Python GI 与 WebKitGTK 4.1。检查实际渲染器的已认证任务列表请求，并确认命令行不含 Key；浏览器回退不算通过。`bundle --target` 单元夹具通过本机 HTTP 提供分平台 wheel 并检查三个目标的导出清单。

在无可见 GPU 的机器上检查服务两个新任务入口和独立下载向导：Qwen3-ASR 0.6B 只有
`qwen3_asr_06b`，默认 CUDA，可手动选 CPU，混选时仅支持 CPU 的模型使用 CPU 配方。
单独检查旧 Transformers ZIP 重复导入复用原文件，改标工具包 ID 时必须拒绝。
在隔离的全新服务上确认两个密码框均为空、页面不自动提交，两个窗口同时设密仅一个成功，重启须登录。
不要用自动设密的测试夹具部署用户服务。

`ui/resilient-ui` 使用专属 HTTP/浏览器/工作进程与已缓存的包夹具，检查字段就地目标校验、
脚本/API 初始化失败、非实时状态门控、草稿保留、不重复导入的手动恢复、在线首设凭证复用
（避免耗尽多窗口配额）、后端路径错误与导入、
每个数值表头及键盘 `aria-sort`、过期会话登录、活动任务期间关闭浏览器、显式退出/端口关闭
以及同 ID 重启恢复。`test_offline_bundles` 另覆盖路径鉴权、普通文件/链接/FIFO/可读权限准入、
并发修改、快照清理、损坏内容及重复导入。root 绕过权限位的分支单独标记；真实不可读性
还须用非特权进程验收。夹具不建立真实识别、Windows 原生文件系统或物理设备验收结论。

镜像与导航回归：`test_source_latency` 检查固定预置、直连/指定/环境代理、私网 DNS 拒绝、
HEAD-only HTTP fixture、不跟随重定向、超时、批次节流、三并发及取消。
`test_model_catalog` 覆盖迁移后的 WeNet 清单、归档缺失、未知大小/无 Content-Length、
哈希损坏和重试；清单回归覆盖原子发布后、检查点前的恢复及缓存篡改拒绝。
visual-workspace 调用 `check_navigation_network.cjs`，检查两宿主五秒刷新、关闭/Escape/
隐藏页取消、迟到响应、键盘回主页及提交前确认设置。这里探测响应是 fixture；
真实上游 HEAD/元数据/32 字节 Range 验证与完整模型下载、推理分别记录。

原生下载器包检查还要求：重启中断任务保持停止及专属暂存，显式同 ID 重试在禁网容器中
复用未改变的缓存夹具文件完成。校验 manifest-first tar.bz2 的成员、长度、哈希，使用包内
库导入，验证重复导入和旧 ZIP 复用，并确保损坏 tar 在发布模型前被拒绝。

连接门控还验证权限拒绝后迟到的成功检查不能解除锁定，已排定的轮询会取消。
tar 打包检查要求文件内字节进度、输入字节总和准确、manifest-first 往返完整性及中断清理；
进度不得暴露半成品最终归档。压缩进度不代表模型推理验收。

`ui/connection-races` 使用独立 HTTP 代理拆分或缓慢发送真实 JSON 响应体。
超时覆盖响应体消费而非仅响应头，手动重试须取消旧事务并发出新读取；
已被服务接受但响应迟滞的写请求不得自动重交。真实首设/退出/登录后释放明确标记的
旧会话 401/403/成功/坏 JSON 响应，不能影响新凭据、草稿和连接态；当前 401 仍需登录。
显式 visibility/online/内嵌可见性事件不得解除 403 权限锁定；这些是事件夹具，
不声称实际操作系统或浏览器切换标签页复现了该变化。

共享服务新增 CUDA 掩码映射、副本准入、有界等待、排队取消、排空、真实子进程回收、内部认证、会话热词隔离及制品校验测试。在选定的 Python 3.12 引擎环境执行 `tests/check_engines.py --model <目录ID>`，会下载公开模型/音频到 `test-results/engines`，验证 HTTP/WS 并保存文本和耗时。可先联网 `--prepare-only`，再在禁网容器验证离线资源闭包。非空输出只是烟雾测试，不是准确率评分；CUDA、多卡、热词召回/误插入和真实实时延迟需目标机器及语料单独验收。

本文件是本产品开发与发布的验收约束；测试清单见 [可执行场景](../tests/functional/manifest.json)。
必须能在只克隆本仓库的环境运行，不依赖父仓库或其他产品的源码/解释器。

## 本仓库内启动测试

`visual-workspace` 的 `check_navigation_network.cjs` 先检查两宿主真实认证来源探测，
再用明确标注的响应夹具验证展开一轮无轮询、保留/空白 RTT、四色延迟、单选键盘与焦点、
忙时响应、快速开合/网络变更/隐藏取消及迟到结果。HEAD 可达不代表完整模型下载或推理。
`ui/source-admission` 保留真实认证 HTTP 和全局准入，仅替换出站 HEAD 传输；
覆盖两端首开 HF、立即切换 PyPI/HF、快速同类重开、一次 Retry-After 自动恢复且不轮询、
待执行/在途取消、策略替换、键盘焦点及无效/自定义组拒绝。HEAD 日志验证最多三个并发。
`--legacy` 配合 `ADMISSION_SOURCE_ROOT` 仅用于旧问题反例标定，不作为产品验收通过。
`ui/source-contention` 沿用真实准入和仅 HEAD 传输夹具，对两端分别创建两个、三个可见窗口。
每个窗口无需后续操作都必须得到 RTT，遵守 Retry-After/全局批次间隔，成功后不再请求；
其 `--legacy` 模式标定旧单次重试实现的双窗口失败。
`ui/source-transaction` 使用实际界面函数及确定性单调时钟/API 夹具，覆盖多次 429 后恢复、
六次请求/30 秒预算、截止中止在途请求、无效响应头、取消、旧回调/迟到结果及新策略隔离；
明确推进时钟，不靠延长等待掩盖问题。
`downloader-browser` 的 `check_notification_sound.cjs` 离线渲染四种实际 WebAudio 模式，
检查时长/幅度、切换文案与状态、立即停止、仅关键状态通知、初始/重复轮询静音、
受控可见性事件抑制、真实 AudioContext 挂起与用户手势恢复；不代表物理扬声器验收。

`test_task_lifecycle` 验证真实子进程暂停/停止、串行所有权、同 ID 恢复、无网络导出重试、
自动本机导入及删除保留共享模型/导出。tar.bz2 往返包含模型/环境夹具并拒绝链接；
清单测试验证完整文件哈希复用与损坏文件重取。浏览器检查任务首页、三步向导、精简多选、
四个可点击阶段、独立导出目录、默认值和明暗持久化。
生命周期回归在导出已发布但结果未回传时中断、重启并同 ID 重试；Linux 分别验证
leader 存活/已退出时拒绝 TERM 的后代先清理、FIFO 后续任务才启动。
wheel 失败保留单个已核实文件。tar 专项包含两个不同环境共享 wheel，以及重复、越界、
额外/缺少成员、哈希损坏、稀疏头、截断和清单大小边界。键盘回归检查重绘/轮询保留卡片焦点；
新建兼容配置优先选中可见的 `cuda:0`，无可用显卡时选 CPU；直接多选 GPU 提交有序独立副本。
验证卡片各自保留草稿、重名不能覆盖其他配置、实际副本状态逐一展示。
管理页 Chromium 使用模拟 GPU 探测和拦截的保存请求，检查 CPU/索引/UUID 配置编辑、
原绑定保留、设备缺失/恢复及双语提示。同名 GPU 交换索引后检查键盘焦点和草稿，取消或追加勾选并核对提交的 UUID/索引顺序。
检查两个模型分区可互相跳转，展开“模型详情”不改变下载选择，状态刷新保留焦点和展开状态。同一回归也运行打包管理页资源，
不代表真实 GPU 推理验收。

独立下载器与专属服务浏览器流程还执行 `check_task_focus.cjs`：受控 HTTP 进度响应驱动真实
轮询计时器，并替换实际 DOM 节点。断言阶段焦点/激活、暂停/恢复、停止/重试、动作/任务消失、
列表/详情隐藏同名控件，以及进度变化时设置输入和父级控件仍保留焦点。必须观察到进度值变化；
响应未变而跳过重绘不算焦点回归。响应为夹具，不是真实模型传输；每个流程保存 `task-focus.json`。

`scripts/test.py run --python <本产品解释器>` 可选择独立准备的运行时，并记录真实版本/路径，
适用于不能执行容器版测试 venv 的旧主机；不会自动安装缺失依赖，也不代表原生包验收。

内置下载：`core/offline-bundles` 使用真实子进程及缓存夹具权重，验证管理鉴权、解析导出、
服务本机导入与相同内容复用。导入后保留导出包，内置 API 不提供停止服务的操作。
`ui/web-administration` 验证内嵌页面、双语导航、响应式布局、返回环境安装、
识别 Key 拒绝及跨域拒绝。夹具不代表真实模型下载或推理验收。

`ui/visual-workspace` 检查共用设置入口、来源默认值持久化、代理凭据仅驻内存、服务目标锁定，
并在修改默认值的同时由真实 worker 导入缓存模型夹具，验证任务来源快照保持不变。
明确标记的状态夹具覆盖失败传输、进行中的导入，要求导入展示不确定进度且有五个可选阶段。
隔离 Chromium 扩展调用 `chrome.tabs.setZoom`，在 80%、100%、125%、150%、200% 真正页面缩放下
核对缩放值及设备像素比，截图覆盖中英文明暗。360px 使用 viewport 模拟，明确不算浏览器缩放。
原始截图和机器可读测量存入 `test-results/visual-workspace-*/`。测试使用专属浏览器配置并清理
自己启动的服务，不操作用户浏览器。

完整下载要检查同引擎两模型有独立路径，独立导出后移除源环境仍可在目标安装，内置自动导入、
重启复用、模块损坏修复、取消重试及拒绝跨模型绑定。异平台不得执行目标 wheel。
夹具 wheel 仅验证安装。CUDA 验收须检查容器掩码后的实际 UUID、实模识别及未透传时的失败路径，
不以 CUDA wheel 版本代替显卡验收。

下载器：`core/downloader-workflow` 覆盖逐模型计划、v2/v3 共享 wheel 导入/复用、全部资源鉴权、
跨域拒绝、工作目录占用及子进程取消。`ui/downloader-browser` 在 Chromium 验证购物车/汇总、
双语选择保留、桌面/移动布局、完成时 Web Audio 振荡器、真实夹具导出/导入、刷新及显式退出。
声音检查验证浏览器调度，不代表物理扬声器验收。原生包需用内置 Python 验证 WebUI。
夹具模型/wheel 不代表真实推理。

`test_download_inventory` 验证准确字节总和、按适配器一致的评测值、原生平台拒绝、
确认清单的传输哈希、模型/依赖缓存失效及附加 wheel 解析。
下载器浏览器还验证 realtime/语言筛选、逐文件清单及准备结果失效。
真实依赖验收须联网准备当前产品 wheel，在禁网目标中运行
`tests/check_prepared_environment.py --wheelhouse <目录> --engine <配方> --output <新的test-results目录>`，
验证导入、全新环境安装及真实模块加载；实际权重加载/推理另行验证。

已核实模型下载还覆盖 HTTP 重定向保留产品 User-Agent，以及仅包含状态码和文件名的 HTTP 错误。
多环境导出必须在写入第一组环境的共享 wheel 缓存后继续保留明确的目标平台。

取消测试终止持有任务锁的真实子进程，检查退出后才删除未完成模型暂存并保留已完成导出。
重启测试覆盖中断任务及组件状态落盘、保留缓存和无归属的旧模型暂存目录，
以及 worker 仍持锁时跳过清理。任务完成前必须已有可读取的进度快照。

`test_dependency_inventory` 覆盖 HTTP 元数据、依赖回溯/extras/标记、有界 Range、
源码构建复用、内容变化拒绝和 Torch 来源/设备规则。设置测试覆盖草稿/保存分离、
跨重启持久化、目标锁与失败回滚；浏览器检查 GB 模型卡、专门 realtime 标识、
卡片清单及全宽逐项状态页。还须使用包内 pip 25.0.1 复核。

`tests/check_dependency_metadata.py --product-wheel <wheel> --engine <配方> --output
<test-results目录>` 测量在线元数据核实的冷/热缓存请求数及传输量。
使用 `--device cuda --torch-source https://download.pytorch.org/whl/cu124`（或 cu128）
检查对应来源；这些结果只证明解析，不代表安装或 GPU 推理。
加 `--target linux-amd64|linux-arm64|windows-amd64` 可指定依赖的目标平台。
跨目标 crcmod 回归覆盖 Windows 主机 / Linux 目标、旧原生缓存隔离、通用 wheel 复用、
源码哈希拒绝及三种目标的禁网依赖闭包检查。
通用 wheel 暂存还须覆盖接近 Windows 传统路径长度上限的缓存目录。
真实上游代码使用 `tests/check_crcmod_portable.py --source <crcmod-1.7.tar.gz>
--output <新的test-results目录>` 验证，PYTHONPATH 指向产品 `src`。
它校验固定源码，无索引安装通用 wheel，检查 CRC-64/XZ 并运行上游测试集。
禁网验收需在禁网目标执行，夹具测试不能替代。
`tests/check_native_environment.py --product-wheel <wheel> --native-wheel <wheel> --output
<test-results目录>` 验证真实原生模型导出/导入、no-index 安装、二进制探针及 HTTP/WS 识别，
默认使用完整版 WenetSpeech 的准确目录 ID。该脚本不禁用系统网络；
宣称禁网验收需在禁网目标重跑。非空识别/预览结果本身不能证明准确率。

在目标系统执行 `python tests/check_downloader_package.py --package <ZIP>`，
检查单平台启动器/运行时/原生组件、CLI 子命令、含空格的搬迁路径、包内资源鉴权、产品 wheel 发现、
清单分组及干净退出。Linux 按包架构使用固定摘要的精简 Ubuntu 18.04 / glibc 2.27 验收镜像，
与构建镜像独立；容器禁网并隐藏系统 Python、系统 CA 目录。
可用 `--linux-image` 补充较新系统基线，使用 `--host` 在当前 Linux 宿主直接重复检查。
使用 `--bind-host 0.0.0.0 --connect-host <本机局域网IP> --host`，验证包内启动器的
`--host`/`--port` 传参及通过非回环网卡的 HTTP 鉴权访问。
实际包内启动器必须提供可信根且不关闭 HTTPS 校验；另外需在精简宿主实测 HTTPS 准备和导出，
离线信任库检查不能替代联网下载验收。
Windows 使用真实 CMD 启动器及内置解释器。两者均不代表真实模型推理验收。
三个 ZIP 分别在各自目标检查；Linux 可用 `--arch` 断言预期架构。
覆盖一次提交自动核实/导出及核实结果保留、子任务共用代码定位、旧 PYTHONHOME/PYTHONPATH 隔离、
wheel 发现、不支持架构及缺失运行环境。
原生组件校验拒绝 PE/ELF 架构不匹配和无效 wheel RECORD。包级检查不等于模型准确率验收。
ARM64 QEMU 下运行 `tests/check_native.py` 时使用 `--startup-timeout 120`，默认值为 10 秒。
模拟环境的真实 HTTP/WS 烟雾测试可使用 `tests/check_engines.py --inference-timeout 600`，
显式放宽测试推理时限并写入报告；产品默认值不变，模拟耗时不能当作实体 ARM64 延迟。
报告需记录模拟环境的等待放宽，不能据此声称原生启动延迟。

`core` 的 `offline-bundles` 覆盖导入包清单/哈希错误、不安全路径/链接、平台不匹配、
重复导入、模型冲突、回滚、鉴权 HTTP 上传/刷新/命令，以及使用微型测试 wheel 的真实
venv/pip 安装。这些 wheel 只是夹具，不是真实引擎。浏览器覆盖上传/复用/错误、
离线安装、逐模型导入结果和双语定制环境选择。两个入口都核对成功导出的路径，
检查复制文件路径与目录、刷新、导出文件缺失和未完成重试。原生包还需在禁网环境验证下载器和导入。
真实镜像/代理下载、模型推理、CUDA、Windows 需各自目标验收，不能由夹具检查代替。

仅测试协议时可用 Python 3.10+。完整运行 `core`、`unit` 和 `ui` 请用 Python 3.12：即便使用测试权重，依赖导出、离线安装和管理界面导入用例也会检查 Python 版本。真实推理同样要求 Python 3.12。可用 `python scripts/test.py run --suite core --python <解释器路径>` 选择本仓库内已准备好的解释器，`unit` 和 `ui` 同理。

无桌面服务不依赖 Node；浏览器测试安装产品自己的 Playwright/Chromium。执行 `python scripts/test.py setup --suite ui` 和 `python scripts/test.py run --suite ui`，覆盖登录、侧边栏/键盘导航、双语草稿、模型配套设置、Qwen 部署持久化、Key 创建/重命名/停用/启用/撤销、主题持久化、错误、退出及桌面/移动布局。使用缺失的离线权重，不模拟识别成功。

```bash
python scripts/test.py list --suite core
python scripts/test.py setup --suite unit
python scripts/test.py run --suite unit --allow-skips
python scripts/test.py setup --suite core
python scripts/test.py run --suite core
```

`setup` 在本产品 `.cache/functional/` 建立协议测试环境；实际模型依赖与权重另在本产品环境中准备，不用协议替身代替。
实际应用运行仍使用自己的运行时。每次 run 在本产品 test-results/functional/ 下产生新的报告与日志。
`--case <ID>` 可以定位单项，不能用单项通过代表整个产品通过。

## 必须覆盖的行为

浏览器鉴权覆盖首次初始化挑战值及密码确认、加盐哈希持久化、来源拒绝、尝试速率限制、登录/退出、
过期、改密使旧会话失效及重启后重新登录。识别 Key 与管理会话不能互用；验证旧摘要记录迁移至 SQLite，
配置不存凭据。部署验证显式激活、实际工作进程加载、合成预热 1 次及计时推理 3 次、失败/取消不就绪，
加载与推理时间分开。发布的语料集指标必须与手写 FLEURS 报告及模型 ID 完全对应。
在 API 和浏览器中核对本地测试日期、中英文硬件说明、样本清单哈希；在线参考保留自己的日期，
不能显示为本次本地复测结果。缺失数值显示“—”；每项本地准确率必须有全部 200 个新预测样本 ID
及匹配的音频哈希。工具包与 Transformers 适配器分别识别、分别评分。

Windows SCM：隔离桌面执行 `python scripts/test.py setup --suite windows-native`，再执行
`python scripts/test.py run --suite windows-native` 并批准提权。测试将当前源码安装到产品独立环境，
检查 Session 0、自动启动注册、管理/鉴权/页面、重启持久化、清理和卸载保留数据。
MSI 载荷用 `python tests/check_windows_service.py --package <MSI>`，追加 `--model <模型ID>
--models-dir <目录> --audio <16k单声道PCM16-WAV>` 验证重启前后真实 CPU HTTP/WS。
`--runtime-install funasr|whisper|sherpa|qwen` 验证包内 wheels 离线安装受管环境。
见[服务托管](service-hosting.zh-CN.md)。自动启动配置不代表系统重启验收。
先执行 `setup --suite ui`，再给 Windows 包检查追加 `--ui`，可对 SCM 监听运行同一双语浏览器流程。
真实模型模式还强制结束本轮服务进程、确认子进程回收、重新启动并识别；所有运行检查端口占用时启动失败。

实机 Windows CUDA 验证先准备本产品独立的 Python 3.12 引擎环境，安装固定版本的 Torch/Torchaudio
及兼容当前驱动的 CUDA wheel。在真实模型 SCM 命令上追加
`--device cuda:0 --engine-python <python.exe绝对路径> --expect <已知短语>`。
服务在 Session 0 使用该解释器，报告保存副本设备，以及重启前、重启后、强制结束进程后恢复的
HTTP/WS 识别结果。相同音频追加 `--device cpu` 可进行 CPU 对照；短语验证不代表语料准确率。
Windows 单元测试使用真实 venv 重定向器；符号链接解压检查仍需提权或开发者模式，缺少权限时记录为不完整。

当前服务协议需覆盖鉴权 `/v1/service`、未配置/加载/错误快照、默认切换与同名替换版本、
省略 model 的 HTTP/WS 请求，以及旧版本在推理前被拒绝（含排队准入）。保留显式模型的旧协议覆盖。

识别 Key 测试覆盖管理权限拒绝、HTTP/WS 准入、停用/恢复/撤销、已接纳会话完成、无原文/摘要泄露、
原子写入失败和重启持久化。模型设置检查在副作用前拒绝环境、设备及精度不匹配，验证模型决定安装
引擎及引擎/后端自动绑定。

| 层次               | 必测内容                                                                                             |
| ------------------ | ---------------------------------------------------------------------------------------------------- |
| unit / core        | 模型目录/下载清单校验、安全解包、加载切换的会话锁、认证、HTTP/WS、标点与错误清理                     |
| UI                 | 真实浏览器登录、语言切换、部署持久化增删改、错误、响应式布局与退出 |
| 原生 / 安装 / 服务 | CPU 容器依赖/健康/认证；下载真实模型，以公开固定音频验证非空且正确的定稿；模型未就绪不能算识别通过   |
| 性能               | 模型加载时间、固定音频 RTF、首个结果/总耗时、识别准确率、峰值 RSS；固定 CPU 线程、模型哈希和标点模式 |

包级检查入口示例（须先构建匹配平台的候选包）：

Linux Qwen DEB 可执行 `python tests/check_native.py --package <DEB>`，验证移动路径后的只读启动、
包内网页、鉴权与配置重启恢复。容器禁网并隐藏 `/usr/local`，不能借用镜像系统 Python。
通过 `tests/check_engines.py` 准备 Qwen 权重/公开音频后，追加 `--model qwen3_asr_06b --runtime-install`
检查离线受管环境安装和真实 CPU HTTP/WS 识别。结果在 `test-results/native-*`，不代表准确率、
CUDA、Windows 或真实实时延迟验收。
同一命令也支持仅控制服务的 DEB，检查管理资源、Key 生命周期及重启；不代表引擎安装或识别验收。

安装生命周期独立验证：`python tests/check_deb.py --package <DEB>` 在禁网临时容器检查 dpkg 安装、
systemd 单元启用、服务账户 HTTP、同版本升级、配置/数据保留、卸载/重装及 purge。
该容器不以 systemd 作为 PID 1；systemd 启停/系统重启需独立测试主机验收。
隔离 Windows VM 执行 `python tests/check_windows_msi.py --package <MSI> --results <test-results路径>`，
检查真实 MSI 安装、SCM 自动启动、HTTP 初始化、修复、改用新程序目录的同版本 MajorUpgrade、卸载与重装，
以及配置、认证和模型保留。需要时提权，拒绝已有同名服务并使用测试专属状态，不下载模型。

```bash
python tests/check_container.py --image openlocalasr:test
```

## 结果规则

下载器回归用本地 HTTP 夹具验证目标标签/条件标记、锁定清单禁网完整性、嵌套依赖元数据、
直连/代理环境隔离及有界传输。验证同一任务先核实后传输、仅发出一次最终完成，
核实失败后不传输或打包。两种入口的浏览器流程覆盖显式保存目标、适配器选择、自动继续、
核实结果保留、模型/环境 SVG 图标、任务筛选、双语移动详情及独立任务目录。原生/包级检查复用已有模型和 wheels；
这些夹具不代表跨平台模型推理验收。

- 测试失败返回非零；环境、依赖或真实设备不足记录为阻塞，不能改为 passed。
- unittest 的 skipped 计入报告，状态为 incomplete；默认返回非零。日常 `--allow-skips` 可允许退出成功，但报告仍不完整，不能作为平台发布验收。
- 仅测试模拟上游/合成音频时，只能声明业务/协议通过，不能声明真实识别、真实麦克风或实机输入通过。
- 发布目标按 OS、CPU、桌面/输入框架、安装形态分别验收。未测的平台不能复制其他平台的通过状态。
- 构建后源码、依赖锁或资源变化应重新确认候选包与源码的一致性。不能用历史报告替代当前候选。
- 测试使用临时 HOME、端口、配置、数据库和虚构 Key，不访问正式用户数据，不重启用户桌面/输入法。

## 性能回归约束

同一机器/系统/解释器/依赖、固定输入和固定资源哈希；固定 CPU 线程与服务配置。
先预热，再交错运行基线与候选各至少 5 次，记录全部原始样本以及中位数、p95、错误率和峰值内存。
功能与准确率必须同时满足。核心指标中位数劣化超过 10% 或 p95 超过 15% 时，阻止“性能无退化”结论并调查；噪声或样本不足标为未确认。
`core` 的整套执行耗时只是回归耗时，不能代替用户操作延迟或真实 ASR RTF。
基线、测量报告和性能采样放 test-results/，不在源码中保存旧产品发布状态。

## 测试环境归属

Dockerfile、Compose 模板、测试脚本与依赖锁属于可复现源码，可以提交。
容器导出、镜像层、VM 磁盘、ISO、快照、配置秘密、录音和运行报告均放 `.cache/` 或 test-results/，不得纳入 Git。
仅回收本次测试创建的进程、容器和卷；共享 VM 必须隔离实例与正式数据。

## 使用手册配图来源

`docs/images/linux-health.png`：Linux amd64 独立源码服务与 Chrome；`windows-health.png`：Windows 11 amd64 CPU ZIP 在隔离 Python 3.12 环境运行并用 Edge 查看。产品均为 1.0。使用新端口和空模型目录，显式关闭启动模型，再访问真实 `/health`；浏览器缩放 200% 以便阅读。截图来源版本不代表当前软件包已通过验收。

两图均有意显示 unconfigured，说明 API 存活与模型就绪是两件事；没有模拟 ready，也没有加载真实权重。Windows 测试 Python 使用应用本地 VC++ DLL，不能把截图当作系统级运行库安装或真实推理验收。原始日志与脚本留 test-results/，公开图无私人路径和 Key。

用 `tests/functional/check_device_matrix.py --help` 检查真实 HTTP/WS 与副本分配。在预留卡上测试 `cpu`、`single`、指定 GPU、`all` 和重排列表。`--realtime` 按录音速度测首字与定稿延迟。用 `tests/functional/score_fleurs.py` 为同一批 200 条录音及低音量子集的新预测评分，计入空文本与失败。验证 `/settings` 仅在空闲时切换，`/admin` 重启后恢复配置。
