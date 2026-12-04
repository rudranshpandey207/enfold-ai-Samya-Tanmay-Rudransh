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
