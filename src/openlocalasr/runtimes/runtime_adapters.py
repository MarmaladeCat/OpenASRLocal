"""只由独立 ASR 服务管理的本地推理子进程。"""

import os
import sys
from pathlib import Path

from ..domain.model_registry import ASSETS, CHECKPOINTS


class PythonRuntime:
    def __init__(self, engine):
        self.engine = engine

    def command(self, directory, model_file, port, binary, context=""):
        return [
            os.environ.get("OPENLOCALASR_INFERENCE_PYTHON", sys.executable),
            "-m",
            "openlocalasr.runtimes.sensevoice_server",
            "--engine",
            self.engine,
            "--port",
            str(port),
            "--model_dir",
            directory,
            "--threads",
            os.environ.get("WENET_CORE_NUMBER", "4"),
        ]

    def environment(self):
        env = dict(os.environ)
        env.pop("LD_LIBRARY_PATH", None)
        env["PYTHONPATH"] = (
            str(Path(__file__).resolve().parents[2]) + os.pathsep + env.get("PYTHONPATH", "")
        )
        return env


class LibTorchRuntime:
    def command(self, directory, model_file, port, binary, context=""):
        args = [
            binary,
            "--port",
            str(port),
            "--chunk_size",
            os.environ.get("WENET_CHUNK_SIZE", "16"),
            "--core_number",
            os.environ.get("WENET_CORE_NUMBER", "4"),
            "--ctc_weight",
            os.environ.get("WENET_CTC_WEIGHT", "0.3"),
            "--reverse_weight",
            os.environ.get("WENET_REVERSE_WEIGHT", "0.3"),
            "--model_path",
            os.path.join(directory, model_file),
            "--unit_path",
            os.path.join(directory, "units.txt"),
        ]
        if context:
            args += [
                "--context_path",
                context,
                "--context_score",
                os.environ.get("WENET_CONTEXT_SCORE", "3.0"),
            ]
        return args

    def environment(self):
        return dict(os.environ)


RUNTIMES = {
    **{engine: PythonRuntime(engine) for engine in CHECKPOINTS},
    **{engine: PythonRuntime(engine) for engine in ASSETS},
    "funasr": PythonRuntime("funasr"),
    "python": PythonRuntime("sensevoice"),
    "libtorch": LibTorchRuntime(),
}
