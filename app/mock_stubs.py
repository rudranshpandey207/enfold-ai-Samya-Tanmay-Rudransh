"""Stand-in for Module 2 (engine/) so Module 3 runs before the real engine lands.

It follows the agreed contract:
    pivot_query(seed_value) -> {"seed", "nodes", "edges", "reasoning_steps"}
and a campaign list:
    cluster_campaigns() -> [{"campaign_id", "label", "indicator_ids", "profile"}]

It works on the real world/indicators.json (never the answer key). It is a
deliberately simple heuristic; the real Module 2 engine replaces it
automatically via app/engine_adapter.py.
"""
from __future__ import annotations

import heapq
from collections import Counter, defaultdict

from app.world import ATTR_TO_TYPE, World, guess_theme

# How much one shared value says about "same operation"
WEIGHTS = {"cert_hash": 0.92, "upi_id": 0.9, "phone": 0.86, "tracker_id": 0.85,
           "kit_hash": 0.45, "ip": 0.2}
STRONG = {k for k, w in WEIGHTS.items() if w >= 0.8}
HUB_LIMIT = 25      # a value on more domains than this is treated as infrastructure noise
MIN_CONF = 0.5
MAX_HOPS = 6

LABEL = {"cert_hash": "TLS certificate", "upi_id": "UPI ID", "phone": "phone number",
         "tracker_id": "analytics tracker", "kit_hash": "phishing kit", "ip": "hosting IP"}


def _value_counts(world: World) -> dict[tuple[str, str], int]:
    c: Counter = Counter()
    for d in world.domains():
        for k in WEIGHTS:
            v = d["attributes"].get(k)
            if v:
                c[(k, v)] += 1
    return c


def _node(ind: dict, conf: float, hop: int) -> dict:
    return {"id": ind["id"], "type": ind["type"], "value": ind["value"],
            "confidence": round(conf, 2), "hop": hop}


def pivot_query(seed_value: str, world: World | None = None) -> dict:
    world = world or World.load()
    seed = world.resolve(seed_value)
    if seed is None:
        return {"seed": seed_value, "nodes": [], "edges": [],
                "reasoning_steps": [f"Seed '{seed_value}' is not in the world. Nothing to pivot on."]}

    counts = _value_counts(world)
    steps = [f"Seed resolved to {seed['id']} ({seed['type']}: {seed['value']})."]
    best: dict[str, float] = {seed["id"]: 1.0}
    nodes = {seed["id"]: _node(seed, 1.0, 0)}
    edges: list[dict] = []
    seen_edges: set[tuple[str, str]] = set()
    heap = [(-1.0, 0, seed["id"])]

    def add_edge(src, dst, key, conf, reason):
        pair = tuple(sorted((src["id"], dst["id"])))
        if pair in seen_edges:
            return
        seen_edges.add(pair)
        edges.append({"source": src["id"], "target": dst["id"],
                      "relation": f"shares_{key}", "confidence": round(conf, 2),
                      "reason": reason, "evidence_refs": [src["id"], dst["id"]]})

    while heap:
        negc, hop, nid = heapq.heappop(heap)
        conf = -negc
        cur = world.by_id[nid]
        if hop >= MAX_HOPS or conf < best.get(nid, 0) - 1e-9:
            continue
        if cur["type"] == "domain":
            # domain -> each of its attribute indicators
            for key, w in WEIGHTS.items():
                val = cur["attributes"].get(key)
                tgt = world.resolve(val) if val else None
                if not tgt:
                    continue
                n_dom = counts.get((key, val), 1)
                hub = n_dom > HUB_LIMIT
                c = round(min(conf, w) * (0.97 if not hub else 0.5), 3)
                reason = (f"{cur['value']} uses {LABEL[key]} {val}"
                          + (f" (seen on {n_dom} domains; treated as weak shared infrastructure)" if hub else ""))
                add_edge(cur, tgt, key, c, reason)
                if c > best.get(tgt["id"], 0):
                    best[tgt["id"]] = c
                    nodes[tgt["id"]] = _node(tgt, c, hop + 1)
                    # only strong, non-hub fingerprints are followed further
                    if key in STRONG and not hub and c >= MIN_CONF:
                        heapq.heappush(heap, (-c, hop + 1, tgt["id"]))
        else:
            key = next((k for k, t in ATTR_TO_TYPE.items() if t == cur["type"]), None)
            if key not in WEIGHTS:
                continue
            doms = world.domains_with_attr(key, cur["value"])
            w = WEIGHTS[key]
            weak = key not in STRONG or len(doms) > HUB_LIMIT
            if weak:
                steps.append(f"{cur['value']} is a weak clue ({LABEL[key]}, shared by {len(doms)} domains): "
                             f"listed at low confidence, not expanded further.")
            for d in doms:
                c = round(min(conf, w) * 0.97, 3)
                add_edge(cur, d, key, c, f"{d['value']} uses the same {LABEL[key]} {cur['value']}")
                if c > best.get(d["id"], 0):
                    best[d["id"]] = c
                    nodes[d["id"]] = _node(d, c, hop + 1)
                    if not weak and c >= MIN_CONF:
                        heapq.heappush(heap, (-c, hop + 1, d["id"]))
            if not weak:
                steps.append(f"Followed {LABEL[key]} {cur['value']} to {len(doms)} domain(s) at confidence {round(min(conf, w)*0.97, 2)}.")

    n_strong = sum(1 for n in nodes.values() if n["confidence"] >= MIN_CONF)
    steps.append(f"Done: {len(nodes)} indicators reached, {n_strong} at confidence >= {MIN_CONF}. "
                 f"Weak links (shared IPs, shared kits, hub values) were not expanded.")
    return {"seed": seed_value, "nodes": list(nodes.values()), "edges": edges,
            "reasoning_steps": steps, "engine": "mock"}


