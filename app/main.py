"""ACC Server Manager — FastAPI app for managing an Assetto Corsa
Competizione dedicated server running in Docker on Unraid.

v0.2: form-driven GUI with file-based live monitoring (ACC has no HTTP API),
Docker socket control, presets and results history.

Env vars:
  ACC_DATA_DIR          appdata root of the game server (mounted volume).
                        Default ./data. Expects cfg/, log/, results/ inside.
  ACC_CONFIG_DIR        optional override for the cfg folder path
  ACC_DOCKER_CONTAINER  game container name (default AssettoCorsaCompetizione)
  DOCKER_SOCKET         default /var/run/docker.sock
"""
from __future__ import annotations

import asyncio
import logging
import os
import re
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from typing import Any, Literal
from urllib.parse import parse_qs

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.base import BaseHTTPMiddleware

from .acc_api import AccApi
from .activity_log import ActivityLog
from .auth import (
    COOKIE_NAME, DEFAULT_PASSWORD, DEFAULT_USER, SESSION_TTL_SECONDS, AuthFileDamaged, AuthManager,
)
from .config_rules import ConfigProblems, check_all, problem, read_as_off
from .config_store import CONFIG_FILES, NO_FILE, ConfigChanged, ConfigStore, ConfigUnreadable
from .docker_ctl import DockerCtl
from .live_store import LiveStore
from .online import WhoIsOnline
from .preset_store import PresetStore, slugify
from .preset_transfer import (
    FILE_SUFFIX, MAX_IMPORT_BYTES, MAX_LABEL_LEN, MAX_NAME_LEN, PORTABLE_SETTINGS,
    build_export, clean_text, parse_import,
)
from .running import ListOutdated, NotRestorable, RunningSettings
from .safe_files import CHANGED, UNKNOWN, WriteFailed

APP_VERSION = "0.3.2"

# A sign-in form holds only a username and a password. The body is read by hand
# (below) so that a stranger cannot make the server parse a file upload, or a
# body of any size, before credentials are checked.
LOGIN_MAX_BYTES = 8192

LIST_WAITS = 1.0  # seconds for the names of the drivers, when a click waits for the list

MIN_PASSWORD_LEN = 4
# The answer to every failure that is not about the password itself. The reason goes to the
# container log. new-password.html and app.js use the same text when no answer arrives.
SOMETHING_WRONG = "Something went wrong. Please try again, or check the container log."

# uvicorn's own logger, so that messages show in the container log
log = logging.getLogger("uvicorn.error")

DATA_DIR = os.environ.get("ACC_DATA_DIR", str(Path(__file__).resolve().parent.parent / "data"))
CFG_DIR = os.environ.get("ACC_CONFIG_DIR", str(Path(DATA_DIR) / "cfg"))
STATIC = Path(__file__).resolve().parent / "static"

store = ConfigStore(CFG_DIR)
live = LiveStore(DATA_DIR)
presets = PresetStore(DATA_DIR)
docker = DockerCtl()
running = RunningSettings(store, docker, DATA_DIR)
online = WhoIsOnline(docker, running.inspect)
api = AccApi()  # optional HTTP extension point
auth = AuthManager(DATA_DIR)
activity = ActivityLog(DATA_DIR)


@asynccontextmanager
async def _while_running(_: FastAPI) -> AsyncIterator[None]:
    watching = asyncio.create_task(running.watch())
    yield
    watching.cancel()


app = FastAPI(title="Matt's ACC Manager", version=APP_VERSION, lifespan=_while_running)


