"""Exercise the management download path against a mirror that rejects urllib's default agent."""

import errno
import hashlib
import socket
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, build_opener

from openlocalasr import __version__
from openlocalasr.domain.model_registry import ASSETS
from openlocalasr.foundation.download_errors import download_error_message
from openlocalasr.storage.model_catalog import ModelDownloads

RESULTS = Path(__file__).resolve().parents[1] / "test-results"


class TransportTests(unittest.TestCase):
    def test_direct_management_download_and_custom_opener_keep_agent_after_redirect(self):
        content = b"pinned download fixture"
        agents = []

        class Mirror(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                agents.append(self.headers.get("User-Agent"))
                if self.headers.get("User-Agent") != "OpenLocalASR/" + __version__:
                    self.send_response(403)
                    self.end_headers()
                elif "/resolve/" in self.path:
                    self.send_response(307)
                    self.send_header("Location", "/cache?signature=private")
                    self.end_headers()
                else:
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(content)

        server = ThreadingHTTPServer(("127.0.0.1", 0), Mirror)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            for custom in (False, True):
                with self.subTest(custom=custom), tempfile.TemporaryDirectory(dir=RESULTS) as tmp:
                    options = {"opener": build_opener(ProxyHandler({})).open} if custom else {}
                    manager = ModelDownloads(tmp, hf_endpoint=f"http://127.0.0.1:{server.server_port}", **options)
                    name = "qwen3_asr_0_6b"
                    lock = {**ASSETS[name], "files": {
                        "config.json": [len(content), hashlib.sha256(content).hexdigest()]}}
                    manager.jobs[name] = {}
                    with patch.dict(ASSETS, {name: lock}), patch.dict("sys.modules", {"huggingface_hub": None}):
                        manager._download(name)
                    self.assertEqual(manager.jobs[name]["state"], "ready", manager.jobs[name])
                    self.assertEqual((Path(tmp) / name / "config.json").read_bytes(), content)
            self.assertEqual(agents, ["OpenLocalASR/" + __version__] * 4)
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def test_upstream_http_error_is_actionable_without_signed_url_and_cleans_staging(self):
        secret = "https://user:password@example.invalid/file?signature=private"
        def rejected(request, **kwargs):
            raise HTTPError(secret, 403, "secret response", {}, None)
        with tempfile.TemporaryDirectory(dir=RESULTS) as tmp:
            manager = ModelDownloads(tmp, rejected)
            name = "whisper_small"
            manager.jobs[name] = {}
            manager._download(name)
            self.assertEqual(manager.jobs[name]["state"], "error")
            message = manager.jobs[name]["error"]
            self.assertIn("HTTP 403", message)
            for value in ("password", "signature", "private", "secret", "example.invalid"):
                self.assertNotIn(value, message)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_network_disk_and_permission_errors_do_not_echo_sensitive_details(self):
        for error, expected in [
            (URLError(socket.gaierror("private DNS detail")), "DNS"),
            (URLError(TimeoutError("private URL")), "timed out"),
            (OSError(errno.ENOSPC, "private path"), "disk space"),
            (PermissionError("private path"), "permissions"),
        ]:
            message = download_error_message(error)
            self.assertIn(expected, message)
            self.assertNotIn("private", message)