def cluster_campaigns(world: World | None = None) -> list[dict]:
    world = world or World.load()
    counts = _value_counts(world)
    doms = world.domains()
    parent = {d["id"]: d["id"] for d in doms}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    by_val = defaultdict(list)
    for d in doms:
        for k in STRONG:
            v = d["attributes"].get(k)
            if v and 2 <= counts[(k, v)] <= HUB_LIMIT:
                by_val[(k, v)].append(d["id"])
    for ids in by_val.values():
        for other in ids[1:]:
            parent[find(other)] = find(ids[0])

    groups = defaultdict(list)
    for d in doms:
        groups[find(d["id"])].append(d)

    campaigns = []
    for members in sorted(groups.values(), key=len, reverse=True):
        if len(members) < 3:
            continue
        ids = {d["id"] for d in members}
        fp = Counter()
        for d in members:
            for k in WEIGHTS:
                v = d["attributes"].get(k)
                if v:
                    fp[(k, v)] += 1
                    ind = world.resolve(v)
                    # attach attribute indicators; IPs only if not shared with outsiders
                    if ind and (k != "ip" or counts[(k, v)] == fp[(k, v)] or
                                all(x["id"] in ids for x in world.domains_with_attr(k, v))):
                        ids.add(ind["id"])
        firsts = [world.by_id[i]["first_seen"] for i in ids if world.by_id[i].get("first_seen")]
        lasts = [world.by_id[i]["last_seen"] for i in ids if world.by_id[i].get("last_seen")]
        theme = guess_theme([d["value"] for d in members] +
                            [d["attributes"].get("page_text") or "" for d in members])
        core = [f"{LABEL[k]} {v} ({n} domains)" for (k, v), n in fp.most_common(6) if n >= 2 and k != "ip"]
        campaigns.append({
            "campaign_id": f"mock_c{len(campaigns) + 1}",
            "label": theme,
            "indicator_ids": sorted(ids),
            "profile": {"scam_type": theme, "indicator_count": len(ids),
                        "domain_count": len(members), "core_fingerprints": core,
                        "first_seen": min(firsts) if firsts else None,
                        "last_seen": max(lasts) if lasts else None},
        })
    return campaigns
