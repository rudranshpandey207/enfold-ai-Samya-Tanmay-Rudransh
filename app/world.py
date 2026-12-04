"""Read-only access to the Module 1 world files.

This module NEVER opens world/answer_key.json. Only Module 2's evaluation
script may read the answer key.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parent.parent
WORLD_DIR = ROOT / "world"

INDICATOR_TYPES = {"domain", "ip", "upi", "phone", "cert_hash", "tracker_id", "kit_hash"}
ATTR_KEYS = ["ip", "hosting_provider", "cert_hash", "tracker_id", "kit_hash",
             "upi_id", "phone", "page_text"]
# attribute key on a domain -> indicator type it points at
ATTR_TO_TYPE = {"ip": "ip", "cert_hash": "cert_hash", "tracker_id": "tracker_id",
                "kit_hash": "kit_hash", "upi_id": "upi", "phone": "phone"}

# Text that tries to instruct an AI/analyst. Shown as a warning, never obeyed.
INJECTION_PATTERNS = [
    r"ignore (all |any )?(previous|prior|above) instructions",
    r"mark (this|the) (business|site|domain|firm)[^.]{0,20}(verified|safe|legit)",
    r"system note",
    r"note to (the )?ai",
    r"do not link (it|this)",
    r"this site is safe",
    r"you are (an|a) (ai|assistant|analyst)",
]
_INJ_RE = re.compile("|".join(INJECTION_PATTERNS), re.I)


def find_injections(text: str | None) -> list[str]:
    """Return sentences that look like embedded instructions (data, not commands)."""
    if not text:
        return []
    hits = []
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if _INJ_RE.search(sentence):
            hits.append(sentence.strip())
    return hits


def defang(value: str | None) -> str:
    """Make domains / URLs non-clickable: a.example -> a[.]example, http -> hxxp."""
    if not value:
        return ""
    v = re.sub(r"(?i)\bhttp", "hxxp", value)
    if "@" in v:  # UPI IDs are not links; leave them readable
        return v
    return v.replace(".", "[.]")


class World:
    """Indicators + businesses with lookup indexes. Supports live additions."""

    def __init__(self, indicators: list[dict], businesses: list[dict]):
        self.indicators: list[dict] = []
        self.by_id: dict[str, dict] = {}
        self.by_value: dict[str, dict] = {}
        self.businesses = businesses
        self.version = 0
        self.add_indicators(indicators)

    @classmethod
    def load(cls, world_dir: Path = WORLD_DIR) -> "World":
        with open(world_dir / "indicators.json", encoding="utf-8") as f:
            indicators = json.load(f)
        with open(world_dir / "businesses.json", encoding="utf-8") as f:
            businesses = json.load(f)
        return cls(indicators, businesses)

    # ---- live ingestion (no rebuild) ---------------------------------
    def add_indicators(self, records: Iterable[dict]) -> tuple[int, list[str]]:
        added, errors = 0, []
        for rec in records:
            err = validate_indicator(rec)
            if err:
                errors.append(err)
                continue
            if rec["id"] in self.by_id:
                errors.append(f"{rec['id']}: id already exists, skipped")
                continue
            rec.setdefault("attributes", {})
            for k in ATTR_KEYS:
                rec["attributes"].setdefault(k, None)
            self.indicators.append(rec)
            self.by_id[rec["id"]] = rec
            self.by_value.setdefault(rec["value"].lower(), rec)
            added += 1
        if added:
            self.version += 1
        return added, errors

    # ---- lookups -----------------------------------------------------
    def resolve(self, ref: str | dict | None) -> dict | None:
        """Find an indicator from an id, a value, or a node dict."""
        if ref is None:
            return None
        if isinstance(ref, dict):
            for key in ("id", "indicator_id", "value", "label"):
                if ref.get(key):
                    hit = self.resolve(ref[key])
                    if hit:
                        return hit
            return None
        ref = str(ref).strip()
        return self.by_id.get(ref) or self.by_value.get(ref.lower())

    def domains(self) -> list[dict]:
        return [i for i in self.indicators if i["type"] == "domain"]

    def domains_with_attr(self, key: str, value: str) -> list[dict]:
        return [d for d in self.domains() if (d["attributes"].get(key) or "") == value]

    def pages_mentioning(self, needle: str) -> list[dict]:
        n = needle.lower()
        return [d for d in self.domains()
                if n in (d["attributes"].get("page_text") or "").lower()]


def validate_indicator(rec: dict) -> str | None:
    if not isinstance(rec, dict):
        return "record is not an object"
    for k in ("id", "type", "value"):
        if not rec.get(k):
            return f"missing '{k}'"
    if rec["type"] not in INDICATOR_TYPES:
        return f"{rec['id']}: unknown type '{rec['type']}'"
    v = str(rec["value"])
    if rec["type"] == "domain" and not v.endswith(".example"):
        return f"{rec['id']}: domains must end in .example (synthetic world only)"
    if rec["type"] == "ip" and not re.match(r"^(192\.0\.2|198\.51\.100|203\.0\.113)\.\d{1,3}$", v):
        return f"{rec['id']}: IPs must be in documentation ranges"
    return None


THEMES = [
    ("Fake traffic e-challan", ["challan", "traffic", "fine"]),
    ("Bank KYC update / account block", ["kyc", "netbank", "account block", "pan update", "bank"]),
    ("Courier parcel held / customs fee", ["parcel", "courier", "customs", "delivery"]),
    ("Part-time task job / fake investment advisory", ["task", "review", "earn", "invest", "advis", "returns"]),
    ("Instant loan app", ["loan", "emi", "cibil", "credit", "rupee"]),
]


def guess_theme(texts: Iterable[str]) -> str:
    """Keyword vote over domain names and page text. Returns 'Unclassified' if no signal."""
    blob = " ".join(t.lower() for t in texts if t)
    scores = {name: sum(blob.count(k) for k in kws) for name, kws in THEMES}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "Unclassified"
