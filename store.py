"""Tenant-isolated investigation store. SQLite, hashed tokens, no chain secrets."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
import uuid
from typing import Any, Dict, List, Optional

from security import hash_token, new_token, tokens_match

_LOCK = threading.Lock()


def _db_path() -> str:
    root = os.getenv("TRACER_DATA_DIR", os.path.join(os.path.dirname(__file__), "data"))
    os.makedirs(root, exist_ok=True)
    return os.path.join(root, "tracer.sqlite3")


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(_db_path(), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    with _LOCK:
        conn = connect()
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS tenants (
                    tenant_id TEXT PRIMARY KEY,
                    token_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    label TEXT
                );
                CREATE TABLE IF NOT EXISTS watchlist (
                    id TEXT PRIMARY KEY,
                    tenant_id TEXT NOT NULL,
                    chain TEXT NOT NULL,
                    address TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    UNIQUE(tenant_id, chain, address),
                    FOREIGN KEY(tenant_id) REFERENCES tenants(tenant_id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS investigations (
                    id TEXT PRIMARY KEY,
                    tenant_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(tenant_id) REFERENCES tenants(tenant_id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS alerts (
                    id TEXT PRIMARY KEY,
                    tenant_id TEXT NOT NULL,
                    chain TEXT NOT NULL,
                    address TEXT NOT NULL,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(tenant_id) REFERENCES tenants(tenant_id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS licenses (
                    license_id TEXT PRIMARY KEY,
                    license_hash TEXT NOT NULL UNIQUE,
                    license_plain TEXT,
                    checkout_session_id TEXT UNIQUE,
                    subscription_id TEXT,
                    offer_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    claimed INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS creator_pay_quotes (
                    quote_id TEXT PRIMARY KEY,
                    offer_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    authorization_id TEXT,
                    consented_at TEXT
                );
                """
            )
            cols = {row[1] for row in conn.execute("PRAGMA table_info(tenants)")}
            if "license_id" not in cols:
                conn.execute("ALTER TABLE tenants ADD COLUMN license_id TEXT")
            conn.commit()
        finally:
            conn.close()


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def issue_license(offer_id: str = "cra_crypto_tracer_professional", checkout_session_id: Optional[str] = None) -> str:
    """Create an active professional license and return the plaintext key once."""
    init_db()
    license_id = str(uuid.uuid4())
    key = "qp_tracer_" + new_token()
    with _LOCK:
        conn = connect()
        try:
            conn.execute(
                """INSERT INTO licenses(
                    license_id, license_hash, license_plain, checkout_session_id,
                    subscription_id, offer_id, status, claimed, created_at
                ) VALUES (?,?,?,?,?,?,?,?,?)""",
                (license_id, hash_token(key), key, checkout_session_id, None, offer_id, "active", 0, _now()),
            )
            conn.commit()
        finally:
            conn.close()
    return key


def redeem_license(license_key: Optional[str]) -> Optional[str]:
    if not license_key:
        return None
    init_db()
    digest = hash_token(license_key.strip())
    conn = connect()
    try:
        row = conn.execute(
            "SELECT license_id, license_hash, status FROM licenses WHERE license_hash = ?",
            (digest,),
        ).fetchone()
        if row and tokens_match(license_key.strip(), row["license_hash"]) and row["status"] == "active":
            return row["license_id"]
        return None
    finally:
        conn.close()


def claim_license(checkout_session_id: str) -> Optional[Dict[str, str]]:
    init_db()
    with _LOCK:
        conn = connect()
        try:
            row = conn.execute(
                "SELECT license_id, license_plain, claimed, status FROM licenses WHERE checkout_session_id = ?",
                (checkout_session_id,),
            ).fetchone()
            if not row or row["status"] != "active":
                return None
            if row["claimed"] or not row["license_plain"]:
                return {"status": "already_claimed"}
            key = row["license_plain"]
            conn.execute(
                "UPDATE licenses SET claimed = 1, license_plain = NULL WHERE license_id = ?",
                (row["license_id"],),
            )
            conn.commit()
            return {"status": "claimed", "license_key": key}
        finally:
            conn.close()


