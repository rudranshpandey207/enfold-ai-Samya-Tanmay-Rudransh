# Changelog

## [Module-2 | Antigravity] — Phase 1: Mock Data & Loader (2026-12-04)
### Added
- `engine/__init__.py`
- `engine/mock_data.py`: `get_mock_indicators()` returning 60 synthetic indicators across 3 campaigns (`camp_echallan`, `camp_kyc`, `camp_courier`) plus 3 decoy traps (8 legit sites on shared IP `192.0.2.14`, shared `kit_phishpro_v3` across KYC & courier, and multi-step A→B→C chain).
- `engine/mock_answer_key.json`: ground-truth labels for mock evaluation testing only.
- `engine/loader.py`: `load_indicators(path=None)` loading `world/indicators.json` if present or falling back to `get_mock_indicators()`.
- `tests/engine/__init__.py`
- `tests/engine/test_mock_and_loader.py`

## [Module-2 | Antigravity] — Phase 2: Graph Builder (2026-12-04)
### Added
- `engine/graph_builder.py`: `build_graph(indicators)` using an inverted index, attribute weights (`upi_id` 0.95, `phone` 0.90, `tracker_id` 0.85, `cert_hash` 0.80, `kit_hash` 0.55, `ip` 0.20), noisy-OR edge combination, hub capping (>25 nodes capped at 0.20), and `add_indicators(graph, new_records)` for incremental ingest.
- `tests/engine/test_graph.py`: unit tests for edge weights, noisy-OR, hub capping, and incremental ingest.

## [Module-2 | Antigravity] — Phase 3: Pivot Engine (2026-12-04)
### Added
- `engine/pivot.py`: `pivot_query(seed_value, graph=None)` implementing best-first expansion (stop below 0.30 or beyond 4 hops), weak-edge corroboration guard (`<=0.25` followed only with `>=0.55` corroboration into the found set), plain-English `reasoning_steps`, and safe handling of unknown seeds.
- `tests/engine/test_pivot.py`: unit tests for decoy hosting exclusion, multi-step chain discovery, unknown seed safety, and <10s timing.

## [Module-2 | Antigravity] — Phase 4: Clustering (2026-12-04)
### Added
- `engine/clustering.py`: `cluster_campaigns()` + CLI (`python -m engine.clustering --out engine/output/clusters.json`), dropping weak edges (`<=0.25`) and uncorroborated `kit_hash`-only edges, keeping hosting-only decoys as singletons, and inferring `scam_type`, `core_fingerprints`, `first_seen`/`last_seen`, `confidence`, and `why_grouped`.
- `tests/engine/test_clustering.py`: verifies shared-kit campaigns (`camp_kyc` & `camp_courier`) do not merge and hosting decoys stay unclustered.

## [Module-2 | Antigravity] — Phase 5: B-cubed Scorer (2026-12-04)
### Added
- `engine/eval_bcubed.py`: per-item B-cubed precision, recall, and F1 scorer (treats `campaign_id=null` decoys as singleton truth classes), CLI with fallback to `engine/mock_answer_key.json`, writes `engine/output/score.json`.
- `tests/engine/test_eval_bcubed.py`: hand-computed B-cubed unit test.

## [Module-2 | Antigravity] — Phase 6: Real Data Integration (2026-12-04)
### Verified
- `world/indicators.json` (334 indicators): B-cubed P=`0.9461`, R=`0.8428`, F1=`0.8915`.
- `scripts/evaluate.py`: Overall score `0.933` (vs baseline `0.694`), pairwise P=`1.000`, decoy contamination `0.000`, all 4 traps `PASS`, prompt injection P=`1.0`, R=`1.0`.
- `pivot_query` verified on 5 seeds (domain, UPI, phone) in `0.012s–0.027s` each.

## [Module-2 | Antigravity] — Phase 7: API, Makefile & Final Polish (2026-12-04)
### Added
- `engine/api.py`: Flask REST API (`GET /pivot?seed=...`, `GET /clusters`, `POST /ingest`).
- `Makefile`: `make engine` (cluster, score, start API) and `make test`.
### Updated
- `README.md`: complete run commands, scores, contracts, and troubleshooting.
- `AGENTS.md`: released Module 2 lock.

## [Module-2+3 | Samya] — Full A↔B↔C↔D Integration (2026-12-04)
### Changed
- `app/engine_adapter.py`: Module 2 now receives the **same in-memory `World`**
  as Module 3. The adapter builds one `networkx` graph at startup and passes it
  to `engine.pivot.pivot_query(seed, graph=...)` and
  `engine.clustering.cluster_campaigns(graph=...)`.
- `app/engine_adapter.py`: live uploads now call
  `engine.graph_builder.add_indicators(graph, records)` incrementally, so new
  indicators are visible to pivot **and** campaigns with no rebuild. A failed
  incremental update rebuilds from the world instead of serving a stale graph.
- `app/engine_adapter.py`: `normalize_campaigns()` now understands Module 2's
  `{"clusters": [...]}` output and maps `core_fingerprints`, `first_seen`,
  `last_seen`, `confidence`, `why_grouped`, `scam_type` and `domain_count` into
  the UI profile.
- `app/engine_adapter.py`: added `load_part_b_score()` which reads only
  `engine/output/score.json` (never the answer key).
- `app/ui.py`: Campaigns tab shows coverage (`272 / 334`), the last Part B
  B-cubed P/R/F1 and a note that the app never reads the answer key.
- `main.py`: `--no-ui` self-test now exercises pivot **and** campaigns, prints
  the Part B score, and builds a case file for the largest campaign as well as
  a pivot.
