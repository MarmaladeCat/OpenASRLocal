# OpenLocalASR 开发与发布

[English](development.md) | **简体中文**

模型推理推荐并按发布环境固定 **Python 3.12**。协议单元测试可在 Python 3.10+ 执行，但不代表该解释器能安装全部实际模型依赖。服务不需要 Node。

## 源码环境

Windows 可用 `pip install -e ".[desktop]"` 安装 WebView2 绑定。Linux 窗口使用 `/usr/bin/python3`、GI 与 WebKitGTK 4.1。在用户会话中另行执行 `python -m openlocalasr --settings-local` 或 `--settings-remote`，不要从 SCM/systemd 服务进程启动桌面。临时监听器将自己的令牌映射到回环管理会话，流式转发离线包上传。`--open-admin` 保留为直接访问入口。`python scripts/downloader.py web --desktop` 使用相同的子进程协议，通过标准输入传递含 Key 的地址。另见[跨平台准备](offline-packages.zh-CN.md)。

通过 SSH（`git@github.com:MarmaladeCat/OpenASRLocal.git`）或 HTTPS（`https://github.com/MarmaladeCat/OpenASRLocal.git`）克隆 [OpenASRLocal](https://github.com/MarmaladeCat/OpenASRLocal)，在仓库根目录执行下文命令。产品名仍为 `OpenLocalASR`，包名仍为 `openlocalasr`。

任务优先界面经三步向导提交独立目标/网络/导出快照；`export_directory` 与工作目录分开。
`DownloadQueue.control` 负责暂停/恢复、停止/重试与专属缓存删除。串行槽位保持到进程树
回收及原子导入结束；重启中断任务标记停止。代理凭据只在内存，重启重试可能需要重新输入。

文件清单传输只复用长度和哈希均正确的完整文件，单个未完成文件重新获取。
模型和 wheel 不因导出失败丢失，后续阶段前持久保存本地模型清单。
`write_bundle` 为任务生成 manifest-first tar.bz2；保留 CLI ZIP 及三种清单版本。
流式 tar 导入共用清单校验和事务发布，拒绝链接、稀疏文件、多余成员及越界路径。
删除任务不得删除共享模型或用户导出产物。

服务卡片与下载器共用模型元数据，多选可下载模型提交单个自动导入任务。
部署表单按模型和配置名称区分，刷新时实际副本与未保存设备分别处理。后端用下载/导入共用的
归档定位逻辑提供 `export_path`，兼容重启恢复的 ZIP 任务。
导入期间公开已核实的模型 ID，部署界面仅选择本地模型和实际探测设备。
认证、权限边界、环境安装和外观仍由原模块负责。

内置下载在注册路由时固定服务宿主的标准目标，设置、规划、任务/预核实提交均拒绝异平台目标。
两种宿主共用网络偏好及任务独立快照。管理端模型页通过同源 frame 桥进入共用任务详情/设置；
消息同时核对 origin 与 frame 身份。内嵌高度随内容变化，由外层文档负责垂直滚动。
自动导入是独立第五阶段，仅真实 `import_result` 标志本机发布完成。
任务控件携带稳定的任务/阶段/动作身份。重绘仅在原先持有焦点的可见列表或详情上下文内恢复，
排除隐藏同名控件和父级编辑区域。暂停/恢复、停止/重试跟随对应替代动作；控件消失后回到
所选阶段（列表中回到该任务入口），任务被删除后回到返回/新建任务按钮。

导出发布前 fsync 持久回执；同 ID 重试核对目标、长度和 SHA-256 后恢复已发布包。
临时包位于导出目标文件系统，通过硬链接或原子不覆盖重命名发布，避免暴露半成品；
两种原语均不支持的文件系统明确失败，不覆盖用户文件。
Linux 串行槽包含整个 session/进程组，leader 已退出也要清理拒绝 TERM 的后代，
确认没有存活成员才释放。每个完整 wheel 校验后立即发布到内容寻址缓存，不受后续
文件或依赖闭包失败影响；导入失败保留脱敏后的可操作原因。

tar.bz2 压缩在读取前报告当前文件，按最多每秒两次报告字节增量，文件结束时补齐余量。
打包阶段 `received` 表示未压缩输入字节，不是归档大小或已发布结果。压缩时状态为
`building`；校验、回执持久化和原子发布完成前不会就绪。

`api/downloader.py:register_download_routes` 将同一下载流程挂载到两种宿主。
服务模型卡先打开共享可编辑设置向导，最后确认才提交自动导入任务。
`application/download_sources.py` 维护预置来源，`source_latency.py` 按任务代理策略执行
固定目的地址的可取消 HEAD 探测并检查公共 DNS。选择器关闭、隐藏或切换页面时取消请求，
通过代次编号丢弃迟到结果。WeNet 使用迁移后的 ModelScope Git LFS 清单，解包前校验归档
SHA-256；未知长度保留 null。发布文件回执支持检查点前中断后的校验恢复。
界面只提交一个下载任务。`download_worker.run_job` 核实完整清单、发布 `verified_plan`，
然后自动传输和打包，不依赖浏览器回调。核实记录和传输组件分别保留，元数据就绪不代表文件已下载。
共享任务界面显示各任务阶段、资源类型 SVG 图标及可筛选的任务状态。
服务端 `/admin/downloads/api` 使用管理 Bearer 会话；内嵌页面通过同源父页面发请求，不存储凭据。
独立入口保留临时 key 会话和退出操作。本机导入仅接受队列已完成的导出包，
经 `OfflineImports.start_local` 导入并保留原包。两种宿主退出时均清理自己的下载队列。

离线传输由 `storage/offline_bundle.py`（协议、哈希、暂存/冲突）、
`application/offline_imports.py`（有界上传/后台任务）、`application/environments.py`
（离线安装）和 `entrypoints/offline_cli.py`（联网准备）负责。
`application/runtime_prefix.py` 按 uv、离线 conda、venv 顺序选择 CPython 3.12 环境。
旧版 conda 可能忽略 `CONDA_REGISTER_ENVS=false`。在运行环境根目录下为 conda 分配
临时私有主目录和登记目录，仅使用其中的 `.conda-pkgs/` 离线缓存。无法隔离或私有缓存
缺少 Python 3.12 时回退到 venv。
在最终路径创建，用控制端 pip `--python` 安装锁定 wheel，检查后原子发布 `runtime.json`。
按模型、后端分别维护绑定，复用或部署前检查解释器、路径及安装内容。
探测和工作进程使用 `-I -B`；引导只加载服务的产品代码，不能借用另一模型的环境。
与模型启用及 worker 协议分开；不执行包内安装脚本、不复制 venv、不全局安装依赖。
网络配置属于下载器进程，不写入清单或持久凭据。设计及使用见
[离线导入包](offline-packages.zh-CN.md)。互操作变化需明确修改文件格式版本，该版本与产品版本独立。

```bash
OPENLOCALASR_PYTHON=python3.12 bash scripts/setup.sh
bash scripts/download-model.sh funasr_sensevoice_small
bash scripts/run.sh --model funasr_sensevoice_small
```

用 `OPENLOCALASR_MODELS_DIR` 指定本产品模型目录，启动后在 `/admin` 初始化管理密码，配置不放 Key。Windows 使用 Python 3.12 创建自己的 venv，按 pyproject.toml 安装项目和选定引擎依赖；普通用户优先使用 [离线依赖包](user-guide.zh-CN.md)。真实权重、Key 和录音均不写入 Git。

## 实现和验证

独立下载器构建使用 `python scripts/build.py --deployment downloader-linux --arch amd64`
（固定 Linux 容器），或 `--deployment downloader-windows --arch amd64`（隔离 Windows
Python 3.12.10）。两者强制内置 Python 和控制层 wheel，推理依赖之后在购物车中选择，
仍属于 OpenLocalASR 1.1.0 制品。

每次构建直接发布 `OpenLocalASR-Downloader-only_<版本>_<系统>_<架构>.zip`。
`packaging/downloader/` 提供独立 Windows/Linux 启动脚本、双语 `README.txt` 和共用 `app/launch.py`。
每包仅在 `app/python/` 包含自身平台的 Python/依赖，许可证在 `app/licenses/`，
产品和原生组件 wheel 在 `app/wheels/`。核心应用和页面共用源码，不再跨系统或架构合包。
引导程序将 WebUI 数据默认放在启动器旁的 `LocalASREnv-0.15.0/`，
同时保留 `model`、`bundle` 和 `web` 选项；显式保存设置可选择其他绝对目标目录。
轻量服务在 Linux 使用 `.deb`，Windows 使用 `.msi`，均自带 Python。
`scripts/build_installers.py` 打包，`packaging/linux/` 拥有 systemd/dpkg 生命周期，
`packaging/windows/` 初始化持久托管状态；MSI 使用 WiX 3.14.1（`--wix-bin`）。

`api/downloader.py` 负责带 key 的独立服务及可取消子进程队列，
`application/download_plan.py` 按目录推导配方，`entrypoints/download_worker.py` 准备模型、
共享 wheel 和按模型绑定的 schema-v3 集合。`api/downloader_web/` 静态资源随 wheel 发布。
导入器兼容 v1/v2/v3 文件格式，HTTP/WS 仍为 v1；两个启动器和打包资源均需原生验证。

`domain/benchmark_results.py` 与设置页共享准确模型 ID 的评测数据，
`model_presentation.py` 维护语言和分类。使用
`python scripts/update-download-inventory.py --output src/openlocalasr/domain/model_files.json`
刷新上游固定文件元数据，接受前审核修订、必要文件及字节总和。
`/api/preparations` 通过元数据解析返回锁定清单，`/api/jobs` 接收其 `prepared_id`，
按确认清单下载准确文件并执行禁网依赖完整性检查；
来源/选择指纹及缓存哈希保护复用。`entrypoints/environment_wheels.py` 将专用前端和原生组件
制成数据 wheel，不携带归档安装脚本。最小构建上下文和产品 wheel 均须包含三个固定原生 shell 脚本。

`ModelDownloads._open` 为全部模型目录/文件请求提供产品 User-Agent，
包括注入的代理 opener，并在重定向后保留。模型管理直接下载与下载任务共用
`foundation/download_errors.py`，错误消息不得暴露签名 URL 或代理凭据。
只检查镜像首页可达不能证明模型文件可下载。
`foundation/model_http.py` 在打开元数据/文件请求时处理 HTTP 429/503：最多重试五次，
支持 `Retry-After` 秒数及日期，累计等待上限五分钟，默认退避为 5/10/20/40/60 秒。
不得为了满足预算而缩短有效的服务端等待时间。其他 HTTP 错误及内容/校验失败不自动重试。
终止工作进程会中断等待；请求恢复后回到先前状态，不重启整个模型下载。

`application/downloader_settings.py` 规范化已保存设置及目标目录内的缓存路径。
`entrypoints/dependency_inventory.py` 使用随包 pip 的 packaging/resolvelib、PEP 658 元数据、
有界 ZIP Range、最多四个并发索引请求及短期索引/解析缓存。
二进制完整回退上限为 16 MiB，仅源码归档上限为 64 MiB；源码构建产物经哈希核验后复用。
`entrypoints/source_wheels.py` 为跨目标准备打包固定哈希的 crcmod 1.7 上游 Python 回退实现，
保留原始元数据和许可证，并使用独立的通用构建缓存。
回溯结束后以最终依赖清单替换候选进度。
仅 wheel 顶层 `.dist-info/METADATA` 描述该发行包，忽略包内附带的依赖元数据（如 setuptools）。
`application/download_target.py` 定义显式目标标签/条件标记及连接方式的环境处理。
禁网完整性检查使用相同的目标感知解析器，只读取本地 wheels。
每个任务独占 `tasks/<id>/`，共享缓存复用前校验；模型族分组保留准确适配器 ID 及评测。

通过 `scripts/build_wenet_native.py` 单独构建 WeNet 载荷：Windows 使用
`--platform windows --prepare-tools`，隔离准备 MSVC 14.44、SDK 10.0.22621 和 CMake 3.28.4；
Linux 使用 `--platform linux --arch amd64|arm64 --product-wheel <匹配产品wheel>`，
在固定 Python 3.12.10 / Debian 12 容器中使用 CMake 3.28.6。
ARM64 从固定哈希的官方 Torch 2.2.0 ARM64 wheel 提取 C++ 头文件和库。
Linux 构建将归档、解压源码和编译中间产物保留在 `.cache/build/wenet-linux-<arch>/work/`，
重试时复用；`--inputs <目录>` 可复用已有的 `wenet.tar.gz`、`boost.tar.gz`、
匹配架构的 CMake 归档与 `dependencies/`，构建配方仍会核验归档哈希。
跨架构容器需要已注册的模拟器。
每个下载器要求 `.cache/build/artifacts/<os>/<arch>/wenet-native/` 中有自身平台的数据 wheel，
或通过 `--native-wheel` 指定。`downloader_assets.py` 校验 RECORD、来源和 PE/ELF 架构，
在 `.cache/build/native-assets/` 保留可复用副本，再加入 `app/wheels/`。下载核实不编译 WeNet。
原生构建成功后仍需分别完成目标平台的受管安装和真实推理验收。

可选引擎通过 `scripts/install-engine.py` 安装到产品自己的独立环境，参见 [共享服务](shared-service.zh-CN.md)。控制 API 不导入推理框架，工作进程配置及认证通过 stdin 传递，导入框架前完成设备绑定。文件/实时推理语义独立于 HTTP/WS 传输。

模型执行选项定义在 `domain/model_settings.py`，网页消费其公开元数据，不维护独立引擎选择。
识别凭据由 `storage/access_keys.py` 及独立摘要存储拥有。改动须保持管理/识别权限边界、原子持久化
和侧边栏草稿/主题行为，并执行 unit/core/UI 测试。

改动引擎时保持 [API](API.zh-CN.md) 的任务顺序、模型匹配、稳定定稿和错误语义。模拟引擎可验证状态机；实际动态库、模型加载与准确率必须在目标环境运行。

```bash
python scripts/test.py setup --suite unit
python scripts/test.py run --suite unit --allow-skips
python scripts/test.py setup --suite core
python scripts/test.py run --suite core
```

真实模型及性能比较按 [测试约束](testing.zh-CN.md) 执行，固定音频、权重哈希、线程与硬件。Python 遵循本仓库 Ruff 配置。WeNet 原生方案由 `scripts/fetch-wenet-deps.sh` 及相应构建脚本准备，固定来源见 [第三方说明](../third_party/README.zh-CN.md)。

## 构建与发布

Docker 构建还支持 `DEBIAN_MIRROR`（包含 `debian/` 与 `debian-security/` 的基础 URL）选择系统包镜像；保留仓库签名和 TLS 校验。

Linux 原生及 Docker 构建（包括 `--deployment docker --engine none` 纯控制端）会将 `PIP_INDEX_URL`、`PIP_EXTRA_INDEX_URL` 和 `PIP_TRUSTED_HOST`
传递到隔离构建容器，使选定的 PyPI 镜像也用于私有运行时打包。
WeNet 构建获取固定的 PyTorch 许可证时，若原始文件端点不可用，会回退到 GitHub 官方内容端点。
两条路径要求相同的 SHA-256，内容改变或缓存损坏均会拒绝。

```bash
python scripts/build.py --deployment local --arch amd64
python scripts/build.py --deployment docker --arch amd64
# Linux ARM64 改为 --arch arm64；Windows 在隔离环境执行
python scripts/build.py --deployment windows --arch amd64
```

Linux 服务使用 Python 3.12.10 / Debian 12 容器，Windows 使用隔离原生 Python 3.12.10。原生 `--engine`、`--torch-index` 选择推理依赖，始终内置 Python；`--bundle-python` 保留为兼容参数。原生默认仅控制层，Docker 默认 FunASR。模型权重独立准备。详见 [运行环境包](administration.zh-CN.md)。

Linux 独立下载器改用 `packaging/downloader/Dockerfile` 中固定摘要的 Ubuntu 18.04 镜像，
从固定 SHA-256 的上游源码构建 **CPython 3.12.10**。
可用 `UBUNTU_MIRROR` 指定 Ubuntu 软件源（含 `/ubuntu` 或 `/ubuntu-ports`）。
`scripts/build.py --deployment downloader-linux --arch amd64 --native-wheel <wheel>` 使用该隔离构建器。
构建时检查 ELF 符号版本，拒绝运行时、扩展或共享库要求高于 **glibc 2.27** 的产物。
ZIP 自带非 glibc 动态库，加载器和 glibc 由宿主提供。
较新的 WeNet 数据 wheel 仅作为目标制品保存在 `app/wheels/`，下载器不会导入它。
推理目标标签和原生服务要求仍为 glibc 2.36 / CPython 3.12。

版本为 1.1.0。候选在 `.cache/build/artifacts/<系统>/<架构>/<变体>/`，最终 `release/1.1.0/` 平铺 DEB/MSI、下载器 ZIP、镜像部署包、文档 ZIP、中英文 README、manifest.json 和 SHA256SUMS；禁止以 dist/ 为产品输出。发布器核验平台、版本、唯一候选与哈希，同源的其他平台产物才可合并。

离线 wheel 安装、pip check、CPU imports、健康查询、HTTP/WS 真实推理和安装包验收是不同层次；发布时分别记录，不能用构建成功代替。

## 人工文档与 Git

单独预览文档时，先创建 `test-results/`，再运行 `python scripts/release.py --docs test-results/product-docs.zip`。全部人工 Markdown、图片和链接附件保留原始字节与相对目录。平铺发行目录在相同内容的 README 副本旁保留 `release.md` / `release.zh-CN.md`，确保语言链接有效。

维护使用手册、API、架构、开发发布、测试约束和 [版本说明](release.zh-CN.md)。发行 README 原样复制版本说明，文档 ZIP 保留图片和第三方说明。浏览器资源作为包数据发布，UI 验收使用真实 HTTP 与隔离状态。

源码、模型注册描述、校验值、依赖约束、下载脚本和构建配方应提交；权重、第三方下载源码、运行时、模型缓存、真实配置与测试/发布产物忽略。第三方许可证不能被项目许可替代。审核后先推送本产品提交，再更新外层子模块引用。

Linux x86-64 使用 `python scripts/build.py --deployment docker-full --arch amd64` 构建扩展模型镜像，其中包含 `catalog` 依赖、固定版本的 FireRed 前端及 WeNet 原生程序。单独的 `qwen` 依赖需安装在独立环境。`asr_assets.json` 和网页资源均为必需包数据。
