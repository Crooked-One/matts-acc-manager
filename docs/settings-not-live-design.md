# Saved settings that are not live: technical design

Status: approved by the user on 2026-12-30. Written against commit `c54440b` on 2026-12-29. Covers [#36](https://github.com/Crooked-One/matts-acc-manager/issues/36) and [#52](https://github.com/Crooked-One/matts-acc-manager/issues/52), and settles [#48](https://github.com/Crooked-One/matts-acc-manager/issues/48).

Reviewed: 2026-12-29, against the code. The blocks below were run as a prototype.

Specification: [settings-not-live-ux.md](settings-not-live-ux.md), approved. "UX 6.2" means its section 6.2; UX-1 to UX-29 and R1 to R27 are its requirements and its list of what must not change. Test plan: `settings-not-live-test-plan.md`, written after approval.

## 1. Summary

The game server never says which settings it read. So the app **watches the seven files itself**, all the time, also when no page is open. When Docker reports a new start, the app keeps a copy of the files as they were. It says "the server started with this" only about a file that it saw in place before the start and that did not change until the server had read it. About every other file it says that it cannot tell.

From that copy follow the count, the dots, the list and the restore. All of them, and the server status, come from one answer that every tab asks for every 5 seconds.

What never happens: a guess shown as a fact, a password in an answer or a log, a restart that no click asked for, a restore that writes something else than what the server started with.

**Out of scope:** UX section 11.

**One stage, one build worker.** The page needs the new answers and the answers have no other user, so half of it cannot be tried. All code is in this document and is applied with one command. Check it in this order, so that a fault shows where it is: Python tests, status block and dots, texts beside Save, dialog, restore, then the browser.

| File in `app/` | Change |
| --- | --- |
| `running.py` | New. What the server started with, whether that is known, the answers, the restore, the record |
| `config_compare.py` | `differences()` and `hide_passwords()` |
| `config_store.py` | One place through which every write goes, so that `running.py` knows its time; `put_back()` |
| `online.py` | Uses the shared question to Docker; its longest wait can be chosen |
| `main.py` | Four new requests, `live` in the answer to a save, `settings` in `/api/live/drivers`, the origin check |
| `static/running.js` | New. Text beside Save, Restart Server, the dialog |
| `static/app.js`, `static/presets.js` | One clock for every tab, status block, dots; a reload of single tabs |
| `static/index.html`, `static/styles.css` | The block, the dialog, the phone layout |

`CLAUDE.md` and `README.md` change with them.

## 2. Decisions

The user's decisions are in the UX document. Everything here is by design.

| Topic | Decision | Alternatives, and why not |
| --- | --- | --- |
| How the app knows what the server started with | It watches the files and compares the time at which it saw them with Docker's `StartedAt` | **Dates of the files and of their backups against `StartedAt`:** needs no watching and works at once after an upgrade. But a copy tool keeps old dates, so an edit after the start can look older than the start; of two edits in a row only the last date is left; network shares have a clock of their own; backups can be deleted. Each of these ends in a wrong "live". **`cfg/current/`:** five of seven files, rewritten by the server in its own form, and drivers may be in its entry list. **The date of the last status change (ctime):** the start scripts of common game containers change owner or rights at each start, which sets it. **A copy only when the app itself restarts the server:** exact, but blind to Unraid, a crash and Docker's automatic restart |
| Does a restart from the app give more certainty | A little. The app looks at the files directly before it asks Docker, so an edit made outside the app in the last 5 seconds before is known too. Afterwards the same rule applies as for every start | A separate, stronger state for such starts: two rules for one question, and the settings can still change before the server reads them |
| When the server has read its files | 5 seconds after the app first saw that it wrote `cfg/current/`. The app sees that up to 5 seconds late, because `watch()` can still be in its 5-second pause when a start begins; it then looks every second. What changes before that is "cannot tell" until the next start, never "live" | **A fixed time after the start:** on a real server between 2 and 13 seconds passed until it wrote them, and a slow disk takes longer. **A line of the server's output:** there is none for Assists and Balance of Performance, and it needs `--tty` |
| Whose clock counts | The app's own. Docker runs on the same computer, behind a socket. If the clock is set, the noted times are moved along | Dates of files. They only show that somebody wrote a file again, and in one place that `cfg/current/` is new, after a check that the files are on the same clock |
| Reading instead of looking at the date | All seven files are read at every look, every 5 seconds. They are a few KB | Reading only after a new date or size: misses an edit that kept both |
| What is kept | The seven files as they were at the last start, byte for byte, in one file in the data folder | **Only in memory:** every update of the app would lead to "cannot compare". **As backups in `cfg-backups`:** people delete those, and the start is not a save. **Hashes:** cannot be listed or restored |
| Comparing | `same()` of `config_compare.py`, plus one rule for Race Rules | A second set of rules in JavaScript. The page only gives names to the differences that the server sends, with `changesIn()` |
| Naming the state that a list showed | An HMAC over the start and all files, with a key that is new at every start of the app | Plain hashes: with them a guessed password could be tested. A counter: would be the same again after a restart of the app |
| New requests | `/api/running` with `restart` and `restore` below it, with the origin check of #91 | More fields for `/api/docker`: a request from another page could still restart without them. Checking the origin there too is a change to an existing request that scripts may use; it is listed in section 7 |
| The text beside Save | The answer to the save says at once what is live | A second request afterwards: up to 2 seconds of "Saving…", and it can fail by itself |
| One clock | `whoTick()` runs on every tab. The Dashboard asks `/api/live/drivers` as today, other tabs `/api/live/status` | **Always `/api/live/drivers`:** reads the output of the container for a tab that does not show it. **A second timer:** two answers that can contradict each other |
| Load | The app looks at Docker every 5 seconds, whether 0 or 20 pages are open. Pages without the Dashboard get the result of that look | A question to Docker for each page |
| Frontend code in this document | All of it, although frontends are usually only described | The states depend on each other, and the prototype has run them |

## 3. Data

`<data>/running-settings.json`, written by the app only.

| | |
| --- | --- |
| Holds | Container ID and time of the last start; the seven files as they were then (base64) and whether that is certain; hash, date and time seen of the present files; dates of two files of `cfg/current/` |
| **Private** | It can hold the passwords of the server, as `cfg/` and `cfg-backups/` do. Nothing in it is sent, logged or exported. Requests get names, values without passwords, and `seen` |
| Rights | 0600, for the app's user. It is made with these rights, not changed to them later |
| Size | A third more than the seven files together: about 6 KB, more with a long entry list. One file; it does not grow |
| Written | Only when something in it is new: after a start, a save or an edit. Not at each look. Beside the old one first, then renamed |
| Goes | Replaced at each new start. Deleting it is safe: the app then says "Can't Compare Settings" until the next start |
| Damaged, of another format, or not writable | One line in the container log, without contents. The app goes on without it, or keeps it in memory |

### What the user sees in each case

"Unknown" means: that section reads "The app cannot tell whether this section changed." It counts as no change, and the line is "Can't Compare Settings" if nothing else waits.

| Case | Result |
| --- | --- |
| First run after the upgrade, server already running | All seven unknown, until the next start |
| Server started while ACC Manager was not running | Files that are as ACC Manager last saw them: compared as usual. Files with another content or date, and files that were missing: unknown |
| ACC Manager updated or restarted, server still running | Nothing changes. Edits made meanwhile are found and listed with the values of the start |
| Edited outside the app | Listed with old and new values within 5 seconds, or 15 on the page. Two edits in a row, or a kept old date, make no difference |
| Saved or edited between the start and the moment the server has read its files | Unknown until the next start, also if it was the server that wrote the file. Other sections are not affected |
| No `cfg/current/` is ever written, for example because the folder is not mounted | Files that do not change after the start: live. Files that do: unknown |
| Clock set back or forward while the app runs | No effect, with one rare exception: see 6.6 |
| `StartedAt` in the future, for example because the clock was set back while the app was off | All unknown until the next start |
| `StartedAt` or the container changes between two looks | That is a new start. An older answer that arrives late is ignored |
| Backups missing or deleted | No effect |
| New file | "This file did not exist when the server started, …". Not restorable |
| Deleted file | "*file*.json was deleted since the server started." Restorable |
| File that is not valid JSON now | One change, with the warning, restorable. If it was so at the start already: the warning only, and no change |
| File that was not valid JSON at the start and has changed since | One change, "Previous values unknown", not restorable. The server may have replaced it by its defaults |
| Valid JSON that is no object, such as `[]` | One row, named after the file |
| Nested deeper than any save allows, or not readable for the app | Unknown |
| Restart outside the app, a crash, an automatic restart by Docker | A new start like any other |
| The game starts again inside its container, without a new `StartedAt` | Recognised by a second writing of `cfg/current/`. Files that changed since the start: unknown. The others: live. For a few seconds before, the old answer stays |
| Network share with coarse dates or another clock | No effect. If the clocks differ, more can be unknown after a start |

## 4. Backend

Apply with `python3 docs/qa_run.py apply docs/settings-not-live-design.md`.

### 4.1 The comparison

```python file=app/config_compare.py
<<<<<<<
"""
from __future__ import annotations

import json
from typing import Any
=======

differences() compares the saved settings with those that the game server started with, for the page.
"""
from __future__ import annotations

import json
from typing import Any

from .config_rules import EVENT_RULE_SWITCHES
>>>>>>>
<<<<<<<
def compare(base: Any, now: Any, data: dict[str, Any], changed: list[str]) -> list[dict[str, Any]]:
=======
def hide_passwords(before: Any, now: Any, key: str = "") -> tuple[Any, Any]:
    """Both values with every password in them replaced by whether it is the same. Not even that one of
    them is missing or empty can be seen."""
    if "password" in key.lower():
        return NOT_SHOWN, NOT_SHOWN if same(before, now) else SECRET_CHANGED
    if isinstance(before, (dict, list)) and isinstance(now, (dict, list)) and type(before) is not type(now):
        return hide_passwords(before, None)[0], hide_passwords(None, now)[1]
    if isinstance(before, dict) or isinstance(now, dict):
        a, b = (v if isinstance(v, dict) else {} for v in (before, now))
        pairs = {k: hide_passwords(a.get(k), b.get(k), k) for k in dict.fromkeys([*a, *b])}
        hidden = ({k: p[0] for k, p in pairs.items() if k in a or p[0] == NOT_SHOWN},
                  {k: p[1] for k, p in pairs.items() if k in b or p[0] == NOT_SHOWN})
    elif isinstance(before, list) or isinstance(now, list):
        a, b = (v if isinstance(v, list) else [] for v in (before, now))
        rows = [hide_passwords(a[i] if i < len(a) else None, b[i] if i < len(b) else None)
                for i in range(max(len(a), len(b)))]
        hidden = [p[0] for p in rows[:len(a)]], [p[1] for p in rows[:len(b)]]
    else:
        return before, now
    # A value of another type has no password in it: it is no list and no group of settings
    return tuple(h if isinstance(v, (dict, list)) else v for h, v in zip(hidden, (before, now)))


def differences(name: str, before: Any, now: Any) -> list[dict[str, Any]]:
    """The settings of a section that differ, as {"key", "before", "now"} without passwords, in the order
    of the file. In eventRules, true and 1 differ, because the game server reads 1 as off."""
    if not isinstance(before, dict) or not isinstance(now, dict):  # [] or "text" is valid JSON too
        key = f"{name}.json"
        before, now = {key: before}, {key: now}

    def on(key: str, value: Any) -> bool:
        return name == "eventRules" and key in EVENT_RULE_SWITCHES and value is True

    out = []
    for key in dict.fromkeys([*now, *before]):
        old, new = before.get(key), now.get(key)
        if not same(old, new) or on(key, old) != on(key, new):
            old, new = hide_passwords(old, new, key)
            out.append({"key": key, "before": old, "now": new})
    return out


def compare(base: Any, now: Any, data: dict[str, Any], changed: list[str]) -> list[dict[str, Any]]:
>>>>>>>
```

### 4.2 The running settings

```python file=app/running.py
"""Which settings the game server is running with, and what differs in the saved files.

The game reads its files when it starts and never says what it read. So this app watches the files
itself. A file is known to be what the server started with only if the app saw it before the start
and it did not change until the server had read it. In every other case the app says that it cannot
tell. The dates of files decide nothing: a copy tool can keep an old date, and a network share has a
clock of its own.

The settings at the start are kept in <data>/running-settings.json, for as long as that start is the
last one. They hold passwords, so only the app may read the file, and nothing in it is sent or logged.
"""
from __future__ import annotations

import asyncio
import base64
import contextlib
import hashlib
import hmac
import json
import logging
import os
import secrets
import time
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from .config_compare import differences
from .config_store import CONFIG_FILES, ConfigStore, parse_config
from .config_rules import too_deep
from .docker_ctl import DockerCtl

# uvicorn's own logger, so that messages show in the container log
log = logging.getLogger("uvicorn.error")

EVERY = 5             # seconds between two looks at the files and at Docker
SOON = 1              # the same while a start is under way: what is saved then may have been read or not
START_SECONDS = 120   # how long that is done at most
DOCKER_SECONDS = 8    # for one answer of Docker
FRESH_SECONDS = 10    # an answer of Docker that is older is not used, but asked for again
READ_SECONDS = 5      # after the server wrote cfg/current/: by then it has read every file
# The two files of cfg/current/ whose content cannot change while the server runs. It writes all of them
# once per start, also when nothing is new. Drivers who join have a place in entrylist.txt.
MARKS = ("configuration.txt", "settings.txt")

NONE, UNREAD = "no file", "unreadable"  # instead of the digest of a file


@dataclass
class _Seen:
    """A file as the app last saw it."""
    digest: str
    changed: int      # its date, only to notice that somebody wrote it again
    since: float      # a time at which it was in place like this. It has not changed since
    by_app: bool = False
    raw: bytes | None = None


@dataclass
class _Start:
    """A file as it was when the server started. `sure`: it is also what the server read."""
    digest: str
    raw: bytes | None
    sure: bool


class ListOutdated(Exception):
    """The settings are not the ones that the list showed, so nothing was done."""


class NotRestorable(ValueError):
    """The app does not have the settings that the server started with."""


class RunningSettings:
    def __init__(self, store: ConfigStore, docker: DockerCtl, data_dir: str | Path):
        self.store, self._docker = store, docker
        self.record = Path(data_dir) / "running-settings.json"
        self._secret = secrets.token_bytes(32)
        self._seen: dict[str, _Seen] = {}
        self._start: dict[str, _Start] = {}
        self._run: tuple[str, str] | None = None  # container and time of its start
        self._started = 0.0
        self._mark: Any = None       # the dates of MARKS
        self._mark_since = 0.0       # when the app first saw them,
        self._mark_after = 0.0       # and when it last saw the ones before
        self._dates_count = False    # whether the files are on the clock of this computer
        self._read = False           # the server has read its files: later changes are not live
        self._kept = ""              # what the record holds
        self._complaint = ""
        self._ahead = time.time() - time.monotonic()
        self._looked = 0.0  # when the app last looked at the files
        self._status: dict[str, Any] | None = None  # Docker's last answer, and when it was asked for
        self._asked = float("-inf")
        self._task: asyncio.Task | None = None
        self._load()
        store.look = self.look

    # ---------- the files ----------
    def look(self, wrote: Iterable[str] = ()) -> None:
        """Notice what changed in the files. ConfigStore calls it before it writes, and after that with
        the sections that it `wrote`, so the time of a change made by the app is known exactly."""
        with self.store.lock:
            now = self._clock()
            for name in CONFIG_FILES:
                self._look_at(name, now, name in wrote)
            mark = [self._date(self.store.cfg_dir / "current" / f) for f in MARKS]
            if mark != self._mark:
                if self._run and (self._read or self._mark_is_new()):
                    # Written a second time since the container started. If the game started again inside
                    # it, it has read what was there by then. If not, it has not. Only a file that has
                    # not changed since the start is the same either way.
                    for name, start in self._start.items():
                        start.sure = start.sure and self._seen[name].since <= self._started
                self._mark, self._mark_after = mark, min(self._looked or self._mark_since, now)
                self._mark_since, self._read = now, False
            self._mark_since = min(self._mark_since, now)
            self._looked = now
            if self._run and now >= self._mark_since + READ_SECONDS and self._mark_is_new():
                self._read = True
            self._keep()

    def _clock(self) -> float:
        """The time. If the clock was set since the last look, the times noted so far are moved along, so
        that they can still be compared with each other and with the next start."""
        now = time.time()
        ahead = now - time.monotonic()
        step, self._ahead = ahead - self._ahead, ahead
        if abs(step) > 0.5:
            for seen in self._seen.values():
                seen.since += step
            self._started += step
            self._mark_since += step
            self._mark_after += step
            self._looked += step if self._looked else 0
        return now

    def _mark_is_new(self) -> bool:
        """Whether the server wrote cfg/current/ after the last start. First seen after it is not enough:
        it can be from the end of the run before. So the old one must have been seen after the start,
        or the date must be later, if the files have the same clock as Docker, to a second."""
        dated = self._dates_count and all(d is not None and d / 1e9 > self._started + 1 for d in self._mark or [None])
        return self._mark_since > self._started and (self._mark_after > self._started or dated)

    def _look_at(self, name: str, now: float, by_app: bool) -> None:
        path, old = self.store.path_for(name), self._seen.get(name)
        raw: bytes | None = None
        try:
            changed = os.stat(path).st_mtime_ns
            raw = path.read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
        except FileNotFoundError:
            digest, changed = NONE, 0
        except OSError:
            digest, changed = UNREAD, 0
        if old and old.digest == digest and (by_app or old.changed == changed):
            old.raw, old.changed = raw, changed
            old.since = min(old.since, now)  # the clock was set back while the app was off
            return
        self._seen[name] = _Seen(digest, changed, now, by_app, raw)
        if name in self._start and not self._read:
            self._start[name].sure = False  # nobody knows which of the two the server got

    @staticmethod
    def _date(path: Path) -> int | None:
        try:
            return os.stat(path).st_mtime_ns
        except OSError:
            return None

    # ---------- Docker ----------
    async def inspect(self, timeout: int = DOCKER_SECONDS) -> tuple[dict[str, Any], dict[str, Any]]:
        """DockerCtl.inspect() for everyone who needs the status, so that no start is missed."""
        asked = time.monotonic()
        status, details = await self._docker.inspect(timeout)
        await asyncio.to_thread(self._inspected, asked, status, details)
        return status, details

    def _inspected(self, asked: float, status: dict[str, Any], details: dict[str, Any]) -> None:
        with self.store.lock:
            if asked < self._asked:
                return  # a later question was answered first
            if not self._looked:
                self.look()
            self._asked, self._status = asked, status
            if not status["ok"] or status["status"] != "running":
                return  # a container that is not running still has the time of its last start
            try:
                run = (str(details["Id"]), str(details["State"]["StartedAt"]))
                started = datetime.fromisoformat(run[1]).timestamp()
            except (KeyError, TypeError, ValueError):
                self._run, self._start = None, {}
                return
            if run == self._run:
                return
            now = self._clock()
            # A start in the future: the clock was set back since, so the times say nothing.
            clock = started <= now + 1
            self._run, self._started, self._read = run, started, False
            self._start = {name: _Start(s.digest, s.raw, clock and s.since <= started and s.digest != UNREAD)
                           for name, s in self._seen.items()}
            self._keep()

    async def refresh(self) -> None:
        """Look at the files and at Docker now."""
        await asyncio.to_thread(self.look)
        await self.inspect()

    async def recent(self) -> None:
        """The same, unless it was done just now. Requests at the same time share it."""
        if time.monotonic() - self._asked < FRESH_SECONDS:
            return
        task = self._task
        if task is None or task.done() or task.get_loop() is not asyncio.get_running_loop():
            task = self._task = asyncio.create_task(self.refresh())
        await asyncio.wait({task})

    async def watch(self) -> None:
        """Runs as long as the app does, also when no page is open: only who saw a file before the start
        knows what the server read."""
        while True:
            try:
                await self.refresh()
            except Exception as e:  # noqa: BLE001 - the next look must come. Its text could hold a setting
                self._complain(f"The settings files could not be looked at: {type(e).__name__}")
            starting = self._run and not self._read and time.time() - self._started < START_SECONDS
            await asyncio.sleep(SOON if starting else EVERY)

    # ---------- the answers ----------
    def now(self) -> dict[str, Any]:
        """Docker's last answer and what it means for the settings, with the age of the answer. For a
        page that does not need to know who is online."""
        with self.store.lock:
            age = time.monotonic() - self._asked
            docker = self._status if self._status and age < DOCKER_SECONDS + EVERY + 2 else {}
            return {"docker": docker, "settings": self.state(docker), "age": round(age, 1) if docker else 0}

    def state(self, docker: dict[str, Any], full: bool = False) -> dict[str, Any]:
        """What differs from the running settings, for this answer of Docker. The page draws the status
        and the settings from the same one, so that they cannot contradict each other.

        state     checking, stopped, live, waiting (changes) or unknown; `why` says why it is unknown
        count     changes in all sections; `changed` and `unclear` name the sections
        broken    saved files that are not valid JSON, changed or not
        With `full` also `list`, without any password, and `seen`, which names this very state.
        """
        out: dict[str, Any] = {"state": "checking", "why": None, "count": 0, "changed": [], "unclear": [], "broken": []}
        if not docker:
            return out
        word = docker.get("status")
        if not docker["ok"] or word in ("paused", "restarting"):
            return {**out, "state": "unknown", "why": word if docker["ok"] else "docker"}
        if word != "running":
            return {**out, "state": "stopped"}
        with self.store.lock:
            sections = [self._section(name) for name in CONFIG_FILES]
            seen = self._token() if full else None
        out["count"] = sum(s["count"] for s in sections)
        out["changed"] = [s["section"] for s in sections if s["count"]]
        out["unclear"] = [s["section"] for s in sections if s["kind"] == "unclear"]
        out["broken"] = [s["section"] for s in sections if s["broken"]]
        out["state"] = "waiting" if out["count"] else "unknown" if out["unclear"] else "live"
        out["why"] = "start" if out["state"] == "unknown" else None
        if full:
            out.update(seen=seen, list=[s for s in sections if s["kind"] != "same" or s["broken"]])
        return out

    def _section(self, name: str) -> dict[str, Any]:
        start, seen = self._start.get(name), self._seen.get(name)
        known = start if start and start.sure else None
        if seen is None or seen.digest == UNREAD:
            return {"section": name, "kind": "unclear", "count": 0, "broken": False, "restore": False, "rows": []}
        found = _compared(name, known is not None, known.raw if known else None, seen.raw)
        return {**found, "by_app": seen.by_app}

    def _token(self) -> str:
        """Names the state of all files. The key is new with each start of the app, so nothing about the
        files can be learned from it."""
        state = [self._run, *([name, s.digest, start.digest if (start := self._start.get(name)) and start.sure else None]
                              for name, s in sorted(self._seen.items()))]
        return hmac.new(self._secret, json.dumps(state).encode(), hashlib.sha256).hexdigest()

    # ---------- what the list offers ----------
    def check(self, seen: str) -> None:
        """Raises ListOutdated unless `seen` names the state as it is now."""
        with self.store.lock:
            self.look()
            if not hmac.compare_digest(seen.encode(errors="replace"), self._token().encode()):
                raise ListOutdated("The settings changed while this list was open. Nothing was restarted or restored.")

    def restore(self, sections: list[str], seen: str) -> list[str]:
        """Put these files back as they were when the server started, byte for byte, all or none. Raises
        ListOutdated, NotRestorable, KeyError or WriteFailed."""
        with self.store.lock:
            self.check(seen)
            for name in sections:
                self.store.path_for(name)
                if not self._section(name)["restore"]:
                    raise NotRestorable("Nothing was restored, because the previous values of a section are not known.")
            names = [name for name in CONFIG_FILES if name in sections]
            self.store.put_back({name: self._start[name].raw for name in names})
            return names

    # ---------- the record ----------
    def _keep(self) -> None:
        """Write the record if something in it is new."""
        text = json.dumps({
            "format": 1, "run": self._run, "started": self._started, "read": self._read,
            "mark": self._mark, "mark_since": self._mark_since, "mark_after": self._mark_after,
            "seen": {n: [s.digest, s.changed, s.since, s.by_app] for n, s in self._seen.items()},
            "start": {n: [s.digest, None if s.raw is None else base64.b64encode(s.raw).decode(), s.sure]
                      for n, s in self._start.items()}})
        if text == self._kept:
            return
        tmp = self.record.with_name(self.record.name + ".tmp")
        try:
            tmp.unlink(missing_ok=True)
            with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
                f.write(text)
                f.flush()
                os.fsync(f.fileno())
            self._dates_count = self._same_clock(tmp)
            os.replace(tmp, self.record)
            self._kept = text
        except OSError as e:  # it goes on without, until the app is started again
            with contextlib.suppress(OSError):
                tmp.unlink(missing_ok=True)
            self._complain(f"{self.record.name} could not be written: {e.strerror}")

    @staticmethod
    def _same_clock(just_written: Path) -> bool:
        """A network share dates files by its own clock, or only to two seconds."""
        return abs(os.stat(just_written).st_mtime - time.time()) < 1

    def _load(self) -> None:
        try:
            text = self.record.read_text()
            d = json.loads(text)
            if d["format"] != 1:
                return
            seen = {n: _Seen(str(v[0]), int(v[1]), float(v[2]), bool(v[3])) for n, v in d["seen"].items()}
            start = {n: _Start(str(v[0]), None if v[1] is None else base64.b64decode(v[1], validate=True), v[2] is True)
                     for n, v in d["start"].items()}
            for s in start.values():
                if s.digest != (NONE if s.raw is None else hashlib.sha256(s.raw).hexdigest()):
                    s.sure = False
            if set(seen) != set(CONFIG_FILES) or start and set(start) != set(CONFIG_FILES):
                return
            for s in seen.values():
                if s.digest == NONE:  # no date would show that it was there and gone while the app was off
                    s.since = time.time()
            run = (str(d["run"][0]), str(d["run"][1])) if d["run"] else None
            mark = d["mark"] and [None if v is None else int(v) for v in d["mark"]]
            since, after, started, read = float(d["mark_since"]), float(d["mark_after"]), float(d["started"]), d["read"] is True
        except FileNotFoundError:
            return
        except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, RecursionError) as e:
            self._complain(f"{self.record.name} could not be read, so the app starts without it: {type(e).__name__}")
            return
        self._seen, self._start, self._run, self._kept = seen, start, run, text
        self._mark, self._mark_since, self._mark_after = mark, since, after
        self._started, self._read = started, read

    def _complain(self, text: str) -> None:
        if text != self._complaint:  # once, not every few seconds
            log.error(text)
        self._complaint = text


@lru_cache(maxsize=2 * len(CONFIG_FILES))
def _compared(name: str, known: bool, before: bytes | None, now: bytes | None) -> dict[str, Any]:
    """One section of the list. `known`: `before` is what the server started with, None if there was no
    file. The answer is shared, so nobody may change it.

    kind      same, changed, new, deleted, or unclear if it cannot be compared
    values    whether the old values are known
    """
    out = {"section": name, "kind": "unclear", "count": 0, "broken": False, "restore": False, "values": known, "rows": []}
    sides = []
    for raw in (before, now):
        settings, readable = None, True
        if raw is not None:
            try:
                settings = parse_config(name, raw)
            except RecursionError:
                return out
            except ValueError:
                readable = False
            if too_deep(settings):  # no save makes such a file, and an answer could not hold it
                return out
        sides.append((settings, readable))
    (old, old_readable), (new, new_readable) = sides
    out["broken"] = not new_readable
    if not known:
        return out
    if before == now:
        return {**out, "kind": "same"}
    changed = {**out, "kind": "changed", "count": 1, "restore": True}
    if before is None:
        return {**changed, "kind": "new", "restore": False}
    if not old_readable:  # the server may have replaced it, or run with values of its own
        return {**changed, "values": False, "restore": False}
    if now is None:
        return {**changed, "kind": "deleted"}
    if not new_readable:
        return changed
    rows = differences(name, old, new)
    if not rows:
        return {**out, "kind": "same"}
    # The entry list and Balance of Performance count as one change each: one edit can touch many values
    return {**changed, "count": 1 if name in ("entrylist", "bop") else len(rows), "rows": rows}
```

### 4.3 The changes elsewhere

```python file=app/config_store.py
<<<<<<<
from .safe_files import WriteFailed, write_files
=======
from .safe_files import UNCHANGED, WriteFailed, write_files
>>>>>>>
<<<<<<<
import threading
from pathlib import Path
from typing import Any, NamedTuple
=======
import threading
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any, NamedTuple
>>>>>>>
<<<<<<<
class ConfigUnreadable(ValueError):
=======
def decode(raw: bytes) -> str:
    """UTF-16LE with a BOM (what ACC and this app write), UTF-16LE without one,
    or UTF-8 with or without a BOM (what text editors write). Config text starts
    with an ASCII character, so UTF-16LE has a zero second byte and UTF-8 never does."""
    if raw.startswith(b"\xff\xfe"):
        return raw[2:].decode("utf-16-le", errors="replace")
    if len(raw) >= 2 and raw[1] == 0:
        return raw.decode("utf-16-le", errors="replace")
    return raw.decode("utf-8-sig", errors="replace")


def parse_config(name: str, raw: bytes) -> Any:
    """The settings in a file, for comparing. ValueError if it is not valid JSON or holds what an answer
    cannot, RecursionError if it is nested far deeper than any save allows."""
    settings = json.loads(decode(raw))
    canonical(settings)
    json.dumps(settings, ensure_ascii=False, allow_nan=False).encode()
    return without_old_names(name, settings)


class ConfigUnreadable(ValueError):
>>>>>>>
<<<<<<<
        self.lock = threading.RLock()
=======
        self.lock = threading.RLock()
        # Called before files are written, and afterwards with their names. See RunningSettings.look().
        self.look: Callable[[Iterable[str]], None] = lambda wrote=(): None
>>>>>>>
<<<<<<<
    @staticmethod
    def _decode(raw: bytes) -> str:
        """UTF-16LE with a BOM (what ACC and this app write), UTF-16LE without one,
        or UTF-8 with or without a BOM (what text editors write). Config text starts
        with an ASCII character, so UTF-16LE has a zero second byte and UTF-8 never does."""
        if raw.startswith(b"\xff\xfe"):
            return raw[2:].decode("utf-16-le", errors="replace")
        if len(raw) >= 2 and raw[1] == 0:
            return raw.decode("utf-16-le", errors="replace")
        return raw.decode("utf-8-sig", errors="replace")
=======
    _decode = staticmethod(decode)
>>>>>>>
<<<<<<<
            settings = json.loads(self._decode(raw))
            canonical(settings)  # refuses what compare() could not go through
            json.dumps(settings, ensure_ascii=False, allow_nan=False).encode()  # what an answer cannot hold
        except (ValueError, RecursionError):
            return Live(UNREADABLE, _bytes_version(raw))
        settings = without_old_names(name, settings)
        return Live(CHANGED, _settings_version(settings), settings)
=======
            settings = parse_config(name, raw)
        except (ValueError, RecursionError):
            return Live(UNREADABLE, _bytes_version(raw))
        return Live(CHANGED, _settings_version(settings), settings)
>>>>>>>
<<<<<<<
    def write(self, name: str, data: dict[str, Any], backup: bool = True) -> dict[str, Any]:
=======
    def _put(self, contents: dict[str, bytes], backup: bool = True) -> dict[str, Path | None]:
        """Write these files, all or none. Returns the backups. Every write goes through here."""
        with self.lock:
            self.look()
            try:
                kept = write_files({name: (self.path_for(name), content) for name, content in contents.items()},
                                   self._backup if backup else None)
            except WriteFailed as e:  # some files can hold the new content all the same
                self.look([name for name, state in e.states.items() if state != UNCHANGED])
                raise
            self.look(contents)
            return kept

    def put_back(self, contents: dict[str, bytes]) -> None:
        """Put old files back as they were, also with settings that a save would refuse. Raises WriteFailed."""
        self._put(contents)

    def write(self, name: str, data: dict[str, Any], backup: bool = True) -> dict[str, Any]:
>>>>>>>
<<<<<<<
        with self.lock:
            kept = write_files({name: (self.path_for(name), content)}, self._backup if backup else None)[name]
=======
        kept = self._put({name: content}, backup)[name]
>>>>>>>
<<<<<<<
        contents = {name: (self.path_for(name), self._content(name, data)) for name, data in changes.items()}
        with self.lock:
            write_files(contents, self._backup)
=======
        self._put({name: self._content(name, data) for name, data in changes.items()})
>>>>>>>
```

```python file=app/online.py
<<<<<<<
import unicodedata
from dataclasses import dataclass
=======
import unicodedata
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
>>>>>>>
<<<<<<<
    def __init__(self, docker: DockerCtl) -> None:
        self.docker = docker
=======
    def __init__(self, docker: DockerCtl, inspect: Callable[[int], Awaitable[tuple]] | None = None) -> None:
        self.docker = docker
        self._inspect = inspect or docker.inspect  # RunningSettings.inspect() learns from each answer
>>>>>>>
<<<<<<<
    async def look(self) -> dict[str, Any]:
        """The answer for the page. Requests at the same time share one reading."""
=======
    async def look(self, wait: float = ANSWER_SECONDS) -> dict[str, Any]:
        """The answer for the page, after `wait` seconds at most. Requests at the same time share one
        reading."""
>>>>>>>
<<<<<<<
        done, _ = await asyncio.wait({task}, timeout=ANSWER_SECONDS)
=======
        done, _ = await asyncio.wait({task}, timeout=wait)
>>>>>>>
<<<<<<<
        status, details = await self.docker.inspect(DOCKER_SECONDS)
=======
        status, details = await self._inspect(DOCKER_SECONDS)
>>>>>>>
```

```python file=app/main.py
<<<<<<<
from __future__ import annotations

import logging
import os
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
=======
from __future__ import annotations

import asyncio
import logging
import os
import re
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
>>>>>>>
<<<<<<<
from pydantic import BaseModel
=======
from pydantic import BaseModel, Field
>>>>>>>
<<<<<<<
from .safe_files import CHANGED, UNKNOWN, WriteFailed
=======
from .running import ListOutdated, NotRestorable, RunningSettings
from .safe_files import CHANGED, UNKNOWN, WriteFailed
>>>>>>>
<<<<<<<
online = WhoIsOnline(docker)
api = AccApi()  # optional HTTP extension point
auth = AuthManager(DATA_DIR)
activity = ActivityLog(DATA_DIR)

app = FastAPI(title="Matt's ACC Manager", version=APP_VERSION)
=======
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
>>>>>>>
<<<<<<<
    With a session, a request that changes presets or applies one must also come from
    the app's own page or from a script, not from a page of another origin."""
=======
    With a session, a request that changes presets, applies one, or restarts or restores from
    the list of changes must also come from the app's own page or from a script, not from a
    page of another origin."""
>>>>>>>
<<<<<<<
        elif (path.startswith("/api/presets") and request.method not in ("GET", "HEAD", "OPTIONS")
=======
        elif (path.startswith(("/api/presets", "/api/running")) and request.method not in ("GET", "HEAD", "OPTIONS")
>>>>>>>
<<<<<<<
class DockerAction(BaseModel):
    action: str
=======
class DockerAction(BaseModel):
    action: str


class RunningAction(BaseModel):
    """What the list of changes offers. `seen` names the state that it showed."""
    seen: str


class RunningRestore(RunningAction):
    sections: list[str] = Field(min_length=1)
>>>>>>>
<<<<<<<
    return _write_config(name, request, lambda: store.save(
        name, body.data, body.version, body.base, body.changed, body.choice, body.seen))
=======
    result = _write_config(name, request, lambda: store.save(
        name, body.data, body.version, body.base, body.changed, body.choice, body.seen))
    return {**result, "live": running.now()}  # for the text beside Save
>>>>>>>
<<<<<<<
    """Who is online, from the output of the game container. See WhoIsOnline.look()."""
    return await online.look()
=======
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
>>>>>>>
<<<<<<<
def _apply_failed(e: WriteFailed, title: Any, user: str) -> HTTPException:
    if e.unchanged:
        activity.record("could not apply preset", detail=f"{title} ({e.words}, nothing changed)", user=user)
        return _disk_refused(e)
    listed = [f"{word}: {', '.join(found)}" for word, state in (("changed", CHANGED), ("not known", UNKNOWN))
              if (found := [section for section, s in e.states.items() if s == state])]
    activity.record("partly applied preset", detail=f"{title} ({', '.join([e.words, *listed])})", user=user)
=======
def _many_failed(e: WriteFailed, title: Any, user: str, failed: str, partly: str) -> HTTPException:
    """The answer and the log line when several files were to be written. `failed` and `partly` begin the
    log line."""
    if e.unchanged:
        activity.record(failed, detail=f"{title} ({e.words}, nothing changed)", user=user)
        return _disk_refused(e)
    listed = [f"{word}: {', '.join(found)}" for word, state in (("changed", CHANGED), ("not known", UNKNOWN))
              if (found := [section for section, s in e.states.items() if s == state])]
    activity.record(partly, detail=f"{title} ({', '.join([e.words, *listed])})", user=user)
>>>>>>>
<<<<<<<
            raise _apply_failed(e, preset.get("name") or name, _user(request)) from e
=======
            raise _many_failed(e, preset.get("name") or name, _user(request),
                               "could not apply preset", "partly applied preset") from e
>>>>>>>
<<<<<<<
@app.post("/api/docker")
async def docker_action(body: DockerAction, request: Request):
    result = await docker.action(body.action)
    if result.get("ok"):
        verbs = {"start": "started", "stop": "stopped", "restart": "restarted"}
        activity.record(
            f"{verbs.get(body.action, body.action)} game container",
            detail=docker.container,
            user=_user(request),
        )
    return result
=======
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
>>>>>>>
<<<<<<<
MIN_PASSWORD_LEN = 4
=======
LIST_WAITS = 1.0  # seconds for the names of the drivers, when a click waits for the list

MIN_PASSWORD_LEN = 4
>>>>>>>
```

```markdown file=CLAUDE.md
<<<<<<<
| `app/config_compare.py` | Compares what a tab loaded, the file and what the tab saves, so that a save cannot undo a newer change |
=======
| `app/config_compare.py` | Compares what a tab loaded, the file and what the tab saves, so that a save cannot undo a newer change; and the saved settings with the running ones |
| `app/running.py` | Which settings the game server started with, and whether that is known; restoring them. Watches the files and Docker while the app runs |
>>>>>>>
<<<<<<<
| `app/static/login.html`, `app/static/new-password.html` | Sign-in; the page that asks for a new password while there is no `auth.json`. Each has its script inside |
=======
| `app/static/running.js` | The text beside Save and the dialog with the saved settings that are not live. Loads before app.js, which draws the status block and the dots |
| `app/static/login.html`, `app/static/new-password.html` | Sign-in; the page that asks for a new password while there is no `auth.json`. Each has its script inside |
>>>>>>>
<<<<<<<
- The version number appears in `README.md`, `app/main.py`, `app/static/app.js` and `unraid/acc-server-manager.xml`; do not bump it unless asked.
=======
- Every write of a live file goes through `ConfigStore._put()`: `running.py` has to know the exact time of it.
- The version number appears in `README.md`, `app/main.py`, `app/static/app.js` and `unraid/acc-server-manager.xml`; do not bump it unless asked.
>>>>>>>
```

```markdown file=README.md
<<<<<<<
- **Race control** — start / restart / stop the game container via the Docker
  socket, straight from the dashboard.
=======
- **Race control** — start / restart / stop the game container via the Docker
  socket, straight from the dashboard.
- **Saved, but not live** — the game reads its settings only when it starts. The
  app shows on every tab how many saved settings the server is not using yet and
  lists them. From there you can restart, or restore the settings the server is
  running with. The app says that it cannot compare them until the game server
  has started once while the app was running, and whenever it cannot reach
  Docker. It keeps the settings of the last start in
  `<data>/running-settings.json`. That file holds the server's passwords, like
  the files in `cfg/` and `cfg-backups/`, and only the app's user may read it.
>>>>>>>
```

### 4.4 Requests

All need a session. None of the GET requests writes a log line, a backup or a config file.

| Request | Answer | Status |
| --- | --- | --- |
| `GET /api/live/drivers` | As before, plus `settings` | 200 |
| `GET /api/live/status` | `{docker, settings, age}`. `age`: seconds since the app asked Docker | 200 |
| `PUT /api/config/{name}/save` | As before, plus `live`, in the form of `/api/live/status` | as before |
| `GET /api/running` | `/api/live/drivers`, with `settings.list` and `settings.seen` too. It looks at files and Docker now, and waits 1 second at most for the drivers | 200 |
| `POST /api/running/restart` `{seen}` | As `/api/docker`: `{ok: true, action: "restart", …}` | 200 |
| … Docker cannot be reached or refuses | `{ok: false, error}` | 200 |
| `POST /api/running/restore` `{seen, sections}` | `{restored: […], live}` | 200 |
| Both, the state is not that of `seen` | `{message, outdated: "changed"}` | 409 |
| Both, the server is not running | `{message, outdated: "stopped"}` | 409 |
| Restore, a section whose old values are unknown, or a new file | Message | 422 |
| Restore, no section, or `seen` missing | | 422 |
| Restore, a name that is no section | Message | 400 |
| Restore, the disk refused and nothing changed / something changed | `{message, disk}` as for an apply | 422 / 500 |
| Both, from a page of another origin | As for presets (#91) | 403 |

`settings` is `{state, why, count, changed, unclear, broken}`:

| `state` | When |
| --- | --- |
| `live` | Running, and all seven are the same |
| `waiting` | Running, `count` is above 0 |
| `unknown` | Nothing waits and something is unclear (`why: "start"`), or the container is `paused` or `restarting` (that word), or Docker cannot be asked (`docker`) |
| `stopped` | Any other state of the container |
| `checking` | The app has no answer of Docker yet |

Log lines: "restored running settings — settings, event"; "could not restore running settings — …" and "partly restored running settings — …" in the form that a failed apply has. A restart leaves the line it leaves today.

**Traps**

- **Two orders matter in `_put()`:** look, write, look, all under the store's lock. Without the first look, an edit made outside the app just before a save would be taken for the save. The second look also comes when the write failed: a file that could not be put back is a change by the app, and the files left unchanged are not.
- **`inspect()` is shared** by the background loop and `online.py`, so that no page can see a new start before `running.py` does. Nobody else may call `DockerCtl.inspect()` for a status that is shown.
- **An exited container still has the `StartedAt` of its last run.** A start is taken over only while Docker says "running".
- **`cfg/current/` of the run before** can be written or first seen after the new start. `_mark_is_new()` says what makes it count.
- **Only `configuration.txt` and `settings.txt`** of `cfg/current/` are watched. Whether the server writes `entrylist.txt` again when a driver joins is not known.
- **`_compared()` keeps its last results**, because it runs on every request. Its key is the content itself. Its result is shared, so nobody may change it.
- **`1` and `true`** are the same everywhere except in the switches of Race Rules, where the server reads `1` as off.
- **The number of rows of the server is the count.** The page may show more rows for one change, such as four values of one session.
- **`/api/docker` looks at the files before the restart**, and at Docker after it. So the answer that follows a click already knows the new start.

## 5. Frontend

```html file=app/static/index.html
<<<<<<<
      <div id="sidebar-docker-status" class="sidebar-status muted">checking…</div>
=======
      <div id="status-block" class="status-block"><span class="status-row"><span class="dot idle"></span><span id="sidebar-docker-status">Checking…</span></span><span class="status-row"><span class="dot idle"></span><span id="sidebar-settings-status">Checking Settings…</span></span></div>
>>>>>>>
<<<<<<<
        <div id="docker-status" class="muted">checking…</div>
=======
        <div id="docker-status" class="muted">Checking…</div>
>>>>>>>
<<<<<<<
<script src="/static/presets.js"></script>
=======
<script src="/static/presets.js"></script>
<script src="/static/running.js"></script>
>>>>>>>
```

```css file=app/static/styles.css
<<<<<<<
  padding: 14px 8px 4px; border-top: 1px solid var(--border);
}
.sidebar-status { font-size: .78rem; display: flex; align-items: center; gap: 7px; }
=======
  padding: 14px 0 4px; border-top: 1px solid var(--border); /* as wide as the tab names, for the longest text */
}
/* The server status and the settings, two lines in one box. The same box with or without being a
   button, so nothing moves when it changes. */
.status-block {
  display: block; position: relative; width: 100%; min-height: 54px; margin: 0; padding: 8px; text-align: left;
  background: var(--bg); border: 1px solid var(--border); border-radius: 8px;
  color: var(--muted); font-family: inherit; font-size: .75rem;
}
.status-row { display: flex; align-items: flex-start; gap: 7px; line-height: 18px; }
.status-row > :last-child { min-width: 0; } /* a text that wraps goes on under itself, not under the light */
.status-row .dot { margin: 4.5px 0 0; flex-shrink: 0; }
button.status-block::after {
  content: "›"; position: absolute; right: 11px; top: 50%; transform: translateY(-50%);
  font-size: 1.15rem; line-height: 1;
}
.status-block.waiting { border-color: #8a6a24; }
.status-block.waiting::after, .status-block.waiting .status-row + .status-row { color: #d9a441; }
#nav .tab-dot { margin: 0 0 0 auto; flex-shrink: 0; }
>>>>>>>
<<<<<<<
.save-bar { display: flex; gap: 10px; align-items: center; margin-top: 16px; }
=======
.save-bar { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin-top: 16px; }
>>>>>>>
<<<<<<<
/* ---------- a save that would undo newer changes (dialog) ---------- */
=======
/* ---------- settings that are not live (dialog) ---------- */
.live-dialog { width: min(700px, calc(100vw - 28px)); }
.live-list { max-height: 40vh; overflow-y: auto; margin: 12px 0; padding-top: 0; }
.live-list table { width: 100%; border-collapse: collapse; table-layout: fixed; }
.live-list th, .live-list td { text-align: left; padding: 4px 8px 4px 0; vertical-align: top; overflow-wrap: anywhere; font-weight: 400; }
.live-list thead th {
  position: sticky; top: 0; background: #0b0e11; padding: 9px 8px 6px 0;
  font-size: .72rem; color: var(--muted); border-bottom: 1px solid var(--border);
}
.live-list .sec th { padding-top: 12px; }
.live-list .sec-row { display: flex; justify-content: space-between; align-items: center; gap: 10px; }
.live-list .sec-row strong { font-size: .68rem; letter-spacing: .8px; text-transform: uppercase; color: var(--muted); }
.live-list td.saved { color: var(--ok); font-weight: 600; }
.live-list .note { color: var(--muted); }
.live-list .note.warn { color: #d9a441; }

/* ---------- a save that would undo newer changes (dialog) ---------- */
>>>>>>>
<<<<<<<
.dot.ok { background: var(--ok); } .dot.bad { background: var(--err); } .dot.warn { background: #d9a441; }
=======
.dot.ok { background: var(--ok); } .dot.bad { background: var(--err); } .dot.warn { background: #d9a441; }
.dot.idle { background: #6b7783; }
>>>>>>>
<<<<<<<
  /* Stack layout; sidebar becomes a two-row header: brand + restart on top,
=======
  /* Stack layout; sidebar becomes a three-row header: brand + restart on top, the status block,
>>>>>>>
<<<<<<<
  .sidebar-footer {
    flex-direction: row; flex-wrap: wrap; justify-content: flex-end; align-items: center;
    border-top: none; padding: 0; gap: 10px;
  }
  .sidebar-status { white-space: nowrap; }
=======
  .sidebar-footer { display: contents; } /* its two parts go into different rows */
  .status-block { order: 2; font-size: .82rem; }
  #nav .tab-dot { margin-left: 0; }
>>>>>>>
<<<<<<<
  .newer-changes .diff-sides { flex-basis: 100%; }
=======
  .newer-changes .diff-sides { flex-basis: 100%; }
  /* The list of changes: the name above both values, each with its column's name. */
  .live-list thead { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  .live-list tr { display: block; padding: 5px 0; }
  .live-list th, .live-list td { display: block; padding: 1px 0; }
  .live-list td[data-c] { display: inline-block; margin-right: 16px; }
  .live-list td[data-c]::before { content: attr(data-c) " "; color: var(--muted); font-weight: 400; font-size: .78rem; }
  .live-list .sec button { min-height: 44px; }
>>>>>>>
```

```js file=app/static/app.js
<<<<<<<
  err.disk = obj?.disk || null;
=======
  err.disk = obj?.disk || null;
  err.outdated = obj?.outdated || null; // the list of changes is no longer true: "changed" or "stopped"
>>>>>>>
<<<<<<<
async function loadConfig(name, tabId) {
=======
async function loadConfig(name, tabId, after) {
>>>>>>>
<<<<<<<
  else showConfig(name, tabId, read);
=======
  else showConfig(name, tabId, read, after);
>>>>>>>
<<<<<<<
function showConfig(name, tabId, read, after) {
=======
function showConfig(name, tabId, read, after) {
  delete savedNotes[name]; // its text goes with the old tab
>>>>>>>
<<<<<<<
   Advanced JSON, `state` is the text beside Save, `focus` is "save" or "view". */
=======
   Advanced JSON, `saved` ({ live, partly }) is for the text beside Save, `focus` is "save" or "view". */
>>>>>>>
<<<<<<<
  const saveBtn = el("button", { class: "primary" }, "Save");
  const state = el("span", { class: "muted" });
=======
  const saveBtn = el("button", { class: "primary" }, "Save");
  const state = el("span", { class: "muted", role: "status" });
  const reviewBtn = el("button", { type: "button", class: "hidden", onclick: (ev) => openChanges(ev, null, reviewBtn, tabId) }, "Review and Restart");
  // Every text beside Save goes through one of these two, so the button never outlives its text.
  const note = (text) => {
    delete savedNotes[name];
    reviewBtn.classList.add("hidden");
    buttonNote(state, text);
  };
  const noteSaved = (live, partly) => {
    const said = savedText(name, live?.settings, partly);
    note(said.text);
    reviewBtn.classList.toggle("hidden", !said.review);
    if (said.stays) savedNotes[name] = { ...said, clear: () => note("") };
    if (!live) return;
    takeWho(live); // the block and the dots,
    if (who.waiting) askWho(true); // and an answer from before the save must not undo them
  };
>>>>>>>
<<<<<<<
    if (!inJson && !numbersReadable("Not saved")) { buttonNote(state, "⚠ Not Saved"); return; }
=======
    if (!inJson && !numbersReadable("Not saved")) { note("⚠ Not Saved"); return; }
>>>>>>>
<<<<<<<
  const send = async (out, inJson, changed) => {
    buttonNote(state, "Saving…");
=======
  const send = async (out, inJson, changed) => {
    note("Saving…");
>>>>>>>
<<<<<<<
      if (!e.changed) { saveFailed(e, inJson); return; }
      buttonNote(state, "⚠ Not Saved");
=======
      if (!e.changed) { saveFailed(e, inJson); return; }
      note("⚠ Not Saved");
>>>>>>>
<<<<<<<
    buttonNote(state, "Saved ✓");
=======
    noteSaved(reply.live);
>>>>>>>
<<<<<<<
      buttonNote(state, "⚠ Save Not Confirmed");
=======
      note("⚠ Save Not Confirmed");
>>>>>>>
<<<<<<<
    } else if (e.disk) {
      buttonNote(state, "⚠ Not Saved");
=======
    } else if (e.disk) {
      note("⚠ Not Saved");
>>>>>>>
<<<<<<<
      buttonNote(state, "⚠ Not Saved");
      showProblems("Not saved", e, kept, configLabel);
    } else {
      buttonNote(state, "⚠ " + e.message);
=======
      note("⚠ Not Saved");
      showProblems("Not saved", e, kept, configLabel);
    } else {
      note("⚠ " + e.message);
>>>>>>>
<<<<<<<
        await answered("unconflicted");
=======
        const { live } = await answered("unconflicted");
>>>>>>>
<<<<<<<
          if (error) { showLoadError(name, tabId, error); return; }
          showConfig(name, tabId, read, { inJson, state: partly ? "⚠ Partly Saved" : "Saved ✓", focus: "save" });
=======
          if (error) { showLoadError(name, tabId, error); askWho(true); return; }
          showConfig(name, tabId, read, { inJson, saved: { live, partly }, focus: "save" });
>>>>>>>
<<<<<<<
    };
  };
  saveBar.append(saveBtn, state);
=======
    };
  };
  saveBar.append(saveBtn, state, reviewBtn);
>>>>>>>
<<<<<<<
  const editedSinceSave = () => { if (state.textContent === "Saved ✓") buttonNote(state, ""); };
=======
  const editedSinceSave = () => { if (state.textContent === "Saved ✓" || savedNotes[name]) note(""); };
>>>>>>>
<<<<<<<
  if (after.state) buttonNote(state, after.state);
=======
  if (after.saved) noteSaved(after.saved.live, after.saved.partly);
>>>>>>>
<<<<<<<
  loadDockerStatus();
=======
  askWho();
>>>>>>>
<<<<<<<
/* ---------- who is online: Connected drivers, Clients Online and the two status lines ----------
   All four are drawn from one answer of /api/live/drivers, so they cannot contradict each other.
   The names come from the output of the game container. The entry list has no part in it: it says
   who has a reserved place, not who is there. */
const WHO_EVERY = 5000;     // ms between requests while the Dashboard is on screen
=======
/* ---------- what is true now: who is online, the server status and the settings that are not live ----------
   One clock asks for all of it, on every tab. On the Dashboard, and while the list of changes is open,
   everything comes from one answer of /api/live/drivers. Other tabs need no names, so they ask
   /api/live/status, which costs the server nothing. Status, settings and dots are always drawn from
   the same answer (who.side), so they cannot contradict each other.
   The names come from the output of the game container. The entry list has no part in it: it says
   who has a reserved place, not who is there. */
const WHO_EVERY = 5000;     // ms between requests while the page is on screen
>>>>>>>
<<<<<<<
  signedOut: false,
  since: Date.now(),      // when the Dashboard came on screen
=======
  side: null, sideAt: 0,  // the last answer that knows the container: { docker, settings }
  sideBad: null,          // a later answer that does not, or that there was none
  signedOut: false,
  since: Date.now(),      // when the page or the Dashboard came on screen
>>>>>>>
<<<<<<<
const whoCard = liveCard("Clients Online", "…", "checking");
=======
const whoCard = liveCard("Clients Online", "…", "Checking");
>>>>>>>
<<<<<<<

const WHO_TEXTS = {
  checking: ["Checking who is online…", "…", "checking"],
  "signed-out": ["You are signed out. Sign in again and this page carries on, with your unsaved changes.", "—", "unknown"],
  "no-answer": ["ACC Manager does not answer, so this page cannot tell who is online. Trying again…", "—", "unknown"],
  unreachable: ["The app cannot tell who is online, because it cannot reach the game container. The reason is under Game container above.", "—", "unknown"],
  stopped: ["The server is not running.", "0", "server not running"],
  "no-tty": ["The app cannot show who is online yet. The game server reports joins and leaves minutes late until its container gets one extra setting.", "—", "setup needed, see Connected drivers"],
  unreadable: ["The app cannot tell who is online, because it cannot read the game container's output. The reason is in the container log of ACC Manager.", "—", "unknown"],
=======
const needsDrivers = () => dashboardShown() || Boolean($(".live-dialog"));

const WHO_TEXTS = {
  checking: ["Checking who is online…", "…", "Checking"],
  "signed-out": ["You are signed out. Sign in again and this page carries on, with your unsaved changes.", "—", "Unknown"],
  "no-answer": ["ACC Manager does not answer, so this page cannot tell who is online. Trying again…", "—", "Unknown"],
  unreachable: ["The app cannot tell who is online, because it cannot reach the game container. The reason is under Game container above.", "—", "Unknown"],
  stopped: ["The server is not running.", "0", "Server Not Running"],
  "no-tty": ["The app cannot show who is online yet. The game server reports joins and leaves minutes late until its container gets one extra setting.", "—", "Setup Needed, See Connected Drivers"],
  unreadable: ["The app cannot tell who is online, because it cannot read the game container's output. The reason is in the container log of ACC Manager.", "—", "Unknown"],
>>>>>>>
<<<<<<<
async function askWho() {
  if (who.waiting && within(who.asked, WHO_GIVE_UP)) return;
  const mine = who.waiting = {};
  who.asked = Date.now();
  let answer;
  try {
    answer = await api("/api/live/drivers", { stay: true });
    if (answer?.state !== "online" && !WHO_TEXTS[answer?.state]) throw new Error("The server's reply could not be read");
=======
/* The status and the settings that are true now, by the same rule. */
function sideNow() {
  if (who.signedOut) return { state: "signed-out" };
  if (who.side && within(who.sideAt, WHO_GOOD_FOR)) return who.side;
  if (who.sideBad) return who.sideBad;
  return { state: within(who.since, WHO_GOOD_FOR) ? "checking" : "no-answer" };
}

/* `fresh`: something was just changed here, so an answer on its way is out of date. */
async function askWho(fresh = false) {
  if (!fresh && who.waiting && within(who.asked, WHO_GIVE_UP)) return;
  const mine = who.waiting = {};
  who.asked = Date.now();
  const drivers = needsDrivers();
  let answer;
  try {
    answer = await api(drivers ? "/api/live/drivers" : "/api/live/status", { stay: true });
    if (drivers ? answer?.state !== "online" && !WHO_TEXTS[answer?.state] : !isRow(answer?.docker)) throw new Error(UNREADABLE);
>>>>>>>
<<<<<<<
  who.signedOut = answer.state === "signed-out";
=======
  takeWho(answer);
}

/* An answer of /api/live/drivers, /api/live/status or /api/running, or what stands for a missing one. */
function takeWho(answer) {
  who.signedOut = answer.state === "signed-out";
  if (who.signedOut) Object.assign(who, { side: null, sideBad: null });
  else if (answer.docker?.ok) Object.assign(who, { side: answer, sideAt: Date.now() - (answer.age || 0) * 1000, sideBad: null });
  else who.sideBad = answer.docker?.error || answer.error ? answer : { state: "checking" };
  if (!answer.state) { drawWho(); return; } // it says nothing about drivers
>>>>>>>
<<<<<<<
/* The Dashboard, or the browser tab with it, comes on screen. */
function resumeWho() {
  who.since = Date.now();
=======
/* What the page knew about the server is no longer true, for example after a restart. */
function askAgain() {
  Object.assign(who, { good: null, bad: null, side: null, sideBad: null, since: Date.now() });
  drawWho();
  askWho(true);
}

/* The Dashboard, or the browser tab, comes on screen. */
function resumeWho() {
  who.since = Date.now();
  if (!within(who.sideAt, WHO_GOOD_FOR)) Object.assign(who, { side: null, sideBad: null });
>>>>>>>
<<<<<<<
  if (!dashboardShown()) return;
=======
  if (document.hidden) return;
>>>>>>>
<<<<<<<
  const [, number, below] = WHO_TEXTS[now.state] || ["", String(now.clients), "live"];
=======
  const [, number, below] = WHO_TEXTS[now.state] || ["", String(now.clients), "Live"];
>>>>>>>
<<<<<<<
  if (dashboardShown()) draw("lines", [now.state, now.docker, now.error], () => drawDockerStatus(now));
=======
  if (document.hidden) return;
  $(".live-dialog")?._drivers?.(); // the number of drivers in the open list of changes
  const side = sideNow();
  draw("lines", [side.state, side.docker, side.error, side.settings], () => {
    drawDockerStatus(side);
    drawTabDots(side);
    dropUntrueNotes(side);
  });
>>>>>>>
<<<<<<<
/* The line under Game container and the one in the sidebar. On the Dashboard they are drawn with the
   panel, from the same answer. */
async function loadDockerStatus() {
  if (dashboardShown()) return askWho();
  let now;
  try {
    now = { docker: await api("/api/docker/status", { stay: true }) };
  } catch (e) {
    now = e.status === 401 ? { state: "signed-out" } : { state: "no-answer", error: e.message };
  }
  if (dashboardShown()) return; // meanwhile the panel has taken over
  who.drawn.lines = null;
  drawDockerStatus(now);
}

function drawDockerStatus({ state, docker, error }) {
  const box = $("#docker-status"), side = $("#sidebar-docker-status");
  const dot = (kind) => el("span", { class: "dot " + kind });
=======
/* The line under Game container and the block in the sidebar. */
function drawDockerStatus({ state, docker, error, settings }) {
  const box = $("#docker-status");
  const dot = (kind) => el("span", { class: "dot " + kind });
  let line;
>>>>>>>
<<<<<<<
    box.replaceChildren(dot(up ? "ok" : "bad"), `${docker.container}: `, el("strong", {}, docker.status));
    side.replaceChildren(dot(up ? "ok" : "bad"), `server ${up ? "running" : "stopped"}`);
  } else if (docker?.error) {
    box.replaceChildren(dot("warn"), `${docker.error}${docker.hint ? " — " + docker.hint : ""}`);
    side.replaceChildren(dot("warn"), "status unknown");
  } else if (state === "checking") {
    box.textContent = side.textContent = "checking…";
  } else if (error) {
    box.textContent = "⚠ " + error;
    side.textContent = "⚠ status unavailable";
  } else {
    for (const line of [box, side]) line.replaceChildren(dot("warn"), "status unknown");
=======
    box.replaceChildren(dot(up ? "ok" : "bad"), `${docker.container}: `, el("strong", {}, titleCase(docker.status)));
    line = up ? ["ok", "Server Running"] : ["bad", "Server Stopped"];
  } else if (docker?.error) {
    box.replaceChildren(dot("warn"), `${docker.error}${docker.hint ? " — " + docker.hint : ""}`);
    line = ["warn", "Status Unknown"];
  } else if (state === "checking") {
    line = ["idle", box.textContent = "Checking…"];
  } else {
    box.replaceChildren(...(error ? ["⚠ " + error] : [dot("warn"), "Status Unknown"]));
    line = ["warn", error ? "Status Unavailable" : "Status Unknown"];
  }
  drawStatusBlock(line, settingsLine(settings, state));
}

/* The second line of the block: light, text, and whether the block is a button. */
function settingsLine(settings, state) {
  if (settings?.state === "waiting") return ["warn", `${settings.count} Change${settings.count === 1 ? "" : "s"} Not Live`, true];
  if (settings?.state === "live") return ["ok", "Saved Settings Are Live", false];
  if (settings?.state === "stopped") return ["idle", "Saved Settings Load on Start", false];
  if (settings?.state === "checking" || (!settings && state === "checking")) return ["idle", "Checking Settings…", false];
  return ["idle", "Can't Compare Settings", true];
}

function drawStatusBlock(server, [kind, text, isButton]) {
  let block = $("#status-block");
  if ((block.localName === "button") !== isButton) {
    const hadFocus = document.activeElement === block;
    const next = isButton
      ? el("button", { type: "button", id: "status-block", onclick: (ev) => openChanges(ev) })
      : el("div", { id: "status-block" });
    next.append(...block.childNodes);
    block.replaceWith(next);
    block = next;
    if (hadFocus) $(".sidebar .restart-btn").focus({ preventScroll: true });
  }
  block.className = "status-block" + (kind === "warn" ? " waiting" : "");
  if (isButton) block.setAttribute("aria-label", `${server[1]}, ${text}`);
  [[server[0], "#sidebar-docker-status", server[1]], [kind, "#sidebar-settings-status", text]].forEach(([light, id, words], i) => {
    block.children[i].children[0].className = "dot " + light;
    $(id).textContent = words;
  });
}

/* A dot on each tab whose settings are not live. It says nothing about unsaved edits. */
function drawTabDots({ settings }) {
  for (const { id, file } of CONFIG_TABS) {
    const button = $(`#nav button[data-tab="${id}"]`), there = button.querySelector(".tab-dot");
    const wanted = Boolean(file && settings?.changed.includes(file));
    if (wanted && !there) button.append(el("span", { class: "dot warn tab-dot", role: "img", title: "Changes Not Live", "aria-label": "Changes Not Live" }));
    if (!wanted) there?.remove();
>>>>>>>
<<<<<<<
document.addEventListener("click", async (ev) => {
  const t = ev.target, action = t.dataset.docker;
  if (action) {
    try {
      const res = await dockerAction(action);
      toast(res.ok ? `${action} sent to game container` : `⚠ ${res.error}`, res.ok ? "ok" : "err");
      setTimeout(loadDockerStatus, 1500);
    } catch (e) {
      if (e.unconfirmed) {
        const [label, done] = DOCKER_DONE[action];
        showMessage(`${label} not confirmed`, [notKnown(`the game server was ${done}`),
          "Check the server status on the Dashboard before you try again."
          + (action === "restart" ? " Another restart disconnects anyone connected." : "")], t);
        setTimeout(loadDockerStatus, 1500);
      } else toast("Docker action failed: " + e.message, "err");
    }
  }
=======
document.addEventListener("click", (ev) => {
  const t = ev.target, action = t.dataset.docker;
  if (action === "restart") restartServer(t, ev);
  else if (action) runDocker(action, t);
>>>>>>>
<<<<<<<
setInterval(whoTick, 1000);
// Before the page is hidden its list goes, and it comes back only if it is still new enough.
document.addEventListener("visibilitychange", () => (dashboardShown() ? resumeWho() : drawWho()));
=======
async function runDocker(action, button) {
  try {
    const res = await dockerAction(action);
    toast(res.ok ? `${action} sent to game container` : `⚠ ${res.error}`, res.ok ? "ok" : "err");
    askAgain();
  } catch (e) {
    if (e.unconfirmed) {
      const [label, done] = DOCKER_DONE[action];
      showMessage(`${label} not confirmed`, [notKnown(`the game server was ${done}`),
        "Check the server status on the Dashboard before you try again."
        + (action === "restart" ? " Another restart disconnects anyone connected." : "")], button);
      askAgain();
    } else toast("Docker action failed: " + e.message, "err");
  }
}

setInterval(whoTick, 1000);
// Before the page is hidden its list goes, and it comes back only if it is still new enough.
document.addEventListener("visibilitychange", () => (document.hidden ? drawWho() : resumeWho()));
>>>>>>>
```

```js file=app/static/presets.js
<<<<<<<
/* Forget cached config tabs after the live config changed, and refresh the open one. */
function reloadConfigTabs() {
  for (const k of Object.keys(loadedData)) delete loadedData[k];
  for (const k of Object.keys(awaited)) delete awaited[k]; // answers on their way can be older than the change
  const active = $(".tab.active");
  if (active) { const id = active.id.replace("tab-", ""); const tab = CONFIG_TABS.find((t) => t.id === id); if (tab?.file) loadConfig(tab.file, id); }
=======
/* Forget cached config tabs after the live config changed, and refresh the open one. `files`: only
   these; the other tabs keep their edits. `after`: see renderEditor(). */
function reloadConfigTabs(files = CONFIG_TABS.map((t) => t.file).filter(Boolean), after = undefined) {
  for (const file of files) {
    delete loadedData[file];
    delete awaited[file]; // answers on their way can be older than the change
  }
  const tab = CONFIG_TABS.find((t) => files.includes(t.file) && $("#tab-" + t.id).classList.contains("active"));
  if (tab) loadConfig(tab.file, tab.id, after);
  askWho(true); // the settings that are not live are others now
>>>>>>>
<<<<<<<
  setTimeout(loadDockerStatus, 1500);
=======
  askAgain();
>>>>>>>
```

```js file=app/static/running.js
/* The saved settings that the game server is not using yet: the text beside Save, Restart Server, and
   the dialog that lists the changes. See app/running.py. The status block and the dots are in app.js. */

/* ---------- the text beside Save ---------- */
const savedNotes = {}; // file name -> the text of a save that stays only as long as it is true

/* Whether the server is known to run, and whether the settings of a tab are, or can be, not live. */
const serverRuns = (s) => ["live", "waiting"].includes(s?.state) || s?.why === "start";
const notLive = (name, s) => s.changed.includes(name) || s.unclear.includes(name);

/* What a save says: { text, review: with the button, stays: until what is untrue }. `s`: the settings
   as the answer to the save has them. `partly`: Save Unconflicted Changes left some out. */
function savedText(name, s, partly) {
  if (serverRuns(s) && notLive(name, s)) {
    return { review: true, stays: "restart",
      text: `${partly ? "⚠ Partly Saved. What was saved goes" : "Saved. Goes"} live when the server restarts.` };
  }
  if (partly) return { text: "⚠ Partly Saved" };
  if (serverRuns(s)) return { text: "Saved ✓" };
  if (s?.state === "stopped") return { text: "Saved. Loads when the server starts.", stays: "start" };
  return { text: "Saved. Takes effect the next time the server starts.", stays: "next start" };
}

/* Take away what is no longer true, whoever restarted, stopped or restored. As long as the state is not
   known, the texts stay. */
function dropUntrueNotes({ settings: s }) {
  for (const [name, { stays, clear }] of Object.entries(savedNotes)) {
    const live = serverRuns(s) && !notLive(name, s);
    if (live || (stays === "restart" && s?.state === "stopped") || (stays === "start" && serverRuns(s))) clear();
  }
}

/* ---------- Restart Server and Restart ---------- */
/* Restart at once, unless that would make changes live or a saved file is not valid JSON. Then the list
   of changes opens. Without an answer in 2 seconds it restarts. */
let findingOut = false;
async function restartServer(button, click) {
  if (findingOut) return; // the second click of a double click
  findingOut = true;
  const late = new Promise((done) => setTimeout(() => done(null), 2000));
  const answer = await Promise.race([readChanges().catch(() => null), late]);
  findingOut = false;
  if (answer?.settings.count || answer?.settings.broken.length) openChanges(click, answer, button);
  else runDocker("restart", button);
}

/* The state now, with the list of changes. Without a session it only fails: the caller goes on. */
async function readChanges() {
  const answer = await api("/api/running", { stay: true });
  if (!Array.isArray(answer?.settings?.broken)) throw new Error(UNREADABLE);
  takeWho(answer);
  return answer;
}

/* ---------- the dialog ---------- */
const NOTHING_DONE = "The settings changed while this list was open. Nothing was restarted or restored.";
const NEXT_START = "Your saved settings are used the next time the server starts.";
const tabNames = (files) => CONFIG_TABS.filter((t) => files.includes(t.file)).map((t) => t.label).join(", ");
const warning = (text) => el("p", { class: "dialog-warning" }, `⚠ ${text}`);

/* What a restart does to the drivers, from the number under Clients Online. */
function driversText() {
  const now = whoNow();
  const [who, bad] = now.state !== "online" ? ["Anyone connected", true]
    : [`The ${now.clients} connected driver${now.clients === 1 ? "" : "s"}`, now.clients > 0];
  return bad ? el("p", { class: "dialog-warning" }, `⚠ Selecting Restart and Apply will restart the server. ${who} will be disconnected and the current session will end.`)
    : el("p", {}, "Nobody is connected. Selecting Restart and Apply will restart the server and end the current session.");
}

/* Open the list of changes. `answer`: of readChanges(), if there is one. `button`: what gets the focus
   afterwards, if it is not the status block. `fromSave`: the tab of Review and Restart. */
function openChanges(click, answer = null, button = null, fromSave = null) {
  if ($(".live-dialog")) return;
  const dialog = el("dialog", { class: "import-dialog live-dialog", "aria-labelledby": "live-title" });
  dialog._tab = fromSave;
  guardDialog(dialog, () => {
    dialog.remove();
    const save = fromSave && $(`#body-${fromSave} .save-bar .primary`);
    const usable = (b) => b?.isConnected && b.localName === "button" && !b.classList.contains("hidden");
    [dialog._done ? save : button, save, button, button ? null : $("#status-block"), $(".sidebar .restart-btn")].find(usable)?.focus({ preventScroll: true });
  });
  dialog.addEventListener("cancel", (ev) => { // Escape in the question before a restore goes back to the list
    if (dialog._cancel && !dialog._busy) { ev.preventDefault(); dialog._cancel(); }
  });
  document.body.appendChild(dialog);
  if (answer) showChanges(dialog, answer);
  else {
    fillDialog(dialog, "Changes Not Live Yet", [el("p", { class: "muted" }, "Checking the server…")]);
    readChanges().then((found) => found, (e) => e).then((found) => { if (dialog.open) showChanges(dialog, found); });
  }
  ignoreDoubleClick(click);
}

/* Title, contents, buttons. The last button closes or cancels, and has the focus. */
function fillDialog(dialog, title, contents, buttons = [], last = null) {
  const lastBtn = last || el("button", { type: "button", onclick: (ev) => { if (!(ev.detail > 1)) dialog.close(); } }, "Close");
  dialog._buttons = [...buttons, lastBtn];
  dialog._drivers = dialog._cancel = null;
  dialog._status = el("p", { class: "muted", role: "status" });
  dialog.replaceChildren(el("h2", { id: "live-title" }, title), ...contents, dialog._status,
    el("div", { class: "dialog-actions" }, ...dialog._buttons));
  if (!dialog.open) dialog.showModal();
  lastBtn.focus({ preventScroll: true }); // on a small screen the text must be read first
  dialog.scrollTop = 0;
}

/* Do `work` with all buttons off and the dialog kept open. Its error is returned as { failed }. */
async function busyIn(dialog, doing, work) {
  dialog._busy = true;
  for (const b of dialog.querySelectorAll("button")) b.disabled = true;
  dialog._status.textContent = doing;
  let result;
  try { result = await work(); } catch (e) { result = { failed: e }; } finally { dialog._busy = false; }
  if (!dialog.open) dialog.showModal();
  return result;
}

const result = (dialog, title, box, ...more) =>
  fillDialog(dialog, title, [el("p", { class: "dialog-error", role: "alert" }, box), ...more.map((m) => (typeof m === "string" ? el("p", {}, m) : m))]);

/* The list, or why there is none. `found`: an answer of readChanges() or its error. `first`: a line above
   the list; `done`: one above the buttons. */
function showChanges(dialog, found, { first = null, done = "" } = {}) {
  const s = found.settings, list = s?.list || [];
  if (!s) return cannotCompare(dialog, "ACC Manager does not answer, or you are signed out, so the settings cannot be compared.");
  if (s.state === "stopped") return fillDialog(dialog, "Server not running", [el("p", {}, "The server is not running. Your saved settings load when it starts.")]);
  if (s.why === "docker" || s.state === "checking") {
    return cannotCompare(dialog, "ACC Manager cannot reach the game container, so it does not know which settings the server is using. The reason is on the Dashboard under Game container.", NEXT_START);
  }
  if (s.why === "paused" || s.why === "restarting") {
    return cannotCompare(dialog, `The game container is ${s.why}, so the app cannot tell which settings the server is using.`, NEXT_START);
  }
  const waits = s.count || s.broken.length;
  if (!waits && s.state === "live") { // nothing to list any more
    dialog.close();
    toast(first ? NOTHING_DONE : "Saved Settings Are Live", first ? "err" : "ok");
    return;
  }
  const restartBtn = el("button", { type: "button", class: "primary", onclick: (ev) => { if (!(ev.detail > 1)) restartAndApply(dialog, s.seen); } }, "Restart and Apply");
  const drivers = el("div", {}, driversText());
  const top = first ? [warning(first)] : [];
  if (!waits) {
    cannotCompare(dialog, "The app cannot tell which settings the server started with, so it cannot list what changed. A restart makes all saved settings live.", drivers, [restartBtn], top);
  } else {
    const back = list.filter((x) => x.restore);
    const ask = (which, all) => (ev) => { if (!(ev.detail > 1)) askRestore(dialog, found, which, all); };
    const unsaved = unsavedTabs();
    fillDialog(dialog, "Changes Not Live Yet", [
      ...top,
      el("p", {}, "The server is still using the settings it started with. Restart it to use the saved ones, or put the running settings back."),
      changesTable(list, ["Setting", "Running", "Saved"], (x) => (x.restore ? el("button", { type: "button", "aria-label": `Restore Section: ${configLabel(x.section)}`, onclick: ask([x]) }, "Restore Section") : null)),
      drivers,
      ...(unsaved.length ? [warning(`Unsaved changes in ${unsaved.join(", ")} are not included. Save them first if they should go live.`)] : []),
      ...(done ? [el("p", { role: "status" }, done)] : []),
    ], [restartBtn, ...(back.length ? [el("button", { type: "button", onclick: ask(back, true) }, "Restore Running Settings")] : [])]);
  }
  dialog._drivers = () => drivers.replaceChildren(driversText()); // drawWho() calls it
}

function cannotCompare(dialog, text, next = null, buttons = [], top = []) {
  fillDialog(dialog, "Settings can't be compared", [...top, el("p", {}, text), ...(typeof next === "string" ? [el("p", {}, next)] : next ? [next] : [])], buttons);
}

/* One table for the list and for the question before a restore, whose columns are the other way round. */
function changesTable(list, columns, buttonOf = () => null) {
  const turned = columns[1] === "Saved";
  const body = CONFIG_TABS.flatMap(({ file, label }) => {
    const x = list.find((s) => s.section === file);
    if (!x) return [];
    const rows = x.rows.flatMap((r) => changesIn(fieldsOf(file), r.key, r.before, r.now, file === "eventRules" ? () => false : sameSetting));
    const wide = (text, cls) => el("tr", {}, el("td", { colspan: "3", class: cls }, text));
    const cells = (c) => {
      const name = el("th", { scope: "row" }, c.name);
      if (c.secret) return el("tr", {}, name, el("td", { colspan: "2" }, "Changed (not shown)"));
      const texts = rowTexts([c])[0];
      return el("tr", {}, name, ...(turned ? [...texts].reverse() : texts).map((t, i) =>
        el("td", { "data-c": columns[i + 1], ...(columns[i + 1] === "Saved" ? { class: "saved" } : {}) }, t)));
    };
    return [
      el("tr", { class: "sec" }, el("th", { colspan: "3", scope: "rowgroup" }, el("div", { class: "sec-row" }, el("strong", {}, label), buttonOf(x)))),
      ...rows.slice(0, MAX_PREVIEW_ROWS).map(cells),
      ...(rows.length > MAX_PREVIEW_ROWS ? [wide(`…and ${rows.length - MAX_PREVIEW_ROWS} more`, "note")] : []),
      ...sectionNotes(x, label, turned).map((t) => wide(t, t.startsWith("⚠") ? "note warn" : "note")),
    ];
  });
  return el("div", { class: "preset-diff live-list", tabindex: "0", role: "group", "aria-label": "Changes" },
    el("table", {}, el("thead", {}, el("tr", {}, ...columns.map((c) => el("th", { scope: "col" }, c)))), el("tbody", {}, ...body)));
}

/* The lines below the rows of a section. `asking`: in the question before a restore. */
function sectionNotes(x, label, asking) {
  const file = `${x.section}.json`, notes = [];
  if (x.broken) notes.push(`⚠ ${file} is not valid JSON.` + (asking ? "" : ` The server may replace it with defaults when it starts. Repair it in ${label}${x.restore ? ", or restore this section" : ""}.`));
  if (x.kind === "unclear") notes.push("The app cannot tell whether this section changed.");
  if (x.kind === "new") notes.push("This file did not exist when the server started, so there is nothing to restore.");
  if (x.kind === "deleted") notes.push(`${file} was deleted since the server started.`);
  if (x.kind === "changed" && !x.values) notes.push(`${x.by_app ? "" : "Edited outside the app. "}Previous values unknown, so this section can't be restored.`);
  return notes;
}

/* Nothing was done, because the list is no longer true. */
async function changedMeanwhile(dialog, e) {
  if (e.outdated === "stopped") {
    askWho(true);
    fillDialog(dialog, "Server not running", [el("p", {}, "The server stopped while this list was open. Nothing was restarted. Your saved settings load when it starts.")]);
    return;
  }
  const found = await busyIn(dialog, "Checking the server…", readChanges);
  showChanges(dialog, found.failed || found, { first: `${NOTHING_DONE} Check the list again.` });
}

async function restartAndApply(dialog, seen) {
  if (dialog._busy) return;
  const r = await busyIn(dialog, "Restarting…", () => api("/api/running/restart",
    { method: "POST", body: JSON.stringify({ seen }), confirmed: (a) => typeof a.ok === "boolean" }));
  const e = r.failed;
  if (e?.outdated) return changedMeanwhile(dialog, e);
  askAgain();
  if (r.ok) {
    dialog._done = true;
    dialog.close();
    toast("The server is restarting with the saved settings.", "ok");
    return;
  }
  result(dialog, "Restart not confirmed", `The restart was not confirmed: ${sentence(e ? e.message : r.error || "no response from Docker")}`,
    "Your settings are saved. Check the server status on the Dashboard before you try again."
    + (e?.unconfirmed ? " Another restart disconnects anyone connected." : ""));
}

/* `which`: the sections of the list to restore. `all`: asked for with Restore Running Settings. */
function askRestore(dialog, found, which, all) {
  const files = which.map((x) => x.section);
  const unsaved = unsavedTabs().filter((t) => which.some((x) => configLabel(x.section) === t));
  const stay = all ? found.settings.list.filter((x) => !x.restore && x.kind !== "same") : [];
  const unknown = stay.filter((x) => x.kind !== "new").map((x) => x.section), added = stay.filter((x) => x.kind === "new").map((x) => x.section);
  const copies = which.filter((x) => x.kind !== "deleted").length;
  fillDialog(dialog, all ? "Restore Running Settings?" : `Restore ${configLabel(files[0])}?`, [
    el("p", {}, "These saved settings go back to what the server is running with. The server is not restarted."),
    changesTable(which, ["Setting", "Saved", "Back To"]),
    ...(unsaved.length ? [warning(`Unsaved changes in ${unsaved.join(", ")} will be lost.`)] : []),
    ...(unknown.length ? [el("p", {}, `Not restored: ${tabNames(unknown)}. Their previous values are unknown.`)] : []),
    ...(added.length ? [el("p", {}, `Not restored: ${tabNames(added)}. These files did not exist when the server started.`)] : []),
    ...(copies ? [el("p", {}, `${copies === 1 ? "A copy of the saved file is" : "Copies of the saved files are"} kept in cfg-backups.`)] : []),
  ], [el("button", { type: "button", class: "primary", onclick: (ev) => { if (!(ev.detail > 1)) restore(dialog, files, found.settings.seen); } }, "Restore")],
  el("button", { type: "button", onclick: (ev) => { if (!(ev.detail > 1)) showChanges(dialog, found); } }, "Cancel"));
  dialog._cancel = () => showChanges(dialog, found);
}

async function restore(dialog, files, seen) {
  if (dialog._busy) return;
  const r = await busyIn(dialog, "Restoring…", () => api("/api/running/restore",
    { method: "POST", body: JSON.stringify({ seen, sections: files }), confirmed: (a) => Array.isArray(a.restored) }));
  const e = r.failed;
  if (!e) {
    if (r.live) takeWho(r.live);
    const text = `Running settings restored: ${tabNames(r.restored)}`;
    const s = r.live?.settings;
    const again = s && (s.count || s.broken.length) ? await busyIn(dialog, "", readChanges) : null;
    if (again && !again.failed) {
      reloadConfigTabs(files);
      showChanges(dialog, again, { done: text });
    } else {
      dialog._done = true;
      dialog.close();
      reloadConfigTabs(files, dialog._tab ? { focus: "save" } : undefined);
      toast(text, "ok");
    }
    return;
  }
  if (e.outdated) return changedMeanwhile(dialog, e);
  // Every answer below 500 means that no file changed, so the tabs keep their edits.
  if (e.status < 500) return result(dialog, "Not restored", `${sentence(e.message)} No changes were made.`, ...(e.disk ? [`${e.disk.advice}, then restore again.`] : []));
  reloadConfigTabs(files);
  const states = e.disk?.sections;
  if (states) {
    const says = { changed: "has the running settings", unchanged: "not changed" };
    return result(dialog, "Only partly restored", e.message,
      el("ul", { class: "problem-list" }, ...CONFIG_TABS.filter((t) => t.file in states).map((t) =>
        el("li", {}, `${t.label}: ${says[states[t.file]] || "not known. Check it in its tab."}`))),
      warning("Do not restart the server yet. It would start with a mix of old and new settings."),
      `${e.disk.advice}, then restore again. The old files are in cfg-backups.`);
  }
  result(dialog, "Restore not confirmed", e.unconfirmed ? notKnown("the running settings were restored")
    : `${sentence(e.message)} It is not known whether the running settings were restored.`,
  "Open the list again to check. If a change is still there, it was not restored.");
}
```

### 5.1 The clock

| Event | What happens |
| --- | --- |
| Every 5 seconds while the page is on screen | `whoTick()`. Dashboard, or any tab with the dialog open: `/api/live/drivers`. Else `/api/live/status` |
| An answer with `docker.ok` | It becomes `who.side`, dated back by its `age`. Status, line, dots and the texts beside Save are drawn from it, in one go |
| An answer without | The last good one stays until it is 15 seconds old, then the reason is shown. The same rule as for the drivers |
| Page hidden | No requests, nothing drawn |
| Back on screen, or the computer slept | An answer older than 15 seconds is dropped at once: "Checking…", "Checking Settings…" |
| Signed out | At once "Status Unknown" and "Can't Compare Settings". The page never goes to the sign-in by itself |
| Start, Stop, Restart, an apply with restart, whatever the reply | `askAgain()`: everything known is dropped, "Checking…", and a new question. An answer still on its way is ignored |
| Save | The answer to the save is taken over as the newest |
| Apply, import, restore | `reloadConfigTabs()` asks at once |

### 5.2 The status block

`#status-block` is a `div`, or a `button` while it leads to the dialog. Two rows, each with a dot and a text; the texts keep the IDs `#sidebar-docker-status` and, new, `#sidebar-settings-status`. As a button it is named "Server Running, 3 Changes Not Live". The texts are those of UX 6.1.

When it changes between the two, the element is replaced. If it had the focus and is no longer a button, the focus goes to Restart Server. If only its text changes, nothing is replaced and the focus stays.

**Traps**

- Today two rules each add 7 px after the dot. The rows cancel the margin of `.dot`; the gap alone makes the distance.
- The dot sits at the first line of the text (`margin-top`), not in the middle, so a wrapped text does not move it.
- On a phone `.sidebar-footer` is `display: contents`, so its two parts can go into different rows of the header.

### 5.3 Beside Save

`savedText()` holds the table of UX 6.2. Every text of the save bar goes through `note()` or `noteSaved()`, so Review and Restart never stands beside another text. `savedNotes` remembers the texts that stay; `dropUntrueNotes()` removes them:

| Text | Goes when |
| --- | --- |
| Saved. Goes live when the server restarts. / ⚠ Partly Saved. … | The tab is edited; the tab is live; the server is stopped |
| Saved. Loads when the server starts. | The tab is edited; the server runs |
| Saved. Takes effect the next time the server starts. | The tab is edited; the server runs and the tab is live |

While the state is not known, a text stays. The app's own answer comes with the save, so "2 seconds longer at most" (UX 6.2) is not needed.

### 5.4 Restart Server and Restart

Both ask `/api/running` first. Changes wait or a file is not valid JSON: the dialog. In every other case, and after 2 seconds without an answer: `POST /api/docker`, as today. Further clicks meanwhile do nothing. A stopped server is started at once, also with a broken file: Start does not warn either (UX 7).

### 5.5 The dialog

One `<dialog class="live-dialog">`, kept open by `guardDialog()` while work runs. `fillDialog()` draws every state and puts the focus on the last button.

| Function | State |
| --- | --- |
| `openChanges()` | Opens at once with "Checking the server…" if there is no answer yet |
| `showChanges()` | The list, or the reason why there is none (`cannotCompare()`), or "Server not running" |
| `askRestore()` | The question. Escape and Cancel go back to the list |
| `restartAndApply()`, `restore()` | The work, then the outcomes of UX 6.3 |
| `changedMeanwhile()` | After a 409: a new list with the first line of UX 6.3, or "Server not running" |

The sentence about the drivers is drawn again with every new answer, so it is never older than 15 seconds.

**Which tabs load again after a restore:** after success, and after every failure with status 500 or without a status, the sections that were to be restored. After a refusal below 500, none.

**Texts that the UX document does not have**, all for cases it leaves open:

| Where | Text |
| --- | --- |
| Dialog open, no answer yet | Checking the server… |
| Restore under way | Restoring… |
| Opened while the server has just stopped | Server not running / The server is not running. Your saved settings load when it starts. |
| The new list would be empty, because meanwhile everything is live | The dialog closes. Toast: "The settings changed while this list was open. Nothing was restarted or restored.", or "Saved Settings Are Live" if the dialog had only just been opened |
| Restore Running Settings, with a file that is new | Not restored: *tabs*. These files did not exist when the server started. |
| Restore, no answer from the app | *Reason.* It is not known whether the running settings were restored. |

**Two differences.** In the question before a restore, the note about a file that is not valid JSON is only its first sentence, because the rest tells the user to do what they are just doing. And "Edited outside the app." stands before "Previous values unknown, so this section can't be restored." only if it was edited outside. A file that was broken at the start can also have been repaired in the app.

**Traps**

- A browser may close a dialog on a second Escape although the first was handled. While work runs, `guardDialog()` opens it again. In the question, the dialog then closes and nothing is restored.
- `$$()` always searches the whole page. The dialog's buttons are found with `dialog.querySelectorAll()`.
- `sameSetting()` treats `1` and `true` as the same and would hide a difference of Race Rules. The server has already compared, so for that file every row it sends is shown.
- After a restart or restore from the save message, Save gets the focus and not the button beside it, because that one is about to go.
- `reloadConfigTabs()` without arguments still means all tabs.

## 6. What the tests must prove

### 6.1 Behaviours

In Python, with a fake Docker, a folder of files and a clock that the test moves. "Look" is one round of the background loop. "Settled" means that the app has seen `cfg/current/` written after the start, and that 5 seconds have passed since it saw that.

| # | Situation | Expected |
| --- | --- | --- |
| B1 | First look ever, server already running | `unknown`, `why: "start"`, all seven in `unclear`, `count` 0 |
| B2 | Files seen, then a start | `live`, both before and after it is settled |
| B3 | Settled, then a save / saved back to the old value | `waiting`, 1, `changed: ["settings"]` / `live`, with no other look in between |
| B4 | An edit outside, then a second one with a date years ago | `waiting`, 1 each time. The old value in the list is that of the start |
| B5 | A new `RunningSettings` on the same folder, same run | The same answer, with the same values |
| B6 | Edited while there was none | Listed with the values of the start |
| B7 | A start while there was none | Unchanged files are compared. A file with a new content, or the same content and a new date, and a file that is missing, are `unclear` |
| B8 | A save after the start and before it is settled | That section is `unclear`, also an hour later and after more saves. A save of another section, once settled, counts |
| B9 | `cfg/current/` is never written | Unchanged files stay `same`, changed ones are `unclear` |
| B10 | `cfg/current/` of the run before is written shortly before the new start and first seen after it | It does not count as the new one |
| B11 | `configuration.txt` and `settings.txt` are written a second time in one run | A file changed since the start is `unclear`, the others are `same`. If only `entrylist.txt` is written, nothing changes |
| B12 | The clock is set by an hour, back or forward, while the app runs | No effect on B2 to B4 |
| B13 | `StartedAt` more than 1 second in the future, missing, or no date | All `unclear` |
| B14 | Two questions to Docker, the older one answered last | The older one is ignored |
| B15 | Container created again | A new start |
| B16 | The record: cut off, not JSON, another `format`, a wrong type, a missing section, a copy that does not match its hash | The app starts; the settings are `unclear`; at most one log line, without contents |
| B17 | The record cannot be written | Everything works in memory. One log line, not one per look |
| B18 | Rights of the record | 0600, also after it was replaced |
| B19 | Many looks without a change | The record is not written again |
| B20 | `null` against missing; order of names; layout; UTF-8 against UTF-16 | `same` |
| B21 | `1` against `true` | `same` in Server and in rows, `changed` for a switch of Race Rules |
| B22 | Two sessions, five cars, three rows of Balance of Performance changed | Count 1 each. In Race Weekend each setting beside the sessions counts too |
| B23 | A password changed, set, removed or emptied; a key such as `myPasswordHint` holding a list or an object; a password in a row, in an added row and in a value that changed its type | No value, no length, no hint that it was or is empty, in `/api/running`, any error, the manager log and the container log |
| B24 | New, deleted, broken, broken at the start, a list instead of an object | As in the table in section 3, with `restore` and `values` to match |
| B25 | Restore of a file with values that a save refuses, in UTF-8, with its own layout | The very same bytes. One backup of the replaced file with its date. No request to Docker |
| B26 | Restore of a deleted file | It is back. No backup |
| B27 | Restore of three, the disk refuses the third | All three as before (422), or the states of each (500) |
| B28 | Restore of a section that is new, unclear, or was broken at the start | 422, nothing written, also together with one that could be restored |
| B29 | `seen` after an edit, a save, a new start, a restart of the app; made up; not ASCII | 409 `changed`, nothing written, nothing sent to Docker |
| B30 | Restart or restore with an exited container | 409 `stopped`. Docker gets no restart |
| B31 | Restart while Docker cannot be reached or refuses | 200, `ok: false`, the reason |
| B32 | Both with another `Origin`, and with the page's own | 403 and nothing done; accepted |
| B33 | The answer to a save | Has `live` with the state after this save |
| B34 | 20 pages ask `/api/live/status` for 10 seconds | Docker is asked 3 times at most |
| B35 | An exception in a look | One log line with its type only; the next look comes |

On the page:

| # | Situation | Expected |
| --- | --- | --- |
| P1 | Every row of both tables of UX 6.1, and every text under Game container and Clients Online | Exactly these texts, lights, and `button` or not. No old lower-case text |
| P2 | Every row of UX 6.2, in Form and Advanced JSON | Text and button. The dialogs before and after a save are those of today |
| P3 | Each lasting text, then an edit, a restart, a stop, a start, a restore, a change back | As in 5.3 |
| P4 | A save, with an older status answer still on its way | The older answer changes nothing |
| P5 | Restart Server and Restart: changes wait; only a broken file; nothing; cannot compare; stopped; no answer for 2 seconds; signed out | Dialog for the first two, without a restart request. One restart request at once for the others. Signed out: the sign-in page, as today |
| P6 | Two quick clicks on Restart Server while changes wait | One dialog, no restart |
| P7 | The list with every kind of section and note, 51 rows, unsaved edits, 0, 1, 2 and an unknown number of drivers | UX 6.3 |
| P8 | A driver joins while the dialog is open | The sentence follows |
| P9 | Every row of the two result tables of UX 6.3 | Title, box, text, toast, focus, and which tabs load again |
| P10 | Escape in the list, in the question, and while work runs | Closes; goes back to the list; nothing |
| P11 | Restore Section with edits in that tab and in another | The question names the first. Afterwards the second still has its edits |
| P12 | Page hidden for 20 seconds, then shown | "Checking Settings…" before the answer, never the old line |
| P13 | A session that ends while a config tab is open | "Status Unknown", "Can't Compare Settings", the edits stay, no sign-in page |
| P14 | A change by someone else, on every tab | Line and dot within 15 seconds |
| P15 | An answer without `settings`, and one without `live` | "Can't Compare Settings"; the text for "not known". No error |

In a real browser: UX-26 to UX-29 with every state of the block, measured; the dialog at 1280, 760, 375 and 320 px; focus and Tab order of UX 6.4; the block changing while it has the focus.

### 6.2 Limits

| Limit | Inside | Outside |
| --- | --- | --- |
| Read, after the app saw that `cfg/current/` was written | A change after 4 s: unclear | After 6 s: a change |
| The same, after the writing itself. The app can see it up to 5 s late, and an edit outside the app up to 1 s after it was made | A change after 4 s: unclear | After 11 s: a change. Between the two it can be either; if unclear, until the next start |
| `StartedAt` ahead of the app's clock | 1 s: a normal start | 2 s: all unclear |
| Age of what the page shows | 14 s: shown | 16 s: not shown |
| Wait before Restart Server restarts | 1.9 s: the answer decides | 2.1 s: it restarts |
| Nesting | 32 levels: compared | 33, 900 and 100,000 levels: unclear, and every route still answers 200 |
| Rows per section | 50 | 51: "…and 1 more" |

### 6.3 Failure cases

After each: the config tabs, the presets and the Dashboard still load, and a save works. To cover: the data folder is read-only; one `cfg` file is not readable; `cfg` is missing; Docker hangs, refuses, has no container; the record is deleted while the app runs; a restart that takes 20 seconds, and one that takes longer than 45.

### 6.4 Requirements

| Requirement | Delivered in | Proven by |
| --- | --- | --- |
| UX-1, UX-3 | 3, 4.2 | B1 to B16 |
| UX-2 | 4.4, 5.1 | B1, B2, P1, P12 |
| UX-4 | 4.1 | B3, B20 to B22 |
| UX-5 | 5.1 | P1, P4, P14 |
| UX-6 | 5.1 | B33, P3, P4, P12, P14 |
| UX-7 | 5.3 | P2, P3 |
| UX-8 | 5.3 | P2 |
| UX-9 | 5.4, 5.5 | P5 |
| UX-10 | 5.4 | P5, and the 2 seconds of 6.2 |
| UX-11 | 4.1, 5.5 | B24, P7 |
| UX-12 | 3, 4.1 | B23, B16 |
| UX-13 | 5.5 | P7, P8 |
| UX-14 | 4.2, 4.4 | B29, P9 |
| UX-15 | 4.3 | B30, P9 |
| UX-16 | 4.2 | B25, B26 |
| UX-17 | 4.3 | B27, P9 |
| UX-18 | 5.5 | P9, P11 |
| UX-19 | 4.2 | B24, B28, P7 |
| UX-20 | 5.5 | P9 |
| UX-21 | 5.4 | P5, P7 |
| UX-22 | 5.2, 5.5 | P9, P10, browser |
| UX-23 | 4.2, 5.1 | B19, B34, P13 |
| UX-24 | the table below | the older plans in 6.5 |
| UX-25 | 5.2 | P1 |
| UX-26 to UX-29 | 5.2 | browser |

| Must not change | At risk | Why it holds |
| --- | --- | --- |
| R1, R7, R8 | Yes | `savedAs()` and `saveFailed()` keep their order and toasts. Only the text after success is chosen elsewhere |
| R2 | Yes | `buttonNote()` is unchanged. An edit still removes only "Saved ✓" and, new, the lasting texts |
| R3, R4 | No | The lock and the views are untouched. No request was added before the tab is unlocked |
| R5, R6 | No | Untouched. After Save Unconflicted Changes the new tab gets the text through `after.saved` |
| R9, R10 | Little | `openApplyQuestion()` and `usePreset()` change only in what they ask for afterwards |
| R11, R13 | Yes | 5.4 |
| R12 | Little | `runDocker()` is the old click handler with its texts |
| R14 | Changed on purpose | Same rules for running, paused and restarting; new texts and lights |
| R15 | Yes | The drivers and the status still come from one answer on the Dashboard, with the same 15 seconds |
| R16 | Yes | Every request of the clock, and `/api/running`, has `stay` |
| R17, R18 | Yes | `reloadConfigTabs(files)` forgets only these files. `unsavedTabs()` is unchanged |
| R19, R20 | Yes | `_put()` calls the same `write_files()` and `_backup()` |
| R21 | No | A restore writes the old bytes; nothing else writes |
| R22 | Yes | The server removes passwords; `changesIn()` marks the rows |
| R23 | Little | `changesIn()` and `diffRow()` are unchanged. The dialog only uses the first |
| R24 | Yes | Only `el()` and `textContent` |
| R25 | Yes | `fillDialog()` for all states |
| R26 | Yes | The new GET requests log nothing |
| R27 | Changed on purpose | Restart Server stays in the first row |

### 6.5 Impacted areas and older checks

Python: `test_config_save.py`, `test_safe_config_writes.py`, `test_online.py`, `test_live.py`, `test_preset_transfer.py`, `test_auth.py`. A new file needs its name in `.github/workflows/docker.yml`.

Plans: `stale-save`, `safe-config-writes`, `connected-drivers`, `apply-dialog`, `untrue-replies`, `tab-switch-typing`, `preset-origin`, all groups. Of the others, the groups that save a config tab: `config-validation`, `entry-list-settings`, `failed-load`, `missing-settings`, `nested-removals`, `track-car-lists`, `value-ranges`.

**The test tools need this first:**

- `docs/qa_page.js`: elements need `replaceWith()` and `isConnected`.
- The fake Docker (`docs/qa_server.py`, `docs/qa_container.py`): after a start or restart it must write the five files of `cfg/current/`, about 2 seconds later. Its `StartedAt` must be the real time; today its clock runs up to 2 seconds ahead, which the app takes for a start in the future. It also needs a way to restart the container outside the app, and to write `cfg/current/` again without a new start.
- In the test copy the container starts before the app. So at first every section is unclear, and **every save that works says "Saved. Goes live when the server restarts."** A check that needs "Saved ✓" must restart the server first and wait until it is settled.

**Older checks this contradicts:**

| Check | Should expect |
| --- | --- |
| "Saved ✓" after a save, in the plans above, in `docs/qa_steps/*.py`, in `docs/qa_fixtures/failed_load.js` and `nested_removals.js`, and in the example of `docs/qa_browser.py` | "Saved. Goes live when the server restarts." Everything else in these checks stays |
| "⚠ Partly Saved" in `stale-save` G2 and L | "⚠ Partly Saved. What was saved goes live when the server restarts." |
| `stale-save` L2, L3, L5 (the text fades) | Unchanged in what they test. They need a server that has just been restarted, and saves that change nothing. W steps with `fades()` too |
| `stale-save` L8 (an edit leaves the other texts) | The new partly saved text goes with an edit. "⚠ Not Saved" and the others stay |
| `connected-drivers` A1 to A13, B, C, D, E9, and the constants of its fixture | The texts of UX 6.1. Under Clients Online "Live", "Checking", "Unknown", "Server Not Running", "Setup Needed, See Connected Drivers"; "game: Running"; "Server Running"; "Status Unavailable" without ⚠ |
| The fake answers of that fixture, only for `/api/live/drivers` | Also for `/api/live/status` and `/api/running`; answers with `settings` where the line is checked |
| `untrue-replies` C7 and D5 "the status is asked for again" | `/api/live/status` or `/api/live/drivers` |
| Checks that count requests after Restart Server or Restart (`untrue-replies` B, D, F, W; `connected-drivers`) | `GET /api/running` comes first. With changes waiting, the dialog opens and must be answered |

`serverStopped()` still asks `/api/docker/status`, so `statusIs()` in `docs/qa_fixtures/apply_dialog.js` stays right.

### 6.6 What stays unproven

- What the real server does with a missing or invalid file, and whether it writes files of `cfg/` at its start. If it does, these sections are "cannot tell" after every start, not wrong.
- Whether it writes `configuration.txt` or `settings.txt` of `cfg/current/` again while it runs. Then a waiting change would turn into "cannot tell".
- **One wrong answer is possible:** a file is replaced and then put back with its old content and its old date, both while ACC Manager is off or within one look, and the server starts in between. Then the app says "live", and it is not. Nothing on the disk would show it.
- **A clock that is set just around a start** can, very rarely, make the app list a change as not live although the server had not read its files yet and may be using it. One of 2,500 random sequences in the prototype did this. The next start corrects it.
- The rule about the clock assumes that Docker runs on the same computer. With a Docker on another one, behind a proxy, clocks that differ make starts unclear, or an edit in the last seconds before a start can be judged wrongly by that difference.

## 7. Existing issues nearby

Already in the code. Not part of this change.

- `POST /api/docker` has no origin check. #91 added it for presets, and this design for its own requests. A page of another site could still ask for a restart, as far as the browser sends the session cookie.
- [#68](https://github.com/Crooked-One/matts-acc-manager/issues/68): after a restart the cards of the Dashboard can show the previous run beside a correct line.
- [#59](https://github.com/Crooked-One/matts-acc-manager/issues/59), [#106](https://github.com/Crooked-One/matts-acc-manager/issues/106): a save that loads the tab again shows no text beside Save.
- [#119](https://github.com/Crooked-One/matts-acc-manager/issues/119): the Apply dialog treats a paused container as running.

## 8. Definition of done

- The behaviours of 6.1 in place, automated tests and test plan passing, README updated.
- The older plans of 6.5 pass with the corrections named there and no others.
- No new dependency. The version number is unchanged.