- `tests/test_world_and_eval.py`: added `engine/eval_bcubed.py` to
  `ANSWER_KEY_ALLOWED` because Part B scoring legitimately reads the key.
- `docs/INTEGRATION.md`: corrected the answer-key allowlist and the live-ingest
  function name.
- `AGENTS.md`: expanded ownership, coordination rules, contracts, verified
  integration state and sync workflow.
- `README.md`: rewritten as the full project guide (Parts A–D, results,
  architecture, contracts, troubleshooting).
### Verified
- `./run.sh --no-ui`: pivot engine `Module 2 engine`, campaign engine
  `Module 2 engine`, 22 campaigns / 272 indicators, case PDF+JSON, Kundli
  `Likely impersonation 35`.
- `tests/`: 28 tests OK. `tests/engine/`: 12 tests OK.
- Part B B-cubed: P `0.9461`, R `0.8428`, F1 `0.8915`.
- Official evaluator: overall `0.933`, decoy contamination `0.000`, all 4 traps
  `PASS`.
- Live-ingest check: new indicator added → graph 335 nodes → pivot reached 48
  nodes → campaign membership updated to 273.

## [Docs | Samya] — README, ownership & system-check sync (2026-12-04)
### Changed
- `README.md`: documented the rewritten-history state, corrected module
  ownership from the commit history (Module 1 Rudransh, Module 2 Tanmay,
  Module 3 Samya), updated test counts to 31 + 12, added the Kundli probe set
  (`49/49`), the full system check, `scripts/eval_kundli.py`,
  `docs/SYSTEM_CHECK.md`, the optional-Flask note, and a one-time
  reset/re-clone note for old clones.
- `AGENTS.md`: matched the README ownership, updated the verified state
  (31 + 12 tests, Kundli 49/49, 13-point system check) and refreshed the status
  block.
### Verified
- `tests/` 31 OK; `tests/engine/` 12 OK.
- `./run.sh --no-ui` OK; `scripts/eval_kundli.py` 49/49.
- Working tree clean and `main` aligned with the rewritten `origin/main`.

## [Tests | Samya] — Whole-workflow end-to-end test (2026-12-04)
### Added
- `tests/test_workflow.py`: one test class that walks the entire product —
  world load → Part A pivot (with reasons, confidence, evidence and a <10 s
  bound) → weak-clue suppression on decoy seeds → Part B campaign recovery →
  B-cubed + official evaluator scores → Part C case file (JSON + PDF) from
  both a pivot and a campaign → Part D Business Kundli (impersonation and
  prompt-injection cases) → live ingest back into the shared graph → Streamlit
  UI render.
- The test skips only the parts whose optional packages are missing
  (`networkx`, `reportlab`, `streamlit`/`pyvis`/`pandas`), so it runs on the
  dependency-free CI job and fully in the project venv.
### Verified
- `tests/` 41 OK (10/10 in `test_workflow.py`); `tests/engine/` 12 OK.
- Same test with system Python 3.9 and no third-party packages: 3 OK,
  7 skipped, no failures.

## [Module-3 | Samya] — Dark investigation-console UI theme (2026-12-04)
### Added
- `.streamlit/config.toml`: dark base theme with indigo/cyan accent, dark
  background and light text, so the app keeps the look when started with
  `./run.sh` or `streamlit run app/ui.py`.
### Changed
- `app/ui.py`: injected a presentation-only stylesheet and hero header
  (gradient title, world/engine chips), glassy metric cards, pill tabs that
  wrap on narrow screens, gradient buttons, styled expanders/dataframes,
  hidden Streamlit toolbar and a dark scrollbar.
- `app/ui.py`: graph palette brightened for the dark canvas; nodes are larger
  with readable labels and a subtle glow, the seed is a white/cyan star, and
  edges are confidence-coloured with low-opacity rgba so 500+ links stay
  readable. The pyvis card/body background and border are overridden so the
  graph no longer shows a white frame.
- `app/ui.py`: Kundli trust score uses a styled `35/100` card instead of a
  Streamlit metric, which was truncating to `35/...` on narrow screens.
### Verified
- Streamlit AppTest: 5 tabs, no exceptions; `tests/` 41 OK, `tests/engine/`
  12 OK.
- Checked live in the browser: hero, wrapped tabs, graph, Campaigns and
  Business Kundli all render with the new palette.

## [Deploy | Samya] — Streamlit Community Cloud readiness (2026-12-04)
### Changed
- `app/ui.py`: replaced the deprecated `st.components.v1.html` graph embed with
  `st.iframe`, so the app works on current/future Streamlit versions used by
  Community Cloud.
- `requirements.txt`: `streamlit>=1.68,<2` (the first version with `st.iframe`).
- `README.md`: added exact Streamlit Community Cloud deployment fields
  (repo, branch `main`, main file `app/ui.py`, Python 3.12, no secrets).
### Verified
- `tests/test_workflow.py` 10/10 OK; graph renders in a live browser through
  `st.iframe` with the dark canvas and labels.

## [Docs | Samya] — README: live app link + local run steps (2026-12-04)
### Changed
- `README.md`: added the live Streamlit badge and URL
  (<https://enfold-scam-graph-samya-tanmay-rudransh.streamlit.app/>), replaced
  the quick start with explicit prerequisites and numbered clone/run steps, and
  rewrote the deployment section as "Live app & Streamlit Cloud deployment"
  with redeploy instructions and the fork/admin requirement.
### Verified
- The live URL resolves and serves the app titled
  "Scam Graph - Case Builder · Streamlit".
