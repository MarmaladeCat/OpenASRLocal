import unittest

from openlocalasr.runtimes.devices import select_devices


class DevicesTests(unittest.TestCase):
    def test_visibility_order_duplicates_and_empty_set(self):
        cards = ["GPU-b", "GPU-a"]
        self.assertEqual(select_devices("single", cards), cards[:1])
        self.assertEqual(select_devices("all", cards), cards)
        self.assertEqual(select_devices("GPU-a,0", cards), cards[::-1])
        self.assertEqual(select_devices("cpu", []), ["cpu"])
        for spec, visible in [("1,GPU-a", cards), ("2", cards), ("all", []), ("", cards)]:
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                select_devices(spec, visible)
