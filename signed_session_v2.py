"""Stateless signed anonymous demo session tickets for OpsPilot AI v2.

Both Streamlit and FastAPI must receive the same OPSPILOT_SESSION_SECRET.
This avoids SQLite session lookups during WebSocket handshakes, including
Cloud Run instance replacement. Tickets are bearer credentials: do not log.
"""
from __future__ import annotations
import base64
import hashlib
import hmac
import os
import secrets
import time

TTL_SECONDS = 4 * 60 * 60


def _key() -> bytes:
    value = os.environ.get('OPSPILOT_SESSION_SECRET', '')
    if len(value) < 32:
        raise RuntimeError('OPSPILOT_SESSION_SECRET must be at least 32 characters')
    return value.encode('utf-8')


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode('ascii')


def issue_ticket() -> str:
    payload = f'{int(time.time())}.{secrets.token_urlsafe(24)}'
    signature = hmac.new(_key(), payload.encode('ascii'), hashlib.sha256).digest()
    return f'{payload}.{_b64(signature)}'


def valid_ticket(ticket: str) -> bool:
    if not isinstance(ticket, str) or len(ticket) > 256:
        return False
    try:
        timestamp, nonce, signature = ticket.split('.')
        issued = int(timestamp)
        now = int(time.time())
        if issued > now + 30 or now - issued > TTL_SECONDS or not nonce:
            return False
        payload = f'{timestamp}.{nonce}'
        expected = _b64(hmac.new(_key(), payload.encode('ascii'), hashlib.sha256).digest())
        return hmac.compare_digest(signature, expected)
    except (ValueError, TypeError, UnicodeError):
        return False
