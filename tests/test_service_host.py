"""Supervisor startup failures and stop requests use the normal application cleanup."""

import asyncio
import json
import os
import socket
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from openlocalasr.api.server import main
from openlocalasr.entrypoints.windows_service import configuration

ROOT = Path(__file__).resolve().parents[1] / "test-results"


class HostTests(unittest.TestCase):
    def test_host_config_requires_explicit_key_and_absolute_paths(self):
        ROOT.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            path = Path(temporary) / "host.json"
            env = {"OPENLOCALASR_API_KEY": "fixture", "OPENLOCALASR_DATA": temporary,
                   "CUDA_VISIBLE_DEVICES": "1,0", "HTTPS_PROXY": "http://127.0.0.1:8080"}
            path.write_text(json.dumps({"environment": env}), encoding="utf-8")
            self.assertEqual(configuration(path), env)
            for invalid in ({}, {"environment": []}, {"environment": {**env, "PATH": "x"}},
                            {"environment": {**env, "OPENLOCALASR_DATA": "relative"}},
                            {"environment": {**env, "OPENLOCALASR_API_KEY": ""}}):
                path.write_text(json.dumps(invalid), encoding="utf-8")
                with self.assertRaises(ValueError):
                    configuration(path)

    def test_supervised_stop_and_bind_failure_both_clean_up(self):
        ROOT.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            for occupied in (False, True):
                with self.subTest(occupied=occupied), socket.socket() as sock:
                    sock.bind(("127.0.0.1", 0))
                    if occupied:
                        sock.listen()
                    port = sock.getsockname()[1]
                    if not occupied:
                        sock.close()
                    stop = threading.Event()
                    ready = []

                    def started():
                        ready.append(True)
                        stop.set()

                    with patch.dict(os.environ, {"OPENLOCALASR_DATA": temporary,
                         "OPENLOCALASR_CONFIG": str(Path(temporary) / "service.json"),
                         "OPENLOCALASR_PORT": str(port), "OPENLOCALASR_MODEL": "",
                         "OPENLOCALASR_HOST": "127.0.0.1", "OPENLOCALASR_API_KEY": "fixture"}), \
                            patch("openlocalasr.application.service.ServiceManager.close", new_callable=AsyncMock) as close:
                        if occupied:
                            with self.assertRaises(OSError):
                                main(stop, started)
                            self.assertFalse(ready)
                        else:
                            main(stop, started)
                            self.assertTrue(ready)
                        self.assertEqual(close.await_count, 1)
        # main creates and closes its own loop, also when called from an SCM callback thread.
        asyncio.set_event_loop(None)
