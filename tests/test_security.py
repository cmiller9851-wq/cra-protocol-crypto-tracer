import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

from chain_ids import QueryRejected, classify_query, sanitize_query
from app import create_app
from security import _BUCKETS
import os


class FakeCore:
    def verify_connectivity(self):
        return True

    def trace_and_format_graph(self, addr):
        return {"nodes": [{"id": addr}], "edges": [],
                "summary": {"conclusion": "ok", "risk_level": "LOW",
                            "total_value_usd": 0}}

    def analyze_mixer_flow(self, a, m):
        return {"status": "No Correlation Found", "correlations": []}


def client():
    return create_app(FakeCore()).test_client()


def test_rejects_seed_phrase():
    try:
        sanitize_query("abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon about")
        assert False, "seed phrase should be rejected"
    except QueryRejected:
        pass


def test_rejects_wif_private_key():
    try:
        sanitize_query("5HueCGU8rMjxEXxiPuD5BDku4MkFqeZyd4dZ1jvhTVqvbTLvyTJ")
        assert False, "WIF key should be rejected"
    except QueryRejected:
        pass


def test_classifies_public_identifiers():
    kind, chain, value = classify_query("1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa")
    assert (kind, chain) == ("address", "bitcoin")
    kind, chain, value = classify_query("0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045")
    assert chain == "ethereum" and value.startswith("0x")
    kind, chain, value = classify_query("0e3e2357e806b6cdb1f70b54c3a3a17b6714ee1f0e68bebb44a74b1efd512098")
    assert (kind, chain) == ("transaction", "bitcoin")


def test_search_rejects_malicious_input():
    c = client()
    r = c.get("/api/v1/search?q=" + "A" * 200)
    assert r.status_code == 400
    r = c.get("/api/v1/search?q=javascript:alert(1)")
    assert r.status_code == 400


def test_token_hash_fails_closed_without_pepper(monkeypatch):
    monkeypatch.delenv("TOKEN_PEPPER", raising=False)
    from security import hash_token
    try:
        hash_token("qa-token")
    except RuntimeError as exc:
        assert "TOKEN_PEPPER" in str(exc)
    else:
        raise AssertionError("missing TOKEN_PEPPER must fail closed")


def test_security_headers_present():
    r = client().get("/healthz")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"


def test_rate_limit(monkeypatch):
    _BUCKETS.clear()
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "3")
    c = client()
    codes = [c.get("/api/v1/networks").status_code for _ in range(5)]
    assert 429 in codes
    _BUCKETS.clear()
