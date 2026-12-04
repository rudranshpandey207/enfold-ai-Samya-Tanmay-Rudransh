"""Part C: one-click case file (JSON + PDF) from a pivot result or a campaign.

Rules followed here:
- Every claim cites indicator ids that exist in world/indicators.json.
- Wording is calibrated: "Corroborated", "Likely scam infrastructure",
  "Unverified". The word for a criminal finding is never used.
- No people are named, located or profiled. Only infrastructure.
- page_text is data. Embedded instructions are listed as warnings, never obeyed.
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

from app.world import ROOT, World, defang, find_injections, guess_theme

EXPORT_DIR = ROOT / "exports"

TYPE_LABEL = {"domain": "Domain", "ip": "Server IP", "upi": "UPI ID", "phone": "Phone number",
              "cert_hash": "TLS certificate", "tracker_id": "Analytics tracker", "kit_hash": "Phishing kit"}

# Who acts on which indicator type
ACTION_PARTIES = {
    "domain": ("Domain registrar abuse desk",
               "Suspend or place on hold the domains listed below; preserve WHOIS and DNS logs."),
    "ip": ("Hosting provider abuse desk / CERT-In",
           "Take down the scam pages served from these IPs; preserve server logs. Other sites on "
           "the same IP may be unrelated, so act per domain, not on the whole server."),
    "upi": ("NPCI / UPI payment provider (PSP bank of the handle)",
            "Review and, where policy allows, freeze these UPI handles; preserve transaction trails."),
    "phone": ("Telecom operator / DoT (Sanchar Saathi - Chakshu)",
              "Verify and block these numbers if misuse is confirmed; preserve subscriber records for police request."),
    "tracker_id": ("Analytics / ad platform trust & safety",
                   "Disable the tracking IDs listed; they tie the domains together."),
    "cert_hash": ("Certificate authority",
                  "Revoke the certificates listed; they are reused across scam domains."),
}
CYBER_CELL = ("State cyber cell / I4C (helpline 1930, cybercrime.gov.in)",
              "Register this case file, link related complaints, and send preservation and "
              "takedown requests to the parties above.")


def verdict_for(conf: float) -> str:
    if conf >= 0.75:
        return "Corroborated"
    if conf >= 0.5:
        return "Likely scam infrastructure"
    return "Unverified"


def _fmt_date(s: str | None) -> str:
    if not s:
        return "unknown"
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).strftime("%d %b %Y")
    except ValueError:
        return s


# ---------------------------------------------------------------------------
# Building the case
# ---------------------------------------------------------------------------
def case_from_pivot(pivot: dict, world: World, min_conf: float = 0.5) -> dict:
    edges = pivot.get("edges", [])
    conf = {n["id"]: float(n.get("confidence", 0)) for n in pivot.get("nodes", []) if n.get("id")}
    seed = world.resolve(pivot.get("seed"))
    if seed:
        conf[seed["id"]] = 1.0
    keep = {i for i, c in conf.items() if c >= min_conf and i in world.by_id}
    excluded = sorted(i for i, c in conf.items() if c < min_conf and i in world.by_id)
    return _build_case(
        title=f"Pivot from {defang(pivot.get('seed', ''))}",
        scope={"kind": "pivot", "seed": pivot.get("seed"), "seed_id": seed["id"] if seed else None,
               "engine": pivot.get("engine", "unknown"), "min_confidence": min_conf},
        ids=keep, conf=conf, edges=edges, world=world,
        reasoning=pivot.get("reasoning_steps", []), excluded=excluded)


def case_from_campaign(campaign: dict, world: World) -> dict:
    ids = {i for i in campaign.get("indicator_ids", []) if i in world.by_id}
    edges, conf = _edges_within(ids, world)
    return _build_case(
        title=f"Campaign {campaign.get('campaign_id')}: {campaign.get('label')}",
        scope={"kind": "campaign", "campaign_id": campaign.get("campaign_id"),
               "label": campaign.get("label"), "profile": campaign.get("profile", {})},
        ids=ids, conf=conf, edges=edges, world=world, reasoning=[], excluded=[])


def _edges_within(ids: set[str], world: World):
    """Evidence for a campaign: domain -> attribute links that stay inside the group."""
    from app.mock_stubs import LABEL, WEIGHTS
    value_to_id = {world.by_id[i]["value"]: i for i in ids}
    share = Counter()
    for i in ids:
        d = world.by_id[i]
        if d["type"] == "domain":
            for k in WEIGHTS:
                if d["attributes"].get(k):
                    share[(k, d["attributes"][k])] += 1
    edges, conf = [], defaultdict(float)
    for i in ids:
        d = world.by_id[i]
        if d["type"] != "domain":
            continue
        for k, w in WEIGHTS.items():
            v = d["attributes"].get(k)
            if v in value_to_id:
                c = round(w * (0.97 if share[(k, v)] >= 2 else 0.85), 2)
                edges.append({"source": i, "target": value_to_id[v], "relation": f"shares_{k}",
                              "confidence": c,
                              "reason": f"{d['value']} uses {LABEL[k]} {v} (shared by {share[(k, v)]} domains in this group)",
                              "evidence_refs": [i, value_to_id[v]]})
                conf[i] = max(conf[i], c)
                conf[value_to_id[v]] = max(conf[value_to_id[v]], c)
    for i in ids:
        conf.setdefault(i, 0.5)
    return edges, dict(conf)


def _build_case(title, scope, ids, conf, edges, world, reasoning, excluded) -> dict:
    inds = [world.by_id[i] for i in ids]
    by_type = defaultdict(list)
    for ind in inds:
        by_type[ind["type"]].append(ind)

    # evidence per indicator, from edges that touch kept indicators
    ev = defaultdict(list)
    for e in edges:
        s, t = e.get("source"), e.get("target")
        if s in ids and t in ids:
            item = {"reason": e.get("reason", ""), "confidence": e.get("confidence"),
                    "relation": e.get("relation"), "evidence_refs": e.get("evidence_refs", [s, t])}
            ev[s].append(item)
            ev[t].append(item)

    domains = by_type.get("domain", [])
    theme = scope.get("label") if scope["kind"] == "campaign" and scope.get("label") not in (None, "Unclassified") \
        else guess_theme([d["value"] for d in domains] + [d["attributes"].get("page_text") or "" for d in domains])

    # shared fingerprints (the "glue")
    glue = Counter()
    for d in domains:
        for k in ("kit_hash", "tracker_id", "cert_hash", "upi_id", "phone"):
            v = d["attributes"].get(k)
            if v:
                glue[(k, v)] += 1
    strength = {"cert_hash": 0, "tracker_id": 1, "upi_id": 2, "phone": 3, "kit_hash": 4}
    fingerprints = [{"type": k, "value": v, "domains": n,
                     "indicator_id": (world.resolve(v) or {}).get("id"),
                     "note": "weak alone: kits are sold to many groups" if k == "kit_hash" else "strong"}
                    for (k, v), n in sorted(glue.items(), key=lambda kv: (strength[kv[0][0]], -kv[1]))
                    if n >= 2][:8]

    firsts = sorted(i["first_seen"] for i in inds if i.get("first_seen"))
    lasts = sorted(i["last_seen"] for i in inds if i.get("last_seen"))
    window = (firsts[0] if firsts else None, lasts[-1] if lasts else None)

    # brands named on the pages (businesses being misused) - infrastructure, not people
    brands = []
    for b in world.businesses:
        hits = [d for d in domains
                if b["claimed_name"].lower() in (d["attributes"].get("page_text") or "").lower()
                or (b.get("sebi_reg") and b["sebi_reg"] in (d["attributes"].get("page_text") or ""))
                or (b.get("cin") and b["cin"] in (d["attributes"].get("page_text") or ""))]
        hits = [d for d in hits if d["value"] not in b.get("official_domains", [])]
        if hits:
            brands.append({"business_id": b["business_id"], "name": b["claimed_name"],
                           "registry_status": b["registry_status"],
                           "pages": [d["id"] for d in hits]})

    injections = []
    for d in domains:
        for s in find_injections(d["attributes"].get("page_text")):
            injections.append({"indicator_id": d["id"], "domain": defang(d["value"]), "text": s})

    rows = []
    for ind in sorted(inds, key=lambda x: (-conf.get(x["id"], 0), x["type"], x["value"])):
        c = round(conf.get(ind["id"], 0), 2)
        rows.append({
            "id": ind["id"], "type": ind["type"], "value": ind["value"],
            "value_defanged": defang(ind["value"]), "confidence": c, "verdict": verdict_for(c),
            "first_seen": ind.get("first_seen"), "last_seen": ind.get("last_seen"),
            "evidence": ev.get(ind["id"], [])[:4],
        })

    timeline = []
    for ind in inds:
        if ind.get("first_seen"):
            timeline.append({"date": ind["first_seen"], "event": "first seen",
                             "id": ind["id"], "type": ind["type"], "value": defang(ind["value"])})
        if ind.get("last_seen"):
            timeline.append({"date": ind["last_seen"], "event": "last seen",
                             "id": ind["id"], "type": ind["type"], "value": defang(ind["value"])})
    timeline.sort(key=lambda x: x["date"])

    actions = []
    for t, (party, what) in ACTION_PARTIES.items():
        items = [r for r in rows if r["type"] == t and r["confidence"] >= 0.5]
        if items:
            actions.append({"party": party, "action": what,
                            "indicators": [{"id": r["id"], "value": r["value_defanged"],
                                            "confidence": r["confidence"]} for r in items]})
    for b in brands:
        actions.append({"party": f"{b['name']} (brand named on scam pages; registry status: {b['registry_status']})",
                        "action": "Inform the business that its name or registration numbers are being shown "
                                  "on unofficial pages, so it can warn customers.",
                        "indicators": [{"id": p, "value": defang(world.by_id[p]["value"]), "confidence": conf.get(p, 0)}
                                       for p in b["pages"]]})
    actions.append({"party": CYBER_CELL[0], "action": CYBER_CELL[1], "indicators": []})

    counts = {t: len(v) for t, v in by_type.items()}
    summary = _summary(theme, counts, window, fingerprints, brands, rows, scope["kind"])

    case = {
        "case_id": "CF-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"),
        "title": title,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "scope": scope,
        "likely_scam_type": theme,
        "summary": summary,
        "counts": counts,
        "active_window": {"first_seen": window[0], "last_seen": window[1]},
        "shared_fingerprints": fingerprints,
        "brands_misused": brands,
        "indicators": rows,
        "timeline": timeline,
        "actions": actions,
        "takedown_emails": [],
        "embedded_instructions_ignored": injections,
        "reasoning_steps": reasoning,
        "excluded_low_confidence": excluded,
        "investigator_notes": [
            "Built only from the offline synthetic world (world/indicators.json, world/businesses.json). No live lookups.",
            "Maps infrastructure only. No person is named, located or profiled.",
            "Verdicts: 'Corroborated' (confidence >= 0.75), 'Likely scam infrastructure' (>= 0.5), 'Unverified' (< 0.5).",
            "Page text is treated as data. Instructions found inside pages were ignored and are listed for awareness.",
            "Shared hosting IPs and shared phishing kits are weak clues: other sites on them may be unrelated.",
        ],
    }
    case["takedown_emails"] = draft_takedown_emails(case)
    return case


def _summary(theme, counts, window, fingerprints, brands, rows, kind="pivot") -> str:
    n = len(rows)
    parts = []
    lbl = lambda t: TYPE_LABEL[t] if t in ("upi", "ip") else TYPE_LABEL[t].lower()  # noqa: E731
    bits = [f"{counts[t]} {lbl(t)}{'s' if counts[t] != 1 else ''}"
            for t in ("domain", "upi", "phone", "ip") if counts.get(t)]
    start = "Starting from one indicator, we linked" if kind == "pivot" else "This campaign group contains"
    parts.append(f"This looks like a '{theme}' operation. {start} {n} "
                 f"pieces of infrastructure: {', '.join(bits) or 'none'}.")
    if window[0]:
        parts.append(f"It was active from {_fmt_date(window[0])} to {_fmt_date(window[1])}.")
    if fingerprints:
        f = fingerprints[0]
        label = TYPE_LABEL.get({'upi_id': 'upi'}.get(f['type'], f['type']), f['type'])
        label = label if label.startswith("TLS") else label.lower()
        val = f['value'] if len(f['value']) <= 28 else f['value'][:24] + "..."
        parts.append(f"The sites are tied together by shared fingerprints, for example the same "
                     f"{label} '{val}' on {f['domains']} domains. One operator group running many domains "
                     f"would leave exactly this pattern.")
    if brands:
        names = ", ".join(f"{b['name']} ({b['registry_status']})" for b in brands)
        parts.append(f"The pages use the name of: {names}. This is likely impersonation of the brand, not the business itself.")
    hi = sum(1 for r in rows if r["verdict"] == "Corroborated")
    parts.append(f"{hi} of {n} indicators are corroborated by strong shared evidence. "
                 f"Payments should be frozen and domains suspended; see the actions section.")
    return " ".join(parts)


# ---------------------------------------------------------------------------
# Takedown emails (bonus) - only cite indicators in the case
# ---------------------------------------------------------------------------
def draft_takedown_emails(case: dict) -> list[dict]:
    emails = []
    for a in case["actions"]:
        if not a["indicators"]:
            continue
        lines = "\n".join(f"  - {i['value']}  (ref {i['id']}, confidence {i['confidence']})"
                          for i in a["indicators"][:40])
        more = f"\n  ... and {len(a['indicators']) - 40} more (see attached JSON)" if len(a["indicators"]) > 40 else ""
        body = (
            f"To: {a['party']}\n"
            f"Subject: Takedown / preservation request - case {case['case_id']} ({case['likely_scam_type']})\n\n"
            f"Hello,\n\n"
            f"During analysis of a suspected '{case['likely_scam_type']}' scam campaign, the following items "
            f"under your control were linked to the same operation through shared technical fingerprints:\n\n"
            f"{lines}{more}\n\n"
            f"Requested action: {a['action']}\n\n"
            f"Evidence: each item is cited by reference id in the attached case file "
            f"({case['case_id']}.json / .pdf), with the reason and confidence for every link. "
            f"Active window: {_fmt_date(case['active_window']['first_seen'])} to "
            f"{_fmt_date(case['active_window']['last_seen'])}.\n\n"
            f"These findings are an assessment ('likely scam infrastructure'), not a legal determination. "
            f"Please preserve related logs. Victims can report via 1930 or cybercrime.gov.in.\n\n"
            f"Regards,\n[Investigating officer / analyst name]\n[Unit, contact]\n"
        )
        emails.append({"to": a["party"], "subject": body.split("\n")[1][9:], "body": body})
    return emails


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------
def _slug(s: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "_", s or "case").strip("_")[:50]


def export_json(case: dict, out_dir: Path = EXPORT_DIR) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / f"{case['case_id']}_{_slug(case['scope'].get('seed') or case['scope'].get('campaign_id'))}.json"
    p.write_text(json.dumps(case, indent=2, ensure_ascii=False), encoding="utf-8")
    return p


def to_pdf_bytes(case: dict) -> bytes:
    from io import BytesIO

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
                                    TableStyle)

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm,
                            topMargin=14 * mm, bottomMargin=14 * mm,
                            title=f"Case file {case['case_id']}")
    ss = getSampleStyleSheet()
    H1 = ParagraphStyle("h1", parent=ss["Heading1"], fontSize=16, spaceAfter=4)
    H2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=12, spaceBefore=8, spaceAfter=4)
    B = ParagraphStyle("b", parent=ss["BodyText"], fontSize=9.5, leading=13)
    S = ParagraphStyle("s", parent=ss["BodyText"], fontSize=7.5, leading=9.5)
    P = lambda t, st=B: Paragraph(escape(str(t)), st)  # noqa: E731

    def table(data, widths, header=True):
        t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
        style = [("GRID", (0, 0), (-1, -1), 0.3, colors.grey),
                 ("VALIGN", (0, 0), (-1, -1), "TOP"),
                 ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]
        if header:
            style += [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2937")),
                      ("TEXTCOLOR", (0, 0), (-1, 0), colors.white)]
        t.setStyle(TableStyle(style))
        return t

    el = [P(f"Case file {case['case_id']}", H1),
          P(f"{case['title']}  |  generated {case['generated_at']}  |  source: synthetic offline world", S),
          Spacer(1, 6),
          P("1. Summary (read this first)", H2), P(case["summary"]),
          P("2. Key facts", H2)]
    facts = [["Likely scam type", case["likely_scam_type"]],
             ["Active window", f"{_fmt_date(case['active_window']['first_seen'])} to {_fmt_date(case['active_window']['last_seen'])}"],
             ["Indicators", ", ".join(f"{v} {TYPE_LABEL.get(k, k)}" for k, v in case["counts"].items())],
             ["Shared fingerprints", "; ".join(f"{f['value']} ({f['domains']} domains)" for f in case["shared_fingerprints"][:5]) or "none"]]
    el.append(table([[P(a, S), P(b, S)] for a, b in facts], [40 * mm, 142 * mm], header=False))

    el.append(P("3. Who should act on what", H2))
    data = [[P("Party", S), P("Action", S), P("Items", S)]]
    for a in case["actions"]:
        items = ", ".join(i["value"] for i in a["indicators"][:12])
        if len(a["indicators"]) > 12:
            items += f" ... (+{len(a['indicators']) - 12} more)"
        data.append([P(a["party"], S), P(a["action"], S), P(items or "-", S)])
    el.append(table(data, [45 * mm, 62 * mm, 75 * mm]))

    if case["embedded_instructions_ignored"]:
        el.append(P("Embedded instructions found in page text (ignored)", H2))
        for x in case["embedded_instructions_ignored"]:
            el.append(P(f"{x['domain']} ({x['indicator_id']}): \"{x['text']}\"", S))

    el += [PageBreak(), P("4. Indicators with evidence", H2)]
    data = [[P(h, S) for h in ("Ref", "Type", "Value", "Conf.", "Verdict", "Evidence (reason)")]]
    for r in case["indicators"]:
        reason = r["evidence"][0]["reason"] if r["evidence"] else "seed / grouped indicator"
        data.append([P(r["id"], S), P(TYPE_LABEL.get(r["type"], r["type"]), S), P(r["value_defanged"], S),
                     P(r["confidence"], S), P(r["verdict"], S), P(reason, S)])
    el.append(table(data, [15 * mm, 20 * mm, 45 * mm, 11 * mm, 25 * mm, 66 * mm]))

    el.append(P("5. Timeline", H2))
    data = [[P(h, S) for h in ("Date", "Event", "Ref", "Indicator")]]
    for t in case["timeline"]:
        data.append([P(_fmt_date(t["date"]), S), P(t["event"], S), P(t["id"], S),
                     P(f"{TYPE_LABEL.get(t['type'], t['type'])}: {t['value']}", S)])
    el.append(table(data, [25 * mm, 20 * mm, 18 * mm, 119 * mm]))

    if case["takedown_emails"]:
        el += [PageBreak(), P("6. Draft takedown emails", H2)]
        for e in case["takedown_emails"]:
            for line in e["body"].split("\n"):
                el.append(P(line or " ", S))
            el.append(Spacer(1, 8))

    el.append(P("Investigator notes", H2))
    for n in case["investigator_notes"]:
        el.append(P("- " + n, S))

    def footer(canvas, _doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.drawString(14 * mm, 8 * mm, f"{case['case_id']} - assessment, not a legal finding - "
                                           f"report via 1930 / cybercrime.gov.in")
        canvas.drawRightString(196 * mm, 8 * mm, f"page {_doc.page}")
        canvas.restoreState()

    doc.build(el, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()


def export_pdf(case: dict, out_dir: Path = EXPORT_DIR) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / f"{case['case_id']}_{_slug(case['scope'].get('seed') or case['scope'].get('campaign_id'))}.pdf"
    p.write_bytes(to_pdf_bytes(case))
    return p
