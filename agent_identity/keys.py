"""Credentials: signed keys for agents, and the owner's login.

An agent's key is a small signed token. It names the agent, lists the actions
it may take, and carries an expiry time. The systems trust nothing the caller
says about itself: they check the signature, the expiry and the revocation
list on every call.

The owner's login is the other kind of credential. It names a person, allows
everything, and never expires. That is the borrowed login the post warns about.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json

KEY_HOURS = 8
KEY_MINUTES = KEY_HOURS * 60


class Rejected(Exception):
    """The credential was not accepted. `reason` is short enough for a log line."""

    def __init__(self, reason: str, claims: dict | None = None):
        super().__init__(reason)
        self.reason, self.claims = reason, claims


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


class KeyService:
    def __init__(self, secret: bytes):
        self._secret = secret

    def _sign(self, body: str) -> str:
        return hmac.new(self._secret, body.encode(), hashlib.sha256).hexdigest()

    def _token(self, claims: dict) -> str:
        body = _b64(json.dumps(claims, sort_keys=True).encode())
        return f"{body}.{self._sign(body)}"

    def issue_agent_key(self, agent: str, key_id: str, actions: list[str], now: int) -> str:
        """A key for one agent: only its actions, and it expires by itself."""
        return self._token({"sub": agent, "kid": key_id, "actions": sorted(actions), "iat": now, "exp": now + KEY_MINUTES})

    def issue_owner_login(self, version: int, now: int) -> str:
        """The owner's own login: every action, no expiry."""
        return self._token({"sub": "you", "kid": f"login-v{version}", "actions": "*", "iat": now, "exp": None})

    def read(self, token: str) -> dict:
        """Check the signature and return the claims. Does not check expiry or revocation."""
        try:
            body, signature = token.split(".")
            if not hmac.compare_digest(signature, self._sign(body)):
                raise Rejected("denied (bad signature)")
            return json.loads(_unb64(body))
        except (ValueError, TypeError):
            raise Rejected("denied (not a valid key)") from None

    def verify(self, token: str, now: int, revoked: set[str]) -> dict:
        claims = self.read(token)
        if claims["kid"] in revoked:
            raise Rejected("denied (key revoked)", claims)
        if claims["exp"] is not None and now >= claims["exp"]:
            raise Rejected("denied (key expired)", claims)
        return claims
