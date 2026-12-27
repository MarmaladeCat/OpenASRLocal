# OpenLocalASR installed service

**English** | [简体中文](README.zh-CN.md)

OpenLocalASR 1.1.0 serves local recognition over HTTP/WS and provides browser administration.
The Linux DEB and Windows MSI include private Python 3.12. Check `deployment.json` for architecture,
engine flavor and wheel hashes, and verify release `SHA256SUMS` before installation.

## Start and manage

The installer registers an automatic system service. Choose **OpenLocalASR** from the desktop applications menu or open `http://127.0.0.1:10095/admin`,
initialize a management password, prepare a model/environment, and deploy it.
Create a separate recognition key for Portal. Closing the window leaves the service running.
The desktop shortcut uses Windows WebView2 or Linux WebKitGTK 4.1 with Python GI and falls back to the browser.
An available listener does not mean a model is ready.

Linux installs to `/opt/openlocalasr`, runs as `openlocalasr`, and stores data in
`/var/lib/OpenASR/localasr`. Edit `/etc/openlocalasr/service.env`, then use
`sudo systemctl restart openlocalasr`. Inspect `systemctl status openlocalasr` or
`journalctl -u openlocalasr`.

Windows installs to `%ProgramFiles%\OpenLocalASR` by default and runs as LocalSystem.
Data and `host.json` are under `%ProgramData%\OpenASR\localasr`. Manage `OpenLocalASR`
in Services or elevated PowerShell with `Restart-Service OpenLocalASR`.
The host file's `environment` object sets data, listener and optional device/cache/proxy settings;
SCM does not inherit a terminal's environment.

## Models and offline preparation

The lightweight service has no weights or inference engines. Use the separate downloader ZIP
matching the preparation computer: Windows amd64, Linux amd64 or Linux arm64.
Prepare an import ZIP for the destination service's OS/architecture and CPU/CUDA choice,
then import it through **Offline packages**. Native WeNet uses target-specific prebuilt wheels.
The service's packaged wheelhouse is discovered automatically; `OPENLOCALASR_WHEELHOUSE` can override it.
Linux requires glibc 2.36 or newer; Windows needs a matching Visual C++ runtime.
CUDA requires a compatible NVIDIA driver. Installing dependencies is not inference acceptance.

## Upgrade and uninstall

Install the new DEB/MSI to upgrade. The package manager stops and restarts the service.
Uninstall with APT or Windows Apps: program files/service registration are removed, while models,
managed environments, authentication, configuration and logs remain. Linux purge additionally
removes `/etc/openlocalasr/service.env`, but retains the data directory and service account.
Reinstall reuses data. Keep `service.json` and `service.auth.sqlite3`; do not copy venvs between machines.
For a manually registered older Windows service, stop and unregister it before installing the MSI;
retain its data and configure the new host to use that directory.

The release documentation archive includes full bilingual user, administration, offline-package
and service-hosting guides with their original paths.
