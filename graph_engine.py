"""Observed fund-flow graphs and conservative heuristics.

Peel-chain and mixer results are labeled inferred unless every hop is an
observed public transfer. Ownership is never inferred from an address alone.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Set, Tuple

from chain_client import ChainClientError, lookup
from chain_ids import classify_query


def _node(address: str, chain: str, role: str = "counterparty") -> Dict[str, Any]:
    return {
        "id": address,
        "label": address,
        "chain": chain,
        "group": "Address",
        "role": role,
        "ownership_inferred": False,
        "entity": None,
        "risk_score": None,
    }


def _edge(txid: str, src: str, dst: str, amount: str, asset: str, observed: bool = True) -> Dict[str, Any]:
    return {
        "id": f"{txid}:{src}:{dst}:{amount}",
        "tx_hash": txid,
        "from": src,
        "to": dst,
        "amount": amount,
        "asset": asset,
        "relationship": "observed" if observed else "inferred",
        "confidence": "high" if observed else "low",
        "ownership_inferred": False,
    }


def detect_btc_peel(transactions: List[Dict[str, Any]], start: str) -> List[Dict[str, Any]]:
    """Flag candidate peel hops from observed BTC outputs.

    A candidate hop has one dominant output (>= 80% of output value) returning
    toward a change-like continuation and at least one smaller output.
    This is an inferred pattern over observed transfers.
    """
    findings = []
    for tx in transactions:
        outputs = [o for o in (tx.get("outputs") or []) if o.get("address")]
        if len(outputs) < 2:
            continue
        total = sum(int(o.get("satoshis") or 0) for o in outputs)
        if total <= 0:
            continue
        dominant = max(outputs, key=lambda o: int(o.get("satoshis") or 0))
        share = int(dominant.get("satoshis") or 0) / total
        inputs = {i.get("address") for i in (tx.get("inputs") or [])}
        if start not in inputs and start not in {o.get("address") for o in outputs}:
            continue
        if share >= 0.8:
            findings.append({
                "tx_hash": tx.get("txid"),
                "pattern": "possible_peel_chain_hop",
                "relationship": "inferred",
                "confidence": "low",
                "dominant_output": dominant.get("address"),
                "dominant_share": round(share, 4),
                "smaller_outputs": [
                    o.get("address") for o in outputs if o is not dominant
                ],
                "source": tx.get("source"),
                "timestamp": tx.get("timestamp"),
                "confirmation_status": "confirmed" if tx.get("confirmed") else "unconfirmed",
                "ownership_inferred": False,
                "note": "Heuristic over observed outputs; not proof of peeling or ownership.",
            })
    return findings


def detect_eth_peel(transactions: List[Dict[str, Any]], start: str) -> List[Dict[str, Any]]:
    """ETH account model has no native change output; peel flags stay conservative."""
    findings = []
    outgoing = [
        tx for tx in transactions
        if (tx.get("from") or "").lower() == start.lower() and int(tx.get("value_wei") or 0) > 0
    ]
    if len(outgoing) >= 3:
        findings.append({
            "pattern": "repeated_outgoing_transfers",
            "relationship": "inferred",
            "confidence": "low",
            "count": len(outgoing),
            "ownership_inferred": False,
            "note": "Repeated observed outgoing transfers; not a confirmed peel chain.",
        })
    return findings


def mixer_analysis(start: str, mixer_name: str) -> Dict[str, Any]:
    return {
        "status": "NOT_INDEPENDENTLY_VERIFIED",
        "mixer": mixer_name,
        "source_address": start,
        "correlations": [],
        "relationship": "inferred",
        "confidence": "none",
        "ownership_inferred": False,
        "notes": [
            "No independently verified mixer address labels are loaded.",
            "Mixer correlation is withheld until labels can be checked against a public source.",
            "Demo mixer fixtures are never returned as live evidence.",
        ],
        "demo_data": False,
    }


def build_trace(start_address: str, max_hops: int = 2) -> Dict[str, Any]:
    kind, chain, normalized = classify_query(start_address)
    if kind == "transaction":
        tx_payload = lookup("transaction", chain, normalized)
        tx = tx_payload["transaction"]
        nodes: Dict[str, Dict[str, Any]] = {}
        edges: List[Dict[str, Any]] = []
        if chain == "bitcoin":
            for inp in tx.get("inputs") or []:
                if inp.get("address"):
                    nodes[inp["address"]] = _node(inp["address"], chain, "input")
            for out in tx.get("outputs") or []:
                if out.get("address"):
                    nodes[out["address"]] = _node(out["address"], chain, "output")
            for transfer in tx.get("transfers") or []:
                edges.append(_edge(
                    tx["txid"], transfer["from"], transfer["to"],
                    str(transfer.get("satoshis")), "BTC",
                ))
        else:
            if tx.get("from"):
                nodes[tx["from"]] = _node(tx["from"], chain, "sender")
            if tx.get("to"):
                nodes[tx["to"]] = _node(tx["to"], chain, "recipient")
            if tx.get("from") and tx.get("to"):
                edges.append(_edge(tx["txid"], tx["from"], tx["to"], tx.get("value_wei") or "0", "ETH"))
        return {
            "trace_id": f"TRACE-{normalized[:12]}",
            "status": "COMPLETED",
            "start_address": normalized,
            "chain": chain,
            "query_type": "transaction",
            "visualization_data": {"nodes": list(nodes.values()), "edges": edges},
            "summary": {
                "conclusion": "Observed transaction graph from public chain data.",
                "risk_level": "UNSCORED",
                "total_value_usd": None,
                "relationship": "observed",
                "confidence": tx_payload.get("confidence"),
            },
            "heuristics": {"peel_chain": [], "mixer": mixer_analysis(normalized, "unspecified")},
            "sources": tx_payload.get("sources"),
            "notes": tx_payload.get("notes"),
            "demo_data": False,
            "ownership_inferred": False,
            "observed_transaction": tx,
        }

    payload = lookup("address", chain, normalized)
    nodes = {normalized: _node(normalized, chain, "start")}
    edges = []
    seen_tx: Set[str] = set()
    hop_addresses = {normalized}

    def ingest_btc(addr_payload: Dict[str, Any]) -> None:
        for tx in addr_payload.get("transactions") or []:
            txid = tx.get("txid")
            if not txid or txid in seen_tx:
                continue
            seen_tx.add(txid)
            for transfer in tx.get("transfers") or []:
                src, dst = transfer.get("from"), transfer.get("to")
                if not src or not dst:
                    continue
                nodes.setdefault(src, _node(src, chain))
                nodes.setdefault(dst, _node(dst, chain))
                edges.append(_edge(txid, src, dst, str(transfer.get("satoshis")), "BTC"))
                hop_addresses.add(src)
                hop_addresses.add(dst)

    def ingest_eth(addr_payload: Dict[str, Any]) -> None:
        for tx in addr_payload.get("transactions") or []:
            txid = tx.get("txid")
            src, dst = tx.get("from"), tx.get("to")
            if not txid or txid in seen_tx or not src or not dst:
                continue
            seen_tx.add(txid)
            nodes.setdefault(src, _node(src, chain))
            nodes.setdefault(dst, _node(dst, chain))
            edges.append(_edge(txid, src, dst, tx.get("value_wei") or "0", "ETH"))
            hop_addresses.add(src)
            hop_addresses.add(dst)

    if chain == "bitcoin":
        ingest_btc(payload)
        peel = detect_btc_peel(payload.get("transactions") or [], normalized)
    else:
        ingest_eth(payload)
        peel = detect_eth_peel(payload.get("transactions") or [], normalized)

    # One extra hop on a small set of counterparties, still observed-only.
    if max_hops > 1:
        counterparties = [a for a in hop_addresses if a != normalized][:3]
        for addr in counterparties:
            try:
                nxt = lookup("address", chain, addr)
            except (ChainClientError, Exception):
                continue
            if chain == "bitcoin":
                ingest_btc(nxt)
            else:
                ingest_eth(nxt)

    return {
        "trace_id": f"TRACE-{normalized[:12]}",
        "status": "COMPLETED",
        "start_address": normalized,
        "chain": chain,
        "query_type": "address",
        "visualization_data": {
            "nodes": list(nodes.values())[:80],
            "edges": edges[:120],
        },
        "summary": {
            "conclusion": "Observed public-chain fund-flow graph. Heuristic flags are inferred.",
            "risk_level": "UNSCORED",
            "total_value_usd": None,
            "relationship": "observed",
            "confidence": payload.get("confidence"),
            "node_count": min(len(nodes), 80),
            "edge_count": min(len(edges), 120),
        },
        "address": payload,
        "heuristics": {
            "peel_chain": peel,
            "mixer": mixer_analysis(normalized, "unspecified"),
        },
        "sources": payload.get("sources"),
        "notes": payload.get("notes"),
        "demo_data": False,
        "ownership_inferred": False,
        "balance": payload.get("balance"),
    }


class LiveTraceCore:
    """Drop-in core used when Neo4j is not configured. Live public chain only."""

    def __init__(self) -> None:
        self.driver = None
        self.mode = "live_public_chain"

    def verify_connectivity(self) -> bool:
        from chain_client import provider_health
        health = provider_health()
        if not health["ok"]:
            raise ConnectionError("One or more public chain providers unavailable")
        return True

    def close(self) -> None:
        return None

    def trace_and_format_graph(self, start_address: str, max_hops: int = 2) -> Dict[str, Any]:
        graph = build_trace(start_address, max_hops=max_hops)
        return {
            "nodes": graph["visualization_data"]["nodes"],
            "edges": graph["visualization_data"]["edges"],
            "summary": graph["summary"],
            "full": graph,
        }

    def analyze_mixer_flow(self, start_address: str, mixer_name: str) -> Dict[str, Any]:
        return mixer_analysis(start_address, mixer_name)

    def get_address_intelligence(self, address_hash: str) -> Dict[str, Any]:
        kind, chain, normalized = classify_query(address_hash)
        if kind != "address":
            raise ValueError("Expected address")
        payload = lookup("address", chain, normalized)
        payload["attributed_entity"] = None
        payload["risk_score"] = None
        payload["is_high_risk"] = False
        payload["intelligence_note"] = (
            "No independently verified entity attribution is attached. "
            "An address is not proof of ownership."
        )
        return payload
