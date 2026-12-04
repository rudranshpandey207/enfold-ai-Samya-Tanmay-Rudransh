PY ?= python3
VENV_PY := .venv/bin/python
RUNPY := $(shell [ -x $(VENV_PY) ] && echo $(VENV_PY) || echo $(PY))

.PHONY: run no-ui engine test app-test doctor score

run:
	./run.sh

no-ui:
	./run.sh --no-ui

engine:
	$(RUNPY) -m engine.clustering --out engine/output/clusters.json
	$(RUNPY) -m engine.eval_bcubed --clusters engine/output/clusters.json --key world/answer_key.json
	$(RUNPY) -m engine.api

test:
	$(RUNPY) -m unittest discover -s tests/engine -v
	$(RUNPY) -m unittest discover -s tests -v

app-test:
	$(RUNPY) -m unittest discover -s tests -p "test_workflow.py" -v

doctor:
	$(RUNPY) scripts/doctor.py

score:
	$(RUNPY) -m engine.clustering --out engine/output/clusters.json
	$(RUNPY) -m engine.eval_bcubed --clusters engine/output/clusters.json --key world/answer_key.json
	$(RUNPY) scripts/evaluate.py engine/output/clusters.json
