# 离线模型、下载器与依赖环境

[English](offline-packages.md) | **简体中文**

OpenLocalASR 0.14.0 将服务自带 Python、模型文件和独立推理环境分开管理。目标机器没有 Python
或无法联网时，使用带 `--bundle-python` 的原生发布包。包内提供 `downloader.sh` /
`downloader.cmd`，也可以将发布包复制到同平台的联网机器准备资源。
安装后的 CLI 为 `openlocalasr-downloader`，源码入口为 `python scripts/downloader.py`。

## 下载器 WebUI（Windows / Linux）

在联网机器解压对应系统、内置 Python 的下载器 ZIP；不需要系统 Python，也不需要先启动
LocalASR 服务。从终端启动：

```bash
# Linux
sh downloader.sh --host 127.0.0.1 --port 10096 --work-dir ./runtime/downloader
```

```bat
rem Windows
downloader.cmd --host 127.0.0.1 --port 10096 --work-dir .\runtime\downloader
```

不指定子命令即进入 WebUI；`web --help` 查看选项，`--open-browser` 自动打开生成的链接。
源码用户用 Python 3.12 执行 `python scripts/downloader.py`，准备环境时需加
`--product-wheel <同版本发布wheel>`。

默认监听 **127.0.0.1:10096**。`--host` 指定网卡 IP/主机名，`0.0.0.0` 或 `::` 监听所有网卡，
`--port 0` 自动选择空闲端口。每次启动在终端生成新的随机 `/?key=...` 链接；远程访问时只替换
主机地址，保留 key。正确链接建立 HttpOnly、SameSite=Strict 浏览器会话，并跳转清除地址栏 key。
页面、静态资源、接口和导出均要求认证；裸链接或错误 key 无法授权新浏览器。
已认证浏览器在下载器关闭前可重开干净链接。key 不持久保存，重启后旧 key 失效；
接口客户端可用 `Authorization: Bearer <启动key>`。

将模型卡片加入**下载清单**，选择 CPU/CUDA，点击**计算下载内容**。汇总包含模型修订、
支持的精度参数、目标系统/架构/Python，以及自动匹配的环境配方。同引擎、设备和兼容配方
共享一个环境；仅支持 CPU 的模型保留 CPU 环境。专用原生适配器明确标注，需取消自动准备环境，
下载权重后另行准备对应原生运行环境。

在**下载设置**选择官方 PyPI、清华或自定义镜像，配置 Hugging Face 地址、可选 PyTorch 源和
HTTP(S) 代理。可用 JSON 按引擎定制依赖，例如 `{"whisper":{"constraints":["numpy==2.2.6"]}}`，
提交时生效。

**提交下载**后显示模型字节进度、依赖解析/下载/构建动态及制包进度。依赖解析前无法准确知道
全部大小，未知阶段不伪造百分比。完整模型目录和相同配方环境可跨任务复用；共享 wheel 缓存
及 pip 下载/构建缓存减少相同制品重复传输，不同依赖版本分别保留。导入包中共享 wheel 只存一份。
解析元数据仍可能访问配置的镜像源。

制包完成后浏览器“滴”一声，并显示**保存导入包**及 ZIP 的 SHA-256。先点击**试听提示音**
启用并检查声音；浏览器自动播放策略或标签页静音可能阻止提示音，需保留页面打开。

**退出下载器**关闭服务并取消未完成任务及其子进程，Ctrl+C 同样退出。只关闭浏览器标签页
不会中断下载，可重新打开带 key 的链接。已完成导出和任务记录保存在
`<工作目录>/exports`、`<工作目录>/jobs`，中断任务重启后标记为已取消。
同一工作目录仅允许一个下载器占用；网络/代理凭据不进入任务记录或导入包。

Windows 依赖用 Windows 下载器准备，Linux 依赖用 Linux 下载器准备，架构及 glibc 基线需兼容目标；
纯模型包可跨平台。WebUI 生成的 schema-v2 多环境包由配套更新后的 LocalASR 0.14.0 导入，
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

托管引擎支持 `funasr`、`whisper`、`sherpa`、`qwen`；设备支持 `cpu`、`cuda`，其中
`sherpa` 仅 CPU。`requirements` 添加包，可指定 extras 和版本；`constraints` 限定依赖版本。
两者接受包名/版本表达式，不接受脚本、URL、本地路径或 pip 参数。
产品引擎的固定版本继续生效，冲突约束会导致解析失败，不会悄悄替换引擎。
原生 WeNet 和专用目录适配器继续使用各自文档中的原生构建或配套发布环境。

使用**发布包 `wheels/` 中版本匹配的 OpenLocalASR wheel**：

```bash
python scripts/downloader.py bundle \
  --model whisper_small --models-dir ./runtime/downloaded-models \
  --recipe examples/offline-whisper-cpu.json \
  --product-wheel ./wheels/openlocalasr-0.14.0-py3-none-any.whl \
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
