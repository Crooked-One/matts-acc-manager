"""Session-based authentication for the ACC Manager GUI.

Credentials resolve in this order:
  1. A persisted override file (<data>/auth.json) — created when the user
     changes their password from the in-app Account tab. Takes precedence so
     the change survives container updates.
  2. Environment variables ACC_AUTH_USER / ACC_AUTH_PASS (default admin/admin).

Sessions live in memory (the app runs a single uvicorn worker); the browser
gets an HttpOnly cookie. Restarting the container simply means signing in
again — nothing else is lost.
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import time
from pathlib import Path

# How long a login session stays valid (30 days)
SESSION_TTL_SECONDS = 30 * 24 * 3600
# PBKDF2 work factor for the persisted password hash
HASH_ITERATIONS = 200_000

DEFAULT_USER = "admin"
DEFAULT_PASSWORD = "admin"
COOKIE_NAME = "acc_session"


class AuthManager:
    def __init__(self, data_dir: str | Path):
        self.auth_file = Path(data_dir) / "auth.json"
        self._sessions: dict[str, dict] = {}

    # ---------- credentials ----------
    def _persisted(self) -> dict | None:
        """Return the persisted override record, or None if not set/valid."""
        if not self.auth_file.is_file():
            return None
        try:
            data = json.loads(self.auth_file.read_text())
        except (json.JSONDecodeError, OSError):
            return None
        if data.get("username") and data.get("password_hash") and data.get("salt"):
            return data
        return None

    def current_username(self) -> str:
        p = self._persisted()
        if p:
            return str(p["username"])
        return os.environ.get("ACC_AUTH_USER", DEFAULT_USER)

    @staticmethod
    def _hash(password: str, salt: str, iterations: int) -> str:
        return hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt), iterations
        ).hex()

    def verify(self, username: str, password: str) -> bool:
        p = self._persisted()
        if p:
            if username != p["username"]:
                return False
            computed = self._hash(password, str(p["salt"]), int(p.get("iterations", HASH_ITERATIONS)))
            return secrets.compare_digest(computed, str(p["password_hash"]))
        env_user = os.environ.get("ACC_AUTH_USER", DEFAULT_USER)
        env_pass = os.environ.get("ACC_AUTH_PASS", DEFAULT_PASSWORD)
        return username == env_user and secrets.compare_digest(password, env_pass)

    def set_password(self, username: str, new_password: str) -> None:
        """Persist a new password (hash + salt) so it survives container updates."""
        salt = secrets.token_hex(16)
        data = {
            "username": username,
            "salt": salt,
            "iterations": HASH_ITERATIONS,
            "password_hash": self._hash(new_password, salt, HASH_ITERATIONS),
        }
        self.auth_file.parent.mkdir(parents=True, exist_ok=True)
        self.auth_file.write_text(json.dumps(data, indent=2))

    # ---------- sessions ----------
    def create_session(self, username: str) -> str:
        token = secrets.token_urlsafe(32)
        self._sessions[token] = {"user": username, "expires": time.time() + SESSION_TTL_SECONDS}
        self._prune()
        return token

    def session_user(self, token: str | None) -> str | None:
        """Return the username for a valid session token, else None."""
        if not token:
            return None
        s = self._sessions.get(token)
        if not s:
            return None
        if s["expires"] < time.time():
            self._sessions.pop(token, None)
            return None
        return s["user"]

    def destroy_session(self, token: str | None) -> None:
        if token:
            self._sessions.pop(token, None)

    def _prune(self) -> None:
        now = time.time()
        for tok in [t for t, s in self._sessions.items() if s["expires"] < now]:
            self._sessions.pop(tok, None)