"""OpenLocalASR 的独立 FunASR 标点进程。"""

import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-dir", required=True)
    parser.add_argument("--port", type=int, required=True)
    args = parser.parse_args()
    import torch
    from funasr import AutoModel

    torch.set_num_threads(2)
    model = AutoModel(
        model=args.model_dir, device="cpu", ncpu=2, disable_update=True, trust_remote_code=False
    )
    model.generate(input="预热标点模型", disable_pbar=True)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def send_json(self, value, code=200):
            body = json.dumps(value, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            self.send_json({"status": "ready", "pid": os.getpid()})

        def do_POST(self):
            try:
                length = int(self.headers.get("Content-Length", 0))
                if not 0 < length <= 1024 * 1024:
                    raise ValueError("invalid request size")
                text = json.loads(self.rfile.read(length)).get("text", "")
                if not isinstance(text, str) or len(text) > 16000:
                    raise ValueError("invalid text")
                result = model.generate(input=text, disable_pbar=True)
                self.send_json({"text": result[0]["text"] if result else text})
            except Exception as error:
                self.send_json({"error": str(error)}, 500)

    print("[punctuation] FunASR CT-Transformer ready", flush=True)
    HTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
