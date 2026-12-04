#!/usr/bin/env python3
"""One-command clean start (works on macOS, Linux and Windows).

    python main.py            # set up .venv, install deps, check world, launch UI
    python main.py --no-ui    # set up and run a quick self-test, no browser
    python main.py --port 8600

Steps:
 1. Create .venv (if missing) and install requirements.txt into it.
 2. Make sure world/ exists: validate it, or generate it with scripts/generate_world.py.
 3. Launch the Streamlit UI (app/ui.py).
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
PY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(cmd, **kw):
    print("$", " ".join(str(c) for c in cmd), flush=True)
    return subprocess.run([str(c) for c in cmd], cwd=ROOT, **kw)


def ensure_venv():
    if not PY.exists():
        print("Creating virtual environment in .venv ...")
        venv.EnvBuilder(with_pip=True).create(VENV)
    stamp = VENV / ".requirements.installed"
    req = ROOT / "requirements.txt"
    if not stamp.exists() or stamp.read_text() != req.read_text():
        run([PY, "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", req], check=True)
        stamp.write_text(req.read_text())


def ensure_world():
    world = ROOT / "world"
    needed = ["indicators.json", "businesses.json"]
    gen = ROOT / "scripts" / "generate_world.py"
    if all((world / f).exists() for f in needed):
        if gen.exists():
            r = run([PY, gen, "--check-only"])
            if r.returncode != 0:
                print("World validation failed; regenerating with the default seed.")
                run([PY, gen], check=True)
    elif gen.exists():
        run([PY, gen], check=True)
    else:
        sys.exit("world/ files are missing and scripts/generate_world.py was not found.")


def self_test():
    code = (
        "from app.world import World; from app.engine_adapter import Engine, load_part_b_score; "
        "from app.case_file import case_from_pivot, case_from_campaign, export_json, export_pdf; "
        "from app.kundli import check; "
        "w=World.load(); e=Engine(w); p=e.pivot('echallan-online-ts.example'); "
        "camps=e.campaigns(); s=load_part_b_score(); "
        "print('pivot engine:', e.pivot_source); print('campaign engine:', e.campaign_source); "
        "print('campaigns:', len(camps), 'clustered:', sum(len(x['indicator_ids']) for x in camps)); "
        "print('part B score:', s); "
        "biggest=max(camps, key=lambda x: len(x['indicator_ids'])) if camps else None; "
        "c=case_from_pivot(p,w); cc=case_from_campaign(biggest, w) if biggest else None; "
        "print('case:', export_json(c)); print('pdf :', export_pdf(c)); "
        "print('campaign case:', export_json(cc) if cc else 'none'); "
        "r=check('Kaveri Capital Advisory - SEBI Reg INA000000101. Guaranteed returns. Pay kaveri.advisory.payout3@okexample', w); "
        "print('kundli:', r['verdict'], r['trust_score']); assert r['verdict']=='Likely impersonation'"
    )
    run([PY, "-c", code], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-ui", action="store_true", help="set up and self-test only")
    ap.add_argument("--port", default="8501")
    args = ap.parse_args()
    ensure_venv()
    ensure_world()
    if args.no_ui:
        self_test()
        return
    run([PY, "-m", "streamlit", "run", ROOT / "app" / "ui.py", "--server.port", args.port,
         "--browser.gatherUsageStats", "false"])


if __name__ == "__main__":
    main()
