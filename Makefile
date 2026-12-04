.PHONY: engine test

engine:
	python -m engine.clustering --out engine/output/clusters.json
	python -m engine.eval_bcubed --clusters engine/output/clusters.json --key world/answer_key.json
	python -m engine.api

test:
	python -m unittest discover -s tests/engine -v
	python -m unittest discover -s tests -v
