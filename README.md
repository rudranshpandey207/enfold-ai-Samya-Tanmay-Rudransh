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
