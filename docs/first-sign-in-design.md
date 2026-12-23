# First sign-in: technical design

Status: approved by the user on 2026-12-23. Written against commit `c95ec6a` on 2026-12-23. Covers [#75](https://github.com/Crooked-One/matts-acc-manager/issues/75).

It delivers [first-sign-in-ux.md](first-sign-in-ux.md), which is approved and which this document calls "the UX". Texts, states and the requirements UX-1 to UX-14 and R1 to R16 are defined there and are not repeated here. The test plan will be `first-sign-in-test-plan.md`.

## 1. Summary

While `<data>/auth.json` is missing, the login is admin / admin and a session can do three things: open the new page, change the password, sign out. The middleware that already checks for a session checks this too, on every request. The change writes `auth.json`, renames the session to admin and ends all others, in one step under a lock.

What never happens:

- A request other than those three reaches its route while the login is admin / admin.
- A session that the change ended comes back, not even after a restart or a failed write.
- A session that is being ended gets a request through while the change is saved.
- Someone gets a session with admin / admin while that password is being replaced.
- A password reaches a log, an answer or an address.

**Out of scope:** as in the UX, and the version number.

## 2. Decisions

What the user decides is in the UX, section 9. These are all by the design.

| Topic | Decision | Alternative, and why not |
| --- | --- | --- |
| How the app knows | It looks on each request whether `auth.json` is there. About 1 µs | Remember it in memory. Deleting the file would then need a restart, which the UX rules out. Reading the file each time gives the same answer for about 12 µs |
| Missing or damaged | Missing is what `_persisted()` already calls missing: "no such file" and "not a folder". Every other error, such as no permission, means that there is a file | A second definition. If the two differ, a damaged file could open the new page and be overwritten |
| Answer to refused API requests | 401, as without a session | 403. It fits the meaning better, but a tab with the old `app.js` would stay in the app and show errors. On a 401 every version of the page, including `exportPreset()`, opens `/login`, and `/login` leads on to the new page. No page code is needed for UX-9 |
| The change has a route of its own | `POST /api/auth/first-password` | The Account tab's route without a current password. A bug in its condition would let any session set a password without knowing the old one. The Account tab's route is refused while required, like all others |
| Order of the two writes | Both new contents are written to the disk first. Then `sessions.json` is replaced, then `auth.json` | Password first. If the app stops or fails in between, the ended sessions come back at the next restart. With this order, the worst case is that others have to sign in again with admin / admin |
| Tie sessions to the password | No | Store a mark in `auth.json` and in each session, so that one write does both. It closes the remaining gap, but changes both file formats for a case that ends well anyway |
| Session after the change | Keeps its token | A new token. If the answer is lost, the browser has only the old one, and sending the same password again could not open the app (UX-6) |
| The same password sent again | Accepted only with a valid session, and only if it is the stored password. Nothing is written | Remember the last request. It would be lost at a restart |
| Simultaneous requests | One lock in `AuthManager`, also held while signing in. Uvicorn runs one process | A lock for the change only. A sign-in with admin / admin that was checked just before the change would get its session just after it |
| Requests during the change | They do not wait. The middleware asks one question, `access()`: first whether a change is required, then whether this session is the one that stays (`_staying`), then whether it exists. The other sessions leave memory only after both files are written | Remove the other sessions from memory before writing, and put them back after a failure. It needs the same order of questions, now in the middleware. While a change fails, others would briefly count as signed out: they would get the sign-in page, and a Sign Out at that moment would be lost. Asking under the lock would hold up all requests while the disk writes |
| How the page sends | `fetch()` with JSON | A plain form. What was typed would be gone after an error, "Saving…" would need a script anyway, and other pages could send it (4.4) |
| Where signing in leads | Straight to `/new-password` while required | To `/`, which leads there too. A browser may still hold a copy of `/` from before the update and show it without asking. Signing in would then lead back to signing in |
| Wrong Current Password | 403 instead of 401 | Leave 401 and make an exception in `api()`. Tabs with the old `app.js` would still jump |
| Password file cannot be read or written | 500 with the generic text, for both routes | Today's 409 with a longer text. The UX replaces it |

## 3. Data

`auth.json` and `sessions.json` keep their format, so going back to an older version works. `sessions.json` is now replaced as a whole, as `auth.json` already was, because a disk that is full in the middle of writing must not end sessions.

| Request | Body |
| --- | --- |
| `POST /api/auth/first-password` | `new_password`, `confirm_password` |

| Situation | Status | Answer | The page |
| --- | --- | --- | --- |
| Changed, or the same password again from a valid session | 200 | `{"ok": true}` | Opens `/` |
| A rule is broken | 422 | `detail` is the text of UX 5.1 | Shows it |
| Someone was faster, with another password | 409 | `detail` | Opens `/login?unchanged=1` |
| No session, or it has ended | 401 | `Not authenticated` | Opens `/login?unchanged=1` |
| A file cannot be written, or `auth.json` became damaged | 500 | `detail` is the generic text | Shows the generic text |
| Anything else, or no answer | | | Shows the generic text |

The rules are checked before the rest, so a second window with two different entries first hears that they differ.

`POST /api/auth/password` (Account tab): 403 for a wrong current password, then 422 for the rules, 500 as above. The rest is as before.

| Page | Signed out | Signed in, required | Signed in, not required |
| --- | --- | --- | --- |
| `/login` | Sign-in page | To `/new-password` | Sign-in page, as today |
| `/new-password` | To `/login` | New page | To `/` |
| Any other page, also `/docs` and unknown ones | To `/login` | To `/new-password` | As today |
| `/api/…` | 401 | 401, except the change | As today |
| `/static/…` | Served | Served | Served |

## 4. Backend

Apply the code of sections 4 to 6 with `python3 docs/qa_run.py apply docs/first-sign-in-design.md`.

### 4.1 `app/auth.py`

`must_change_password()` is asked on each request. `set_first_password()` is the change. `access()` is what the middleware asks on each request, also during the change. `sign_in()` checks the password and starts the session as one step. `_write()` replaces the code that `set_password()` had for itself.

```python file=app/auth.py
<<<<<<<
Credentials resolve in this order:
  1. A persisted override file (<data>/auth.json) — created when the user
     changes their password from the in-app Account tab. Takes precedence so
     the change survives container updates.
  2. Environment variables ACC_AUTH_USER / ACC_AUTH_PASS (default admin/admin).

Only a missing override file leads to step 2. When it exists but is damaged,
nobody can sign in until it is deleted: falling back would let the default
password in again. The reason goes to the container log, not to the login page.
=======
The login is stored in <data>/auth.json, which only the app writes. Without that
file the login is admin / admin, and all a session can do is choose a new
password (AuthMiddleware in main.py). Deleting the file is the way back in when
the password is forgotten.

Only a missing file means admin / admin. When it exists but is damaged, nobody
can sign in until it is deleted: falling back would let the default password in
again. The reason goes to the container log, not to the login page.
>>>>>>>
<<<<<<<
import shutil
=======
import shutil
import threading
>>>>>>>
<<<<<<<
        self._damage_logged = 0.0
=======
        self._damage_logged = 0.0
        # Held while a session starts or ends and during the first password change, so that
        # nobody gets in with the default password while it is being replaced
        self._lock = threading.RLock()
        # During that change: the one session that will remain
        self._staying: str | None = None
>>>>>>>
<<<<<<<
            self.sessions_file.parent.mkdir(parents=True, exist_ok=True)
            self.sessions_file.write_text(json.dumps(self._sessions))
        except OSError:
            pass  # sessions degrade to in-memory only; never block a login

    # ---------- credentials ----------
    def _persisted(self) -> dict | None:
        """Return the persisted override record, or None if there is no file.
=======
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
>>>>>>>
<<<<<<<
    def _log_damage(self) -> None:
        log.error("The password file %s cannot be read or is incomplete, so every sign-in is refused. "
                  "Delete the file to reset the login to ACC_AUTH_USER / ACC_AUTH_PASS "
                  "(admin / admin if they are not set).", self.auth_file)
=======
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
>>>>>>>
<<<<<<<
        if p:
            return str(p["username"])
        return os.environ.get("ACC_AUTH_USER", DEFAULT_USER)
=======
        return str(p["username"]) if p else DEFAULT_USER
>>>>>>>
<<<<<<<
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
=======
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
>>>>>>>
<<<<<<<
    def destroy_session(self, token: str | None) -> None:
=======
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
>>>>>>>
<<<<<<<
        if token and self._sessions.pop(token, None) is not None:
            self._save_sessions()
=======
        with self._lock:
            if token and self._sessions.pop(token, None) is not None:
                self._save_sessions()
>>>>>>>
```

If the second replace in `set_first_password()` fails, `_save_sessions()` puts the other sessions back into the file. In memory they were never gone, under their own names, the submitting one included. Should that fail as well, they are gone after the next restart, and people sign in again with admin / admin.

What a request gets while the change runs. The submitting session is A, any other is B:

| Moment | `access()` | A | B |
| --- | --- | --- | --- |
| Until `auth.json` is replaced | Change required | Only the three paths | Only the three paths |
| `auth.json` replaced, sessions still in memory | Not required, `_staying` is A | The app | Refused, as signed out |
| Sessions replaced, `_staying` cleared | Not required | The app | Refused, as signed out |
| After a failure at any step | Change required | As before the change | As before the change |

A sign-in, a sign-out or a second change waits for the lock. After a failure it then goes on as if there had been no first change.

### 4.2 `app/main.py`

```python file=app/main.py
<<<<<<<
import os
from collections.abc import Callable
=======
import logging
import os
from collections.abc import Callable, Iterator
from contextlib import contextmanager
>>>>>>>
<<<<<<<
from .auth import AuthFileDamaged, AuthManager, COOKIE_NAME, SESSION_TTL_SECONDS
=======
from .auth import (
    COOKIE_NAME, DEFAULT_PASSWORD, DEFAULT_USER, SESSION_TTL_SECONDS, AuthFileDamaged, AuthManager,
)
>>>>>>>
<<<<<<<
LOGIN_MAX_BYTES = 8192
=======
LOGIN_MAX_BYTES = 8192

MIN_PASSWORD_LEN = 4
# The answer to every failure that is not about the password itself. The reason goes to the
# container log. new-password.html and app.js use the same text when no answer arrives.
SOMETHING_WRONG = "Something went wrong. Please try again, or check the container log."

# uvicorn's own logger, so that messages show in the container log
log = logging.getLogger("uvicorn.error")
>>>>>>>
<<<<<<<
    revalidation is a cheap 304 when nothing changed)."""

    async def dispatch(self, request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/static/"):
=======
    revalidation is a cheap 304 when nothing changed). The pages too: from its own
    copy a browser would not learn that it now has to go to another page."""

    async def dispatch(self, request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/static/") or request.url.path in ("/", "/login"):
>>>>>>>
<<<<<<<
_PUBLIC_PREFIXES = ("/static/",)
=======
_PUBLIC_PREFIXES = ("/static/",)
# All that a session can do while the login is still admin / admin
_FIRST_PASSWORD_PATHS = {"/new-password", "/api/auth/first-password", "/logout"}
>>>>>>>
<<<<<<<
    requests are redirected to the sign-in page; API requests get a 401."""
=======
    requests are redirected to the sign-in page; API requests get a 401.
    While the login is still admin / admin, a session leads only to the page
    that asks for a new password. API requests get a 401 here too: every version
    of the page answers that by opening /login, which leads on to the new page."""
>>>>>>>
<<<<<<<
        if auth.session_user(request.cookies.get(COOKIE_NAME)):
            return await call_next(request)
        if path.startswith("/api/"):
            return JSONResponse({"detail": "Not authenticated"}, status_code=401)
        return RedirectResponse("/login", status_code=303)
=======
        user, must_change = auth.access(request.cookies.get(COOKIE_NAME))
        if not user:
            detail, page = "Not authenticated", "/login"
        elif must_change and path not in _FIRST_PASSWORD_PATHS:
            detail, page = "The default password must be changed first", "/new-password"
        else:
            return await call_next(request)
        if path.startswith("/api/"):
            return JSONResponse({"detail": detail}, status_code=401)
        return RedirectResponse(page, status_code=303)
>>>>>>>
<<<<<<<

MAX_PROBLEMS = 50  # sent in one answer; "count" gives the total
=======

class FirstPassword(BaseModel):
    new_password: str
    confirm_password: str


MAX_PROBLEMS = 50  # sent in one answer; "count" gives the total
>>>>>>>
<<<<<<<
def login_page():
=======
def login_page(request: Request):
    if auth.must_change_password() and auth.session_user(request.cookies.get(COOKIE_NAME)):
        return RedirectResponse("/new-password", status_code=303)
>>>>>>>
<<<<<<<
        verified = auth.verify(username, password)
    except AuthFileDamaged:
        verified = False  # the reason is in the container log; a stranger gets the usual answer
    if verified:
        token = auth.create_session(username)
        activity.record("signed in", user=username)
        resp = RedirectResponse("/", status_code=303)
=======
        token = auth.sign_in(username, password)
    except AuthFileDamaged:
        token = None  # the reason is in the container log; a stranger gets the usual answer
    if token:
        activity.record("signed in", user=username)
        # Straight to the new page: a browser may still have a copy of "/" from an older version
        resp = RedirectResponse("/new-password" if auth.must_change_password() else "/", status_code=303)
>>>>>>>
<<<<<<<

@app.post("/api/auth/password")
=======

def _check_new_password(new: str, confirm: str, default_refused: str) -> None:
    """The rules for a new password. 422 with the first one that is broken."""
    if new != confirm:
        raise HTTPException(422, "New password and confirmation do not match")
    if len(new) < MIN_PASSWORD_LEN:
        raise HTTPException(422, f"New password must be at least {MIN_PASSWORD_LEN} characters")
    if new == DEFAULT_PASSWORD:
        raise HTTPException(422, default_refused)


@contextmanager
def _password_failures() -> Iterator[None]:
    """Turn a failure to read or write the password into the generic answer, with the reason
    in the container log. An OSError names a file and a cause, never what was being written."""
    try:
        yield
    except AuthFileDamaged as e:  # verify() has logged it
        raise HTTPException(500, SOMETHING_WRONG) from e
    except OSError as e:
        log.error("The password was not changed, because a file in %s could not be written: %s",
                  auth.auth_file.parent, e)
        raise HTTPException(500, SOMETHING_WRONG) from e


@app.get("/new-password")
def new_password_page():
    """Asks for a new password while the login is still admin / admin. Never stored by the
    browser, so that Back asks the server again and gets the app instead of an old form."""
    if not auth.must_change_password():
        return RedirectResponse("/", status_code=303)
    return FileResponse(STATIC / "new-password.html", headers={"Cache-Control": "no-store"})


@app.post("/api/auth/first-password")
def first_password(body: FirstPassword, request: Request):
    """Replace admin / admin. Does not ask for the current password: everyone knows it."""
    _check_new_password(body.new_password, body.confirm_password,
                        "New password must be different from the current one")
    with _password_failures():
        outcome = auth.set_first_password(request.cookies.get(COOKIE_NAME), body.new_password)
    if outcome == "refused":
        raise HTTPException(409, "The password was not changed")
    if outcome == "changed":
        activity.record("changed account password", user=DEFAULT_USER)
    return {"ok": True}


@app.post("/api/auth/password")
>>>>>>>
<<<<<<<
    try:
        verified = auth.verify(user, body.current_password)
    except AuthFileDamaged:
        raise HTTPException(409, "The password file auth.json cannot be read. Delete it from the data folder "
                                 "to reset the login, then change the password again.")
    if not verified:
        raise HTTPException(401, "Current password is incorrect")
    if body.new_password != body.confirm_password:
        raise HTTPException(422, "New password and confirmation do not match")
    if len(body.new_password) < 4:
        raise HTTPException(422, "New password must be at least 4 characters")
    auth.set_password(user, body.new_password)
=======
    with _password_failures():
        if not auth.verify(user, body.current_password):
            raise HTTPException(403, "Current password is incorrect")  # not 401: the page takes that as signed out
        _check_new_password(body.new_password, body.confirm_password, "The default password cannot be used")
        auth.set_password(user, body.new_password)
>>>>>>>
```

### 4.3 The container log

| Failure | Log line | How often |
| --- | --- | --- |
| A file cannot be written | "The password was not changed, because a file in *folder* could not be written: *system error*" | Every time. Only signed-in users can cause it |
| `auth.json` is damaged | The text of UX 5.6 | At the start, then at most every 10 minutes, for sign-ins and changes together, as today (R10) |
| Any other error in the server | Uvicorn's own report, as today. The page shows the generic text | Every time |

A system error names a cause and sometimes a file. The password is never part of it: it is hashed before a file is opened, and only the hash is written.

### 4.4 Requests from other sites

- `SameSite=Lax` keeps the cookie out of every `POST` from another site.
- It does not help against another page on the same host with another port, such as a second container: to a browser that is the same site. Such a page cannot send `application/json` without asking first, and the app does not allow it. A body with any other type, or with none, gets 422. `test_only_json_is_accepted` covers this.
- Signing in from another site is possible, as today, but not the change that would have to follow.

**Traps**

- `main.auth` and everything that uses it must keep `auth.json` missing and damaged apart. Never use `exists()` for this: it answers "no" to errors that mean "damaged".
- `log.exception()` or `%r` of a request body would put a password into the log. Log the `OSError` only.
- In `access()`, ask whether a change is required before anything about the session. In `set_first_password()`, set `_staying` before the write and clear it after the sessions are replaced. Any other order lets an ended session in for a moment. A route that only `session_user()` protects would have the same gap, so leave that to the middleware.
- 401 means "not signed in" to `app.js`. No route may use it for anything else.
- The page is also served as `/static/new-password.html`, like the other two pages. The form does nothing there that it would not do at its own address, since the server decides.

## 5. Frontend

### 5.1 New page

```html file=app/static/new-password.html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Choose a new password — Matt's ACC Manager</title>
<link rel="icon" type="image/svg+xml" href="/static/favicon.svg">
<link rel="stylesheet" href="/static/styles.css">
</head>
<body class="login-body">
<main class="login-wrap">
  <!-- method="post" and no names: should the script not run, no password ends up in the address -->
  <form class="login-card" id="form" method="post">
    <div class="login-brand">
      <svg viewBox="0 0 128 128" width="48" height="48" aria-hidden="true">
        <defs><pattern id="chknew" width="16" height="16" patternUnits="userSpaceOnUse">
          <rect width="8" height="8" fill="#e6e9ec"/><rect x="8" width="8" height="8" fill="#3a4653"/>
          <rect y="8" width="8" height="8" fill="#3a4653"/><rect x="8" y="8" width="8" height="8" fill="#e6e9ec"/>
        </pattern></defs>
        <rect width="128" height="128" rx="26" fill="#141a21"/>
        <rect x="16" y="18" width="96" height="16" fill="url(#chknew)"/>
        <text x="64" y="80" font-family="Arial" font-size="34" font-weight="800" fill="#e6e9ec" text-anchor="middle">ACC</text>
        <rect x="44" y="90" width="40" height="4" rx="2" fill="#ce4732"/>
      </svg>
      <div><strong>Matt's ACC Manager</strong><span>Assetto Corsa Competizione</span></div>
    </div>

    <div>
      <h1>Choose a new password</h1>
      <p class="muted login-sub">The default password must be changed before you can continue.</p>
    </div>

    <!-- For password managers: which login the new password belongs to -->
    <input type="text" class="hidden" autocomplete="username" value="admin" readonly>
    <div class="field">
      <label for="new">New Password</label>
      <input type="password" id="new" autocomplete="new-password" aria-describedby="new-hint" autofocus required>
      <span class="hint" id="new-hint">At least 4 characters</span>
    </div>
    <div class="field">
      <label for="confirm">Confirm New Password</label>
      <input type="password" id="confirm" autocomplete="new-password" required>
    </div>

    <div class="login-error hidden" id="error" role="alert"></div>

    <button type="submit" class="primary login-btn" id="save">Change Password</button>
    <button type="button" class="login-btn" id="sign-out">Sign Out</button>
  </form>
</main>
<script>
  const byId = (id) => document.getElementById(id);
  const [form, first, second, error, save, signOut] = ["form", "new", "confirm", "error", "save", "sign-out"].map(byId);

  function busy(on) {
    save.disabled = signOut.disabled = on;
    save.textContent = on ? "Saving…" : "Change Password";
  }

  function fail(message, focus) {
    busy(false);
    error.textContent = message;
    error.classList.remove("hidden");
    focus.focus();
  }

  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    if (save.disabled) return;
    busy(true);
    error.classList.add("hidden");
    error.textContent = ""; // so that a screen reader reads the same message again
    const sent = { new_password: first.value, confirm_password: second.value };
    let status = 0, detail = "";
    try {
      const r = await fetch("/api/auth/first-password", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(sent),
      });
      status = r.status;
      if (status === 422) detail = (await r.json()).detail;
    } catch (e) { /* no answer, or one that cannot be read */ }
    // replace(): Back must not lead here again. The buttons stay disabled until the next page opens.
    if (status === 200) location.replace("/");
    else if (status === 401 || status === 409) location.replace("/login?unchanged=1"); // signed out, or someone was faster
    else if (status === 422 && typeof detail === "string" && detail) fail(detail, sent.new_password === sent.confirm_password ? first : second);
    else fail("Something went wrong. Please try again, or check the container log.", save);
  });

  signOut.addEventListener("click", () => { location.href = "/logout"; });

  /* Back can show the page as it was left, without asking the server. */
  window.addEventListener("pageshow", (ev) => { if (ev.persisted) location.reload(); });
</script>
</body>
</html>
```

- **Focus after an error:** the server's text is shown as it is. The page only decides that "the two differ" leads to the second field, by comparing what it sent.
- **Password managers:** the hidden text field with "admin" tells them the username. It must stay `type="text"`, because they ignore `type="hidden"`.
- **Back:** three things work together. `location.replace()` takes the page out of the history. `no-store` makes the browser ask the server, which leads to the app. `pageshow` covers browsers that bring back a page from memory without asking. If a form is still open elsewhere, the server refuses it.

### 5.2 Sign-in page, styles and Account tab

```html file=app/static/login.html
<<<<<<<
    <p class="login-hint muted">First time here? Use <strong>admin</strong> / <strong>admin</strong> — you can change it later in the Account tab.</p>
  </form>
</main>
<script>
  /* Show the error banner when the server bounces back with ?error=1 */
  if (new URLSearchParams(location.search).has("error")) {
    document.getElementById("login-error").classList.remove("hidden");
  }
=======
    <p class="login-hint muted">First time here, or was the login reset? Use <strong>admin</strong> / <strong>admin</strong>, then choose a new password.</p>
  </form>
</main>
<script>
  /* Show the error banner when the server bounces back with ?error=1, or when
     new-password.html sends the user here because its change did not count. */
  const query = new URLSearchParams(location.search);
  const banner = document.getElementById("login-error");
  if (query.has("unchanged")) banner.textContent = "Your password was not changed. Please sign in again.";
  if (query.has("error") || query.has("unchanged")) banner.classList.remove("hidden");
>>>>>>>
```

```css file=app/static/styles.css
<<<<<<<
.field input[type="text"], .field input[type="number"], .field select, .field textarea {
=======
.field input[type="text"], .field input[type="password"], .field input[type="number"], .field select, .field textarea {
>>>>>>>
<<<<<<<
.login-btn { width: 100%; padding: 11px; font-size: .95rem; margin-top: 2px; }
=======
.login-btn { width: 100%; padding: 11px; font-size: .95rem; margin-top: 2px; }
.login-card button:disabled { opacity: .5; cursor: not-allowed; }
>>>>>>>
<<<<<<<
  .field input[type="text"], .field input[type="number"], .field select, .field textarea,
  table.editor input, table.editor select { font-size: 1rem; }
  /* Wide editor tables get a minimum width and scroll inside main */
  table.editor { min-width: 520px; }
=======
  .field input[type="text"], .field input[type="password"], .field input[type="number"], .field select, .field textarea,
  table.editor input, table.editor select { font-size: 1rem; }
  /* Wide editor tables get a minimum width and scroll inside main */
  table.editor { min-width: 520px; }
  .login-card button { min-height: 44px; }
>>>>>>>
```

```js file=app/static/app.js
<<<<<<<
      state.textContent = "⚠ " + e.message;
      toast("Password change failed: " + e.message, "err");
=======
      // Without an answer, or with one that a proxy made up, there is no message for the user.
      const known = e.status < 500 && e.message !== `HTTP ${e.status}`;
      const msg = known ? e.message : "Something went wrong. Please try again, or check the container log.";
      state.textContent = "⚠ " + msg;
      toast("Password change failed: " + msg, "err");
>>>>>>>
```

An answer with a status but no text of its own, such as a proxy's 403, reaches this code as "HTTP 403". It gets the generic text too, whatever the status.

`.login-card button` also makes the sign-in button 44px high on a phone. It is slightly lower today.

### 5.3 Tabs that were open before

| Tab | What happens at its next request |
| --- | --- |
| Any `api()` call, also in the old `app.js` | 401, `/login`, `/new-password` |
| Export, which calls `fetch()` itself | The same: it has its own check for 401 |
| An answer that `app.js` catches, such as `loadAccount()` | `api()` has already left the page |
| The browser has a copy of the old `/login` | It shows the sign-in page. Signing in leads to the new page. The UX allows this |
| Old Account tab, not required, wrong current password | The message appears, because the server no longer answers 401 |

From now on `/` and `/login` are sent with `no-cache`, so later versions do not have this problem. `NoCacheStatic` does that for the files already.

## 6. Tests

### 6.1 Python tests

`test_auth.py` now stores a password before each test, because the variables are gone. `FirstPasswordTest` is new and starts without one. The two other files need a stored password for their sessions.

```python file=test_auth.py
<<<<<<<
import tempfile
=======
import tempfile
import threading
>>>>>>>
<<<<<<<
from app.auth import COOKIE_NAME, SESSION_TTL_SECONDS, AuthManager  # noqa: E402
=======
from app.auth import COOKIE_NAME, SESSION_TTL_SECONDS, AuthFileDamaged, AuthManager  # noqa: E402
>>>>>>>
<<<<<<<


class AuthTest(unittest.TestCase):
=======
SOMETHING_WRONG = "Something went wrong. Please try again, or check the container log."


class AuthTestCase(unittest.TestCase):
    """Starts each test with the login USER / PASSWORD, and nobody signed in."""

>>>>>>>
<<<<<<<
        for patch in (mock.patch.dict(os.environ, ACC_AUTH_USER=USER, ACC_AUTH_PASS=PASSWORD),
                      mock.patch.object(main, "auth", AuthManager(self.dir)),
                      mock.patch.object(main, "activity", ActivityLog(self.dir))):
            patch.start()
            self.addCleanup(patch.stop)
=======
        for patch in (mock.patch.object(main, "auth", AuthManager(self.dir)),
                      mock.patch.object(main, "activity", ActivityLog(self.dir))):
            patch.start()
            self.addCleanup(patch.stop)
        main.auth.set_password(USER, PASSWORD)
>>>>>>>
<<<<<<<
    def assert_signed_in(self, r):
        self.assertEqual((r.status_code, r.headers["location"]), (303, "/"))
=======
    def assert_signed_in(self, r, page="/"):
        self.assertEqual((r.status_code, r.headers["location"]), (303, page))
>>>>>>>
<<<<<<<

    # ---------- what needs a session ----------
=======

    def files(self):
        """What the folder holds, without the manager log."""
        return {p.name: p.read_bytes() for p in self.dir.iterdir() if p.is_file()}


class AuthTest(AuthTestCase):
    # ---------- what needs a session ----------
>>>>>>>
<<<<<<<
    def test_admin_admin_is_the_default(self):
        del os.environ["ACC_AUTH_USER"], os.environ["ACC_AUTH_PASS"]
        self.assert_refused(self.sign_in())
        self.assert_signed_in(self.sign_in("admin", "admin"))
        self.assertEqual(main.auth.current_username(), "admin")

    def test_a_wrong_password_with_an_accent_is_refused(self):
        self.assert_refused(self.sign_in("pässword"))

    def test_the_password_from_the_environment_may_have_an_accent(self):
        os.environ["ACC_AUTH_PASS"] = "pässword"
        for wrong in ("password", "pàssword"):
            self.assert_refused(self.sign_in(wrong))
        self.assert_signed_in(self.sign_in("pässword"))
        self.assertEqual(self.change(current="pàssword").status_code, 401)
        self.assertEqual(self.change(current="pässword").status_code, 200)
=======
    def test_a_wrong_password_with_an_accent_is_refused(self):
        self.assert_refused(self.sign_in("pässword"))
>>>>>>>
<<<<<<<
        self.assertEqual(self.change(current=PASSWORD, new="third-pass").status_code, 401)
        self.assertEqual(self.change(current=NEW, new="third-pass").status_code, 200)
        self.assert_signed_in(self.sign_in("third-pass", client=self.new_client()))

    def test_a_changed_password_wins_over_the_environment(self):
        self.sign_in()
        self.change()
        os.environ.update(ACC_AUTH_USER="other", ACC_AUTH_PASS="from-env")
        self.restart()
        self.assertEqual(main.auth.current_username(), USER)
        self.assert_refused(self.sign_in("from-env", "other", self.new_client()))
        self.assert_signed_in(self.sign_in(NEW, client=self.new_client()))
=======
        self.assertEqual(self.change(current=PASSWORD, new="third-pass").status_code, 403)
        self.assertEqual(self.change(current=NEW, new="third-pass").status_code, 200)
        self.assert_signed_in(self.sign_in("third-pass", client=self.new_client()))

    def test_a_change_leaves_other_sessions_alone(self):
        other = self.new_client()
        self.sign_in()
        self.sign_in(client=other)
        self.change()
        self.restart()
        self.assertEqual((self.me(), self.me(other)), (USER, USER))

    def test_an_installation_that_already_stored_admin_admin_is_left_alone(self):
        main.auth.set_password("admin", "admin")
        self.assert_signed_in(self.sign_in("admin", "admin"))
        self.assertEqual(self.me(), "admin")
>>>>>>>
<<<<<<<
        for status, detail, sent in (
            (401, "Current password is incorrect", {"current": "wrong"}),
            (401, "Current password is incorrect", {"current": "wrong", "new": "abc", "confirm": "x"}),
            (422, "New password and confirmation do not match", {"confirm": NEW + "x"}),
=======
        before = self.files()
        for status, detail, sent in (
            (403, "Current password is incorrect", {"current": "wrong"}),  # 401 would lead to the login page
            (403, "Current password is incorrect", {"current": "wrong", "new": "abc", "confirm": "x"}),
            (422, "New password and confirmation do not match", {"confirm": NEW + "x"}),
            (422, "New password and confirmation do not match", {"new": "admin", "confirm": "x"}),
            (422, "The default password cannot be used", {"new": "admin"}),
>>>>>>>
<<<<<<<
                self.assertFalse((self.dir / "auth.json").exists())
        self.assertEqual(self.log(), [f"{USER} | signed in"])
        self.assertEqual(self.change(new="abcd").status_code, 200)  # the shortest one allowed
=======
                self.assertEqual(self.files(), before)
        self.assertEqual(self.log(), [f"{USER} | signed in"])
        self.assertEqual(self.change(new="abcd").status_code, 200)  # the shortest one allowed
        for new in ("abcd", "Admin", "admin "):  # the current one again, and what only looks like the default
            self.assertEqual(self.change(current="abcd", new=new).status_code, 200, new)
            self.assertEqual(self.change(current=new, new="abcd").status_code, 200, new)
>>>>>>>
<<<<<<<
    def test_the_password_cannot_be_changed_without_a_session(self):
=======
    def test_the_password_cannot_be_changed_without_a_session(self):
        before = self.files()
>>>>>>>
<<<<<<<
        self.assertEqual((caught.exception.status_code, caught.exception.detail), (401, "Not authenticated"))
        self.assertFalse((self.dir / "auth.json").exists())
=======
        self.assertEqual((caught.exception.status_code, caught.exception.detail), (401, "Not authenticated"))
        self.assertEqual(self.files(), before)
>>>>>>>
<<<<<<<
    def test_signing_in_works_when_the_folder_cannot_be_written(self):
        (self.dir / "a-file").write_text("")
        main.auth = AuthManager(self.dir / "a-file")
        self.assert_signed_in(self.sign_in())
        self.assertEqual(self.me(), USER)
=======
    def test_signing_in_works_when_sessions_cannot_be_stored(self):
        with mock.patch("app.auth.open", side_effect=OSError("read-only"), create=True):
            self.assert_signed_in(self.sign_in())
        self.assertEqual(self.me(), USER)
        self.assertEqual(list(self.files()), ["auth.json"])
>>>>>>>
<<<<<<<
                    for password in (PASSWORD, NEW, "admin"):
                        self.assert_refused(self.sign_in(password, client=self.new_client()))
                self.assertEqual(main.auth.current_username(), "")
                self.assertEqual(path.read_bytes(), content)
        path.unlink()
        self.assert_signed_in(self.sign_in())  # deleting the file is the way back in

    def test_a_password_file_that_cannot_be_opened_refuses_every_sign_in(self):
        (self.dir / "auth.json").mkdir()
        with self.assertLogs("uvicorn.error", "ERROR"):
            self.assert_refused(self.sign_in())
=======
                    for user, password in ((USER, PASSWORD), (USER, NEW), ("admin", "admin")):
                        self.assert_refused(self.sign_in(password, user, self.new_client()))
                self.assertEqual(main.auth.current_username(), "")
                self.assertEqual(path.read_bytes(), content)
        path.unlink()  # deleting the file is the way back in
        self.assert_signed_in(self.sign_in("admin", "admin"), "/new-password")

    def test_a_password_file_that_cannot_be_opened_refuses_every_sign_in(self):
        self.sign_in()
        (self.dir / "auth.json").unlink()
        (self.dir / "auth.json").mkdir()
        with self.assertLogs("uvicorn.error", "ERROR"):
            self.assert_refused(self.sign_in("admin", "admin", self.new_client()))
        self.assertEqual(self.me(), USER)  # who is signed in keeps working, and is not asked for a password

    def test_only_a_missing_password_file_means_the_default_login(self):
        for error, missing in ((FileNotFoundError, True), (NotADirectoryError, True),
                               (PermissionError, False), (OSError, False)):
            with self.subTest(error), mock.patch.object(Path, "stat", side_effect=error), \
                    mock.patch.object(Path, "read_text", side_effect=error):
                self.assertEqual(main.auth.must_change_password(), missing)
                try:
                    self.assertEqual((main.auth._persisted(), missing), (None, True))
                except AuthFileDamaged:
                    self.assertFalse(missing)
>>>>>>>
<<<<<<<
            self.assertIn("Delete the file", logged.output[0])
            self.assertNotIn("secret", logged.output[0])

    def test_a_password_change_says_that_the_password_file_is_damaged(self):
        self.sign_in()
        (self.dir / "auth.json").write_text("{")
        with self.assertLogs("uvicorn.error", "ERROR"):
            r = self.change()
        self.assertEqual(r.status_code, 409)
        self.assertIn("auth.json cannot be read", r.json()["detail"])
=======
            self.assertIn("Delete the file to reset the login to admin / admin", logged.output[0])
            self.assertNotIn("secret", logged.output[0])

    def test_a_password_change_that_fails_says_so_and_logs_the_reason(self):
        self.sign_in()
        before = self.files()
        with mock.patch("app.auth.os.fsync", side_effect=OSError(28, "No space left on device")), \
                self.assertLogs("uvicorn.error", "ERROR") as logged:
            r = self.change()
        self.assertEqual((r.status_code, r.json()), (500, {"detail": SOMETHING_WRONG}))
        self.assertIn("No space left on device", logged.output[0])
        self.assertEqual(self.files(), before)

        (self.dir / "auth.json").write_text("{")
        with self.assertLogs("uvicorn.error", "ERROR") as logged:
            r = self.change()
        self.assertEqual((r.status_code, r.json()), (500, {"detail": SOMETHING_WRONG}))
        self.assertIn("cannot be read or is incomplete", logged.output[0])
>>>>>>>
<<<<<<<

if __name__ == "__main__":
=======

class Untouched:
    """In place of a part of the app that must not be used."""

    def __getattr__(self, name):
        raise AssertionError(f"{name} was used")


class FirstPasswordTest(AuthTestCase):
    """Without auth.json the login is admin / admin, and a session can only change that."""

    def setUp(self):
        super().setUp()
        (self.dir / "auth.json").unlink()
        self.assert_signed_in(self.sign_in("admin", "admin"), "/new-password")

    def first(self, new=NEW, confirm=None, client=None):
        return (client or self.client).post("/api/auth/first-password", json={
            "new_password": new, "confirm_password": new if confirm is None else confirm})

    def signed_in_as(self, name):
        client = self.new_client()
        client.cookies.set(COOKIE_NAME, main.auth.create_session(name))
        return client

    def assert_still_required(self, *clients):
        """Now and after a restart: nothing was stored, and every session leads to the new page."""
        for _ in range(2):
            self.assertFalse((self.dir / "auth.json").exists())
            for client in clients or [self.client]:
                self.assertEqual(client.get("/").headers["location"], "/new-password")
            self.assert_signed_in(self.sign_in("admin", "admin", self.new_client()), "/new-password")
            self.restart()

    # ---------- what is refused ----------
    def test_every_route_but_three_is_refused_and_does_nothing(self):
        parts = ("store", "live", "presets", "docker", "api", "activity")
        before, seen = self.files(), set()
        with mock.patch.multiple(main, **{name: Untouched() for name in parts}):
            for route in main.app.routes:
                path = re.sub(r"\{.*?\}", "event", route.path)
                if path in ("/login", "/static"):  # open to everyone
                    continue
                for method in getattr(route, "methods", None) or ["GET"]:
                    if (method, path) in (("GET", "/new-password"), ("POST", "/api/auth/first-password"),
                                          ("GET", "/logout")):
                        continue
                    seen.add((method, path))
                    with self.subTest(method=method, path=path):
                        r = self.client.request(method, path, json={"action": "restart", "data": {}})
                        if path.startswith("/api/"):
                            self.assertEqual(r.status_code, 401)
                            self.assertEqual(r.json(), {"detail": "The default password must be changed first"})
                        else:
                            self.assertEqual((r.status_code, r.headers["location"]), (303, "/new-password"))
        for route in (("GET", "/"), ("GET", "/api/config/event"), ("PUT", "/api/config/event/save"),
                      ("POST", "/api/docker"), ("POST", "/api/auth/password"), ("GET", "/openapi.json")):
            self.assertIn(route, seen)  # the loop did not pass by what matters
        self.assertEqual(self.files(), before)

    def test_where_each_page_leads(self):
        out = self.new_client()
        r = self.client.get("/new-password")
        self.assertEqual((r.status_code, r.headers["cache-control"]), (200, "no-store"))
        for client, path, to in ((self.client, "/login", "/new-password"), (self.client, "/nothing", "/new-password"),
                                 (out, "/", "/login"), (out, "/new-password", "/login")):
            r = client.get(path)
            self.assertEqual((r.status_code, r.headers["location"]), (303, to), path)
        self.first()
        self.assertEqual(self.client.get("/new-password").headers["location"], "/")
        self.assertEqual(out.get("/new-password").headers["location"], "/login")
        for path in ("/", "/login"):  # asked again each time, or a browser would show an old copy
            r = self.client.get(path)
            self.assertEqual((r.status_code, r.headers["cache-control"]), (200, "no-cache"), path)

    def test_signing_out_changes_nothing(self):
        self.assertEqual(self.client.get("/logout").headers["location"], "/login")
        self.assertIsNone(self.me())
        self.sign_in("admin", "admin")
        self.assert_still_required()

    def test_the_environment_has_no_effect(self):
        with mock.patch.dict(os.environ, ACC_AUTH_USER=USER, ACC_AUTH_PASS=PASSWORD):
            self.restart()
            self.assert_refused(self.sign_in(client=self.new_client()))
            self.assert_still_required()
            self.first()
            self.assert_refused(self.sign_in(client=self.new_client()))
            self.assert_signed_in(self.sign_in(NEW, "admin", self.new_client()))

    # ---------- the change ----------
    def test_the_change_opens_the_app_for_this_session_only(self):
        other = self.signed_in_as("admin")
        r = self.first()
        self.assertEqual((r.status_code, r.json()), (200, {"ok": True}))
        for _ in range(2):  # at once and after a restart
            self.assertEqual((self.me(), self.me(other)), ("admin", None))
            self.assertEqual(self.client.get("/").status_code, 200)
            self.assertEqual(other.get("/").headers["location"], "/login")
            self.assertEqual(list(self.stored()), [self.client.cookies[COOKIE_NAME]])
            self.assert_refused(self.sign_in("admin", "admin", self.new_client()))
            self.restart()
        self.assert_signed_in(self.sign_in(NEW, "admin", self.new_client()))
        self.assertEqual(self.log()[:2], ["admin | signed in", "admin | changed account password"])

        (self.dir / "auth.json").unlink()  # the password was forgotten: asked again, without a restart
        self.assert_still_required()

    def test_a_session_with_an_old_name_becomes_admin(self):
        self.client = self.signed_in_as(USER)
        self.assertEqual(self.first().status_code, 200)
        for _ in range(2):
            self.assertEqual(self.me(), "admin")
            self.restart()
        self.assertEqual(self.log()[-1], "admin | changed account password")
        self.assertEqual(self.change(current=NEW, new="third-pass").status_code, 200)
        self.assert_signed_in(self.sign_in("third-pass", "admin", self.new_client()))

    def test_a_password_that_is_not_allowed_changes_nothing(self):
        for detail, new, confirm in (
            ("New password and confirmation do not match", NEW, NEW + "x"),
            ("New password and confirmation do not match", "abc", "admin"),
            ("New password must be at least 4 characters", "abc", "abc"),
            ("New password must be at least 4 characters", "", ""),
            ("New password must be different from the current one", "admin", "admin"),
        ):
            with self.subTest(new=new, confirm=confirm):
                r = self.first(new, confirm)
                self.assertEqual((r.status_code, r.json()), (422, {"detail": detail}))
        self.assert_still_required()
        self.assertEqual(self.first("Admin").status_code, 200)

    def test_only_json_is_accepted(self):
        """The cookie also goes along with requests from pages on other ports of this host. They
        cannot send JSON without asking the server first, and it does not allow that."""
        body = json.dumps({"new_password": NEW, "confirm_password": NEW})
        for sent in ({"content": body, "headers": {"content-type": "text/plain"}}, {"content": body},
                     {"data": {"new_password": NEW, "confirm_password": NEW}}, {}):
            with self.subTest(sent):
                r = self.client.post("/api/auth/first-password", **sent)
                self.assertEqual(r.status_code, 422)
                self.assertNotIn(NEW, r.text)
        r = self.client.options("/api/auth/first-password", headers={
            "origin": "http://testserver:81", "access-control-request-method": "POST"})
        self.assertNotIn("access-control-allow-origin", r.headers)
        self.assert_still_required()

    # ---------- more than one submission ----------
    def test_only_the_first_password_counts(self):
        other = self.signed_in_as("admin")
        self.first()
        before = self.files()
        for name, client, new, status in (
            ("the same again, after a lost answer", self.client, NEW, 200),
            ("another one from this browser", self.client, "third-pass", 409),
            ("the same from a browser that was signed out", other, NEW, 401),
            ("another one from there", other, "third-pass", 401),
            ("the same without a session", self.new_client(), NEW, 401),
        ):
            with self.subTest(name):
                self.assertEqual(self.first(new, client=client).status_code, status)
                self.assertEqual(self.files(), before)
        self.assertEqual(self.log().count("admin | changed account password"), 1)
        self.assertIsNone(self.me(other))

    def test_simultaneous_submissions(self):
        """Two windows of each of three browsers, all at the same moment."""
        browsers = [self.signed_in_as("admin") for _ in range(3)]
        start, answers = threading.Barrier(6), {}

        def submit(new, token):
            client = self.new_client()
            client.cookies.set(COOKIE_NAME, token)
            start.wait()
            answers[new] = (self.first(new, client=client).status_code, token)

        threads = [threading.Thread(target=submit, args=(f"pass-{n}", browsers[n % 3].cookies[COOKIE_NAME]))
                   for n in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        won = [new for new, (status, _) in answers.items() if status == 200]
        self.assertEqual(len(won), 1, answers)
        self.assertEqual({status for new, (status, _) in answers.items() if new != won[0]} - {401, 409}, set())
        for _ in range(2):
            self.assertEqual([p for p in answers if main.auth.verify("admin", p)], won)
            self.assertEqual(list(self.stored()), [answers[won[0]][1]])
            self.restart()

    def test_nobody_gets_in_with_the_default_password_during_the_change(self):
        write, found = main.auth._write, []
        thread = threading.Thread(target=lambda: found.append(main.auth.sign_in("admin", "admin")))

        def slow_write(*files):
            thread.start()
            thread.join(0.2)  # as far as it gets while the password is being written
            write(*files)

        with mock.patch.object(main.auth, "_write", slow_write):
            self.assertEqual(self.first().status_code, 200)
            thread.join()
        self.assertEqual(found, [None])
        self.assertEqual(len(self.stored()), 1)

    def test_an_ended_session_gets_nothing_while_the_change_is_written(self):
        """Asked at every step, from before the first file is replaced until after the last."""
        browsers = [self.new_client(), self.signed_in_as("admin")]
        browsers[0].cookies.set(COOKIE_NAME, self.client.cookies[COOKIE_NAME])
        replace, seen = os.replace, []

        def look():
            seen.append([c.get("/api/auth/me").status_code for c in browsers])

        def replace_and_look(source, target):
            look()
            replace(source, target)
            look()

        with mock.patch("app.auth.os.replace", replace_and_look):
            self.assertEqual(self.first().status_code, 200)
        self.assertEqual(seen, [[401, 401], [401, 401], [401, 401], [200, 401]])

    def test_a_request_during_which_the_change_happens_is_refused(self):
        """The middleware asks two questions. The whole change fits between them, or after both."""
        for question in ("session_user", "must_change_password"):
            with self.subTest(question):
                (self.dir / "auth.json").unlink(missing_ok=True)
                staying, other = main.auth.create_session("admin"), self.signed_in_as("admin")
                real, outcome = getattr(main.auth, question), []

                def answer_then_change(*args):
                    answer = real(*args)
                    asked.stop()
                    outcome.append(main.auth.set_first_password(staying, NEW))
                    return answer

                asked = mock.patch.object(main.auth, question, answer_then_change)
                asked.start()
                r = other.get("/api/auth/me")
                self.assertEqual((outcome, r.status_code), (["changed"], 401))

    # ---------- failures ----------
    def test_a_failed_write_changes_nothing(self):
        other = self.signed_in_as("admin")
        replace = os.replace

        def no_password_file(source, target):
            if Path(target).name == "auth.json":
                raise OSError(28, "No space left on device")
            replace(source, target)

        before = self.stored()
        for step, how in (("fsync", OSError(28, "No space left on device")),
                          ("replace", OSError(28, "No space left on device")), ("replace", no_password_file)):
            with self.subTest(step, how=how), mock.patch(f"app.auth.os.{step}", side_effect=how), \
                    self.assertLogs("uvicorn.error", "ERROR") as logged:
                r = self.first()
            self.assertEqual((r.status_code, r.json()), (500, {"detail": SOMETHING_WRONG}))
            self.assertEqual(len(logged.output), 1)
            self.assertIn("No space left on device", logged.output[0])
            self.assertNotIn(NEW, logged.output[0])
            self.assertEqual(self.stored(), before)
            self.assertEqual(list(self.files()), ["sessions.json"])  # no temporary files
        self.assert_still_required(self.client, other)
        self.assertEqual(self.first().status_code, 200)

    def test_a_change_that_fails_leaves_every_session_alone(self):
        """Whichever file operation fails. A sign-in and a sign-out that had to wait count as usual."""
        self.client = self.signed_in_as(USER)  # it must not keep the name that the change gives it
        other = self.signed_in_as("admin")
        for step, failing in (("fsync", 1), ("fsync", 2), ("replace", 1), ("replace", 2)):
            with self.subTest(step=step, failing=failing):
                expected = self.stored()
                leaving = main.auth.create_session("admin")
                real, calls, during, came = getattr(os, step), [], [], []
                waiting = [threading.Thread(target=lambda: came.append(main.auth.sign_in("admin", "admin"))),
                           threading.Thread(target=main.auth.destroy_session, args=(leaving,))]

                def fail(*args):
                    calls.append(args)
                    if len(calls) != failing:
                        return real(*args)
                    for t in waiting:
                        t.start()
                        t.join(0.05)  # as far as it gets
                    # Refused as before the change. The page then opens /login
                    during.extend(other.get(path) for path in ("/api/config", "/login"))
                    raise OSError(28, "No space left on device")

                with mock.patch(f"app.auth.os.{step}", fail), self.assertLogs("uvicorn.error", "ERROR"):
                    self.assertEqual(self.first().status_code, 500)
                    for t in waiting:
                        t.join()
                self.assertEqual(during[0].json(), {"detail": "The default password must be changed first"})
                self.assertEqual(during[1].headers["location"], "/new-password")
                self.assertEqual({t: s["user"] for t, s in self.stored().items()},
                                 {**{t: s["user"] for t, s in expected.items()}, came[0]: "admin"})
                self.assertEqual(main.auth._sessions, self.stored())
                for _ in range(2):  # at once and after a restart
                    for client in (self.client, other):
                        self.assertEqual(client.get("/login").headers["location"], "/new-password")
                    self.assertEqual(main.auth.session_user(self.client.cookies[COOKIE_NAME]), USER)
                    main.auth.set_password("admin", NEW)  # as if auth.json came back from a backup
                    self.assertEqual((self.me(), self.me(other)), (USER, "admin"))
                    (self.dir / "auth.json").unlink()
                    self.restart()
        self.assertEqual(self.first().status_code, 200)
        self.assertEqual((self.me(), self.me(other)), ("admin", None))

    def test_the_sessions_end_before_the_password_changes(self):
        """If the app is killed in between, people sign in again. The other way round, sessions
        that were ended would come back."""
        with mock.patch("app.auth.os.replace", side_effect=os.replace) as replaced:
            self.first()
        self.assertEqual([Path(c.args[1]).name for c in replaced.call_args_list], ["sessions.json", "auth.json"])

    def test_a_folder_that_cannot_be_written(self):
        (self.dir / "a-file").write_text("")
        main.auth = AuthManager(self.dir / "a-file")
        self.assert_signed_in(self.sign_in("admin", "admin"), "/new-password")
        with self.assertLogs("uvicorn.error", "ERROR"):
            self.assertEqual(self.first().json(), {"detail": SOMETHING_WRONG})
        self.assertEqual(self.client.get("/").headers["location"], "/new-password")

    def test_a_password_file_that_became_damaged_is_not_replaced(self):
        (self.dir / "auth.json").write_text("{")
        with self.assertLogs("uvicorn.error", "ERROR") as logged:
            for _ in range(3):
                r = self.first()
                self.assertEqual((r.status_code, r.json()), (500, {"detail": SOMETHING_WRONG}))
        self.assertEqual(len(logged.output), 1)  # not once for each try
        self.assertEqual((self.dir / "auth.json").read_text(), "{")
        self.assertEqual(self.client.get("/").status_code, 200)  # who is signed in keeps working


if __name__ == "__main__":
>>>>>>>
```

```python file=test_helpers.py
<<<<<<<
    raise SystemExit(f"app.main uses {DATA}, which is not a test folder")
=======
    raise SystemExit(f"app.main uses {DATA}, which is not a test folder")
main.auth.set_password("tester", "test-pass")  # without one, a session can only choose a password
>>>>>>>
```

```python file=test_live.py
<<<<<<<
        self.patch(mock.patch.object(main, "auth", AuthManager(self.dir)))
=======
        self.patch(mock.patch.object(main, "auth", AuthManager(self.dir)))
        main.auth.set_password("tester", "test-pass")  # without one, a session can only choose a password
>>>>>>>
```

`test_auth_flow.py` belongs to the parent project, so its change goes along with the app. Do not run it.

```python file=test_auth_flow.py
<<<<<<<
"""End-to-end check of the v0.2.3 login flow. Run with the dev server up:
=======
"""End-to-end check of the login flow, from the first sign-in on. It chooses a password for the
dev server, so delete ./data/auth.json first. Run with the dev server up:
>>>>>>>
<<<<<<<
    # 3. Login with the defaults
    r = client.post("/login", data={"username": "admin", "password": "admin"})
    print(f"3. POST /login admin/admin -> {r.status_code} | dashboard: {'Dashboard' in r.text}")

    # 4. Identity endpoint reflects the session
    r = client.get("/api/auth/me")
    print(f"4. GET /api/auth/me        -> {r.text}")

    # 5. Change the password in-app
    r = client.post("/api/auth/password", json={
        "current_password": "admin",
        "new_password": "racecar99",
        "confirm_password": "racecar99",
    })
    print(f"5. POST /api/auth/password -> {r.text}")

    # 6. The override file is persisted to the data dir
=======
    # 3. Login with the defaults leads to the page that asks for a new password
    r = client.post("/login", data={"username": "admin", "password": "admin"})
    print(f"3. POST /login admin/admin -> {r.status_code} | new password page: {'Choose a new password' in r.text}")

    # 4. Nothing else works before that
    r = client.get("/api/auth/me")
    print(f"4. GET /api/auth/me        -> {r.status_code} {r.text}")

    # 5. Choose the password
    r = client.post("/api/auth/first-password", json={
        "new_password": "racecar99",
        "confirm_password": "racecar99",
    })
    print(f"5. POST first-password     -> {r.text} | now signed in: {client.get('/api/auth/me').text}")

    # 6. The password file is persisted to the data dir
>>>>>>>
```

### 6.2 The test copy

- `qa_server.py` stores admin / admin in the copy's `auth.json`. It is a stored password like any other, so the copy works as before, and the notes "sign in with admin / admin" in `CLAUDE.md`, the test plans and the template stay true. An old copy without the file asks for a new password: `reset` helps.
- `qa_page.js` can run the other two pages and knows which field has the focus. A page that does not exist is a failed check, so that the test plan can run on the app as it was.
- `qa_run.py` needs no change.

```python file=docs/qa_server.py
<<<<<<<
USER = PASSWORD = "admin"  # the app's documented defaults
=======
USER = PASSWORD = "admin"  # stored by seed(). Without auth.json the app asks for a new password first
>>>>>>>
<<<<<<<
    (QA / ".gitignore").write_text("*\n")
=======
    (QA / ".gitignore").write_text("*\n")

    sys.path.insert(0, str(ROOT))
    from app.auth import AuthManager  # standard library only
    AuthManager(DATA).set_password(USER, PASSWORD)
>>>>>>>
<<<<<<<
           "ACC_AUTH_USER": USER, "ACC_AUTH_PASS": PASSWORD, "PYTHONDONTWRITEBYTECODE": "1"}
=======
           "PYTHONDONTWRITEBYTECODE": "1"}
>>>>>>>
```

```js file=docs/qa_page.js
<<<<<<<
/* Run the app's real page code (app/static/app.js) from the command line, for test plans.
=======
/* Run the app's real page code from the command line, for test plans.
>>>>>>>
<<<<<<<
   The page is a small imitation of a browser: elements, lists, clicks and innerHTML, but no
   layout, focus or keyboard. Check those in a real browser. It stops with an error when the
=======
   The page is a small imitation of a browser: elements, lists, clicks and innerHTML, but no
   layout or keyboard, and of the focus only where focus() put it (document.activeElement).
   Check those in a real browser. It stops with an error when the
>>>>>>>
<<<<<<<
     t("X1 car saved", 3, cfg("bop").entries[0].carModel);
=======
     t("X1 car saved", 3, cfg("bop").entries[0].carModel);
     JS

   Another page, with the script inside it, is named after the command:

     node docs/qa_page.js new-password.html <<'JS'
     await submit({ new: "abcd", confirm: "abcx" });       // fills the fields by id, then submits
     t("X2", "New password and confirmation do not match", $("#error").textContent);
>>>>>>>
<<<<<<<
const QA = path.join(ROOT, ".qa");
=======
const QA = path.join(ROOT, ".qa");
const [PAGE, QUERY = ""] = (process.argv[2] || "index.html").split("?"); // login.html?error=1
if (!fs.existsSync(path.join(ROOT, "app/static", PAGE))) { console.log(`FAIL there is no page ${PAGE}`); process.exit(1); }
const HTML = fs.readFileSync(path.join(ROOT, "app/static", PAGE), "utf8");
>>>>>>>
<<<<<<<
  focus() {}
=======
  focus() { document.activeElement = this; }
>>>>>>>
<<<<<<<
parse(fs.readFileSync(path.join(ROOT, "app/static/index.html"), "utf8"), document);
=======
document.getElementById = (id) => document.querySelector("#" + id);
parse(HTML, document);
>>>>>>>
<<<<<<<
  document, console, setTimeout, clearTimeout, setInterval: () => 0, clearInterval() {}, URL, Blob, FormData,
  localStorage: { getItem: (k) => store.get(k) ?? null, setItem: (k, v) => store.set(k, String(v)) },
  location: { get hash() { return hash; }, set hash(v) { hash = v ? "#" + String(v).replace(/^#/, "") : ""; }, href: url + "/" },
=======
  document, console, setTimeout, clearTimeout, setInterval: () => 0, clearInterval() {}, URL, URLSearchParams, Blob, FormData,
  localStorage: { getItem: (k) => store.get(k) ?? null, setItem: (k, v) => store.set(k, String(v)) },
  location: { get hash() { return hash; }, set hash(v) { hash = v ? "#" + String(v).replace(/^#/, "") : ""; }, href: url + "/",
    search: QUERY && "?" + QUERY, replace(to) { this.href = to; } },
>>>>>>>
<<<<<<<
  lists: (tab, key) => body(tab).querySelectorAll("select").filter((s) => [s.dataset.key, s.dataset.role].includes(key)),
=======
  lists: (tab, key) => body(tab).querySelectorAll("select").filter((s) => [s.dataset.key, s.dataset.role].includes(key)),
  $: (selector) => document.querySelector(selector),
  /* Fill the fields with these ids and submit the form. The browser's own checks are not imitated. */
  async submit(values = {}) {
    for (const [id, value] of Object.entries(values)) helpers.edit(helpers.$("#" + id), value);
    helpers.$("form").dispatchEvent({ type: "submit", preventDefault() {} });
    await helpers.settle();
  },
>>>>>>>
<<<<<<<
  vm.runInContext(fs.readFileSync(path.join(ROOT, "app/static/app.js"), "utf8"), page, { filename: "app/static/app.js" });
=======
  if (PAGE === "index.html") vm.runInContext(fs.readFileSync(path.join(ROOT, "app/static/app.js"), "utf8"), page, { filename: "app/static/app.js" });
  for (const [, code] of HTML.matchAll(/<script>([\s\S]*?)<\/script>/g)) vm.runInContext(code, page, { filename: PAGE });
>>>>>>>
```

```markdown file=CLAUDE.md
<<<<<<<
| `app/static/app.js` | `FIELDS` (form schemas), `CONFIG_TABS`, helpers `api()`, `el()`, `toast()`, then one section per tab: `loadPresets`, `loadDashboard`, … |
=======
| `app/static/app.js` | `FIELDS` (form schemas), `CONFIG_TABS`, helpers `api()`, `el()`, `toast()`, then one section per tab: `loadPresets`, `loadDashboard`, … |
| `app/static/login.html`, `app/static/new-password.html` | Sign-in; the page that asks for a new password while there is no `auth.json`. Each has its script inside |
>>>>>>>
<<<<<<<
- Disposable copy with test data and a fake Docker: `python3 docs/qa_server.py start`, `stop`, `reset`. It runs at `http://127.0.0.1:8390`; sign in with admin / admin. Use this for testing.
=======
- Disposable copy with test data and a fake Docker: `python3 docs/qa_server.py start`, `stop`, `reset`. It runs at `http://127.0.0.1:8390`; sign in with admin / admin, which its `auth.json` holds. Use this for testing. Delete `.qa/data/auth.json` to see the first sign-in.
>>>>>>>
<<<<<<<
- A failed Docker action returns HTTP 200 with `ok: false`.
=======
- A failed Docker action returns HTTP 200 with `ok: false`.
- While `<data>/auth.json` is missing, all a session can do is open `/new-password`, change the password and sign out. Other API requests get 401, other pages lead to `/new-password`. A test with a data folder of its own needs `set_password()` first.
- A 401 from the API sends the page to `/login`. Use another status for anything but "not signed in".
>>>>>>>
```

### 6.3 For the test plan

Delete `.qa/data/auth.json` to make the change required, and `reset` afterwards.

- **Command line, with `node docs/qa_page.js new-password.html`:** each error with its text and focus; what was typed stays; "Saving…" and both buttons disabled; a second submit meanwhile sends nothing; no answer, an unreadable one and a proxy's 502 give the generic text; the same password again opens the app; another one leads to the sign-in page. With `login.html?unchanged=1`: the message.
- **Command line, with the app's page:** `api()` and Export lead to `/login` while required; the four messages in the Account tab, which stays open.
- **Command line, running server:** the change, a second session and a restart of the real process; a folder without write permission; two requests at the same moment; no password in `.qa/app-output.log` or `manager.log`.
- **Browser only:** the look of both pages and of the Account tab, also at 320px and 760px; focus on opening and the tab order; Enter; empty fields; Back and reload after the change; a password manager's offer; what a screen reader says.
- **Not covered:** the parent's image on a real Unraid server, other browsers, and power failure between the two writes.

### 6.4 Older checks this contradicts

In the test plans: none. The copy they run on keeps its stored admin / admin, no plan expects 401 for a wrong current password, and no plan mentions the variables.

In `test_auth.py`, changed by the code above:

| Test | Now expects |
| --- | --- |
| `test_admin_admin_is_the_default`, `test_the_password_from_the_environment_may_have_an_accent`, `test_a_changed_password_wins_over_the_environment` | Gone. `test_the_environment_has_no_effect` and the other tests of `FirstPasswordTest` replace them. Accents in a stored password have a test already |
| `test_the_new_password_replaces_the_old_one`, `test_a_refused_change_leaves_the_password_alone` | 403 for a wrong current password |
| `test_a_password_change_says_that_the_password_file_is_damaged` | 500, the generic text, and the reason in the log |
| `test_a_damaged_password_file_refuses_every_sign_in` | After deleting the file, admin / admin leads to the new page |
| `test_signing_in_works_when_the_folder_cannot_be_written` | Split: with a stored password the app opens, without one the new page |

## 7. README and Unraid template

```markdown file=README.md
<<<<<<<
- **Built-in login** — a sign-in page gates the GUI (no browser popup). Default
  credentials are `admin` / `admin`; change the password from the **Account**
  tab. Sessions last 30 days.
=======
- **Built-in login** — a sign-in page gates the GUI (no browser popup). Sign in
  with `admin` / `admin` the first time, then choose your own password. Sessions
  last 30 days.
>>>>>>>
<<<<<<<
   | Login username / password | Credentials for the GUI sign-in page (defaults `admin` / `admin`) |
=======
>>>>>>>
<<<<<<<
  - `ACC_AUTH_USER` / `ACC_AUTH_PASS` (optional; defaults `admin` / `admin`)
=======
>>>>>>>
<<<<<<<
2. Go to the **Account** tab and change the password straight away.
=======
2. Choose a new password when asked. Do this straight after installing: until
   then, anyone who can reach the page can do it instead of you.
>>>>>>>
<<<<<<<
- **Default credentials:** `admin` / `admin`.
- **Set them at deploy time** with the `ACC_AUTH_USER` / `ACC_AUTH_PASS`
  environment variables (the Unraid template exposes both as form fields).
- **Change the password in-app** from the **Account** tab. The new password is
  stored hashed (PBKDF2-SHA256) in `<data>/auth.json`, so it survives container
  updates. Once that file exists it takes precedence over the env vars.
- Sessions live in an HttpOnly cookie and last 30 days. Restarting the
  container just means signing in again.

To reset a forgotten password, delete `<data>/auth.json` (then sign in with the
env-var credentials, or the `admin` / `admin` defaults). Set `ACC_AUTH_PASS`
before you delete the file: without it, anyone who can reach the page can use
`admin` / `admin` until you change the password.
=======
- **First sign-in:** `admin` / `admin`. The app then asks for a new password and
  opens only after that.
- **Change the password later** in the **Account** tab. It is stored hashed
  (PBKDF2-SHA256) in `<data>/auth.json`, so it survives container updates.
- Sessions live in an HttpOnly cookie and last 30 days. They survive a restart
  or an update of the container.

To reset a forgotten password, delete `<data>/auth.json`. Then sign in with
`admin` / `admin` and choose a new password straight away: until you do, anyone
who can reach the page can do it instead of you.

**Updating from a version with `ACC_AUTH_USER` and `ACC_AUTH_PASS`:** they no
longer have any effect, so remove them from the container settings. If you never
changed the password in the app, the login is `admin` / `admin` after the
update. To keep your login instead, change the password in the **Account** tab
before you update.
>>>>>>>
<<<<<<<
Then open http://localhost:8383 and sign in with `admin` / `admin`.
=======
Then open http://localhost:8383, sign in with `admin` / `admin` and choose a new
password.
>>>>>>>
<<<<<<<
| `ACC_AUTH_USER` | `admin` | GUI login username. |
| `ACC_AUTH_PASS` | `admin` | GUI login password. |
=======
>>>>>>>
<<<<<<<
- **Forgot the password** — delete `<appdata>/auth.json` and sign in with the
  env-var credentials (defaults `admin` / `admin`).
- **The right password is refused** — check the container log. If it says that
  the password file cannot be read, `auth.json` is damaged and every sign-in is
  refused. Reset it as for a forgotten password.
=======
- **Forgot the password** — delete `<appdata>/auth.json`, sign in with `admin` /
  `admin` and choose a new password straight away.
- **The right password is refused** — check the container log. If it says that
  the password file cannot be read, `auth.json` is damaged and every sign-in is
  refused. Reset it as for a forgotten password. If the password was set with
  `ACC_AUTH_PASS`, see **Authentication**: that variable is no longer used.
>>>>>>>
```

```xml file=unraid/acc-server-manager.xml
<<<<<<<
  <Description>Matt's ACC Manager (v0.3.2): full web GUI for managing an Assetto Corsa Competizione dedicated server — built-in sign-in (default admin/admin, changeable in the Account tab), form-driven editors for server identity, network, race weekend (with session builder), race rules, assists, entry list and BoP, plus presets, results history and file-based live monitoring (track, sessions, clients online, server log). Can start/stop/restart the game container via the Docker socket. Config files are written as UTF-16LE with BOM as Kunos requires, with automatic backups before each save.</Description>
=======
  <Description>Matt's ACC Manager (v0.3.2): full web GUI for managing an Assetto Corsa Competizione dedicated server — built-in sign-in (first sign-in with admin/admin, then you choose your own password), form-driven editors for server identity, network, race weekend (with session builder), race rules, assists, entry list and BoP, plus presets, results history and file-based live monitoring (track, sessions, clients online, server log). Can start/stop/restart the game container via the Docker socket. Config files are written as UTF-16LE with BOM as Kunos requires, with automatic backups before each save.</Description>
>>>>>>>
<<<<<<<
  <Config Name="Login username" Target="ACC_AUTH_USER" Default="admin" Mode="" Description="Username for the web GUI sign-in page" Type="Variable" Display="always" Required="false" Mask="false">admin</Config>
  <Config Name="Login password" Target="ACC_AUTH_PASS" Default="admin" Mode="" Description="Password for the web GUI sign-in page. Change it later in the app's Account tab." Type="Variable" Display="always" Required="false" Mask="true">admin</Config>
=======
>>>>>>>
```

Two places in the README that UX 5.7 does not name change as well: the row "Login username / password" in the table for the Unraid form goes, under UX-11, and "Built-in login" under "What it does" no longer sends the reader to the Account tab to replace admin / admin. No new entry is added to the template's list of changes, because it belongs to the next release.

## 8. How each requirement is met

| # | Where | Tested by |
| --- | --- | --- |
| UX-1 | `must_change_password()` | `test_only_a_missing_password_file_means_the_default_login`, `test_the_change_opens_the_app_for_this_session_only` (file deleted) |
| UX-2 | `AuthMiddleware`, `_FIRST_PASSWORD_PATHS`, `access()` | `test_an_ended_session_gets_nothing_while_the_change_is_written`, `test_a_request_during_which_the_change_happens_is_refused`; test plan, group H. `test_every_route_but_three_is_refused_and_does_nothing` goes through the app's own list of routes, so a new route is included |
| UX-3 | `set_first_password()` | `test_the_change_opens_the_app_for_this_session_only` |
| UX-4 | `set_first_password()`, `only` | `test_a_session_with_an_old_name_becomes_admin`, with a later change in the Account tab |
| UX-5 | `_write()`, order of files; `access()` | `test_the_change_opens…`, the tests and group H of UX-2, `test_a_failed_write_changes_nothing`, `test_a_change_that_fails_leaves_every_session_alone`, `test_the_sessions_end_before_the_password_changes`, `test_nobody_gets_in_with_the_default_password_during_the_change` |
| UX-6 | `set_first_password()`, `_lock`; the page's disabled buttons | `test_only_the_first_password_counts`, `test_simultaneous_submissions`; test plan |
| UX-7 | `_check_new_password()` | `test_a_password_that_is_not_allowed_changes_nothing`, `test_a_refused_change_leaves_the_password_alone` |
| UX-8 | `_password_failures()`, `_write()` | `test_a_failed_write_changes_nothing`, `test_a_password_change_that_fails_says_so_and_logs_the_reason`; test plan for a server without an answer |
| UX-9 | 401, 5.3 | `test_every_route…`; test plan with the app's page |
| UX-10 | 5.1, "Back" | `test_where_each_page_leads`; browser |
| UX-11 | 4.1, section 7 | `test_the_environment_has_no_effect`; reading the diff |
| UX-12 | 403 in `change_password()` | `test_a_refused_change…`; test plan |
| UX-13 | Section 5 | Test plan, mostly in the browser |
| UX-14 | Below | |

| # | At risk | Why it still holds |
| --- | --- | --- |
| R1 | Yes, the middleware changes | The check for a session comes first and is the same. The old test is unchanged |
| R2 | No | `login_submit()` gives the same answer to `None` as before to `False` |
| R3 | No | `_login_fields()` is not touched |
| R4 | No | Not touched. The new route takes the password as it is, too |
| R5 | A little | `compare_digest()` with text is gone, and stored passwords are compared as hashes. Tested with accents |
| R6 | No | `verify()` still compares the stored name |
| R7 | Yes, `sessions.json` is written in another way | Same content. The old tests are unchanged |
| R8 | A little | Same code, now under the lock |
| R9 | Yes | "Missing" has one meaning for both functions, and the change is refused when there is a file, damaged or not |
| R10 | Yes, a new caller | The new route reports a damaged file through `verify()`, which has the limit |
| R11 | Yes, new code for writing | `_write()` keeps the steps of `set_password()`: a temporary file, `fsync`, replace. The old test is unchanged |
| R12 | Yes, new route | It uses the same handler for incomplete requests. `test_only_json_is_accepted` looks for the password in the answer |
| R13 | Yes, a new log line | 4.3. The test looks for the password in it |
| R14 | Yes, `_save_sessions()` changes | It still ignores a failed write. Only the first change does not |
| R15 | No | The success path of `loadAccount()` is not touched |
| R16 | No | `api()` is not touched |

## 9. Existing issues nearby

- **A very long password locks the user out.** The sign-in form accepts 8,192 bytes, while a password change has no upper limit. It takes thousands of characters. Deleting `auth.json` helps.
- **Signing in and a wrong password hold up all other requests** for the time of one hash, about 30 to 100 ms, because `login_submit()` is `async` and does the work itself. The lock adds the time of a password change to that, once per installation.
- **Some damaged `sessions.json` files stop the app from starting:** text that is not UTF-8, or an `expires` that is not a number. `_load_sessions()` expects neither. Other damage only means signing in again.
- **`/logout` is a link**, so another site can sign the user out.

## 10. Definition of done

- The code of sections 4 to 7 is applied, and `first-sign-in-test-plan.md` exists and passes together with all older plans.
- The changes for the parent project are `app/`, `README.md`, `unraid/acc-server-manager.xml` and `test_auth_flow.py`. None of them mentions the fork's files.
- No new dependency, no version change.
