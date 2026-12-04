# EnfoldAI — Scam Graph Track

## Module 2: Graph, Pivot & Clustering Engine (`engine/`)

Offline infrastructure-pivoting and campaign-clustering engine built in Python.

### Setup & Tests
```bash
python -m unittest discover -s tests/engine -v
python -m unittest discover -s tests -v
```

### Progress
- **Phase 1**: Synthetic mock dataset (`engine/mock_data.py`, 60 indicators), mock answer key (`engine/mock_answer_key.json`), and `load_indicators()` (`engine/loader.py`).
- **Phase 2**: Weighted graph builder (`engine/graph_builder.py`) with inverted index, noisy-OR edge merging, hub capping (>25 nodes), and incremental `add_indicators()`.
- **Phase 3**: Best-first pivot engine (`engine/pivot.py`) with weak-edge corroboration, hop/confidence cutoffs, and plain-English reasoning steps.
- **Phase 4**: Campaign clustering (`engine/clustering.py`) with `python -m engine.clustering --out engine/output/clusters.json`.
- **Phase 5**: B-cubed scorer (`engine/eval_bcubed.py`) — initial score on `world/indicators.json`: P=`0.9461`, R=`0.8428`, F1=`0.8915`.
- **Phase 6**: Verified on `world/indicators.json` — `scripts/evaluate.py` overall score `0.933` (baseline `0.694`), decoy contamination `0.000`, all traps `PASS`, `pivot_query` `< 0.03s`.
