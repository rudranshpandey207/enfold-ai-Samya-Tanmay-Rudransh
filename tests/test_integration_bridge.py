"""
Cross-module integration tests: evaluator metrics + the Module 3 engine bridge.

Run from the repo root:
    python -m unittest discover -s tests -v
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import evaluate  # noqa: E402
import generate_world as gw  # noqa: E402

try:
    import app.engine_adapter  # noqa: F401  (stdlib-only imports; Module 3 may not be present)
    HAVE_APP = True
except Exception:
    HAVE_APP = False


class TestBcubed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ind, cls.biz, cls.key = gw.finalize(gw.build_world(gw.DEFAULT_SEED))

    def test_oracle_bcubed_is_one(self):
        pred = {"clusters": [{"cluster_id": c, "indicator_ids": v["indicator_ids"]}
                             for c, v in self.key["campaigns"].items()]}
        self.assertEqual(evaluate.evaluate(pred, self.key)["bcubed"]["f1"], 1.0)

    def test_giant_cluster_bcubed_precision_low(self):
        pred = {"clusters": [{"cluster_id": "all", "indicator_ids": list(self.key["indicators"])}]}
        self.assertLess(evaluate.evaluate(pred, self.key)["bcubed"]["precision"], 0.3)


@unittest.skipUnless(HAVE_APP, "Module 3 (app/) not present")
class TestEngineBridge(unittest.TestCase):
    def test_bridge_output_passes_contract_and_beats_baseline(self):
        import engine_to_clusters
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "clusters.json"
            self.assertEqual(engine_to_clusters.main(["--world", str(ROOT / "world"), "--out", str(out)]), 0)
            pred = json.loads(out.read_text())
        key = json.loads((ROOT / "world" / "answer_key.json").read_text())
        rep = evaluate.evaluate(pred, key)          # raises ContractError if the contract is broken
        self.assertGreater(rep["overall_score"], 0.694, "app engine should beat the naive baseline")
        self.assertTrue(rep["traps"]["shared_kit_not_merged"])

    def test_sample_world_is_big_enough_for_real_engines(self):
        """The sample must not be so small that a sensible engine finds no campaigns (it used to be)."""
        import engine_to_clusters
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "clusters.json"
            engine_to_clusters.main(["--world", str(ROOT / "world" / "sample"), "--out", str(out)])
            pred = json.loads(out.read_text())
        key = json.loads((ROOT / "world" / "sample" / "answer_key.json").read_text())
        self.assertGreaterEqual(len(pred["clusters"]), 5)
        self.assertGreater(evaluate.evaluate(pred, key)["overall_score"], 0.8)  # usable, not a quality bar


@unittest.skipUnless(HAVE_APP, "Module 3 (app/) not present")
class TestKundliEval(unittest.TestCase):
    """Module 3's business checker, scored on probes built from the world (eval_kundli.py)."""

    def test_kundli_never_trusts_a_scam_and_never_accuses_an_honest_firm(self):
        import eval_kundli
        for world in (ROOT / "world", ROOT / "world" / "sample"):
            rep = eval_kundli.evaluate_kundli(world)
            self.assertEqual(rep["false_trust_rate"], 0.0, (world, rep["failures"][:3]))
            self.assertEqual(rep["false_accusation_rate"], 0.0, (world, rep["failures"][:3]))
            self.assertGreaterEqual(rep["accuracy"], 0.95, world)
            self.assertIn("same_name", rep["by_kind"])
            self.assertIn("injection", rep["by_kind"])

    def test_probe_scoring_rejects_trivial_checkers(self):
        """A checker that always says the same thing must score badly, or the probes are too easy."""
        import eval_kundli
        from app import kundli
        orig = kundli.check
        try:
            for v in ("Corroborated", "Unverified", "Likely impersonation"):
                kundli.check = lambda text, world, v=v: {"verdict": v, "candidates": [],
                                                         "embedded_instructions_ignored": []}
                self.assertLess(eval_kundli.evaluate_kundli(ROOT / "world")["accuracy"], 0.6, v)
        finally:
            kundli.check = orig


if __name__ == "__main__":
    unittest.main()
