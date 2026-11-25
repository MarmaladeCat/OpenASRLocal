# OpenLocalASR native runtime package

**English** | [简体中文](README.zh-CN.md)

Check `deployment.json` for OS, architecture, engine extras, CPU/CUDA flavor, private-Python flag
and wheel hashes. Verify the release SHA256SUMS. Model weights are separate.

Bundled-Python variants run directly with `sh run.sh` on Linux or `run.cmd` on Windows.
Wheels-only variants first require Python 3.12 and `python install.py`, which verifies wheels and
creates `.venv/`. A custom install directory requires invoking its interpreter directly.
Linux baseline is glibc 2.36 (Debian 12); Windows requires matching Microsoft Visual C++ runtime.
CUDA additionally needs a compatible NVIDIA host driver; a full development Toolkit is normally
unnecessary. CUDA preparation without a GPU is not inference acceptance.

Set `OPENLOCALASR_DATA` to a writable directory
before launch. Defaults are `/var/lib/OpenASR/localasr` or `%ProgramData%/OpenASR/localasr`; prepare
ownership when using these locations. `OPENLOCALASR_MODELS_DIR` optionally relocates weights.
Open `http://127.0.0.1:10095/admin`, initialize a management password, prepare an engine and deploy it.
Configuration contains no credentials; password hashes and recognition-key digests reside in
`service.auth.sqlite3`. Create a recognition key for Portal in the browser. Deployments load onto
selected devices and run a short synthetic inference probe before ready; see **Evaluation results**.
Omitting the runtime selects engines bundled with the service. The browser can install separate
managed environments online or from this package's offline wheelhouse. Only included dependencies
are available offline. Launchers set `OPENLOCALASR_WHEELHOUSE` automatically.

Web changes persist in `service.json`; closing the browser leaves inference running. Foreground
launch stops with Ctrl+C; use a service supervisor for unattended operation. `/health` is public;
recognition requires a ready deployment. Qwen uses its independent adapter, with no whisper.cpp
dependency. GPU vendors other than NVIDIA are not enabled in current packages.

Windows includes an SCM host: `run.cmd service install --config <absolute-host-JSON>`, then
`run.cmd service start`. Other actions are `status`, `stop`, `restart`, `remove`; optional `--name`
selects an instance. Use an elevated terminal. The private JSON contains an `environment` object with
absolute `OPENLOCALASR_DATA` and `OPENLOCALASR_WHEELHOUSE`, and optional
`OPENLOCALASR_*` settings. SCM does not inherit the terminal environment. Installation enables automatic
startup; removal retains data. See the documentation archive's bilingual `service-hosting.md` guide.

Stop before upgrading, retain the data directory, extract a matching new release, and rebuild
managed environments when dependencies change. Do not relocate a venv between machines. To migrate
an old data root into a new destination, wheels-only `install.py --migrate-data-from OLD_ROOT`
retains the source and never overwrites existing data. `--data-owner` prepares ownership when
installation is elevated. Refer to the release documentation archive's administration/user guides.
