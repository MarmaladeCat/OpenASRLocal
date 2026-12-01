"""Windows SCM host for the same application used by native Linux and Docker."""

import argparse
import json
import logging
import logging.handlers
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

HOST_ENVIRONMENT = {"CUDA_VISIBLE_DEVICES", "HF_HOME", "MODELSCOPE_CACHE", "TORCH_HOME", "XDG_CACHE_HOME",
                    "PIP_CACHE_DIR", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "http_proxy", "https_proxy", "no_proxy",
                    "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE"}


def configuration(path):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or set(data) != {"environment"}:
        raise ValueError('service config requires an "environment" object')
    env = data["environment"]
    if not isinstance(env, dict) or any(
        not isinstance(k, str) or (not k.startswith("OPENLOCALASR_") and k not in HOST_ENVIRONMENT)
        or not isinstance(v, str) or "\0" in v for k, v in env.items()
    ):
        raise ValueError("environment requires supported service, device, cache or network string settings")
    if "OPENLOCALASR_API_KEY" in env:
        raise ValueError("remove OPENLOCALASR_API_KEY from configuration; initialize management in the browser")
    for key in ("OPENLOCALASR_DATA", "OPENLOCALASR_MODELS_DIR", "OPENLOCALASR_CONFIG",
                "OPENLOCALASR_WHEELHOUSE", "OPENLOCALASR_BINARY", "OPENLOCALASR_INFERENCE_PYTHON",
                "HF_HOME", "MODELSCOPE_CACHE", "TORCH_HOME", "XDG_CACHE_HOME", "PIP_CACHE_DIR",
                "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE"):
        if key in env and not Path(env[key]).is_absolute():
            raise ValueError(key + " must be an absolute path")
    if "OPENLOCALASR_DATA" not in env:
        raise ValueError("service config requires an absolute OPENLOCALASR_DATA")
    return env


def host(name, config):
    import servicemanager
    import win32api
    import win32job
    import win32service
    import win32serviceutil

    class Service(win32serviceutil.ServiceFramework):
        _svc_name_ = name
        _svc_display_name_ = name

        def __init__(self, args):
            super().__init__(args)
            self.stop = threading.Event()

        def SvcStop(self):
            self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING, waitHint=120000)
            self.stop.set()

        SvcShutdown = SvcStop

        def SvcRun(self):
            job = None
            try:
                self.ReportServiceStatus(win32service.SERVICE_START_PENDING, waitHint=30000)
                os.environ.update(configuration(config))
                wheelhouse = Path(sys.executable).resolve().parent.parent / "wheels"
                if wheelhouse.is_dir():
                    os.environ.setdefault("OPENLOCALASR_WHEELHOUSE", str(wheelhouse))
                root = Path(os.environ["OPENLOCALASR_DATA"])
                root.mkdir(parents=True, exist_ok=True)
                os.chdir(root)
                handler = logging.handlers.RotatingFileHandler(
                    root / "service.log", maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8")
                logging.basicConfig(level=logging.INFO, handlers=[handler], force=True,
                                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
                # Windows closes the job on process death, also terminating every worker/installer.
                job = win32job.CreateJobObject(None, "")
                limits = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
                limits["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
                win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, limits)
                win32job.AssignProcessToJobObject(job, win32api.GetCurrentProcess())
                from openlocalasr.api.server import main

                def ready():
                    if not self.stop.is_set():
                        self.ReportServiceStatus(win32service.SERVICE_RUNNING)
                    logging.info("HTTP listener started; model readiness is reported by /v1/service")

                main(stop_event=self.stop, started=ready)
                logging.info("Service cleanup completed")
                self.ReportServiceStatus(win32service.SERVICE_STOPPED)
            except BaseException:
                logging.exception("Service failed")
                self.ReportServiceStatus(win32service.SERVICE_STOPPED, win32ExitCode=1066, svcExitCode=1)
            finally:
                logging.shutdown()
                # Keep the job alive until the SCM dispatcher returns and this process exits.
                self.job = job

    servicemanager.Initialize()
    servicemanager.PrepareToHostSingle(Service)
    servicemanager.StartServiceCtrlDispatcher()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("install", "start", "stop", "restart", "status", "remove", "run"))
    parser.add_argument("--name", default="OpenLocalASR")
    parser.add_argument("--config", type=Path)
    args = parser.parse_args()
    if os.name != "nt":
        parser.error("Windows service management requires Windows")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,79}", args.name):
        parser.error("invalid service name")
    import win32service
    import win32serviceutil

    if args.action in {"install", "run"} and args.config is None:
        parser.error("--config is required")
    if args.action == "run":
        host(args.name, args.config)
    elif args.action == "install":
        configuration(args.config)
        command = subprocess.list2cmdline([sys.executable, "-m", __spec__.name, "run",
                                          "--name", args.name, "--config", str(args.config.absolute())])
        for operation in (
            ["sc.exe", "create", args.name, "binPath=", command, "start=", "auto",
             "DisplayName=", args.name],
            ["sc.exe", "description", args.name,
             "OpenLocalASR HTTP/WS recognition and web administration"],
        ):
            # sc.exe emits the Windows ANSI code page even under Python UTF-8 mode.
            result = subprocess.run(operation, capture_output=True, text=True,
                                    encoding="mbcs", errors="replace")
            print(result.stdout, end="")
            print(result.stderr, end="", file=sys.stderr)
            result.check_returncode()
    elif args.action == "status":
        print(json.dumps({"name": args.name, "state": win32serviceutil.QueryServiceStatus(args.name)[1]}))
    else:
        if args.action in {"stop", "restart", "remove"}:
            if win32serviceutil.QueryServiceStatus(args.name)[1] != win32service.SERVICE_STOPPED:
                win32serviceutil.StopService(args.name)
                win32serviceutil.WaitForServiceStatus(args.name, win32service.SERVICE_STOPPED, 120)
        if args.action in {"start", "restart"}:
            win32serviceutil.StartService(args.name)
            deadline = time.monotonic() + 60
            while True:
                status = win32serviceutil.QueryServiceStatus(args.name)
                if status[1] == win32service.SERVICE_RUNNING:
                    break
                if status[1] == win32service.SERVICE_STOPPED:
                    raise RuntimeError(f"Service startup failed (Windows={status[3]}, service={status[4]}); inspect service.log")
                if time.monotonic() >= deadline:
                    raise TimeoutError("Service did not start within 60 seconds")
                time.sleep(.2)
        if args.action == "remove":
            win32serviceutil.RemoveService(args.name)


if __name__ == "__main__":
    main()