def create_tenant(label: Optional[str] = None, license_id: Optional[str] = None) -> Dict[str, str]:
    init_db()
    tenant_id = str(uuid.uuid4())
    token = new_token()
    with _LOCK:
        conn = connect()
        try:
            conn.execute(
                "INSERT INTO tenants(tenant_id, token_hash, created_at, label, license_id) VALUES (?,?,?,?,?)",
                (tenant_id, hash_token(token), _now(), (label or "")[:80], license_id),
            )
            conn.commit()
        finally:
            conn.close()
    return {"tenant_id": tenant_id, "token": token}


def resolve_tenant(token: Optional[str]) -> Optional[str]:
    if not token:
        return None
    init_db()
    digest = hash_token(token)
    conn = connect()
    try:
        row = conn.execute(
            """SELECT tenants.tenant_id, tenants.token_hash, licenses.status
               FROM tenants
               LEFT JOIN licenses ON licenses.license_id = tenants.license_id
               WHERE tenants.token_hash = ?""",
            (digest,),
        ).fetchone()
        if row and tokens_match(token, row["token_hash"]) and row["status"] == "active":
            return row["tenant_id"]
        return None
    finally:
        conn.close()


def delete_tenant(tenant_id: str) -> None:
    init_db()
    with _LOCK:
        conn = connect()
        try:
            conn.execute("DELETE FROM tenants WHERE tenant_id = ?", (tenant_id,))
            conn.commit()
        finally:
            conn.close()


def add_watch(tenant_id: str, chain: str, address: str) -> Dict[str, Any]:
    init_db()
    item_id = str(uuid.uuid4())
    with _LOCK:
        conn = connect()
        try:
            conn.execute(
                "INSERT OR IGNORE INTO watchlist(id, tenant_id, chain, address, created_at) VALUES (?,?,?,?,?)",
                (item_id, tenant_id, chain, address, _now()),
            )
            conn.commit()
            row = conn.execute(
                "SELECT id, chain, address, created_at FROM watchlist WHERE tenant_id=? AND chain=? AND address=?",
                (tenant_id, chain, address),
            ).fetchone()
            return dict(row)
        finally:
            conn.close()


