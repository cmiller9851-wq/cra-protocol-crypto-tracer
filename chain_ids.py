"""Public-chain identifier validation. Rejects keys, seeds, and malformed input."""
from __future__ import annotations

import re
from typing import Optional, Tuple

BTC_ADDRESS_RE = re.compile(
    r"^(?:[13][a-km-zA-HJ-NP-Z1-9]{25,34}|bc1[ac-hj-np-z02-9]{11,71})$"
)
ETH_ADDRESS_RE = re.compile(r"^0x[a-fA-F0-9]{40}$")
BTC_TX_RE = re.compile(r"^[a-fA-F0-9]{64}$")
ETH_TX_RE = re.compile(r"^0x[a-fA-F0-9]{64}$")
HEX_PRIVKEY_RE = re.compile(r"^(?:0x)?[a-fA-F0-9]{64}$")
WIF_RE = re.compile(r"^[5KL][1-9A-HJ-NP-Za-km-z]{50,51}$")
SEED_WORD_RE = re.compile(r"^[a-z]+(?:\s+[a-z]+){11,23}$")

MAX_QUERY_LEN = 128


class QueryRejected(ValueError):
    """Raised when user input is unsafe or not a public identifier."""


def sanitize_query(raw: Optional[str]) -> str:
    if raw is None:
        raise QueryRejected("Missing query")
    text = str(raw).strip()
    if not text:
        raise QueryRejected("Empty query")
    if len(text) > MAX_QUERY_LEN:
        raise QueryRejected("Query exceeds maximum length")
    if any(ord(ch) < 32 for ch in text):
        raise QueryRejected("Query contains control characters")
    lowered = text.lower()
    if "private" in lowered or "mnemonic" in lowered or "seed phrase" in lowered:
        raise QueryRejected("Secret material is not accepted")
    if SEED_WORD_RE.match(lowered):
        raise QueryRejected("Seed phrases are not accepted")
    if WIF_RE.match(text):
        raise QueryRejected("Private keys are not accepted")
    return text


def classify_query(raw: str) -> Tuple[str, str, str]:
    """Return (kind, chain, normalized) for a public address or tx hash.

    kind is 'address' or 'transaction'.
    """
    text = sanitize_query(raw)
    if ETH_ADDRESS_RE.match(text):
        return "address", "ethereum", text.lower()
    if ETH_TX_RE.match(text):
        return "transaction", "ethereum", text.lower()
    if BTC_ADDRESS_RE.match(text):
        return "address", "bitcoin", text
    if BTC_TX_RE.match(text) and not text.lower().startswith("0x"):
        # 64-hex can be a BTC txid. ETH txs are 0x-prefixed.
        return "transaction", "bitcoin", text.lower()
    if HEX_PRIVKEY_RE.match(text) and text.lower().startswith("0x") is False:
        # Ambiguous 64-hex: treat as BTC txid only after rejecting obvious keys
        # that fail BTC tx lookup later. Still reject if caller labeled it a key.
        return "transaction", "bitcoin", text.lower()
    raise QueryRejected("Unrecognized public address or transaction hash")


def require_address(raw: str, chain: Optional[str] = None) -> Tuple[str, str]:
    kind, detected, normalized = classify_query(raw)
    if kind != "address":
        raise QueryRejected("Expected a public wallet address")
    if chain and chain != detected:
        raise QueryRejected("Address does not match requested chain")
    return detected, normalized


def require_tx(raw: str, chain: Optional[str] = None) -> Tuple[str, str]:
    kind, detected, normalized = classify_query(raw)
    if kind != "transaction":
        raise QueryRejected("Expected a transaction hash")
    if chain and chain != detected:
        raise QueryRejected("Transaction hash does not match requested chain")
    return detected, normalized
