"""Indicator loader for Module 2.

Uses `world/indicators.json` if present, otherwise falls back to `engine.mock_data`.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from engine.mock_data import get_mock_indicators

DEFAULT_WORLD_PATH = Path(__file__).resolve().parent.parent / "world" / "indicators.json"


def load_indicators(path: str | Path | None = None) -> list[dict[str, Any]]:
    """Load indicators from `path` (or `world/indicators.json` if it exists), else mock data."""
    target = Path(path) if path is not None else DEFAULT_WORLD_PATH
    if target.exists():
        data = json.loads(target.read_text(encoding="utf-8"))
        print(f"[loader] loaded {len(data)} indicators from {target}")
        return data
    data = get_mock_indicators()
    print(f"[loader] {target} not found; loaded {len(data)} indicators from mock_data")
    return data
