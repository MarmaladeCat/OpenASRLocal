"""Exercise the installed CT model through the product's lazy punctuation runtime."""

import json
import re
import time

from openlocalasr.processing.punctuator import punctuate
from openlocalasr.runtimes.punctuation_runtime import funasr_punctuation


def main():
    try:
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            state = funasr_punctuation.status()
            if state["state"] == "ready":
                break
            if state["state"] != "loading":
                raise RuntimeError(state)
            time.sleep(0.25)
        else:
            raise TimeoutError("CT model did not become ready")
        text = "今天天气很好我们一起去公园散步吧"
        result = punctuate(text, engine="auto")
        if (
            result["engine"] != "funasr-ct"
            or not re.search(r"[，。？！]", result["text"])
            or re.sub(r"[，。？！]", "", result["text"]) != text
        ):
            raise AssertionError(result)
        print(json.dumps(result, ensure_ascii=False))
    finally:
        funasr_punctuation.close()


if __name__ == "__main__":
    main()
