"""Request hardening: rate limits, CORS, redacted logs, tenant tokens."""
from __future__ import annotations

import hashlib
import hmac
import logging
import os
import re
import secrets
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Optional, Tuple

from flask import Request, Response, jsonify, request

LOG = logging.getLogger("qps.tracer")
if not LOG.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    LOG.addHandler(handler)
    LOG.setLevel(logging.INFO)

TOKEN_RE = re.compile(r"(?i)(bearer\s+)[a-z0-9._\-]+")
EMAIL_RE = re.compile(r"[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}", re.I)
LONG_HEX_RE = re.compile(r"\b(?:0x)?[a-fA-F0-9]{32,}\b")

WINDOW_SEC = 60
_BUCKETS: Dict[str, Deque[float]] = defaultdict(deque)


def rate_limit() -> int:
    return int(os.getenv("RATE_LIMIT_PER_MINUTE", "60"))


def redact(value: str) -> str:
    text = TOKEN_RE.sub(r"\1[redacted]", value)
    text = EMAIL_RE.sub("[redacted-email]", text)
    text = LONG_HEX_RE.sub(lambda m: m.group(0)[:10] + "…" + m.group(0)[-4:], text)
    return text


def client_ip(req: Request) -> str:
    forwarded = req.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return (req.remote_addr or "unknown")[:64]


def check_rate_limit(req: Request) -> Optional[Tuple[Response, int]]:
    now = time.time()
    key = client_ip(req)
    bucket = _BUCKETS[key]
    while bucket and now - bucket[0] > WINDOW_SEC:
        bucket.popleft()
    if len(bucket) >= rate_limit():
        LOG.info("rate_limit ip=%s path=%s", redact(key), req.path)
        resp = jsonify({"error": "Rate limit exceeded", "retry_after_seconds": WINDOW_SEC})
        resp.headers["Retry-After"] = str(WINDOW_SEC)
        return resp, 429
    bucket.append(now)
    return None


def apply_security_headers(resp: Response) -> Response:
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["Permissions-Policy"] = "camera=(self), microphone=()"
    origin = os.getenv("CORS_ALLOW_ORIGIN", "*")
    resp.headers["Access-Control-Allow-Origin"] = origin
    resp.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type, X-Tenant-Token"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, DELETE, OPTIONS"
    if request.headers.get("X-Forwarded-Proto", request.scheme) == "https" or os.getenv("FORCE_HSTS") == "true":
        resp.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return resp


def hash_token(token: str) -> str:
    pepper = os.getenv("TOKEN_PEPPER")
    if not pepper:
        raise RuntimeError("TOKEN_PEPPER env var is required (no default)")
    return hashlib.sha256(f"{pepper}:{token}".encode("utf-8")).hexdigest()


def new_token() -> str:
    return secrets.token_urlsafe(32)


def tokens_match(token: str, digest: str) -> bool:
    return hmac.compare_digest(hash_token(token), digest)


def extract_bearer(req: Request) -> Optional[str]:
    header = req.headers.get("Authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip() or None
    tenant = req.headers.get("X-Tenant-Token", "").strip()
    return tenant or None
