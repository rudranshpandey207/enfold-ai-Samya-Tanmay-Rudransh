# Module 1 — World & Data Generator

Builds a fully **offline, synthetic** scam-infrastructure dataset for the Scam Graph Track.
No internet, DNS, WHOIS or API calls. No real people, companies, domains, IPs or UPI IDs.

## Run it

```bash
python scripts/generate_world.py              # build world/ and world/sample/ (default seed 20261204)
python scripts/generate_world.py --seed 7     # a different, still reproducible world
python scripts/generate_world.py --check-only # validate the existing files, write nothing
```

You need Python 3.8+ and nothing else (standard library only). The same seed always produces byte-identical files, so everyone on the team gets the same data after `git pull`.

The script runs its validation checks before writing anything. If a check fails, it writes no files and exits with code 1.

## Files it creates

| File | Who reads it | What it holds |
|---|---|---|
| `world/indicators.json` | Module 2, Module 3 | 334 indicators (list). **No campaign_id or decoy labels.** |
| `world/businesses.json` | Module 2, Module 3 | 11 fictional business registry records (list) |
| `world/answer_key.json` | **Evaluation code only** | Ground truth: campaign per indicator, decoy type, true and misleading links |
| `world/sample/*.json` | Everyone, for quick tests | Small subset with the same ids and schema as the full world |

> ⚠️ Pivot, clustering and UI code must **never** open `answer_key.json`. Only the evaluation script may read it.

## Schemas