def list_watch(tenant_id: str) -> List[Dict[str, Any]]:
    init_db()
    conn = connect()
    try:
        rows = conn.execute(
            "SELECT id, chain, address, created_at FROM watchlist WHERE tenant_id=? ORDER BY created_at DESC",
            (tenant_id,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def delete_watch(tenant_id: str, item_id: str) -> bool:
    init_db()
    with _LOCK:
        conn = connect()
        try:
            cur = conn.execute(
                "DELETE FROM watchlist WHERE tenant_id=? AND id=?",
                (tenant_id, item_id),
            )
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


def save_investigation(tenant_id: str, title: str, payload: Dict[str, Any], investigation_id: Optional[str] = None) -> Dict[str, Any]:
    init_db()
    now = _now()
    investigation_id = investigation_id or str(uuid.uuid4())
    blob = json.dumps(payload)
    with _LOCK:
        conn = connect()
        try:
            existing = conn.execute(
                "SELECT id FROM investigations WHERE id=? AND tenant_id=?",
                (investigation_id, tenant_id),
            ).fetchone()
            if existing:
                conn.execute(
                    "UPDATE investigations SET title=?, payload=?, updated_at=? WHERE id=? AND tenant_id=?",
                    (title[:120], blob, now, investigation_id, tenant_id),
                )
            else:
                conn.execute(
                    "INSERT INTO investigations(id, tenant_id, title, payload, created_at, updated_at) VALUES (?,?,?,?,?,?)",
                    (investigation_id, tenant_id, title[:120], blob, now, now),
                )
            conn.commit()
        finally:
            conn.close()
    return get_investigation(tenant_id, investigation_id)  # type: ignore[return-value]


def list_investigations(tenant_id: str) -> List[Dict[str, Any]]:
    init_db()
    conn = connect()
    try:
        rows = conn.execute(
            "SELECT id, title, created_at, updated_at FROM investigations WHERE tenant_id=? ORDER BY updated_at DESC",
            (tenant_id,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_investigation(tenant_id: str, investigation_id: str) -> Optional[Dict[str, Any]]:
    init_db()
    conn = connect()
    try:
        row = conn.execute(
            "SELECT id, title, payload, created_at, updated_at FROM investigations WHERE tenant_id=? AND id=?",
            (tenant_id, investigation_id),
        ).fetchone()
        if not row:
            return None
        data = dict(row)
        data["payload"] = json.loads(data["payload"])
        return data
    finally:
        conn.close()


def delete_investigation(tenant_id: str, investigation_id: str) -> bool:
    init_db()
    with _LOCK:
        conn = connect()
        try:
            cur = conn.execute(
                "DELETE FROM investigations WHERE tenant_id=? AND id=?",
                (tenant_id, investigation_id),
            )
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


def add_alert(tenant_id: str, chain: str, address: str) -> Dict[str, Any]:
    init_db()
    item_id = str(uuid.uuid4())
    with _LOCK:
        conn = connect()
        try:
            conn.execute(
                "INSERT INTO alerts(id, tenant_id, chain, address, enabled, created_at) VALUES (?,?,?,?,1,?)",
                (item_id, tenant_id, chain, address, _now()),
            )
            conn.commit()
        finally:
            conn.close()
    return {"id": item_id, "chain": chain, "address": address, "enabled": True}


def list_alerts(tenant_id: str) -> List[Dict[str, Any]]:
    init_db()
    conn = connect()
    try:
        rows = conn.execute(
            "SELECT id, chain, address, enabled, created_at FROM alerts WHERE tenant_id=? ORDER BY created_at DESC",
            (tenant_id,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def create_creator_pay_quote(offer_id: str, ttl_seconds: int = 1800) -> Dict[str, str]:
    init_db()
    quote_id = "cpq_" + uuid.uuid4().hex
    created = time.time()
    expires = created + ttl_seconds
    created_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(created))
    expires_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(expires))
    with _LOCK:
        conn = connect()
        try:
            conn.execute(
                """INSERT INTO creator_pay_quotes(
                    quote_id, offer_id, status, created_at, expires_at, authorization_id, consented_at
                ) VALUES (?,?,?,?,?,?,?)""",
                (quote_id, offer_id, "quoted", created_at, expires_at, None, None),
            )
            conn.commit()
        finally:
            conn.close()
    return {
        "quote_id": quote_id,
        "offer_id": offer_id,
        "status": "quoted",
        "created_at": created_at,
        "expires_at": expires_at,
    }


def get_creator_pay_quote(quote_id: str) -> Optional[Dict[str, Any]]:
    init_db()
    conn = connect()
    try:
        row = conn.execute(
            """SELECT quote_id, offer_id, status, created_at, expires_at, authorization_id, consented_at
               FROM creator_pay_quotes WHERE quote_id = ?""",
            (quote_id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def authorize_creator_pay_quote(quote_id: str) -> Optional[Dict[str, Any]]:
    init_db()
    with _LOCK:
        conn = connect()
        try:
            row = conn.execute(
                """SELECT quote_id, offer_id, status, created_at, expires_at, authorization_id, consented_at
                   FROM creator_pay_quotes WHERE quote_id = ?""",
                (quote_id,),
            ).fetchone()
            if not row:
                return None
            quote = dict(row)
            if quote["expires_at"] <= _now() and quote["status"] == "quoted":
                conn.execute(
                    "UPDATE creator_pay_quotes SET status = 'expired' WHERE quote_id = ?",
                    (quote_id,),
                )
                conn.commit()
                quote["status"] = "expired"
                return quote
            if quote["status"] == "authorized_pending_settlement" and quote["authorization_id"]:
                return quote
            if quote["status"] != "quoted":
                return quote
            authorization_id = "cpa_" + uuid.uuid4().hex
            consented_at = _now()
            conn.execute(
                """UPDATE creator_pay_quotes
                   SET status = 'authorized_pending_settlement', authorization_id = ?, consented_at = ?
                   WHERE quote_id = ?""",
                (authorization_id, consented_at, quote_id),
            )
            conn.commit()
            quote["status"] = "authorized_pending_settlement"
            quote["authorization_id"] = authorization_id
            quote["consented_at"] = consented_at
            return quote
        finally:
            conn.close()
