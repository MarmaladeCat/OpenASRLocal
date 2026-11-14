import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openlocalasr.entrypoints.data import prepare
from openlocalasr.foundation.paths import data_directory, models_directory


class DataPathsTests(unittest.TestCase):
    def test_defaults_overrides_and_transactional_migration(self):
        results = Path(__file__).resolve().parents[1] / "test-results"
        with tempfile.TemporaryDirectory(dir=results) as temporary:
            root = Path(temporary)
            with patch.dict(os.environ, {"OPENASR_DATA_ROOT": str(root / "OpenASR")}, clear=True):
                target = data_directory()
                self.assertEqual(target, root / "OpenASR/localasr")
                self.assertEqual(models_directory(), target / "models")
                source = root / "legacy"
                (source / "models").mkdir(parents=True)
                (source / "models/fixture.bin").write_bytes(b"model fixture")
                with patch("openlocalasr.entrypoints.data.shutil.copytree", side_effect=OSError("interrupted")):
                    with self.assertRaises(OSError):
                        prepare(target, source)
                self.assertFalse(target.exists())
                prepare(target, source)
                self.assertEqual((target / "models/fixture.bin").read_bytes(), b"model fixture")
                (target / "models/fixture.bin").write_bytes(b"new")
                prepare(target, source)
                self.assertEqual((target / "models/fixture.bin").read_bytes(), b"new")
                self.assertEqual((source / "models/fixture.bin").read_bytes(), b"model fixture")
