"""Synthetic mock indicators for Module 2 offline development and testing.

All domains use `.example`, IPs use documentation ranges (192.0.2.x, 198.51.100.x,
203.0.113.x), and UPIs/phones are fictional placeholders.
"""
from __future__ import annotations

from typing import Any


def _make_record(
    ind_id: str,
    ind_type: str,
    value: str,
    first_seen: str = "2026-11-20T09:15:00Z",
    last_seen: str = "2026-12-03T18:40:00Z",
    *,
    ip: str | None = None,
    hosting_provider: str | None = None,
    cert_hash: str | None = None,
    tracker_id: str | None = None,
    kit_hash: str | None = None,
    upi_id: str | None = None,
    phone: str | None = None,
    page_text: str | None = None,
) -> dict[str, Any]:
    return {
        "id": ind_id,
        "type": ind_type,
        "value": value,
        "first_seen": first_seen,
        "last_seen": last_seen,
        "attributes": {
            "ip": ip,
            "hosting_provider": hosting_provider,
            "cert_hash": cert_hash,
            "tracker_id": tracker_id,
            "kit_hash": kit_hash,
            "upi_id": upi_id,
            "phone": phone,
            "page_text": page_text,
        },
    }


def get_mock_indicators() -> list[dict[str, Any]]:
    """Return ~60 synthetic indicators covering 3 campaigns and 3 decoy traps."""
    records: list[dict[str, Any]] = []
    idx = 1

    def next_id() -> str:
        nonlocal idx
        s = f"ind_{idx:03d}"
        idx += 1
        return s

    # --- Campaign 1: e-challan (15 domains) ---
    # Multi-step chain: A (ind_001) shares tracker UA-10001-1 with B (ind_002);
    # B shares upi_id challan.chain@okexample with C (ind_003). A and C share nothing directly.
    records.append(
        _make_record(
            next_id(),
            "domain",
            "echallan-pay-mh.example",
            ip="192.0.2.14",
            hosting_provider="ExampleCloud-IN",
            cert_hash="sha256:cert_echallan_a",
            tracker_id="UA-10001-1",
            kit_hash="kit_echallan_v1",
            upi_id="challan.pay1@okexample",
            phone="+91-90000-00101",
            page_text="Pay pending traffic e-challan immediately to avoid license suspension.",
        )
    )
    records.append(
        _make_record(
            next_id(),
            "domain",
            "echallan-fine-mh.example",
            ip="192.0.2.15",
            hosting_provider="ExampleCloud-IN",
            cert_hash="sha256:cert_echallan_b",
            tracker_id="UA-10001-1",
            kit_hash="kit_echallan_v1",
            upi_id="challan.chain@okexample",
            phone="+91-90000-00102",
            page_text="Traffic e-challan notice: settle fine online.",
        )
    )
    records.append(
        _make_record(
            next_id(),
            "domain",
            "echallan-receipt-mh.example",
            ip="192.0.2.16",
            hosting_provider="ExampleCloud-IN",
            cert_hash="sha256:cert_echallan_c",
            tracker_id="UA-10001-9",
            kit_hash="kit_echallan_c",
            upi_id="challan.chain@okexample",
            phone="+91-90000-00103",
            page_text="Download e-challan payment receipt.",
        )
    )
    for n in range(4, 16):
        records.append(
            _make_record(
                next_id(),
                "domain",
                f"echallan-portal-{n:02d}.example",
                ip="192.0.2.14" if n % 2 == 0 else "192.0.2.15",
                hosting_provider="ExampleCloud-IN",
                cert_hash="sha256:cert_echallan_a",
                tracker_id="UA-10001-1",
                kit_hash="kit_echallan_v1",
                upi_id="challan.pay1@okexample",
                phone="+91-90000-00101",
                page_text="Pay pending traffic e-challan immediately.",
            )
        )

    # --- Campaign 2: KYC update (15 domains, shares kit_phishpro_v3 with Courier) ---
    for n in range(1, 16):
        records.append(
            _make_record(
                next_id(),
                "domain",
                f"ekyc-verify-{n:02d}.example",
                ip="198.51.100.16",
                hosting_provider="DocuHost Networks",
                cert_hash="sha256:cert_kyc_1",
                tracker_id="UA-20002-1",
                kit_hash="kit_phishpro_v3",
                upi_id="kyc.verify@okexample",
                phone="+91-90000-00201",
                page_text="PAN-KYC pending. Update KYC to keep netbanking active.",
            )
        )

    # --- Campaign 3: Courier (15 domains, shares kit_phishpro_v3 with KYC) ---
    for n in range(1, 16):
        records.append(
            _make_record(
                next_id(),
                "domain",
                f"courier-customs-{n:02d}.example",
                ip="203.0.113.26",
                hosting_provider="SandboxVPS",
                cert_hash="sha256:cert_courier_1",
                tracker_id="UA-30003-1",
                kit_hash="kit_phishpro_v3",
                upi_id="courier.fee@okexample",
                phone="+91-90000-00301",
                page_text="Meghdoot Couriers: parcel held at customs, pay release fee.",
            )
        )

    # --- Decoy (a): 8 legit sites on shared hosting IP 192.0.2.14 ---
    for n in range(1, 9):
        records.append(
            _make_record(
                next_id(),
                "domain",
                f"local-bakery-{n:02d}.example",
                ip="192.0.2.14",
                hosting_provider="ExampleCloud-IN",
                cert_hash=f"sha256:cert_legit_{n:02d}",
                tracker_id=f"UA-700{n:02d}-1",
                kit_hash=None,
                upi_id=None,
                phone=None,
                page_text="Welcome to our neighborhood shop. Open 9am to 8pm.",
            )
        )

    # --- 7 infrastructure / pivot nodes (total = 45 + 8 + 7 = 60) ---
    records.append(_make_record(next_id(), "ip", "192.0.2.14", ip="192.0.2.14", hosting_provider="ExampleCloud-IN"))
    records.append(_make_record(next_id(), "tracker_id", "UA-10001-1", tracker_id="UA-10001-1"))
    records.append(_make_record(next_id(), "upi", "challan.chain@okexample", upi_id="challan.chain@okexample"))
    records.append(_make_record(next_id(), "phone", "+91-90000-00101", phone="+91-90000-00101"))
    records.append(_make_record(next_id(), "upi", "kyc.verify@okexample", upi_id="kyc.verify@okexample"))
    records.append(_make_record(next_id(), "upi", "courier.fee@okexample", upi_id="courier.fee@okexample"))
    records.append(_make_record(next_id(), "kit_hash", "kit_phishpro_v3", kit_hash="kit_phishpro_v3"))

    return records
