"""Creator Pay controls for the tracer.

QPS supplies software and intellectual property only. It does not hold funds
or keys, open checkout, sell subscriptions, or claim regulatory approval.
A licensed processor or bank would pay creators directly and collect the QPS
fee separately. That path stays closed until the legal gates are evidenced.
"""
from __future__ import annotations

import html
import json
from typing import Any, Dict, List, Optional
from urllib.parse import quote

SELLER = "QuickPrompt Solutions LLC"
PRODUCT = "QPS CRA Crypto Tracer"
QUOTE_TTL_SECONDS = 30 * 60

OFFERS: Dict[str, Dict[str, Any]] = {}

CLEARED_MARKETS = frozenset({
    "US",
    "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR", "HU",
    "IE", "IT", "LV", "LT", "LU", "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE",
    "IS", "LI", "NO",
    "GB", "CA", "AU", "NZ", "SG", "JP", "BR", "IN",
})

LEGAL_GATES = {
    "entity": False,
    "fee_schedule": False,
    "counsel": False,
    "provider_contracts": False,
    "regional_clearances": False,
}

RIGHTS_SUMMARY = (
    "QuickPrompt supplies software and intellectual property only. "
    "It does not hold funds or keys. A licensed processor or bank pays creators directly "
    "and collects the QuickPrompt fee separately. No subscription is sold. "
    "No fee is deducted unless it is shown before authorization. "
    "No regulatory approval is claimed."
)


def legal_status() -> Dict[str, Any]:
    return {
        "creator_pay_legal_ready": False,
        "documents_located": 0,
        "documents_expected": 18,
        "primary_sources_located": 0,
        "primary_sources_expected": 137,
        "gates": dict(LEGAL_GATES),
        "regulatory_approval_claimed": False,
        "subscriptions": False,
        "holds_funds": False,
        "holds_keys": False,
    }


def market_allowed(country: Optional[str]) -> bool:
    code = (country or "").strip().upper()
    return code in CLEARED_MARKETS


def offer_catalog() -> Dict[str, Any]:
    return {
        "engine": "creator_pay",
        "seller": SELLER,
        "product": PRODUCT,
        "basic_tracing": {
            "offer_id": "cra_crypto_tracer_basic",
            "price": "$0.00",
            "amount_cents": 0,
            "consent_required": False,
            "note": "Public Bitcoin and Ethereum lookup. No account and no payment.",
        },
        "offers": [],
        "subscriptions": False,
        "rights_summary": RIGHTS_SUMMARY,
        "settlement_rail": "licensed_processor_or_bank_not_contracted",
        "checkout": "disabled",
        "revenue_recognition": "not_recognized_until_reconciled_settlement",
        "creator_pay_ready": False,
        "legal": legal_status(),
    }


def public_offer(offer: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "offer_id": offer["offer_id"],
        "name": offer["name"],
        "amount_cents": offer["amount_cents"],
        "currency": offer["currency"],
        "display_price": offer["display_price"],
        "billing": offer["billing"],
        "billing_disclosure": offer["billing_disclosure"],
        "platform_fee_cents": 0,
        "creator_royalty_cents": 0,
        "tax_added": False,
        "fee_disclosure": RIGHTS_SUMMARY,
        "attribution": RIGHTS_SUMMARY,
        "settlement_rail": "licensed_processor_or_bank_not_contracted",
        "checkout": "disabled",
        "subscriptions": False,
    }


def get_offer(offer_id: str) -> Optional[Dict[str, Any]]:
    return OFFERS.get(offer_id)


def quote_payload(quote: Dict[str, Any]) -> Dict[str, Any]:
    offer = OFFERS[quote["offer_id"]]
    return {
        "quote_id": quote["quote_id"],
        "status": quote["status"],
        "expires_at": quote["expires_at"],
        "offer": public_offer(offer),
        "consent_required": True,
        "checkout_url": None,
        "note": "Review the price, renewal terms, and fees. Authorization records consent and does not collect payment.",
    }


def authorization_payload(quote: Dict[str, Any]) -> Dict[str, Any]:
    offer = OFFERS[quote["offer_id"]]
    return {
        "authorization_id": quote["authorization_id"],
        "quote_id": quote["quote_id"],
        "status": "authorized_pending_settlement",
        "offer": public_offer(offer),
        "checkout_url": None,
        "checkout": "disabled",
        "payment_complete": False,
        "license_issued": False,
        "revenue_recognized": False,
        "note": (
            "Consent is recorded. This workspace does not open checkout, "
            "does not collect payment, and does not issue a license."
        ),
    }


