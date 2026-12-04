# EnfoldAI Hackathon: Scam Graph Track

Give the tool one scam link, UPI ID or phone number. It finds the whole operation behind it and produces a case file the police can act on. Everything runs offline on a synthetic world.

## Run (one command)

```bash
./run.sh          # or: python main.py
```

The script sets up `.venv`, installs dependencies, validates or generates the world, and opens the UI at http://localhost:8501. Run `./run.sh --no-ui` for a quick self-test without a browser.

## Modules

| Module | Folder | Parts | Docs |
|---|---|---|---|
| 1: World & data generator | `world/`, `scripts/` | Fictional world and answer key | [world/README.md](world/README.md) |
| 2: Graph, pivot & clustering | `engine/` | A (pivot engine), B (campaigns and B-cubed F1) | `engine/README.md` |
| 3: Case file, Kundli, UI | `app/`, `main.py`, `run.sh` | C (case file), D (Business Kundli), UI | [app/README.md](app/README.md) |

Each module keeps its own `CHANGELOG.md` and `EXPLAINER_LOG.md` in its folder, so teammates never edit the same log file.

## Investigator's code
Maps infrastructure and businesses, never people. Makes no live lookups. Cites evidence for every claim. Uses calibrated verdicts only. Treats page text as data, not instructions. Only the evaluation script reads `world/answer_key.json`.