class NoCacheStatic(BaseHTTPMiddleware):
    """Force browsers to revalidate static assets so GUI updates show up
    without a hard refresh (StaticFiles still sends ETag/Last-Modified, so
    revalidation is a cheap 304 when nothing changed). The pages too: from its own
    copy a browser would not learn that it now has to go to another page."""

    async def dispatch(self, request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/static/") or request.url.path in ("/", "/login"):
            response.headers["Cache-Control"] = "no-cache"
        return response


app.add_middleware(NoCacheStatic)


# Paths that don't require a login session (everything else is gated)
_PUBLIC_PATHS = {"/login"}
_PUBLIC_PREFIXES = ("/static/",)
# All that a session can do while the login is still admin / admin
_FIRST_PASSWORD_PATHS = {"/new-password", "/api/auth/first-password", "/logout"}


_NOT_FROM_THIS_PAGE = ("The app could not tell that this request came from its own page. "
                       "Reload the page and try again.")


def _from_another_origin(request: Request) -> bool:
    """Whether a browser may have sent this for a page that is not this app's. A page on another
    port of the same host is the same site, so its requests carry the session cookie."""
    # The browser's own word for it. It leaves this out over plain http, except to localhost.
    site = request.headers.get("sec-fetch-site")
    if site:
        return site not in ("same-origin", "none")
    # Sent by api() in app.js. A browser asks this server before it lets another origin send
    # it, and the server never agrees. So this holds behind a proxy that changes Host too.
    if request.headers.get("x-acc-manager"):
        return False
    # A page opened before that header was added, or a script. Current browsers add Origin
    # to every POST, so a request without it is taken as coming from a script.
    origin = request.headers.get("origin")
    host = request.headers.get("host", "").lower()
    return origin is not None and origin.lower() not in (f"http://{host}", f"https://{host}")


class AuthMiddleware(BaseHTTPMiddleware):
    """Gate the GUI behind a login session. Unauthenticated browser
    requests are redirected to the sign-in page; API requests get a 401.
    While the login is still admin / admin, a session leads only to the page
    that asks for a new password. API requests get a 401 here too: every version
    of the page answers that by opening /login, which leads on to the new page.
    With a session, a request that changes presets, applies one, or restarts or restores from
    the list of changes must also come from the app's own page or from a script, not from a
    page of another origin."""

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if path in _PUBLIC_PATHS or path.startswith(_PUBLIC_PREFIXES):
            return await call_next(request)
        user, must_change = auth.access(request.cookies.get(COOKIE_NAME))
        if not user:
            detail, page = "Not authenticated", "/login"
        elif must_change and path not in _FIRST_PASSWORD_PATHS:
            detail, page = "The default password must be changed first", "/new-password"
        elif (path.startswith(("/api/presets", "/api/running")) and request.method not in ("GET", "HEAD", "OPTIONS")
              and _from_another_origin(request)):
            return JSONResponse({"detail": _NOT_FROM_THIS_PAGE}, status_code=403)
        else:
            return await call_next(request)
        if path.startswith("/api/"):
            return JSONResponse({"detail": detail}, status_code=401)
        return RedirectResponse(page, status_code=303)


app.add_middleware(AuthMiddleware)


@app.exception_handler(RequestValidationError)
async def request_not_valid(request: Request, e: RequestValidationError):
    """FastAPI's own answer repeats what was sent, and that can hold passwords."""
    return JSONResponse({"detail": [{k: err[k] for k in ("type", "loc", "msg")} for err in e.errors()]},
                        status_code=422)


class ConfigUpdate(BaseModel):
    data: dict


class ConfigSave(BaseModel):
    """A save from a tab, with what it loaded. See ConfigStore.save(). The first four have no
    default, so that a request without them is refused and never saved unchecked."""
    data: dict
    version: str
    base: Any
    changed: list[str]
    choice: Literal["unconflicted", "all"] | None = None
    seen: str = ""


class PresetBody(BaseModel):
    name: str
    label: str = ""
    configs: dict
    overwrite: bool = False  # POST only: save over a preset that uses the same file


class DockerAction(BaseModel):
    action: str


class RunningAction(BaseModel):
    """What the list of changes offers. `seen` names the state that it showed."""
    seen: str


class RunningRestore(RunningAction):
    sections: list[str] = Field(min_length=1)


class PasswordChange(BaseModel):
    current_password: str
    new_password: str
    confirm_password: str


class FirstPassword(BaseModel):
    new_password: str
    confirm_password: str


MAX_PROBLEMS = 50  # sent in one answer; "count" gives the total


def _refused(e: ConfigProblems, message: str) -> HTTPException:
    """422 whose detail lists the problems. The page shows them in one dialog."""
    return HTTPException(422, {"message": message, "problems": e.problems[:MAX_PROBLEMS],
                               "count": len(e.problems)})


def _disk_refused(e: WriteFailed, message: str = "", **more: Any) -> HTTPException:
    """The answer when the disk refused a file. 422 only if every file is certain to be as before:
    the page then keeps all edits, also a page from before this answer existed. The reason is in
    the container log. The answer has file names, but no paths and no settings."""
    return HTTPException(422 if e.unchanged else 500, {"message": message or str(e), "disk": {
        "unchanged": e.unchanged, "existed": e.existed, "advice": e.advice, **more}})


def _user(request: Request) -> str:
    """Session username for activity-log attribution; falls back to 'system'."""
    return auth.session_user(request.cookies.get(COOKIE_NAME)) or "system"


# ---------- auth (built-in GUI login) ----------
@app.get("/login")
def login_page(request: Request):
    if auth.must_change_password() and auth.session_user(request.cookies.get(COOKIE_NAME)):
        return RedirectResponse("/new-password", status_code=303)
    return FileResponse(STATIC / "login.html")


async def _login_fields(request: Request) -> tuple[str, str]:
    """Username and password from a plain form body, capped before parsing.

    Anything else is refused: multipart/form-data would make request.form()
    spool file uploads to disk, and a body over the cap is never read in full.
    """
    if not request.headers.get("content-type", "").startswith("application/x-www-form-urlencoded"):
        raise HTTPException(415, "Sign-in accepts form fields only")
    try:
        if int(request.headers.get("content-length", "0")) > LOGIN_MAX_BYTES:
            raise HTTPException(413, "Sign-in request is too large")
    except ValueError:
        raise HTTPException(400, "Sign-in request is malformed") from None
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > LOGIN_MAX_BYTES:
            raise HTTPException(413, "Sign-in request is too large")
        chunks.append(chunk)
    try:
        fields = parse_qs(b"".join(chunks).decode("utf-8"), keep_blank_values=True, max_num_fields=10)
    except (UnicodeDecodeError, ValueError):
        raise HTTPException(400, "Sign-in request is malformed") from None
    return (fields.get("username") or [""])[0].strip(), (fields.get("password") or [""])[0]


@app.post("/login")
async def login_submit(request: Request):
    username, password = await _login_fields(request)
    try:
        token = auth.sign_in(username, password)
    except AuthFileDamaged:
        token = None  # the reason is in the container log; a stranger gets the usual answer
    if token:
        activity.record("signed in", user=username)
        # app.js explains why this browser had to sign in again
        home = "/?sessions-damaged" if auth.lost_to_damage(request.cookies.get(COOKIE_NAME)) else "/"
        # Straight to the new page: a browser may still have a copy of "/" from an older version
        resp = RedirectResponse("/new-password" if auth.must_change_password() else home, status_code=303)
        resp.set_cookie(
            COOKIE_NAME, token,
            max_age=SESSION_TTL_SECONDS, httponly=True, samesite="lax", path="/",
        )
        return resp
    return RedirectResponse("/login?error=1", status_code=303)


@app.get("/logout")
def logout(request: Request):
    auth.destroy_session(request.cookies.get(COOKIE_NAME))
    resp = RedirectResponse("/login", status_code=303)
    resp.delete_cookie(COOKIE_NAME)
    return resp


@app.get("/api/auth/me")
def auth_me(request: Request):
    user = auth.session_user(request.cookies.get(COOKIE_NAME))
    return {"user": user or auth.current_username(), "version": APP_VERSION}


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
def change_password(body: PasswordChange, request: Request):
    user = auth.session_user(request.cookies.get(COOKIE_NAME))
    if not user:
        raise HTTPException(401, "Not authenticated")
    with _password_failures():
        if not auth.verify(user, body.current_password):
            raise HTTPException(403, "Current password is incorrect")  # not 401: the page takes that as signed out
        _check_new_password(body.new_password, body.confirm_password, "The default password cannot be used")
        auth.set_password(user, body.new_password)
    activity.record("changed account password", user=user)
    return {"ok": True, "user": user}


# ---------- config editing ----------
@app.get("/api/status")
def status():
    return store.status()


@app.get("/api/config/{name}")
def get_config(name: str, response: Response):
    try:
        settings, version = store.read_with_version(name)
        response.headers["X-Config-Version"] = version  # not in the body, which is the file
        return settings
    except ConfigUnreadable as e:  # the page offers the text for repair
        text = e.text if len(e.text) <= MAX_IMPORT_BYTES else None
        raise HTTPException(422, {"message": str(e), "unreadable": {
            "line": e.line, "column": e.column, "text": text, "version": e.version}}) from e
    except FileNotFoundError as e:
        raise HTTPException(404, str(e)) from e
    except KeyError as e:
        raise HTTPException(400, str(e)) from e


@app.get("/api/config/{name}/problems")
def get_config_problems(name: str):
    """What a save of this live file as it is would be refused for, and what the server reads
    other than the form shows."""
    try:
        data = store.read(name)
        problems = store.validate(name, data) + read_as_off(name, data)
    except ConfigUnreadable as e:
        problems = [problem(name, "", str(e))]
    except KeyError as e:
        raise HTTPException(400, str(e)) from e
    return {"problems": problems[:MAX_PROBLEMS], "count": len(problems)}


@app.get("/api/config")
def get_all_configs():
    return store.read_all_present()


@app.put("/api/config/{name}")
def put_config(name: str, body: ConfigUpdate, request: Request):
    """Replace a file whatever it holds by now, for scripts and for pages opened before
    save_config() existed."""
    return _write_config(name, request, lambda: store.write(name, body.data))


@app.put("/api/config/{name}/save")
def save_config(name: str, body: ConfigSave, request: Request):
    """Save from a tab. 409 if that would undo a change made after the tab loaded the file.
    A route of its own: a server without the check then refuses it instead of saving."""
    result = _write_config(name, request, lambda: store.save(
        name, body.data, body.version, body.base, body.changed, body.choice, body.seen))
    return {**result, "live": running.now()}  # for the text beside Save


def _write_config(name: str, request: Request, write: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    try:
        result = write()
    except FileNotFoundError as e:
        raise HTTPException(404, str(e)) from e
    except KeyError as e:
        raise HTTPException(400, str(e)) from e
    except ConfigChanged as e:
        raise HTTPException(409, {"message": str(e), "changed": {
            "state": e.state, "version": e.version, "settings": e.settings}}) from e
    except ConfigProblems as e:
        raise _refused(e, "Nothing was saved. Fix these settings and save again.") from e
    except WriteFailed as e:
        activity.record("could not save config", detail=f"{name} ({e.words})", user=_user(request))
        raise _disk_refused(e, version=e.version) from e
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    activity.record("saved config", detail=name, user=_user(request))
    return result


# ---------- live monitoring (file-based) ----------
@app.get("/api/live")
def live_state():
    return live.state()


@app.get("/api/live/drivers")
async def live_drivers():
    """Who is online, from the output of the game container. See WhoIsOnline.look(). `settings` says
    whether the saved settings are live, for the same answer of Docker."""
    who = await online.look()
    return {**who, "settings": await asyncio.to_thread(running.state, who["docker"])}


@app.get("/api/live/status")
async def live_status():
    """The status and `settings` as above, for pages that do not show who is online. They come from the
    app's own regular look, so more open pages cause no more work for Docker or the disk."""
    await running.recent()
    return await asyncio.to_thread(running.now)


@app.get("/api/live/log")
def live_log(lines: int = 50):
    return {"lines": live.log_tail(lines), "clients_online": live.clients_online()}


@app.get("/api/live/results")
def live_results():
    return {"results": live.list_results()}


@app.get("/api/live/results/{name}")
def live_result(name: str):
    try:
        return live.read_result(name)
    except FileNotFoundError as e:
        raise HTTPException(404, str(e)) from e
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


# ---------- optional HTTP API extension point ----------
@app.get("/api/live/probe")
async def live_probe():
    return await api.probe()


@app.get("/api/http/{endpoint}")
async def http_fetch(endpoint: str):
    return await api.fetch(endpoint)


# ---------- presets ----------
@app.get("/api/presets")
def presets_list():
    return {"presets": presets.list()}


@app.get("/api/presets/{name}/export")
def presets_export(name: str, request: Request):
    """Download a preset as a portable file with server-specific values removed."""
    try:
        content = build_export(presets.get(name), APP_VERSION)
    except FileNotFoundError as e:
        raise HTTPException(404, "Preset not found") from e
    except ConfigProblems as e:
        raise _refused(e, "This preset cannot be exported because some of its settings are not valid. "
                          "Delete it, or save it again from corrected settings.") from e
    except ValueError as e:  # includes unparseable preset files
        raise HTTPException(422, f"Cannot export this preset: {e}") from e
    # Log the slug: the name comes from the URL and may contain line breaks.
    activity.record("exported preset", detail=slugify(name), user=_user(request))
    return Response(
        content,
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="{slugify(name)}{FILE_SUFFIX}"',
            "Cache-Control": "no-store",
        },
    )


def _store_preset(preset: dict[str, Any], user: str) -> dict[str, Any]:
    try:
        return presets.save(preset)
    except WriteFailed as e:
        activity.record("could not save preset", detail=f"{slugify(preset['name'])} ({e.words})", user=user)
        raise _disk_refused(e) from e


def _import_preset(file: UploadFile, name: str, label: str, overwrite: bool, *, save_as: str | None) -> dict:
    """Check an uploaded portable file and its name, and store it as a preset for the user
    `save_as`, if given. One function for both, so that the import accepts whatever the check accepted."""
    try:
        name = clean_text(name, "Preset Name", MAX_NAME_LEN)
        label = clean_text(label, "Display Label", MAX_LABEL_LEN) or name
        if not name:
            raise ValueError("Give the preset a name")
        configs = parse_import(file.file.read(MAX_IMPORT_BYTES + 1))
        replacing = presets.exists(name)
        if replacing and not overwrite:
            raise HTTPException(409, f"A preset named “{slugify(name)}” already exists")
        if save_as:
            _store_preset({"name": name, "label": label, "configs": configs}, save_as)
    except ConfigProblems as e:
        raise _refused(e, "The preset was not imported. Some settings in the file are not valid.") from e
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    # Only an entries list replaces the live one; forceEntryList alone does not.
    return {"name": name, "slug": slugify(name), "label": label,
            "sections": list(configs), "replaced": replacing,
            "has_entries": "entries" in configs.get("entrylist", {})}


@app.post("/api/presets/import/check")
def presets_import_check(
    file: UploadFile = File(...),
    name: str = Form(""),
    label: str = Form(""),
    overwrite: bool = Form(False),
):
    """The answer an import would get, without saving anything."""
    return _import_preset(file, name, label, overwrite, save_as=None)


@app.post("/api/presets/import")
def presets_import(
    request: Request,
    file: UploadFile = File(...),
    name: str = Form(""),
    label: str = Form(""),
    overwrite: bool = Form(False),
):
    """Save an uploaded portable file as a preset. Never touches the live config."""
    result = _import_preset(file, name, label, overwrite, save_as=_user(request))
    activity.record("imported preset", detail=result["name"], user=_user(request))
    return result


def _save_preset(body: PresetBody, action: str, request: Request, overwrite: bool) -> dict:
    try:
        name = clean_text(body.name, "Preset Name", MAX_NAME_LEN)
        label = clean_text(body.label, "Display Label", MAX_LABEL_LEN) or name
        replacing = bool(name) and presets.exists(name)  # an empty name is for save() to refuse
        if replacing and not overwrite:
            raise HTTPException(409, f"A preset named “{slugify(name)}” already exists")
        result = _store_preset({"name": name, "label": label, "configs": body.configs}, _user(request))
    except ConfigProblems as e:
        raise _refused(e, "The preset was not saved. Fix these settings in their tabs and save again.") from e
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    activity.record(action, detail=name, user=_user(request))
    return {**result, "replaced": replacing}


@app.post("/api/presets")
def presets_create(body: PresetBody, request: Request):
    return _save_preset(body, "saved preset", request, body.overwrite)


@app.put("/api/presets/{name}")
def presets_update(name: str, body: PresetBody, request: Request):
    return _save_preset(body, "updated preset", request, overwrite=True)


@app.delete("/api/presets/{name}")
def presets_delete(name: str, request: Request):
    try:
        result = presets.delete(name)
    except FileNotFoundError as e:
        raise HTTPException(404, str(e)) from e
    # The file's name, not the one in the address, which can hold a line break.
    activity.record("deleted preset", detail=Path(result["deleted"]).stem, user=_user(request))
    return result


def _many_failed(e: WriteFailed, title: Any, user: str, failed: str, partly: str) -> HTTPException:
    """The answer and the log line when several files were to be written. `failed` and `partly` begin the
    log line."""
    if e.unchanged:
        activity.record(failed, detail=f"{title} ({e.words}, nothing changed)", user=user)
        return _disk_refused(e)
    listed = [f"{word}: {', '.join(found)}" for word, state in (("changed", CHANGED), ("not known", UNKNOWN))
              if (found := [section for section, s in e.states.items() if s == state])]
    activity.record(partly, detail=f"{title} ({', '.join([e.words, *listed])})", user=user)
    # Goes into the first sentence. The full stop in "event.json" is not the end of one.
    message = re.sub(r"\.(?= |$)", ", and not all old files could be put back.", str(e), count=1)
    return _disk_refused(e, message, sections=e.states)


@app.post("/api/presets/{name}/apply")
def presets_apply(name: str, request: Request):
    """Merge a preset's config sections into the server's current config."""
    try:
        preset = presets.get(name)
    except FileNotFoundError as e:
        raise HTTPException(404, str(e)) from e
    except ValueError as e:  # unparseable, or not an object
        raise HTTPException(422, f"Cannot apply this preset: {e}") from e
    configs = preset.get("configs")
    configs = {s: v for s, v in configs.items() if s in CONFIG_FILES} if isinstance(configs, dict) else {}
    problems = check_all(configs)
    if problems:
        raise _refused(ConfigProblems(problems), "No changes were made. Some settings in this preset are not "
                       "valid. Delete it, or save it again from corrected settings.")
    # Read and check every section before writing any, so that a bad live file
    # cannot leave the server half changed. No save may come between reading and writing.
    merged = {}
    with store.lock:
        for section, values in configs.items():
            try:
                current, version = store.read_with_version(section)
            except ConfigUnreadable as e:
                problems.append(problem(section, "", str(e)))
                continue
            if not isinstance(current, dict):
                problems.append(problem(section, "", "must be a JSON object"))
                continue
            if version == NO_FILE:  # no starting race settings; a new settings.json still needs the server's
                current = ({k: v for k, v in current.items() if k not in PORTABLE_SETTINGS}
                           if section == "settings" else {})
            merged[section] = {**current, **values}
        problems += [p for section, values in merged.items() for p in store.validate(section, values)]
        if problems:
            raise _refused(ConfigProblems(problems), "No changes were made. Fix these current settings in "
                           "their tabs, then apply the preset again.")
        try:
            store.write_many(merged)
        except WriteFailed as e:
            raise _many_failed(e, preset.get("name") or name, _user(request),
                               "could not apply preset", "partly applied preset") from e
    applied = list(merged)
    activity.record(
        "applied preset",
        detail=f"{preset.get('name') or name} ({', '.join(applied) or 'no changes'})",
        user=_user(request),
    )
    return {"applied": applied, "preset": preset.get("name") or name}


# ---------- manager activity log (persisted in the data volume) ----------
@app.get("/api/activity")
def activity_list(lines: int = 30):
    return {"lines": activity.tail(lines)}


# ---------- docker control ----------
@app.get("/api/docker/status")
async def docker_status():
    return await docker.status()


@app.post("/api/docker")
async def docker_action(body: DockerAction, request: Request):
    return await _docker_action(body.action, _user(request))


async def _docker_action(action: str, user: str) -> dict[str, Any]:
    await asyncio.to_thread(running.look)  # an edit outside the app just before this is known to be read
    result = await docker.action(action)
    if result.get("ok"):
        verbs = {"start": "started", "stop": "stopped", "restart": "restarted"}
        activity.record(f"{verbs.get(action, action)} game container", detail=docker.container, user=user)
    await running.refresh()  # so that the page's next question finds the new start
    return result


# ---------- saved settings that are not live ----------
@app.get("/api/running")
async def running_list():
    """What /api/live/drivers says, with every difference between the running and the saved settings.
    Asked for by a click, so it looks now and does not wait long for the names of the drivers."""
    await asyncio.to_thread(running.look)
    who = await online.look(wait=LIST_WAITS)
    return {**who, "settings": await asyncio.to_thread(running.state, who["docker"], True)}


def _outdated(reason: str, message: str) -> HTTPException:
    """409: nothing was done, because the list is no longer true. `reason` is changed or stopped."""
    return HTTPException(409, {"message": message, "outdated": reason})


async def _still_as_listed() -> dict[str, Any] | None:
    """Docker's refusal if it cannot be asked. Raises 409 if the server is not running."""
    status, _ = await running.inspect()
    if not status["ok"]:
        return status
    if status["status"] != "running":
        raise _outdated("stopped", "The server is not running.")
    return None


@app.post("/api/running/restart")
async def running_restart(body: RunningAction, request: Request):
    """Restart, if the state is still the one that the list showed. Never starts a server that is
    stopped. Answers like /api/docker."""
    refused = await _still_as_listed()
    if refused:
        return {"ok": False, "error": refused["error"]}
    try:
        await asyncio.to_thread(running.check, body.seen)
    except ListOutdated as e:
        raise _outdated("changed", str(e)) from e
    return await _docker_action("restart", _user(request))


@app.post("/api/running/restore")
async def running_restore(body: RunningRestore, request: Request):
    """Put back the files that the server started with. Never touches the server."""
    refused = await _still_as_listed()
    if refused:
        raise HTTPException(409, {"message": refused["error"], "outdated": "changed"})
    return await asyncio.to_thread(_restore, body, _user(request))


def _restore(body: RunningRestore, user: str) -> dict[str, Any]:
    try:
        restored = running.restore(body.sections, body.seen)
    except ListOutdated as e:
        raise _outdated("changed", str(e)) from e
    except KeyError as e:
        raise HTTPException(400, "Unknown config section") from e
    except NotRestorable as e:
        raise HTTPException(422, str(e)) from e
    except WriteFailed as e:
        raise _many_failed(e, ", ".join(e.states), user, "could not restore running settings",
                           "partly restored running settings") from e
    activity.record("restored running settings", detail=", ".join(restored), user=user)
    return {"restored": restored, "live": running.now()}


# ---------- UI ----------
app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")