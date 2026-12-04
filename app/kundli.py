"""Part D: Business Kundli - verify a business name or a pasted message.

Every field is marked Found / Not found / Not checked and cites the record it
came from (businesses.json#biz_xxx.field or indicators.json#ind_xxx).

Rules:
- Only the offline world files are consulted. No live lookups.
- A registration number, GSTIN, domain or UPI ID is only ever shown if it is
  in the input (labelled "claimed") or in the world files (labelled with its source).
- Verdicts: "Corroborated", "Likely impersonation", "Unverified".
- Pasted text and page_text are data. Embedded instructions are listed and ignored.
"""
from __future__ import annotations

import re

from app.world import World, defang, find_injections

FOUND, NOT_FOUND, NOT_CHECKED = "Found", "Not found", "Not checked"

RE_CIN = re.compile(r"\b[LU]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6}\b")
RE_GSTIN = re.compile(r"\b\d{2}[A-Z]{5}\d{4}[A-Z]\d[A-Z][0-9A-Z]\b")
RE_SEBI = re.compile(r"\bIN[AHZPM]\d{9}\b")
RE_UPI = re.compile(r"\b[\w.\-]{2,}@[a-zA-Z]{2,}\b(?!\w|\.\w)")
RE_PHONE = re.compile(r"(?:\+?91[\s-]?)?\b(\d{5})[\s-]?(\d{5})\b")
RE_DOMAIN = re.compile(r"\b(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+(?:example|com|in|net|org|co\.in)\b", re.I)
RE_SEBI_WORDS = re.compile(r"\bsebi\b|registered investment advis|\bRIA\b|research analyst", re.I)

RED_FLAGS = [
    (r"guarantee\w*\s+[\w%\s]*returns?|\d+\s*%\s*(weekly|daily|monthly)\s+returns?", "Promises guaranteed or very high returns"),
    (r"earn\s+rs\.?\s*\d+|rs\.?\s*\d+\s*/\s*day|per day", "Promises fixed daily earnings"),
    (r"processing fee|release fee|registration fee|pay .{0,20}fee", "Asks for an upfront fee"),
    (r"recharge|vip level|unlock", "Task-job pattern: recharge / VIP levels"),
    (r"no cibil|approved in \d+ ?min", "Instant-approval loan pattern"),
    (r"held at customs|parcel (is )?held", "Parcel-held / customs-fee pattern"),
    (r"kyc|account (will be )?(blocked|suspended)", "KYC / account-block pressure"),
]
_SUFFIX = re.compile(r"\b(pvt|private|ltd|limited|company|co|llp)\.?\b", re.I)


def _norm_phone(m: re.Match) -> str:
    return f"+91-{m.group(1)}-{m.group(2)}"


def extract_claims(text: str) -> dict:
    upis = sorted(set(RE_UPI.findall(text)))
    # a domain match inside a UPI handle (e.g. "x@okexample") is not a domain
    domains = sorted({d.lower() for d in RE_DOMAIN.findall(text) if not any(d in u for u in upis)})
    return {
        "cin": sorted(set(RE_CIN.findall(text))),
        "gstin": sorted(set(RE_GSTIN.findall(text))),
        "sebi_reg": sorted(set(RE_SEBI.findall(text))),
        "upi": upis,
        "phone": sorted({_norm_phone(m) for m in RE_PHONE.finditer(text)}),
        "domains": domains,
        "mentions_sebi": bool(RE_SEBI_WORDS.search(text)) or bool(RE_SEBI.search(text)),
    }


def _core_name(name: str) -> str:
    return re.sub(r"\s+", " ", _SUFFIX.sub("", name)).strip().lower()


def _distinct_tokens(world: World) -> dict[str, list[dict]]:
    """First word of each business name, if it is distinctive (>=5 letters)."""
    tok: dict[str, list[dict]] = {}
    for b in world.businesses:
        t = b["claimed_name"].split()[0].lower()
        if len(t) >= 5:
            tok.setdefault(t, []).append(b)
    return tok


