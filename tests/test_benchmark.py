"""Tests for structural jitter and the seed-sweep benchmark (stdlib only)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import benchmark  # noqa: E402
import generate_world as gw  # noqa: E402


class TestJitter(unittest.TestCase):
    def test_default_world_not_affected_by_jitter_code(self):
        a = json.dumps(gw.finalize(gw.build_world(gw.DEFAULT_SEED)), sort_keys=True)
        b = json.dumps(gw.finalize(gw.build_world(gw.DEFAULT_SEED, "normal", jitter=False)), sort_keys=True)
        self.assertEqual(a, b)

    def test_jitter_changes_structure_between_seeds(self):
        sizes = {len(gw.finalize(gw.build_world(s, "normal", jitter=True))[0]) for s in range(5)}
        self.assertGreater(len(sizes), 1, "seeds should change the graph shape, not just names")

    def test_jittered_worlds_are_valid(self):
        for s in range(5):
            for d in gw.DIFFICULTY:
                ind, biz, key = gw.finalize(gw.build_world(s, d, jitter=True))
                self.assertEqual(gw.validate(ind, biz, key, full=False), [], (s, d))


class TestBenchmark(unittest.TestCase):
    def test_small_sweep_runs_and_writes_markdown(self):
        with tempfile.TemporaryDirectory() as d:
            md, js = Path(d) / "b.md", Path(d) / "b.json"
            rc = benchmark.main(["--engine", "baseline", "--seeds", "1", "2", "--difficulties", "normal",
                                 "--markdown", str(md), "--json", str(js)])
            self.assertEqual(rc, 0)
            self.assertIn("| `baseline` |", md.read_text(encoding="utf-8"))
            self.assertEqual(len(json.loads(js.read_text())["runs"]), 2)


if __name__ == "__main__":
    unittest.main()
