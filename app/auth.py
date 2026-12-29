"""Session-based authentication for the ACC Manager GUI.

The login is stored in <data>/auth.json, which only the app writes. Without that
file the login is admin / admin, and all a session can do is choose a new
password (AuthMiddleware in main.py). Deleting the file is the way back in when
the password is forgotten.

Only a missing file means admin / admin. When it exists but is damaged, nobody
can sign in until it is deleted: falling back would let the default password in
again. The reason goes to the container log, not to the login page.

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
import threading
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
        # Tokens whose sessions were lost because sessions.json was damaged; None means all of them
        self._lost: set[str] | None = set()
        self._sessions: dict[str, dict] = self._load_sessions()
        if self._lost != set():
            self._save_sessions()  # without the damage
            log.error("The file %s, which remembers who is signed in, was damaged. Sessions ended: %s. Their "
                      "users have to sign in again. The password and the server settings are not affected.",
                      self.sessions_file, "all" if self._lost is None else len(self._lost))
        self._damage_logged = 0.0
        # Held while a session starts or ends and during the first password change, so that
        # nobody gets in with the default password while it is being replaced
        self._lock = threading.RLock()
        # During that change: the one session that will remain
        self._staying: str | None = None
        try:
            self._persisted()
        except AuthFileDamaged:
            self._log_damage()

    # ---------- session persistence ----------
    def _load_sessions(self) -> dict[str, dict]:
        """Load stored sessions, dropping any that have expired or are damaged. Damage only
        means signing in again: it must never stop the app from starting. _lost gets what it cost."""
        try:
            data = json.loads(self.sessions_file.read_text())
        except OSError:  # mostly no file yet
            return {}
        except (ValueError, RecursionError):  # ValueError: not JSON, or not even text
            data = None
        if not isinstance(data, dict):
            self._lost = None
            return {}
        whole = {
            tok: s for tok, s in data.items()
            if isinstance(s, dict) and s.get("user") and isinstance(s["user"], str)
            and isinstance(s.get("expires"), (int, float))
        }
        self._lost = data.keys() - whole.keys()
        now = time.time()
        return {tok: s for tok, s in whole.items() if s["expires"] > now}

    def lost_to_damage(self, token: str | None) -> bool:
        """Did this session end because sessions.json was damaged? After damage to the whole file
        nobody knows which sessions it held, so then it is any token that is not signed in."""
        if not token or token in self._sessions:
            return False
        return self._lost is None or token in self._lost

    def _save_sessions(self) -> None:
        try:
            self._write((self.sessions_file, json.dumps(self._sessions)))
        except OSError:
            pass  # sessions degrade to in-memory only; never block a login

    @staticmethod
    def _write(*files: tuple[Path, str]) -> None:
        """Replace whole files, in this order. All new contents are on the disk before the
        first file is replaced, so a full disk or an interruption leaves the old ones."""
        ready: list[tuple[Path, Path]] = []
        try:
            for path, text in files:
                path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_name(f"{path.name}.{secrets.token_hex(4)}.tmp")
                ready.append((tmp, path))
                with open(tmp, "w") as f:
                    f.write(text)
                    f.flush()
                    os.fsync(f.fileno())
                if path.exists():
                    shutil.copymode(path, tmp)
            for tmp, path in ready:
                os.replace(tmp, path)
        except BaseException:
            for tmp, _ in ready:
                tmp.unlink(missing_ok=True)
            raise

    # ---------- credentials ----------
    def _persisted(self) -> dict | None:
        """Return the stored login, or None if there is no file.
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

    def must_change_password(self) -> bool:
        """Is the login still admin / admin? Asked on every request, so it only looks whether
        there is a file. It must call missing what _persisted() calls missing, and nothing else."""
        try:
            self.auth_file.stat()
        except (FileNotFoundError, NotADirectoryError):
            return True
        except OSError:
            pass
        return False

    def _log_damage(self) -> None:
        log.error("The password file %s cannot be read or is incomplete, so every sign-in is refused. "
                  "Delete the file to reset the login to admin / admin, then sign in and choose a new "
                  "password straight away.", self.auth_file)

    def current_username(self) -> str:
        """The name that can sign in; empty while auth.json is damaged."""
        try:
            p = self._persisted()
        except AuthFileDamaged:
            return ""
        return str(p["username"]) if p else DEFAULT_USER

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
        return username == DEFAULT_USER and password == DEFAULT_PASSWORD

    def _record(self, username: str, password: str) -> str:
        """The content of auth.json for this login: a hash and its salt, not the password."""
        salt = secrets.token_hex(16)
        return json.dumps({
            "username": username,
            "salt": salt,
            "iterations": HASH_ITERATIONS,
            "password_hash": self._hash(password, salt, HASH_ITERATIONS),
        }, indent=2)

    def set_password(self, username: str, new_password: str) -> None:
        """Persist a new password so it survives container updates.
        A failed write leaves the old file, and so the old password, in place."""
        self._write((self.auth_file, self._record(username, new_password)))

    def set_first_password(self, token: str | None, new_password: str) -> str:
        """Replace admin / admin and end every session but this one. Returns
          "changed"   done; the login is admin with the new password
          "repeated"  this password is already in place: the answer to the first try was lost
          "refused"   nothing was changed: the session has ended, or someone was faster
        Raises OSError when a file cannot be written. Nothing has changed then.
        The other sessions stay in memory until both files are written, so that a failure cannot
        lose them. access() keeps them out meanwhile."""
        with self._lock:
            user = self.session_user(token)
            if not user:
                return "refused"
            if not self.must_change_password():
                return "repeated" if self.verify(user, new_password) else "refused"
            # The session may have another name, from a version that read it from the environment
            only = {token: {**self._sessions[token], "user": DEFAULT_USER}}
            self._staying = token
            try:
                # The sessions first: if it stops in between, people have to sign in again. The
                # other way round, sessions that were ended would come back at a restart.
                self._write((self.sessions_file, json.dumps(only)),
                            (self.auth_file, self._record(DEFAULT_USER, new_password)))
                self._sessions = only
                self._lost = set()  # from here on, sessions have ended for another reason
            except BaseException:
                self._save_sessions()  # the others, in case their file was already replaced
                raise
            finally:
                self._staying = None  # only after the others are gone
            return "changed"

    # ---------- sessions ----------
    def sign_in(self, username: str, password: str) -> str | None:
        """The token of a new session, or None for a wrong name or password.
        Raises AuthFileDamaged like verify()."""
        with self._lock:
            return self.create_session(username) if self.verify(username, password) else None

    def create_session(self, username: str) -> str:
        token = secrets.token_urlsafe(32)
        with self._lock:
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

    def access(self, token: str | None) -> tuple[str | None, bool]:
        """The user of this session, or None, and whether the password must be changed first.
        Asked on every request, also while set_first_password() runs, and without waiting for it.
        The order matters. When no change is required, auth.json is in place, so the sessions
        that the change ends are either gone or kept out by _staying. Asked the other way
        round, one of them could still be found just before and get in just after."""
        must_change = self.must_change_password()
        if not must_change and self._staying not in (None, token):
            return None, False
        return self.session_user(token), must_change

    def destroy_session(self, token: str | None) -> None:
        with self._lock:
            if token and self._sessions.pop(token, None) is not None:
                self._save_sessions()

    def _prune(self) -> None:
        now = time.time()
        expired = [t for t, s in self._sessions.items() if s["expires"] < now]
        for tok in expired:
            self._sessions.pop(tok, None)
        if expired:
            self._save_sessions()