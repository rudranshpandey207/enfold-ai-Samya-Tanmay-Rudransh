#!/usr/bin/env python3
"""
End-to-end runner: generate world -> run clusterer (Module 2) -> evaluate.

Usage:
    python scripts/run_pipeline.py                                        # uses the naive baseline
    python scripts/run_pipeline.py --cluster-cmd "python module2/cluster.py"
    python scripts/run_pipeline.py --sample --skip-generate              # fast loop on the small world
    python scripts/run_pipeline.py --cluster-cmd "..." --min-score 0.75   # fail if quality drops
    python scripts/run_pipeline.py --difficulty hard                      # stress test on a harder world

The clusterer command is called as:
    <cluster-cmd> --world <world dir> --out <output/clusters.json>
so Module 2's entry point should accept those two arguments (see docs/INTEGRATION.md).
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable


def step(title: str, cmd: list[str] | str, shell: bool = False) -> None:
    print(f"\n>>> {title}\n    {cmd if isinstance(cmd, str) else ' '.join(cmd)}")
    res = subprocess.run(cmd, cwd=ROOT, shell=shell)
    if res.returncode != 0:
        print(f"!!! step failed: {title} (exit {res.returncode})")
        sys.exit(res.returncode)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Run the full Scam Graph pipeline.")
    ap.add_argument("--cluster-cmd", default=None, help="Module 2 command (default: naive baseline)")
    ap.add_argument("--sample", action="store_true", help="use world/sample instead of world/")
    ap.add_argument("--skip-generate", action="store_true", help="don't regenerate world data")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--difficulty", choices=["easy", "normal", "hard"], default="normal",
                    help="easy/hard worlds are generated into output/world_<level>/")
    ap.add_argument("--min-score", type=float, default=None)
    args = ap.parse_args(argv)

    base = ROOT / "world" if args.difficulty == "normal" else ROOT / "output" / f"world_{args.difficulty}"
    world = base / "sample" if args.sample else base
    out = ROOT / "output" / "clusters.json"

    if not args.skip_generate:
        gen = [PY, "scripts/generate_world.py", "--difficulty", args.difficulty]
        gen += ["--seed", str(args.seed)] if args.seed is not None else []
        step(f"1/3 generate world (Module 1, {args.difficulty})", gen)
    else:
        step("1/3 validate existing world (Module 1)",
             [PY, "scripts/generate_world.py", "--check-only", "--out", str(base)])

    if args.cluster_cmd:
        step("2/3 cluster (Module 2)", f'{args.cluster_cmd} --world "{world}" --out "{out}"', shell=True)
    else:
        step("2/3 cluster (naive baseline - pass --cluster-cmd to use Module 2)",
             [PY, "scripts/baseline_cluster.py", "--world", str(world), "--out", str(out)])
    if not out.exists():
        print(f"!!! clusterer did not write {out}")
        return 1

    ev = [PY, "scripts/evaluate.py", str(out), "--world", str(world), "--report", str(ROOT / "output" / "eval_report.json")]
    if args.min_score is not None:
        ev += ["--min-score", str(args.min_score)]
    step("3/3 evaluate", ev)
    if (ROOT / "app" / "kundli.py").exists():   # Module 3 present: score its business checker too
        step("+ score Kundli business checker (Module 3)",
             [PY, "scripts/eval_kundli.py", "--world", str(world), "--report", str(ROOT / "output" / "kundli_report.json")])
    print("pipeline OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
