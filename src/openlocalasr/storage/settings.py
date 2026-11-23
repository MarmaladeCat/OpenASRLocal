"""Validated desired state with atomic replacement; independent of worker readiness."""

import json
import os
import tempfile
from dataclasses import asdict
from pathlib import Path

from ..domain.deployments import Deployment


def configuration(data):
    if not isinstance(data, dict) or set(data) - {"deployments", "default"}:
        raise ValueError("config requires deployments and optional default")
    if not isinstance(data.get("deployments"), list):
        raise ValueError("deployments must be an array")
    deployments = [Deployment.parse(item) for item in data["deployments"]]
    names = [item.name for item in deployments]
    default = data.get("default", names[0] if names else "")
    if not isinstance(default, str) or len(set(names)) != len(names) or (default and default not in names):
        raise ValueError("duplicate deployments or unknown default")
    return {"deployments": [asdict(item) for item in deployments], "default": default}


class Settings:
    def __init__(self, path):
        self.path = Path(path)
        self.data = configuration(json.loads(self.path.read_text(encoding="utf-8"))) \
            if self.path.exists() else {"deployments": [], "default": ""}

    def save(self, data):
        data = configuration(data)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".config-", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(data, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
        finally:
            Path(temporary).unlink(missing_ok=True)
        self.data = data

    def public(self):
        return {"default": self.data["default"], "deployments": [
            Deployment.parse(item).public() for item in self.data["deployments"]]}
