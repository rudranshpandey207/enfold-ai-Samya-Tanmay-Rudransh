"""One place where Module 3 talks to Module 2.

If engine/ (Module 2) is importable we use it; otherwise we fall back to
app/mock_stubs.py. Outputs are normalised so the rest of app/ never cares
which one ran.

Integration guarantee: Module 2 is handed the SAME in-memory World that
Module 3 uses, so indicators uploaded live in the UI are immediately visible
to both the pivot engine and the campaign clusterer -- no rebuild step.

Strict isolation: this module never reads world/answer_key.json. The only
place allowed to touch the answer key is engine/eval_bcubed.py. We merely
display the score that script has already written to engine/output/score.json.
"""
from __future__ import annotations

import importlib
import json
from pathlib import Path

from app import mock_stubs
from app.world import World

ROOT = Path(__file__).resolve().parent.parent
PART_B_SCORE = ROOT / "engine" / "output" / "score.json"


def _try_import(name):
    try:
        return importlib.import_module(name)
    except Exception:  # missing module or a teammate's import error
        return None


_PIVOT_MOD = _try_import("engine.pivot")
_GRAPH_MOD = _try_import("engine.graph_builder")
_CLUSTER_MOD = _try_import("engine.clustering")

_PIVOT_FN = getattr(_PIVOT_MOD, "pivot_query", None)
_BUILD_GRAPH = getattr(_GRAPH_MOD, "build_graph", None)
_ADD_INDICATORS = getattr(_GRAPH_MOD, "add_indicators", None)
_CLUSTER_FN = getattr(_CLUSTER_MOD, "cluster_campaigns", None)


class Engine:
    """Thin, fault-tolerant bridge from the UI to Module 2."""

    def __init__(self, world: World):
        self.world = world
        self.graph = None
        if _PIVOT_FN and _BUILD_GRAPH:
            try:
                self.graph = _BUILD_GRAPH(list(world.indicators))
            except Exception:
                self.graph = None

    # -- capability reporting -------------------------------------------
    @property
    def pivot_source(self) -> str:
        return "Module 2 engine" if (_PIVOT_FN and self.graph is not None) \
            else "mock (Module 2 not found)"

    @property
    def campaign_source(self) -> str:
        return "Module 2 engine" if (_CLUSTER_FN and self.graph is not None) \
            else "mock (Module 2 not found)"

    # -- Part A: pivot ---------------------------------------------------
    def pivot(self, seed: str) -> dict:
        if _PIVOT_FN and self.graph is not None:
            try:
                res = _PIVOT_FN(seed, graph=self.graph)
                res = normalize_pivot(res, self.world)
                res["engine"] = "module2"
                return res
            except Exception as e:  # never crash the UI on a teammate bug
                res = mock_stubs.pivot_query(seed, self.world)
                res["reasoning_steps"].insert(0, f"Module 2 pivot failed ({e}); used mock engine.")
                return res
        return mock_stubs.pivot_query(seed, self.world)

    # -- Part B: campaigns ----------------------------------------------
    def campaigns(self) -> list[dict]:
        if _CLUSTER_FN and self.graph is not None:
            try:
                return normalize_campaigns(_CLUSTER_FN(graph=self.graph), self.world)
            except Exception:
                pass
        return mock_stubs.cluster_campaigns(self.world)

    # -- live ingest: keep world + Module 2 graph in sync ---------------
    def ingest(self, records: list[dict]) -> tuple[int, list[str]]:
        before = set(self.world.by_id)
        added, errors = self.world.add_indicators(records)
        if _ADD_INDICATORS and self.graph is not None and added:
            new_records = [r for r in records
                           if isinstance(r, dict) and r.get("id") in self.world.by_id
                           and r["id"] not in before]
            if new_records:
                try:
                    self.graph = _ADD_INDICATORS(self.graph, new_records)
                except Exception as e:
                    errors.append(f"Module 2 ingest failed: {e} (rebuilt graph from world instead)")
                    try:
                        self.graph = _BUILD_GRAPH(list(self.world.indicators))
                    except Exception:
                        self.graph = None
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
            node["confidence"] = 1.0 if seed_ind and node["id"] == seed_ind["id"] \
                else best.get(node["id"], 0.0)
    res["nodes"], res["edges"] = nodes, edges
    res.setdefault("reasoning_steps", [])
    return res


def _fingerprint_list(fps) -> list[str]:
    """Module 2 stores core_fingerprints as {attr: [values]}; the UI wants lines."""
    if not fps:
        return []
    if isinstance(fps, dict):
        out = []
        for key, vals in fps.items():
            if not vals:
                continue
            if isinstance(vals, (list, tuple, set)):
                out.extend(f"{key}={v}" for v in vals)
            else:
                out.append(f"{key}={vals}")
        return out
    if isinstance(fps, str):
        return [fps]
    return [str(x) for x in fps]


def _campaign_profile(c: dict, indicator_ids: list[str], world: World) -> dict:
    profile = dict(c.get("profile") or {})
    for key in ("scam_type", "dominant_scam_type", "first_seen", "last_seen",
                "indicator_count", "confidence", "why_grouped"):
        if key in c and key not in profile:
            profile[key] = c[key]
    if c.get("core_fingerprints") and "core_fingerprints" not in profile:
        profile["core_fingerprints"] = _fingerprint_list(c["core_fingerprints"])
    if "domain_count" not in profile:
        profile["domain_count"] = sum(
            1 for i in indicator_ids
            if (world.by_id.get(i) or {}).get("type") == "domain")
    return profile


def normalize_campaigns(raw, world: World) -> list[dict]:
    if isinstance(raw, dict):
        # Module 2 returns {"clusters": [...], "links": ...}; older mocks used {"campaigns": ...}
        raw = raw.get("campaigns") or raw.get("clusters") or raw
        if isinstance(raw, dict):  # {"camp_x": {...}} or {"camp_x": [ids]}
            raw = [({"campaign_id": k, **v} if isinstance(v, dict)
                    else {"campaign_id": k, "indicator_ids": v}) for k, v in raw.items()]
    out = []
    for i, c in enumerate(raw or []):
        ids_raw = c.get("indicator_ids") or c.get("indicators") or c.get("members") or []
        ids = []
        for x in ids_raw:
            hit = world.resolve(x)
            if hit:
                ids.append(hit["id"])
        profile = _campaign_profile(c, ids, world)
        label = c.get("label") or profile.get("scam_type") or \
            profile.get("dominant_scam_type") or c.get("campaign_id") or f"campaign_{i + 1}"
        out.append({
            "campaign_id": c.get("campaign_id") or c.get("id") or f"c{i + 1}",
            "label": label,
            "indicator_ids": ids,
            "profile": profile,
        })
    return out


def load_part_b_score(path: Path | str | None = None) -> dict | None:
    """Read the last B-cubed score written by engine/eval_bcubed.py (never the key)."""
    target = Path(path) if path else PART_B_SCORE
    try:
        with open(target, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None
