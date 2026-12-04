# Module 1 Changelog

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
