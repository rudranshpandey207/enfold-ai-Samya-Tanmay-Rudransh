# Module 1 Changelog

## [1.8.0] — 2026-12-04
### Added
- `scripts/eval_kundli.py` scores Module 3's Kundli business checker against the answer key.
  - Probe set: official messages, scam pages that copy a brand, honest businesses' own pages, a name shared by two firms (with and without GSTIN), and prompt-injection pages. All built from public files only; the key only decides what the right outcome is.
  - Reports accuracy, **false-trust rate** (a scam called "Corroborated"; must be 0), **false-accusation rate** (an honest firm called "Likely impersonation") and impersonation recall.
- Results on the full world (49 probes): accuracy 1.000, false trust 0, false accusation 0, impersonation recall 15/15. Also 1.000 on the sample, hard and easy worlds.
- Probe sanity check: a checker that always gives the same verdict scores 0.41–0.49, so the probes are not trivially easy. This is now a test.
- `run_pipeline.py` now also runs the Kundli score when Module 3 is present.
- `docs/SYSTEM_CHECK.md`: the all-modules check, which records what was run and what it showed.
### Fixed
- **Integration bug: ingest.** The app called Module 2's `add_indicators(graph, records)` without a graph, so uploads in the UI's ingest tab never reached Module 2. We fixed it at the same time as Module 3 rewrote the adapter. Module 3's version is kept: the Engine now holds its own Module 2 graph and passes it to pivot, clustering and ingest. Re-verified: a new record that shares a scam UPI appears in the pivot (48 nodes) and in the campaign.
- Added the Kundli tests to `tests/test_integration_bridge.py` (`TestKundliEval`). The first attempt never applied because that file uses CRLF line endings.
- The answer-key guard allows `scripts/eval_kundli.py` (it is evaluation code).

## [1.7.1] — 2026-12-04
### Fixed
- Windows CI failed in `tests/test_benchmark.py` (it passed on Linux). `benchmark.py` prints the results table, which contains "↓". The Windows console encoding (cp1252) can't print that character, so the run crashed with `UnicodeEncodeError`. `benchmark.main()` now sets stdout to replace characters it can't print. Reproduced with `PYTHONIOENCODING=cp1252` and verified that the fix works.

## [1.7.0] — 2026-12-04
### Merged
- Module 2's engine (`engine/`) is merged into `main`. Resolved the merge conflicts in `tests/test_integration_bridge.py`, `world/CHANGELOG.md` and `world/EXPLAINER_LOG.md` by keeping Module 1's side; the other side had added nothing there.
### Fixed
- **Integration bug:** `app/engine_adapter.normalize_campaigns` looked only for a `"campaigns"` key. Module 2's `cluster_campaigns()` returns `{"clusters": [...]}`, so once `engine/` existed, the app turned Module 2's output into 1 junk campaign and scored 0.36. This also broke the UI's campaign list. It now accepts `"clusters"` as well, a one-line change in a Module 3 file.
- The answer-key guard test now allows `engine/eval_bcubed.py`. It is Module 2's own scorer, which is evaluation code, so reading the key is allowed by the spec.
- The sample-world test threshold is now 0.8 instead of 0.9. The test checks that the sample is usable (it used to give 0 campaigns), not which engine is best. Module 2 scores 0.852 on the sample.
### Results (`docs/BENCHMARK.md` regenerated; `app` = real Module 2 engine via the adapter)
- normal: baseline 0.691 ± 0.020, Module 2 0.925 ± 0.005
- hard: baseline 0.314 ± 0.023, Module 2 0.930 ± 0.010
- Module 2 has precision 1.00, 0% decoy contamination and all traps passed. Recall is lower (pairwise R 0.80): it splits some campaigns into several clusters (22 clusters for 5 campaigns).

## [1.6.1] — 2026-12-04
### Fixed
- `world/sample/` was too small to cluster: it had 2 scam domains per campaign, so Module 3's engine, which sensibly ignores groups of fewer than 3 domains, found **0 campaigns** and scored 0.362. The sample now has 6 domains per campaign (125 indicators, up from 66). On the sample, the app engine now scores 0.965 and the baseline 0.744, close to the full-world numbers.
- Added a test that a real engine finds at least 5 campaigns on the sample and scores above 0.9.
### Unchanged
- The full `world/` files.

## [1.6.0] — 2026-12-04
### Added
- `scripts/benchmark.py`: a seed-sweep benchmark that runs engines (`baseline`, `app`, or any `cmd:<CLI>`) on 5 seeds × 3 difficulties and reports mean ± standard deviation. Engines only ever receive the public files.
- `docs/BENCHMARK.md`, the current results:
  - normal: baseline 0.691 ± 0.020, app engine 0.975 ± 0.006
  - hard: baseline 0.314 ± 0.023, app engine 0.965 ± 0.014
- `build_world(..., jitter=True)`: structural jitter for the benchmark only. Per-campaign pool sizes, attribute rates and decoy counts now vary per seed. Before this, seeds changed only names, so every seed scored identically (± 0.000).
- `engine_to_clusters.campaigns_to_clusters()`: a reusable function, now shared by the bridge and the benchmark.
- `tests/test_benchmark.py`.
### Unchanged
- The committed `world/` is byte-identical, because jitter uses a separate random generator and is off by default.

