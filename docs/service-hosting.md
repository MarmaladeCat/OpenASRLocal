# Unattended service hosting

**English** | [简体中文](service-hosting.zh-CN.md)

Windows SCM, Linux systemd and Docker host the same HTTP/WS application and bilingual web console.
A started listener is distinct from model readiness reported by `/v1/service`.
The default listener is `127.0.0.1:10095`; initialize management in `/admin`, then create recognition keys.

## Windows MSI

Install `OpenLocalASR_0.15.1_windows_amd64.msi`. The installer places private Python and application
files in `%ProgramFiles%\OpenLocalASR`, registers `OpenLocalASR` with SCM, and starts it automatically.
It runs as LocalSystem in Session 0, without a logged-in desktop.
The program directory can be selected in the installer.

Persistent data is `%ProgramData%\OpenASR\localasr`. The installer creates `host.json` there only
when absent, protects the directory for Administrators/System, and validates an existing host file.
`host.json` contains an `environment` object with absolute `OPENLOCALASR_DATA`,
and optional `OPENLOCALASR_WHEELHOUSE`, `OPENLOCALASR_HOST`, `OPENLOCALASR_PORT`,
`OPENLOCALASR_MODELS_DIR`, `OPENLOCALASR_CONFIG` and `OPENLOCALASR_INFERENCE_PYTHON`.
It is separate from web-managed `service.json` and contains no keys.
It also accepts device, proxy and cache settings: `CUDA_VISIBLE_DEVICES`, `HTTP_PROXY`,
`HTTPS_PROXY`, `NO_PROXY` (including lowercase forms), `SSL_CERT_FILE`, `REQUESTS_CA_BUNDLE`,
`HF_HOME`, `MODELSCOPE_CACHE`, `TORCH_HOME`, `XDG_CACHE_HOME` and `PIP_CACHE_DIR`.
Path settings must be absolute. SCM does not inherit terminal proxies or mapped drives.
Without a wheelhouse override the host uses `wheels/` beside its installed Python directory,
so changing the program directory does not leave a stale default path in persistent configuration.

Use Services or elevated PowerShell:

```powershell
Get-Service OpenLocalASR
Restart-Service OpenLocalASR
Stop-Service OpenLocalASR
Start-Service OpenLocalASR
```

Install the new MSI to upgrade, including a rebuilt same-version package. MSI stops the old service
before replacing program files and starts the new service. Repair/reinstall preserves hosting
configuration and data. Remove through Windows Apps or `msiexec /x <package.msi>`:
service registration and program files are removed; models, managed environments, credentials,
hosting configuration and logs remain. Reinstall reuses that data.
For migration from a manually registered ZIP service, first stop and unregister its service;
keep its data, then point the installed host configuration at it. The MSI refuses a foreign same-name service.

The existing `run.cmd service` CLI remains available for separately named advanced instances;
give each its own port/config/data. Do not manually unregister the MSI-owned default service.
SCM stop uses normal application cleanup; a Windows Job Object reclaims worker/installer descendants.
Inspect SCM/Event Viewer and `service.log` in the data directory for failures.

## Linux DEB

Install the matching amd64/arm64 package with APT:

```bash
sudo apt install ./OpenLocalASR_0.15.1_linux_amd64.deb
systemctl status openlocalasr
sudo systemctl restart openlocalasr
```

The DEB installs private Python/application files in `/opt/openlocalasr`, creates the `openlocalasr`
system account, and enables `openlocalasr.service`. On systemd hosts it starts automatically.
`/etc/openlocalasr/service.env` is a dpkg conffile; edits survive upgrades.
State defaults to `/var/lib/OpenASR/localasr`, owned by the service account with mode 0700.
Set host/port, model path or serving options in the environment file and restart.
When relocating data, grant the service account access to the new directory.
The launcher sets the packaged wheelhouse. Logs are available with `journalctl -u openlocalasr`.

APT/dpkg upgrades stop the service before replacing files and restart afterward.
`sudo apt remove openlocalasr` stops/removes the program and retains configuration and all service data.
`sudo apt purge openlocalasr` also removes the packaged environment conffile, but retains models,
runtimes, credentials, logs and the service account. Containers without systemd honor `policy-rc.d`;
use the Docker deployment for container hosting.

## Data, Docker and acceptance

Retain `service.json` and `service.auth.sqlite3` with models, caches and runtime environments.
Do not copy venvs between machines. Uninstallation does not delete these private data directories.
Use Compose with persistent data/model volumes for Docker; GPU hosting requires compatible drivers
and container device integration. Native Windows/Linux use their own compatible drivers.

To choose GPUs inside LocalASR, expose all cards with Docker `--gpus all` (or the GPU Compose
template's `count: all`) and leave `CUDA_VISIBLE_DEVICES` unset on the control service.
Set `CUDA_DEVICE_ORDER=PCI_BUS_ID` for predictable numeric ordering, or use the UUID shown on
the status page. In a model's **Replica devices**, enter `cuda:0`, `cuda:5`, or a comma-separated
list such as `cuda:0,cuda:1`, then deploy. Visibility does not load models on every card:
only the selected replicas allocate model memory. A single model is not sharded across cards.
When changing a container from one exposed card to all cards, preserve existing physical placement
with `cuda:GPU-<UUID>` before recreating it; its previous `cuda:0` may identify a different card afterward.

Follow [testing](testing.md) for separate installer lifecycle, protocol/UI, package and real-model
acceptance. Library imports and process liveness are not inference acceptance.
