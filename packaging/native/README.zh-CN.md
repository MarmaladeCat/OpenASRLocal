# OpenLocalASR 原生运行环境包

[English](README.md) | **简体中文**

`deployment.json` 记录系统、架构、引擎、CPU/CUDA、是否内置 Python 和 wheels 哈希。
核对发行 `SHA256SUMS`，模型权重单独准备。

内置 Python 的 Linux 包直接执行 `sh run.sh`，Windows 执行 `run.cmd`。
仅 wheels 的包先准备 Python 3.12 并运行 `python install.py`，校验后创建 `.venv/`。
自定义安装目录需直接使用对应解释器。Linux 基线为 glibc 2.36（Debian 12），Windows 需要匹配的
Microsoft Visual C++ 运行库。CUDA 还需兼容 NVIDIA 宿主驱动，通常不需要完整开发 Toolkit。
无 GPU 安装 CUDA 包不算推理验收。

启动前设置私有随机 `OPENLOCALASR_API_KEY`，以及可写的 `OPENLOCALASR_DATA`。
默认目录为 `/var/lib/OpenASR/localasr` 或 `%ProgramData%/OpenASR/localasr`，使用时先准备权限。
`OPENLOCALASR_MODELS_DIR` 可单独覆盖权重位置。访问 `http://127.0.0.1:10095/admin`，输入密钥，
准备引擎并创建部署。不选受管运行时即使用服务包自带引擎。网页可在线安装独立环境，也可仅用
本包 wheels 离线安装；离线仅包含所选引擎依赖。启动器自动设置 `OPENLOCALASR_WHEELHOUSE`。

网页修改保存到 `service.json`；关闭浏览器不停止推理。前台运行按 Ctrl+C 停止，无人值守交给
服务管理器。`/health` 公开，识别要求部署 ready。Qwen 有独立适配器，不依赖 whisper.cpp。
当前包未启用 NVIDIA 之外的 GPU 厂商。

升级前停止服务，保留数据目录，解压匹配的新包；依赖变化时重建受管环境，不跨机器搬运 venv。
迁移到新数据目录可用仅 wheels 安装器的 `--migrate-data-from OLD_ROOT`，保留源目录且不覆盖已有数据。
提权安装时可用 `--data-owner` 设置所有者。详见发行文档归档中的管理/使用手册。
