"""Tests for Phase 1: mock_data and loader."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from engine.loader import load_indicators  # noqa: E402
from engine.mock_data import get_mock_indicators  # noqa: E402


class TestMockDataAndLoader(unittest.TestCase):
    def test_mock_count_and_schema(self):
        data = get_mock_indicators()
        self.assertEqual(len(data), 60)
        required_keys = {"id", "type", "value", "first_seen", "last_seen", "attributes"}
        attr_keys = {"ip", "hosting_provider", "cert_hash", "tracker_id", "kit_hash", "upi_id", "phone", "page_text"}
        for rec in data:
            self.assertEqual(set(rec.keys()), required_keys)
            self.assertEqual(set(rec["attributes"].keys()), attr_keys)
            if rec["type"] == "domain":
                self.assertTrue(rec["value"].endswith(".example"))

    def test_mock_decoys_and_chain(self):
        data = get_mock_indicators()
        # (a) 8 legit sites on 192.0.2.14
        legit = [r for r in data if r["type"] == "domain" and r["value"].startswith("local-bakery-")]
        self.assertEqual(len(legit), 8)
        self.assertTrue(all(r["attributes"]["ip"] == "192.0.2.14" for r in legit))
        # (b) shared kit across kyc and courier
        kyc = [r for r in data if r["value"].startswith("ekyc-verify-")]
        courier = [r for r in data if r["value"].startswith("courier-customs-")]
        self.assertEqual(len(kyc), 15)
        self.assertEqual(len(courier), 15)
        self.assertEqual(kyc[0]["attributes"]["kit_hash"], "kit_phishpro_v3")
        self.assertEqual(courier[0]["attributes"]["kit_hash"], "kit_phishpro_v3")
        self.assertNotEqual(kyc[0]["attributes"]["upi_id"], courier[0]["attributes"]["upi_id"])
        # (c) multi-step chain A -> B -> C
        by_val = {r["value"]: r for r in data}
        a = by_val["echallan-pay-mh.example"]["attributes"]
        b = by_val["echallan-fine-mh.example"]["attributes"]
        c = by_val["echallan-receipt-mh.example"]["attributes"]
        self.assertEqual(a["tracker_id"], b["tracker_id"])
        self.assertEqual(b["upi_id"], c["upi_id"])
        self.assertNotEqual(a["tracker_id"], c["tracker_id"])
        self.assertNotEqual(a["upi_id"], c["upi_id"])

    def test_loader_fallback_and_file(self):
        with tempfile.TemporaryDirectory() as d:
            missing = Path(d) / "nope.json"
            res = load_indicators(missing)
            self.assertEqual(len(res), 60)

            custom = Path(d) / "custom.json"
            custom.write_text(json.dumps(res[:5]), encoding="utf-8")
            res2 = load_indicators(custom)
            self.assertEqual(len(res2), 5)


if __name__ == "__main__":
    unittest.main()
