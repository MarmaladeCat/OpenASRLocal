"""Install, repair, same-version upgrade and uninstall in an isolated Windows VM."""

import argparse
import ctypes
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--elevated", action="store_true")
    args = parser.parse_args()
    if os.name != "nt":
        parser.error("Requires an isolated Windows VM")
    args.package = args.package.resolve()
    args.results = args.results.resolve()
    args.results.mkdir(parents=True, exist_ok=True)
    if not ctypes.windll.shell32.IsUserAnAdmin():
        assert not args.elevated
        from ctypes import wintypes as wt

        class ExecuteInfo(ctypes.Structure):
            _fields_ = [("cbSize", wt.DWORD), ("fMask", wt.ULONG), ("hwnd", wt.HWND),
                        ("lpVerb", wt.LPCWSTR), ("lpFile", wt.LPCWSTR), ("lpParameters", wt.LPCWSTR),
                        ("lpDirectory", wt.LPCWSTR), ("nShow", ctypes.c_int), ("hInstApp", wt.HINSTANCE),
                        ("lpIDList", ctypes.c_void_p), ("lpClass", wt.LPCWSTR), ("hkeyClass", wt.HKEY),
                        ("dwHotKey", wt.DWORD), ("hIcon", wt.HANDLE), ("hProcess", wt.HANDLE)]

        process = ExecuteInfo()
        process.cbSize = ctypes.sizeof(process)
        process.fMask, process.lpVerb, process.lpFile, process.nShow = 0x40, "runas", sys.executable, 0
        process.lpParameters = subprocess.list2cmdline([str(Path(__file__).resolve()), "--package",
            str(args.package), "--results", str(args.results), "--elevated"])
        execute = ctypes.windll.shell32.ShellExecuteExW
        execute.argtypes, execute.restype = [ctypes.POINTER(ExecuteInfo)], wt.BOOL
        if not execute(ctypes.byref(process)):
            raise ctypes.WinError()
        kernel = ctypes.windll.kernel32
        kernel.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]
        kernel.GetExitCodeProcess.argtypes = [wt.HANDLE, ctypes.POINTER(wt.DWORD)]
        kernel.CloseHandle.argtypes = [wt.HANDLE]
        try:
            assert kernel.WaitForSingleObject(process.hProcess, 1800000) == 0
            code = wt.DWORD()
            assert kernel.GetExitCodeProcess(process.hProcess, ctypes.byref(code))
            assert code.value == 0, (code.value, args.results)
        finally:
            kernel.CloseHandle(process.hProcess)
        assert (args.results / "report.json").is_file()
        return
    import msilib
    assert subprocess.run(["sc.exe", "query", "OpenLocalASR"], capture_output=True).returncode == 1060, (
        "Use a VM without an existing OpenLocalASR service")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 10095))
    install = Path(os.environ["ProgramFiles"]) / ("OpenLocalASR test " + uuid.uuid4().hex[:8])
    data = args.results / "service data"
    log_number = 0
    opener = build_opener(ProxyHandler({}))

    def request(route, body=None):
        message = Request("http://127.0.0.1:10095" + route,
                          data=json.dumps(body).encode() if body is not None else None,
                          headers={"Content-Type": "application/json"})
        with opener.open(message, timeout=15) as response:
            return json.load(response)

    def health():
        deadline = time.monotonic() + 90
        while True:
            try:
                return request("/health")
            except OSError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(.5)

    def msi(action, package, *extra, data_override=True):
        nonlocal log_number
        log_number += 1
        # MSI parses PROPERTY="value", not the CRT's "PROPERTY=value" quoting.
        command = (f'msiexec.exe {action} "{package}" /qn /norestart '
                   f'/l*v! "{args.results / f"msi-{log_number}.log"}" '
                   f'INSTALLDIR="{install}" ' +
                   (f'DATADIR="{data}" ' if data_override else "") + " ".join(extra))
        result = subprocess.run(command, timeout=600)
        assert result.returncode in (0, 3010), result.returncode

    current = args.package
    installed = False
    checks = []
    try:
        msi("/i", current)
        installed = True
        health()
        assert (install / "python/python.exe").is_file()
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"SYSTEM\CurrentControlSet\Services\OpenLocalASR") as service:
            assert winreg.QueryValueEx(service, "Start")[0] == 2
            assert winreg.QueryValueEx(service, "ObjectName")[0] == "LocalSystem"
        auth = request("/v1/admin/auth/status")
        assert not auth["initialized"]
        password = "installer-fixture-password"
        request("/v1/admin/auth/setup", {"password": password, "confirmPassword": password,
                                       "setupChallenge": auth["setupChallenge"]})
        sentinel = data / "models/retained.txt"
        sentinel.parent.mkdir(exist_ok=True)
        sentinel.write_text("installer retention fixture")
        config_bytes = (data / "host.json").read_bytes()
        checks += ["install-private-runtime", "automatic-SCM-start", "HTTP-admin-setup"]
        msi("/i", current, "REINSTALL=ALL", "REINSTALLMODE=vomus")
        health()
        request("/v1/admin/auth/login", {"password": password})
        checks.append("repair-retains-authentication")
        # Give a test copy new MSI identities to exercise MajorUpgrade at the same product version.
        upgrade = args.results / "same-version-upgrade.msi"
        shutil.copy2(current, upgrade)
        database = msilib.OpenDatabase(str(upgrade), msilib.MSIDBOPEN_TRANSACT)
        view = database.OpenView("UPDATE `Property` SET `Value` = '{" + str(uuid.uuid4()).upper()
                                 + "}' WHERE `Property` = 'ProductCode'")
        view.Execute(None)
        view.Close()
        summary = database.GetSummaryInformation(1)
        summary.SetProperty(9, "{" + str(uuid.uuid4()).upper() + "}")
        summary.Persist()
        database.Commit()
        del summary, view, database
        previous_install = install
        install = install.with_name(install.name + " upgraded")
        msi("/i", upgrade, data_override=False)
        current = upgrade
        health()
        assert (install / "python/python.exe").is_file()
        assert not (previous_install / "python/python.exe").exists()
        request("/v1/admin/auth/login", {"password": password})
        assert (data / "host.json").read_bytes() == config_bytes
        assert sentinel.read_text() == "installer retention fixture"
        checks.append("relocated-same-version-major-upgrade-retains-data-config-auth")
        msi("/x", current)
        installed = False
        assert subprocess.run(["sc.exe", "query", "OpenLocalASR"], capture_output=True).returncode == 1060
        assert not (install / "python/python.exe").exists()
        assert sentinel.exists() and (data / "service.auth.sqlite3").exists()
        checks.append("uninstall-removes-service-and-program-retains-data")
        msi("/i", current)
        installed = True
        health()
        request("/v1/admin/auth/login", {"password": password})
        checks.append("reinstall-retains-authentication")
    finally:
        if installed:
            msi("/x", current)
    (args.results / "report.json").write_text(json.dumps({
        "status": "passed", "checks": checks,
        "sha256": hashlib.sha256(args.package.read_bytes()).hexdigest(),
        "recognition": "not exercised; installer lifecycle only",
    }, indent=2), encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        if "--elevated" in sys.argv and "--results" in sys.argv:
            import traceback
            target = Path(sys.argv[sys.argv.index("--results") + 1])
            (target / "elevated-error.txt").write_text(traceback.format_exc(), encoding="utf-8")
        raise
