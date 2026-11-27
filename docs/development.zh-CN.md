# OpenLocalASR 开发与发布

[English](development.md) | **简体中文**

模型推理推荐并按发布环境固定 **Python 3.12**。协议单元测试可在 Python 3.10+ 执行，但不代表该解释器能安装全部实际模型依赖。服务不需要 Node/Electron。

## 源码环境

离线传输由 `storage/offline_bundle.py`（协议、哈希、暂存/冲突）、
`application/offline_imports.py`（有界上传/后台任务）、`application/environments.py`
（全新离线 venv 安装）和 `entrypoints/offline_cli.py`（联网准备）负责。
与模型启用及 worker 协议分开；不执行包内安装脚本、不复制 venv、不全局安装依赖。
网络配置属于下载器进程，不写入清单或持久凭据。设计及使用见
[离线导入包](offline-packages.zh-CN.md)。互操作变化需明确修改协议版本，产品版本保持 0.15.0。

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
仍属于 OpenLocalASR 0.15.0 制品。

`api/downloader.py` 负责带 key 的独立服务及可取消子进程队列，
`application/download_plan.py` 按目录推导配方，`entrypoints/download_worker.py` 准备模型、
共享 wheel 和 schema-v2 集合。`api/downloader_web/` 静态资源随 wheel 发布。
导入器兼容 v1/v2 文件格式，HTTP/WS 仍为 v1；两个启动器和打包资源均需原生验证。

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

真实模型及性能比较按 [测试约束](testing.zh-CN.md) 执行，固定音频、权重哈希、线程与硬件。Python 遵循本仓库 Ruff 配置。WeNet 原生方案由 `scripts/fetch-wenet-deps.sh` 及相应构建脚本准备，固定来源见 [第三方说明](../third_party/README.zh-CN.md)，不属于默认 FunASR CPU ZIP。

## 构建与发布

```bash
python scripts/build.py --deployment local --arch amd64
python scripts/build.py --deployment docker --arch amd64
# Linux ARM64 改为 --arch arm64；Windows 在隔离环境执行
python scripts/build.py --deployment windows --arch amd64
```

Linux 使用 Python 3.12.10 / Debian 12 容器，Windows 使用隔离原生 Python 3.12.10。原生 `--engine`、`--torch-index` 选择推理依赖，`--bundle-python` 加入私有 Python 和已安装引擎；省略则仅交付 wheels。模型权重独立准备。详见 [运行环境包](administration.zh-CN.md)。

版本为 0.15.0。候选在 `.cache/build/artifacts/<系统>/<架构>/<变体>/`，最终 `release/0.15.0/` 平铺 ZIP、镜像部署包、文档 ZIP、中英文 README、manifest.json 和 SHA256SUMS；禁止以 dist/ 为产品输出。发布器核验平台、版本、唯一候选与哈希，同源的其他平台产物才可合并。

离线 wheel 安装、pip check、CPU imports、健康查询、HTTP/WS 真实推理和安装包验收是不同层次；发布时分别记录，不能用构建成功代替。

## 人工文档与 Git

单独预览文档时，先创建 `test-results/`，再运行 `python scripts/release.py --docs test-results/product-docs.zip`。全部人工 Markdown、图片和链接附件保留原始字节与相对目录。平铺发行目录在相同内容的 README 副本旁保留 `release.md` / `release.zh-CN.md`，确保语言链接有效。

维护使用手册、API、架构、开发发布、测试约束和 [版本说明](release.zh-CN.md)。发行 README 原样复制版本说明，文档 ZIP 保留图片和第三方说明。浏览器资源作为包数据发布，UI 验收使用真实 HTTP 与隔离状态。

源码、模型注册描述、校验值、依赖约束、下载脚本和构建配方应提交；权重、第三方下载源码、运行时、模型缓存、真实配置与测试/发布产物忽略。第三方许可证不能被项目许可替代。审核后先推送本产品提交，再更新外层子模块引用。

Linux x86-64 使用 `python scripts/build.py --deployment docker-full --arch amd64` 构建扩展模型镜像，其中包含 `catalog` 依赖、固定版本的 FireRed 前端及 WeNet 原生程序。单独的 `qwen` 依赖需安装在独立环境。`asr_assets.json` 和网页资源均为必需包数据。