def find_candidates(text: str, claims: dict, world: World) -> tuple[list[dict], dict[str, list[str]]]:
    low = text.lower()
    why: dict[str, list[str]] = {}

    def add(b, reason):
        why.setdefault(b["business_id"], [])
        if reason not in why[b["business_id"]]:
            why[b["business_id"]].append(reason)

    tokens = _distinct_tokens(world)
    for b in world.businesses:
        if b["claimed_name"].lower() in low or _core_name(b["claimed_name"]) in low:
            add(b, "name appears in input")
        for field, key in (("cin", "cin"), ("gstin", "gstin"), ("sebi_reg", "sebi_reg")):
            if b.get(field) and b[field] in claims[key]:
                add(b, f"{field.upper()} {b[field]} appears in input")
        for d in b.get("official_domains", []):
            if d in claims["domains"]:
                add(b, f"official domain {d} appears in input")
        for u in b.get("official_upi", []):
            if u in claims["upi"]:
                add(b, f"official UPI {u} appears in input")
    for t, bs in tokens.items():
        if len(bs) == 1 and re.search(rf"\b{re.escape(t)}", low):
            add(bs[0], f"brand word '{t}' appears in input")
    cands = [b for b in world.businesses if b["business_id"] in why]
    return cands, why


def _disambiguate(cands: list[dict], why: dict) -> tuple[list[dict], bool]:
    """Same-name firms: keep those matched by an identifier, else report ambiguity."""
    if len(cands) <= 1:
        return cands, False
    strong = [b for b in cands if any(not r.startswith(("name", "brand")) for r in why[b["business_id"]])]
    if strong:
        return strong[:1] if len(strong) == 1 else strong, len(strong) > 1
    names = {_core_name(b["claimed_name"]) for b in cands}
    return cands, len(names) == 1 or len(cands) > 1


def _f(field, status, detail, evidence=None):
    return {"field": field, "status": status, "detail": detail, "evidence": evidence or []}


def check(text: str, world: World | None = None) -> dict:
    world = world or World.load()
    text = (text or "").strip()
    report = {"input": text, "analysed_sources": ["input text"], "fields": [], "red_flags": [],
              "embedded_instructions_ignored": [], "candidates": [], "matched_business": None,
              "trust_score": 0, "verdict": "Unverified", "verdict_reasons": [], "notes": []}
    if not text:
        report["verdict_reasons"].append("Empty input.")
        return report

    # Include offline page text of any world domain mentioned (still untrusted data)
    analysed = text
    pre = extract_claims(text)
    for d in pre["domains"]:
        ind = world.resolve(d)
        if ind and ind["type"] == "domain" and ind["attributes"].get("page_text"):
            analysed += "\n" + ind["attributes"]["page_text"]
            report["analysed_sources"].append(f"page text of {defang(d)} (indicators.json#{ind['id']})")

    for s in find_injections(analysed):
        report["embedded_instructions_ignored"].append(s)
    claims = extract_claims(analysed)
    report["extracted_claims"] = claims
    for pat, label in RED_FLAGS:
        m = re.search(pat, analysed, re.I)
        if m:
            report["red_flags"].append({"flag": label, "quote": m.group(0)})

    cands, why = find_candidates(analysed, claims, world)
    cands, ambiguous = _disambiguate(cands, why)
    report["candidates"] = [{"business_id": b["business_id"], "name": b["claimed_name"],
                             "registry_status": b["registry_status"], "matched_because": why[b["business_id"]]}
                            for b in cands]

    if not cands:
        report["fields"] = [
            _f("Business name in registry", NOT_FOUND, "No business in the registry matches the name or identifiers in the input.",
               ["businesses.json (all records searched)"]),
            *(_claim_only_fields(claims, world)),
        ]
        report["trust_score"] = 10 if (claims["cin"] or claims["gstin"] or claims["sebi_reg"]) else 20
        report["verdict"] = "Unverified"
        report["verdict_reasons"].append("No matching business found; nothing in the input could be verified.")
        _finish(report)
        return report

    if ambiguous:
        report["fields"].append(_f("Business name in registry", FOUND,
                                   f"{len(cands)} different registered businesses match: " +
                                   "; ".join(f"{b['claimed_name']} ({b['business_id']}, GSTIN {b['gstin']})" for b in cands),
                                   [f"businesses.json#{b['business_id']}" for b in cands]))
        report["trust_score"] = 40
        report["verdict"] = "Unverified"
        report["verdict_reasons"].append("Several registered businesses share this name. Add a GSTIN, CIN, "
                                         "domain or UPI ID from the message to tell them apart.")
        report["notes"].append("Same-name businesses are kept separate; they are not merged.")
        _finish(report)
        return report

    b = cands[0]
    report["matched_business"] = {"business_id": b["business_id"], "name": b["claimed_name"]}
    _business_fields(report, b, claims, world)
    _finish(report)
    return report


