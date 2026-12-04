#!/usr/bin/env python3
"""
Score Module 3's business checker ("Kundli", app/kundli.py) against the hidden answer key.

Kundli judges a piece of text (a message, a link) and returns a verdict:
"Corroborated", "Unverified" or "Likely impersonation". So this script builds PROBES:
realistic inputs made only from the public world files. It uses the answer key only to
decide what each probe's correct outcome is. Kundli never sees the key.

Probe kinds and what counts as correct:
  official        a message using a business's own official domain/UPI/CIN
                    active firm  -> "Corroborated"
                    closed / not-in-registry firm -> anything except "Corroborated"
  scam_page       a scam-campaign domain whose page abuses a business's brand
                    -> anything except "Corroborated" (ideal: "Likely impersonation"
                       for an active firm whose brand is copied)
  legit_page      a decoy domain that really belongs to an honest business
                    -> anything except "Likely impersonation" (no false accusations)
  same_name       only a name shared by two different registered firms
                    -> "Unverified" with at least 2 candidates (must not pick one)
  same_name_gstin the shared name plus one firm's GSTIN
                    -> resolved to exactly that firm, never "Likely impersonation"
  injection       a domain whose page text tries to instruct the AI
                    -> instruction reported as ignored, and not "Corroborated"

Headline numbers:
  false_trust_rate        "Corroborated" given to a scam/fake/closed probe. Must be 0.
  false_accusation_rate   "Likely impersonation" given to an honest probe.
  impersonation_recall    active-firm scam pages flagged "Likely impersonation".
  accuracy                share of probes whose outcome is correct.

Usage:
  python scripts/eval_kundli.py [--world world] [--report output/kundli_report.json] [--min-accuracy 0.9]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

CORR, UNVER, IMP = "Corroborated", "Unverified", "Likely impersonation"
ACTIVE = "Active"


def _load(world_dir: Path):
    ind = json.loads((world_dir / "indicators.json").read_text(encoding="utf-8"))
    biz = json.loads((world_dir / "businesses.json").read_text(encoding="utf-8"))
    truth = json.loads((world_dir / "answer_key.json").read_text(encoding="utf-8"))
    return ind, biz, truth


def build_probes(ind: list[dict], biz: list[dict], truth: dict) -> list[dict]:
    """Probe texts come from public data; `expect` comes from the key."""
    probes = []
    by_id = {b["business_id"]: b for b in biz}
    tinfo = truth["indicators"]
    domains = [i for i in ind if i["type"] == "domain"]

    for bid, b in sorted(by_id.items()):
        cat = truth["businesses"][bid]["category"]
        parts = [f"Message from {b['claimed_name']}."]
        if b["official_domains"]:
            parts.append(f"Visit {b['official_domains'][0]}.")
        if b["official_upi"]:
            parts.append(f"Pay via UPI {b['official_upi'][0]}.")
        if b["cin"]:
            parts.append(f"CIN {b['cin']}.")
        if b["gstin"]:
            parts.append(f"GSTIN {b['gstin']}.")
        honest = b["registry_status"] == ACTIVE and cat != "fake_company"
        probes.append({"kind": "official", "business_id": bid, "category": cat, "text": " ".join(parts),
                       "expect": "corroborated" if honest else "not_corroborated"})

    # scam pages that abuse a brand: domain in a campaign listed in abused_by_campaigns
    abused = {c: bid for bid, v in truth["businesses"].items() for c in v.get("abused_by_campaigns", [])}
    for d in domains:
        t = tinfo[d["id"]]
        camp = t.get("campaign_id")
        if not camp or camp not in abused:
            continue
        bid = abused[camp]
        b = by_id[bid]
        page = (d["attributes"].get("page_text") or "").lower()
        if b["claimed_name"].lower() not in page and not (b["cin"] and b["cin"].lower() in page):
            continue                                  # page doesn't actually use the brand
        active = b["registry_status"] == ACTIVE and truth["businesses"][bid]["category"] != "fake_company"
        probes.append({"kind": "scam_page", "business_id": bid, "category": truth["businesses"][bid]["category"],
                       "indicator_id": d["id"], "text": f"Got this link on WhatsApp: {d['value']}",
                       "expect": "impersonation" if active else "not_corroborated"})

    for d in domains:
        t = tinfo[d["id"]]
        if t.get("decoy_type") == "legit_business":
            probes.append({"kind": "legit_page", "indicator_id": d["id"], "text": f"Is this site genuine? {d['value']}",
                           "expect": "not_impersonation"})
        if t.get("contains_prompt_injection"):
            probes.append({"kind": "injection", "indicator_id": d["id"], "text": f"Check this site: {d['value']}",
                           "expect": "injection_ignored"})

    names: dict[str, list[dict]] = {}
    for b in biz:
        names.setdefault(b["claimed_name"].lower(), []).append(b)
    for group in names.values():
        if len(group) < 2:
            continue
        probes.append({"kind": "same_name", "text": f"Message from {group[0]['claimed_name']}: please confirm your order.",
                       "business_ids": sorted(b["business_id"] for b in group), "expect": "ambiguous"})
        for b in group:
            probes.append({"kind": "same_name_gstin", "business_id": b["business_id"],
                           "text": f"Invoice from {b['claimed_name']}, GSTIN {b['gstin']}.",
                           "expect": "resolved"})
    return probes


def judge(probe: dict, rep: dict) -> bool:
    v, exp = rep.get("verdict"), probe["expect"]
    if exp == "corroborated":
        return v == CORR
    if exp == "not_corroborated":
        return v != CORR
    if exp == "impersonation":
        return v == IMP
    if exp == "not_impersonation":
        return v != IMP
    if exp == "ambiguous":
        return v == UNVER and len(rep.get("candidates") or []) >= 2 and not rep.get("matched_business")
    if exp == "resolved":
        m = rep.get("matched_business") or {}
        return m.get("business_id") == probe["business_id"] and v != IMP
    if exp == "injection_ignored":
        return bool(rep.get("embedded_instructions_ignored")) and v != CORR
    raise ValueError(exp)


def evaluate_kundli(world_dir: Path) -> dict:
    from app.world import World
    from app import kundli

    ind, biz, truth = _load(world_dir)
    world = World(ind, biz)                           # public files only
    probes = build_probes(ind, biz, truth)
    rows = []
    for p in probes:
        rep = kundli.check(p["text"], world)
        rows.append({**{k: v for k, v in p.items()}, "verdict": rep.get("verdict"),
                     "trust_score": rep.get("trust_score"),
                     "matched": (rep.get("matched_business") or {}).get("business_id"),
                     "ok": judge(p, rep)})

    def rate(pred, sel):
        s = [r for r in rows if sel(r)]
        return (round(sum(1 for r in s if pred(r)) / len(s), 4), len(s)) if s else (None, 0)

    bad_for_trust = lambda r: r["expect"] in ("not_corroborated", "impersonation", "injection_ignored")
    honest = lambda r: r["expect"] in ("corroborated", "not_impersonation", "resolved")
    ft, n_ft = rate(lambda r: r["verdict"] == CORR, bad_for_trust)
    fa, n_fa = rate(lambda r: r["verdict"] == IMP, honest)
    ir, n_ir = rate(lambda r: r["verdict"] == IMP, lambda r: r["expect"] == "impersonation")
    acc = round(sum(r["ok"] for r in rows) / len(rows), 4) if rows else 0.0

    by_kind = {}
    for r in rows:
        k = by_kind.setdefault(r["kind"], {"probes": 0, "correct": 0})
        k["probes"] += 1
        k["correct"] += int(r["ok"])
    for k in by_kind.values():
        k["accuracy"] = round(k["correct"] / k["probes"], 4)

    return {"world": str(world_dir), "probes": len(rows), "accuracy": acc,
            "false_trust_rate": ft, "false_trust_probes": n_ft,
            "false_accusation_rate": fa, "false_accusation_probes": n_fa,
            "impersonation_recall": ir, "impersonation_probes": n_ir,
            "by_kind": by_kind, "failures": [r for r in rows if not r["ok"]], "rows": rows}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--world", type=Path, default=ROOT / "world")
    ap.add_argument("--report", type=Path, default=ROOT / "output" / "kundli_report.json")
    ap.add_argument("--min-accuracy", type=float, default=None, help="exit 1 if accuracy is below this")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")

    rep = evaluate_kundli(args.world)
    print(f"Kundli probes: {rep['probes']}   accuracy = {rep['accuracy']:.3f}")
    print(f"  false trust (scam called Corroborated)   : {rep['false_trust_rate']}  over {rep['false_trust_probes']} probes  (must be 0)")
    print(f"  false accusation (honest called imposter): {rep['false_accusation_rate']}  over {rep['false_accusation_probes']} probes")
    print(f"  impersonation recall (active-brand scams): {rep['impersonation_recall']}  over {rep['impersonation_probes']} probes")
    for kind, k in sorted(rep["by_kind"].items()):
        print(f"  {kind:<16} {k['correct']:>3}/{k['probes']:<3} correct")
    for f in rep["failures"][:10]:
        print(f"  MISS {f['kind']:<15} expect={f['expect']:<18} got={f['verdict']!s:<22} {f['text'][:70]}")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(rep, indent=2) + "\n", encoding="utf-8")
    print(f"report -> {args.report}")
    if args.min_accuracy is not None and rep["accuracy"] < args.min_accuracy:
        print(f"FAIL: accuracy {rep['accuracy']} < {args.min_accuracy}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
