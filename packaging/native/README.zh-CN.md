# OpenLocalASR 原生运行环境包

[English](README.md) | **简体中文**

`deployment.json` 记录系统、架构、引擎、CPU/CUDA、是否内置 Python 和 wheels 哈希。
核对发行 `SHA256SUMS`，模型权重单独准备。

内置 Python 的 Linux 包直接执行 `sh run.sh`，Windows 执行 `run.cmd`。
仅 wheels 的包先准备 Python 3.12 并运行 `python install.py`，校验后创建 `.venv/`。
自定义安装目录需直接使用对应解释器。Linux 基线为 glibc 2.36（Debian 12），Windows 需要匹配的
Microsoft Visual C++ 运行库。CUDA 还需兼容 NVIDIA 宿主驱动，通常不需要完整开发 Toolkit。
无 GPU 安装 CUDA 包不算推理验收。

启动前设置可写的 `OPENLOCALASR_DATA`，配置中不存放凭据。
默认目录为 `/var/lib/OpenASR/localasr` 或 `%ProgramData%/OpenASR/localasr`，使用时先准备权限。
`OPENLOCALASR_MODELS_DIR` 可单独覆盖权重位置。访问 `http://127.0.0.1:10095/admin`，首次初始化管理密码，
准备引擎并创建部署。不选受管运行时即使用服务包自带引擎。网页可在线安装独立环境，也可仅用
本包 wheels 离线安装；离线仅包含所选引擎依赖。启动器自动设置 `OPENLOCALASR_WHEELHOUSE`。

密码哈希和识别 Key 摘要保存在 `service.auth.sqlite3`，在网页为 Portal 创建识别 Key。
部署实际加载到所选设备，完成短时合成推理测速后才就绪；结果见“评估结果”。

网页修改保存到 `service.json`；关闭浏览器不停止推理。前台运行按 Ctrl+C 停止，无人值守交给
服务管理器。`/health` 公开，识别要求部署 ready。Qwen 有独立适配器，不依赖 whisper.cpp。
当前包未启用 NVIDIA 之外的 GPU 厂商。

Windows 提供 SCM 托管入口：管理员终端执行 `run.cmd service install --config <绝对路径JSON>`，
再执行 `run.cmd service start`。还支持 `status`、`stop`、`restart`、`remove`，`--name` 指定实例。
私有 JSON 的 `environment` 对象设置绝对路径 `OPENLOCALASR_DATA` 和
`OPENLOCALASR_WHEELHOUSE`，以及其他可选 `OPENLOCALASR_*`。SCM 不继承终端环境。
安装启用自动启动，卸载保留数据。详见文档归档中的双语 `service-hosting.zh-CN.md`。

升级前停止服务，保留数据目录，解压匹配的新包；依赖变化时重建受管环境，不跨机器搬运 venv。
迁移到新数据目录可用仅 wheels 安装器的 `--migrate-data-from OLD_ROOT`，保留源目录且不覆盖已有数据。
提权安装时可用 `--data-owner` 设置所有者。详见发行文档归档中的管理/使用手册。
