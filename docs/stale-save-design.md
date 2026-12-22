# Saving over newer settings: technical design

Status: approved by the user on 2026-12-22. Written against commit `4b7ab18` on 2026-12-22. Covers [#49](https://github.com/Crooked-One/matts-acc-manager/issues/49).

It delivers [stale-save-ux.md](stale-save-ux.md), which is approved and which this document calls "the UX". Texts, buttons, groups and the requirements UX-1 to UX-20 and R1 to R21 are defined there and are not repeated here. Test plan: [stale-save-test-plan.md](stale-save-test-plan.md).

## 1. Summary

A tab keeps the settings it loaded. A save sends them along with the new ones and the names of the settings that the user changed. The server holds a lock, reads the file and compares, setting by setting:

- Nothing in the file would be undone: it writes, as today.
- Something would be undone: it writes nothing and answers 409 with the settings in three groups. The page shows the dialog. Its answer names the state of the file that the dialog described, and the server carries it out only if the file is still in that state.

What never happens:

- A save from a tab replaces a newer value that the user has not seen.
- A save or an apply of this app gets in between the check and the write.
- A password is sent, shown or logged because of a conflict.
- A new page saves without the check, not even against an older server.

**Out of scope:** the restart question (#52), live or not live (#36), typing lost on a tab change (#42, #50), an expired login (#9), removed nested items (#22), a preset applied in part (#23), unreadable replies in general (#41), text conversion by the form (#46), file names in "Not saved" and in "Save anyway?", and the version number.

## 2. Decisions

| Topic | Decision | Alternative, and why not | Decided by |
| --- | --- | --- | --- |
| How a stale save is detected | The page sends the values it loaded and a version. Equal versions: write. Otherwise the server compares the values | A version alone, as the issue suggests. Any other change would then be a question, or the server would have to send the whole newer file, passwords included, so that the page can compare | Design |
| What the version is | A SHA-256 of the settings, not of the bytes: the order of names and the layout do not matter, `true` is `1`, `2.0` is `2`, `null` is a missing setting. An unreadable file has a hash of its bytes. A missing file has `no file` | Modified time. Copies and network shares keep or round it, and it changes when the settings do not | Design |
| Who decides the groups | The server. It is the only one with all three sides and the lock | The page. It would need the newer passwords | Design |
| Who decides what the user changed | The page. It alone knows what its form filled in (5.3) | The server compares old and new. Every default that the form adds would become "yours" | Design |
| Where the combination is made | On the server, under the lock, from the file it has just compared | The page builds it and saves it. It has no newer passwords, and a second check would be needed | Design |
| The route | A new one, `PUT /api/config/{name}/save`, in which all facts are required | More fields in the old request. A bug that leaves one out, or an older server that ignores them, would save without the check and say "saved ✓" | Design |
| Old pages and scripts | `PUT /api/config/{name}` with `data` works as before | Refuse it. The UX accepts that it saves unchecked | User (UX) |
| How the version reaches the page | A header, `X-Config-Version`, on `GET /api/config/{name}` | In the body. The body is the file, and scripts read it. A header called `ETag` is changed by proxies that compress | Design |
| Lock | One `threading.RLock` in `ConfigStore`. Uvicorn runs one process, and `def` routes run in threads | One lock per file. An apply writes several | Design |
| Two backups in one second | The second is called `event.20261222-131500_02.json` | Microseconds in every name. It changes all names, for a rare case | Design |
| Tab after Save Unconflicted Changes | Read again from the server | The answer holds the settings. That is a second way to fill a tab, and an answer about a conflict that holds passwords | Design |
| Labels | Lists of fields for the rows of tables and cards, beside `FIELDS`. The forms take their labels from them | A second table of names for the dialog. It would drift apart from the forms | Design |

### Settled with this design

The UX left these open. The user decided the first one and approved the others with this design.

| # | Question | Built as | Alternative |
| --- | --- | --- | --- |
| 1 | Free text in the box. Preview beautifies text: `gold_cup` is shown as "Gold Cup", and `cfg/list.json` as "Cfg/List.Json". UX-19 wants the same value in the box. UX-9 wants the edit in full, because the box holds the only copy, and a beautified text cannot be entered again correctly | **The box shows free text exactly as typed.** The dialog and Preview stay as Preview is today | Beautified in the box too: leave `full ? v :` out of `fmtVal()` |
| 2 | Text emptied in the form is stored as `""`, not removed. Preview shows it as nothing at all. The UX example shows "League → — [removed]" | "—" in all three places, with the tag "removed" in the dialog and the box | — |
| 3 | Preview still counts `true → 1` as a change (R19), and both are "On" | If both values have the same text in the form, both are shown as in the file: "Refuelling Allowed: true → 1" | "On → On" |
| 4 | A car that was added | One line in the dialog, as in Preview. Setting by setting in the box | — |
| 5 | An older box when another save adds a new one, or when a load fails | It stays, below the new one. It goes with Dismiss, Load Newer Settings, an apply in this page, or a page reload | — |

## 3. Data

**Kept by the page, per tab:** `base` (the settings loaded or last saved), `version`, and `edits` (names of settings changed before the last switch of views). Nothing is stored in the browser.

**Request**, `PUT /api/config/{name}/save`. `data`, `version`, `base` and `changed` are required, although `base` may be `null`:

| Field | Holds |
| --- | --- |
| `data` | The settings to save |
| `version` | From the same read as `base`. The page sends `"unknown"` if it has none, and the server then goes by `base` |
| `base` | The settings loaded. The defaults if the file did not exist, `null` in repair mode |
| `changed` | Names of the settings that the user changed. It decides only the group, never whether the server asks |
| `choice` | Only as an answer: `"unconflicted"` or `"all"` |
| `seen` | Only as an answer: the version that the dialog described |

**Answers:**

| Status | When | Body |
| --- | --- | --- |
| 200 | Written. One backup, one log line | As before, and the new `version` |
| 409 | Asked. Nothing written, no backup, no log line | `detail.message` and `detail.changed`: `state` (`changed`, `deleted`, `unreadable`), `version`, `settings` |
| 422 | Values refused, or the file cannot be checked | As before |

`settings` is a list of `{key, group, now}`. The group is `conflict`, `elsewhere` or `yours`. `now` is the newer value. It is missing if the setting is gone, and always for `yours`. The old and the user's values are not sent, because the page has them.

**Passwords.** In `now`, every value whose name contains "password", at any depth and in any case, is replaced by "changed (not shown)" or "(not shown)". The page does the same with its own values before it draws them. FastAPI's own answer to a request that is not valid repeats the request, so a handler now cuts that out for all routes. The log has only the section name.

What this protects: the screen, screenshots, error reports and logs. What it does not: anyone who is signed in can read all passwords through `GET /api/config/settings`, which the Server tab needs. The version is a hash without a key. Whoever has it and knows every other setting could test guesses for a weak password, but it is sent only to people who are signed in, and it is never logged.

## 4. Backend

Apply the code of sections 4 to 6 with `python3 docs/qa_run.py apply docs/stale-save-design.md`.

### 4.1 Comparing

A setting is one top-level key (UX section 4). For each key, with *old* = `base`, *new* = the file and *mine* = `data`:

| old and new | new and mine | In `changed` | Group |
| --- | --- | --- | --- |
| any | same | any | none: nothing to undo and nothing to add |
| same | differ | yes | `yours` |
| same | differ | no | none: the form filled it in |
| differ | differ | yes, and old and mine differ | `conflict` |
| differ | differ | otherwise | `elsewhere` |

The two groups in the last rows are by definition what writing `data` would undo (UX-6), whatever the page says in `changed`. A missing key is `None`. A file or a `base` that is no object, such as `[]`, counts as having no settings.

```python file=app/config_compare.py
"""Compares three versions of one config section, setting by setting: what a tab loaded, what
the file holds now, and what the tab wants to save.

A setting is one top-level key. A list, or a group of settings nested under one name, counts
as a whole. The page compares with the same rules (sameSetting() in app.js).
"""
from __future__ import annotations

import json
from typing import Any

COMBINED = "unconflicted"  # the answer that saves the changes which do not conflict
NOT_SHOWN, SECRET_CHANGED = "(not shown)", "changed (not shown)"


def _comparable(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _comparable(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_comparable(v) for v in value]
    if isinstance(value, bool) or (isinstance(value, float) and value.is_integer()):
        return int(value)
    return value


def canonical(value: Any) -> str:
    """Text that is equal for values that count as the same: true is 1, 2.0 is 2, null is a
    missing setting, and the order of names does not matter."""
    return json.dumps(_comparable(value), sort_keys=True)


def same(a: Any, b: Any) -> bool:
    return canonical(a) == canonical(b)


def without_passwords(value: Any, before: Any, key: str = "") -> Any:
    """`value` with every password in it replaced by whether it differs from `before`."""
    if "password" in key.lower():
        return None if value is None else NOT_SHOWN if same(value, before) else SECRET_CHANGED
    if isinstance(value, dict):
        old = before if isinstance(before, dict) else {}
        return {k: without_passwords(v, old.get(k), k) for k, v in value.items()}
    if isinstance(value, list):
        old = before if isinstance(before, list) else []
        return [without_passwords(v, old[i] if i < len(old) else None) for i, v in enumerate(value)]
    return value


def compare(base: Any, now: Any, data: dict[str, Any], changed: list[str]) -> list[dict[str, Any]]:
    """The settings a person has to know about before saving `data`, as {"key", "group"}:

    elsewhere   changed in the file only: saving `data` would undo it
    conflict    changed in the file and by the user, to different values
    yours       changed by the user only

    The first two together are exactly what saving `data` would undo. They also carry "now",
    the value in the file without passwords, unless the setting is gone. `changed` comes from
    the page: it knows which differences are the user's and which its form filled in."""
    base = base if isinstance(base, dict) else {}
    now = now if isinstance(now, dict) else {}
    out = []
    for key in dict.fromkeys([*now, *base, *data]):  # in the order of the file
        old, new, mine = base.get(key), now.get(key), data.get(key)
        if same(new, mine):
            continue
        by_user = key in changed and not same(old, mine)
        if same(old, new):
            if by_user:
                out.append({"key": key, "group": "yours"})
            continue
        found = {"key": key, "group": "conflict" if by_user else "elsewhere"}
        if new is not None:
            found["now"] = without_passwords(new, old, key)
        out.append(found)
    return out


def combine(now: Any, data: dict[str, Any], settings: list[dict[str, Any]]) -> dict[str, Any]:
    """The newest settings with the user's changes that do not conflict. `settings` is the
    answer of compare() for the same values."""
    mine = [s["key"] for s in settings if s["group"] == "yours"]
    if not mine:
        raise ValueError("None of your changes can be saved without undoing a newer one")
    out = dict(now) if isinstance(now, dict) else {}
    for key in mine:
        if data.get(key) is None:
            out.pop(key, None)
        else:
            out[key] = data[key]
    return out
```

### 4.2 Checking, writing and backups

`save()` in one hold of the lock: read, compare, ask or combine, check the values, back up, write.

| The tab loaded | The file now | Result without `choice` |
| --- | --- | --- |
| Any | Same version | Written |
| Settings, or defaults of a missing file | Other settings | Asked if anything would be undone, else written |
| Settings | Missing | Asked, `deleted` |
| Defaults of a missing file | Still missing | Written, no backup |
| Settings | Unreadable | Asked, `unreadable` |
| Unreadable text (repair) | Other text, or missing | Asked |
| Unreadable text (repair) | Readable by now | Written if it holds the same settings as `data`, else asked |

With `choice`, the version of the file must equal `seen`. Otherwise it is asked again, also when the file went back to what the tab had loaded. A file that parses but cannot be sent or compared (`NaN`, a lone surrogate, extreme nesting) counts as unreadable. A file that cannot be opened gives a 422 with a reason (UX-14).

**Everything that writes a live file:** `write()`, used by the old route, `save()` and `write_many()`. Only `presets_apply()` calls `write_many()`; it holds the lock from its first read. An import writes only a preset. No other code writes to `cfg/`. Reads take the lock as well, because `write_bytes()` empties a file before it fills it, and a tab that loads at that moment would open in repair mode.

**What the lock cannot do:** it does not stop programs outside the app. One that writes in the few milliseconds between the check and the write is overwritten without a question. Its version is still in the backup unless it wrote after the backup was made.

**Backups.** Names stay as they are, and a name that exists gets `_02`, `_03`. `_` sorts after `.`, so the order by name is still the order by time. Nothing in the app reads the names. #36 plans to find a backup by its modified time, which `copy2` keeps, and lists the overwritten backup as a weak spot. This removes it.

```python file=app/config_store.py
<<<<<<<
import json
import shutil
from pathlib import Path
from typing import Any

from .config_rules import ConfigProblems, check_file
=======
import hashlib
import json
import shutil
import threading
from pathlib import Path
from typing import Any, NamedTuple

from .config_compare import COMBINED, canonical, combine, compare, same
from .config_rules import MAX_DEPTH, ConfigProblems, check_file, problem, too_deep
>>>>>>>
<<<<<<<
    def __init__(self, name: str, filename: str, error: json.JSONDecodeError, text: str):
        self.name, self.text, self.line, self.column = name, text, error.lineno, error.colno
        super().__init__(f"{filename} is not valid JSON: {error.msg} (line {error.lineno}, column {error.colno})")
=======
    def __init__(self, name: str, filename: str, error: json.JSONDecodeError, text: str, version: str):
        self.name, self.text, self.line, self.column = name, text, error.lineno, error.colno
        self.version = version
        super().__init__(f"{filename} is not valid JSON: {error.msg} (line {error.lineno}, column {error.colno})")


# States of a live file, as a refused save reports them.
CHANGED, DELETED, UNREADABLE = "changed", "deleted", "unreadable"
NO_FILE = "no file"  # the version of a file that does not exist


def _bytes_version(raw: bytes) -> str:
    """Names the content of a file that cannot be read or compared."""
    return "bytes-" + hashlib.sha256(raw).hexdigest()


def _settings_version(settings: Any, raw: bytes = b"") -> str:
    """Names the settings in a file, whatever its layout."""
    try:
        return "settings-" + hashlib.sha256(canonical(settings).encode()).hexdigest()
    except RecursionError:  # nested far deeper than any save allows
        return _bytes_version(raw)


class Live(NamedTuple):
    """What one read of a live file found. `settings` is for the state CHANGED only."""
    state: str
    version: str
    settings: Any = None


class ConfigChanged(ValueError):
    """Raised instead of writing anything when a save would undo a newer change. `settings`
    is the answer of compare(), or empty when the file cannot be compared."""

    def __init__(self, live: Live, settings: list[dict[str, Any]]):
        self.state, self.version, self.settings = live.state, live.version, settings
        super().__init__("Nothing was saved, because the settings were changed after they were loaded.")
>>>>>>>
<<<<<<<
        self.backup_dir = self.cfg_dir.parent / "cfg-backups"

=======
        self.backup_dir = self.cfg_dir.parent / "cfg-backups"
        # Held from reading a file until it is written, by everything that writes one: the
        # routes run in threads. Reentrant, because write_many() and save() call write().
        self.lock = threading.RLock()

>>>>>>>
<<<<<<<
        p = self.path_for(name)
        if not p.is_file():
            # Missing files (optional ones especially) fall back to sensible
            # defaults so the GUI can present a full form from the start.
            return default_for(name)
        text = self._decode(p.read_bytes())
        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            raise ConfigUnreadable(name, p.name, e, text) from e
=======
        return self.read_with_version(name)[0]

    def read_with_version(self, name: str) -> tuple[dict[str, Any], str]:
        """The settings and their version, both from one read of the file."""
        p = self.path_for(name)
        with self.lock:  # never a file that is half written
            if not p.is_file():
                # Missing files (optional ones especially) fall back to sensible
                # defaults so the GUI can present a full form from the start.
                return default_for(name), NO_FILE
            raw = p.read_bytes()
        text = self._decode(raw)
        try:
            settings = json.loads(text)
        except json.JSONDecodeError as e:
            raise ConfigUnreadable(name, p.name, e, text, _bytes_version(raw)) from e
        return settings, _settings_version(settings, raw)

    def _live(self, name: str) -> Live:
        """The file as it is now, for save()."""
        p = self.path_for(name)
        try:
            if not p.is_file():
                return Live(DELETED, NO_FILE)
            raw = p.read_bytes()
        except OSError as e:
            raise ValueError(f"{p.name} could not be checked, so nothing was saved: {e.strerror}") from e
        try:
            settings = json.loads(self._decode(raw))
            canonical(settings)  # refuses what compare() could not go through
            json.dumps(settings, ensure_ascii=False, allow_nan=False).encode()  # what an answer cannot hold
        except (ValueError, RecursionError):
            return Live(UNREADABLE, _bytes_version(raw))
        return Live(CHANGED, _settings_version(settings), settings)
>>>>>>>
<<<<<<<
        dest = self.backup_dir / f"{p.stem}.{stamp}{p.suffix}"
=======
        dest, n = self.backup_dir / f"{p.stem}.{stamp}{p.suffix}", 1
        while dest.exists():  # a second write within this second, or the clock was set back
            n += 1
            dest = self.backup_dir / f"{p.stem}.{stamp}_{n:02}{p.suffix}"  # "_" sorts after "."
>>>>>>>
<<<<<<<
        backup_path = self._backup(name) if backup else None
        self.cfg_dir.mkdir(parents=True, exist_ok=True)
        payload = "\ufeff" + json.dumps(data, indent=2, ensure_ascii=False)
        p.write_bytes(payload.encode("utf-16-le"))
        return {"written": str(p), "bytes": p.stat().st_size, "backup": str(backup_path) if backup_path else None}
=======
        payload = "\ufeff" + json.dumps(data, indent=2, ensure_ascii=False)
        with self.lock:
            backup_path = self._backup(name) if backup else None
            self.cfg_dir.mkdir(parents=True, exist_ok=True)
            p.write_bytes(payload.encode("utf-16-le"))
            size = p.stat().st_size
        return {"written": str(p), "bytes": size, "backup": str(backup_path) if backup_path else None}

    def save(self, name: str, data: dict[str, Any], version: str, base: Any, changed: list[str],
             choice: str | None = None, seen: str = "") -> dict[str, Any]:
        """Write one file for a tab that loaded it earlier, unless that would undo a newer
        change. Then nothing is written and ConfigChanged is raised.

        version, base   what the tab loaded; base is None if that was not valid JSON
        changed         the settings that the user changed in the tab
        choice, seen    the user's answer to an earlier ConfigChanged, and its version:
                        COMBINED writes the newest settings with the user's changes that do
                        not conflict, any other choice writes `data` as it is
        """
        if too_deep(data, MAX_DEPTH - 1):  # before anything here goes through it level by level
            raise ConfigProblems([problem(name, "", "is nested too deeply")])
        with self.lock:
            live = self._live(name)
            try:
                settings = compare(base, live.settings, data, changed) \
                    if live.state == CHANGED and base is not None else []
                if choice:
                    ask = seen != live.version
                elif version == live.version:
                    ask = False
                elif live.state != CHANGED:
                    ask = True
                elif base is None:
                    ask = not same(live.settings, data)
                else:
                    ask = any(s["group"] != "yours" for s in settings)
            except RecursionError as e:
                raise ValueError("The settings are nested too deeply to compare, so nothing was saved") from e
            if ask:
                raise ConfigChanged(live, settings)
            if choice == COMBINED:
                data = combine(live.settings, data, settings)
            result = self.write(name, data)
        return {**result, "version": _settings_version(data)}
>>>>>>>
<<<<<<<
        for name, data in changes.items():
            self.write(name, data)
=======
        with self.lock:
            for name, data in changes.items():
                self.write(name, data)
>>>>>>>
```

### 4.3 Routes

```python file=app/main.py
<<<<<<<
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
=======
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
>>>>>>>
<<<<<<<
from .config_store import CONFIG_FILES, ConfigStore, ConfigUnreadable
=======
from .config_store import CONFIG_FILES, ConfigChanged, ConfigStore, ConfigUnreadable
>>>>>>>
<<<<<<<
class ConfigUpdate(BaseModel):
    data: dict
=======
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
>>>>>>>
<<<<<<<
def get_config(name: str):
    try:
        return store.read(name)
    except ConfigUnreadable as e:  # the page offers the text for repair
        text = e.text if len(e.text) <= MAX_IMPORT_BYTES else None
        raise HTTPException(422, {"message": str(e), "unreadable": {
            "line": e.line, "column": e.column, "text": text}}) from e
=======
def get_config(name: str, response: Response):
    try:
        settings, version = store.read_with_version(name)
        response.headers["X-Config-Version"] = version  # not in the body, which is the file
        return settings
    except ConfigUnreadable as e:  # the page offers the text for repair
        text = e.text if len(e.text) <= MAX_IMPORT_BYTES else None
        raise HTTPException(422, {"message": str(e), "unreadable": {
            "line": e.line, "column": e.column, "text": text, "version": e.version}}) from e
>>>>>>>
<<<<<<<
    try:
        result = store.write(name, body.data)
    except FileNotFoundError as e:
        raise HTTPException(404, str(e)) from e
    except KeyError as e:
        raise HTTPException(400, str(e)) from e
=======
    """Replace a file whatever it holds by now, for scripts and for pages opened before
    save_config() existed."""
    return _write_config(name, request, lambda: store.write(name, body.data))


@app.put("/api/config/{name}/save")
def save_config(name: str, body: ConfigSave, request: Request):
    """Save from a tab. 409 if that would undo a change made after the tab loaded the file.
    A route of its own: a server without the check then refuses it instead of saving."""
    return _write_config(name, request, lambda: store.save(
        name, body.data, body.version, body.base, body.changed, body.choice, body.seen))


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
>>>>>>>
<<<<<<<
    # cannot leave the server half changed.
    merged = {}
    for section, values in configs.items():
        try:
            current = store.read(section)
        except ConfigUnreadable as e:
            problems.append(problem(section, "", str(e)))
            continue
        if not isinstance(current, dict):
            problems.append(problem(section, "", "must be a JSON object"))
            continue
        merged[section] = {**current, **values}
    problems += [p for section, values in merged.items() for p in store.validate(section, values)]
    if problems:
        raise _refused(ConfigProblems(problems), "No changes were made. Fix these current settings in "
                       "their tabs, then apply the preset again.")
    store.write_many(merged)
=======
    # cannot leave the server half changed. No save may come between reading and writing.
    merged = {}
    with store.lock:
        for section, values in configs.items():
            try:
                current = store.read(section)
            except ConfigUnreadable as e:
                problems.append(problem(section, "", str(e)))
                continue
            if not isinstance(current, dict):
                problems.append(problem(section, "", "must be a JSON object"))
                continue
            merged[section] = {**current, **values}
        problems += [p for section, values in merged.items() for p in store.validate(section, values)]
        if problems:
            raise _refused(ConfigProblems(problems), "No changes were made. Fix these current settings in "
                           "their tabs, then apply the preset again.")
        store.write_many(merged)
>>>>>>>
```

**Traps:**

- `base` and the other three must have no default in `ConfigSave`. With one, a page that forgets a field would save unchecked.
- `base: null` means repair mode. For a file that holds `null`, the page must send `{}`.
- Refuse `data` that is nested too deeply before comparing. The comparison is recursive.
- `choice` with a wrong `seen` must ask even if nothing would be undone (UX-5).
- Do not move the combination in front of the lock, and do not check the values before the comparison: the dialog comes first, then the problem list.

## 5. Frontend

### 5.1 Names and values

`SESSION_FIELDS`, `DRIVER_FIELDS`, `ENTRY_FIELDS` and `BOP_FIELDS` hold the label, the hint and the options of each column or field. Until now these existed only inside the code that draws the tables and cards. That code now reads them, so a label has one source. `fieldsOf(file)` gives all settings of a file, and a list in it carries the `fields` of its rows.

`changesIn()` still walks through the lists by position. It returns objects instead of arrays, with the label in the name. `fmtVal()` picks the value text:

| Value | Text |
| --- | --- |
| Missing, `null`, or empty text outside a list | — |
| Tick box, 0, 1, `true`, `false` | Off, On |
| A field with options | The label of the option. A value without one, as in Preview today |
| Text | Beautified, as today. In lists in quotes, with `\"` and `\\` as in JSON. In the box exactly as typed, in lists with a quote on each side |
| Anything else | JSON, cut after 57 characters, except in the box |

Preview calls `changesIn()` without options and `diffRow()` without `words`, so its rows, their order and their tags stay as they are. The dialog and the box compare with `sameSetting()`, for which `true` and `1` are the same. New rows are expanded only for the box.

```js file=app/static/app.js
<<<<<<<
const CONFIG_TABS = [
=======
/* Fields of the rows in lists. The tables and cards take their labels from here, and so do the
   comparisons in the save dialog and in a preset's Preview. */
const SESSION_FIELDS = [
  { key: "sessionType", label: "Type", options: SESSION_TYPES, hint: "P = Practice, Q = Qualifying, R = Race" },
  { key: "dayOfWeekend", label: "Day", options: SESSION_DAYS, hint: "Which weekend day the session runs on — affects grip and weather simulation" },
  { key: "hourOfDay", label: "Hour", hint: "Session start hour (0-23)" },
  { key: "sessionDurationMinutes", label: "Duration (min)", hint: "Session length in minutes" },
  { key: "timeMultiplier", label: "Time Multiplier", hint: "How fast session time advances relative to real time (0-24)" },
];
const DRIVER_FIELDS = [
  { key: "playerID", label: "Steam64 ID", hint: "Player's Steam ID with an 'S' in front, e.g. S76561198000000000" },
  { key: "firstName", label: "First Name", hint: "Used when overriding driver info" },
  { key: "lastName", label: "Last Name", hint: "Used when overriding driver info" },
  { key: "shortName", label: "Short Name", hint: "In-car HUD name, used when overriding driver info" },
  { key: "driverCategory", label: "Category", options: DRIVER_CATEGORIES, hint: "Driver rating category (bronze to platinum)" },
  { key: "nationality", label: "Nationality", options: NATIONALITIES, hint: "Not in the Kunos handbook, so the game may ignore it" },
];
const ENTRY_FIELDS = [
  { key: "raceNumber", label: "Race Number", hint: "1–998, blank = driver picks" },
  { key: "forcedCarModel", label: "Car", options: CARS },
  { key: "ballastKg", label: "Ballast (kg)", hint: "-40 to 100" },
  { key: "restrictor", label: "Restrictor (%)", hint: "0–20" },
  { key: "defaultGridPosition", label: "Grid Position", hint: "blank = auto without qualy" },
  { key: "customCar", label: "Custom Car", hint: "livery file in cfg/cars/" },
  { key: "overrideCarModelForCustomCar", label: "Override Custom Car Model", options: [[1, "On"], [0, "Off"], [undefined, "Default (On)"]], flag: true,
    hint: "Only used with a Custom Car. On: everyone drives the car model in that file. Off: the driver picks the car, and only the team name and livery are applied." },
  { key: "overrideDriverInfo", label: "Override Driver Info", type: "toggle", hint: "Use the names and category below instead of the player's own" },
  { key: "isServerAdmin", label: "Server Admin", type: "toggle", hint: "Automatically elevated to server admin when this driver joins" },
  { key: "drivers", fields: DRIVER_FIELDS },
];
const BOP_FIELDS = [
  { key: "track", label: "Track", options: TRACKS, hint: "Circuit this BoP entry applies to" },
  { key: "carModel", label: "Car", options: BOP_CARS, hint: "Car model this BoP entry applies to" },
  { key: "ballastKg", label: "Ballast (kg)", hint: "Kilograms added for this track/car combination" },
  { key: "restrictor", label: "Restrictor (%)", hint: "Engine power reduction in %" },
];
const FORCE_ENTRY_LIST = { key: "forceEntryList", label: "Force Entry List", type: "toggle", hint: "Reject drivers not on the list — private servers only" };

/* Every setting of a file that the form has a label for. `fields`: the settings of a row in a list. */
const fieldsOf = (file) => [...(FIELDS[file] || []), ...({
  event: [{ key: "sessions", fields: SESSION_FIELDS }],
  entrylist: [FORCE_ENTRY_LIST, { key: "entries", fields: ENTRY_FIELDS }],
  bop: [{ key: "entries", fields: BOP_FIELDS }],
}[file] || [])];
/* The options of a field as [[value, label], …]. */
const optionsOf = (field) => field.options.map((o) => (Array.isArray(o) ? o : [o, prettyName(o)]));
/* Labels of a table's columns. The texts are ours, so they may go in as HTML. */
const headCells = (fields) => fields.map((f) => `<th>${f.label} ${tipHtml(f.hint)}</th>`).join("");

const CONFIG_TABS = [
>>>>>>>
<<<<<<<
      const opts = f.options.map((opt) => (Array.isArray(opt) ? opt : [opt, prettyName(opt)]));
      input = pickList(opts, val, { "data-key": f.key });
=======
      input = pickList(optionsOf(f), val, { "data-key": f.key });
>>>>>>>
<<<<<<<
    table.innerHTML = `<thead><tr><th>Type ${tipHtml("P = Practice, Q = Qualifying, R = Race")}</th><th>Day ${tipHtml("Which weekend day the session runs on — affects grip and weather simulation")}</th><th>Hour ${tipHtml("Session start hour (0-23)")}</th><th>Duration (min) ${tipHtml("Session length in minutes")}</th><th>Time Multiplier ${tipHtml("How fast session time advances relative to real time (0-24)")}</th><th></th></tr></thead><tbody></tbody>`;
=======
    table.innerHTML = `<thead><tr>${headCells(SESSION_FIELDS)}<th></th></tr></thead><tbody></tbody>`;
>>>>>>>
<<<<<<<
  forceLabel.appendChild(document.createTextNode("Force Entry List"));
  forceLabel.appendChild(tipIcon("Reject drivers not on the list — private servers only"));
=======
  forceLabel.appendChild(document.createTextNode(FORCE_ENTRY_LIST.label));
  forceLabel.appendChild(tipIcon(FORCE_ENTRY_LIST.hint));
>>>>>>>
<<<<<<<
  const row = el("div", { class: "form-grid" });
  const mkField = (label, input, hint) => {
    const f = el("div", { class: "field" });
=======
  const row = el("div", { class: "form-grid" });
  const fieldOf = (key) => ENTRY_FIELDS.find((f) => f.key === key);
  const mkField = (key, input) => {
    const { label, hint } = fieldOf(key);
    const f = el("div", { class: "field" });
>>>>>>>
<<<<<<<
  adminLabel.appendChild(document.createTextNode("Server Admin"));
  adminLabel.appendChild(tipIcon("Automatically elevated to server admin when this driver joins"));
  adminWrap.append(admin, adminLabel);

  const customModel = pickList([[1, "On"], [0, "Off"], [undefined, "Default (On)"]],
=======
  adminLabel.appendChild(document.createTextNode(fieldOf("isServerAdmin").label));
  adminLabel.appendChild(tipIcon(fieldOf("isServerAdmin").hint));
  adminWrap.append(admin, adminLabel);

  const customModel = pickList(fieldOf("overrideCarModelForCustomCar").options,
>>>>>>>
<<<<<<<
  overrideWrap.append(override, el("label", {}, "Override Driver Info",
    tipIcon("Use the names and category below instead of the player's own")));

  row.append(
    mkField("Race Number", raceNumber, "1–998, blank = driver picks"),
    mkField("Car", car),
    mkField("Ballast (kg)", ballast, "-40 to 100"),
    mkField("Restrictor (%)", restrictor, "0–20"),
    mkField("Grid Position", gridPos, "blank = auto without qualy"),
    mkField("Custom Car", customCar, "livery file in cfg/cars/"),
    mkField("Override Custom Car Model", customModel, "Only used with a Custom Car. On: everyone drives the car model in that file. Off: the driver picks the car, and only the team name and livery are applied."),
=======
  overrideWrap.append(override, el("label", {}, fieldOf("overrideDriverInfo").label, tipIcon(fieldOf("overrideDriverInfo").hint)));

  row.append(
    mkField("raceNumber", raceNumber),
    mkField("forcedCarModel", car),
    mkField("ballastKg", ballast),
    mkField("restrictor", restrictor),
    mkField("defaultGridPosition", gridPos),
    mkField("customCar", customCar),
    mkField("overrideCarModelForCustomCar", customModel),
>>>>>>>
<<<<<<<
    <th>Steam64 ID ${tipHtml("Player's Steam ID with an 'S' in front, e.g. S76561198000000000")}</th>
    <th>First Name ${tipHtml("Used when overriding driver info")}</th>
    <th>Last Name ${tipHtml("Used when overriding driver info")}</th>
    <th>Short Name ${tipHtml("In-car HUD name, used when overriding driver info")}</th>
    <th>Category ${tipHtml("Driver rating category (bronze to platinum)")}</th>
    <th>Nationality ${tipHtml("Not in the Kunos handbook, so the game may ignore it")}</th>
=======
    ${headCells(DRIVER_FIELDS)}
>>>>>>>
<<<<<<<
  table.innerHTML = `<thead><tr><th>Track ${tipHtml("Circuit this BoP entry applies to")}</th><th>Car ${tipHtml("Car model this BoP entry applies to")}</th><th>Ballast (kg) ${tipHtml("Kilograms added for this track/car combination")}</th><th>Restrictor (%) ${tipHtml("Engine power reduction in %")}</th><th></th></tr></thead><tbody></tbody>`;
=======
  table.innerHTML = `<thead><tr>${headCells(BOP_FIELDS)}<th></th></tr></thead><tbody></tbody>`;
>>>>>>>
<<<<<<<
/* Human-readable preview of a config value for the diff rows. */
function fmtVal(v, exact = false) {
  if (v == null) return "—";
  const s = typeof v === "string" && !exact ? prettyName(v) : JSON.stringify(v);
  return s.length > 60 ? s.slice(0, 57) + "…" : s;
}

/* One change row: key, then old → new (or just new + a "new" tag). `exact` shows text in
   quotes as it is stored, for names and file names. */
function diffRow(key, oldV, newV, exact = false) {
  const row = el("div", { class: "diff-row" });
  row.appendChild(el("span", { class: "diff-key" }, key));
  const vals = el("span", { class: "diff-vals" });
  if (oldV == null) {
    vals.appendChild(el("span", { class: "diff-new" }, fmtVal(newV, exact)));
    vals.appendChild(el("span", { class: "diff-tag" }, "new"));
  } else {
    vals.appendChild(el("span", { class: "diff-old" }, fmtVal(oldV, exact)));
    vals.appendChild(el("span", { class: "diff-arrow" }, "→"));
    vals.appendChild(el("span", { class: "diff-new" }, fmtVal(newV, exact)));
  }
  row.appendChild(vals);
  return row;
}

/* The changes between two values of a setting, as [name, old, new, exact]. Lists of rows are compared
   row by row, by position, because Apply replaces the whole list:
   ["Entry 2 › Driver 1 › nationality", 2, 14]. */
const ROW_NAMES = { entries: "Entry", sessions: "Session", drivers: "Driver" };
function changesIn(key, before, after, prefix = "") {
  const same = (a, b) => (a == null && b == null) || JSON.stringify(a) === JSON.stringify(b);
  const plain = (v) => v !== null && typeof v === "object" && !Array.isArray(v);
  if (same(before, after)) return [];
  if (!ROW_NAMES[key] || !Array.isArray(before) || !Array.isArray(after)) return [[prefix + key, before, after, prefix !== ""]];
  const out = [];
  for (let i = 0; i < Math.max(before.length, after.length); i++) {
    const [a, b, name] = [before[i], after[i], `${prefix}${ROW_NAMES[key]} ${i + 1}`];
    if (plain(a) && plain(b)) {
      for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) out.push(...changesIn(k, a[k], b[k], name + " › "));
    } else if (!same(a, b)) out.push([name, a, b, true]);
=======
/* A config value as the comparisons show it: as the form does for a tick box or a list to pick from,
   else as it is stored. `exact` shows text in quotes, for text in lists. `full` never shortens or
   beautifies it: text in lists then has quotes around it, and nothing else is added. */
function fmtVal(v, { field, exact = false, full = false } = {}) {
  if (v == null || (v === "" && !exact)) return "—";
  if (field?.type === "toggle" && [0, 1, true, false].includes(v)) return Number(v) ? "On" : "Off";
  if (field?.options) {
    const options = optionsOf(field), value = listValue(options, field.flag && typeof v === "boolean" ? Number(v) : v);
    const option = options.find(([o]) => o === value);
    if (option) return option[1];
  }
  const s = typeof v !== "string" ? JSON.stringify(v) : full ? (exact ? `"${v}"` : v) : exact ? JSON.stringify(v) : prettyName(v);
  return s.length > 60 && !full ? s.slice(0, 57) + "…" : s;
}

/* One change as a row: name, then old → new (or just new + a "new" tag). `change` comes from
   changesIn(). how: `full` as in fmtVal(); `tag` says whose change it is; `words` adds the words that
   a screen reader needs, and a tag for a setting that is gone. `second`: another change of the same
   setting, as [change, how]. */
function diffRow(change, how = {}, second = null) {
  const row = el("div", { class: "diff-row" }, el("span", { class: "diff-key" }, change.name));
  const vals = [diffVals(change, how), ...(second ? [diffVals(...second)] : [])];
  row.appendChild(second ? el("div", { class: "diff-sides" }, ...vals) : vals[0]);
  return row;
}

function diffVals({ field, before, after, exact, secret }, { full, tag, words } = {}) {
  const vals = el("span", { class: "diff-vals" });
  const add = (cls, text) => vals.append(el("span", { class: cls }, text));
  const say = (text) => { if (words) add("sr-only", text); };
  if (secret) add("diff-new", "changed (not shown)");
  else {
    let texts = [before, after].map((v) => fmtVal(v, { field, exact, full }));
    // Different in the file but alike in the form, such as true and 1: say what the file has.
    if (texts[0] === texts[1]) texts = [before, after].map((v) => (v == null ? "—" : fmtVal(v, { exact: true, full })));
    if (before != null) {
      say("from ");
      add("diff-old", texts[0]);
      add("diff-arrow", "→");
      say(" to ");
    }
    add("diff-new", texts[1]);
    if (before == null) add("diff-tag", "new");
    if (words && texts[1] === "—") add("diff-tag gone", "removed");
  }
  if (tag) add("diff-tag " + tag, tag);
  return vals;
}

/* The changes between two values of the setting `key`, as [{ name, field, before, after, exact, secret,
   inList }]. `fields` are the settings of its level, see fieldsOf(). Names are the labels of the form;
   a setting without one keeps its own name. Lists of rows are compared row by row, by position,
   because a save or an apply replaces the whole list: "Entry 2 › Driver 1 › Nationality", 2, 14.
   how: `same` compares two values; `expand` lists a new row setting by setting. */
const ROW_NAMES = { entries: "Entry", sessions: "Session", drivers: "Driver" };
const sameJson = (a, b) => (a == null && b == null) || JSON.stringify(a) === JSON.stringify(b);
function changesIn(fields, key, before, after, how = {}, prefix = "") {
  const { same = sameJson, expand = false } = how;
  const field = fields?.find((f) => f.key === key);
  const change = (name, a, b, more) => ({ name: prefix + name, before: a, after: b, exact: prefix !== "", inList: prefix !== "", ...more });
  if (same(before, after)) return [];
  const old = expand && before == null ? [] : before;
  if (!ROW_NAMES[key] || !Array.isArray(old) || !Array.isArray(after)) {
    return [change(field?.label || key, before, after, { field, secret: isPassword(key) })];
  }
  const out = [];
  for (let i = 0; i < Math.max(old.length, after.length); i++) {
    const [a, b, name] = [old[i], after[i], `${ROW_NAMES[key]} ${i + 1}`];
    if (same(a, b)) continue;
    const from = expand && a == null ? {} : a;
    const had = out.length;
    if (isRow(from) && isRow(b)) {
      for (const k of new Set([...Object.keys(from), ...Object.keys(b)])) out.push(...changesIn(field?.fields, k, from[k], b[k], how, `${prefix}${name} › `));
      if (a != null || out.length > had) continue; // else a new row that is empty
    }
    out.push(change(name, a, b, { exact: true, inList: true }));
>>>>>>>
<<<<<<<
        if (!(key in cur)) rows.push([key, null, val]);
        else rows.push(...changesIn(key, cur[key], val));
      }
      if (!rows.length) continue;
      changes += rows.length;
      box.appendChild(el("div", { class: "diff-section" }, sectionLabel(section)));
      for (const r of rows.slice(0, MAX_PREVIEW_ROWS)) box.appendChild(diffRow(...r));
=======
        const fields = fieldsOf(section), field = fields.find((f) => f.key === key);
        if (!(key in cur)) rows.push({ name: field?.label || key, field, before: null, after: val });
        else rows.push(...changesIn(fields, key, cur[key], val));
      }
      if (!rows.length) continue;
      changes += rows.length;
      box.appendChild(el("div", { class: "diff-section" }, sectionLabel(section)));
      for (const r of rows.slice(0, MAX_PREVIEW_ROWS)) box.appendChild(diffRow(r));
>>>>>>>
```

### 5.2 Loading a tab

`loadConfig()` is split, so that Load Newer Settings can read first and touch the tab only when it has the answer (UX-8): `readConfig()` reads, `showConfig()` fills the tab, `showLoadError()` shows Try Again.

| Read | `data` | `version` | `base` |
| --- | --- | --- | --- |
| Normal, also UTF-8 | The file | Header | The same |
| Missing file | Defaults | `no file`, header | The defaults |
| Unreadable, also above the size limit for repair | `{}` | In the error, beside `text` | `null` |
| Top level not an object | The file | Header | `{}` |
| Failed | No form and no Save | — | — |
| After a save | — | In the answer | What was sent |
| After an apply | Read again | Header | The file |

The values and the version come in one answer, from one read. The request for the problems is a second read and only fills the warning.

`notSaved` keeps the lists for the boxes per file, outside the tab. A box therefore survives the reload that follows a save of a file with problems, a repair, and a load that failed. `reloadConfigTabs()` clears it.

```js file=app/static/app.js
<<<<<<<
let liveTimer = null;
=======
const notSaved = {}; // file name -> lists of changes that were taken out of its tab, see notSavedBox()
let liveTimer = null;
>>>>>>>
<<<<<<<
async function api(path, opts = {}) {
=======
/* `withVersion`: answer { body, version }, for a config file. */
async function api(path, opts = {}, withVersion = false) {
>>>>>>>
<<<<<<<
  return body;
}

/* Turn an error answer into an Error. A detail object carries a problem list or an unreadable file. */
=======
  return withVersion ? { body, version: r.headers?.get("X-Config-Version") } : body;
}

/* Turn an error answer into an Error. A detail object carries a problem list, an unreadable file,
   or what was changed in the file since it was loaded. */
>>>>>>>
<<<<<<<
  return err;
=======
  err.changed = obj?.changed || null;
  return err;
>>>>>>>
<<<<<<<
  const body = $("#body-" + tabId);
  delete unsavedIn[name]; // it reads the controls that are removed here
  body.innerHTML = '<p class="muted">loading…</p>';
  let data;
  let problems = null;
  try {
    // The problems request only adds a warning, so its own failure is ignored.
    const [values, check] = await Promise.all([
      api("/api/config/" + name),
      api(`/api/config/${name}/problems`).catch(() => null),
    ]);
    data = values;
    if (check && check.count) problems = check;
  } catch (e) {
    // Nothing stays cached, not even what was just saved, so opening the tab again reads the file again.
    delete loadedData[name];
    if (e.unreadable) {
      renderEditor(name, tabId, {}, { message: e.message, ...e.unreadable });
      return;
    }
    // No form and no Save: there is nothing to edit that would be safe to write back.
    body.replaceChildren(
      el("div", { class: "repair-warning", role: "alert" },
        el("p", {}, "Could not load this file"), el("p", {}, e.message)),
      el("button", { class: "primary", onclick: () => loadConfig(name, tabId) }, "Try Again"));
    return;
  }
  loadedData[name] = data;
  renderEditor(name, tabId, data, null, problems);
}

/* `unreadable` ({message, line, column, text}) opens repair mode for a file that is not
   valid JSON. `problems` ({problems, count}) lists invalid values in a file that reads.
   At most one of the two is set. */
function renderEditor(name, tabId, data, unreadable = null, problems = null) {
  const body = $("#body-" + tabId);
  body.innerHTML = "";
=======
  delete unsavedIn[name]; // it reads the controls that are removed here
  $("#body-" + tabId).innerHTML = '<p class="muted">loading…</p>';
  let read;
  try { read = await readConfig(name); } catch (e) { showLoadError(name, tabId, e); return; }
  showConfig(name, tabId, read);
}

/* Read a config file without touching its tab: { data, version, unreadable, problems }. The version
   names the state of the file that the data came from; the server compares it when the tab is saved.
   Throws when there is nothing to show. */
async function readConfig(name) {
  try {
    // The problems request only adds a warning, so its own failure is ignored.
    const [{ body, version }, check] = await Promise.all([
      api("/api/config/" + name, {}, true),
      api(`/api/config/${name}/problems`).catch(() => null),
    ]);
    return { data: body ?? {}, version, unreadable: null, problems: check?.count ? check : null };
  } catch (e) {
    if (!e.unreadable) throw e;
    return { data: {}, version: e.unreadable.version, unreadable: { message: e.message, ...e.unreadable }, problems: null };
  }
}

/* Fill a tab with what readConfig() returned. `after`: see renderEditor(). */
function showConfig(name, tabId, read, after) {
  // An unreadable file is not cached, so opening the tab again reads the file again.
  if (read.unreadable) delete loadedData[name];
  else loadedData[name] = read.data;
  delete unsavedIn[name];
  renderEditor(name, tabId, read, after);
}

/* No form and no Save: there is nothing to edit that would be safe to write back. */
function showLoadError(name, tabId, e) {
  // Nothing stays cached, not even what was just saved, so opening the tab again reads the file again.
  delete loadedData[name];
  delete unsavedIn[name];
  $("#body-" + tabId).replaceChildren(
    ...notSavedBoxes(name),
    el("div", { class: "repair-warning", role: "alert" },
      el("p", {}, "Could not load this file"), el("p", {}, e.message)),
    el("button", { class: "primary", onclick: () => loadConfig(name, tabId) }, "Try Again"));
}

/* `unreadable` ({message, line, column, text, version}) opens repair mode for a file that is not
   valid JSON. `problems` ({problems, count}) lists invalid values in a file that reads.
   At most one of the two is set. `after`, when an answer to the save dialog led here: `inJson` shows
   Advanced JSON, `state` is the text beside Save, `focus` is "box", "save" or "view". */
function renderEditor(name, tabId, { data, version, unreadable, problems }, after = {}) {
  const body = $("#body-" + tabId);
  body.innerHTML = "";
  body.append(...notSavedBoxes(name));
>>>>>>>
<<<<<<<
  const active = $(".tab.active");
=======
  for (const k of Object.keys(notSaved)) delete notSaved[k];
  const active = $(".tab.active");
>>>>>>>
```

### 5.3 What counts as the user's change

`collectForm()` adds defaults (`allowAutoDQ`, `metaData: ""`, every tick box) and converts values (`"7"` to `7`, and #46). So the difference between what was loaded and what is saved is not what the user did. `editsIn()` looks at what the user did instead:

1. Compare the visible view with what it held when both views last agreed. Only settings that differ were touched by the user.
2. If a touched setting is back at its own starting value, it is no change. In the form that is what the untouched form gives (`untouched`), in the text it is what the file has (`base`).
3. At a switch of views, keep the result in `edits` and go on from there.
4. When saving, drop what equals `base`.

| Case | Counts as |
| --- | --- |
| Defaults and conversions, also after a switch to Advanced JSON | Nothing. A normal save still writes them, as today. Save Unconflicted Changes does not |
| Tick box changed, view switched, and changed back | Nothing |
| Setting deleted in the text, then filled in again by the form | A change if the value differs from the file. "Save anyway?" (R7) has asked about it before |
| Default typed into the text by the user | A change |
| One car of the list | The whole list, with conversions in other rows |

`deleted` and `carried` keep their meaning. `untouched` and `edits` start again whenever the tab agrees with the file: after a load and after a save.

```js file=app/static/app.js
<<<<<<<
  const deleted = new Map();
=======
  // What the file held when this tab loaded or last saved it, for the server to compare. null in
  // repair mode. `version` says the same in one word. Without one, the server compares `base` alone.
  let base = unreadable ? null : isRow(data) ? data : {};
  version ||= "unknown";
  // `edits`: settings the user changed before the last switch between the views. `untouched`: what
  // the form gives when nobody has touched it. It fills in settings that the file does not have and
  // turns some text into numbers, and none of that is the user's change.
  let edits = new Set(), untouched = {};
  // The settings that the user has changed, if `now` is what the visible view holds.
  const editsIn = (now, inJson) => {
    const before = JSON.parse(inJson ? text : values), own = inJson ? base : untouched;
    const out = new Set(edits);
    for (const k of new Set([...Object.keys(before), ...Object.keys(now)])) {
      if (sameSetting(now[k], before[k])) continue;
      if (sameSetting(now[k], own[k])) out.delete(k); else out.add(k);
    }
    return out;
  };
  const deleted = new Map();
>>>>>>>
<<<<<<<
  const jsonShown = () => !jsonWrap.classList.contains("hidden");
=======
  const nothingEdited = () => { edits = new Set(); untouched = JSON.parse(values); };
  const jsonShown = () => !jsonWrap.classList.contains("hidden");
>>>>>>>
<<<<<<<
      forgetSetAgain(now);
=======
      edits = editsIn(now, false);
      forgetSetAgain(now);
>>>>>>>
<<<<<<<
      const removed = removedKeys(JSON.parse(text), next);
=======
      edits = editsIn(next, true);
      const removed = removedKeys(JSON.parse(text), next);
>>>>>>>
```

### 5.4 Saving

Order of questions: the browser's checks of the number fields and the text, then "Save anyway?", then the request, then the dialog, then the server's problem list. After "Save anyway?" the dialog does not ask it again.

| Answer to the dialog | Steps | If a step fails |
| --- | --- | --- |
| Save Unconflicted Changes | Save, add the box, read the file, close, fill the tab, toast | Save: close, message as for any save, the edits stay. Read: the changes are in the file, so the tab shows Try Again below the box, and the toast is the same |
| Load Newer Settings | Read, close, list the edits, fill the tab | The dialog stays, with the reason |
| Save Anyway | Save, close, go on as after a normal save | Close, message, the edits stay |
| Any 409 | The dialog is filled again, with the extra line | |
| Cancel, Escape | Close | |

- **The box after Load Newer Settings** is worked out from the file that was just read, not from the dialog. A setting that both sides had changed to the same value is in no group. If a third change replaced it in the meantime, the user's value would otherwise disappear without a word.
- **An apply in this page while a save is under way** takes the tab out of `loadedData`. If that save is then refused, the tab is put back, so that Cancel keeps the edits.
- **The answer to a good save cannot be read** (R1, #41): it counts as saved, as today. The version is then `unknown`, and the next save goes by `base`.
- **A server without the new route** answers 404. The save fails with a message.

```js file=app/static/app.js
<<<<<<<
    state.textContent = "saving…";
    // Lock the whole tab until the answer is in. The code below replaces the other view, or
    // the whole tab, and must not overwrite anything typed or saved in the meantime.
    body.inert = true;
    const unlock = () => {
      body.inert = false;
      if (document.activeElement === document.body) saveBtn.focus({ preventScroll: true }); // the lock took it away
    };
    try {
      await api("/api/config/" + name, { method: "PUT", body: JSON.stringify({ data: out }) }).finally(unlock);
      const outdated = !(name in loadedData); // unreadable file, or a preset was applied meanwhile
      loadedData[name] = out;
      state.textContent = "saved ✓";
      toast(name + " saved", "ok");
      if (outdated || problems) loadConfig(name, tabId); // drop the warning, show the normal form
      else {
        // Bring the other view up to date, so that saving it does not undo this save.
        data = saved = out;
        carried = false;
        deleted.clear();
        if (inJson) buildForm();
        else ta.value = JSON.stringify(out, null, 2);
        inLine();
      }
    } catch (e) {
      if (e.problems) {
        state.textContent = "⚠ not saved";
        showProblems("Not saved", e,
          inJson ? "Your text is still in the editor." : "Your changes are still in the form.", configLabel);
      } else {
        state.textContent = "⚠ " + e.message;
        toast("Save failed: " + e.message, "err");
      }
    }
=======
    // The user's changes. Without a file to compare with, in repair mode, there are none to name.
    const changed = base && isRow(out) ? [...editsIn(out, inJson)].filter((k) => !sameSetting(out[k], base[k])) : [];
    await send(out, inJson, changed);
  };

  /* Lock the whole tab until the answer is in. The code after it replaces the other view, or
     the whole tab, and must not overwrite anything typed or saved in the meantime. */
  const lock = () => {
    body.inert = true;
    return () => {
      body.inert = false;
      if (document.activeElement === document.body) saveBtn.focus({ preventScroll: true }); // the lock took it away
    };
  };
  const put = (out, changed, answer) => api(`/api/config/${name}/save`, { method: "PUT",
    body: JSON.stringify({ data: out, version, base, changed, ...answer }) });

  /* Send a save. If it would undo a newer change, nothing is written and the user is asked. */
  const send = async (out, inJson, changed) => {
    state.textContent = "saving…";
    const unlock = lock();
    let reply;
    try { reply = await put(out, changed).finally(unlock); } catch (e) {
      if (!e.changed) { saveFailed(e, inJson); return; }
      state.textContent = "⚠ not saved";
      // A preset applied meanwhile took this tab out of the cache. It stays as it is while the user decides.
      if (!unreadable) loadedData[name] ??= saved;
      askAboutNewer(question(out, inJson, changed, e.changed));
      return;
    }
    savedAs(out, inJson, reply);
  };

  /* The tab after the file was replaced by `out`. */
  const savedAs = (out, inJson, reply) => {
    const outdated = !(name in loadedData); // unreadable file, or a preset was applied meanwhile
    loadedData[name] = out;
    state.textContent = "saved ✓";
    toast(name + " saved", "ok");
    if (outdated || problems) { loadConfig(name, tabId); return; } // drop the warning, show the normal form
    // Bring the other view up to date, so that saving it does not undo this save.
    data = saved = base = out;
    version = reply.version || "unknown"; // the reply to a save that worked can be unreadable
    carried = false;
    deleted.clear();
    if (inJson) buildForm();
    else ta.value = JSON.stringify(out, null, 2);
    inLine();
    nothingEdited();
  };

  const saveFailed = (e, inJson) => {
    if (e.problems) {
      state.textContent = "⚠ not saved";
      showProblems("Not saved", e,
        inJson ? "Your text is still in the editor." : "Your changes are still in the form.", configLabel);
    } else {
      state.textContent = "⚠ " + e.message;
      toast("Save failed: " + e.message, "err");
    }
  };

  /* What askAboutNewer() needs to ask about a refused save and to carry out the answer. */
  const question = (out, inJson, changed, found) => {
    const conflicts = found.settings.filter((s) => s.group === "conflict").map((s) => s.key);
    const answered = (choice) => put(out, changed, { choice, seen: found.version });
    return {
      name, out, changed, found, base, repair: Boolean(unreadable),
      again: (e) => question(out, inJson, changed, e.changed),
      failed: (e) => saveFailed(e, inJson),
      // Each returns what is left to do once the dialog is closed, or throws and has changed nothing here.
      async saveAll() {
        const reply = await answered("all");
        return () => savedAs(out, inJson, reply);
      },
      async saveUnconflicted() {
        await answered("unconflicted");
        if (conflicts.length) (notSaved[name] ||= []).unshift({ kind: "partly", keys: conflicts, base, out });
        // The changes are in the file from here on, so a failure below must not look like a failed save.
        let read, error;
        try { read = await readConfig(name); } catch (e) { error = e; }
        return () => {
          if (conflicts.length) toast("Some of your changes were not saved", "err");
          else toast("Your changes were added to the newer settings", "ok");
          if (error) { showLoadError(name, tabId, error); return; }
          showConfig(name, tabId, read, { inJson, state: conflicts.length ? "⚠ partly saved" : "saved ✓",
            focus: conflicts.length ? "box" : "save" });
        };
      },
      async load() {
        const read = await readConfig(name);
        // Compared with what was just read, which can be newer than what the dialog showed.
        const lost = changed.filter((k) => read.unreadable || !sameSetting(out[k], read.data?.[k]));
        return () => {
          if (lost.length) notSaved[name] = [{ kind: "loaded", keys: lost, base, out }];
          else { delete notSaved[name]; toast("Newer settings loaded", "ok"); }
          showConfig(name, tabId, read, { inJson, focus: lost.length ? "box" : "view" });
        };
      },
    };
>>>>>>>
```

### 5.5 The dialog and the box

`askAboutNewer()` uses `guardDialog()` and the classes of the Apply dialog. `newerTexts()` has the texts of UX 3.1 and 3.4, `newerChanges()` the comparison. The UX does not name these combinations, which follow from its rows:

| Case | Text |
| --- | --- |
| Deleted, nothing edited | "Load Newer Settings shows the default settings in this tab." |
| Unreadable, nothing edited | "Load Newer Settings opens the file's text for repair." |
| Deleted while in repair mode | Title and texts of a deleted file, but the warning that the text is discarded |
| Unreadable because of `NaN` or similar | As unreadable. Load Newer Settings then reports that it failed, as opening the tab does today. Save Anyway works |
| The user's edits all equal the newer values | "You have no unsaved changes." |

In a conflict of one setting, the name stands once with both values. For lists, the user's rows come first. A password shows only its name and "changed (not shown)", without "new" or "removed", which would say whether it was empty.

```js file=app/static/app.js
<<<<<<<
    // A number field that holds "1e" reads as empty, so it is looked at separately.
    unsavedIn[name] = () => carried || (jsonShown() ? ta.value !== text
      : formValues() !== values || unreadableNumbers(name, formWrap).length > 0);
  }
=======
    nothingEdited();
    // A number field that holds "1e" reads as empty, so it is looked at separately.
    unsavedIn[name] = () => carried || (jsonShown() ? ta.value !== text
      : formValues() !== values || unreadableNumbers(name, formWrap).length > 0);
    if (after.inJson) show(true);
  }
  if (after.state) state.textContent = after.state;
  if (after.focus === "box") body.querySelector(".not-saved-box")?.focus();
  if (after.focus === "save") saveBtn.focus({ preventScroll: true });
  if (after.focus === "view") (jsonShown() ? jsonBtn : formBtn).focus({ preventScroll: true });
}

/* ---------- a save that would undo newer changes ---------- */
/* A value as it counts when settings are compared, with the same rules as config_compare.py: true
   is 1, null is a missing setting, and the order of names does not matter. */
const comparable = (v) => Array.isArray(v) ? v.map(comparable)
  : isRow(v) ? Object.fromEntries(Object.keys(v).filter((k) => v[k] != null).sort().map((k) => [k, comparable(v[k])]))
    : typeof v === "boolean" ? Number(v) : v;
const sameSetting = (a, b) => JSON.stringify(comparable(a ?? null)) === JSON.stringify(comparable(b ?? null));

/* `value` with every password in it replaced by whether it differs from `before`. The server sends
   the newer values in the same form. */
const isPassword = (key) => key.toLowerCase().includes("password");
function withoutPasswords(value, before, key = "") {
  if (isPassword(key)) return value == null ? null : sameSetting(value, before) ? "(not shown)" : "changed (not shown)";
  if (Array.isArray(value)) return value.map((v, i) => withoutPasswords(v, Array.isArray(before) ? before[i] : null));
  if (!isRow(value)) return value;
  return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, withoutPasswords(v, isRow(before) ? before[k] : null, k)]));
}

/* The changes of one setting between two versions of a file, passwords left out. */
function settingChanges(name, key, before, after, how = {}) {
  return changesIn(fieldsOf(name), key, withoutPasswords(before, before, key), after, { same: sameSetting, ...how });
}
const ownChanges = (name, key, base, out, how) => settingChanges(name, key, base?.[key], withoutPasswords(out[key], base?.[key], key), how);

/* Changes that were taken out of a tab without being saved. This is the only place that still has
   them, so nothing is shortened. Boxes stay until Dismiss or until the tab is loaded for another reason. */
function notSavedBox(name, item) {
  const rows = item.keys.flatMap((k) => ownChanges(name, k, item.base, item.out, { expand: true }));
  const text = item.kind === "partly"
    ? "Partly saved. These changes were not saved, because the settings were also changed somewhere else. The newer values were kept. Enter yours again if you still need them:"
    : "Newer settings loaded. Your changes were not saved. Enter them again if you still need them:";
  const box = el("div", { class: "repair-warning not-saved-box", tabindex: "-1", role: "group", "aria-label": text },
    el("p", {}, text),
    el("div", { class: "newer-changes", tabindex: "0", role: "group", "aria-label": "Changes that were not saved" },
      ...rows.map((c) => diffRow(c, { words: true, full: true }))),
    rows.some((c) => c.inList) ? el("p", {}, "Row numbers are those of your list before the newer settings were loaded.") : null,
    el("button", { type: "button", class: "small", onclick: () => {
      notSaved[name] = notSaved[name]?.filter((i) => i !== item);
      if (!notSaved[name]?.length) delete notSaved[name];
      const tab = box.parentNode;
      box.remove();
      tab.querySelector("button.primary")?.focus({ preventScroll: true }); // the selected view
    } }, "Dismiss"));
  return box;
}
const notSavedBoxes = (name) => (notSaved[name] || []).map((item) => notSavedBox(name, item));

/* Rows of the comparison: conflicts, changes made elsewhere, the user's changes. Empty groups are left out. */
function newerChanges({ name, out, changed, found, base }) {
  const of = (group) => found.settings.filter((s) => s.group === group);
  const theirs = (s) => settingChanges(name, s.key, base?.[s.key], s.now);
  const yours = (key) => ownChanges(name, key, base, out);
  const conflicts = of("conflict").flatMap((s) => {
    const [mine, other] = [yours(s.key), theirs(s)];
    // One setting: its name once, then both values. A list: the user's rows first, the others can be many.
    if (mine.length === 1 && other.length === 1 && mine[0].name === other[0].name) {
      return [diffRow(other[0], { words: true, tag: "elsewhere" }, [mine[0], { words: true, tag: "yours" }])];
    }
    return [...mine.map((c) => diffRow(c, { words: true, tag: "yours" })), ...other.map((c) => diffRow(c, { words: true, tag: "elsewhere" }))];
  });
  const plain = (changes) => changes.map((c) => diffRow(c, { words: true }));
  const mine = found.state === "changed" ? of("yours").map((s) => s.key) : changed;
  const groups = [
    ["Conflicts: Changed in Both Places", conflicts],
    ["Changed Elsewhere", plain(of("elsewhere").flatMap(theirs))],
    ["Your Changes", mine.length || conflicts.length ? plain(mine.flatMap(yours)) : [el("div", { class: "muted" }, "You have no unsaved changes.")]],
  ];
  return groups.filter(([, rows]) => rows.length).flatMap(([title, rows]) => [
    el("div", { class: "diff-section" }, title), ...rows.slice(0, MAX_PREVIEW_ROWS),
    ...(rows.length > MAX_PREVIEW_ROWS ? [el("div", { class: "muted" }, `…and ${rows.length - MAX_PREVIEW_ROWS} more`)] : [])]);
}

/* The texts of the dialog: { title, intro, buttons }, with one text per button. saveUnconflicted
   without a text has no button. */
function newerTexts({ name, changed, found, repair }) {
  const has = (group) => found.settings.some((s) => s.group === group);
  const file = `${name}.json`, state = found.state;
  const edits = state === "changed" ? has("yours") || has("conflict") : changed.length > 0;
  const intro = state === "deleted" ? `${file} was deleted after this tab loaded it. Nothing has been saved yet.`
    : repair ? `${file} was changed somewhere else after this tab opened it for repair. Nothing has been saved yet.`
      : state === "unreadable" ? `${file} was changed somewhere else and can no longer be read, so the newer changes cannot be shown. Nothing has been saved yet.`
        : "These settings were changed somewhere else after this tab loaded them. Nothing has been saved yet.";
  const [shows, showsOnly] = {
    changed: ["It shows the newer settings", "shows the newer settings in this tab"],
    deleted: ["It shows the default settings", "shows the default settings in this tab"],
    unreadable: ["It opens the file's text for repair", "opens the file's text for repair"],
  }[state];
  const above = state === "unreadable" ? "above it" : "above them";
  const load = repair ? "⚠ Load Newer Settings discards your text. To keep it, select Cancel and copy it first."
    : edits ? `Load Newer Settings saves nothing. ${shows} and lists your changes ${above}.` : `Load Newer Settings ${showsOnly}.`;
  const all = state === "deleted" ? "⚠ Save Anyway creates the file again from what this tab shows."
    : state === "unreadable" || repair ? "⚠ Save Anyway replaces the whole file with what this tab shows. A copy of the replaced file is kept in cfg-backups."
      : "⚠ Save Anyway saves this tab as it is and undoes the newer changes shown here. A copy of the replaced file is kept in cfg-backups.";
  const offered = state === "changed" && has("yours");
  const unconflicted = offered
    ? "Save Unconflicted Changes adds your changes to the newer settings. Check that they fit together."
      + (has("conflict") ? " Conflicts keep the newer value, and yours is listed above the settings." : "")
    : has("conflict") ? "All your changes conflict with newer ones." : null;
  return { title: `Not saved: ${configLabel(name)} ${state === "deleted" ? "was deleted" : "has changed"}`, intro, offered, unconflicted, load, all };
}

/* Ask what to do with a save that would undo newer changes. Nothing is written before the answer, and
   the tab keeps its edits until the answer has been carried out. `job`: see question() in renderEditor(). */
function askAboutNewer(job, dialog = null, changedAgain = false) {
  if (!dialog) {
    dialog = el("dialog", { class: "import-dialog apply-dialog newer-dialog", "aria-labelledby": "newer-title", "aria-describedby": "newer-intro" });
    guardDialog(dialog, () => dialog.remove());
    document.body.appendChild(dialog);
  }
  const says = newerTexts(job);
  const status = el("p", { class: "muted", role: "status" });
  const error = el("div", { role: "alert" });
  const choice = (label, doing, work, attrs = {}) => el("button", { type: "button", ...attrs, onclick: async (ev) => {
    if (dialog._busy || ev.detail > 1) return; // the second click of a double click, perhaps on Save
    dialog._busy = true;
    for (const b of buttons) b.disabled = true;
    status.textContent = doing;
    error.replaceChildren();
    let finish, failure;
    try { finish = await work(); } catch (e) { failure = e; } finally { dialog._busy = false; }
    if (!dialog.open) dialog.showModal();
    if (failure?.changed) { askAboutNewer(job.again(failure), dialog, true); return; }
    if (failure && work === job.load) {
      for (const b of buttons) b.disabled = false;
      status.textContent = "";
      error.appendChild(el("p", { class: "dialog-error" }, `Could not load the newer settings: ${sentence(failure.message)} Your changes are still in the tab.`));
      ev.target.focus();
      return;
    }
    dialog.close(); // first, because closing gives the focus back to where it was
    if (failure) job.failed(failure); else finish();
  } }, label);
  const cancelBtn = el("button", { type: "button", onclick: (ev) => { if (!(ev.detail > 1)) dialog.close(); } }, "Cancel");
  const buttons = [
    ...(says.offered ? [choice("Save Unconflicted Changes", "Saving…", job.saveUnconflicted, { class: "primary" })] : []),
    choice("Load Newer Settings", "Loading…", job.load, says.offered ? {} : { class: "primary" }),
    choice("Save Anyway", "Saving…", job.saveAll),
    cancelBtn, // last, and with the focus, so that pressing Enter by accident changes nothing
  ];
  const warn = (text) => el("p", text.startsWith("⚠") ? { class: "dialog-warning" } : {}, text);
  dialog.replaceChildren(
    el("h2", { id: "newer-title" }, says.title),
    ...(changedAgain ? [warn("⚠ The settings changed again while this question was open. Nothing was saved.")] : []),
    el("p", { id: "newer-intro" }, says.intro),
    ...(job.repair ? [] : [el("div", { class: "preset-diff newer-changes", tabindex: "0", role: "group", "aria-label": "Comparison" }, ...newerChanges(job))]),
    ...(says.unconflicted ? [warn(says.unconflicted)] : []), warn(says.load), warn(says.all),
    status, error, el("div", { class: "dialog-actions" }, ...buttons));
  if (!dialog.open) dialog.showModal();
  cancelBtn.focus({ preventScroll: true }); // on a small screen the text must be read first
  dialog.scrollTop = 0;
>>>>>>>
```

**Traps:**

- Close the dialog before filling the tab and setting the focus. `close()` gives the focus back to where it was.
- The server's `settings` can lack a setting that is in the page's `changed`, because the newer value is the same. Take "Your Changes" from the server when the state is `changed`, and from the page only when it is `deleted` or `unreadable`.
- Every new text from a file goes through `el()`. `headCells()` writes HTML, which is safe only because the labels are constants.

### 5.6 Styles, README, workflow

The widths and the phone layout are calculated, not seen in a browser. QA checks them.

```css file=app/static/styles.css
<<<<<<<
/* ---------- presets ---------- */
=======
/* Words for screen readers only. */
.sr-only {
  position: absolute; width: 1px; height: 1px; margin: -1px; padding: 0; border: 0;
  overflow: hidden; clip-path: inset(50%); white-space: nowrap;
}
/* ---------- presets ---------- */
>>>>>>>
<<<<<<<
.repair-warning ~ .row button:disabled { opacity: .5; cursor: not-allowed; } /* Form, in repair mode */
=======

/* ---------- a save that would undo newer changes (dialog, box above the tab) ---------- */
.newer-dialog { width: min(700px, calc(100vw - 28px)); } /* room for four long buttons in one row */
.newer-changes { max-height: 40vh; overflow-y: auto; margin: 12px 0; position: relative; } /* holds .sr-only */
.newer-changes .diff-key { font-family: inherit; }
.newer-changes .diff-key, .newer-changes .diff-old, .newer-changes .diff-new { overflow-wrap: anywhere; }
.not-saved-box .diff-old, .not-saved-box .diff-new { white-space: pre-wrap; } /* the only copy: spaces count */
.diff-sides { display: grid; gap: 3px; min-width: 0; flex: 1; }
.diff-tag.elsewhere { background: #2f4a68; color: #d6e6f7; }
.diff-tag.yours { background: #6b5320; color: #f7e7c4; }
.diff-tag.gone { background: #6b2f2f; color: #f7d6d6; }
.repair-warning ~ .row button:disabled { opacity: .5; cursor: not-allowed; } /* Form, in repair mode */
>>>>>>>
<<<<<<<
  .dialog-actions { flex-direction: column; flex-wrap: nowrap; }
=======
  .newer-changes .diff-row { gap: 2px 10px; padding: 7px 0; } /* a name is closer to its own value than to the next name */
  .newer-changes .diff-sides { flex-basis: 100%; }
  .not-saved-box button { min-height: 44px; }
  .dialog-actions { flex-direction: column; flex-wrap: nowrap; }
>>>>>>>
```

```md file=README.md
<<<<<<<
- **Live monitoring** — ACC has no HTTP API, so the dashboard reads the
=======
  - A save **never silently undoes a newer change**. If the settings were changed after the
    tab loaded them, by another window, a preset or a text editor, nothing is written. The
    page shows both sides and offers to save the changes that do not conflict, to load
    the newer settings, or to save anyway. A page opened before this check was added, or a
    script that uses `PUT /api/config/<name>`, still replaces the whole file.
- **Live monitoring** — ACC has no HTTP API, so the dashboard reads the
>>>>>>>
```

The workflow belongs to the fork, like the test file:

```yaml file=.github/workflows/docker.yml
<<<<<<<
        run: python test_preset_transfer.py

=======
        run: python test_preset_transfer.py

      - name: Test saving over newer settings
        run: python test_config_save.py

>>>>>>>
```

## 6. Tests

```python file=test_config_save.py
"""Automated tests for saving a config tab after its file was changed elsewhere (issue #49).

Run:  .venv/bin/python test_config_save.py

Uses a temporary data folder and no Docker socket, so it never touches ./data
or a running server.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import threading
import time
import unittest
from pathlib import Path

# app.main reads these when it is imported, so set them first.
_TMP = tempfile.TemporaryDirectory(prefix="acc-save-test-")
DATA = Path(_TMP.name)
os.environ["ACC_DATA_DIR"] = str(DATA)
os.environ["DOCKER_SOCKET"] = str(DATA / "no-docker.sock")
os.environ.pop("ACC_CONFIG_DIR", None)

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.auth import COOKIE_NAME  # noqa: E402
from app.config_compare import combine, compare, same  # noqa: E402
from app.config_store import CONFIG_FILES, ConfigChanged, default_for  # noqa: E402

# In one process with the other test files, app.main already uses the first one's folder.
DATA = Path(main.DATA_DIR)
if not DATA.name.startswith(("acc-save-test-", "acc-rules-test-", "acc-preset-test-")):
    raise SystemExit(f"app.main uses {DATA}, which is not a test folder")

EVENT = {"track": "monza", "ambientTemp": 24, "rain": 0.1, "configVersion": 1,
         "sessions": [{"sessionType": "Q", "sessionDurationMinutes": 10},
                      {"sessionType": "R", "sessionDurationMinutes": 30}]}
SETTINGS = {"serverName": "Mine", "adminPassword": "SECRET-old", "password": "", "maxCarSlots": 20}


class ConfigSaveTest(unittest.TestCase):
    def setUp(self):
        for name in ("cfg", "cfg-backups", "presets", "log"):
            shutil.rmtree(DATA / name, ignore_errors=True)
        self.client = self.new_client()
        self.put("event", EVENT)
        self.put("settings", SETTINGS)

    # ---------- helpers ----------
    def new_client(self):
        client = TestClient(main.app)
        client.cookies.set(COOKIE_NAME, main.auth.create_session("tester"))
        return client

    def put(self, section, value):
        """Change a live file as something outside the app would: no backup, no log line."""
        text = value if isinstance(value, str) else json.dumps(value)
        path = DATA / "cfg" / CONFIG_FILES[section]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"\xff\xfe" + text.encode("utf-16-le"))

    def file(self, section="event"):
        return json.loads((DATA / "cfg" / CONFIG_FILES[section]).read_bytes().decode("utf-16"))

    def backups(self):
        return sorted((DATA / "cfg-backups").glob("*")) if (DATA / "cfg-backups").is_dir() else []

    def log(self):
        log = DATA / "log" / "manager.log"
        return log.read_text(encoding="utf-8").splitlines() if log.is_file() else []

    def load(self, section="event"):
        """What a tab keeps when it loads a section."""
        r = self.client.get(f"/api/config/{section}")
        self.assertEqual(r.status_code, 200, r.text)
        return {"version": r.headers["X-Config-Version"], "base": r.json()}

    def save(self, tab, data, changed, section="event", client=None, **answer):
        return (client or self.client).put(f"/api/config/{section}/save", json={
            **tab, "data": data, "changed": changed, **answer})

    def edit(self, tab, section="event", **values):
        """Save a tab in which the user changed `values`; None removes a setting."""
        data = {k: v for k, v in {**tab["base"], **values}.items() if v is not None}
        return self.save(tab, data, list(values), section)

    def assert_asked(self, r, before, **groups):
        """409 with these settings in each group, and nothing written, backed up or logged."""
        self.assertEqual(r.status_code, 409, r.text)
        found = r.json()["detail"]["changed"]
        self.assertEqual({g: [s["key"] for s in found["settings"] if s["group"] == g]
                          for g in ("conflict", "elsewhere", "yours")},
                         {"conflict": [], "elsewhere": [], "yours": [], **groups})
        self.assertEqual(self.everything(), before)
        return found

    def everything(self):
        files = [p for d in ("cfg", "cfg-backups") if (DATA / d).is_dir() for p in sorted((DATA / d).glob("*"))]
        return {p.name: p.read_bytes() for p in files}, self.log()

    # ---------- the issue ----------
    def test_an_older_tab_does_not_undo_a_newer_track(self):
        first, second = self.load(), self.load()
        self.assertEqual(self.edit(first, track="spa").status_code, 200)
        before = self.everything()
        found = self.assert_asked(self.edit(second, ambientTemp=30), before, elsewhere=["track"], yours=["ambientTemp"])
        self.assertEqual(found["settings"][0]["now"], "spa")

        r = self.save(second, {**EVENT, "ambientTemp": 30}, ["ambientTemp"], choice="unconflicted", seen=found["version"])
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.file(), {**EVENT, "track": "spa", "ambientTemp": 30})
        self.assertEqual(len(self.backups()), len(before[0]) - 2 + 1)
        self.assertEqual(self.log()[len(before[1]):], [self.log()[-1]])
        self.assertTrue(self.log()[-1].endswith("tester | saved config — event"))

    def test_save_anyway_writes_the_tab_and_keeps_the_newer_file(self):
        tab = self.load()
        self.put("event", {**EVENT, "track": "spa"})
        found = self.edit(tab, ambientTemp=30).json()["detail"]["changed"]
        r = self.save(tab, {**EVENT, "ambientTemp": 30}, ["ambientTemp"], choice="all", seen=found["version"])
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.file(), {**EVENT, "ambientTemp": 30})
        self.assertEqual(json.loads(self.backups()[-1].read_bytes().decode("utf-16"))["track"], "spa")

    def test_a_tab_can_save_again_and_again(self):
        tab, data = self.load(), dict(EVENT)
        for temp in (25, 26, 27):
            data = {**data, "ambientTemp": temp}
            r = self.save(tab, data, ["ambientTemp"])
            self.assertEqual(r.status_code, 200, r.text)
            tab = {"version": r.json()["version"], "base": data}
        self.assertEqual(self.load()["version"], tab["version"])

    # ---------- when it asks ----------
    def test_no_question_when_nothing_is_undone(self):
        tab = self.load()
        for name, now, data in (
            ("other layout", json.dumps(dict(reversed(EVENT.items())), indent=8), {**EVENT, "ambientTemp": 30}),
            ("same change twice", {**EVENT, "ambientTemp": 30}, {**EVENT, "ambientTemp": 30}),
            ("newer values already entered", {**EVENT, "track": "spa"}, {**EVENT, "track": "spa", "ambientTemp": 30}),
            ("true, 1.0 and null", {**EVENT, "configVersion": True, "ambientTemp": 24.0, "x": None}, {**EVENT, "rain": 0.5}),
            ("nothing changed", EVENT, EVENT),
        ):
            with self.subTest(name):
                self.put("event", now)
                r = self.save(tab, data, ["ambientTemp"])
                self.assertEqual(r.status_code, 200, r.text)
                self.assertEqual(self.file(), data)

    def test_utf8_file_is_the_same_file(self):
        tab = self.load()
        for bom in (b"", b"\xef\xbb\xbf"):
            (DATA / "cfg/event.json").write_bytes(bom + json.dumps(EVENT).encode())
            self.assertEqual(self.load()["version"], tab["version"])
            self.assertEqual(self.edit(tab, ambientTemp=30).status_code, 200)

    def test_groups(self):
        old, new, mine = {"a": 1}, {"a": 2}, {"a": 3}
        rows = [  # base, now, data, changed -> groups
            (old, old, mine, ["a"], {"a": "yours"}),
            (old, new, old, [], {"a": "elsewhere"}),
            (old, new, mine, ["a"], {"a": "conflict"}),
            (old, new, new, ["a"], {}),  # the same change twice
            (old, old, mine, [], {}),  # filled in by the form
            (old, new, mine, [], {"a": "elsewhere"}),  # filled in, and it would undo the newer value
            (old, new, old, ["a"], {"a": "elsewhere"}),  # changed and changed back
            (old, {}, old, [], {"a": "elsewhere"}),  # removed elsewhere
            (old, {}, mine, ["a"], {"a": "conflict"}),
            ({}, new, {}, [], {"a": "elsewhere"}),  # added elsewhere
            (old, new, {}, ["a"], {"a": "conflict"}),  # removed by the user
            (old, old, {}, ["a"], {"a": "yours"}),
            (old, {}, {}, ["a"], {}),  # removed by both
            ({"a": None}, {}, {}, [], {}),
            ([], new, mine, ["a"], {"a": "conflict"}),  # a file that held no object
            (old, None, old, [], {"a": "elsewhere"}),
            ({"a": [1, {"b": 1}]}, {"a": [1, {"b": 2}]}, {"a": [2, {"b": 1}]}, ["a"], {"a": "conflict"}),  # a list is one setting
        ]
        for base, now, data, changed, groups in rows:
            with self.subTest(base=base, now=now, data=data, changed=changed):
                found = compare(base, now, data, changed)
                self.assertEqual({s["key"]: s["group"] for s in found}, groups)
                if "yours" in groups.values():
                    self.assertTrue(same(combine(now, data, found), {**now, **data} if data else {}))
                # What the first two groups name is what saving `data` would undo.
                held = {"a"} if isinstance(now, dict) or isinstance(base, dict) else set()
                was, is_now = (v.get("a") if isinstance(v, dict) else None for v in (base, now))
                undone = {k for k in held if not same(was, is_now) and not same(is_now, data.get("a"))}
                self.assertEqual({k for k, g in groups.items() if g != "yours"}, undone)

    def test_combining_keeps_every_other_setting(self):
        tab = self.load()
        theirs = {"track": "spa", "ambientTemp": 18, "postRaceSeconds": 60, "future": {"a": [None, 1]}}
        self.put("event", {**EVENT, **theirs})
        data = {**EVENT, "ambientTemp": 30, "metaData": "x", "filledIn": ""}
        del data["rain"]
        r = self.save(tab, data, ["ambientTemp", "metaData", "rain"])
        found = self.assert_asked(r, self.everything(), conflict=["ambientTemp"],
                                  elsewhere=["track", "postRaceSeconds", "future"], yours=["rain", "metaData"])
        r = self.save(tab, data, ["ambientTemp", "metaData", "rain"], choice="unconflicted", seen=found["version"])
        self.assertEqual(r.status_code, 200, r.text)
        want = {**EVENT, **theirs, "metaData": "x"}
        del want["rain"]
        self.assertEqual(self.file(), want)
        self.assertEqual(self.load()["version"], r.json()["version"])

    def test_nothing_to_combine_is_refused(self):
        tab = self.load()
        self.put("event", {**EVENT, "track": "spa"})
        seen = self.edit(tab).json()["detail"]["changed"]["version"]
        before = self.everything()
        self.assertEqual(self.save(tab, EVENT, [], choice="unconflicted", seen=seen).status_code, 422)
        self.assertEqual(self.everything(), before)

    def test_a_combination_that_is_not_valid_is_refused(self):
        tab = self.load()
        self.put("event", {**EVENT, "rain": 5})
        seen = self.edit(tab, ambientTemp=30).json()["detail"]["changed"]["version"]
        before = self.everything()
        r = self.save(tab, {**EVENT, "ambientTemp": 30}, ["ambientTemp"], choice="unconflicted", seen=seen)
        self.assertEqual((r.status_code, r.json()["detail"]["problems"][0]["setting"]), (422, "rain"))
        self.assertEqual(self.everything(), before)

    # ---------- the file is not there, or not readable ----------
    def test_deleted_file(self):
        tab = self.load()
        (DATA / "cfg/event.json").unlink()
        for data in (EVENT, {**EVENT, "ambientTemp": 30}):
            found = self.assert_asked(self.save(tab, data, ["ambientTemp"]), self.everything())
            self.assertEqual(found["state"], "deleted")
        r = self.save(tab, EVENT, [], choice="all", seen=found["version"])
        self.assertEqual((r.status_code, r.json()["backup"], self.file()), (200, None, EVENT))

    def test_file_that_did_not_exist_when_loaded(self):
        tab = self.load("bop")
        self.assertEqual(tab["base"], default_for("bop"))
        rows = [{"track": "spa", "carModel": 3, "ballastKg": 5, "restrictor": 0}]
        self.assertEqual(self.save(tab, {"entries": rows}, ["entries"], "bop").status_code, 200)  # still missing
        self.assert_asked(self.save(tab, {"entries": []}, [], "bop"), self.everything(), elsewhere=["entries"])
        self.put("bop", default_for("bop"))
        self.assertEqual(self.save(tab, {"entries": rows}, ["entries"], "bop").status_code, 200)

    def test_unreadable_file(self):
        tab = self.load()
        values = ["not json", "", '{"track": NaN}', '{"track": "\\ud800"}', '{"a":' * 5000 + "1" + "}" * 5000, "9" * 5000]
        for text in values:
            with self.subTest(text[:20]):
                self.put("event", text)
                found = self.assert_asked(self.save(tab, EVENT, []), self.everything())
                self.assertEqual(found["state"], "unreadable")
                r = self.save(tab, EVENT, [], choice="all", seen=found["version"])
                self.assertEqual((r.status_code, self.file()), (200, EVENT), r.text)

    def test_file_that_cannot_be_checked(self):
        tab, path = self.load(), DATA / "cfg/event.json"
        path.chmod(0)
        try:
            r = self.edit(tab, ambientTemp=30)
        finally:
            path.chmod(0o644)
        if os.geteuid():  # root reads it all the same
            self.assertEqual((r.status_code, "nothing was saved" in r.json()["detail"]), (422, True))
            self.assertEqual((self.file(), self.backups()), (EVENT, []))

    def test_repair(self):
        self.put("event", "{ broken")
        version = self.client.get("/api/config/event").json()["detail"]["unreadable"]["version"]
        tab = {"version": version, "base": None}
        self.put("event", "{ broken too")
        found = self.assert_asked(self.save(tab, EVENT, []), self.everything())
        self.assertEqual(found["state"], "unreadable")
        self.put("event", {**EVENT, "track": "spa"})
        found = self.assert_asked(self.save(tab, EVENT, []), self.everything())
        self.assertEqual(found["state"], "changed")
        for now in ("{ broken", EVENT):  # as it was, and repaired in the same way by someone else
            self.put("event", now)
            self.assertEqual(self.save(tab, EVENT, []).status_code, 200)

    def test_nesting(self):
        tab = self.load()
        for levels in (33, 200, 400, 900):
            with self.subTest(levels):
                deep = json.loads("[" * levels + "]" * levels)
                self.assertEqual(self.save(tab, {**EVENT, "x": deep}, ["x"]).status_code, 422)
                self.put("event", {**EVENT, "x": deep})
                self.assertIn(self.edit(tab, ambientTemp=30).status_code, (409, 422))
                self.assertEqual(self.file()["ambientTemp"], 24)

    # ---------- at the same moment ----------
    def together(self, *jobs):
        """Run the jobs at the same time and return their results."""
        out, gate = [None] * len(jobs), threading.Barrier(len(jobs))

        def run(i):
            gate.wait()
            out[i] = jobs[i]()
        threads = [threading.Thread(target=run, args=(i,)) for i in range(len(jobs))]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        return out

    def slowly(self, name):
        """Make a step of the store take longer, so that others get their chance in the middle."""
        real = getattr(main.store, name)

        def slow(*args, **kwargs):
            time.sleep(0.002)
            return real(*args, **kwargs)
        setattr(main.store, name, slow)
        self.addCleanup(delattr, main.store, name)

    def test_of_two_saves_at_once_one_is_asked(self):
        self.slowly("_backup")
        clients = [self.new_client(), self.new_client()]
        for n in range(40):
            self.put("event", EVENT)
            tab, before = self.load(), len(self.backups())
            changes = [{"track": "spa"}, {"ambientTemp": 30}]
            answers = self.together(*(lambda c=c, v=v: self.save(tab, {**EVENT, **v}, list(v), client=c)
                                      for c, v in zip(clients, changes)))
            self.assertEqual(sorted(r.status_code for r in answers), [200, 409], n)
            winner = [r.status_code for r in answers].index(200)
            self.assertEqual(self.file(), {**EVENT, **changes[winner]})
            self.assertEqual(len(self.backups()), before + 1)

    def test_a_save_and_an_apply_at_once(self):
        main.presets.save({"name": "spa", "configs": {"event": {"track": "spa"}, "assistRules": {"disableAutosteer": 1}}})
        self.slowly("_backup")
        self.slowly("validate")
        clients, seen = [self.new_client(), self.new_client()], set()
        for n in range(40):
            self.put("event", EVENT)
            tab = self.load()
            saved, applied = self.together(
                lambda: (time.sleep(0.002 * (n % 4)), self.save(tab, {**EVENT, "ambientTemp": 30}, ["ambientTemp"], client=clients[0]))[1],
                lambda: clients[1].post("/api/presets/spa/apply"))
            self.assertEqual(applied.status_code, 200)
            self.assertEqual(self.file(), {**EVENT, "track": "spa", "ambientTemp": 30 if saved.status_code == 200 else 24}, n)
            seen.add(saved.status_code)
        self.assertLessEqual(seen, {200, 409})

    def test_an_apply_between_loading_and_saving(self):
        main.presets.save({"name": "spa", "configs": {"event": {"track": "spa"}}})
        tab = self.load()
        self.assertEqual(self.client.post("/api/presets/spa/apply").status_code, 200)
        self.assert_asked(self.edit(tab, ambientTemp=30), self.everything(), elsewhere=["track"], yours=["ambientTemp"])

    def test_a_change_while_the_question_is_open(self):
        tab = self.load()
        self.put("event", {**EVENT, "track": "spa"})
        seen = self.edit(tab, ambientTemp=30).json()["detail"]["changed"]["version"]
        for now, groups in (({**EVENT, "track": "imola"}, {"elsewhere": ["track"], "yours": ["ambientTemp"]}),
                            (EVENT, {"yours": ["ambientTemp"]})):  # changed back: still not what was described
            self.put("event", now)
            for choice in ("unconflicted", "all"):
                with self.subTest(choice, track=now["track"]):
                    r = self.save(tab, {**EVENT, "ambientTemp": 30}, ["ambientTemp"], choice=choice, seen=seen)
                    self.assert_asked(r, self.everything(), **groups)
        self.put("event", json.dumps({**EVENT, "track": "spa"}, indent=7))  # only the layout
        r = self.save(tab, {**EVENT, "ambientTemp": 30}, ["ambientTemp"], choice="all", seen=seen)
        self.assertEqual(r.status_code, 200)

    # ---------- backups ----------
    def test_saves_within_one_second_all_leave_a_backup(self):
        for temp in range(12):
            self.assertEqual(self.edit(self.load(), ambientTemp=temp).status_code, 200)
        kept = [json.loads(p.read_bytes().decode("utf-16"))["ambientTemp"] for p in self.backups()]
        self.assertEqual(kept, [24, *range(11)])  # sorting by name is sorting by time

    # ---------- passwords ----------
    def test_no_password_leaves_the_server_in_a_refusal(self):
        self.put("settings", {**SETTINGS, "nested": {"dbPassWord": "SECRET-n1", "list": [{"password": "SECRET-l1", "a": 1}]}})
        tab = self.load("settings")
        self.put("settings", {**SETTINGS, "adminPassword": "SECRET-theirs", "password": "SECRET-join", "spectatorPassword": "",
                              "nested": {"dbPassWord": "SECRET-n2", "list": [{"password": "SECRET-l1", "a": 2}, {"password": "SECRET-l2"}]}})
        r = self.save(tab, {**tab["base"], "adminPassword": "SECRET-mine"}, ["adminPassword"], "settings")
        self.assertEqual(r.status_code, 409)
        self.assertNotIn("SECRET", r.text)
        now = {s["key"]: s.get("now") for s in r.json()["detail"]["changed"]["settings"]}
        self.assertEqual(now["nested"], {"dbPassWord": "changed (not shown)", "list": [
            {"password": "(not shown)", "a": 2}, {"password": "changed (not shown)"}]})
        self.assertEqual({now[k] for k in ("adminPassword", "password", "spectatorPassword")}, {"changed (not shown)"})
        self.assertEqual(self.save(tab, {**SETTINGS, "adminPassword": "SECRET-mine"}, ["adminPassword"], "settings",
                                   choice="all", seen=r.json()["detail"]["changed"]["version"]).status_code, 200)
        self.assertNotIn("SECRET", "\n".join(self.log()))

    def test_no_password_in_the_answer_to_a_request_that_is_not_valid(self):
        body = {"data": {"adminPassword": "SECRET-x"}, "version": "v", "base": {"password": "SECRET-y"}, "changed": []}
        bad = [{k: v for k, v in body.items() if k != key} for key in body]
        bad += [{**body, "data": ["SECRET-x"]}, {**body, "version": None}, {**body, "changed": "SECRET"}, {**body, "choice": "SECRET"}]
        before = self.everything()
        for sent in bad:
            for url in ("/api/config/settings/save", "/api/config/settings"):
                r = self.client.put(url, json=sent)
                if url.endswith("/save"):
                    self.assertEqual(r.status_code, 422, sent)
                if r.status_code == 422:
                    self.assertNotIn("SECRET", r.text)
                self.assertEqual(self.everything(), before) if url.endswith("/save") else None
                self.put("settings", SETTINGS)
                before = self.everything()

    # ---------- old pages and scripts ----------
    def test_a_save_without_the_check_works_as_before(self):
        self.put("event", {**EVENT, "track": "spa"})
        r = self.client.put("/api/config/event", json={"data": EVENT})
        self.assertEqual((r.status_code, self.file(), len(self.backups())), (200, EVENT, 1))

    def test_unknown_version_compares_the_settings(self):
        tab = {**self.load(), "version": "unknown"}
        self.assertEqual(self.edit(tab, ambientTemp=30).status_code, 200)
        self.assert_asked(self.edit(tab, rain=0.5), self.everything(), elsewhere=["ambientTemp"], yours=["rain"])

    def test_unknown_section(self):
        r = self.save(self.load(), EVENT, [], "nope")
        self.assertEqual(r.status_code, 400)


if __name__ == "__main__":
    unittest.main()
```

**For the test plan**, which `docs/qa_page.js` can do unless marked:

- The example of the UX with two pages at the same time: two processes of `qa_page.js`, where one waits for a file that the other makes.
- The mock-up of UX 3.1, line by line, and each button's row in its table.
- Every row of UX 3.4 and of the table in 5.5, texts included.
- The cases of 5.3, in both views and after switching.
- `sameSetting()` and `withoutPasswords()` against `same()` and `without_passwords()` on many random values. They must never differ.
- Failures in every step of 5.4, a lost answer to each request, and an apply while a save is under way.
- The box: Dismiss, a second box, a failed load, a repair, an apply.
- Preview: the table of UX 3.3, `true → 1`, emptied text, HTML in a name.
- Labels: each table head and card label equals its entry in the lists.
- Browser only: focus, Escape, double click, Tab order, screen reader words, four buttons in one row, 760 and 320 pixels, long lists.

**Older checks this contradicts:**

| Plan | Check | Expect instead |
| --- | --- | --- |
| `entry-list-settings-test-plan.md` | I2 | `Entry 1 › Driver 1 › NationalityArgentina→Germany` |
| same | I5 | `TrackSpa→Red Bull Ring`, `Session 1 › Hour8→9`, `Session 2{"sessionType":"R"}→—`, `Entry 1 › Custom Car"My Car.json"→"my_car.json"`, `Entry 1 › Server AdminOn→—`, `Entry 1 › Override Custom Car Model-1new`, `Entry 2{"drivers":[{"playerID":"S2"}]}new`, and the headings and the count as before |
| same | W10 (browser) | `Entry 1 › Driver 1 › Nationality`, Argentina → Germany |
| `failed-load-test-plan.md` | A12 passes, but its lost answer no longer happens: `loseReply()` waits for a `PUT` to `/api/config/event` | Give it `/api/config/event/save` |

## 7. How each requirement is met

| # | Delivered by | Tested by |
| --- | --- | --- |
| UX-1 | 3, 4.2, 5.2: version and values from one read | Python: deleted, new, unreadable and UTF-8 file, apply |
| UX-2 | 4.2: `ConfigChanged` before `write()` | Python: `assert_asked()` compares files, backups and log |
| UX-3 | 4.1 | Python: "no question"; page against server on random values |
| UX-4 | 4.2: lock in `save()`, `write()`, `write_many()` and `presets_apply()` | Python: two saves, a save and an apply, many times |
| UX-5 | 4.2: `seen` | Python: a change while the question is open |
| UX-6 | 4.1, 5.3 | Python: groups. Page: cases of 5.3 |
| UX-7 | 5.4: the dialog does not touch the tab | Page: Cancel, then compare both views and the file |
| UX-8 | 5.2, 5.4: read first, then fill | Page: failures |
| UX-9 | 5.4, 5.5: `notSavedBox()` with `full` and `expand` | Page: long list, added car, third change |
| UX-10 | 3: `without_passwords()`, `withoutPasswords()`, handler in 4.3 | Python: 409, 422 and log. Page: text of dialog and box |
| UX-11 | 4.2: `_backup()` | Python: twelve saves in one second |
| UX-12 | 5.5, 5.6 | Browser |
| UX-13 | 4.2, 5.5 | Python: states. Page: texts |
| UX-14 | 4.2, 4.3: required fields, own route, reason for a file that cannot be opened | Python: missing fields, unknown version, no access |
| UX-15 | 4.1: `combine()`, then `write()` | Python: "combining keeps every other setting" |
| UX-16 | 5.4: the tab is read again | Page: both views, next save |
| UX-17 | 5.4: "⚠ partly saved", red toast | Page |
| UX-18 | 5.5: `offered`; the server refuses it as well | Page. Python: "nothing to combine" |
| UX-19 | 5.1 | Page: the same change in all three |
| UX-20 | Next table | Older test plans |

**What must not change.** R9, R10, R16, R17, R20 and R21 are not touched beyond moving code. At risk:

| # | Risk | Why it still holds |
| --- | --- | --- |
| R1, R5 | The save is split into functions, on a new route | Same order: "saving…", lock, answer, unlock, text, toast |
| R2, R3 | `base` or `version` out of date after a save would ask about the user's own save | `savedAs()` sets both, and brings the other view up to date as before |
| R4 | `edits` is set at a switch | It is only read when saving. The carried text and form are as before |
| R6 | The problem list can now follow the dialog | Same function and texts. The dialog is closed first, and the edits stay |
| R7 | One more question in the row | "Save anyway?" comes first and is not repeated |
| R8 | The combination could lose unknown settings | It starts from the file, not from the form |
| R11, R18 | Another path that writes | It ends in `write()` and in the same log call |
| R12 | A tab is put back after an apply | Only if its own save was refused at that moment. Otherwise tabs reload, and boxes go |
| R13 | Edits only in the box | `unsavedIn` looks at the views, not at the box |
| R14 | `presets_apply()` is indented under the lock | Same steps in the same order |
| R15 | New dialog | Cancel last and focused. All buttons ignore `detail > 1` |
| R19 | `changesIn()` and `diffRow()` are rewritten | Without options they give the same rows and tags. Checks I2 to I5 |

## 8. Existing issues nearby

- **The browser's message for invalid JSON can quote the text.** Chrome's "Unexpected token …" holds a few characters around the mistake. In Advanced JSON of the Server tab that can be part of a password, in a toast for 3.5 seconds, above the same text in the editor. Not part of the conflict, and not changed.
- A file that holds `null` broke its tab. `readConfig()` now treats it as empty, because Load Newer Settings can lead there.
- A file with `NaN`, a lone surrogate or extreme nesting cannot be opened in a tab ("HTTP 500").
- JavaScript rounds whole numbers above 2^53. A tab that saves such a setting changes it, as today.
- A disk error in the middle of a write can leave a damaged file. The backup is there, and the next save now says that the file cannot be read.

## 9. Definition of done

- Behaviour in place, automated tests and test plan passing, README updated.
- Every older plan passes, with the corrections in section 6.
- The map in `CLAUDE.md` has a line for `app/config_compare.py`.
- No new dependencies, and the version number is unchanged.
