"""CRA Protocol crypto-tracer API. Owner/credit: Cory Miller.

Wire fix 2026-12-20: create_app(core) factory (injectable for tests), real
400/404/500 status tuples, Neo4j driver lives for the process lifetime (no
teardown close per request), demo seed only when SEED_DEMO_DATA=true,
/healthz verifies DB connectivity (503 when down), debug off unless
FLASK_DEBUG=true.

Mobile/live extension 2026-12-25: public-chain lookups, tenant-isolated
investigations, rate limits, and LiveTraceCore when Neo4j is not configured.
Demo fixtures are never returned as live evidence.
"""
from __future__ import annotations

import os
from typing import Any, Dict, Optional

from flask import Flask, Response, jsonify, request

from chain_client import ChainClientError, lookup, provider_health
from chain_ids import QueryRejected, classify_query, require_address, sanitize_query
from graph_engine import LiveTraceCore, build_trace, mixer_analysis
from security import (
    apply_security_headers,
    check_rate_limit,
    extract_bearer,
    redact,
    LOG,
)
import store


def _error(message: str, status: int, **extra: Any):
    body = {"error": message}
    body.update(extra)
    return jsonify(body), status


def _require_tenant():
    token = extract_bearer(request)
    tenant_id = store.resolve_tenant(token)
    if not tenant_id:
        return None, _error("Authentication required", 401)
    return tenant_id, None


