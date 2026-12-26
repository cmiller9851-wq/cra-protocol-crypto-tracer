"""Creator Pay controls for the tracer.

QPS supplies software and intellectual property only. It does not hold funds
or keys, open checkout, sell subscriptions, or claim regulatory approval.
A licensed processor or bank would pay creators directly and collect the QPS
fee separately. That path stays closed until the legal gates are evidenced.
"""
from __future__ import annotations

import html
from typing import Any, Dict, Optional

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


def render_workspace(
    *,
    query: str = "",
    result_html: str = "",
    error: str = "",
    quote: Optional[Dict[str, Any]] = None,
    authorization: Optional[Dict[str, Any]] = None,
) -> str:
    quote_html = ""
    if authorization:
        offer = authorization["offer"]
        quote_html = f"""
        <section class="card" id="authorization">
          <h2>Authorization recorded</h2>
          <p>Status: authorized, pending settlement. This is not a completed payment.</p>
          <p>{_e(offer["name"])}: {_e(offer["display_price"])}. {_e(offer["billing_disclosure"])}</p>
          <p>{_e(RIGHTS_SUMMARY)}</p>
          <p>No checkout is opened from this workspace.</p>
        </section>"""
    elif quote:
        offer = quote["offer"]
        quote_html = f"""
        <section class="card" id="quote">
          <h2>Review before authorization</h2>
          <p><strong>{_e(offer["name"])}</strong></p>
          <p class="price">{_e(offer["display_price"])}</p>
          <p>{_e(offer["billing_disclosure"])}</p>
          <p>{_e(offer["fee_disclosure"])}</p>
          <p>{_e(offer["attribution"])}</p>
          <p>Quote {_e(quote["quote_id"])} expires at {_e(quote["expires_at"])}.</p>
          <form method="post" action="/api/v1/creator-pay/authorize">
            <input type="hidden" name="quote_id" value="{_e(quote["quote_id"])}">
            <label class="consent"><input type="checkbox" name="consent" value="yes" required>
              I have reviewed the price, renewal terms, seller, and fees, and I authorize this checkout.</label>
            <p><button type="submit">Authorize checkout</button></p>
          </form>
        </section>"""

    error_html = f'<p class="error" role="alert">{_e(error)}</p>' if error else ""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Trace and Creator Pay</title>
