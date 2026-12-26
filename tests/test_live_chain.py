"""Live public-chain checks against independent sources. Skip if offline."""
import json
import sys
import pathlib
import urllib.request

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

from chain_client import btc_address, btc_transaction, eth_address, eth_transaction, ChainClientError
from graph_engine import build_trace, mixer_analysis
from app import create_app

BTC_ADDR = "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa"
BTC_TX = "0e3e2357e806b6cdb1f70b54c3a3a17b6714ee1f0e68bebb44a74b1efd512098"
ETH_ADDR = "0xd8da6bf26964af9d7eed9e03e53415d37aa96045"
UA = {"User-Agent": "QPS-CRA-Tracer-Test/1.0", "Accept": "application/json"}


def _get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.load(resp)


def _rpc(url, method, params):
    req = urllib.request.Request(
        url,
        data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
        headers={**UA, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.load(resp)["result"]


@pytest.fixture(scope="module")
def online():
    try:
        _get("https://blockstream.info/api/blocks/tip/height")
        _rpc("https://ethereum.publicnode.com", "eth_blockNumber", [])
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"public chain providers unavailable: {exc}")


def test_btc_balance_matches_independent_source(online):
    payload = btc_address(BTC_ADDR)
    independent = _get(f"https://mempool.space/api/address/{BTC_ADDR}")
    stats = independent["chain_stats"]
    expected = int(stats["funded_txo_sum"]) - int(stats["spent_txo_sum"])
    assert payload["balance"]["satoshis"] == expected
    assert payload["demo_data"] is False
    assert payload["ownership_inferred"] is False
    assert payload["balance"]["satoshis"] > 0


def test_btc_genesis_tx_matches_independent_source(online):
    payload = btc_transaction(BTC_TX)
    independent = _get(f"https://mempool.space/api/tx/{BTC_TX}")
    assert payload["transaction"]["txid"] == independent["txid"]
    assert payload["transaction"]["confirmed"] is True
    assert payload["transaction"]["block_height"] == 1


def test_eth_balance_matches_independent_rpc(online):
    payload = eth_address(ETH_ADDR)
    other = int(_rpc("https://cloudflare-eth.com", "eth_getBalance", [ETH_ADDR, "latest"]), 16)
    assert int(payload["balance"]["wei"]) == other
    explorer = _get(f"https://api.ethplorer.io/getAddressInfo/{ETH_ADDR}?apiKey=freekey")
    assert str(payload["balance"]["wei"]) == str(explorer["ETH"]["rawBalance"])
    assert payload["ownership_inferred"] is False


def test_eth_recent_tx_matches_history_and_rpc(online):
    history = _get(
        "https://api.routescan.io/v2/network/mainnet/evm/1/etherscan/api"
        f"?module=account&action=txlist&address={ETH_ADDR}&page=1&offset=1&sort=desc"
    )
    txid = history["result"][0]["hash"]
    payload = eth_transaction(txid)
    rpc_tx = _rpc("https://ethereum.publicnode.com", "eth_getTransactionByHash", [txid])
    assert payload["transaction"]["txid"] == rpc_tx["hash"]
    assert payload["transaction"]["from"] == rpc_tx["from"].lower()
    assert payload["transaction"]["confirmed"] is True


def test_trace_never_returns_demo_or_ownership(online):
    graph = build_trace(BTC_ADDR, max_hops=1)
    assert graph["demo_data"] is False
    assert graph["ownership_inferred"] is False
    assert graph["visualization_data"]["nodes"]
    mixer = mixer_analysis(BTC_ADDR, "Tornado Cash")
    assert mixer["status"] == "NOT_INDEPENDENTLY_VERIFIED"
    assert mixer["correlations"] == []


def test_live_api_search(online):
    app = create_app()
    c = app.test_client()
    r = c.get(f"/api/v1/search?q={BTC_ADDR}")
    assert r.status_code == 200
    body = r.get_json()
    assert body["chain"] == "bitcoin"
    assert body["demo_data"] is False
    r = c.get(f"/api/v1/trace_graph?start_address={BTC_ADDR}")
    assert r.status_code == 200
    body = r.get_json()
    assert body["visualization_data"]["nodes"]
    assert body["summary"]["risk_level"] == "UNSCORED"
