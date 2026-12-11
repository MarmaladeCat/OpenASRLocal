"""Opt-in real HTTP diagnostics: metadata/HEAD and 32 archive bytes, never weights."""

import argparse
import asyncio
import hashlib
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from openlocalasr import __version__
from openlocalasr.api.downloader import network_settings
from openlocalasr.application.download_sources import HF_SOURCES
from openlocalasr.application.source_latency import SourceLatency
from openlocalasr.domain.model_registry import load_catalog
from openlocalasr.storage.model_inventory import pinned_inventory, wenet_inventory, wenet_url


async def main(output):
    output.mkdir(parents=True, exist_ok=True)
    result = {"scope": "real direct backend HTTP; no weights, full archive, installation or inference"}
    for group in ("pypi", "hf"):
        result[group] = await SourceLatency().measure(group, network_settings({}))
    opener = build_opener(ProxyHandler({}))
    opener.addheaders = [("User-Agent", "OpenLocalASR/" + __version__)]
    catalog = load_catalog(output / "unused-model-directory")
    record = wenet_inventory(catalog["librispeech_u2pp_conformer_libtorch"], opener.open)
    result["wenet"] = record
    url = wenet_url(record["files"][0])
    with opener.open(Request(url, method="HEAD"), timeout=15) as response:
        result["wenet_head"] = {"status": response.status, "content_length": response.headers.get("Content-Length"),
                                "host": urlsplit(response.url).hostname}
    with opener.open(Request(url, headers={"Range": "bytes=0-31"}), timeout=15) as response:
        data = response.read(32)
        result["wenet_range"] = {"status": response.status, "content_range": response.headers.get("Content-Range"),
                                 "received_bytes": len(data), "gzip_header": data[:2] == b"\x1f\x8b"}
    spec = catalog["whisper_small"]
    config = next(file for file in pinned_inventory(spec)["files"] if file["path"] == "config.json")
    result["hf_small_config"] = {}
    for key, (_, _, endpoint) in HF_SOURCES.items():
        try:
            url = f"{endpoint}/{spec.repository}/resolve/{spec.revision}/config.json"
            with opener.open(url, timeout=8) as response:
                data = response.read(65537)
            digest = (hashlib.sha256(data).hexdigest() if config["algorithm"] == "sha256" else
                      hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest())
            result["hf_small_config"][key] = {"bytes": len(data), "revision": spec.revision,
                                             "matches_pinned_hash": digest == config["digest"]}
        except Exception as error:
            result["hf_small_config"][key] = {"error_type": type(error).__name__,
                                             "http_status": getattr(error, "code", None)}
    (output / "real-http.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    asyncio.run(main(parser.parse_args().output))
