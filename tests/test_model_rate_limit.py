"""Rate limiting must not discard preceding verified files or hammer the upstream."""

import hashlib
import io
import tempfile
import threading
import unittest
from collections import Counter
from email.utils import formatdate
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from openlocalasr.domain.model_registry import ASSETS
from openlocalasr.foundation.model_http import MAX_RETRIES, open_model_url, retry_delay
from openlocalasr.storage.model_catalog import ModelDownloads
from openlocalasr.storage.model_inventory import pinned_inventory

RESULTS = Path(__file__).resolve().parents[1] / "test-results"


class RateLimitTests(unittest.TestCase):
    def test_retry_after_dates_invalid_values_and_budget(self):
        self.assertEqual(retry_delay("12", 0, 1000), 12)
        self.assertEqual(retry_delay(formatdate(1020, usegmt=True), 0, 1000), 20)
        self.assertEqual(retry_delay("0", 0, 1000), 1)
        for invalid in ("bad", "-5", "nan", "inf", None):
            self.assertEqual(retry_delay(invalid, 1, 1000), 10)
        for code, headers in [(403, {}), (429, {"Retry-After": "301"})]:
            response = io.BytesIO(b"secret response")
            failure = HTTPError("https://example.invalid/?secret=x", code, "secret", headers, response)
            opener = Mock(side_effect=failure)
            with patch("openlocalasr.foundation.model_http.time.sleep") as sleep:
                with self.assertRaises(HTTPError):
                    open_model_url(opener, "https://example.invalid/file")
                opener.assert_called_once()
                sleep.assert_not_called()
                self.assertTrue(response.closed)

    def test_retry_count_is_bounded_and_all_error_responses_close(self):
        errors = []
        def reject(request, **kwargs):
            body = io.BytesIO(b"private")
            errors.append(body)
            raise HTTPError(request.full_url, 429, "private", {}, body)
        with patch("openlocalasr.foundation.model_http.time.sleep") as sleep:
            with self.assertRaises(HTTPError):
                open_model_url(reject, "https://example.invalid/file")
            self.assertEqual(len(errors), MAX_RETRIES + 1)
            self.assertEqual([c.args[0] for c in sleep.call_args_list], [5, 10, 20, 40, 60])
            self.assertTrue(all(body.closed for body in errors))

    def test_last_file_429_keeps_prior_file_and_resumes_with_progress(self):
        counts = Counter()
        content = b"verified model file fixture"

        class Mirror(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                filename = self.path.rsplit("/", 1)[-1]
                counts[filename] += 1
                if filename == "multilingual.tiktoken" and counts[filename] < 3:
                    self.send_response(429)
                    self.send_header("Retry-After", "2")
                    self.end_headers()
                else:
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(content)

        server = ThreadingHTTPServer(("127.0.0.1", 0), Mirror)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            RESULTS.mkdir(exist_ok=True)
            with tempfile.TemporaryDirectory(dir=RESULTS) as tmp:
                name = "fun_asr_nano"
                lock = {**ASSETS[name], "files": {
                    file: [len(content), hashlib.sha256(content).hexdigest()]
                    for file in ("model.pt", "multilingual.tiktoken")}}
                manager = ModelDownloads(tmp, hf_endpoint=f"http://127.0.0.1:{server.server_port}")
                updates = []
                original = manager._update
                def record(model, **values):
                    original(model, **values)
                    updates.append(dict(manager.jobs[model]))
                manager._update = record
                manager.jobs[name] = {}
                with patch.dict(ASSETS, {name: lock}), patch("openlocalasr.storage.model_catalog.valid_weights", return_value=True):
                    manager.inventories[name] = pinned_inventory(manager.catalog[name])
                    with patch("openlocalasr.foundation.model_http.time.sleep") as sleep:
                        manager._download(name)
                        self.assertEqual([c.args[0] for c in sleep.call_args_list], [2, 2])
                self.assertEqual(manager.jobs[name]["state"], "ready", manager.jobs[name])
                self.assertEqual(counts, {"model.pt": 1, "multilingual.tiktoken": 3})
                waiting = [u for u in updates if u.get("state") == "retrying"]
                self.assertEqual(len(waiting), 2)
                self.assertTrue(all(u["received"] == len(content) for u in waiting))
                self.assertEqual((Path(tmp) / name / "model.pt").read_bytes(), content)
                self.assertEqual((Path(tmp) / name / "multilingual.tiktoken").read_bytes(), content)
        finally:
            server.shutdown()
            server.server_close()
            thread.join()
