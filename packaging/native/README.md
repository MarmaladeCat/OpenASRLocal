# OpenLocalASR local / Windows offline dependency bundle

**English** | [简体中文](README.zh-CN.md)

CPU service running directly on the host, without Docker. deployment.json identifies OS/architecture/version/all wheel hashes. Weights download separately. Includes service-source wheel, FunASR/SenseVoice, CPU PyTorch, dependency wheels.

## Installation

Install matching Python 3.12 (build baseline 3.12.10). Linux baseline: Debian 12 / glibc 2.36, Python 3.12 venv, libsndfile1, ffmpeg, libgomp1/OpenMP or distribution equivalents. Debian 12 defaults to Python 3.11; prepare 3.12 separately rather than assuming default python3.12-venv availability. Windows needs Python 3.12 x64 and Microsoft Visual C++ 2015–2022 x64 Redistributable.

Run python install.py in the extraction directory. Dependencies install only from bundled wheels into .venv/, leaving system Python unchanged. Then python run.py --help for service parameters; `python run.py download funasr_sensevoice_small --models-dir ./runtime/models` downloads default weights. Download CLI requires explicit directory matching the service.

Linux:

```bash
export OPENLOCALASR_API_KEY='your-random-access-key'
export OPENLOCALASR_MODELS_DIR='/your/model-directory'
python3.12 run.py --model funasr_sensevoice_small
```

Windows PowerShell:

```powershell
$env:OPENLOCALASR_API_KEY = 'your-random-access-key'
$env:OPENLOCALASR_MODELS_DIR = 'C:\ASRModels'
py -3.12 run.py --model funasr_sensevoice_small
```

GET http://127.0.0.1:10095/health; recognition requires ready. Service runs foreground, Ctrl+C stops. Offline hosts may copy complete models/select via environment. Upgrade by retaining external models/configuration, extracting new package, rerunning install.py. WeNet LibTorch native runtime is not in this FunASR CPU bundle; independent build entries remain in source.
