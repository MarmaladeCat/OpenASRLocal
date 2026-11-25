# Unattended service hosting

**English** | [简体中文](service-hosting.zh-CN.md)

Windows SCM, Linux native and Linux Docker run the same HTTP/WS application, active-model discovery,
bilingual administration, downloads, runtime installation/checks, persistent deployments, replicas,
queues and hotwords. A started service means its listener is available; `/v1/service` separately
reports model readiness. Hardware and installed dependencies determine which models can load.

## Windows

Extract the bundled-Python ZIP to its permanent location, or install the wheels-only ZIP with Python
3.12 first. Windows dependencies include `pywin32`. Use an elevated terminal for service management.
The service runs in Session 0 under LocalSystem by default, without a logged-in desktop. A dedicated
account can be selected in Services; grant it package read/execute and data/model/runtime write access.

Create a private UTF-8 host file outside the package, such as `C:\ProgramData\OpenASR\localasr-host.json`:

```json
{
  "environment": {
    "OPENLOCALASR_DATA": "C:\\ProgramData\\OpenASR\\localasr",
    "OPENLOCALASR_MODELS_DIR": "C:\\ProgramData\\OpenASR\\localasr\\models",
    "OPENLOCALASR_WHEELHOUSE": "C:\\OpenLocalASR\\wheels",
    "OPENLOCALASR_HOST": "127.0.0.1",
    "OPENLOCALASR_PORT": "10095"
  }
}
```

Use the actual package wheelhouse path. Only administrators and the service account should modify this
configuration. It contains no keys. File/directory settings must be absolute paths. This is separate from `service.json`,
which stores web-managed deployments. SCM does not inherit terminal settings, mapped drives or user
proxy settings. After starting, open `/admin` and initialize the management password; create recognition
keys there for Portal. Hashes reside in `service.auth.sqlite3`; retain it with the service data.

The host file also accepts `CUDA_VISIBLE_DEVICES`, `HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY` (and lowercase
forms), `SSL_CERT_FILE`/`REQUESTS_CA_BUNDLE`, and absolute cache overrides `HF_HOME`, `MODELSCOPE_CACHE`,
`TORCH_HOME`, `XDG_CACHE_HOME`, `PIP_CACHE_DIR`. Default framework/pip caches stay under the data directory.

From the package directory:

```bat
run.cmd service install --config C:\ProgramData\OpenASR\localasr-host.json
run.cmd service start
run.cmd service status
run.cmd service restart
run.cmd service stop
run.cmd service remove
```

Installation registers automatic startup. `--name NAME` selects an instance; each requires its own port
and data/config directories. Removal stops and unregisters only the service, retaining all data. Stop
before replacing package files; remove/reinstall registration if the package moves. Restart after editing
the host file. Rotating logs are in `OPENLOCALASR_DATA/service.log`.

Stop/shutdown runs normal application cleanup. A Windows Job Object owns worker/installer descendants
and reclaims them on unexpected process exit. Model errors remain visible in the UI; listener/config
failures report a failed service start. Check SCM/Event Viewer and the service log for startup failures.

## Linux native

Example systemd unit for a pre-created service account and a permanent package directory:

```ini
[Unit]
Description=OpenLocalASR
After=network.target

[Service]
Type=simple
User=openlocalasr
EnvironmentFile=/etc/openlocalasr/service.env
ExecStart=/bin/sh /opt/openlocalasr/run.sh
Restart=on-failure
TimeoutStopSec=120
KillMode=control-group

[Install]
WantedBy=multi-user.target
```

The protected environment file sets `OPENLOCALASR_DATA` and optional host, port,
model directory and serving mode. Grant the account data-directory write access. The launcher sets the
package wheelhouse. SIGTERM runs the same application cleanup as SCM stop.

## Linux Docker and verification

Use supplied Compose definitions with persistent data/models volumes; initialize management in `/admin`. Allow
sufficient container stop time. All management and recognition APIs are shared. GPU containers need
NVIDIA device access; native Windows/Linux need compatible drivers.

Follow [testing](testing.md) for separate lifecycle, protocol/UI, package and real-model acceptance.
Compare identical models, audio and settings. Installation, imports and process liveness are not inference
acceptance; CPU-only VMs do not establish CUDA support on target hardware.
