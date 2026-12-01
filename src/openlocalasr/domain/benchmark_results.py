"""One authored corpus record for both settings and the standalone downloader."""

import json
from pathlib import Path


def reference_results():
    return json.loads(Path(__file__).with_name("benchmark_reference.json").read_text(encoding="utf-8"))


def model_result(name, reference=None):
    reference = reference if reference is not None else reference_results()
    row = next((row for row in reference["asr"] if row[0] == name), None)
    return dict(zip(reference["columns"], row)) if row else None