def _e(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


PAGE_CSS = """
:root{--ink:#f4efe4;--muted:#b7c0d0;--gold:#e4b44a;--line:#2a3650;--panel:#10182a;--bg:#070b14}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:"Avenir Next","Segoe UI",sans-serif;line-height:1.5}
a{color:var(--gold);overflow-wrap:anywhere}
main{max-width:1080px;margin:0 auto;padding:28px 20px 64px}
.mast{display:flex;justify-content:space-between;gap:16px;align-items:flex-end;border-bottom:1px solid var(--line);padding-bottom:16px}
.mark{font-family:Palatino,"Palatino Linotype",Georgia,serif;letter-spacing:.18em;font-size:.78rem;color:var(--gold)}
.credit{color:var(--muted);font-size:.92rem;margin:4px 0 0}
nav a{margin-left:14px;text-decoration:none}
h1,h2,h3{font-family:Palatino,"Palatino Linotype",Georgia,serif;font-weight:500;line-height:1.15;overflow-wrap:anywhere}
h1{font-size:clamp(2.2rem,5vw,4rem);margin:28px 0 8px}
.lede{max-width:42rem;color:var(--muted);font-size:1.08rem}
.desk{display:grid;gap:16px;margin-top:28px}
@media(min-width:860px){.desk{grid-template-columns:1.15fr .85fr}}
.card{background:var(--panel);border:1px solid var(--line);padding:18px 18px 8px}
.kicker{color:var(--gold);letter-spacing:.14em;font-size:.72rem;text-transform:uppercase;margin:0}
.price{font-family:Palatino,Georgia,serif;font-size:2rem;margin:6px 0}
label{display:block;margin:12px 0 6px}
input{width:100%;font:inherit;padding:12px;background:#070b14;color:var(--ink);border:1px solid var(--line)}
button{font:inherit;background:var(--gold);color:#1a1204;border:0;padding:10px 16px;cursor:pointer;margin:12px 0}
.gates{list-style:none;padding:0;margin:12px 0}
.gates li{display:flex;justify-content:space-between;gap:12px;border-top:1px solid var(--line);padding:8px 0}
.closed{color:#ffb4a8;letter-spacing:.08em;font-size:.78rem}
.error{color:#ffb4a8}
.seal{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}
.seal span{border:1px solid var(--line);padding:4px 8px;font-size:.82rem;letter-spacing:.04em}
.facts{display:grid;gap:10px;margin:12px 0}
@media(min-width:700px){.facts{grid-template-columns:repeat(3,1fr)}}
.fact{background:#070b14;padding:12px}
.fact b{display:block;font-family:Palatino,Georgia,serif;font-size:1.35rem;font-weight:500}
.trail-wrap{overflow-x:auto;margin:8px 0 16px}
.trail{width:100%;min-width:720px;border-collapse:collapse;font-size:.92rem}
.trail th,.trail td{text-align:left;border-top:1px solid var(--line);padding:8px 6px;vertical-align:top}
.trail td{word-break:break-all}
.trail td.amount{white-space:nowrap;word-break:normal}
details{margin:8px 0 16px}
pre{white-space:pre-wrap;word-break:break-word;background:#070b14;padding:12px}
.note{color:var(--muted)}
"""

def _shell(title: str, body: str) -> str:
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_e(title)}</title>
<style>{PAGE_CSS}</style></head><body><main>
<header class="mast">
  <div>
    <div class="mark">QUICKPROMPT</div>
    <p class="credit">CRA Protocol crypto tracer. Built and directed by Cory Michael Miller.</p>
  </div>
  <nav><a href="/">Trace desk</a><a href="/privacy">Privacy</a><a href="/delete-account">Delete account</a></nav>
