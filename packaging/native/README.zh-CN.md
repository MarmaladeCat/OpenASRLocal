# OpenLocalASR 本地 / Windows 离线依赖包

[English](README.md) | **简体中文**

这是直接在宿主机运行的 CPU 服务，不依赖 Docker。`deployment.json` 指明系统、架构、包版本和全部 wheel 校验和。
模型权重独立下载；包内包含服务源码 wheel、FunASR/SenseVoice、CPU PyTorch 和依赖 wheel。

## 安装

安装与包架构相符的 Python 3.12（构建基线为 3.12.10）。Linux 基线为 Debian 12 / glibc 2.36，准备 Python 3.12 的 venv 支持、`libsndfile1`、`ffmpeg` 和 `libgomp1`（OpenMP）；其他发行版使用对应包名。Debian 12 默认 Python 为 3.11，需先另行准备 3.12，不能假定默认仓库提供 `python3.12-venv`。
Windows 使用 Python 3.12 x64，并安装 Microsoft Visual C++ 2015–2022 x64 Redistributable。

在解压目录运行 `python install.py`，依赖仅从包内安装到 `.venv/`，不修改系统 Python。
离线安装后，`python run.py --help` 查看服务参数；`python run.py download funasr_sensevoice_small --models-dir ./runtime/models` 下载默认模型。下载 CLI 必须显式指定目录，与服务的模型目录保持一致。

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
