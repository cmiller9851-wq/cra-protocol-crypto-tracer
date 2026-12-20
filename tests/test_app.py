import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from app import create_app

class FakeCore:
    def verify_connectivity(self): return True
    def trace_and_format_graph(self, addr):
        return {"nodes": [{"id": addr}], "edges": [],
                "summary": {"conclusion": "ok", "risk_level": "LOW",
                            "total_value_usd": 0}}
    def analyze_mixer_flow(self, a, m):
        return {"status": "No Correlation Found", "correlations": []}

def client(core=None):
    return create_app(core or FakeCore()).test_client()

def test_healthz_ok():
    r = client().get("/healthz")
    assert r.status_code == 200 and r.get_json()["status"] == "ok"

def test_healthz_503_when_db_down():
    class Down(FakeCore):
        def verify_connectivity(self): raise ConnectionError("down")
    assert client(Down()).get("/healthz").status_code == 503

def test_trace_graph_and_400():
    c = client()
    assert c.get("/api/v1/trace_graph").status_code == 400
    r = c.get("/api/v1/trace_graph?start_address=0xABC")
    assert r.status_code == 200
    body = r.get_json()
    assert body["visualization_data"]["nodes"] == [{"id": "0xABC"}]
    assert body["summary"]["risk_level"] == "LOW"
    assert c.get("/api/v1/analyze_mixer").status_code == 400
