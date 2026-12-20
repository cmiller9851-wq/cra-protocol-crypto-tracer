"""CRA Protocol crypto-tracer API. Owner/credit: Cory Miller.

Wire fix 2026-12-20: create_app(core) factory (injectable for tests), real
400/404/500 status tuples, Neo4j driver lives for the process lifetime (no
teardown close per request), demo seed only when SEED_DEMO_DATA=true,
/healthz verifies DB connectivity (503 when down), debug off unless
FLASK_DEBUG=true.
"""
import os
from flask import Flask, jsonify, request


def create_app(core=None):
    app = Flask(__name__)
    if core is None:
        from tracer_core import CRAProtocolCore, seed_demo_data
        core = CRAProtocolCore()
        if os.getenv("SEED_DEMO_DATA", "").lower() == "true":
            seed_demo_data(core)
    app.config["CORE"] = core

    @app.route("/healthz")
    def healthz():
        try:
            core.verify_connectivity()
        except Exception as exc:  # noqa: BLE001
            return jsonify({"status": "unhealthy",
                            "error": type(exc).__name__}), 503
        return jsonify({"status": "ok"}), 200

    @app.route("/api/v1/address/<address_hash>", methods=["GET"])
    def get_address_details(address_hash):
        query = """
        MATCH (a:Address {hash: $hash})
        OPTIONAL MATCH (a)-[:OWNED_BY]->(e:Entity)
        RETURN properties(a) AS address_data, properties(e) AS entity_data
        """
        try:
            with core.driver.session(database="neo4j") as session:
                result = session.run(query, hash=address_hash).single()
                if not result:
                    return jsonify({"error": "Address not found in graph"}), 404
                address_data = result["address_data"]
                entity_data = result["entity_data"]
                return jsonify({
                    "address": address_data["hash"],
                    "risk_score": address_data.get("risk_score", 0.0),
                    "is_high_risk": address_data.get("is_high_risk", False),
                    "attributed_entity": entity_data if entity_data else None,
                    "first_seen": address_data.get("first_seen"),
                    "last_seen": address_data.get("last_seen"),
                }), 200
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": "Database query failed",
                            "details": str(exc)}), 500

    @app.route("/api/v1/trace_graph", methods=["GET"])
    def run_trace_graph():
        start_address = request.args.get("start_address")
        if not start_address:
            return jsonify({"error": "Missing 'start_address' parameter"}), 400
        try:
            graph_data = core.trace_and_format_graph(start_address)
            return jsonify({
                "trace_id": f"TRACE-{os.urandom(4).hex()}",
                "status": "COMPLETED",
                "start_address": start_address,
                "visualization_data": {"nodes": graph_data["nodes"],
                                       "edges": graph_data["edges"]},
                "summary": graph_data["summary"],
            }), 200
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": "Tracing execution failed",
                            "details": str(exc)}), 500

    @app.route("/api/v1/analyze_mixer", methods=["GET"])
    def analyze_mixer_route():
        source_address = request.args.get("source_address")
        mixer_name = request.args.get("mixer_name")
        if not source_address or not mixer_name:
            return jsonify({"error": "Missing 'source_address' or "
                                     "'mixer_name' parameter"}), 400
        try:
            return jsonify(core.analyze_mixer_flow(source_address,
                                                   mixer_name)), 200
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": "Mixer analysis failed",
                            "details": str(exc)}), 500

    return app


if __name__ == "__main__":
    create_app().run(
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "").lower() == "true")
