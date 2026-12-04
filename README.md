# EnfoldAI — Scam Graph Track

## Module 2: Graph, Pivot & Clustering Engine (`engine/`)

Offline infrastructure-pivoting and campaign-clustering engine built in Python (`networkx` + `flask`).

### Run Commands
```bash
# Cluster indicators -> engine/output/clusters.json
python -m engine.clustering --out engine/output/clusters.json

# Score with B-cubed (uses world/answer_key.json, falls back to engine/mock_answer_key.json)
python -m engine.eval_bcubed --clusters engine/output/clusters.json --key world/answer_key.json

# Score with Module 1 official evaluator
python scripts/evaluate.py engine/output/clusters.json

# Start REST API (GET /pivot?seed=..., GET /clusters, POST /ingest)
python -m engine.api

# Or run all three via Makefile
make engine
```

### Tests
```bash
python -m unittest discover -s tests/engine -v
python -m unittest discover -s tests -v
```

### Scores on `world/indicators.json` (334 indicators)
- **B-cubed (`engine/eval_bcubed.py`)**: Precision `0.9461`, Recall `0.8428`, F1 `0.8915`
- **Official Evaluator (`scripts/evaluate.py`)**: Overall Score `0.933` (naive baseline: `0.694`), Pairwise `P=1.000`, Decoy Contamination `0.000`, All 4 Traps `PASS`
- **Pivot Latency**: `0.012s–0.027s` per seed

### Contracts
- `pivot_query(seed_value: str) -> dict`: `{"seed", "nodes", "edges", "reasoning_steps"}`
- `engine/output/clusters.json`: `{"schema_version", "producer", "clusters": [{"cluster_id", "campaign_id", "scam_type", "label", "indicator_ids", "core_fingerprints", "first_seen", "last_seen", "indicator_count", "confidence", "why_grouped"}], "links", "flagged_prompt_injection"}`

### Troubleshooting
- **`ModuleNotFoundError: No module named 'engine.loader'`**: Run `unittest` from the repository root (`enfold-ai-Samya-Tanmay-Rudransh/`).
- **Missing `networkx` or `flask`**: Run `pip install networkx flask`.
