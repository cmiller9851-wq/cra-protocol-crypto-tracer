import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

from app import create_app
import store


class FakeCore:
    def verify_connectivity(self):
        return True

    def trace_and_format_graph(self, addr):
        return {"nodes": [], "edges": [], "summary": {}}

    def analyze_mixer_flow(self, a, m):
        return {"status": "No Correlation Found", "correlations": []}


def client():
    store.init_db()
    return create_app(FakeCore()).test_client()


def _auth(c):
    key = store.issue_license()
    r = c.post("/api/v1/session", json={"label": "tester", "license_key": key})
    assert r.status_code == 201
    body = r.get_json()
    return {"Authorization": f"Bearer {body['token']}"}, body["tenant_id"]


def test_professional_session_requires_license():
    c = client()
    denied = c.post("/api/v1/session", json={"label": "tester"})
    assert denied.status_code == 402
    assert c.post("/api/v1/reports", json={"query": "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa"}).status_code == 401


def test_basic_trace_needs_no_account():
    c = client()
    r = c.get("/api/v1/networks")
    assert r.status_code == 200
    r = c.get("/api/v1/watchlist")
    assert r.status_code == 401


def test_tenant_isolation_and_deletion():
    c = client()
    h1, t1 = _auth(c)
    h2, t2 = _auth(c)
    assert t1 != t2
    r = c.post("/api/v1/watchlist", json={"address": "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa"}, headers=h1)
    assert r.status_code == 201
    item_id = r.get_json()["id"]
    assert c.get("/api/v1/watchlist", headers=h2).get_json()["items"] == []
    stolen = c.delete(f"/api/v1/watchlist/{item_id}", headers=h2)
    assert stolen.status_code == 404
    saved = c.post("/api/v1/investigations", json={
        "title": "Genesis watch",
        "payload": {"query": "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa"},
    }, headers=h1)
    assert saved.status_code == 201
    inv_id = saved.get_json()["id"]
    assert c.get(f"/api/v1/investigations/{inv_id}", headers=h2).status_code == 404
    deleted = c.delete("/api/v1/account", headers=h1)
    assert deleted.status_code == 200
    assert c.get("/api/v1/watchlist", headers=h1).status_code == 401
