"""Refresh built-in file metadata from upstream without downloading model weights."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

def main():
    from openlocalasr.domain.model_registry import ASSETS, BUILTINS
    from openlocalasr.storage.model_inventory import resolve_inventory

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = {}
    for spec in BUILTINS:
        if spec.name in ASSETS:
            continue
        result[spec.name] = resolve_inventory(spec, refresh=True)
        print(spec.name, result[spec.name]["download_bytes"], flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
