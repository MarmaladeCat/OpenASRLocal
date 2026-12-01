"""Online metadata-only acceptance; does not establish engine installation/inference."""

import argparse
import json
import time
from pathlib import Path
from urllib.request import build_opener

from openlocalasr.application.download_target import download_target
from openlocalasr.entrypoints.dependency_inventory import resolve_wheels


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--product-wheel", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--engine", required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--torch-source", default="")
    parser.add_argument("--target", choices=("windows-amd64", "linux-amd64", "linux-arm64"))
    parser.add_argument("--runs", type=int, default=2)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    opener = build_opener()
    samples = []
    settings = {"index_url": "https://pypi.org/simple", "torch_index": args.torch_source, "proxy": ""}
    if args.target:
        settings["target"] = download_target(args.target)
    for number in range(args.runs):
        started = time.monotonic()
        sample = {"requests": 0, "received_bytes": 0}

        class Response:
            def __init__(self, response):
                self.response = response

            def __getattr__(self, name):
                return getattr(self.response, name)

            def read(self, *args):
                data = self.response.read(*args)
                sample["received_bytes"] += len(data)
                return data

            def __enter__(self):
                return self

            def __exit__(self, *args):
                self.response.close()

        def request(*args, **kwargs):
            sample["requests"] += 1
            return Response(opener.open(*args, **kwargs))

        def progress(**item):
            with (args.output / "events.jsonl").open("a") as stream:
                stream.write(json.dumps({"run": number, **item}) + "\n")

        try:
            files = resolve_wheels(args.output / "cache",
                {"engine": args.engine, "device": args.device, "constraints": [], "requirements": []},
                args.product_wheel, settings, request, progress)
            sample.update(status="passed", files=len(files),
                          dependency_bytes=sum(item["bytes"] for item in files))
            (args.output / "inventory.json").write_text(json.dumps(files, indent=2))
        except Exception as error:
            sample.update(status="failed", error=type(error).__name__ + ": " + str(error))
        sample["seconds"] = time.monotonic() - started
        samples.append(sample)
        (args.output / "report.json").write_text(json.dumps({
            "engine": args.engine, "device": args.device, "target": settings.get("target"), "samples": samples,
            "scope": "Dependency metadata only; installation and inference are not tested.",
        }, indent=2))
        print(json.dumps(sample), flush=True)
        if sample["status"] == "failed":
            raise SystemExit(1)


if __name__ == "__main__":
    main()
