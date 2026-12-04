"""Small REST API for Module 2 (Scam Graph Engine)."""
from __future__ import annotations

from flask import Flask, jsonify, request

from engine.clustering import cluster_campaigns
from engine.graph_builder import add_indicators, build_graph
from engine.loader import load_indicators
from engine.pivot import pivot_query

app = Flask(__name__)
_GRAPH = build_graph(load_indicators())


@app.get("/pivot")
def get_pivot():
    seed = request.args.get("seed", "").strip()
    if not seed:
        return jsonify({"error": "Missing required query parameter: seed"}), 400
    return jsonify(pivot_query(seed, graph=_GRAPH))


@app.get("/clusters")
def get_clusters():
    return jsonify(cluster_campaigns(graph=_GRAPH))


@app.post("/ingest")
def post_ingest():
    payload = request.get_json(silent=True)
    if isinstance(payload, dict):
        records = payload.get("records", [])
    elif isinstance(payload, list):
        records = payload
    else:
        return jsonify({"error": "Expected JSON list or {'records': [...]}"}), 400
    add_indicators(_GRAPH, records)
    return jsonify(
        {
            "ingested": len(records),
            "nodes": _GRAPH.number_of_nodes(),
            "edges": _GRAPH.number_of_edges(),
        }
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050, debug=False)
