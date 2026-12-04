"""Tests for Phase 2: graph_builder."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from engine.graph_builder import add_indicators, build_graph  # noqa: E402
from engine.mock_data import get_mock_indicators  # noqa: E402


class TestGraphBuilder(unittest.TestCase):
    def test_build_graph_nodes_and_edge_weights(self):
        inds = get_mock_indicators()
        g = build_graph(inds)
        self.assertEqual(g.number_of_nodes(), 60)
        self.assertGreater(g.number_of_edges(), 0)

        # Check multi-step chain: ind_001 (A) and ind_002 (B) share tracker UA-10001-1 (0.85) + kit_echallan_v1 (0.55)
        # noisy-OR = 1 - (1 - 0.85)*(1 - 0.55) = 1 - 0.15*0.45 = 0.9325
        self.assertTrue(g.has_edge("ind_001", "ind_002"))
        edge_ab = g["ind_001"]["ind_002"]
        self.assertAlmostEqual(edge_ab["confidence"], 0.9325, places=4)
        self.assertIn("UA-10001-1", edge_ab["reason"])
        self.assertIn("tracker_id:UA-10001-1", edge_ab["evidence_refs"])

        # Shared hosting IP edge between scam domain ind_001 and legit site ind_046
        self.assertTrue(g.has_edge("ind_001", "ind_046"))
        edge_ip = g["ind_001"]["ind_046"]
        self.assertLessEqual(edge_ip["confidence"], 0.25)
        self.assertEqual(edge_ip["relation"], "shared_ip")

    def test_hub_capping_over_25_nodes(self):
        # 30 nodes sharing one kit_hash (>25) -> capped at 0.20
        records = [
            {
                "id": f"hub_{i:02d}",
                "type": "domain",
                "value": f"hub-{i:02d}.example",
                "first_seen": "2026-12-01T00:00:00Z",
                "last_seen": "2026-12-02T00:00:00Z",
                "attributes": {
                    "ip": None,
                    "hosting_provider": None,
                    "cert_hash": None,
                    "tracker_id": None,
                    "kit_hash": "kit_mega_hub",
                    "upi_id": None,
                    "phone": None,
                    "page_text": None,
                },
            }
            for i in range(30)
        ]
        g = build_graph(records)
        self.assertTrue(g.has_edge("hub_00", "hub_01"))
        self.assertLessEqual(g["hub_00"]["hub_01"]["confidence"], 0.20)
        self.assertTrue(g["hub_00"]["hub_01"]["is_weak"])

    def test_incremental_add_indicators(self):
        inds = get_mock_indicators()
        g = build_graph(inds)
        new_rec = {
            "id": "ind_new_01",
            "type": "domain",
            "value": "echallan-new.example",
            "first_seen": "2026-12-04T00:00:00Z",
            "last_seen": "2026-12-04T01:00:00Z",
            "attributes": {
                "ip": None,
                "hosting_provider": None,
                "cert_hash": None,
                "tracker_id": None,
                "kit_hash": None,
                "upi_id": "challan.chain@okexample",
                "phone": None,
                "page_text": "Pay e-challan.",
            },
        }
        add_indicators(g, [new_rec])
        self.assertEqual(g.number_of_nodes(), 61)
        self.assertTrue(g.has_edge("ind_002", "ind_new_01"))
        self.assertAlmostEqual(g["ind_002"]["ind_new_01"]["confidence"], 0.95, places=4)


if __name__ == "__main__":
    unittest.main()
