"""Tests for Phase 5: B-cubed scorer."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from engine.eval_bcubed import compute_bcubed  # noqa: E402


class TestEvalBCubed(unittest.TestCase):
    def test_hand_computed_bcubed(self):
        # Truth: {a, b} in camp_1, {c} in camp_2, d is decoy (singleton)
        key = {
            "indicators": {
                "a": {"campaign_id": "camp_1"},
                "b": {"campaign_id": "camp_1"},
                "c": {"campaign_id": "camp_2"},
                "d": {"campaign_id": None},
            }
        }
        # Pred: cluster1 = {a, b, d}, c is unclustered (singleton {c})
        # a: P=2/3, R=2/2=1.0
        # b: P=2/3, R=2/2=1.0
        # c: P=1/1=1.0, R=1/1=1.0
        # d: P=1/3, R=1/1=1.0
        # Avg P = (2/3 + 2/3 + 1 + 1/3)/4 = (8/3)/4 = 2/3 = 0.6667
        # Avg R = 1.0
        # F1 = 2 * (2/3) * 1 / (5/3) = 4/5 = 0.8000
        pred = {"clusters": [{"cluster_id": "c1", "indicator_ids": ["a", "b", "d"]}]}
        res = compute_bcubed(pred, key)
        self.assertAlmostEqual(res["bcubed_precision"], 0.6667, places=4)
        self.assertAlmostEqual(res["bcubed_recall"], 1.0, places=4)
        self.assertAlmostEqual(res["bcubed_f1"], 0.8, places=4)


if __name__ == "__main__":
    unittest.main()