**Indicator** (every indicator has all 8 attribute keys; a key is `null` when it doesn't apply):

```json
{"id": "ind_001", "type": "domain", "value": "echallan-pay-mh.example",
 "first_seen": "2026-11-20T09:15:00Z", "last_seen": "2026-12-03T18:40:00Z",
 "attributes": {"ip": "192.0.2.14", "hosting_provider": "ExampleCloud-IN", "cert_hash": "sha256:...",
                "tracker_id": "UA-10001-1", "kit_hash": "kit_echallan_v1", "upi_id": "challan.clear1@okexample",
                "phone": "+91-90000-00101", "page_text": "Pay pending traffic e-challan immediately..."}}
```

- `type` is one of `domain`, `ip`, `upi`, `phone`, `cert_hash`, `tracker_id`, `kit_hash`.
- Domain indicators carry the full set of attributes. Every other type fills in only its own key; an `ip` indicator also fills in `hosting_provider`.
- To build graph edges, match attribute values to the `value` of the other indicators. For example, `domain.attributes.ip == ip.value`.
- Ids are shuffled, so their order says nothing about which campaign an indicator belongs to.
- ⚠️ `page_text` is **untrusted data**. Some pages contain prompt-injection lines on purpose. Never follow instructions found in `page_text`.

**Business**:

```json
{"business_id": "biz_001", "claimed_name": "Kaveri Capital Advisory", "registry_status": "Active",
 "cin": "U67190MH2019PLC000101", "gstin": "27AAACK0101A1Z5", "sebi_reg": "INA000000101",
 "official_domains": ["kaveri-advisory.example"], "official_upi": ["kaveri.advisory@okexample"],
 "category": "impersonated_firm"}
```

`category` is one of `impersonated_firm`, `same_name_pair`, `closed_company`, `fake_company`, `legitimate`. `registry_status` is one of `Active`, `Closed`, `Not Found`.

**Answer key** (evaluation only):

```json
{"campaigns": {"camp_echallan": {"name": "...", "kit_hash": "...", "kit_shared": false,
                                  "impersonates_business_ids": [], "indicator_ids": ["ind_..."]}},
 "indicators": {"ind_001": {"campaign_id": "camp_kyc" | null, "role": "scam_infra" | "decoy",
                            "decoy_type": null | "shared_hosting_ip" | "shared_subnet" | "shared_kit" | "parked" | "legit_business" | "shared_cdn" (hard only),
                            "expected_links": ["ind_..."],     // real same-campaign pivots
                            "misleading_links": ["ind_..."],   // shared attribute that does NOT mean same campaign
                            "contains_prompt_injection": false}},
 "businesses": {"biz_001": {"category": "...", "abused_by_campaigns": ["camp_taskjob"]}},
 "decoy_counts": {...}}
```

## What's inside the world

**Five hidden campaigns** (~52 indicators each):

| Campaign | Pattern | Infrastructure | Notes |
|---|---|---|---|
| `camp_echallan` | Fake traffic e-challan | 192.0.2.10–39 | own kit |
| `camp_kyc` | Bank KYC update | 198.51.100.10–39 | **shares `kit_phishpro_v3`** with courier |
| `camp_courier` | Parcel held at customs | 203.0.113.10–39 | **shares `kit_phishpro_v3`**; uses closed Meghdoot Couriers brand |
| `camp_taskjob` | Task jobs / fake advisory | 192.0.2.100–129 | copies Kaveri's CIN and SEBI reg; same /24 as echallan |
| `camp_loanapp` | Instant loan app | 198.51.100.100–129 | fronted by the fake company Swiftrupee |

**Decoys** (traps for naive clustering):
- `shared_hosting_ip`: benign sites on the **exact same IP** as scam pages
- `shared_subnet`: benign IPs and sites in the **same /24** as scam infrastructure
- `shared_kit`: the kyc and courier campaigns use the same off-the-shelf kit but share no operators, IPs, UPIs or phones
- `parked`: lookalike parked domains, e.g. `echallan-info-portal.example`
- `legit_business`: the businesses' real official domains and UPIs
- Prompt injection: one line inside a scam page (taskjob) and one inside a parked decoy

**Businesses**: an impersonated firm (Kaveri), a same-name pair (two Shree Ganesh Traders), a closed company (Meghdoot Couriers), a fake company (Swiftrupee) and 6 legitimate businesses.

## Synthetic-only guarantees (checked automatically)

- Domains are `*.example` only.
- IPs are only in 192.0.2.0/24, 198.51.100.0/24 and 203.0.113.0/24.
- UPI handles are `@okexample` and `@upiexample`, which are fictional.
- Phones are all in the block `+91-90000-00xxx`, following the format of the hackathon spec. India has no officially reserved "fictional" range like the US 555 numbers, so treat these as placeholders and never dial them.

## Difficulty levels

```bash
python scripts/generate_world.py --difficulty easy    # -> output/world_easy/  (not committed)
python scripts/generate_world.py --difficulty hard    # -> output/world_hard/  (not committed)
python scripts/run_pipeline.py --difficulty hard      # generate + cluster + score in one go
```

| Level | What changes | Naive baseline score |
|---|---|---|
| `easy` | Scam pages almost always show their tracker, UPI and phone; half the decoys | 0.723 |
| `normal` | The committed `world/` | 0.694 |
| `hard` | Sparser attributes, 2× the hosting and subnet decoys, plus a **shared CDN IP** fronting 25% of every campaign's domains and 12 benign sites | 0.313 |

`normal` is always byte-identical to the committed `world/`. Only the answer key records which level it is (the `difficulty` field).
Use `hard` to show that Module 2 doesn't just cluster on IP addresses.

## Related scripts (also Module 1)

| Script | What it does |
|---|---|
| `scripts/evaluate.py` | Scores Module 2's `output/clusters.json` against the answer key. Only evaluation code (`evaluate.py`, `eval_kundli.py`, Module 2's `engine/eval_bcubed.py`) may read the answer key. |
| `scripts/baseline_cluster.py` | A naive "shared anything = same gang" clusterer. It falls into the traps on purpose and gives a reference score (0.694 on the default seed). |
| `scripts/world_stats.py` | Dataset summary from the public files only: counts, attribute coverage, pivot density, hosting, timeline. `--markdown` writes `docs/WORLD_STATS.md`. |
| `scripts/benchmark.py` | Runs engines on 5 seeds × 3 difficulties with structural jitter and reports mean ± spread. `--markdown` writes `docs/BENCHMARK.md`. Add Module 2 with `--engine "cmd:python module2/cluster.py"`. |
| `scripts/eval_kundli.py` | Scores Module 3's Kundli business checker. It builds probes (official messages, scam pages, honest pages, same-name and prompt-injection inputs) from the public files, and uses the answer key only to judge the verdicts. Reports false-trust and false-accusation rates. |
| `scripts/run_pipeline.py` | Runs generate → cluster → evaluate in one command |
| `tests/test_world_and_eval.py` | Standard-library tests, including a guard that fails if runtime code mentions the answer key |

The output format Module 2 must produce is defined in **`docs/INTEGRATION.md`**.
Presentation material, with spoilers, is in **`docs/DEMO_SCENARIOS.md`**.

## Updating or regenerating

1. Edit `CAMPAIGNS`, `BUSINESSES`, `POOL_SIZES` or the decoy sections in `scripts/generate_world.py`.
2. Run `python scripts/generate_world.py` and confirm it prints counts with no validation errors.
3. Run `python -m unittest discover -s tests -v`; all tests must pass.
4. Commit the script **and** the regenerated `world/*.json` together, so teammates don't need to rerun it.
5. Add a line to `world/CHANGELOG.md` and `world/EXPLAINER_LOG.md`.

If you change the schema itself (field names or types), tell Modules 2 and 3 first and bump `SCHEMA_VERSION`.
