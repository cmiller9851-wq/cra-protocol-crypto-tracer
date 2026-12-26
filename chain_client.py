"""Live public-chain readers. Never invents balances or confirmations."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

USER_AGENT = "QPS-CRA-Crypto-Tracer/1.0 (public-chain analysis; no custody)"
TIMEOUT = float(os.getenv("CHAIN_HTTP_TIMEOUT", "20"))

BTC_PRIMARY = os.getenv("BTC_API_PRIMARY", "https://blockstream.info/api")
BTC_CORROBORATE = os.getenv("BTC_API_CORROBORATE", "https://mempool.space/api")
ETH_RPC_PRIMARY = os.getenv("ETH_RPC_PRIMARY", "https://ethereum.publicnode.com")
ETH_RPC_CORROBORATE = os.getenv("ETH_RPC_CORROBORATE", "https://cloudflare-eth.com")
ETH_HISTORY = os.getenv(
    "ETH_HISTORY_API",
    "https://api.routescan.io/v2/network/mainnet/evm/1/etherscan/api",
)
ETH_BALANCE_CORROBORATE = os.getenv(
    "ETH_EXPLORER_CORROBORATE",
    "https://api.ethplorer.io",
)


class ChainClientError(RuntimeError):
    pass


def _http_json(url: str, payload: Optional[dict] = None) -> Any:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            raw = resp.read()
            if not raw:
                raise ChainClientError(f"Empty response from {url}")
            return json.loads(raw.decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise ChainClientError(f"HTTP {exc.code} from provider") from exc
    except urllib.error.URLError as exc:
        raise ChainClientError("Provider unreachable") from exc
    except json.JSONDecodeError as exc:
        raise ChainClientError("Provider returned non-JSON") from exc


def _rpc(url: str, method: str, params: list) -> Any:
    body = _http_json(url, {"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
    if "error" in body:
        raise ChainClientError("RPC error")
    return body.get("result")


def _iso(ts: Optional[int]) -> Optional[str]:
    if not ts:
        return None
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(int(ts)))


def _finding(**kwargs: Any) -> Dict[str, Any]:
    base = {
        "relationship": "observed",
        "confidence": "high",
        "ownership_inferred": False,
    }
    base.update(kwargs)
    return base


def btc_address(address: str) -> Dict[str, Any]:
    primary = _http_json(f"{BTC_PRIMARY}/address/{address}")
    corroboration = None
    corroboration_error = None
    try:
        corroboration = _http_json(f"{BTC_CORROBORATE}/address/{address}")
    except ChainClientError as exc:
        corroboration_error = str(exc)

    stats = primary.get("chain_stats") or {}
    funded = int(stats.get("funded_txo_sum") or 0)
    spent = int(stats.get("spent_txo_sum") or 0)
    balance = funded - spent
    sources = [{"name": "blockstream.info", "url": f"{BTC_PRIMARY}/address/{address}"}]
    confidence = "high"
    notes = []
    if corroboration:
        cstats = corroboration.get("chain_stats") or {}
        sources.append({"name": "mempool.space", "url": f"{BTC_CORROBORATE}/address/{address}"})
        if (
            int(cstats.get("funded_txo_sum") or 0) != funded
            or int(cstats.get("spent_txo_sum") or 0) != spent
        ):
            confidence = "medium"
            notes.append("Independent BTC sources disagree on chain stats")
        else:
            notes.append("Independent BTC sources agree on chain stats")
    elif corroboration_error:
        confidence = "medium"
        notes.append("Corroborating BTC source unavailable")

    txs = []
    try:
        raw_txs = _http_json(f"{BTC_PRIMARY}/address/{address}/txs")
        for tx in raw_txs[:25]:
            txs.append(_normalize_btc_tx(tx, address))
    except ChainClientError:
        notes.append("Transaction history unavailable from primary BTC source")
        confidence = "medium"

    return {
        "query_type": "address",
        "chain": "bitcoin",
        "address": address,
        "balance": {
            "asset": "BTC",
            "satoshis": balance,
            "btc": f"{balance / 1e8:.8f}",
            "funded_satoshis": funded,
            "spent_satoshis": spent,
            "tx_count": int(stats.get("tx_count") or 0),
        },
        "transactions": txs,
        "sources": sources,
        "confidence": confidence,
        "notes": notes,
        "observed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "demo_data": False,
        "ownership_inferred": False,
        "finding": _finding(
            source="blockstream.info",
            chain="bitcoin",
            confirmation_status="confirmed_chain_stats",
            confidence=confidence,
        ),
    }


def _normalize_btc_tx(tx: Dict[str, Any], focus: Optional[str] = None) -> Dict[str, Any]:
    status = tx.get("status") or {}
    vin_addrs = []
    vout = []
    value_in = 0
    value_out = 0
    for vin in tx.get("vin") or []:
        prev = vin.get("prevout") or {}
        addr = prev.get("scriptpubkey_address")
        val = int(prev.get("value") or 0)
        value_in += val
        if addr:
            vin_addrs.append({"address": addr, "satoshis": val})
    for out in tx.get("vout") or []:
        addr = out.get("scriptpubkey_address")
        val = int(out.get("value") or 0)
        value_out += val
        vout.append({"address": addr, "satoshis": val})
    transfers = []
    for src in vin_addrs:
        for dst in vout:
            if not dst.get("address"):
                continue
            transfers.append({
                "from": src["address"],
                "to": dst["address"],
                "satoshis": dst["satoshis"],
                "asset": "BTC",
                "relationship": "observed",
            })
    return {
        "txid": tx.get("txid"),
        "chain": "bitcoin",
        "confirmed": bool(status.get("confirmed")),
        "block_height": status.get("block_height"),
        "block_hash": status.get("block_hash"),
        "timestamp": _iso(status.get("block_time")),
        "fee_satoshis": tx.get("fee"),
        "inputs": vin_addrs,
        "outputs": vout,
        "transfers": transfers,
        "focus_address": focus,
        "source": "blockstream.info",
        "relationship": "observed",
        "confidence": "high" if status.get("confirmed") else "medium",
        "ownership_inferred": False,
    }


def btc_transaction(txid: str) -> Dict[str, Any]:
    tx = _http_json(f"{BTC_PRIMARY}/tx/{txid}")
    corroboration = None
    notes = []
    confidence = "high"
    try:
        corroboration = _http_json(f"{BTC_CORROBORATE}/tx/{txid}")
    except ChainClientError:
        notes.append("Corroborating BTC source unavailable")
        confidence = "medium"
    if corroboration and corroboration.get("txid") != tx.get("txid"):
        confidence = "medium"
        notes.append("Independent BTC sources disagree on txid")
    elif corroboration:
        notes.append("Independent BTC sources agree on txid")
    normalized = _normalize_btc_tx(tx)
    return {
        "query_type": "transaction",
        "chain": "bitcoin",
        "transaction": normalized,
        "sources": [
            {"name": "blockstream.info", "url": f"{BTC_PRIMARY}/tx/{txid}"},
            {"name": "mempool.space", "url": f"{BTC_CORROBORATE}/tx/{txid}"},
        ],
        "confidence": confidence if normalized.get("confirmed") else "medium",
        "notes": notes,
        "observed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "demo_data": False,
        "ownership_inferred": False,
        "finding": _finding(
            source="blockstream.info",
            chain="bitcoin",
            timestamp=normalized.get("timestamp"),
            confirmation_status="confirmed" if normalized.get("confirmed") else "unconfirmed",
            confidence=confidence,
        ),
    }


def _hex_to_int(value: Optional[str]) -> int:
    if not value:
        return 0
    return int(value, 16)


def format_eth(wei: int) -> str:
    sign = "-" if wei < 0 else ""
    wei = abs(int(wei))
    whole, frac = divmod(wei, 10**18)
    frac_s = f"{frac:018d}".rstrip("0")
    return f"{sign}{whole}.{frac_s}" if frac_s else f"{sign}{whole}"


def eth_address(address: str) -> Dict[str, Any]:
    checksum = address.lower()
    primary_hex = _rpc(ETH_RPC_PRIMARY, "eth_getBalance", [checksum, "latest"])
    notes = []
    confidence = "high"
    sources = [{"name": "ethereum.publicnode.com", "method": "eth_getBalance"}]
    corroborating = {}
    try:
        corroborating["cloudflare-eth.com"] = _rpc(
            ETH_RPC_CORROBORATE, "eth_getBalance", [checksum, "latest"]
        )
        sources.append({"name": "cloudflare-eth.com", "method": "eth_getBalance"})
    except ChainClientError:
        notes.append("Corroborating ETH RPC unavailable")
        confidence = "medium"
    explorer_raw = None
    try:
        explorer = _http_json(
            f"{ETH_BALANCE_CORROBORATE}/getAddressInfo/{checksum}?apiKey=freekey"
        )
        explorer_raw = str((explorer.get("ETH") or {}).get("rawBalance"))
        sources.append({"name": "ethplorer.io", "method": "getAddressInfo"})
    except ChainClientError:
        notes.append("ETH explorer corroboration unavailable")
        if confidence == "high":
            confidence = "medium"

    primary_wei = _hex_to_int(primary_hex)
    for name, hexval in corroborating.items():
        if _hex_to_int(hexval) != primary_wei:
            confidence = "medium"
            notes.append(f"Independent ETH RPC {name} disagrees on balance")
        else:
            notes.append(f"Independent ETH RPC {name} agrees on balance")
    if explorer_raw is not None:
        if explorer_raw != str(primary_wei):
            confidence = "medium"
            notes.append("Ethplorer balance disagrees with RPC")
        else:
            notes.append("Ethplorer balance agrees with RPC")

    nonce_hex = _rpc(ETH_RPC_PRIMARY, "eth_getTransactionCount", [checksum, "latest"])
    txs = []
    try:
        history = _http_json(
            f"{ETH_HISTORY}?module=account&action=txlist&address={checksum}"
            f"&page=1&offset=25&sort=desc"
        )
        sources.append({"name": "routescan.io", "method": "account.txlist"})
        if history.get("status") == "1":
            for item in history.get("result") or []:
                txs.append(_normalize_eth_history_item(item))
        else:
            notes.append("ETH history provider returned no transactions")
    except ChainClientError:
        notes.append("ETH transaction history unavailable")
        confidence = "medium"

    latest_block = _hex_to_int(_rpc(ETH_RPC_PRIMARY, "eth_blockNumber", []))
    return {
        "query_type": "address",
        "chain": "ethereum",
        "address": checksum,
        "balance": {
            "asset": "ETH",
            "wei": str(primary_wei),
            "eth": format_eth(primary_wei),
            "nonce": _hex_to_int(nonce_hex),
            "as_of_block": latest_block,
        },
        "transactions": txs,
        "sources": sources,
        "confidence": confidence,
        "notes": notes,
        "observed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "demo_data": False,
        "ownership_inferred": False,
        "finding": _finding(
            source="ethereum.publicnode.com",
            chain="ethereum",
            confirmation_status=f"latest_block_{latest_block}",
            confidence=confidence,
        ),
    }


def _normalize_eth_history_item(item: Dict[str, Any]) -> Dict[str, Any]:
    value = int(item.get("value") or 0)
    ts = int(item.get("timeStamp") or 0)
    confirmed = bool(item.get("blockNumber"))
    return {
        "txid": item.get("hash"),
        "chain": "ethereum",
        "from": (item.get("from") or "").lower(),
        "to": (item.get("to") or "").lower() or None,
        "value_wei": str(value),
        "confirmed": confirmed,
        "block_height": int(item.get("blockNumber") or 0) or None,
        "timestamp": _iso(ts),
        "success": item.get("txreceipt_status") != "0" and item.get("isError") != "1",
        "source": "routescan.io",
        "relationship": "observed",
        "confidence": "high" if confirmed else "medium",
        "ownership_inferred": False,
        "transfers": [{
            "from": (item.get("from") or "").lower(),
            "to": (item.get("to") or "").lower() or None,
            "wei": str(value),
            "asset": "ETH",
            "relationship": "observed",
        }],
    }


def eth_transaction(txid: str) -> Dict[str, Any]:
    tx = _rpc(ETH_RPC_PRIMARY, "eth_getTransactionByHash", [txid])
    if not tx:
        raise ChainClientError("Transaction not found")
    receipt = _rpc(ETH_RPC_PRIMARY, "eth_getTransactionReceipt", [txid])
    notes = []
    confidence = "high"
    sources = [{"name": "ethereum.publicnode.com", "method": "eth_getTransactionByHash"}]
    try:
        other = _rpc(ETH_RPC_CORROBORATE, "eth_getTransactionByHash", [txid])
        sources.append({"name": "cloudflare-eth.com", "method": "eth_getTransactionByHash"})
        if not other or other.get("hash") != tx.get("hash") or other.get("blockHash") != tx.get("blockHash"):
            confidence = "medium"
            notes.append("Independent ETH RPC disagrees on transaction")
        else:
            notes.append("Independent ETH RPC agrees on transaction")
    except ChainClientError:
        confidence = "medium"
        notes.append("Corroborating ETH RPC unavailable")

    block_number = _hex_to_int(tx.get("blockNumber"))
    timestamp = None
    if tx.get("blockNumber"):
        block = _rpc(ETH_RPC_PRIMARY, "eth_getBlockByNumber", [tx.get("blockNumber"), False])
        if block:
            timestamp = _iso(_hex_to_int(block.get("timestamp")))
    latest = _hex_to_int(_rpc(ETH_RPC_PRIMARY, "eth_blockNumber", []))
    confirmations = (latest - block_number + 1) if block_number else 0
    value = _hex_to_int(tx.get("value"))
    status = None if not receipt else receipt.get("status")
    normalized = {
        "txid": tx.get("hash"),
        "chain": "ethereum",
        "from": (tx.get("from") or "").lower(),
        "to": (tx.get("to") or "").lower() or None,
        "value_wei": str(value),
        "confirmed": bool(tx.get("blockNumber")),
        "confirmations": confirmations,
        "block_height": block_number or None,
        "block_hash": tx.get("blockHash"),
        "timestamp": timestamp,
        "success": status == "0x1" if status is not None else None,
        "source": "ethereum.publicnode.com",
        "relationship": "observed",
        "confidence": confidence,
        "ownership_inferred": False,
        "transfers": [{
            "from": (tx.get("from") or "").lower(),
            "to": (tx.get("to") or "").lower() or None,
            "wei": str(value),
            "asset": "ETH",
            "relationship": "observed",
        }],
    }
    return {
        "query_type": "transaction",
        "chain": "ethereum",
        "transaction": normalized,
        "sources": sources,
        "confidence": confidence,
        "notes": notes,
        "observed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "demo_data": False,
        "ownership_inferred": False,
        "finding": _finding(
            source="ethereum.publicnode.com",
            chain="ethereum",
            timestamp=timestamp,
            confirmation_status=(
                f"confirmed_{confirmations}_blocks" if confirmations else "unconfirmed"
            ),
            confidence=confidence,
        ),
    }


def lookup(kind: str, chain: str, identifier: str) -> Dict[str, Any]:
    if chain == "bitcoin" and kind == "address":
        return btc_address(identifier)
    if chain == "bitcoin" and kind == "transaction":
        return btc_transaction(identifier)
    if chain == "ethereum" and kind == "address":
        return eth_address(identifier)
    if chain == "ethereum" and kind == "transaction":
        return eth_transaction(identifier)
    raise ChainClientError("Unsupported chain or query type")


def provider_health() -> Dict[str, Any]:
    checks = {}
    probes: List[Tuple[str, str, Optional[dict]]] = [
        ("blockstream.info", f"{BTC_PRIMARY}/blocks/tip/height", None),
        ("mempool.space", f"{BTC_CORROBORATE}/blocks/tip/height", None),
        ("ethereum.publicnode.com", ETH_RPC_PRIMARY, {"jsonrpc": "2.0", "id": 1, "method": "eth_blockNumber", "params": []}),
        ("cloudflare-eth.com", ETH_RPC_CORROBORATE, {"jsonrpc": "2.0", "id": 1, "method": "eth_blockNumber", "params": []}),
    ]
    ok = True
    for name, url, payload in probes:
        try:
            _http_json(url, payload)
            checks[name] = "ok"
        except ChainClientError:
            checks[name] = "unavailable"
            ok = False
    return {"ok": ok, "providers": checks}
