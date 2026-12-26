"""Compatibility map + contract checker tests (backend unification steps 2-3).

Offline: the checker is exercised with a fake opener, never the network.
"""
import io
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import contract_check  # noqa: E402

MAP = json.loads((ROOT / "docs" / "compatibility-map.json").read_text())


def test_invariants_hold():
    inv = MAP["invariants"]
    assert inv["apple_app_rebuilt"] is False
    assert inv["grok_replaced"] is False
    assert inv["data_moved"] is False
    assert inv["client_rebound"] is False
    assert inv["old_hosts_unchanged"] is True
    assert inv["creator_pay_routing_opened"] is False


def test_clients_cover_every_surface():
    ids = {c["id"] for c in MAP["clients"]}
    assert ids == {
        "capacitor_apple_app", "site", "atlas", "grok_byok_lane", "gateway",
        "supreme", "stripe_webhook", "tracer_api", "tracer_expo_app",
    }
    by_id = {c["id"]: c for c in MAP["clients"]}
    assert by_id["capacitor_apple_app"]["bundle_id"] == "solutions.quickprompt.app"
    assert by_id["tracer_expo_app"]["bundle_id"] == "solutions.quickprompt.cratracer"
    assert by_id["grok_byok_lane"]["model_hint"] == "grok-4"


def test_adapter_is_read_only_allowlist():
    adapter = MAP["adapter"]
    assert adapter["mode"] == "read_only_allowlist_forward"
    assert adapter["auth_forwarding"] is False
    assert adapter["cookie_forwarding"] is False
    assert all(r["adapter"].startswith("GET ") for r in adapter["routes"])
    assert {r["adapter"] for r in adapter["routes"]} == {
        "GET /api/tracer/status", "GET /api/tracer/networks",
        "GET /api/tracer/privacy", "GET /api/tracer/commercial",
        "GET /api/tracer/healthz",
    }


def test_contract_checks_are_get_only_with_expected_status():
    assert MAP["contract_checks"]
    for check in MAP["contract_checks"]:
        assert check["method"] == "GET"
        assert check["url"].startswith("https://")
        assert check["expected_status"]


class FakeResponse(io.BytesIO):
    def __init__(self, status, body):
        super().__init__(body)
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


def test_checker_pass_and_mismatch():
    check = {"id": "x", "method": "GET", "url": "https://example.invalid/",
             "expected_status": [200], "expect_json": {"ok": True}}
    good = contract_check.check_one(
        check, opener=lambda req, timeout: FakeResponse(200, b'{"ok": true}'))
    assert good["ok"] is True and good["status"] == 200
    bad = contract_check.check_one(
        check, opener=lambda req, timeout: FakeResponse(200, b'{"ok": false}'))
    assert bad["ok"] is False
    wrong_status = contract_check.check_one(
        check, opener=lambda req, timeout: FakeResponse(503, b'{"ok": true}'))
    assert wrong_status["ok"] is False


def test_checker_refuses_non_get():
    result = contract_check.check_one(
        {"id": "y", "method": "POST", "url": "https://example.invalid/",
         "expected_status": [200]})
    assert result["ok"] is False
