"""One place where Module 3 talks to Module 2.

If engine/ (Module 2) is importable we use it; otherwise we fall back to
app/mock_stubs.py. Outputs are normalised so the rest of app/ never cares
which one ran.
"""
from __future__ import annotations

import importlib
import inspect

from app import mock_stubs
from app.world import World

_CAMPAIGN_FN_NAMES = ["cluster_campaigns", "get_campaigns", "run_clustering",
                      "cluster", "unmask_campaigns"]
_INGEST_FN_NAMES = ["ingest_indicators", "add_indicators", "ingest"]


def _try_import(name):
    try:
        return importlib.import_module(name)
    except Exception:  # missing module or a teammate's import error
        return None


def _call(fn, *args, world=None):
    """Call fn, passing world= only if it accepts it."""
    try:
        params = inspect.signature(fn).parameters
        if "world" in params and world is not None:
            return fn(*args, world=world)
    except (TypeError, ValueError):
        pass
    return fn(*args)


class Engine:
    def __init__(self, world: World):
        self.world = world
        pivot_mod = _try_import("engine.pivot")
        self._pivot = getattr(pivot_mod, "pivot_query", None) if pivot_mod else None
        self._campaigns = None
        self._ingest = None
        for mod_name in ("engine.clustering", "engine.cluster", "engine"):
            mod = _try_import(mod_name)
            if not mod:
                continue
            for n in _CAMPAIGN_FN_NAMES:
                if self._campaigns is None and callable(getattr(mod, n, None)):
                    self._campaigns = getattr(mod, n)
        for mod_name in ("engine.graph_builder", "engine.pivot", "engine"):
            mod = _try_import(mod_name)
            if not mod:
                continue
            for n in _INGEST_FN_NAMES:
                if self._ingest is None and callable(getattr(mod, n, None)):
                    self._ingest = getattr(mod, n)

    @property
    def pivot_source(self) -> str:
        return "Module 2 engine" if self._pivot else "mock (Module 2 not found)"

    @property
    def campaign_source(self) -> str:
        return "Module 2 engine" if self._campaigns else "mock (Module 2 not found)"

    # ------------------------------------------------------------------
    def pivot(self, seed: str) -> dict:
        if self._pivot:
            try:
                res = self._pivot(seed)
                res = normalize_pivot(res, self.world)
                res["engine"] = "module2"
                return res
            except Exception as e:  # never crash the UI on a teammate bug
                res = mock_stubs.pivot_query(seed, self.world)
                res["reasoning_steps"].insert(0, f"Module 2 pivot failed ({e}); used mock engine.")
                return res
        return mock_stubs.pivot_query(seed, self.world)

    def campaigns(self) -> list[dict]:
        if self._campaigns:
            try:
                return normalize_campaigns(_call(self._campaigns, world=self.world), self.world)
            except Exception:
                pass
        return mock_stubs.cluster_campaigns(self.world)

    def ingest(self, records: list[dict]) -> tuple[int, list[str]]:
        added, errors = self.world.add_indicators(records)
        if self._ingest and added:
            try:
                fn_params = list(inspect.signature(self._ingest).parameters)
                if len(fn_params) >= 2:   # Module 2: add_indicators(graph, records)
                    pivot_mod = _try_import("engine.pivot")
                    graph_fn = getattr(pivot_mod, "_get_default_graph", None) if pivot_mod else None
                    if graph_fn is None:
                        raise TypeError("Module 2 ingest needs a graph, and engine.pivot has none to share")
                    self._ingest(graph_fn(), records)   # same graph pivot_query() searches
                else:
                    self._ingest(records)
            except Exception as e:
                errors.append(f"Module 2 ingest failed: {e} (records still available to Module 3 / mock)")
        return added, errors


# ---- normalisers --------------------------------------------------------
def normalize_pivot(res: dict, world: World) -> dict:
    res = dict(res or {})
    nodes = []
    for n in res.get("nodes", []):
        ind = world.resolve(n)
        if isinstance(n, dict):
            node = dict(n)
        else:
            node = {"id": str(n)}
        if ind:
            node.setdefault("id", ind["id"])
            node["id"] = ind["id"]
            node.setdefault("type", ind["type"])
            node.setdefault("value", ind["value"])
        nodes.append(node)
    edges = []
    for e in res.get("edges", []):
        e = dict(e)
        for side in ("source", "target"):
            ind = world.resolve(e.get(side))
            if ind:
                e[side] = ind["id"]
        e.setdefault("confidence", 0.0)
        e.setdefault("reason", "")
        e.setdefault("evidence_refs", [])
        edges.append(e)
    # node confidence = best edge touching it, if the engine didn't give one
    best = {}
    for e in edges:
        for side in ("source", "target"):
            best[e[side]] = max(best.get(e[side], 0), float(e["confidence"] or 0))
    seed_ind = world.resolve(res.get("seed"))
    for node in nodes:
        if "confidence" not in node:
            node["confidence"] = 1.0 if seed_ind and node["id"] == seed_ind["id"] else best.get(node["id"], 0.0)
    res["nodes"], res["edges"] = nodes, edges
    res.setdefault("reasoning_steps", [])
    return res


def normalize_campaigns(raw, world: World) -> list[dict]:
    if isinstance(raw, dict):
        # Module 2 returns {"clusters": [...], "links": ...}; older mocks used {"campaigns": ...}
        raw = raw.get("campaigns") or raw.get("clusters") or raw
        if isinstance(raw, dict):  # {"camp_x": {...}} or {"camp_x": [ids]}
            raw = [({"campaign_id": k, **v} if isinstance(v, dict)
                    else {"campaign_id": k, "indicator_ids": v}) for k, v in raw.items()]
    out = []
    for i, c in enumerate(raw or []):
        ids = c.get("indicator_ids") or c.get("indicators") or c.get("members") or []
        ids = [world.resolve(x)["id"] for x in ids if world.resolve(x)]
        profile = c.get("profile") or {}
        label = c.get("label") or profile.get("scam_type") or profile.get("dominant_scam_type") or \
            c.get("campaign_id") or f"campaign_{i + 1}"
        out.append({"campaign_id": c.get("campaign_id") or c.get("id") or f"c{i + 1}",
                    "label": label, "indicator_ids": ids, "profile": profile})
    return out
