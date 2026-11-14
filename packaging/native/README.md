# OpenLocalASR local / Windows offline dependency bundle

**English** | [简体中文](README.zh-CN.md)

CPU service running directly on the host, without Docker. deployment.json identifies OS/architecture/version/all wheel hashes. Weights download separately. Includes service-source wheel, FunASR/SenseVoice, CPU PyTorch, dependency wheels.

## Installation

Install matching Python 3.12 (build baseline 3.12.10). Linux baseline: Debian 12 / glibc 2.36, Python 3.12 venv, libsndfile1, ffmpeg, libgomp1/OpenMP or distribution equivalents. Debian 12 defaults to Python 3.11; prepare 3.12 separately rather than assuming default python3.12-venv availability. Windows needs Python 3.12 x64 and Microsoft Visual C++ 2015–2022 x64 Redistributable.

Run `python install.py` elevated in the extraction directory. Dependencies install only from bundled wheels into `.venv/`. Data defaults to `%ProgramData%/OpenASR/localasr` on Windows or `/var/lib/OpenASR/localasr` on Linux, with `models/` and framework `cache/` beneath it. Linux sudo assigns data to its invoking user; `--data-owner USER` selects another owner (Windows accepts a SID). Run the service/download as that ordinary owner. `python run.py download funasr_sensevoice_small` now shares the service's default model root. Explicit `OPENLOCALASR_MODELS_DIR` remains available.

Before upgrading, stop the service. `install.py --migrate-data-from OLD_ROOT` copies an old complete data root through private staging only when the new root does not exist, retaining the source. An old ZIP's `runtime/` is a suitable source when it contains `models/`. Existing destinations are retained. Verify the new instance before removing backups; deleting only the `localasr/` subtree removes models/state/caches together. `OPENASR_DATA_ROOT` or `OPENLOCALASR_DATA` explicitly relocates the defaults.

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
