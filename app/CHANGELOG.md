# Module 3 Changelog

Append new entries at the bottom; do not rewrite history.

## [M3-1.0.0] 2026-12-04, [Module-3 | Claude]
### Added
- `app/world.py`: a read-only loader for `world/indicators.json` and `world/businesses.json` (never the answer key), with id/value lookup, live `add_indicators()` with synthetic-only validation, `defang()`, the prompt-injection detector `find_injections()` and the scam-theme guesser `guess_theme()`.
- `app/mock_stubs.py`: a mock `pivot_query()` and `cluster_campaigns()` that follow the Module 2 contract and run on the real world. It suppresses weak clues (IPs, kits, hub values shared by more than 25 domains).
- `app/engine_adapter.py`: uses Module 2's `engine/` when it can be imported and falls back to the mock otherwise. It normalises pivot and campaign outputs and forwards live ingests.
- `app/case_file.py` (Part C): a case object (summary, key facts, indicators with evidence, timeline, actions by party, misused brands, ignored injections, investigator notes), JSON and PDF export, and draft takedown emails.
- `app/kundli.py` (Part D): claim extraction, business matching with same-name disambiguation, Found / Not found / Not checked fields with citations, a 0–100 trust score, calibrated verdicts and an injection guard.
- `app/ui.py`: a Streamlit UI with Pivot explorer (pyvis graph and reasoning), Campaigns, Case file, Business Kundli and Add indicators tabs.
- `main.py`, `run.sh`: a one-command clean start (venv, dependencies, world check or generation, UI), plus `--no-ui` self-test mode.
- `requirements.txt`, `.gitignore`, `exports/.gitkeep`.
- `samples/module3/`: 3 case files (PDF and JSON) and 5 Kundli reports.
- `app/README.md`, `app/CHANGELOG.md`, `app/EXPLAINER_LOG.md`.
