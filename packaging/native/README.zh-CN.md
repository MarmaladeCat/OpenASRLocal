# OpenLocalASR 本地 / Windows 离线依赖包

[English](README.md) | **简体中文**

这是直接在宿主机运行的 CPU 服务，不依赖 Docker。`deployment.json` 指明系统、架构、包版本和全部 wheel 校验和。
模型权重独立下载；包内包含服务源码 wheel、FunASR/SenseVoice、CPU PyTorch 和依赖 wheel。

## 安装

安装与包架构相符的 Python 3.12（构建基线为 3.12.10）。Linux 基线为 Debian 12 / glibc 2.36，准备 Python 3.12 的 venv 支持、`libsndfile1`、`ffmpeg` 和 `libgomp1`（OpenMP）；其他发行版使用对应包名。Debian 12 默认 Python 为 3.11，需先另行准备 3.12，不能假定默认仓库提供 `python3.12-venv`。
Windows 使用 Python 3.12 x64，并安装 Microsoft Visual C++ 2015–2022 x64 Redistributable。

在解压目录提权运行 `python install.py`，依赖仅从包内安装到 `.venv/`。数据默认使用 Windows `%ProgramData%/OpenASR/localasr` 或 Linux `/var/lib/OpenASR/localasr`，下设 `models/` 与框架 `cache/`。Linux sudo 默认将数据交给调用者；可用 `--data-owner USER` 指定其他用户（Windows 接受 SID）。服务和下载以该普通用户运行。`python run.py download funasr_sensevoice_small` 与服务共享默认模型目录，也可显式指定 `OPENLOCALASR_MODELS_DIR`。

升级前停服。`install.py --migrate-data-from OLD_ROOT` 仅在新根不存在时，通过私有暂存复制完整旧根并保留原件；含 `models/` 的旧 ZIP `runtime/` 可作为来源，已有目标不覆盖。验证后再删除旧副本，之后仅删除 `localasr/` 子树即可一并清除模型、状态及缓存。`OPENASR_DATA_ROOT` 或 `OPENLOCALASR_DATA` 可显式覆盖默认位置。

Linux 示例：

```bash
export OPENLOCALASR_API_KEY='自行设置的接入密钥'
export OPENLOCALASR_MODELS_DIR='/自行选择的模型目录'
python3.12 run.py --model funasr_sensevoice_small
```

Windows PowerShell 示例：

```powershell
$env:OPENLOCALASR_API_KEY = '自行设置的接入密钥'
$env:OPENLOCALASR_MODELS_DIR = 'C:\ASRModels'
py -3.12 run.py --model funasr_sensevoice_small
```

`GET http://127.0.0.1:10095/health` 检查服务；模型状态为 ready 后才可识别。
服务以前台进程运行，Ctrl+C 停止。离线机器可以复制模型目录并通过环境变量指定。
升级时保留外部模型目录与本地配置，解压新包并重新运行 install.py。
WeNet LibTorch 原生运行时不是这个 FunASR CPU 包的一部分；其独立构建入口仍在源码仓库中。
