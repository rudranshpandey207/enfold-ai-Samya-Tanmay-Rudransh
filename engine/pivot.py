"""Part A: Best-first infrastructure pivot engine for Module 2."""
from __future__ import annotations

import heapq
from collections import defaultdict
from typing import Any

import networkx as nx

from engine.graph_builder import build_graph
from engine.loader import load_indicators

MIN_PATH_CONFIDENCE = 0.30
MAX_HOPS = 4
WEAK_EDGE_MAX = 0.25
STRONG_EDGE_MIN = 0.55

_CACHED_GRAPH: nx.Graph | None = None


def _get_default_graph() -> nx.Graph:
    global _CACHED_GRAPH
    if _CACHED_GRAPH is None:
        _CACHED_GRAPH = build_graph(load_indicators())
    return _CACHED_GRAPH


def _find_seed_id(graph: nx.Graph, seed_value: str) -> str | None:
    if seed_value in graph:
        return seed_value
    for nid, data in graph.nodes(data=True):
        if data.get("value") == seed_value:
            return nid
    return None


def pivot_query(seed_value: str, graph: nx.Graph | None = None) -> dict[str, Any]:
    """Expand from `seed_value` using best-first search with weak-edge corroboration."""
    g = graph if graph is not None else _get_default_graph()
    seed_id = _find_seed_id(g, seed_value)
    if seed_id is None:
        return {
            "seed": seed_value,
            "nodes": [],
            "edges": [],
            "reasoning_steps": [f"Unknown seed '{seed_value}': no matching indicator found."],
        }

    found: dict[str, dict[str, Any]] = {
        seed_id: {
            "id": seed_id,
            "type": g.nodes[seed_id].get("type"),
            "value": g.nodes[seed_id].get("value"),
            "hop": 0,
            "path_confidence": 1.0,
        }
    }
    reasoning_steps: list[str] = [
        f"Started pivot from {g.nodes[seed_id].get('type')} '{g.nodes[seed_id].get('value')}' ({seed_id})."
    ]
    skipped_weak_by_reason: dict[str, set[str]] = defaultdict(set)

    # Max-heap via (-path_confidence, hop, node_id)
    heap: list[tuple[float, int, str]] = [(-1.0, 0, seed_id)]

    while heap:
        neg_conf, hop, curr = heapq.heappop(heap)
        curr_conf = -neg_conf
        if hop >= MAX_HOPS:
            continue

        for nbr in g.neighbors(curr):
            if nbr in found:
                continue
            edata = g[curr][nbr]
            edge_conf = float(edata.get("confidence", 0.0))

            # Weak edge guard: follow only if target ALSO has a strong edge into `found`
            if edge_conf <= WEAK_EDGE_MAX:
                has_strong_corroboration = any(
                    float(g[nbr][f_id].get("confidence", 0.0)) >= STRONG_EDGE_MIN
                    for f_id in found
                    if g.has_edge(nbr, f_id)
                )
                if not has_strong_corroboration:
                    reason_key = edata.get("reason", "weak shared attribute")
                    skipped_weak_by_reason[reason_key].add(nbr)
                    continue

            new_conf = round(curr_conf * edge_conf, 6)
            if new_conf < MIN_PATH_CONFIDENCE:
                continue

            found[nbr] = {
                "id": nbr,
                "type": g.nodes[nbr].get("type"),
                "value": g.nodes[nbr].get("value"),
                "hop": hop + 1,
                "path_confidence": new_conf,
            }
            reasoning_steps.append(
                f"Hop {hop + 1}: reached '{g.nodes[nbr].get('value')}' ({nbr}) "
                f"with path confidence {new_conf:.2f} via {edata.get('reason')}."
            )
            heapq.heappush(heap, (-new_conf, hop + 1, nbr))

    for reason_key, skipped_ids in sorted(skipped_weak_by_reason.items()):
        reasoning_steps.append(
            f"Ignored {len(skipped_ids)} indicator(s) on {reason_key} (weak clue, no strong corroboration)."
        )

    edges: list[dict[str, Any]] = []
    seen_pairs: set[frozenset[str]] = set()
    for u in found:
        for v in g.neighbors(u):
            if v not in found:
                continue
            pair = frozenset((u, v))
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)
            edata = g[u][v]
            edges.append(
                {
                    "source": u,
                    "target": v,
                    "relation": edata.get("relation"),
                    "confidence": edata.get("confidence"),
                    "reason": edata.get("reason"),
                    "evidence_refs": edata.get("evidence_refs", []),
                }
            )

    nodes = sorted(found.values(), key=lambda n: (n["hop"], -n["path_confidence"], n["id"]))
    return {
        "seed": seed_value,
        "nodes": nodes,
        "edges": edges,
        "reasoning_steps": reasoning_steps,
    }