<style>
body{{font-family:Georgia,serif;background:#0b1020;color:#e8edf7;margin:0;padding:24px;line-height:1.5}}
main{{max-width:920px;margin:0 auto}} a{{color:#f4bc4f}}
input,button{{font:inherit;padding:8px 10px;box-sizing:border-box;max-width:100%}}
input[type=text]{{width:100%}}
button,.btn{{background:#f4bc4f;border:0;color:#1a1204;cursor:pointer;display:inline-block;padding:8px 12px;text-decoration:none}}
.card{{background:#151b2e;padding:16px;border-radius:12px;margin:16px 0}}
.grid{{display:grid;gap:16px}}
@media(min-width:800px){{.grid{{grid-template-columns:1fr 1fr}}}}
.price{{font-size:1.6rem;margin:8px 0}}
.error{{color:#ffb4a8}}
pre{{white-space:pre-wrap;word-break:break-word;background:#0b1020;padding:12px;border-radius:8px}}
.consent{{display:block;margin:12px 0}}
nav a{{margin-right:12px}}
</style></head><body><main>
<nav><a href="/">Trace and Creator Pay</a><a href="/privacy">Privacy</a><a href="/delete-account">Delete account</a></nav>
<h1>Trace and Creator Pay</h1>
<p>Free public-chain tracing. This workspace does not ask for a seed phrase or private key, does not sign transactions, and does not take custody.</p>
{error_html}
<div class="grid">
<section class="card">
  <h2>Basic tracing</h2>
  <p class="price">$0.00</p>
  <p>Look up a public Bitcoin or Ethereum address or transaction hash. No account required.</p>
  <form method="get" action="/">
    <label for="q">Public address or transaction hash</label>
    <input id="q" name="q" value="{_e(query)}" autocomplete="off" spellcheck="false">
    <p><button type="submit">Trace</button></p>
  </form>
  {result_html}
</section>
<section class="card">
  <h2>Fees and rights</h2>
  <p>{_e(RIGHTS_SUMMARY)}</p>
  <p>Creator Pay legal review is not complete. Paid authorization stays closed.</p>
</section>
</div>
{quote_html}
</main></body></html>"""


def render_quote_page(
    *,
    quote: Optional[Dict[str, Any]] = None,
    authorization: Optional[Dict[str, Any]] = None,
    error: str = "",
) -> str:
    error_html = f'<p role="alert">{_e(error)}</p>' if error else ""
    if authorization:
        offer = authorization["offer"]
        body = f"""
        <h1>Authorization recorded</h1>
        <div class="card">
          <p>Status: authorized, pending settlement. This is not a completed payment.</p>
          <p>{_e(offer["name"])}: {_e(offer["display_price"])}. {_e(offer["billing_disclosure"])}</p>
          <p>{_e(RIGHTS_SUMMARY)}</p>
          <p>No checkout is opened from this workspace.</p>
        </div>"""
    elif quote:
        offer = quote["offer"]
        body = f"""
        <h1>Review before authorization</h1>
        <div class="card">
          <p><strong>{_e(offer["name"])}</strong></p>
          <p class="price">{_e(offer["display_price"])}</p>
          <p>{_e(offer["billing_disclosure"])}</p>
          <p>{_e(offer["fee_disclosure"])}</p>
          <p>{_e(offer["attribution"])}</p>
          <p>Quote {_e(quote["quote_id"])} expires at {_e(quote["expires_at"])}.</p>
          <form method="post" action="/api/v1/creator-pay/authorize">
            <input type="hidden" name="quote_id" value="{_e(quote["quote_id"])}">
            <label class="consent"><input type="checkbox" name="consent" value="yes" required>
              I have reviewed the price, renewal terms, seller, and fees, and I authorize this checkout.</label>
            <p><button type="submit">Authorize checkout</button></p>
          </form>
        </div>"""
    else:
        body = "<h1>Creator Pay</h1>"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Creator Pay review</title>
<style>
body{{font-family:Georgia,serif;background:#0b1020;color:#e8edf7;margin:0;padding:24px;line-height:1.5}}
main{{max-width:760px;margin:0 auto}} a{{color:#f4bc4f}}
button,.btn{{background:#f4bc4f;border:0;color:#1a1204;cursor:pointer;display:inline-block;padding:8px 12px;text-decoration:none;font:inherit}}
.card{{background:#151b2e;padding:16px;border-radius:12px}} .price{{font-size:1.6rem}}
.consent{{display:block;margin:12px 0}}
</style></head><body><main>
<p><a href="/">Trace and Creator Pay</a></p>
{error_html}
{body}
</main></body></html>"""


def render_privacy() -> str:
    return """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>QPS CRA Crypto Tracer privacy</title>
<style>
body{font-family:Georgia,serif;background:#0b1020;color:#e8edf7;margin:0;padding:24px;line-height:1.5}
main{max-width:760px;margin:0 auto} a{color:#f4bc4f} .card{background:#151b2e;padding:16px;border-radius:12px}
</style></head><body><main>
<p><a href="/">Trace and Creator Pay</a></p>
<h1>QPS CRA Crypto Tracer privacy</h1>
<div class="card">
<p>This service analyzes public Bitcoin and Ethereum data only. It does not custody funds, collect seed phrases or private keys, or sign transactions.</p>
<p>""" + _e(RIGHTS_SUMMARY) + """</p>
<p>Creator Pay legal review is not complete. This page does not collect card data.</p>
<p>Optional watchlists and saved investigations use a tenant token. You can delete that account on the <a href="/delete-account">account deletion page</a>.</p>
<p><a href="/api/v1/privacy">Privacy JSON</a></p>
</div>
</main></body></html>"""


def render_result(payload: Dict[str, Any]) -> str:
    import json
    text = json.dumps(payload, indent=2, sort_keys=True)
    return f"<pre aria-live=\"polite\">{_e(text)}</pre>"
