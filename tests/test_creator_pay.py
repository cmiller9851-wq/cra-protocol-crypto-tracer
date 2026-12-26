import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

from app import create_app
import creator_pay
import store


class FakeCore:
    mode = "live_public_chain"

    def verify_connectivity(self):
        return True

    def get_address_intelligence(self, addr):
        return {
            "address": {"hash": addr},
            "balance": {"confirmed": "0"},
            "demo_data": False,
            "ownership_inferred": False,
        }

    def trace_and_format_graph(self, addr):
        return {"nodes": [{"id": addr}], "edges": [], "summary": {}}

    def analyze_mixer_flow(self, a, m):
        return {"status": "No Correlation Found", "correlations": []}


def client():
    store.init_db()
    return create_app(FakeCore()).test_client()


def test_workspace_is_public_and_free_trace_needs_no_consent():
    c = client()
    page = c.get("/")
    assert page.status_code == 200
    text = page.get_data(as_text=True)
    assert "Create. Share. Earn." in text
    assert "Cory Michael Miller" in text
    assert "does not hold funds or keys" in text
    assert "No subscription is sold" in text
    assert "Creator Pay is not open yet" in text
    assert "buy.stripe.com" not in text
    assert "$49" not in text
    traced = c.get("/?q=1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa")
    assert traced.status_code == 200
    traced_text = traced.get_data(as_text=True)
    assert "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa" in traced_text
    assert "Created" in traced_text
    assert "Share" in traced_text
    assert "OWNERSHIP NOT INFERRED" in traced_text


def test_legal_package_is_not_ready():
    body = client().get("/api/v1/creator-pay/offers").get_json()
    assert body["subscriptions"] is False
    assert body["offers"] == []
    assert body["checkout"] == "disabled"
    assert body["legal"]["creator_pay_legal_ready"] is False
    assert body["legal"]["documents_located"] == 0
    assert body["legal"]["documents_expected"] == 18
    assert body["legal"]["primary_sources_located"] == 0
    assert body["legal"]["regulatory_approval_claimed"] is False
    assert body["legal"]["holds_funds"] is False
    assert body["legal"]["holds_keys"] is False


def test_paid_authorization_stays_closed():
    c = client()
    denied = c.post(
        "/api/v1/creator-pay/quotes",
        json={"offer_id": "cra_crypto_tracer_professional"},
        headers={"CF-IPCountry": "US"},
    )
    assert denied.status_code == 403
    body = denied.get_json()
    assert body["creator_pay_legal_ready"] is False
    assert body["checkout"] == "disabled"
    assert "checkout_url" not in body


def test_uncleared_markets_are_blocked():
    assert creator_pay.market_allowed("US") is True
    assert creator_pay.market_allowed("DE") is True
    assert creator_pay.market_allowed("GB") is True
    assert creator_pay.market_allowed("SG") is True
    assert creator_pay.market_allowed("CN") is False
    assert creator_pay.market_allowed("") is False
    c = client()
    blocked = c.post(
        "/api/v1/creator-pay/quotes",
        json={"offer_id": "cra_crypto_tracer_professional"},
        headers={"CF-IPCountry": "CN"},
    )
    assert blocked.status_code == 451
    privacy = c.get("/privacy").get_data(as_text=True)
    assert "does not collect card data" in privacy
    assert "Review $49.00" not in privacy


def test_agreed_royalties_conserve_the_gross_amount():
    receipt = creator_pay.allocate_minor_units(
        10000,
        tax=800,
        processing=300,
        qps_fee=200,
        weights={"origin": 7000, "remix": 3000},
    )
    assert receipt["creator_remainder"] == 8700
    assert receipt["allocations"] == {"origin": 6090, "remix": 2610}
    assert sum(receipt["allocations"].values()) + 800 + 300 + 200 == 10000
    assert receipt["receipt"] is None
    assert creator_pay.release_allowed({
        "consent": True, "rights": True, "lineage": True,
        "acceptance": True, "destination": True, "policy": True,
    }) is True
    assert creator_pay.release_allowed({"consent": True}) is False
    try:
        creator_pay.allocate_minor_units(100, 80, 30, 0, {"origin": 10000})
        raised = False
    except ValueError:
        raised = True
    assert raised is True
