"""标点运行时生命周期与本机 RPC；下载完成后可自动启动，无需重启整个应用。"""

import http.client
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from ..application.environments import Environments
from ..application.runtime_prefix import isolated_env, record_for, verify_record
from ..foundation.paths import data_directory, models_directory


class PunctuationRuntime:
    def __init__(self):
        self.lock = threading.Lock()
        self.child = None
        self.state = "missing"
        self.error = ""
        self.closed = False
        self.failed_binding = None
        self.port = int(os.environ.get("OPENLOCALASR_PUNCTUATION_PORT", "10097"))

    def model_directory(self):
        root = models_directory()
        return Path(root) / "funasr_ct_punc"

    def ensure(self):
        with self.lock:
            if self.closed or self.state == "loading":
                return
            if self.state == "error" and self.failed_binding == self.binding():
                return
            if self.child is not None:
                if self.child.poll() is None:
                    return
                self.state, self.error = "error", "标点进程已退出，请查看日志并重启后端"
                return
            model = self.model_directory()
            if not (model / "model.pt").is_file() or not (model / "config.yaml").is_file():
                self.state = "missing"
                return
            self.state, self.error = "loading", ""
            self.failed_binding = self.binding()
            thread = threading.Thread(target=self._start, args=(model,), daemon=True)
            thread.start()

    def binding(self):
        environments = Environments(data_directory() / "runtimes")
        for backend in ("cpu", "cuda"):
            name = environments.binding("funasr_ct_punc", backend)
            if name:
                try:
                    return name, (environments.root / name / "runtime.json").stat().st_mtime_ns
                except OSError:
                    return name, None
        return None

    def _start(self, model):
        try:
            env = isolated_env()
            env.update(CUDA_VISIBLE_DEVICES="", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
            environments = Environments(data_directory() / "runtimes")
            name = environments.automatic(model.name, "funasr", "cpu")
            if name:
                python = environments.resolve(name, "funasr", ("cpu",), model.name)
                directory = environments.root / name
                verify_record(directory, record_for(directory))
            else:
                python = os.environ.get("OPENLOCALASR_INFERENCE_PYTHON", sys.executable)
            with self.lock:
                if self.closed:
                    return
                self.child = subprocess.Popen(
                    [
                        python, "-I", "-B", str(Path(__file__).with_name("punctuation_worker.py")),
                        "--model-dir",
                        str(model),
                        "--port",
                        str(self.port),
                    ],
                    env=env,
                )
                child = self.child
            deadline = time.monotonic() + 120
            while time.monotonic() < deadline and child.poll() is None:
                try:
                    health = self.request("GET")
                    if health.get("pid") == child.pid and health.get("status") == "ready":
                        with self.lock:
                            self.state = "ready"
                        return
                except (OSError, ValueError, http.client.HTTPException):
                    pass
                time.sleep(0.25)
            raise RuntimeError("标点模型启动失败，请执行 scripts/prepare-funasr.sh 并查看日志")
        except Exception as error:
            with self.lock:
                self.state, self.error = "error", str(error)

    def request(self, method, text=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            connection.request(
                method,
                "/",
                json.dumps({"text": text}) if text is not None else None,
                {"Content-Type": "application/json"},
            )
            response = connection.getresponse()
            result = json.loads(response.read())
            if response.status != 200:
                raise ValueError("标点推理失败")
            return result
        finally:
            connection.close()

    def punctuate(self, text):
        self.ensure()
        if self.state != "ready":
            return None
        try:
            return self.request("POST", text)["text"]
        except (OSError, ValueError, KeyError, http.client.HTTPException):
            return None

    def status(self):
        self.ensure()
        with self.lock:
            return {"state": self.state, "engine": "funasr-ct", "error": self.error}

    def close(self):
        with self.lock:
            self.closed = True
            child = self.child
        if child and child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


funasr_punctuation = PunctuationRuntime()
