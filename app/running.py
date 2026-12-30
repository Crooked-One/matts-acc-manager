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
