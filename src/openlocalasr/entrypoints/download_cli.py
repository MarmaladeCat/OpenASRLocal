"""复用应用的下载器，在项目目录内准备模型。"""

import argparse
import time
from pathlib import Path

from ..domain.model_registry import DEFAULT_MODEL
from ..foundation.paths import configure_caches, models_directory
from ..storage.model_catalog import ModelDownloads


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name", nargs="?", default=DEFAULT_MODEL)
    parser.add_argument("--models-dir", type=Path, default=models_directory())
    args = parser.parse_args()
    configure_caches()
    manager = ModelDownloads(args.models_dir)
    job = manager.start(args.name)
    if job["state"] == "ready":
        print("[model] already installed:", args.name)
        return
    previous = None
    while True:
        with manager.lock:
            job = dict(manager.jobs[args.name])
        progress = (job["state"], job["received"] // (10 * 1024 * 1024))
        if previous != progress:
            print(
                "[model]",
                args.name,
                job["state"],
                "%d MiB" % (job["received"] // 1024**2),
                flush=True,
            )
            previous = progress
        if job["state"] == "ready":
            return
        if job["state"] == "error":
            raise SystemExit(job["error"])
        time.sleep(0.5)


if __name__ == "__main__":
    main()
