"""只由独立 ASR 服务管理的本地推理子进程。"""

import os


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
