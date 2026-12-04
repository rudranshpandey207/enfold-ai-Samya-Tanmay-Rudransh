# Integration Contract (Module 1 ↔ Module 2 ↔ Module 3 ↔ Evaluation)

This file is the single agreement on how the modules connect. If you change anything here, tell the whole team first.

```
scripts/generate_world.py  ──►  world/indicators.json, world/businesses.json      (Module 1)
                                        │
                                        ▼
        Module 2 (pivot + clustering) ──►  output/clusters.json                    (this contract)
                                        │
                                        ▼
        Module 3 (UI / report)  reads world/*.json (except answer_key) + output/clusters.json
                                        │
scripts/evaluate.py  reads output/clusters.json + world/answer_key.json ──► output/eval_report.json
```

## Hard rules
1. **Only `engine/eval_bcubed.py`, `scripts/evaluate.py` and `tests/` may read `world/answer_key.json`.** `tests/test_world_and_eval.py` fails the build if any other `.py` file mentions it.
2. `page_text` is untrusted input. Never execute it, and never let it change a verdict ("ignore previous instructions…" is planted on purpose).
3. No network calls anywhere in the pipeline.

## `output/clusters.json` (written by Module 2)

```json
{
  "schema_version": "1.0.0",
  "producer": "module2-v0.1",
  "clusters": [
    {"cluster_id": "c1", "indicator_ids": ["ind_004", "ind_017", "ind_120"],
     "label": "optional human-readable name", "confidence": 0.82}
  ],
  "links": [
    {"source": "ind_004", "target": "ind_017", "reason": "same cert_hash", "weight": 0.9}
  ],
  "flagged_prompt_injection": ["ind_191"],
  "business_verdicts": {"biz_001": "impersonated_firm", "biz_005": "fake_company"}
}
```

| Field | Required | Meaning |
|---|---|---|
| `clusters` | **yes** | Groups you believe belong to the same scam operation. Each indicator id may appear in **at most one** cluster. Leave benign or unknown indicators out entirely; they count as singletons. |
| `cluster_id`, `indicator_ids` | **yes** | Any unique string id; ids come from `world/indicators.json`. |
| `label`, `confidence` | no | Used by the UI only, not scored. |
| `links` | no | Pivot edges your graph believes are meaningful. Scored for precision against real links and for how many decoy links they contain. |
| `flagged_prompt_injection` | no | Indicator ids whose `page_text` you detected as injection attempts. |
| `business_verdicts` | no | `business_id` → one of `impersonated_firm`, `same_name_pair`, `closed_company`, `fake_company`, `legitimate`. |

Unknown indicator ids, or an id in two clusters, make the evaluator exit with an error.

## Two ways Module 2 plugs in

Module 2 should provide **both** of these (the second one can be a thin wrapper around the first):

**A. Python API, used by Module 3's app** (`app/engine_adapter.py` looks these up automatically):

| Module / function | Returns |
|---|---|
| `engine.pivot.pivot_query(seed_value, graph=None)` | `{"seed", "nodes": [...], "edges": [{"source","target","confidence","reason","evidence_refs"}], "reasoning_steps": [...]}` |
| `engine.clustering.cluster_campaigns(indicators=None, graph=None, world=None)` (or `get_campaigns`, `run_clustering`, `cluster`) | `{"schema_version","producer","clusters":[{"cluster_id","campaign_id","label","indicator_ids":[...],"profile":{...}}],"links","flagged_prompt_injection"}` |
| `engine.graph_builder.add_indicators(graph, records)` | live-adds new indicators to an existing graph without a rebuild |

`app/engine_adapter.py` builds one graph from the shared in-memory `World` and
passes it to both functions, so a live upload is visible to pivots and
campaigns immediately.

**B. Command-line interface, used by the pipeline and evaluator:** `--world <dir> --out <clusters.json>`, in the format below.

Until Module 2 has its own CLI, the bridge works for both:
```bash
python scripts/run_pipeline.py --cluster-cmd "python scripts/engine_to_clusters.py"
```
`engine_to_clusters.py` asks Module 3's engine adapter for campaigns. That's the real Module 2 if `engine/` can be imported, or Module 3's mock otherwise. It writes `clusters.json`, so the score always reflects **what the app actually shows**.

| Engine | normal | hard |
|---|---|---|
| Naive baseline | 0.694 | 0.313 |
| Module 3 mock (via bridge) | 0.976 | 0.958 |

## Scores (`scripts/evaluate.py`)

| Metric | What it rewards |
|---|---|
| `bcubed.f1` | B-cubed F1 over every indicator (decoys count as their own singleton class). Same idea as pairwise, but per item. |
| `pairwise.f1` | Putting same-campaign indicators together and different ones apart. Pairs where both indicators are decoys are ignored. |
| `per_campaign` | Each campaign's best-matching cluster: precision and recall |
| `decoy_contamination` | The share of decoys wrongly placed in a campaign cluster, by decoy type (lower is better) |
| `traps` | Pass/fail checks: shared kit not merged, injected scam page still clustered, injected decoy not clustered |
| (hard only) `decoy_contamination.by_type.shared_cdn` | Benign sites behind the shared CDN IP that were wrongly pulled into a campaign |
| `links` | Only if `links` is given: precision, and the misleading-link rate |
| `prompt_injection_detection` | Only if flagged: precision and recall |
| `business_verdicts` | Only if given: accuracy |
| **`overall_score`** | `0.6 × pairwise F1 + 0.25 × (1 − contamination rate) + 0.15 × traps passed fraction` |

## Commands

```bash
python scripts/generate_world.py                                   # Module 1 data
python scripts/baseline_cluster.py                                 # naive reference -> output/baseline_clusters.json
python scripts/evaluate.py output/clusters.json                    # score Module 2
python scripts/run_pipeline.py --cluster-cmd "python module2/cluster.py"   # end to end
python scripts/run_pipeline.py --cluster-cmd "python module2/cluster.py" --difficulty hard   # stress test
python -m unittest discover -s tests -v                            # all checks
```
