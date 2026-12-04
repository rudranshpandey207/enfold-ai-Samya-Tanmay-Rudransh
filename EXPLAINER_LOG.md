# Explainer Log

## [Module-2 | Antigravity] — Phase 1: Mock Data & Loader
- **What changed:** Built `engine/mock_data.py`, `engine/mock_answer_key.json`, `engine/loader.py`, and unit tests in `tests/engine/test_mock_and_loader.py`.
- **Why:** Allows Module 2 (graph builder, pivot engine, clustering, and B-cubed evaluation) to be developed and tested independently with realistic decoys (shared hosting IP, shared phishing kit, multi-step A→B→C chain) while also seamlessly loading `world/indicators.json` when present.
- **How it affects other modules:** No changes to `world/` or `scripts/`. `load_indicators()` provides a single clean entry point for downstream Module 2 components.

## [Module-2 | Antigravity] — Phase 2: Graph Builder
- **What changed:** Added `engine/graph_builder.py` and `tests/engine/test_graph.py`.
- **Why:** Turns raw indicator records into a weighted NetworkX graph without $O(N^2)$ all-pairs comparison by grouping on an inverted index, combining multiple shared clues via noisy-OR, and capping high-degree hubs (>25 nodes) so shared hosting/kits don't dominate.
- **How it affects other modules:** Provides `build_graph()` and `add_indicators()` for Phase 3 (`pivot.py`), Phase 4 (`clustering.py`), and Module 3's `engine_adapter.py`.

## [Module-2 | Antigravity] — Phase 3: Pivot Engine
- **What changed:** Added `engine/pivot.py` and `tests/engine/test_pivot.py`.
- **Why:** Given a single seed (domain, UPI, phone, or indicator ID), best-first expansion traces multi-hop scam infrastructure while blocking weak shared-hosting clues unless corroborated by a strong clue.
- **How it affects other modules:** Implements `engine.pivot.pivot_query`, which Module 3's `app/engine_adapter.py` calls directly.

## [Module-2 | Antigravity] — Phase 4: Clustering
- **What changed:** Added `engine/clustering.py` and `tests/engine/test_clustering.py`.
- **Why:** Groups scam infrastructure into campaigns without merging separate gangs that happen to buy the same phishing kit, and without pulling innocent shared-hosting sites into scam clusters.
- **How it affects other modules:** Outputs `clusters.json` compatible with both `scripts/evaluate.py` (`cluster_id`, `indicator_ids`) and Module 3 (`cluster_campaigns`).

## [Module-2 | Antigravity] — Phase 5: B-cubed Scorer
- **What changed:** Added `engine/eval_bcubed.py` and `tests/engine/test_eval_bcubed.py`.
- **Why:** Measures clustering quality (B-cubed P/R/F1) while keeping ground-truth reading strictly isolated to `eval_bcubed.py`.
- **How it affects other modules:** Writes `engine/output/score.json` for Phase 6 tuning; no runtime module reads the answer key.

## [Module-2 | Antigravity] — Phase 6: Real Data Integration
- **What changed:** Ran clustering, B-cubed evaluation, official `scripts/evaluate.py`, and 5-seed `pivot_query` checks on `world/indicators.json`.
- **Why:** Confirmed schema compatibility, 0.000 decoy contamination, all traps passing, and sub-30ms pivot latency.
- **How it affects other modules:** Module 2 is verified end-to-end against Module 1's real world data.

## [Module-2 | Antigravity] — Phase 7: API, Makefile & Final Polish
- **What changed:** Added `engine/api.py` and `Makefile`, finalized `README.md`, and released the `AGENTS.md` lock.
- **Why:** Exposes pivot, clustering, and incremental ingest over HTTP for Module 3/demo use, with a one-command `make engine` target.
- **How it affects other modules:** Module 2 is complete and unlocked.

## [Module-2+3 | Samya] — Full A↔B↔C↔D Integration
- **What changed:** `app/engine_adapter.py` now builds one Module 2 graph from the
  same in-memory world the UI uses, passes it to both `pivot_query` and
  `cluster_campaigns`, and feeds live uploads into
  `engine.graph_builder.add_indicators`. Campaign output is normalised so the
  UI shows real profiles and the last B-cubed score. `main.py --no-ui`,
  `app/ui.py`, the answer-key guard test and the docs were updated to match.
- **Why:** Before this, the app could call Module 2's pivot, but the campaign
  tab received `{"clusters": [...]}` and misread it as five fake campaigns;
  live uploads could not reach Module 2's graph at all because
  `add_indicators(graph, records)` was called with one argument; and the Part B
  score was invisible in the app. The result was a project that looked
  connected but silently fell back to mocks or served stale data.
- **How it affects other modules:** No change to `world/`, `scripts/` or the
  engine's public contracts. Module 3 now consumes Module 2 exactly as
  intended; the mock fallback still works if `engine/` is missing. The only
  extra file read is `engine/output/score.json` (a score, not the answer key).
- **Proof after the change:** `pivot engine: Module 2 engine`,
  `campaign engine: Module 2 engine`, 22 campaigns / 272 indicators,
  B-cubed F1 `0.8915`, official score `0.933`, 28 + 12 tests OK, and a new
  indicator uploaded live reached 48 pivot nodes and joined a campaign
  immediately.