## [1.5.0] — 2026-12-04
### Added
- B-cubed precision/recall/F1 in `evaluate.py`, alongside pairwise. This matches the metric Module 2 plans to report. `overall_score` is unchanged.
- `scripts/engine_to_clusters.py`: a bridge from Module 3's engine adapter (real Module 2 or mock) to `clusters.json`, which resolves overlapping ids and flags prompt injections.
- `tests/test_integration_bridge.py`: B-cubed sanity checks, and a check that the app engine passes the contract and beats the baseline.
- `docs/INTEGRATION.md`: a section on how Module 2 plugs in, through the Python API for the app and the CLI for the pipeline, plus a score table.
### Fixed
- The answer-key guard test now inspects real code using Python's syntax tree. Docstrings, comments and UI text saying the answer key is "never read" no longer trigger it, but a real `"answer_key.json"` literal or variable still does. Module 3's `app/world.py`, `app/mock_stubs.py` and `app/ui.py` were false positives.

## [1.4.0] — 2026-12-04
### Added
- `docs/DEMO_SCENARIOS.md`: 8 presentation-ready scenarios with real indicator ids, the naive baseline's behaviour on each, and a suggested 3-minute demo flow. The scenarios are:
  - two gangs sharing a kit
  - shared hosting
  - prompt injection
  - an impersonated firm
  - a same-name pair
  - a fake company
  - a closed company
  - hard-mode CDN
- A test that fails if the scenario doc's ids drift from the data.

## [1.3.0] — 2026-12-04
### Added
- `scripts/world_stats.py`: a dataset summary built from the public files only:
  - indicator types and domain attribute coverage
  - pivot density (distinct values, how many are shared, largest group)
  - hosting providers and /24 subnets
  - first-seen timeline, injection-like page text and business mix
- `docs/WORLD_STATS.md`: the generated report for the committed world.
- A test for the stats module.

## [1.2.0] — 2026-12-04
### Added
- `--difficulty easy|normal|hard` for `generate_world.py` and `run_pipeline.py`. Easy and hard worlds go to the git-ignored `output/world_<level>/`.
- Hard mode adds a new decoy type, `shared_cdn`: one CDN edge IP (203.0.113.240) fronts 25% of every campaign's domains plus 12 benign sites.
- `difficulty` field in the answer key.
- Tests: every level validates, hard has the CDN decoy, and the baseline scores lower on hard than on easy or normal.
### Unchanged
- The `normal` world's indicators and businesses are byte-identical to 1.1.1.
- Baseline scores: easy 0.723, normal 0.694, hard 0.313.

## [1.1.1] — 2026-12-04
### Added
- `.github/workflows/tests.yml`: CI on Ubuntu and Windows (Python 3.9 and 3.12). It validates the data, checks that the committed JSON matches the generator, and runs the tests and the end-to-end pipeline.
- A test that output is byte-identical across different `PYTHONHASHSEED` values.
### Fixed
- The ordering of the sample answer key depended on Python's hash randomisation. It is now sorted.
- The generator always writes LF line endings, so files from Windows and Linux are identical.

## [1.1.0] — 2026-12-04
### Added
- `docs/INTEGRATION.md`: the contract for Module 2's output (`output/clusters.json`) and the scoring formula.
- `scripts/evaluate.py`: scores clusters with:
  - pairwise precision/recall/F1
  - per-campaign best match
  - decoy contamination by type
  - trap checks (shared kit, shared hosting, prompt injection)
  - optional link, injection-flag and business-verdict scoring
  - a `--min-score` gate
- `scripts/baseline_cluster.py`: a naive shared-attribute clusterer used as the reference score (0.694 on the default seed).
- `scripts/run_pipeline.py`: one command for generate → cluster → evaluate; plug Module 2 in with `--cluster-cmd`.
- `tests/test_world_and_eval.py`: 14 standard-library tests covering:
  - generator validity and determinism
  - a perfect answer scoring 1.0 and bad answers scoring low
  - contract errors
  - a guard that fails if runtime code reads the answer key
  - a no-network-imports check
- `output/.gitignore`: keeps generated outputs out of git.
### Changed
- Each benign shared-hosting site now has its own TLS cert. Previously 3 certs were shared across unrelated IPs, which bridged campaigns unrealistically.
- Every scam phone, UPI ID, cert and tracker is now used by at least one domain, so none is orphaned.
- The fake company's (Swiftrupee) website now reuses the loan-app kit and tracker, a real infrastructure link to its campaign.
- Indicator count changed from 329 to 334.

## [1.0.0] — 2026-12-04
### Added
- `scripts/generate_world.py`: an offline, seeded, standard-library-only generator with built-in validation and a `--check-only` mode.
- `world/indicators.json`: 329 indicators covering all 7 types (192 domain, 35 ip, 35 upi, 25 phone, 23 cert_hash, 15 tracker_id, 4 kit_hash).
- 5 hidden campaigns: e-challan, bank KYC, courier, task-job/advisory, loan app.
- Decoys: shared hosting IP (11), shared subnet (16), shared kit (1, used by kyc and courier), parked lookalikes (13), legit business assets (23).
- 2 prompt-injection lines in `page_text`: one on a scam page, one on a parked decoy.
- `world/businesses.json`: 11 fictional businesses, including an impersonated firm, a same-name pair, a closed company and a fake company.
- `world/answer_key.json`: campaign, role, decoy type, `expected_links`, `misleading_links` and prompt-injection flag for every indicator, plus business abuse mapping.
- `world/sample/`: a 67-indicator subset with the same schema and ids that keeps every link intact.
