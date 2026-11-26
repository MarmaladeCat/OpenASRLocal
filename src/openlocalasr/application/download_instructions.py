"""Shell-quoted download recipes; complex sources use the product downloader."""

import shlex
import subprocess
from pathlib import Path
from urllib.parse import quote

from ..domain.model_registry import ASSETS, CHECKPOINTS


def instructions(spec, root, endpoint="https://huggingface.co"):
    directory = str(Path(root) / spec.name)
    commands = []

    def add(tool, argv):
        commands.append({"tool": tool, "posix": shlex.join(argv),
                         "powershell": " ".join("'" + str(arg).replace("'", "''") + "'" for arg in argv),
                         "cmd": subprocess.list2cmdline(argv)})
        commands[-1]["powershell"] = "& " + commands[-1]["powershell"]

    add("openlocalasr-downloader", ["openlocalasr-downloader", "model", spec.name,
                                   "--models-dir", str(root), "--hf-endpoint", endpoint])
    files = spec.files
    if spec.name in ASSETS:
        files = tuple(ASSETS[spec.name]["files"])
    elif spec.runtime in CHECKPOINTS:
        files = (*CHECKPOINTS[spec.runtime].files, "model.safetensors")
    if spec.source == "huggingface" or spec.name in ASSETS or spec.runtime in CHECKPOINTS:
        add("hf download", ["hf", "download", spec.repository, *files, "--revision", spec.revision,
                            "--local-dir", directory])
        commands[-1]["posix"] = "HF_ENDPOINT=" + shlex.quote(endpoint) + " " + commands[-1]["posix"]
        commands[-1]["powershell"] = "$env:HF_ENDPOINT='" + endpoint.replace("'", "''") + "'; " + commands[-1]["powershell"]
        commands[-1]["cmd"] = 'set "HF_ENDPOINT=' + endpoint + '" && ' + commands[-1]["cmd"]
        # One command per file; curl creates parent directories, wget does likewise.
        for file in files:
            url = f"{endpoint}/{spec.repository}/resolve/{spec.revision}/{quote(file, safe='/')}"
            add("curl", ["curl", "--fail", "--location", "--create-dirs", "--output",
                         str(Path(directory) / file), url])
            add("wget", ["wget", "--force-directories", "--no-host-directories",
                         "--cut-dirs", str(len(spec.repository.split("/")) + 2),
                         "--directory-prefix", directory, url])
    return {"model": spec.name, "directory": directory, "repository": spec.repository,
            "revision": spec.revision, "commands": commands,
            "note": "Run all commands for the selected tool. The product downloader verifies upstream hashes. "
                    "Manual downloads are detected by required files; use Refresh after completion. "
                    "Git clone alone may leave LFS pointers and does not select the pinned revision."}
