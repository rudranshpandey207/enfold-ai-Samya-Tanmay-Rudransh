#!/usr/bin/env python3
"""Check that this machine can run the app, and print the exact fix for anything missing.

    python scripts/doctor.py
    make doctor

This is a developer convenience only. It never reads the answer key and never
touches the network.
"""
from __future__ import annotations

import importlib.util
import json
import platform
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
MIN_PYTHON = (3, 10)
CORE_PACKAGES = ["streamlit", "pandas", "networkx", "pyvis", "reportlab"]
OPTIONAL_PACKAGES = ["flask", "watchdog"]

problems: list[str] = []
warnings: list[str] = []


def say(status: str, message: str) -> None:
    print(f"[{status}] {message}")


def find_package(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except Exception:
        return False


def main() -> int:
    print("EnfoldAI Scam Graph — environment check")
    print(f"  OS:      {platform.system()} {platform.release()}")
    print(f"  Python:  {sys.version.split()[0]}  ({sys.executable})")
    print(f"  Repo:    {ROOT}")
    print()

    if sys.version_info < MIN_PYTHON:
        problems.append(
            f"Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+ is required; found {sys.version.split()[0]}."
        )
        say("FAIL", "Python version is too old")
    else:
        say("OK", "Python version")

    # World files
    world = ROOT / "world"
    indicators = world / "indicators.json"
    businesses = world / "businesses.json"
    if indicators.exists() and businesses.exists():
        try:
            n_ind = len(json.loads(indicators.read_text(encoding="utf-8")))
            n_biz = len(json.loads(businesses.read_text(encoding="utf-8")))
            say("OK", f"world data: {n_ind} indicators, {n_biz} businesses")
        except Exception as exc:
            problems.append(f"world/ JSON is not readable: {exc}")
            say("FAIL", "world data is corrupt")
    else:
        problems.append("world/ data is missing.")
        say("FAIL", "world/indicators.json or world/businesses.json is missing")

    # Third-party packages
    for name in CORE_PACKAGES:
        if find_package(name):
            say("OK", f"package {name}")
        else:
            problems.append(f"Missing package: {name}")
            say("FAIL", f"package {name} is missing")

    for name in OPTIONAL_PACKAGES:
        if find_package(name):
            say("OK", f"optional {name}")
        else:
            warnings.append(f"Optional package not installed: {name}")
            say("WARN", f"optional {name} is missing")

    # The two module seams
    try:
        from app.world import World  # noqa: F401

        say("OK", "app modules import")
    except Exception as exc:
        problems.append(f"app modules do not import: {exc}")
        say("FAIL", f"app modules: {exc}")

    try:
        from app.engine_adapter import Engine
        from app.world import World

        engine = Engine(World.load())
        if engine.pivot_source == "Module 2 engine":
            say("OK", "Module 2 pivot engine is connected")
        else:
            warnings.append("Module 2 engine not found; the app will use the mock fallback.")
            say("WARN", "Module 2 engine not importable (mock fallback will be used)")
    except Exception as exc:
        warnings.append(f"Could not build the engine adapter: {exc}")
        say("WARN", f"engine adapter check skipped: {exc}")

    print()
    if warnings:
        print("Warnings:")
        for item in warnings:
            print(f"  - {item}")
        print()
    if problems:
        print("Problems:")
        for item in problems:
            print(f"  - {item}")
        print()
        print("Fixes:")
        if platform.system() == "Darwin":
            print("  macOS Python:   brew install python@3.12")
            print("                  PYTHON=$(brew --prefix python@3.12)/bin/python3.12 ./run.sh")
        print("  Dependencies:   ./run.sh")
        print("                  or .venv/bin/pip install -r requirements.txt")
        print("  World data:     .venv/bin/python scripts/generate_world.py")
        print("  From repo root: cd", ROOT)
        return 1

    print("All core checks passed. Start with:")
    print("  ./run.sh")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