</header>
{body}
</main></body></html>"""


def release_allowed(predicates: Dict[str, bool]) -> bool:
    required = ("consent", "rights", "lineage", "acceptance", "destination", "policy")
    return all(predicates.get(name) is True for name in required)


def allocate_minor_units(
    gross: int,
    tax: int,
    processing: int,
    qps_fee: int,
    weights: Dict[str, int],
) -> Dict[str, Any]:
    """Split an agreed receipt in integer minor units.

    weights are basis points and must sum to 10_000. The same contributor
    key cannot appear twice. N is what remains after tax, processing, and
    the disclosed QuickPrompt fee. Rounding uses the largest remainder so
    the allocations, tax, processing, and fee add back to gross exactly.
    """
    amounts = (gross, tax, processing, qps_fee)
    if any(not isinstance(value, int) or value < 0 for value in amounts):
        raise ValueError("Amounts must be non-negative integers")
    if not weights or any(not isinstance(weight, int) or weight < 0 for weight in weights.values()):
        raise ValueError("Weights must be non-negative integers")
    if len(weights) != len(set(weights)):
        raise ValueError("A contributor can be counted once")
    if sum(weights.values()) != 10_000:
        raise ValueError("Agreed weights must total 100 percent")
    net = gross - tax - processing - qps_fee
    if net < 0:
        raise ValueError("Creator remainder cannot be negative")
    ranked = sorted(weights.items())
    floors = {name: net * weight // 10_000 for name, weight in ranked}
    remainder = net - sum(floors.values())
    fractions = sorted(
        ((-(net * weight % 10_000), name) for name, weight in ranked),
    )
    for _, name in fractions[:remainder]:
        floors[name] += 1
    if sum(floors.values()) + tax + processing + qps_fee != gross:
        raise ValueError("Allocation does not conserve the gross amount")
    return {
        "gross": gross,
        "tax": tax,
        "processing": processing,
        "qps_fee": qps_fee,
        "creator_remainder": net,
        "allocations": floors,
        "settlement": "not_issued",
        "receipt": None,
    }


def _rights_card() -> str:
    return f"""<section class="card">
  <p class="kicker">Earn</p>
  <h2>Creator Pay</h2>
  <p>This is the way a creation is bought, licensed, or rewarded. The price, your share, and the QuickPrompt fee appear before anyone pays.</p>
  <p>{_e(RIGHTS_SUMMARY)}</p>
  <p>Creator Pay is not open yet. No receipt has been issued.</p>
</section>"""


def render_workspace(

    *,
    query: str = "",
    result_html: str = "",
    error: str = "",
    quote: Optional[Dict[str, Any]] = None,
    authorization: Optional[Dict[str, Any]] = None,
) -> str:
    quote_html = ""
    if authorization or quote:
        quote_html = "<p class=\"error\" role=\"alert\">Creator Pay legal review is not complete. Paid authorization stays closed.</p>"

    error_html = f'<p class="error" role="alert">{_e(error)}</p>' if error else ""
    body = f"""
<p class="kicker">QuickPrompt</p>
<h1>Create. Share. Earn.</h1>
<p class="lede">Create a public trace. Share the link. Earn when someone buys or licenses it. The account, the feed, and this trace stay free. No subscription is sold.</p>
{error_html}
<div class="desk">
<section class="card">
  <p class="kicker">Create</p>
  <h2>Public trace</h2>
  <p class="price">Free</p>
  <form method="get" action="/">
    <label for="q">Public Bitcoin or Ethereum address or transaction</label>
    <input id="q" name="q" value="{_e(query)}" autocomplete="off" spellcheck="false">
    <p><button type="submit">Create</button></p>
  </form>
</section>
{_rights_card()}
</div>
{result_html}
{quote_html}"""
    return _shell("QuickPrompt trace desk", body)


def render_quote_page(
    *,
    quote: Optional[Dict[str, Any]] = None,
    authorization: Optional[Dict[str, Any]] = None,
    error: str = "",
) -> str:
    error_html = f'<p class="error" role="alert">{_e(error)}</p>' if error else ""
    body = "<h1>Creator Pay</h1>" + _rights_card()
    if authorization or quote:
        error_html = error_html or "<p class=\"error\" role=\"alert\">Creator Pay legal review is not complete. Paid authorization stays closed.</p>"
    return _shell("Creator Pay", error_html + body)


def render_privacy() -> str:
    body = """
