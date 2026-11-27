# OpenLocalASR native runtime package

**English** | [简体中文](README.zh-CN.md)

Check `deployment.json` for OS, architecture, engine extras, CPU/CUDA flavor, private-Python flag
and wheel hashes. Verify the release SHA256SUMS. Model weights are separate.

Start the independent WebUI with `sh downloader.sh` (Linux) or `downloader.cmd` (Windows).
It prints a fresh keyed URL; default `127.0.0.1:10096`, configurable with `--host` / `--port`.
Add models to the cart, calculate environments, submit and save the completed import ZIP.
Shared environments/wheels are deduplicated; progress and a browser completion beep are included.
Use **Quit downloader** or Ctrl+C to stop; closing a tab alone keeps downloads running.
`--work-dir` selects writable cache/export storage; `web --help` lists WebUI options.
Downloader-labelled bundles include private Python and automatically find the product wheel.

Settings can refresh manually placed model directories and import downloader ZIPs. Use
`sh downloader.sh --help` (Linux) or `downloader.cmd --help` (Windows) on a matching online machine
to prepare models and customized dependencies. `bundle --recipe recipe.json --product-wheel
wheels/openlocalasr-0.15.0-py3-none-any.whl --models-dir models --work-dir work --output offline.zip`
creates a dependency package; add `--model <catalog-id>` for weights, `--tsinghua` for the PyPI mirror,
or `--proxy <HTTP(S)-URL>` for a proxy. Recipes contain `engine`, `device`, optional `requirements`
and `constraints`. Import in **Offline packages**, install the isolated environment, then select it
in model settings. See `offline-packages.md` / `offline-packages.zh-CN.md` in the documentation archive.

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
