"""Tests for Phase 4: campaign clustering."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from engine.clustering import cluster_campaigns  # noqa: E402
from engine.mock_data import get_mock_indicators  # noqa: E402


class TestClustering(unittest.TestCase):
    def test_shared_kit_campaigns_do_not_merge(self):
        inds = get_mock_indicators()
        res = cluster_campaigns(indicators=inds)
        clusters = res["clusters"]
        self.assertEqual(len(clusters), 3)

        by_member = {}
        for c in clusters:
            for iid in c["indicator_ids"]:
                by_member[iid] = c["campaign_id"]

        # ind_016 is KYC, ind_031 is Courier; both use kit_phishpro_v3 but must stay separate
        self.assertIn("ind_016", by_member)
        self.assertIn("ind_031", by_member)
        self.assertNotEqual(by_member["ind_016"], by_member["ind_031"])

        # Hosting-only decoys (ind_046..ind_053) must stay unclustered
        for n in range(46, 54):
            self.assertNotIn(f"ind_{n:03d}", by_member)


if __name__ == "__main__":
    unittest.main()
