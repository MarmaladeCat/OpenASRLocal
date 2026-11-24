import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from openlocalasr.application.models import ModelManager, Replica
from openlocalasr.runtimes.devices import select_devices


class DevicesTests(unittest.IsolatedAsyncioTestCase):
    def test_visibility_order_duplicates_and_empty_set(self):
        cards = ["GPU-b", "GPU-a"]
        self.assertEqual(select_devices("single", cards), cards[:1])
        self.assertEqual(select_devices("all", cards), cards)
        self.assertEqual(select_devices("GPU-a,0", cards), cards[::-1])
        self.assertEqual(select_devices("cpu", []), ["cpu"])
        for spec, visible in [("1,GPU-a", cards), ("2", cards), ("all", []), ("", cards)]:
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                select_devices(spec, visible)

    async def test_sessions_pin_replicas_and_block_model_switch(self):
        with tempfile.TemporaryDirectory() as root:
            name = "funasr_sensevoice_small"
            model = Path(root, name)
            model.mkdir()
            for f in ("model.pt", "config.yaml"):
                (model / f).touch()
            mgr = ModelManager(root, "unused", "all")
            mgr.active, mgr.state = name, "ready"
            mgr.replicas = [
                Replica(Mock(returncode=None), port, card)
                for port, card in [(1234, "GPU-a"), (5678, "GPU-b")]
            ]
            async with mgr.acquire(name) as first, mgr.acquire(name) as second:
                self.assertNotEqual(first, second)
                with self.assertRaises(RuntimeError):
                    await mgr.start(name)
                with self.assertRaises(ValueError):
                    async with mgr.acquire("funasr_paraformer_en"):
                        self.fail("Inactive model accepted")
            self.assertEqual(mgr.sessions, 0)
            self.assertEqual([r.sessions for r in mgr.replicas], [0, 0])
            mgr.replicas[1].child.returncode = 1
            self.assertEqual(mgr.status()["status"], "error")