<p class="kicker">Privacy</p>
<h1>What this desk keeps</h1>
<div class="card">
<p>This service analyzes public Bitcoin and Ethereum data only. It does not custody funds, collect seed phrases or private keys, or sign transactions.</p>
<p>""" + _e(RIGHTS_SUMMARY) + """</p>
<p>Creator Pay legal review is not complete. This page does not collect card data.</p>
<p>Optional watchlists and saved investigations use a tenant token. You can delete that account on the <a href="/delete-account">account deletion page</a>.</p>
<p><a href="/api/v1/privacy">Privacy JSON</a></p>
</div>"""
    return _shell("QuickPrompt tracer privacy", body)


def _address_of(payload: Dict[str, Any]) -> str:
    address = payload.get("address")
    if isinstance(address, dict):
        return str(address.get("hash") or payload.get("query") or "")
    return str(address or payload.get("query") or payload.get("txid") or "")


def _balance_label(payload: Dict[str, Any]) -> str:
    balance = payload.get("balance")
    if isinstance(balance, dict):
        if balance.get("btc") is not None:
            return f"{balance.get('btc')} BTC"
        if balance.get("eth") is not None:
            return f"{balance.get('eth')} ETH"
        if balance.get("confirmed") is not None:
            return str(balance.get("confirmed"))
    if payload.get("value_btc") is not None:
        return f"{payload.get('value_btc')} BTC"
    return "Not reported"


def _amount(tx: Dict[str, Any], transfer: Optional[Dict[str, Any]] = None) -> str:
    if transfer and transfer.get("satoshis") is not None:
        return f"{int(transfer['satoshis']) / 100_000_000:.8f} BTC"
    if tx.get("value_wei") is not None:
        return f"{int(tx['value_wei']) / 10**18:.8f} ETH"
    if transfer and transfer.get("value_wei") is not None:
        return f"{int(transfer['value_wei']) / 10**18:.8f} ETH"
    return "Observed"


def _trail_rows(payload: Dict[str, Any]) -> List[str]:
    rows: List[str] = []
    focus = _address_of(payload)
    for tx in (payload.get("transactions") or [])[:8]:
        if not isinstance(tx, dict):
            continue
        txid = str(tx.get("txid") or "")
        transfers = tx.get("transfers") if isinstance(tx.get("transfers"), list) else []
        if transfers:
            for transfer in transfers[:3]:
                if not isinstance(transfer, dict):
                    continue
                src = str(transfer.get("from") or "")
                dst = str(transfer.get("to") or "")
                rows.append(_trail_row(src, dst, _amount(tx, transfer), txid, focus))
        else:
            src = str(tx.get("from") or "")
            dst = str(tx.get("to") or "")
            rows.append(_trail_row(src, dst, _amount(tx), txid, focus))
        if len(rows) >= 8:
            break
    return rows[:8]


def _trail_row(src: str, dst: str, amount: str, txid: str, focus: str) -> str:
    def link(value: str) -> str:
        if not value:
            return "—"
        href = "/?q=" + quote(value, safe="")
        mark = " <span class=\"note\">this query</span>" if value == focus else ""
        return f'<a href="{_e(href)}">{_e(value)}</a>{mark}'

    tx_link = f'<a href="/?q={_e(quote(txid, safe=""))}">{_e(txid)}</a>' if txid else "—"
    return f"<tr><td>{link(src)}</td><td>{link(dst)}</td><td class=\"amount\">{_e(amount)}</td><td>{tx_link}</td></tr>"


def render_result(payload: Dict[str, Any], base_url: str = "") -> str:
    subject = _address_of(payload)
    chain = str(payload.get("chain") or "public chain")
    kind = str(payload.get("classified_as") or payload.get("query_type") or "lookup")
    live = payload.get("demo_data") is False
    owned = payload.get("ownership_inferred") is True
    sources = payload.get("sources") if isinstance(payload.get("sources"), list) else []
    source_names = ", ".join(
        str(item.get("name")) for item in sources if isinstance(item, dict) and item.get("name")
    ) or str((payload.get("finding") or {}).get("source") or "Public provider")
    note = str(payload.get("intelligence_note") or "An address is not proof of ownership.")
    rows = _trail_rows(payload)
    trail = (
        "<div class=\"trail-wrap\"><table class=\"trail\"><thead><tr><th>From</th><th>To</th><th>Observed amount</th><th>Transaction</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></div>"
        if rows
        else "<p class=\"note\">No recent transfers were returned for this query.</p>"
    )
    raw = json.dumps(payload, indent=2, sort_keys=True)
    seal = "LIVE PUBLIC CHAIN" if live else "UNCONFIRMED SOURCE"
    owner = "OWNERSHIP INFERRED" if owned else "OWNERSHIP NOT INFERRED"
    share_path = "/?q=" + quote(subject, safe="") if subject else "/"
    share = (base_url.rstrip("/") + share_path) if base_url else share_path
    return f"""<section class="card" id="evidence" aria-live="polite">
  <p class="kicker">Created</p>
  <h2>{_e(subject)}</h2>
  <p class="kicker">Share</p>
  <p><a href="{_e(share)}">{_e(share)}</a></p>
  <div class="seal"><span>{_e(seal)}</span><span>{_e(owner)}</span><span>{_e(chain)}</span><span>{_e(kind)}</span></div>
  <div class="facts">
    <div class="fact"><span class="note">Observed balance</span><b>{_e(_balance_label(payload))}</b></div>
    <div class="fact"><span class="note">Sources</span><b>{_e(source_names)}</b></div>
    <div class="fact"><span class="note">Observed at</span><b>{_e(payload.get("observed_at") or "This lookup")}</b></div>
  </div>
  <p>{_e(note)}</p>
  <h3>Observed trail</h3>
  <p class="note">Each address opens a new trace. The trail records what the chain showed. It does not name a person.</p>
  {trail}
  <details><summary>Full evidence record</summary><pre>{_e(raw)}</pre></details>
</section>"""
