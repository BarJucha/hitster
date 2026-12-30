"""CSRF protection state store for Spotify OAuth 2.0 redirects."""

from __future__ import annotations

import secrets
import time


class OAuthStateStore:
    """In-memory single-use OAuth `state` token store with automatic TTL expiration."""

    def __init__(self, ttl_seconds: float = 600.0) -> None:
        self._ttl_seconds = ttl_seconds
        self._states: dict[str, float] = {}

    def issue_state(self) -> str:
        """Create and store a cryptographically random OAuth state token."""
        self._purge_expired()
        token = secrets.token_urlsafe(32)
        self._states[token] = time.monotonic() + self._ttl_seconds
        return token

    def consume_state(self, token: str | None) -> bool:
        """Validate and consume a state token once. Returns False if missing or expired."""
        self._purge_expired()
        if not token:
            return False
        expiry = self._states.pop(token, None)
        return expiry is not None and expiry >= time.monotonic()

    def _purge_expired(self) -> None:
        now = time.monotonic()
        expired_keys = [key for key, exp in self._states.items() if exp < now]
        for key in expired_keys:
            self._states.pop(key, None)
