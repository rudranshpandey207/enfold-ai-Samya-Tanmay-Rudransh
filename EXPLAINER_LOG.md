# Explainer Log

## [Module-2 | Antigravity] — Phase 1: Mock Data & Loader
- **What changed:** Built `engine/mock_data.py`, `engine/mock_answer_key.json`, `engine/loader.py`, and unit tests in `tests/engine/test_mock_and_loader.py`.
- **Why:** Allows Module 2 (graph builder, pivot engine, clustering, and B-cubed evaluation) to be developed and tested independently with realistic decoys (shared hosting IP, shared phishing kit, multi-step A→B→C chain) while also seamlessly loading `world/indicators.json` when present.
- **How it affects other modules:** No changes to `world/` or `scripts/`. `load_indicators()` provides a single clean entry point for downstream Module 2 components.
