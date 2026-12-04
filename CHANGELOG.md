# Changelog

## [Module-2 | Antigravity] — Phase 1: Mock Data & Loader (2026-12-04)
### Added
- `engine/__init__.py`
- `engine/mock_data.py`: `get_mock_indicators()` returning 60 synthetic indicators across 3 campaigns (`camp_echallan`, `camp_kyc`, `camp_courier`) plus 3 decoy traps (8 legit sites on shared IP `192.0.2.14`, shared `kit_phishpro_v3` across KYC & courier, and multi-step A→B→C chain).
- `engine/mock_answer_key.json`: ground-truth labels for mock evaluation testing only.
- `engine/loader.py`: `load_indicators(path=None)` loading `world/indicators.json` if present or falling back to `get_mock_indicators()`.
- `tests/engine/__init__.py`
- `tests/engine/test_mock_and_loader.py`
