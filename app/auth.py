"""Session-based authentication for the ACC Manager GUI.

Credentials resolve in this order:
  1. A persisted override file (<data>/auth.json) — created when the user
     changes their password from the in-app Account tab. Takes precedence so
     the change survives container updates.
  2. Environment variables ACC_AUTH_USER / ACC_AUTH_PASS (default admin/admin).

Only a missing override file leads to step 2. When it exists but is damaged,
nobody can sign in until it is deleted: falling back would let the default
password in again. The reason goes to the container log, not to the login page.

Sessions live in <data>/sessions.json (inside the mounted volume), so a
container restart or update keeps everyone signed in — the browser cookie
still carries the token, it just has to survive on disk too. Expired
sessions are pruned on load and on every new sign-in.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import secrets
import shutil
import time
from pathlib import Path

# How long a login session stays valid (30 days)
SESSION_TTL_SECONDS = 30 * 24 * 3600
# PBKDF2 work factor for the persisted password hash
HASH_ITERATIONS = 200_000

DEFAULT_USER = "admin"
DEFAULT_PASSWORD = "admin"
COOKIE_NAME = "acc_session"

# Refused sign-ins report a damaged auth.json at most this often, so that nobody can flood the log
DAMAGE_LOG_SECONDS = 600

# uvicorn's own logger, so that the message shows in the container log
log = logging.getLogger("uvicorn.error")


class AuthFileDamaged(Exception):
    """auth.json exists but cannot be read or is incomplete."""


class AuthManager:
    def __init__(self, data_dir: str | Path):
        self.auth_file = Path(data_dir) / "auth.json"
        self.sessions_file = Path(data_dir) / "sessions.json"
        self._sessions: dict[str, dict] = self._load_sessions()
        self._damage_logged = 0.0
        try:
            self._persisted()
        except AuthFileDamaged:
            self._log_damage()

    # ---------- session persistence ----------
    def _load_sessions(self) -> dict[str, dict]:
        """Load stored sessions, dropping any that have already expired."""
        try:
            data = json.loads(self.sessions_file.read_text())
        except (OSError, json.JSONDecodeError):
            return {}
        if not isinstance(data, dict):
            return {}
        now = time.time()
        return {
            tok: s for tok, s in data.items()
            if isinstance(s, dict) and s.get("user") and s.get("expires", 0) > now
        }

    def _save_sessions(self) -> None:
        try:
            self.sessions_file.parent.mkdir(parents=True, exist_ok=True)
            self.sessions_file.write_text(json.dumps(self._sessions))
        except OSError:
            pass  # sessions degrade to in-memory only; never block a login

    # ---------- credentials ----------
    def _persisted(self) -> dict | None:
        """Return the persisted override record, or None if there is no file.
        Raises AuthFileDamaged when there is one that cannot be used."""
        try:
            data = json.loads(self.auth_file.read_text())
        except (FileNotFoundError, NotADirectoryError):
            return None
        except (OSError, ValueError):  # ValueError: not JSON, or not even text
            raise AuthFileDamaged from None
        try:
            whole = (
                isinstance(data["username"], str) and data["username"] != ""
                and len(bytes.fromhex(data["salt"])) > 0
                and len(bytes.fromhex(data["password_hash"])) == hashlib.sha256().digest_size
                and 0 < int(data.get("iterations", HASH_ITERATIONS)) < 2**31
            )
        except (KeyError, TypeError, ValueError, OverflowError):
            whole = False
        if not whole:
            raise AuthFileDamaged
        return data

    def _log_damage(self) -> None:
        log.error("The password file %s cannot be read or is incomplete, so every sign-in is refused. "
                  "Delete the file to reset the login to ACC_AUTH_USER / ACC_AUTH_PASS "
                  "(admin / admin if they are not set).", self.auth_file)

    def current_username(self) -> str:
        """The name that can sign in; empty while auth.json is damaged."""
        try:
            p = self._persisted()
        except AuthFileDamaged:
            return ""
        if p:
            return str(p["username"])
        return os.environ.get("ACC_AUTH_USER", DEFAULT_USER)

    @staticmethod
    def _hash(password: str, salt: str, iterations: int) -> str:
        return hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt), iterations
        ).hex()

    def verify(self, username: str, password: str) -> bool:
        """Raises AuthFileDamaged, after logging it, when auth.json cannot be used."""
        try:
            p = self._persisted()
        except AuthFileDamaged:
            if time.time() - self._damage_logged >= DAMAGE_LOG_SECONDS:
                self._damage_logged = time.time()
                self._log_damage()
            raise
        if p:
            if username != p["username"]:
                return False
            computed = self._hash(password, str(p["salt"]), int(p.get("iterations", HASH_ITERATIONS)))
            return secrets.compare_digest(computed, str(p["password_hash"]))
        env_user = os.environ.get("ACC_AUTH_USER", DEFAULT_USER)
        env_pass = os.environ.get("ACC_AUTH_PASS", DEFAULT_PASSWORD)
        # As bytes: compare_digest() raises TypeError for text that is not ASCII
        return username == env_user and secrets.compare_digest(password.encode("utf-8"), env_pass.encode("utf-8"))

    def set_password(self, username: str, new_password: str) -> None:
        """Persist a new password (hash + salt) so it survives container updates.
        An interrupted write leaves the old file, and so the old password, in place."""
        salt = secrets.token_hex(16)
        data = {
            "username": username,
            "salt": salt,
            "iterations": HASH_ITERATIONS,
            "password_hash": self._hash(new_password, salt, HASH_ITERATIONS),
        }
        self.auth_file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.auth_file.with_name(f"auth.json.{secrets.token_hex(4)}.tmp")
        try:
            with open(tmp, "w") as f:
                f.write(json.dumps(data, indent=2))
                f.flush()
                os.fsync(f.fileno())
            if self.auth_file.exists():
                shutil.copymode(self.auth_file, tmp)
            os.replace(tmp, self.auth_file)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise

    # ---------- sessions ----------
    def create_session(self, username: str) -> str:
        token = secrets.token_urlsafe(32)
        self._sessions[token] = {"user": username, "expires": time.time() + SESSION_TTL_SECONDS}
        self._prune()
        self._save_sessions()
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
        if token and self._sessions.pop(token, None) is not None:
            self._save_sessions()

    def _prune(self) -> None:
        now = time.time()
        expired = [t for t, s in self._sessions.items() if s["expires"] < now]
        for tok in expired:
            self._sessions.pop(tok, None)
        if expired:
            self._save_sessions()