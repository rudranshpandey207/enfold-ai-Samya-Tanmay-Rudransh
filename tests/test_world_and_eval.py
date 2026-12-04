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
import world_stats  # noqa: E402

# Files allowed to touch the ground-truth file. Everything else is runtime code and must not.
ANSWER_KEY_ALLOWED = {"scripts/evaluate.py", "scripts/generate_world.py",
                      "engine/eval_bcubed.py",
                      "scripts/eval_kundli.py"}  # Module 2's own scorer = evaluation code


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

    def test_deterministic_across_processes(self):
        """Different PYTHONHASHSEED must not change any output byte (set/dict ordering bugs)."""
        import os
        import subprocess
        digests = set()
        for hs in ("1", "2"):
            with tempfile.TemporaryDirectory() as d:
                env = {**os.environ, "PYTHONHASHSEED": hs}
                subprocess.run([sys.executable, str(ROOT / "scripts" / "generate_world.py"), "--out", d],
                               check=True, env=env, capture_output=True)
                digests.add(tuple(p.read_bytes() for p in sorted(Path(d).rglob("*.json"))))
        self.assertEqual(len(digests), 1)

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


class TestDifficulty(unittest.TestCase):
    def test_all_levels_valid(self):
        for d in gw.DIFFICULTY:
            ind, biz, key = gw.finalize(gw.build_world(gw.DEFAULT_SEED, d))
            self.assertEqual(gw.validate(ind, biz, key), [], d)
            self.assertEqual(key["difficulty"], d)

    def test_hard_is_harder_for_baseline(self):
        scores = {}
        for d in ("easy", "normal", "hard"):
            ind, _, key = gw.finalize(gw.build_world(gw.DEFAULT_SEED, d))
            scores[d] = evaluate.evaluate(baseline_cluster.cluster(ind), key)["overall_score"]
        self.assertGreater(scores["easy"], scores["hard"])
        self.assertGreater(scores["normal"], scores["hard"])

    def test_hard_has_cdn_decoy(self):
        _, _, key = gw.finalize(gw.build_world(gw.DEFAULT_SEED, "hard"))
        self.assertIn("shared_cdn", key["decoy_counts"])


class TestWorldStats(unittest.TestCase):
    def test_stats_and_markdown(self):
        ind, biz, _ = build()
        s = world_stats.compute(ind, biz)
        self.assertEqual(s["n_indicators"], len(ind))
        self.assertEqual(len(s["page_text_injection_like"]), 2)
        self.assertIn("shree ganesh traders", s["business_same_name_groups"])
        self.assertIn("# World statistics", world_stats.to_markdown(s, "world"))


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


class TestDocs(unittest.TestCase):
    def test_demo_scenario_ids_match_world(self):
        """Every `ind_xxx` `domain.example` pair in DEMO_SCENARIOS.md must match world/indicators.json."""
        doc = (ROOT / "docs" / "DEMO_SCENARIOS.md").read_text(encoding="utf-8")
        ind = {i["id"]: i["value"] for i in json.loads((ROOT / "world" / "indicators.json").read_text())}
        pairs = re.findall(r"`(ind_\d+)` `([^`]+\.example)`", doc)
        self.assertGreater(len(pairs), 5)
        for i, dom in pairs:
            self.assertEqual(ind.get(i), dom, f"DEMO_SCENARIOS.md is stale: {i} is not {dom}")


class TestIntegrationGuards(unittest.TestCase):
    @staticmethod
    def _code_mentions_answer_key(source: str) -> bool:
        """True if real code (not comments/docstrings) references the answer key file.

        Docstrings and prose like "this app never reads the answer key" are fine;
        a string literal such as "answer_key.json" or an identifier containing answer_key is not.
        """
        import ast
        tree = ast.parse(source)
        docstrings = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                body = getattr(node, "body", [])
                if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
                        and isinstance(body[0].value.value, str):
                    docstrings.add(id(body[0].value))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings:
                if re.search(r"answer_?key", node.value, re.I) and "never" not in node.value.lower():
                    return True
            if isinstance(node, ast.Name) and re.search(r"answer_?key", node.id, re.I):
                return True
            if isinstance(node, ast.Attribute) and re.search(r"answer_?key", node.attr, re.I):
                return True
        return False

    def test_guard_detector_itself(self):
        self.assertTrue(self._code_mentions_answer_key('p = "world/answer_key.json"'))
        self.assertTrue(self._code_mentions_answer_key('answer_key = load()'))
        self.assertFalse(self._code_mentions_answer_key('"""Never opens world/answer_key.json."""\nx = 1'))
        self.assertFalse(self._code_mentions_answer_key('# answer_key.json is off limits\nx = 1'))
        self.assertFalse(self._code_mentions_answer_key('st.write("The answer key is never read by this app")'))

    def test_runtime_code_never_reads_answer_key(self):
        offenders = []
        skip_dirs = ("tests/", ".venv/", "venv/", ".git/")
        for py in ROOT.rglob("*.py"):
            rel = py.relative_to(ROOT).as_posix()
            if rel.startswith(skip_dirs) or "/site-packages/" in rel or rel in ANSWER_KEY_ALLOWED:
                continue
            if self._code_mentions_answer_key(py.read_text(encoding="utf-8", errors="ignore")):
                offenders.append(rel)
        self.assertEqual(offenders, [], f"these files must not read the answer key: {offenders}")

    def test_no_network_imports_in_scripts(self):
        banned = re.compile(r"^\s*(import|from)\s+(requests|urllib|http|socket|aiohttp|httpx)\b", re.M)
        for py in (ROOT / "scripts").glob("*.py"):
            self.assertIsNone(banned.search(py.read_text(encoding="utf-8")), py.name)


if __name__ == "__main__":
    unittest.main()