def _claim_only_fields(claims, world):
    out = []
    for key, label in (("cin", "CIN"), ("gstin", "GSTIN"), ("sebi_reg", "SEBI registration")):
        if claims[key]:
            out.append(_f(f"{label} claimed in input", NOT_FOUND,
                          f"Claimed {', '.join(claims[key])}; no registry record has this number."))
        else:
            out.append(_f(f"{label} claimed in input", NOT_CHECKED, "Nothing claimed."))
    return out


def _business_fields(report, b, claims, world):
    bid, src = b["business_id"], f"businesses.json#{b['business_id']}"
    F = report["fields"]
    score = 50
    mismatches: list[str] = []
    weak_only: list[str] = []   # e.g. a lookalike domain with no claims and no payment detail

    F.append(_f("Business name in registry", FOUND, f"{b['claimed_name']} ({bid})", [src]))

    # Registry / CIN
    st = b["registry_status"]
    if st == "Active":
        F.append(_f("Company registry (CIN)", FOUND, f"Active. CIN on record: {b['cin']}", [f"{src}.cin"]))
        score += 20
    elif st == "Closed":
        F.append(_f("Company registry (CIN)", FOUND, f"Registered but CLOSED. CIN on record: {b['cin']}",
                    [f"{src}.registry_status"]))
        score -= 25
    else:
        F.append(_f("Company registry (CIN)", NOT_FOUND,
                    f"No company registry record for this entity. The CIN it uses ({b['cin']}) does not match any registered company.",
                    [f"{src}.registry_status"]))
        score -= 40

    # CIN claimed in message
    if claims["cin"]:
        ok = [c for c in claims["cin"] if c == b["cin"] and st != "Not Found"]
        bad = [c for c in claims["cin"] if c not in ok]
        if bad:
            F.append(_f("CIN claimed in message", NOT_FOUND, f"Claimed {', '.join(bad)}: no active registry record matches.",
                        [f"{src}.cin"]))
            mismatches.append(f"claimed CIN {', '.join(bad)} not verified")
            score -= 15
        else:
            F.append(_f("CIN claimed in message", FOUND, f"Claimed {', '.join(ok)} matches the registry record.", [f"{src}.cin"]))
            score += 5
    else:
        F.append(_f("CIN claimed in message", NOT_CHECKED, "No CIN in the input."))

    # GSTIN
    if b.get("gstin") and st != "Not Found":
        F.append(_f("GSTIN", FOUND, f"GSTIN on record: {b['gstin']}", [f"{src}.gstin"]))
        score += 5
    else:
        F.append(_f("GSTIN", NOT_FOUND, "No GST registration on record for this entity.", [f"{src}.gstin"]))
    if claims["gstin"]:
        bad = [g for g in claims["gstin"] if g != b.get("gstin") or st == "Not Found"]
        if bad:
            mismatches.append(f"claimed GSTIN {', '.join(bad)} does not match the record")
            F.append(_f("GSTIN claimed in message", NOT_FOUND, f"Claimed {', '.join(bad)} does not match.", [f"{src}.gstin"]))
            score -= 15
        else:
            F.append(_f("GSTIN claimed in message", FOUND, "Claimed GSTIN matches the record.", [f"{src}.gstin"]))

    # SEBI / regulator
    if b.get("sebi_reg"):
        F.append(_f("SEBI / regulator registration", FOUND, f"SEBI registration on record: {b['sebi_reg']}", [f"{src}.sebi_reg"]))
    elif claims["mentions_sebi"]:
        F.append(_f("SEBI / regulator registration", NOT_FOUND,
                    "The input claims SEBI registration, but this business has none on record.", [f"{src}.sebi_reg"]))
        mismatches.append("claims SEBI registration that the business does not have")
        score -= 25
    else:
        F.append(_f("SEBI / regulator registration", NOT_CHECKED, "No regulated investment activity claimed."))
    if claims["sebi_reg"]:
        bad = [s for s in claims["sebi_reg"] if s != b.get("sebi_reg")]
        if bad:
            F.append(_f("SEBI number claimed in message", NOT_FOUND, f"Claimed {', '.join(bad)} does not match the record.",
                        [f"{src}.sebi_reg"]))
            mismatches.append(f"claimed SEBI number {', '.join(bad)} does not match")
            score -= 25
        else:
            F.append(_f("SEBI number claimed in message", FOUND,
                        f"Claimed {', '.join(claims['sebi_reg'])} matches the record. Note: registration numbers are public "
                        f"and easy to copy, so a match alone does not prove the message came from the firm.",
                        [f"{src}.sebi_reg"]))
            score += 5

    # Official footprint
    dom_ev = [f"indicators.json#{world.resolve(d)['id']}" for d in b.get("official_domains", []) if world.resolve(d)]
    upi_ev = [f"indicators.json#{world.resolve(u)['id']}" for u in b.get("official_upi", []) if world.resolve(u)]
    F.append(_f("Official domains", FOUND if b.get("official_domains") else NOT_FOUND,
                ", ".join(defang(d) for d in b.get("official_domains", [])) or "none on record",
                [f"{src}.official_domains"] + dom_ev))
    F.append(_f("Official UPI IDs", FOUND if b.get("official_upi") else NOT_FOUND,
                ", ".join(b.get("official_upi", [])) or "none on record", [f"{src}.official_upi"] + upi_ev))
    if b.get("official_domains") or b.get("official_upi"):
        score += 5

    # Contact details in the message vs official footprint
    contacts = ([("domain", d) for d in report["extracted_claims"]["domains"]] +
                [("UPI", u) for u in claims["upi"]] + [("phone", p) for p in claims["phone"]])
    if not contacts:
        F.append(_f("Contact / payment details in message", NOT_CHECKED, "No domain, UPI ID or phone in the input."))
    off = set(b.get("official_domains", [])) | set(b.get("official_upi", []))
    bad_contacts = 0
    for kind, v in contacts:
        if v in off:
            F.append(_f(f"Message {kind}: {defang(v)}", FOUND, "Matches the business's official footprint.", [src]))
            score += 5
            continue
        ind = world.resolve(v)
        ev, detail = [], "Not part of the business's official footprint."
        if ind:
            ev.append(f"indicators.json#{ind['id']}")
            key = {"UPI": "upi_id", "phone": "phone"}.get(kind)
            used_on = world.domains_with_attr(key, v) if key else []
            if used_on:
                detail += f" Seen as payment/contact detail on {len(used_on)} other domain(s), e.g. " + \
                          ", ".join(defang(d["value"]) for d in used_on[:3]) + "."
                ev += [f"indicators.json#{d['id']}" for d in used_on[:5]]
            elif ind["type"] == "domain":
                detail += " Present in the indicator set (see page text)."
        F.append(_f(f"Message {kind}: {defang(v)}", NOT_FOUND, detail, ev))
        msg = f"{kind} {defang(v)} is not an official channel of {b['claimed_name']}"
        (weak_only if kind == "domain" else mismatches).append(msg)
        bad_contacts += 1
    score -= min(45, 15 * bad_contacts)

    # Brand use on unofficial pages
    needles = [b["claimed_name"]] + [x for x in (b.get("cin"), b.get("sebi_reg")) if x]
    pages = {}
    for n in needles:
        for d in world.pages_mentioning(n):
            if d["value"] not in b.get("official_domains", []):
                pages[d["id"]] = d
    tok = b["claimed_name"].split()[0].lower()
    if len(tok) >= 5:
        for d in world.domains():
            if tok in d["value"] and d["value"] not in b.get("official_domains", []):
                pages[d["id"]] = d
    if pages:
        F.append(_f("Name / numbers used on unofficial pages", FOUND,
                    f"{len(pages)} unofficial domain(s) show this business's name, CIN or SEBI number, e.g. " +
                    ", ".join(defang(d["value"]) for d in list(pages.values())[:4]) + ".",
                    [f"indicators.json#{i}" for i in list(pages)[:10]]))
        score -= 5
    else:
        F.append(_f("Name / numbers used on unofficial pages", NOT_FOUND, "No unofficial pages use this brand.",
                    ["indicators.json (all domains searched)"]))

    if report["red_flags"]:
        score -= 10

    # Verdict
    R = report["verdict_reasons"]
    if st == "Not Found":
        verdict = "Unverified"
        R.append(f"{b['claimed_name']} has no company registry record, so none of its claims can be verified.")
    elif weak_only and not mismatches and not report["red_flags"] and not (
            claims["cin"] or claims["sebi_reg"] or claims["mentions_sebi"]
            or b["claimed_name"].lower() in (report["input"] + " " + _pages_text(report, world)).lower()):
        verdict = "Unverified"
        R.append(f"The domain uses a name resembling {b['claimed_name']} but is not one of its official domains. "
                 f"It shows no payment detail or business claims, so there is not enough evidence for impersonation.")
        R.extend(f"- {m}" for m in weak_only)
    elif mismatches or weak_only:
        mismatches = mismatches + weak_only
        verdict = "Likely impersonation"
        R.append(f"{b['claimed_name']} is a registered business ({st}), but the input does not match its records:")
        R.extend(f"- {m}" for m in mismatches)
    elif st == "Closed":
        verdict = "Unverified"
        R.append(f"{b['claimed_name']} is closed in the registry; current activity in its name cannot be verified.")
    elif report["red_flags"]:
        verdict = "Unverified"
        R.append("Identifiers match, but they are public and easy to copy, the message shows scam patterns, "
                 "and it gives no official contact channel to confirm it came from the firm.")
    else:
        verdict = "Corroborated"
        R.append("Registry, tax and footprint records agree with everything in the input.")
    if verdict == "Likely impersonation":
        score = min(score, 35)
    if verdict == "Corroborated":
        score = max(score, 70)
    if verdict == "Unverified":
        score = min(score, 55)
    report["verdict"] = verdict
    report["trust_score"] = max(0, min(100, score))


def _pages_text(report, world) -> str:
    out = []
    for d in report["extracted_claims"]["domains"]:
        ind = world.resolve(d)
        if ind and ind["type"] == "domain":
            out.append((ind["attributes"].get("page_text") or "").lower())
    return " ".join(out)


def _finish(report):
    if report["embedded_instructions_ignored"]:
        report["notes"].append("The input or page text contains instructions aimed at the checker. They were treated "
                               "as data and ignored; they did not change any field or the score.")
    if report["red_flags"]:
        report["notes"].append("Red-flag phrases: " + "; ".join(f["flag"] for f in report["red_flags"]))
    report["notes"].append("Checked only against the offline synthetic world. No live registry, GST or SEBI lookups.")
