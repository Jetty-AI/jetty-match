"""Access tokens with roles. Off until a token file exists, so local use needs no login.

Turn on: `jetty-match token add --name "Pat Lee" --role recruiter` creates a token, shows it once, and stores
only its SHA-256 hash in the token file (JETTY_MATCH_TOKENS_FILE, default ./jetty_match_tokens.json).
Every request then needs `Authorization: Bearer <token>`. The audit log, decisions and outcomes record the
token owner's name; a name typed into a request cannot override it.

Roles: viewer (read rankings and search), recruiter (also rank, upload, decide, record outcomes, ATS),
admin (also reports, audit log, group data, data requests, archiving the pool).
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import secrets
from contextvars import ContextVar
from pathlib import Path
from typing import Dict, Optional
from urllib.parse import urlsplit

ROLES = ["viewer", "recruiter", "admin"]
current_user: ContextVar[Optional[Dict[str, str]]] = ContextVar("current_user", default=None)


def tokens_path() -> Path:
    return Path(os.environ.get("JETTY_MATCH_TOKENS_FILE", "jetty_match_tokens.json"))


def _load() -> Dict[str, Dict[str, str]]:
    p = tokens_path()
    return json.loads(p.read_text()) if p.exists() else {}


def enabled() -> bool:
    return bool(_load())


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def add_token(name: str, role: str) -> str:
    if role not in ROLES:
        raise ValueError(f"role must be one of {ROLES}")
    if not name.strip():
        raise ValueError("A name is required; it is what the audit log records.")
    token = "jm_" + secrets.token_urlsafe(24)
    data = _load()
    data[_hash(token)] = {"name": name.strip(), "role": role}
    p = tokens_path()
    p.write_text(json.dumps(data, indent=2))
    os.chmod(p, 0o600)
    return token


def lookup(token: Optional[str]) -> Optional[Dict[str, str]]:
    if not token:
        return None
    return _load().get(_hash(token))


def same_site(host: str, origin: Optional[str]) -> bool:
    """For use without sign-in: stops a website open in the user's browser from reading or changing the pool.

    The address must be localhost or an IP address, because a website can point its own name at this computer.
    A browser also names the page that sent a request; it must be ours.
    """
    if origin is not None and urlsplit(origin).netloc.lower() != host.lower():
        return False
    try:
        name = urlsplit("//" + host).hostname or ""
        return name == "localhost" or bool(ipaddress.ip_address(name))
    except ValueError:
        return False


def required_role(method: str, path: str) -> Optional[str]:
    """None means open. Otherwise the lowest role allowed."""
    if path in ("/", "/health") or path.startswith(("/docs", "/openapi.json", "/webhooks/")):  # webhooks: HMAC
        return None
    admin_prefixes = ("/audit", "/reports", "/people", "/groups", "/outcomes/export")
    if path.startswith(admin_prefixes) or (method == "DELETE" and path == "/candidates"):
        return "admin"
    if method in ("POST", "DELETE", "PUT", "PATCH") or path.startswith(("/ats", "/candidates/")):
        return "recruiter"
    return "viewer"


def allowed(user_role: str, needed: str) -> bool:
    return ROLES.index(user_role) >= ROLES.index(needed)