## [Docs | Samya] — README & ownership sync after the history rewrite
- **What changed:** `README.md` and `AGENTS.md` now show the current state:
  accurate owners from the commit history (Rudransh → `world/` + `scripts/`,
  Tanmay → `engine/`, Samya → `app/`), 31 + 12 passing tests, the Kundli probe
  result (`49/49`), the new `scripts/eval_kundli.py` and
  `docs/SYSTEM_CHECK.md`, and the optional Flask requirement for the API.
  The sync section warns that clones made before the 2026-12-04 history
  rewrite must be reset or re-cloned once.
- **Why:** The history rewrite changed every commit hash, and teammates'
  latest work (Kundli probe evaluator, adapter rewrite, system check) had
  landed after the README was written. Old numbers and owners would have
  misled both teammates and evaluators.
- **How it affects other modules:** Documentation only — no code or contracts
  changed. `world/`, `engine/` and `app/` behave exactly as before; the README
  now points to the system check and probe scripts that already exist.
- **Proof:** `tests/` 31 OK, `tests/engine/` 12 OK, `./run.sh --no-ui` OK,
  `scripts/eval_kundli.py` 49/49, working tree clean and `main` equal to the
  rewritten `origin/main`.

## [Tests | Samya] — One test that proves the whole workflow
- **What changed:** Added `tests/test_workflow.py` with ten tests that run the
  product in the same order an analyst uses it: load the world, pivot from a
  scam seed, confirm weak clues do not drag in decoys, recover campaigns,
  score them with both B-cubed and the official evaluator, build PDF + JSON
  case files from a pivot and a campaign, run the Business Kundli (including
  the hidden-instruction case), upload a new indicator live and confirm it
  joins the pivot and a campaign, then render the Streamlit UI.
- **Why:** The existing tests checked pieces. Nothing proved that the pieces
  still fit together after a merge, a world regeneration or a history rewrite.
  This test fails loudly if any seam breaks — for example, if the adapter
  stops sharing the Module 2 graph, if a case file loses its actions, or if the
  UI stops finding campaigns.
- **How it affects other modules:** It only reads existing public functions;
  no production code or contracts changed. Optional dependencies are skipped
  when absent, so the dependency-free CI job still passes.
- **Proof:** `tests/` 41 OK (10/10 workflow), `tests/engine/` 12 OK; with
  system Python 3.9 and no third-party packages the same file gives 3 OK and
  7 skips, no failures.

## [Module-3 | Samya] — A UI that looks like an investigation console
- **What changed:** Added `.streamlit/config.toml` for a dark theme and a
  presentation-only stylesheet + hero in `app/ui.py`. The graph now uses a
  brighter palette on a dark canvas, larger labelled nodes, a glowing seed star
  and low-opacity confidence-coloured edges. Tabs wrap on narrow screens,
  buttons/metrics/expanders have a glassy gradient style, and the Kundli score
  is a clean `35/100` card instead of a truncated metric.
- **Why:** The default Streamlit look was plain and the graph read as a cyan
  hairball with a white frame. A dark "investigation console" makes the demo
  look finished, keeps the focus on the evidence, and stays readable on a
  laptop or phone-width browser.
- **How it affects other modules:** Visual only. No data, verdict, score or
  contract changed; `world/`, `engine/` and the Part C/D logic are untouched.
  The theme is applied by Streamlit itself, so it also works when the app is
  started with `./run.sh`.
- **Proof:** Streamlit AppTest still reports 5 tabs and no exceptions;
  `tests/` 41 OK and `tests/engine/` 12 OK. Verified the hero, wrapped tabs,
  graph, Campaigns and Kundli tabs in a live browser.

## [Deploy | Samya] — Ready for Streamlit Community Cloud
- **What changed:** The graph now uses `st.iframe` instead of the deprecated
  `st.components.v1.html`, `requirements.txt` asks for `streamlit>=1.68`, and
  the README has the exact Community Cloud fields (repo, branch, main file,
  Python version).
- **Why:** Community Cloud installs the latest Streamlit from
  `requirements.txt`. The old component is scheduled for removal, which would
  have broken the graph on a fresh deploy even though it still worked locally.
- **How it affects other modules:** Visual/embedding only; the graph HTML and
  data are unchanged. No secrets, database or external service is required, so
  deployment is a single GitHub-backed Streamlit app.
- **Proof:** The graph renders through `st.iframe` in a live browser with the
  dark canvas and labels; `tests/test_workflow.py` 10/10 OK.

## [Docs | Samya] — The README now shows the live app and how to run it
- **What changed:** The README opens with the live Streamlit link and badge,
  has numbered local-run steps (clone → `./run.sh` / `python main.py` →
  localhost:8501), and the deployment section now says the app is already live,
  how to redeploy it, and why a fresh deploy needs your own fork or admin rights.
- **Why:** The app is deployed, but a reader landing on the repo had to scroll
  to find the URL and the run instructions were mixed with deployment details.
  This makes the submission self-explanatory for evaluators.
- **How it affects other modules:** Documentation only; no code or contract
  changed.
- **Proof:** The live URL serves the app titled
  "Scam Graph - Case Builder · Streamlit"; tests remain 41 OK + 12 OK.