def create_app(core=None):
    app = Flask(__name__)
    app.config["JSON_SORT_KEYS"] = False
    if core is None:
        if os.getenv("NEO4J_PASSWORD"):
            from tracer_core import CRAProtocolCore, seed_demo_data
            core = CRAProtocolCore()
            if os.getenv("SEED_DEMO_DATA", "").lower() == "true":
                seed_demo_data(core)
        else:
            core = LiveTraceCore()
    app.config["CORE"] = core
    store.init_db()

    @app.before_request
    def _before():
        if request.method == "OPTIONS":
            return apply_security_headers(Response(status=204))
        limited = check_rate_limit(request)
        if limited:
            resp, status = limited
            resp.status_code = status
            return apply_security_headers(resp)
        LOG.info("request method=%s path=%s", request.method, request.path)

    @app.after_request
    def _after(resp):
        return apply_security_headers(resp)

    @app.route("/healthz")
    def healthz():
        try:
            core.verify_connectivity()
        except Exception as exc:  # noqa: BLE001
            return jsonify({"status": "unhealthy",
                            "error": type(exc).__name__}), 503
        payload = {"status": "ok", "mode": getattr(core, "mode", "neo4j")}
        if getattr(core, "mode", None) == "live_public_chain":
            payload["providers"] = provider_health().get("providers")
        return jsonify(payload), 200

    @app.route("/api/v1/networks", methods=["GET"])
    def networks():
        return jsonify({
            "networks": [
                {
                    "id": "bitcoin",
                    "name": "Bitcoin",
                    "asset": "BTC",
                    "address_examples": ["1…", "3…", "bc1…"],
                    "sources": ["blockstream.info", "mempool.space"],
                },
                {
                    "id": "ethereum",
                    "name": "Ethereum",
                    "asset": "ETH",
                    "address_examples": ["0x…"],
                    "sources": [
                        "ethereum.publicnode.com",
                        "cloudflare-eth.com",
                        "routescan.io",
                        "ethplorer.io",
                    ],
                },
            ],
            "custody": False,
            "signing": False,
            "demo_data": False,
        }), 200

    @app.route("/api/v1/address/<address_hash>", methods=["GET"])
    def get_address_details(address_hash):
        if hasattr(core, "get_address_intelligence"):
            try:
                sanitize_query(address_hash)
                payload = core.get_address_intelligence(address_hash)
                return jsonify(payload), 200
            except QueryRejected as exc:
                return _error(str(exc), 400)
            except ChainClientError as exc:
                return _error("Public chain lookup failed", 502, details=str(exc))
            except Exception:  # noqa: BLE001
                LOG.exception("address lookup failed")
                return _error("Address lookup failed", 500)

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
                attributed = entity_data if entity_data else None
                return jsonify({
                    "address": address_data["hash"],
                    "risk_score": address_data.get("risk_score", 0.0),
                    "is_high_risk": address_data.get("is_high_risk", False),
                    "attributed_entity": attributed,
                    "first_seen": address_data.get("first_seen"),
                    "last_seen": address_data.get("last_seen"),
                    "ownership_inferred": False,
                    "intelligence_note": (
                        "Graph attribution is only as reliable as the loaded labels. "
                        "An address is not proof of ownership."
                    ),
                    "demo_data": os.getenv("SEED_DEMO_DATA", "").lower() == "true",
                }), 200
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": "Database query failed",
                            "details": type(exc).__name__}), 500

    @app.route("/api/v1/tx/<tx_hash>", methods=["GET"])
    def get_transaction(tx_hash):
        try:
            kind, chain, normalized = classify_query(tx_hash)
            if kind != "transaction":
                return _error("Expected a transaction hash", 400)
            payload = lookup("transaction", chain, normalized)
            return jsonify(payload), 200
        except QueryRejected as exc:
            return _error(str(exc), 400)
        except ChainClientError as exc:
            status = 404 if "not found" in str(exc).lower() else 502
            return _error("Public chain lookup failed", status, details=str(exc))

    @app.route("/api/v1/search", methods=["GET"])
    def search():
        raw = request.args.get("q")
        try:
            kind, chain, normalized = classify_query(raw or "")
        except QueryRejected as exc:
            return _error(str(exc), 400)
        try:
            if kind == "address":
                if hasattr(core, "get_address_intelligence"):
                    payload = core.get_address_intelligence(normalized)
                else:
                    payload = lookup("address", chain, normalized)
            else:
                payload = lookup("transaction", chain, normalized)
            payload["classified_as"] = kind
            return jsonify(payload), 200
        except ChainClientError as exc:
            return _error("Public chain lookup failed", 502, details=str(exc))

    @app.route("/api/v1/trace_graph", methods=["GET"])
    def run_trace_graph():
        start_address = request.args.get("start_address")
        if not start_address:
            return jsonify({"error": "Missing 'start_address' parameter"}), 400
        try:
            sanitize_query(start_address)
        except QueryRejected as exc:
            return _error(str(exc), 400)
        try:
            graph_data = core.trace_and_format_graph(start_address)
            full = graph_data.get("full") if isinstance(graph_data, dict) else None
            body: Dict[str, Any] = {
                "trace_id": (full or {}).get("trace_id") or f"TRACE-{os.urandom(4).hex()}",
                "status": "COMPLETED",
                "start_address": start_address,
                "visualization_data": {"nodes": graph_data["nodes"],
                                       "edges": graph_data["edges"]},
                "summary": graph_data["summary"],
                "demo_data": False if full else os.getenv("SEED_DEMO_DATA", "").lower() == "true",
                "ownership_inferred": False,
            }
            if full:
                body.update({
                    "chain": full.get("chain"),
                    "heuristics": full.get("heuristics"),
                    "sources": full.get("sources"),
                    "notes": full.get("notes"),
                    "balance": full.get("balance"),
                    "address": full.get("address"),
                    "observed_transaction": full.get("observed_transaction"),
                })
            return jsonify(body), 200
        except QueryRejected as exc:
            return _error(str(exc), 400)
        except ChainClientError as exc:
            return _error("Public chain lookup failed", 502, details=str(exc))
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": "Tracing execution failed",
                            "details": type(exc).__name__}), 500

    @app.route("/api/v1/analyze_mixer", methods=["GET"])
    def analyze_mixer_route():
        source_address = request.args.get("source_address")
        mixer_name = request.args.get("mixer_name")
        if not source_address or not mixer_name:
            return jsonify({"error": "Missing 'source_address' or "
                                     "'mixer_name' parameter"}), 400
        try:
            sanitize_query(source_address)
            sanitize_query(mixer_name)
        except QueryRejected as exc:
            return _error(str(exc), 400)
        try:
            result = core.analyze_mixer_flow(source_address, mixer_name)
            if isinstance(result, dict):
                result.setdefault("ownership_inferred", False)
                result.setdefault("demo_data", False)
            return jsonify(result), 200
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": "Mixer analysis failed",
                            "details": type(exc).__name__}), 500

    @app.route("/api/v1/licenses/claim", methods=["POST"])
    def claim_license():
        body = request.get_json(silent=True) or {}
        session_id = str(body.get("session_id") or "")
        if not session_id.startswith("cs_"):
            return _error("A checkout session id is required", 400)
        claimed = store.claim_license(session_id)
        if not claimed:
            return jsonify({"status": "pending", "error": "Payment confirmation is still pending"}), 409
        if claimed.get("status") == "already_claimed":
            return _error("This license was already claimed. Use the key you saved.", 409)
        return jsonify({
            "status": "claimed",
            "license_key": claimed["license_key"],
            "note": "Save this license key. It is shown once. Basic tracing stays free without it.",
        }), 200

    @app.route("/api/v1/session", methods=["POST"])
    def create_session():
        body = request.get_json(silent=True) or {}
        license_id = store.redeem_license(str(body.get("license_key") or ""))
        if not license_id:
            return _error(
                "A paid professional license is required for watchlists, saved cases, alerts, and reports",
                402,
                checkout="https://quickprompt.solutions/tracer",
            )
        created = store.create_tenant(label=str(body.get("label") or "device"), license_id=license_id)
        return jsonify({
            "tenant_id": created["tenant_id"],
            "token": created["token"],
            "note": "Professional license accepted. Basic tracing needs no registration.",
        }), 201

    @app.route("/api/v1/account", methods=["DELETE"])
    def delete_account():
        tenant_id, err = _require_tenant()
        if err:
            return err
        store.delete_tenant(tenant_id)
        return jsonify({"status": "deleted", "tenant_id": tenant_id}), 200

    @app.route("/api/v1/watchlist", methods=["GET", "POST"])
    def watchlist():
        tenant_id, err = _require_tenant()
        if err:
            return err
        if request.method == "GET":
            return jsonify({"items": store.list_watch(tenant_id)}), 200
        body = request.get_json(silent=True) or {}
        try:
            chain, address = require_address(str(body.get("address") or ""))
        except QueryRejected as exc:
            return _error(str(exc), 400)
        item = store.add_watch(tenant_id, chain, address)
        return jsonify(item), 201

    @app.route("/api/v1/watchlist/<item_id>", methods=["DELETE"])
    def watchlist_delete(item_id):
        tenant_id, err = _require_tenant()
        if err:
            return err
        if not store.delete_watch(tenant_id, item_id):
            return _error("Watchlist item not found", 404)
        return jsonify({"status": "deleted"}), 200

    @app.route("/api/v1/investigations", methods=["GET", "POST"])
    def investigations():
        tenant_id, err = _require_tenant()
        if err:
            return err
        if request.method == "GET":
            return jsonify({"items": store.list_investigations(tenant_id)}), 200
        body = request.get_json(silent=True) or {}
        title = str(body.get("title") or "Untitled investigation")[:120]
        payload = body.get("payload") or {}
        if not isinstance(payload, dict):
            return _error("payload must be an object", 400)
        saved = store.save_investigation(tenant_id, title, payload)
        return jsonify(saved), 201

    @app.route("/api/v1/investigations/<investigation_id>", methods=["GET", "DELETE"])
    def investigation_item(investigation_id):
        tenant_id, err = _require_tenant()
        if err:
            return err
        if request.method == "DELETE":
            if not store.delete_investigation(tenant_id, investigation_id):
                return _error("Investigation not found", 404)
            return jsonify({"status": "deleted"}), 200
        item = store.get_investigation(tenant_id, investigation_id)
        if not item:
            return _error("Investigation not found", 404)
        return jsonify(item), 200

    @app.route("/api/v1/alerts", methods=["GET", "POST"])
    def alerts():
        tenant_id, err = _require_tenant()
        if err:
            return err
        if request.method == "GET":
            return jsonify({
                "items": store.list_alerts(tenant_id),
                "delivery": "in_app_only",
                "note": "Push delivery is not enabled until a production notification service is authorized.",
            }), 200
        body = request.get_json(silent=True) or {}
        try:
            chain, address = require_address(str(body.get("address") or ""))
        except QueryRejected as exc:
            return _error(str(exc), 400)
        return jsonify(store.add_alert(tenant_id, chain, address)), 201

    @app.route("/api/v1/reports", methods=["POST"])
    def reports():
        tenant_id, err = _require_tenant()
        if err:
            return err
        body = request.get_json(silent=True) or {}
        query = str(body.get("query") or "")
        try:
            kind, chain, normalized = classify_query(query)
        except QueryRejected as exc:
            return _error(str(exc), 400)
        try:
            if kind == "address":
                evidence = build_trace(normalized)
            else:
                evidence = lookup("transaction", chain, normalized)
        except ChainClientError as exc:
            return _error("Public chain lookup failed", 502, details=str(exc))
        report = {
            "title": f"QPS CRA forensic report: {normalized}",
            "generated_at": evidence.get("observed_at") or evidence.get("address", {}).get("observed_at"),
            "query": normalized,
            "chain": chain,
            "query_type": kind,
            "disclaimer": (
                "Observed public-chain data only. Heuristic flags are inferred. "
                "This report does not identify a natural person or prove ownership. "
                "Demo fixtures are excluded."
            ),
            "evidence": evidence,
            "demo_data": False,
            "ownership_inferred": False,
        }
        return jsonify(report), 200

    @app.route("/api/v1/privacy", methods=["GET"])
    def privacy():
        return jsonify({
            "product": "QPS CRA Crypto Tracer",
            "public_chain_only": True,
            "custody": False,
            "collects": [
                "Search queries for public addresses and transaction hashes",
                "Optional tenant token for watchlists and saved investigations",
                "Standard request logs with redacted identifiers",
            ],
            "does_not_collect": [
                "Seed phrases",
                "Private keys",
                "Wallet signing material",
                "Payment card data",
            ],
            "account_deletion": "DELETE /api/v1/account with the tenant token",
            "website_deletion": "https://tracer-api.quickprompt.solutions/delete-account",
            "contact": "info@quickprompt.solutions",
        }), 200

    @app.route("/api/v1/commercial", methods=["GET"])
    def commercial():
        return jsonify({
            "basic_tracing": "free_without_registration",
            "professional_investigations": "paid_web_license",
            "professional_checkout": "https://quickprompt.solutions/tracer",
            "enterprise_api": "existing_qps_governed_api_and_quotes",
            "mobile_billing": (
                "The mobile app accepts a license key purchased on the website. "
                "It does not embed Stripe checkout. Apple In-App Purchase and "
                "Google Play Billing stay off until store products exist."
            ),
            "qps_web_plans": "https://quickprompt.solutions/tracer",
            "iap_enabled": False,
            "note": "Website checkout issues a professional license. Store billing stays off.",
        }), 200

    return app


if __name__ == "__main__":
    create_app().run(
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "").lower() == "true")
