"""Tests for Phase 3: pivot_query."""
from __future__ import annotations

import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from engine.graph_builder import build_graph  # noqa: E402
from engine.mock_data import get_mock_indicators  # noqa: E402
from engine.pivot import pivot_query  # noqa: E402


class TestPivotEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = build_graph(get_mock_indicators())

    def test_decoy_hosting_sites_excluded(self):
        res = pivot_query("echallan-pay-mh.example", graph=self.graph)
        values = {n["value"] for n in res["nodes"]}
        for n in range(1, 9):
            self.assertNotIn(f"local-bakery-{n:02d}.example", values)
        self.assertTrue(
            any("weak clue, no strong corroboration" in s for s in res["reasoning_steps"]),
            f"Expected weak-clue reasoning step, got: {res['reasoning_steps']}",
        )

    def test_multi_step_chain_found(self):
        res = pivot_query("echallan-pay-mh.example", graph=self.graph)
        values = {n["value"] for n in res["nodes"]}
        self.assertIn("echallan-fine-mh.example", values)
        self.assertIn("echallan-receipt-mh.example", values)

    def test_unknown_seed_safe(self):
        res = pivot_query("does-not-exist.example", graph=self.graph)
        self.assertEqual(res["nodes"], [])
        self.assertEqual(res["edges"], [])
        self.assertTrue(len(res["reasoning_steps"]) >= 1)

    def test_timing_under_10s(self):
        t0 = time.perf_counter()
        res = pivot_query("echallan-pay-mh.example", graph=self.graph)
        elapsed = time.perf_counter() - t0
        self.assertLess(elapsed, 10.0)
        self.assertGreater(len(res["nodes"]), 10)


if __name__ == "__main__":
    unittest.main()
