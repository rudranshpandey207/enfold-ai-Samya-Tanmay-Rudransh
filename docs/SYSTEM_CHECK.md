# System check: all three modules together

_Last run 2026-12-04 on `main` after the Module 2 merge (commit 331c0a9 plus the fixes in world/CHANGELOG [1.7.1]–[1.8.0])._

| # | What | Command / entry point | Result |
|---|---|---|---|
| 1 | World data valid and in sync with the generator | `python scripts/generate_world.py --check-only` and regenerate + diff | OK, byte-identical |
| 2 | Module 1 + cross-module tests | `python -m unittest discover -s tests` | OK (also with a Windows cp1252 console and without networkx/flask, as on CI) |
| 3 | Module 2 unit tests | `python -m unittest discover -s tests/engine` | OK |
| 4 | Module 2 CLI → Module 1 evaluator | `python scripts/run_pipeline.py --skip-generate --cluster-cmd "python -m engine.clustering"` | overall 0.933, decoy contamination 0, all traps passed |
| 5 | Module 2's own B-cubed scorer | `python -m engine.eval_bcubed --clusters ... --key world/answer_key.json` | B-cubed F1 0.8915 (matches Module 1's evaluator) |
| 6 | Benchmark (5 seeds × 3 levels) | `python scripts/benchmark.py --engine baseline --engine app --markdown` | Module 2: 0.925 normal, 0.930 hard; baseline 0.691 / 0.314 |
| 7 | Module 3 adapter picks up Module 2 | `app.engine_adapter.Engine` | pivot and campaigns both report "Module 2 engine" |
| 8 | Pivot from a scam domain | `Engine.pivot("echallan-online-ts.example")` | 48 nodes, 539 edges; decoy seeds stay small |
| 9 | Ingest a new record into Module 2 | `Engine.ingest([...])` | fixed in [1.8.0]; the new record joins the pivot and the right campaign |
| 10 | Case files | `case_from_pivot` / `case_from_campaign` → `to_pdf_bytes` | valid PDFs (about 23–27 KB) |
| 11 | Kundli business checker | `python scripts/eval_kundli.py` | 49/49, false trust 0, false accusation 0 |
| 12 | Web UI renders with Module 2 behind it | Streamlit `AppTest` on `app/ui.py`, plus a headless server | 5 tabs, no exceptions; pivot, case file and Kundli clicks all OK; HTTP 200 |
| 13 | Module 2 REST API | Flask test client on `engine/api.py` | `/pivot` 200 (400 without a seed), `/clusters` 200, `/ingest` 200 |

## Open items for teammates

- **Module 2:** recall. Pairwise recall is 0.80, and 5 campaigns come out as 22 clusters. Merging fragments that share a kit plus one more clue should raise the score.
- **Module 2:** `engine/api.py` needs `flask`, which is not in `requirements.txt`. Add it, or note that the API is optional.
- **Module 2 (optional):** expose `ingest_indicators(records)`, which updates the pivot graph, so callers don't need the graph object.
- **Module 3:** `st.components.v1.html` is deprecated; Streamlit asks to use `st.iframe`. It still works on 1.68.
