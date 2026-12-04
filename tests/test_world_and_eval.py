"""
Stdlib-only tests for Module 1 + evaluation + integration guards.

Run from the repo root:
    python -m unittest discover -s tests -v
"""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import baseline_cluster  # noqa: E402
import evaluate  # noqa: E402
import generate_world as gw  # noqa: E402

# Files allowed to touch the ground-truth file. Everything else is runtime code and must not.
ANSWER_KEY_ALLOWED = {"scripts/evaluate.py", "scripts/generate_world.py"}


def build(seed=gw.DEFAULT_SEED):
    return gw.finalize(gw.build_world(seed))


class TestGenerator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ind, cls.biz, cls.key = build()

    def test_validates(self):
        self.assertEqual(gw.validate(self.ind, self.biz, self.key), [])

    def test_sample_validates_and_links_are_closed(self):
        s_ind, s_biz, s_key = gw.make_sample(self.ind, self.biz, self.key)
        self.assertEqual(gw.validate(s_ind, s_biz, s_key, full=False), [])
        ids = {i["id"] for i in s_ind}
        for e in s_key["indicators"].values():
            self.assertTrue(set(e["expected_links"]) <= ids)

    def test_deterministic(self):
        a = json.dumps(build(), sort_keys=True)
        b = json.dumps(build(), sort_keys=True)
        self.assertEqual(a, b)

    def test_other_seed_still_valid(self):
        ind, biz, key = build(7)
        self.assertEqual(gw.validate(ind, biz, key), [])

    def test_no_labels_in_public_file(self):
        blob = json.dumps(self.ind)
        for word in ("campaign_id", "decoy_type", "camp_"):
            self.assertNotIn(word, blob)

    def test_links_are_symmetric(self):
        k = self.key["indicators"]
        for i, e in k.items():
            for j in e["expected_links"]:
                self.assertIn(i, k[j]["expected_links"])


class TestEvaluator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ind, cls.biz, cls.key = build()

    def oracle(self):
        return {"clusters": [{"cluster_id": c, "indicator_ids": v["indicator_ids"]}
                             for c, v in self.key["campaigns"].items()]}

    def test_perfect_answer_scores_one(self):
        rep = evaluate.evaluate(self.oracle(), self.key)
        self.assertEqual(rep["pairwise"]["f1"], 1.0)
        self.assertEqual(rep["decoy_contamination"]["rate"], 0.0)
        self.assertTrue(all(rep["traps"].values()))
        self.assertEqual(rep["overall_score"], 1.0)

    def test_empty_answer_scores_low(self):
        rep = evaluate.evaluate({"clusters": []}, self.key)
        self.assertEqual(rep["pairwise"]["f1"], 0.0)
        self.assertLess(rep["overall_score"], 0.5)

    def test_one_giant_cluster_is_punished(self):
        rep = evaluate.evaluate({"clusters": [{"cluster_id": "all", "indicator_ids": list(self.key["indicators"])}]},
                                self.key)
        self.assertLess(rep["pairwise"]["precision"], 0.3)
        self.assertGreater(rep["decoy_contamination"]["rate"], 0.9)

    def test_baseline_falls_into_traps(self):
        pred = baseline_cluster.cluster(self.ind)
        rep = evaluate.evaluate(pred, self.key)
        self.assertFalse(rep["traps"]["shared_kit_not_merged"])
        self.assertFalse(rep["traps"]["shared_hosting_ip_not_absorbed"])
        self.assertLess(rep["overall_score"], 1.0)
        self.assertEqual(rep["prompt_injection_detection"]["recall"], 1.0)

    def test_contract_errors(self):
        some = next(iter(self.key["indicators"]))
        bad = [
            {},
            {"clusters": [{"cluster_id": "a", "indicator_ids": ["ind_nope"]}]},
            {"clusters": [{"cluster_id": "a", "indicator_ids": [some]}, {"cluster_id": "b", "indicator_ids": [some]}]},
            {"clusters": [{"cluster_id": "a", "indicator_ids": []}, {"cluster_id": "a", "indicator_ids": []}]},
        ]
        for b in bad:
            with self.assertRaises(evaluate.ContractError):
                evaluate.evaluate(b, self.key)

    def test_cli_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "clusters.json"
            p.write_text(json.dumps(self.oracle()))
            # CLI reads from the real world/ dir; write it first so the test is self-contained
            world = Path(d) / "world"
            gw.write_json(world / "answer_key.json", self.key)
            self.assertEqual(evaluate.main([str(p), "--world", str(world), "--min-score", "0.99"]), 0)


class TestIntegrationGuards(unittest.TestCase):
    def test_runtime_code_never_reads_answer_key(self):
        offenders = []
        for py in ROOT.rglob("*.py"):
            rel = py.relative_to(ROOT).as_posix()
            if rel.startswith(("tests/", ".venv/", "venv/")) or "/site-packages/" in rel or rel in ANSWER_KEY_ALLOWED:
                continue
            if re.search(r"answer[_ ]?key", py.read_text(encoding="utf-8", errors="ignore"), re.I):
                offenders.append(rel)
        self.assertEqual(offenders, [], f"these files must not read the answer key: {offenders}")

    def test_no_network_imports_in_scripts(self):
        banned = re.compile(r"^\s*(import|from)\s+(requests|urllib|http|socket|aiohttp|httpx)\b", re.M)
        for py in (ROOT / "scripts").glob("*.py"):
            self.assertIsNone(banned.search(py.read_text(encoding="utf-8")), py.name)


if __name__ == "__main__":
    unittest.main()
