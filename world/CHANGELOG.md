# Module 1 Changelog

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
