# EnfoldAI — Scam Graph Track

**One scam link in. The whole operation, a case file and a business
verification out — offline, explainable and fast.**

Built for the **EnfoldAI Hackathon · JIIT Noida, Scam Graph Track**. The world
is synthetic (`.example` domains, documentation IPs, unowned phone/UPI IDs).
There are no live internet lookups anywhere in the pipeline, and no person is
ever named, located or profiled.

[![Open the live app](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://enfold-scam-graph-samya-tanmay-rudransh.streamlit.app/)

**Live app:** <https://enfold-scam-graph-samya-tanmay-rudransh.streamlit.app/>

---

## What works

| Part | Status | Where |
|---|---|---|
| **A — Pivot engine** | ✅ Seed (domain / UPI / phone / IP) → connected indicators with reason + confidence, weak-clue suppression | `engine/pivot.py`, `engine/graph_builder.py` |
| **B — Campaign unmasking + self-score** | ✅ Groups indicators into campaigns and scores itself with B-cubed F1 against the answer key | `engine/clustering.py`, `engine/eval_bcubed.py` |
| **C — One-click case file** | ✅ Plain-language summary, cited indicators, timeline, who-acts-on-what, takedown email drafts, PDF + JSON | `app/case_file.py` |
| **D — Business Kundli** | ✅ Verified business report with Found / Not found / Not checked fields, 0–100 trust score, calibrated verdict | `app/kundli.py` |
| **UI + one-command start** | ✅ Pivot explorer, campaigns, case file, Kundli, live upload | `app/ui.py`, `main.py`, `run.sh` |


## How the graph works (plain English)

Every row in `world/indicators.json` is a **node**. Two nodes get an **edge**
when they share a technical clue. The clue decides the weight:

| Shared clue | Weight | Why it is trusted |
|---|---|---|
| `upi_id` | `0.95` | A payment handle is hard to reuse by accident. |
| `phone` | `0.90` | A number is specific to one operation. |
| `tracker_id` | `0.85` | Analytics IDs usually belong to one operator. |
| `cert_hash` | `0.80` | Certificates are often reused across a gang's domains. |
| `kit_hash` | `0.55` | Phishing kits are resold, so two gangs can share one. |
| hosting `ip` | `≤ 0.25` | Innocent sites share hosting; weak on its own. |

Multiple clues between the same pair are combined with noisy-OR:
`1 − (1−w₁)(1−w₂)…`.

**Pivot (Part A):** start at the seed and expand best-first. Path confidence is
the product of edge weights; expansion stops below `0.30` or after 4 hops. A
weak edge (`≤ 0.25`) is followed only if the target also has a strong edge
(`≥ 0.55`) back into the found set. That is how a scam domain can share a
server with a bakery without dragging the bakery into the case.

**Campaigns (Part B):** drop weak edges, then keep `kit_hash`-only links only
when another strong clue corroborates them. Connected groups become campaigns;
hosting-only decoys stay as singletons. Each group gets a profile: scam type,
core fingerprints, active window, size and confidence.

This is why the same seed always produces the same graph and the same case:
there is no model call, no live lookup and no randomness at query time.

## Results on the committed world (334 indicators, 5 planted campaigns)

| Check | Result |
|---|---|
| Campaigns recovered | **22 clusters**, 272 / 334 indicators grouped |
| B-cubed (own scorer) | P `0.9461` · R `0.8428` · **F1 `0.8915`** |
| Official evaluator overall score | **`0.933`** (naive baseline `0.694`) |
| Pairwise precision / recall | `1.000` / `0.798` |
| Decoy contamination | **`0.000`** across all decoy types |
| Traps | **all 4 PASS** (shared kit not merged, shared hosting not absorbed, injected decoy excluded, injected scam page still clustered) |
| Pivot latency | `0.012 s – 0.027 s` per seed |
| Kundli on the fake “SEBI-registered” message | **`Likely impersonation`, 35 / 100** |
| Kundli probe set (49 probes) | **49 / 49 correct**, 0 false trust, 0 false accusation |
| Whole-workflow test (`tests/test_workflow.py`) | **10 / 10 OK** — world → pivot → campaigns → score → case file → Kundli → ingest → UI |
| Full system check | [`docs/SYSTEM_CHECK.md`](docs/SYSTEM_CHECK.md) — world, both scorers, adapter, ingest, case files, Kundli, UI and API all OK |

### How the scores are calculated

- **B-cubed precision / recall / F1** — for every indicator, compare its
  predicted group with its true group, then average over all indicators.
  Decoys with no campaign are treated as their own singleton class, so pulling
  one into a scam cluster hurts precision.
- **Pairwise F1** — of all same-campaign pairs, how many were kept together,
  and of all different-campaign pairs, how many were kept apart.
- **Decoy contamination** — the share of planted decoys wrongly placed inside
  a scam cluster. Lower is better; the committed world scores `0.000`.
- **Traps** — four pass/fail checks: shared kit not merged, shared hosting not
  absorbed, injected decoy excluded, injected scam page still clustered.
- **Official evaluator overall score** —
  `0.6 × pairwise F1 + 0.25 × (1 − contamination) + 0.15 × traps passed`.
  The committed world scores `0.933` against a `0.694` naive baseline.

### Glossary

| Term | Meaning |
|---|---|
| **Indicator** | One piece of infrastructure: domain, IP, UPI ID, phone, certificate hash, tracker ID or phishing-kit hash. |
| **Seed** | The single indicator an investigator starts from. |
| **Pivot** | Expanding from a seed along shared clues to find the operation. |
| **Campaign** | A group of indicators that belong to the same operation. |
| **Decoy** | A deliberately confusing item: a legit business on the same host, a parked domain, or two gangs sharing one kit. |
| **Weak clue** | A share that is common and not specific on its own, such as hosting IP. |
| **B-cubed F1** | Per-indicator clustering score (precision and recall averaged per item). |
| **Case file** | The PDF/JSON evidence pack with summary, indicators, timeline and actions. |
| **Business Kundli** | The business verification report with Found / Not found / Not checked fields and a 0–100 trust score. |

---

## Run locally (one command)

**No install needed to try it:** the app is live at
<https://enfold-scam-graph-samya-tanmay-rudransh.streamlit.app/>.

To run the same app on your machine:

### Prerequisites

- **Python 3.10+** — check with `python3 --version`
- **Git** — check with `git --version`
- Internet only for the first dependency install

### Steps

1. Clone the repo and enter it:

   ```bash
   git clone https://github.com/rudranshpandey207/enfold-ai-Samya-Tanmay-Rudransh.git
   cd enfold-ai-Samya-Tanmay-Rudransh
   ```

2. Start the app:

   ```bash
   ./run.sh            # macOS / Linux
   ```

   On Windows:

   ```powershell
   python main.py
   ```

   If `./run.sh` says permission denied:

   ```bash
   chmod +x run.sh && ./run.sh
   ```

3. Open <http://localhost:8501> when the browser opens.

   The first run creates `.venv/`, installs `requirements.txt`, validates
   `world/`, and launches the Streamlit UI. Later runs start much faster.

Other modes:

```bash
./run.sh --no-ui          # set up + self-test, no browser
./run.sh --port 8600      # use a different port
python3 main.py           # same entrypoint, any OS
```

### macOS first-time setup

macOS ships an old `python3` (often 3.9). If `python3 --version` is below
3.10, install a current Python once:

```bash
xcode-select --install        # only if git is missing
brew install python@3.12      # installs python3.12
```

Then use that interpreter for the first run:

```bash
PYTHON=$(brew --prefix python@3.12)/bin/python3.12 ./run.sh
```

After the first run, `.venv/` exists and plain `./run.sh` uses it
automatically — even if the system `python3` is old.

Useful macOS commands:

```bash
chmod +x run.sh                         # once, if permission denied
./.venv/bin/pip install watchdog        # faster Streamlit reloads
lsof -ti :8501 | xargs kill             # free a stuck port
open http://localhost:8501              # open the app
```

If Homebrew is missing, install it from <https://brew.sh>, or install Python
3.12 from <https://www.python.org/downloads/> and run:

```bash
PYTHON=/usr/local/bin/python3.12 ./run.sh
```

### Shortcuts (macOS / Linux)

```bash
make run        # same as ./run.sh
make no-ui      # set up + self-test, no browser
make doctor     # check Python, packages, world files and the engine seam
make app-test   # whole-workflow tests (10 tests)
make test       # all tests
make score      # regenerate clusters, B-cubed and the official score
```

On Windows use the `python main.py ...` commands above; `make` is optional.

If something looks wrong, `make doctor` (or
`.venv/bin/python scripts/doctor.py`) prints the exact fix for your OS.

### Run each part directly

```bash
# Part A — pivot one seed from code
python -c "from engine.pivot import pivot_query; print(pivot_query('echallan-online-ts.example'))"

# Part B — cluster, self-score, official score
python -m engine.clustering --out engine/output/clusters.json
python -m engine.eval_bcubed --clusters engine/output/clusters.json --key world/answer_key.json
python scripts/evaluate.py engine/output/clusters.json

# Part B over HTTP
python -m engine.api      # GET /pivot?seed=…  GET /clusters  POST /ingest

# Part C — build and export a case file
python -c "from app.world import World; from app.engine_adapter import Engine; \
from app.case_file import case_from_pivot, export_json, export_pdf; \
w=World.load(); e=Engine(w); c=case_from_pivot(e.pivot('echallan-online-ts.example'), w); \
print(export_json(c)); print(export_pdf(c))"

# Part D — Business Kundli
python -c "from app.kundli import check; print(check('Kaveri Capital Advisory - SEBI Reg INA000000101. Guaranteed returns. Pay kaveri.advisory.payout3@okexample'))"

# Part D — full probe evaluation (49 probes: impersonation, injection, legit, official)
python scripts/eval_kundli.py

# All-modules system check (world → engine → evaluator)
python scripts/run_pipeline.py --skip-generate --cluster-cmd "python -m engine.clustering"
```

### Tests

```bash
python -m unittest discover -s tests -v
python -m unittest discover -s tests/engine -v
```

Expected: **41 OK** (integration/world, including the all-modules bridge and
the whole-workflow test) and **12 OK** (engine).

`tests/test_workflow.py` is the single end-to-end test: it loads the world,
pivots from a seed, checks weak-clue suppression, recovers campaigns, scores
them with both B-cubed and the official evaluator, builds PDF + JSON case
files, runs Business Kundli (including the injection case), ingests a new
indicator live, and renders the Streamlit UI. Parts that need optional
packages (`networkx`, `reportlab`, `streamlit`) are skipped when those packages
are absent, so the test also passes on the dependency-free CI job.

## Live app & Streamlit Cloud deployment

**Live app:** <https://enfold-scam-graph-samya-tanmay-rudransh.streamlit.app/>

The app is deployed on **Streamlit Community Cloud** from a fork of this repo.
The free tier sleeps after inactivity — open the URL once a minute before a
demo to wake it.

### Redeploy after a change

1. Push the change to the connected fork/branch (`main`).
2. Streamlit Cloud rebuilds automatically.
3. To force a rebuild: app menu → **Reboot app**.

### Deploy a fresh copy

1. **Fork** this repo to your own GitHub account (forking is required unless
   you have **admin** rights on the original repo — Streamlit refuses
   otherwise).
2. Open <https://share.streamlit.io> and sign in with GitHub.
3. **Create app** → **Deploy a public app from GitHub**.
4. Use these values:

   | Field | Value |
   |---|---|
   | Repository | `<your-username>/enfold-ai-Samya-Tanmay-Rudransh` |
   | Branch | `main` |
   | Main file path | `app/ui.py` |
   | App URL | e.g. `enfold-scam-graph` |

5. In **Advanced settings** choose **Python 3.12** (3.10+ is fine). No secrets
   are needed.
6. Click **Deploy**.

Notes:

- `streamlit>=1.68,<2` is required because the graph uses `st.iframe`.
- No database, external API key or live lookup is used; everything comes from
  the committed `world/` files.
- PDF/JSON case files are generated in memory and downloaded, so no writable
  storage is required.
- If the build fails, the Cloud logs usually point at `requirements.txt`; the
  app itself needs only `streamlit`, `pandas`, `networkx`, `pyvis` and
  `reportlab`.

---

## What the UI shows

The app uses a dark "investigation console" theme (`.streamlit/config.toml` +
a presentation-only stylesheet in `app/ui.py`): gradient hero, glassy metric
cards, wrapping pill tabs, a bright labelled graph on a dark canvas, and
confidence-coloured edges. Styling never affects data or verdicts.

| Tab | What it does |
|---|---|
| 🔎 **Pivot explorer** | Seed in; interactive graph (★ = seed, dashed = weak link), step-by-step reasoning, every link with reason, confidence and evidence refs. |
| 🧩 **Campaigns** | Every recovered campaign with scam type, active window, size, core shared fingerprints and the last Part B B-cubed score. |
| 📁 **Case file** | Summary, who should act on what, indicators with evidence, timeline chart, draft takedown emails, **PDF and JSON download**. |
| 🪪 **Business Kundli** | Business name or pasted message → Found / Not found / Not checked per field, 0–100 trust score, verdict and citations. |
| ➕ **Add indicators** | Paste or upload JSON in the `indicators.json` schema. The indicator joins the **pivot graph and the campaign clusterer immediately**, with no rebuild. |

### Screenshots

![Scam Graph home screen](docs/screenshots/home.jpg)

| Pivot graph | Business Kundli |
|---|---|
| ![Pivot graph for an e-challan seed](docs/screenshots/pivot-graph.jpg) | ![Business Kundli showing Likely impersonation, 35/100](docs/screenshots/business-kundli.jpg) |

---

## Architecture

```
                        world/
        indicators.json · businesses.json · answer_key.json
                 │                    │
        ┌────────▼────────┐   ┌───────▼─────────┐
        │  Module 2       │   │  Module 3       │
        │  A pivot        │   │  C case file    │
        │  B clustering   │◄──┤  D Kundli       │
        │  eval_bcubed    │   │  Streamlit UI   │
        └────────┬────────┘   └───────┬─────────┘
                 │  same in-memory    │
                 │  graph (adapter)   │
                 └────────► app/engine_adapter.py ◄────────┘
                                      │
                            exports/*.pdf · *.json

engine/eval_bcubed.py ──reads──► world/answer_key.json   (scoring only)
app/*                  ──never──► answer_key.json
```

### Directory tree

```
.
├── app/                    # Module 3 — Parts C & D + UI
│   ├── world.py            #   read-only world loader, defang, injection detector
│   ├── engine_adapter.py   #   the ONLY Module 2 ↔ Module 3 seam (shared graph)
│   ├── mock_stubs.py       #   contract-compatible fallback if engine/ is missing
│   ├── case_file.py        #   Part C: case object, PDF, JSON, takedown emails
│   ├── kundli.py           #   Part D: Business Kundli
│   └── ui.py               #   Streamlit UI
├── engine/                 # Module 2 — Parts A & B
│   ├── graph_builder.py    #   weighted graph, inverted index, incremental ingest
│   ├── pivot.py            #   best-first pivot with weak-edge corroboration
│   ├── clustering.py       #   campaign clustering
│   ├── eval_bcubed.py      #   B-cubed scorer (only runtime file that reads the key)
│   ├── api.py              #   Flask REST API
│   └── output/             #   clusters.json, score.json, eval report (committed)
├── world/                  # Module 1 — synthetic world
│   ├── indicators.json     #   334 indicators
│   ├── businesses.json     #   10+ fictional businesses
│   ├── answer_key.json     #   ground truth, scoring only
│   └── samples/
├── scripts/                # Module 1 — generator, evaluator, benchmark, pipeline, Kundli probes
├── tests/                  # integration + engine tests (41 + 12), incl. test_workflow.py
├── docs/                   # integration contract, system check, benchmark, demo scenarios
├── samples/module3/        # committed example case files and Kundli reports
├── exports/                # generated case files (git-ignored)
├── .streamlit/config.toml  # dark investigation-console theme for the UI
├── main.py                 # cross-platform one-command entrypoint
├── run.sh                  # one-command entrypoint
├── Makefile                # make engine / make test
└── requirements.txt
```

### Module ownership

Based on the commit history:

| Module | Folders | Owner |
|---|---|---|
| 1 — World, evaluator, benchmark | `world/`, `scripts/` | Rudransh Pandey |
| 2 — Parts A & B (pivot + clustering) | `engine/`, `tests/engine/` | Tanmay Gupta |
| 3 — Parts C & D (case file, Kundli, UI) | `app/`, `main.py`, `run.sh`, `samples/module3/` | Samya Malik |
| Integration, shared fixes, docs | `app/engine_adapter.py`, `docs/`, root docs | Samya Malik + Rudransh Pandey |

See [`AGENTS.md`](AGENTS.md) for coordination rules and [`docs/INTEGRATION.md`](docs/INTEGRATION.md)
for the frozen interface contract.

---

## Integration contracts

### World → everyone

`world/indicators.json`:

```json
{"id":"ind_001","type":"domain|ip|upi|phone|cert_hash|tracker_id|kit_hash",
 "value":"a-scam.example","first_seen":"…Z","last_seen":"…Z",
 "attributes":{"ip":"192.0.2.14","hosting_provider":"ExampleCloud-IN",
 "cert_hash":"sha256:…","tracker_id":"UA-10001-1","kit_hash":"kit_echallan_v1",
 "upi_id":"x@okexample","phone":"+91-90000-00101","page_text":"…"}}
```

`world/businesses.json`:

```json
{"business_id":"biz_001","claimed_name":"…","registry_status":"Active|Closed|Not Found",
 "cin":"…","gstin":"…","sebi_reg":"…","official_domains":["…example"],
 "official_upi":["…@okexample"],
 "category":"impersonated_firm|same_name_pair|closed_company|fake_company"}
```

### Part A — pivot

```python
pivot_query(seed_value: str, graph=None) -> {
  "seed", "nodes", "edges": [
    {"source","target","relation","confidence","reason","evidence_refs"}
  ], "reasoning_steps"
}
```

Weak clues (`ip`, standalone `kit_hash`) carry weight ≤ `0.25` and are followed
only when corroborated by a strong fingerprint (`cert_hash`, `tracker_id`,
`upi_id`, `phone`).

### Part B — clustering + score

```python
cluster_campaigns(indicators=None, graph=None, world=None) -> {
  "schema_version", "producer",
  "clusters": [{
    "cluster_id","campaign_id","scam_type","label","indicator_ids",
    "core_fingerprints","first_seen","last_seen","indicator_count",
    "confidence","why_grouped"
  }],
  "links", "flagged_prompt_injection"
}
```

B-cubed score is written to `engine/output/score.json`. The **only** runtime
file allowed to read `world/answer_key.json` is `engine/eval_bcubed.py`
(plus `scripts/` and `tests/`).

### Part C / D — case file + Kundli

```python
case_from_pivot(pivot, world, min_conf=0.5) -> dict
case_from_campaign(campaign, world) -> dict
export_json(case) -> Path
export_pdf(case)  -> Path
check(text, world) -> dict
```

### Module 2 ↔ Module 3 seam

`app/engine_adapter.py` builds **one** graph from the shared in-memory `World`
and passes it to both `pivot_query(seed, graph=…)` and
`cluster_campaigns(graph=…)`. Live uploads call
`engine.graph_builder.add_indicators(graph, records)`, so new indicators are
visible to pivots and campaigns immediately. If `engine/` is missing, the
adapter falls back to `app/mock_stubs.py` and the sidebar says so.

---

## Responsible-use rules (enforced)

| Rule | How it is enforced |
|---|---|
| No live lookups | Only `world/*.json` is read; no network libraries in `app/` or `engine/`. |
| Never invent identifiers | Every CIN/GSTIN/SEBI number/domain/UPI ID is cited from `world/` or labelled as a claim from the input. |
| Calibrated language | Only `Corroborated`, `Likely scam infrastructure`, `Likely impersonation`, `Unverified`. Never “fraud”. |
| No people | Only infrastructure and registered businesses are reported. |
| Page text is data | `find_injections()` flags instruction-like text; it is shown as a warning and never changes a field, score or link. |
| Answer key isolation | Guard test fails if any runtime file (other than the allowlist) mentions the answer key. |

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| Not sure what is missing | `make doctor` or `.venv/bin/python scripts/doctor.py` — checks Python, packages, world files and the Module 2/3 seam. |
| `ModuleNotFoundError: No module named 'engine'` | Run commands from the repo root, or use `./run.sh`. |
| `Missing networkx / streamlit / reportlab` | `./run.sh` installs `requirements.txt`; or `.venv/bin/pip install -r requirements.txt`. |
| `No module named 'flask'` (only `engine/api.py`) | Flask is optional and not in `requirements.txt`: `.venv/bin/pip install flask`. The UI does not need it. |
| Sidebar says `mock (Module 2 not found)` | `engine/` is not importable; confirm you are in the repo root and the files exist. |
| Campaigns look wrong after editing `world/` | Regenerate Part B outputs: `python -m engine.clustering --out engine/output/clusters.json` then `python -m engine.eval_bcubed …`. |
| World validation fails | `python scripts/generate_world.py` regenerates the default world. |
| Tests fail on the answer-key guard | Only `engine/eval_bcubed.py`, `scripts/evaluate.py`, `scripts/generate_world.py` and `tests/` may read `world/answer_key.json`. |

---

## Performance & limits

| Metric | Value |
|---|---|
| Indicators in the committed world | 334 |
| Edges in the weighted graph | ~4,100 |
| Pivot latency | `0.012 s – 0.027 s` per seed (requirement: under 10 s) |
| Campaign clustering | 22 clusters in well under a second |
| Runtime network access | none — the graph and world are local files |
| Memory | small; one `networkx` graph plus the JSON world |

Known limits:

- The world is synthetic and committed. New indicators can be added through
  the **Add indicators** tab (session-only) or by editing `world/indicators.json`
  and regenerating Part B outputs.
- The free Streamlit Community Cloud tier sleeps after inactivity; wake the URL
  a minute before a demo.
- The UI works in a phone browser, but the graph is easiest to read on a laptop.
- The tool maps infrastructure and businesses only. It never identifies,
  locates or profiles people.

## FAQ

**Is this using the live internet?**
No. The app reads only `world/indicators.json` and `world/businesses.json`.
There are no DNS, WHOIS, API or model calls at query time.

**Why are there 22 campaigns when the world has 5 planted campaigns?**
The 5 planted campaigns are recovered, but a campaign can fragment into more
than one cluster, and decoy-only groups stay separate. The official evaluator
scores this honestly with B-cubed/pairwise metrics and `0.000` decoy
contamination.

**Why does a weak seed return only 1–2 nodes?**
That is the weak-clue guard working. A parked domain or a shared hosting IP is
not enough to pull in unrelated sites; it needs a strong corroborating clue.

**Can I add my own indicators?**
Yes — paste or upload JSON in the **Add indicators** tab. They join the pivot
graph and campaign clusterer immediately for that session. To persist them, add
them to `world/indicators.json`.

**Why is the answer key in the repo?**
It is the ground truth for scoring. Only `engine/eval_bcubed.py`,
`scripts/evaluate.py`, `scripts/generate_world.py` and `tests/` may read it;
the UI and the pivot/clustering runtime never do.

**Why say “Likely impersonation” instead of “fraud”?**
The tool produces an assessment from synthetic/incomplete infrastructure, not a
legal finding. The calibrated verdicts are `Corroborated`,
`Likely scam infrastructure`, `Likely impersonation` and `Unverified`.

---

## Managing project files

- **`AGENTS.md`** — status lock, ownership, coordination rules, contracts.
- **`CHANGELOG.md`** — append-only history of changes, tagged by module/author.
- **`EXPLAINER_LOG.md`** — plain-English “what changed and why”, mapped to the changelog.
- **`docs/INTEGRATION.md`** — frozen cross-module contract.
- **`docs/SYSTEM_CHECK.md`** — 13-point end-to-end check of all three modules.
- **`README.md`** — this guide.

Sync workflow for teammates and agents:

```bash
git fetch --all --prune
git pull --rebase origin main
./run.sh --no-ui
python -m unittest discover -s tests -v
python -m unittest discover -s tests/engine -v
```

> **After the 2026-12-04 history rewrite:** commit hashes changed. An existing
> clone must be refreshed once with `git fetch origin && git reset --hard
> origin/main` (or re-cloned); a fresh clone needs nothing special. Do not
> `git pull` an old clone, or it will duplicate the rewritten history.

If you change the world, regenerate `engine/output/clusters.json` and
`engine/output/score.json` so the UI’s Part B number stays honest, then append
to `CHANGELOG.md` and `EXPLAINER_LOG.md`.

---

## Demo in three minutes

1. Open **Pivot explorer** → `echallan-online-ts.example`. Show the graph,
   reasoning trace and per-link confidences (all under a second).
2. Open **Campaigns** → point out 22 groups, the e-challan/KYC/courier/loan/task
   campaigns, and the B-cubed F1 `0.8915`.
3. Build a **case file** from the e-challan campaign → download PDF, show the
   summary, actions and takedown emails.
4. Open **Business Kundli** → fake “SEBI-registered” Kaveri message →
   `Likely impersonation`, 35/100, every field cited.
5. Open **Add indicators** → paste the sample indicator → pivot on it and show
   it joins the operation and the campaign with no restart.
