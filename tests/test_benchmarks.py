"""Probe semantics and exact historical metric provenance, without model accuracy claims."""

import asyncio
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from openlocalasr.application.benchmark import measure, workload
from openlocalasr.domain.model_registry import BUILTINS


class BenchmarkTests(unittest.IsolatedAsyncioTestCase):
    async def test_warmup_excluded_from_measurements_and_failure_visible(self):
        replica = SimpleNamespace(device='cpu')
        idle = AsyncMock()
        with patch('openlocalasr.application.benchmark.infer', AsyncMock(side_effect=[10, .3, .6, .9])) as inference:
            await measure(replica, 2, idle)
        self.assertEqual(inference.await_count, 4)
        self.assertEqual(idle.await_count, 4)
        self.assertEqual(replica.benchmark['median_seconds'], .6)
        self.assertAlmostEqual(replica.benchmark['rtf'], .2)
        self.assertEqual(replica.benchmark['speed_factor'], 5)
        self.assertEqual(replica.benchmark['kind'], 'synthetic_audio')
        with patch('openlocalasr.application.benchmark.infer', AsyncMock(side_effect=RuntimeError('fixture failure'))):
            with self.assertRaises(RuntimeError):
                await measure(replica, 2, idle)
        self.assertEqual(replica.benchmark['status'], 'error')
        self.assertNotIn('median_seconds', replica.benchmark)
        with patch('openlocalasr.application.benchmark.infer', AsyncMock(side_effect=asyncio.CancelledError)):
            with self.assertRaises(asyncio.CancelledError):
                await measure(replica, 2, idle)
        self.assertEqual(replica.benchmark['status'], 'cancelled')

    def test_reference_results_match_original_report_and_keep_distinct_qwen_ids(self):
        root = Path(__file__).resolve().parents[1]
        original = json.loads((root / 'docs/fleurs-200/metrics.json').read_text(encoding='utf-8'))
        reference = json.loads((root / 'src/openlocalasr/domain/benchmark_reference.json').read_text(encoding='utf-8'))
        self.assertEqual(reference['manifest_sha256'], original['manifest_sha256'])
        for key in ('date', 'online_date', 'hardware'):
            self.assertEqual(reference[key], original[key])
        self.assertNotEqual(reference['date'], reference['online_date'])
        self.assertTrue(reference['hardware']['en'])
        self.assertTrue(reference['hardware']['zh'])
        for group in ('asr', 'online'):
            self.assertEqual(len(reference[group]), len(original[group]))
            for row, source in zip(reference[group], original[group]):
                self.assertEqual(dict(zip(reference['columns'], row)), {key:source[key] for key in reference['columns']})
        ids = [row[0] for row in reference['asr']]
        self.assertEqual(set(ids), {spec.name for spec in BUILTINS if spec.task == 'asr'})
        self.assertEqual(len(ids), len(set(ids)))
        for row in original['asr']:
            self.assertEqual(row['count'], 200)
            self.assertLessEqual(row['ok'], row['count'])
            self.assertLessEqual(row['empty'], row['ok'])
        self.assertEqual(len(workload()), 3 * 32000)
