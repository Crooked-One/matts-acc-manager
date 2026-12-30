"""Automated tests for saved settings that are not live: what the app knows about the settings that the
game server started with, the list of changes, restart and restore (issues #36 and #52).

Run:  .venv/bin/python test_running.py

A temporary data folder, an imitation of Docker, and a clock that only the tests move, so an hour takes no
time. Between two points in time the app does what it does in the background: it runs its own loop,
RunningSettings.watch(). Expected results come from docs/settings-not-live-ux.md and section 6 of
docs/settings-not-live-design.md, whose numbers (B1, UX-3) are in the comments.
"""
from __future__ import annotations

import asyncio
import contextlib
import copy
import errno
import json
import logging
import os
import shutil
import stat
import time
import unittest
from datetime import UTC, datetime
from unittest import mock

from test_helpers import DATA, AppTest, as_file, main  # before anything from app

import httpx
from fastapi.testclient import TestClient

from app import running
from app.auth import COOKIE_NAME
from app.config_store import CONFIG_FILES
from app.online import WhoIsOnline
from test_safe_config_writes import Disk

ALL = list(CONFIG_FILES)
RECORD = DATA / "running-settings.json"
CURRENT = ("configuration", "settings", "event", "eventRules", "entrylist")  # what the game writes to cfg/current/
HOUR = 3600
SLEEP = asyncio.sleep  # the real one
OTHER_PAGE = {"Origin": "http://elsewhere.example"}
SESSIONS = [{"hourOfDay": 10, "sessionType": "Q", "sessionDurationMinutes": 10},
            {"hourOfDay": 14, "sessionType": "R", "sessionDurationMinutes": 30}]
ENTRIES = [{"drivers": [{"lastName": f"Driver {n}", "playerID": f"S{n}"}], "raceNumber": n} for n in range(1, 7)]
FILES = {
    "configuration": {"udpPort": 9500, "tcpPort": 9501, "maxConnections": 40},
    "settings": {"serverName": "LIVE-name", "adminPassword": "SECRET-admin", "password": "", "maxCarSlots": 24},
    "event": {"track": "monza", "ambientTemp": 24, "rain": 0.1, "sessions": SESSIONS},
    "eventRules": {"mandatoryPitstopCount": 1, "isRefuellingAllowedInRace": True},
    "assistRules": {"stabilityControlLevelMax": 50},
    "entrylist": {"forceEntryList": 0, "entries": ENTRIES},
    "bop": {"entries": [{"track": "monza", "carModel": n, "ballastKg": n, "restrictor": 0} for n in range(4)]},
}


class Clock:
    """What running.py takes for the module `time`. It starts at a whole second: Docker's time is cut to
    microseconds, and a start could else come out a little earlier or later than the test says."""

    def __init__(self):
        self.wall, self.counted = float(int(time.time())), 1000.0

    def time(self):
        return self.wall

    def monotonic(self):
        return self.counted

    def advance(self, seconds):
        self.wall += seconds
        self.counted += seconds


class Server:
    """Imitates DockerCtl and the game container."""

    def __init__(self, clock):
        self.clock, self.id = clock, "one"
        self.status, self.started = "running", None
        self.unreachable = ""   # why Docker cannot be asked
        self.refuses = ""       # why it does not carry out an action
        self.takes = 1          # seconds until a restart is done
        self.asked, self.actions = 0, []
        self.hold = None        # an answer waits for this event after it was made
        self.start()

    def start(self):
        self.status, self.started = "running", self.clock.time()

    async def inspect(self, timeout=0):
        self.asked += 1
        status, hold = {"ok": True, "container": "game", "status": self.status, "running": self.status == "running"}, self.hold
        started = self.started
        if isinstance(started, float):
            started = datetime.fromtimestamp(started, UTC).strftime("%Y-%m-%dT%H:%M:%S.%f123Z")  # in Docker's form
        state = {"Status": self.status, **({} if started is None else {"StartedAt": started})}
        # Without a TTY nothing of the output is read, so these tests say nothing about drivers.
        details = {"Id": self.id, "State": state, "Config": {"Tty": False}}
        if self.unreachable:
            status, details = {"ok": False, "error": self.unreachable}, {}
        await (hold.wait() if hold else SLEEP(0.01))
        return status, details

    async def action(self, action):
        self.actions.append(action)
        self.clock.advance(self.takes)
        if self.refuses or self.unreachable:
            return {"ok": False, "error": self.refuses or self.unreachable}
        if action == "stop":
            self.status = "exited"
        else:
            self.start()
        return {"ok": True, "action": action}


class Enough(BaseException):
    """Ends watch(), which goes on after every Exception."""


class RunningCase(AppTest):
    same_clock = True  # whether the files are dated by the clock of this computer

    def setUp(self):
        super().setUp()
        RECORD.unlink(missing_ok=True)
        self.addCleanup(RECORD.unlink, missing_ok=True)
        self.addCleanup(setattr, main.store, "look", main.store.look)
        self.clock = Clock()
        self.server = Server(self.clock)
        # The files get dates of the real clock, which is not that of the tests. So whether both agree is said here.
        for patch in (mock.patch.object(running, "time", self.clock),
                      mock.patch.object(running.RunningSettings, "_same_clock", staticmethod(lambda _: self.same_clock)),
                      mock.patch.object(main, "running", None), mock.patch.object(main, "online", None),
                      *(mock.patch.object(main.docker, name, getattr(self.server, name)) for name in ("inspect", "action"))):
            patch.start()
            self.addCleanup(patch.stop)
        self.start_app()

    def start_app(self):
        """ACC Manager starts. What it knew is gone, except for its record."""
        main.running = running.RunningSettings(main.store, main.docker, DATA)
        main.online = WhoIsOnline(main.docker, main.running.inspect)

    # ---------- time ----------
    def run_app(self, seconds=0, *events):
        """The app's own loop for so long. It looks at once and then in its own rhythm. `events` are
        (after how many seconds, what happens)."""
        begin, todo = self.clock.counted, sorted(events, key=lambda e: e[0])

        async def sleep(wait, *_):
            until = min(self.clock.counted + wait, begin + seconds)
            while todo and begin + todo[0][0] <= until:
                at, happens = todo.pop(0)
                self.clock.advance(max(0, begin + at - self.clock.counted))
                happens()
            self.clock.advance(max(0, until - self.clock.counted))
            if self.clock.counted >= begin + seconds:
                raise Enough

        with mock.patch("asyncio.sleep", sleep), contextlib.suppress(Enough):
            asyncio.run(main.running.watch())
        self.assertFalse(todo, "not everything has happened")

    # ---------- files ----------
    def write(self, name, value, dated=None):
        """Change a file outside the app. None deletes it, bytes and text are written as they are."""
        path = DATA / "cfg" / CONFIG_FILES[name]
        path.parent.mkdir(exist_ok=True)
        if value is None:
            path.unlink(missing_ok=True)
            return
        path.write_bytes(value if isinstance(value, bytes) else as_file(value if isinstance(value, str) else json.dumps(value)))
        os.utime(path, (dated or self.clock.time(),) * 2)

    def edit(self, name, **values):
        self.write(name, {**FILES[name], **values})

    def game_writes(self, names=CURRENT):
        """What the game does once it has read its files."""
        folder = DATA / "cfg/current"
        folder.mkdir(exist_ok=True, parents=True)
        for name in names:
            path = folder / f"{name}.txt"
            path.write_bytes(as_file("{}"))
            os.utime(path, (self.clock.time(),) * 2)

    def raw(self, name):
        path = DATA / "cfg" / CONFIG_FILES[name]
        return path.read_bytes() if path.is_file() else None

    def files(self):
        return {p.relative_to(DATA): p.read_bytes() for d in ("cfg", "cfg-backups") for p in (DATA / d).rglob("*") if p.is_file()}

    # ---------- the usual beginnings ----------
    def seen(self, **files):
        """All seven files are there, and the app has seen them. The server runs since before that."""
        for name, value in {**copy.deepcopy(FILES), **files}.items():
            self.write(name, value)
        self.clock.advance(5)
        self.run_app(6)

    def server_starts(self):
        """And writes cfg/current/ after two seconds. Ten seconds later the app knows what it has read. The start is
        a second after what the test did before: rounded to microseconds, it could else be earlier than a save."""
        self.clock.advance(1)
        self.server.start()
        self.run_app(12, (2, self.game_writes))

    def settled(self, **files):
        """The app saw the files and the start, and it knows what the server has read."""
        self.seen(**files)
        self.server_starts()
        self.clock.advance(1)

    # ---------- requests ----------
    def ask(self, path="/api/running"):
        r = self.client.get(path)
        self.assertEqual(r.status_code, 200, f"{path}: {r.text}")
        self.assertNotIn("SECRET-", r.text)
        return r.json()

    def settings(self):
        """What every tab shows."""
        return self.ask("/api/live/status")["settings"]

    def listed(self):
        """The list of changes, by section."""
        return {s["section"]: s for s in self.ask()["settings"]["list"]}

    def assert_state(self, state, count=0, changed=(), unclear=(), broken=(), why=None):
        expected = {"state": state, "why": why, "count": count, "changed": list(changed), "unclear": list(unclear), "broken": list(broken)}
        self.assertEqual(self.settings(), expected)
        found = self.ask()["settings"]
        self.assertEqual({k: found[k] for k in expected}, expected, "the list says something else than the status")

    def save(self, name, status=200, client=None, **values):
        """Change these settings in a tab and save it. Returns the answer."""
        client = client or self.client
        loaded = client.get(f"/api/config/{name}")
        self.assertEqual(loaded.status_code, 200, loaded.text)
        r = client.put(f"/api/config/{name}/save", json={
            "version": loaded.headers["X-Config-Version"], "base": loaded.json(),
            "data": {**loaded.json(), **values}, "changed": list(values)})
        self.assertEqual(r.status_code, status, r.text)
        return r.json()

    def post(self, what, seen=None, headers=None, **body):
        body = {"seen": self.ask()["settings"]["seen"] if seen is None else seen, **body}
        return self.client.post(f"/api/running/{what}", json=body, headers=headers)

    def restore(self, *sections, **more):
        return self.post("restore", sections=list(sections), **more)

    def assert_refused(self, r, outdated):
        self.assertEqual((r.status_code, r.json()["detail"]["outdated"]), (409, outdated), r.text)

    def manager_log(self):
        """The lines of the manager log, without the time and the user."""
        return [line.split(" | ", 2)[2] for line in self.log_lines()]

    @contextlib.contextmanager
    def container_log(self):
        lines = []
        handler = logging.Handler()
        handler.emit = lambda record: lines.append(record.getMessage() + (str(record.exc_info[1]) if record.exc_info else ""))
        logger = logging.getLogger("uvicorn.error")
        logger.addHandler(handler)
        try:
            yield lines
        finally:
            logger.removeHandler(handler)

    def assert_works(self):
        """Tabs, presets and Dashboard load, and a save works."""
        self.write("bop", FILES["bop"])
        for path in ("/api/live", "/api/live/drivers", "/api/live/status", "/api/running", "/api/presets", "/api/config/bop"):
            self.ask(path)
        self.save("bop", entries=[])


class WhatIsLive(RunningCase):
    """The central promise: "live" and "waiting" only when the app knows it, and "cannot tell" otherwise."""

    # ---------- the normal course ----------
    def test_a_start_a_save_and_the_next_start(self):  # B2, B3, UX-1, UX-4, UX-6
        self.seen()
        self.server.start()
        self.run_app(1)
        self.assert_state("live")  # already before the server has read them: nothing has changed
        self.run_app(12, (1, self.game_writes))
        self.assert_state("live")
        self.clock.advance(1)

        self.save("settings", maxCarSlots=30)
        self.assert_state("waiting", 1, ["settings"])
        found = self.listed()["settings"]
        self.assertEqual((found["kind"], found["rows"]), ("changed", [{"key": "maxCarSlots", "before": 24, "now": 30}]))
        self.run_app(HOUR)
        self.assert_state("waiting", 1, ["settings"])

        self.server_starts()
        self.assert_state("live")
        self.assertEqual(self.listed(), {})

    def test_a_value_changed_back_is_no_change(self):  # B3
        self.settled()
        self.save("settings", maxCarSlots=30)
        self.save("settings", maxCarSlots=24)
        self.assert_state("live")

    def test_the_answer_to_a_save_already_knows(self):  # B33, UX-6
        self.settled()
        for value, state, changed in ((30, "waiting", ["settings"]), (31, "waiting", ["settings"]), (24, "live", [])):
            answer = self.save("settings", maxCarSlots=value)["live"]
            self.assertEqual((answer["docker"]["status"], answer["settings"]["state"], answer["settings"]["changed"]),
                             ("running", state, changed))
            self.assertLess(answer["age"], 15)

    def test_edits_outside_the_app(self):  # B4
        self.settled()
        for slots, dated in ((30, None), (40, self.clock.time() - 5 * 365 * 24 * HOUR)):
            self.write("settings", {**FILES["settings"], "maxCarSlots": slots}, dated)
            self.run_app(5)
            self.assert_state("waiting", 1, ["settings"])
            self.assertEqual(self.listed()["settings"]["rows"], [{"key": "maxCarSlots", "before": 24, "now": slots}])

    def test_an_edit_that_keeps_date_and_size(self):  # B4, section 2: "Reading instead of looking at the date"
        self.settled()
        date = (DATA / "cfg/settings.json").stat().st_mtime
        self.write("settings", {**FILES["settings"], "maxCarSlots": 25}, date)
        self.run_app(5)
        self.assert_state("waiting", 1, ["settings"])

    # ---------- what cannot be known ----------
    def test_the_first_look_ever(self):  # B1, UX-2, UX-3
        for name, value in FILES.items():
            self.write(name, value)
        self.clock.advance(60)
        for seconds in (0, HOUR):
            self.run_app(seconds)
            self.assert_state("unknown", unclear=ALL, why="start")
        self.save("settings", maxCarSlots=30)
        self.assert_state("unknown", unclear=ALL, why="start")
        self.assertEqual({(s["kind"], s["count"], s["restore"], len(s["rows"])) for s in self.listed().values()}, {("unclear", 0, False, 0)})
        self.server_starts()
        self.assert_state("live")

    def test_a_save_before_the_server_has_read_its_files(self):  # B8, UX-3
        self.seen()
        self.server.start()
        self.run_app(1)
        self.save("settings", maxCarSlots=30)
        self.assert_state("unknown", unclear=["settings"], why="start")
        self.run_app(12, (1, self.game_writes))
        self.assert_state("unknown", unclear=["settings"], why="start")
        self.run_app(HOUR)
        self.save("settings", maxCarSlots=24)  # as before the start, but perhaps the server has read 30
        self.assert_state("unknown", unclear=["settings"], why="start")
        self.save("event", track="spa")
        self.assert_state("waiting", 1, ["event"], ["settings"])
        self.assertEqual({n: (s["kind"], s["restore"]) for n, s in self.listed().items()},
                         {"event": ("changed", True), "settings": ("unclear", False)})

    def test_an_edit_outside_before_the_server_has_read_its_files(self):  # B8
        self.seen()
        self.server.start()
        self.run_app(12, (1, lambda: self.edit("event", track="spa")), (3, self.game_writes))
        self.assert_state("unknown", unclear=["event"], why="start")

    def test_how_long_after_the_start_a_change_is_unclear(self):  # 6.2: 5 seconds after cfg/current/ was written
        for after, state in ((4, ("unknown", [], ["settings"])), (6, ("waiting", ["settings"], []))):
            with self.subTest(seconds=after):
                self.seen()
                self.server.start()
                self.run_app(2 + after, (2, self.game_writes))
                self.save("settings", maxCarSlots=30)
                self.run_app(HOUR)
                found = self.settings()
                self.assertEqual((found["state"], found["changed"], found["unclear"]), state)

    def test_the_server_never_writes_current(self):  # B9
        self.seen()
        self.server.start()
        self.run_app(HOUR)
        self.assert_state("live")
        self.save("settings", maxCarSlots=30)
        self.run_app(HOUR)
        self.assert_state("unknown", unclear=["settings"], why="start")

    def test_current_from_the_run_before(self):  # B10
        self.settled()
        self.clock.advance(2)
        self.game_writes()  # shortly before the new start, and the app sees it only afterwards
        self.clock.advance(1)
        self.server.start()
        self.clock.advance(1)
        self.run_app(20)
        self.save("settings", maxCarSlots=30)
        self.assert_state("unknown", unclear=["settings"], why="start")
        self.run_app(12, (1, self.game_writes))
        self.save("event", track="spa")
        self.assert_state("waiting", 1, ["event"], ["settings"])

    def test_the_game_starts_again_inside_its_container(self):  # B11
        self.settled()
        self.save("settings", maxCarSlots=30)
        self.run_app(10, (3, lambda: self.game_writes(["entrylist"])))  # a driver joined
        self.assert_state("waiting", 1, ["settings"])
        self.run_app(12, (3, self.game_writes))
        self.assert_state("unknown", unclear=["settings"], why="start")
        self.save("event", track="spa")
        self.assert_state("waiting", 1, ["event"], ["settings"])
        self.server_starts()
        self.assert_state("live")

    # ---------- clocks ----------
    def test_the_clock_is_set_while_the_app_runs(self):  # B12
        for hours in (-1, 1):
            for when in ("before the start", "after the start"):
                with self.subTest(hours=hours, when=when):
                    self.seen()
                    if when == "before the start":
                        self.clock.wall += hours * HOUR
                        self.run_app(6)
                    self.server_starts()
                    self.assert_state("live")
                    if when == "after the start":
                        self.clock.wall += hours * HOUR
                        self.run_app(6)
                    self.assert_state("live")
                    self.save("settings", maxCarSlots=30)
                    self.assert_state("waiting", 1, ["settings"])
                    self.edit("settings", maxCarSlots=40)
                    self.run_app(6)
                    self.assert_state("waiting", 1, ["settings"])
                    self.assertEqual(self.listed()["settings"]["rows"][0]["before"], 24)
                    self.save("settings", maxCarSlots=24)
                    self.assert_state("live")
                    self.server_starts()
                    self.assert_state("live")

    def test_a_start_that_cannot_be_placed_in_time(self):  # B13, 6.2
        for what, started, state in (("1 s ahead", 1.0, "live"), ("2 s ahead", 2.0, "unknown"), ("an hour ahead", float(HOUR), "unknown"),
                                     ("missing", None, "unknown"), ("no date", "yesterday", "unknown"),
                                     ("never", "0001-01-01T00:00:00Z", "unknown"), ("not a text", 7, "unknown")):
            with self.subTest(what):
                self.seen()
                self.server.started = self.clock.time() + started if isinstance(started, float) else started
                self.run_app()
                found = self.settings()
                self.assertEqual((found["state"], found["unclear"], found["count"]), (state, [] if state == "live" else ALL, 0))

    # ---------- Docker ----------
    def test_an_older_answer_of_docker_that_arrives_late(self):  # B14
        self.settled()

        async def overtaken():
            hold = self.server.hold = asyncio.Event()
            older = asyncio.create_task(main.running.inspect())
            await SLEEP(0.05)  # it has the start before
            self.clock.advance(1)
            self.server.hold = None
            self.server.start()
            await main.running.inspect()
            hold.set()
            await older

        self.save("settings", maxCarSlots=30)
        self.clock.advance(1)
        asyncio.run(overtaken())
        self.assert_state("live")  # the older one says that the run before still goes on

    def test_the_container_is_created_again(self):  # B15
        self.settled()
        self.save("settings", maxCarSlots=30)
        self.clock.advance(1)
        self.server.id = "two"
        self.server_starts()
        self.assert_state("live")
        self.save("settings", maxCarSlots=24)
        self.assert_state("waiting", 1, ["settings"])

    def test_a_container_that_is_not_running(self):  # UX 6.1; the trap about StartedAt in design 4.4
        self.settled()
        self.save("settings", maxCarSlots=30)
        for word, state, why in (("exited", "stopped", None), ("created", "stopped", None), ("dead", "stopped", None),
                                 ("paused", "unknown", "paused"), ("restarting", "unknown", "restarting")):
            with self.subTest(word):
                self.server.status = word
                self.run_app()
                self.assert_state(state, why=why)
        self.server.status = "running"  # a pause ends without a new start
        self.run_app()
        self.assert_state("waiting", 1, ["settings"])

    def test_docker_cannot_be_asked(self):  # UX-2, 6.3
        self.settled()
        self.save("settings", maxCarSlots=30)
        self.server.unreachable = "no response from Docker within 8 seconds"
        self.run_app(30)
        self.assert_state("unknown", why="docker")
        self.assert_works()
        self.server.unreachable = ""
        self.write("bop", FILES["bop"])
        self.run_app()
        self.assert_state("waiting", 1, ["settings"])

    # ---------- the app is started again, or was off ----------
    def test_the_app_starts_again_during_a_run(self):  # B5
        self.settled()
        self.save("settings", maxCarSlots=30)
        before = self.listed()
        self.start_app()
        self.run_app()
        self.assert_state("waiting", 1, ["settings"])
        self.assertEqual(self.listed(), before)

    def test_edited_while_the_app_was_off(self):  # B6
        self.settled()
        self.clock.advance(HOUR)
        self.edit("event", track="spa")
        self.clock.advance(HOUR)
        self.start_app()
        self.run_app()
        self.assert_state("waiting", 1, ["event"])
        self.assertEqual(self.listed()["event"]["rows"], [{"key": "track", "before": "monza", "now": "spa"}])

    def test_the_server_started_while_the_app_was_off(self):  # B7
        self.settled(eventRules=None)  # never there
        self.clock.advance(HOUR)
        self.edit("event", track="spa")                      # another content
        self.write("bop", FILES["bop"])                      # the same content, but a new date
        self.write("assistRules", None)                      # gone
        self.clock.advance(1)
        self.server.start()
        self.clock.advance(3)
        self.game_writes()
        self.clock.advance(HOUR)
        self.start_app()
        self.run_app(20)
        self.assert_state("unknown", unclear=["event", "eventRules", "assistRules", "bop"], why="start")
        self.save("settings", maxCarSlots=30)
        if self.same_clock:
            self.assertEqual((self.settings()["changed"], self.listed()["settings"]["rows"][0]["before"]), (["settings"], 24))
        else:  # nothing says that cfg/current/ is from this start, so perhaps the server has not read its files yet
            self.assertIn("settings", self.settings()["unclear"])


class OnANetworkShare(WhatIsLive):
    """The same, if the files are dated by another clock. Nothing may depend on their dates."""
    same_clock = False


class TheRecord(RunningCase):
    """<data>/running-settings.json: what lets the app carry on after it was started again."""

    def test_rights_also_after_it_was_replaced(self):  # B18
        old = os.umask(0)
        self.addCleanup(os.umask, old)
        self.settled()
        first = RECORD.stat()
        self.save("settings", maxCarSlots=30)
        second = RECORD.stat()
        self.assertEqual([stat.S_IMODE(s.st_mode) for s in (first, second)], [0o600, 0o600])
        self.assertNotEqual((first.st_ino, first.st_mtime_ns), (second.st_ino, second.st_mtime_ns))
        self.assertEqual([p.name for p in DATA.glob("running-settings*")], [RECORD.name])

    def test_looking_writes_nothing(self):  # B19, UX-23
        self.settled()
        self.save("settings", maxCarSlots=30)
        record, files, log = RECORD.stat(), self.files(), self.log_lines()
        self.run_app(HOUR)
        for path in ("/api/live/status", "/api/live/drivers", "/api/running"):
            self.ask(path)
        self.assertEqual((RECORD.stat().st_ino, RECORD.stat().st_mtime_ns), (record.st_ino, record.st_mtime_ns))
        self.assertEqual((self.files(), self.log_lines()), (files, log))

    def test_a_damaged_record(self):  # B16
        def changed(change):
            def damage(text):
                d = json.loads(text)
                change(d)
                return json.dumps(d)
            return damage

        damages = {
            "cut off": lambda text: text[:len(text) // 2], "empty": lambda _: "", "not JSON": lambda _: "SECRET-text {",
            "null": lambda _: "null", "a list": lambda _: "[]", "nothing in it": lambda _: "{}", "nested": lambda _: "[" * 100_000,
            "another format": changed(lambda d: d.update(format=2)),
            "a wrong type": changed(lambda d: d.update(seen=["SECRET-text"])),
            "no files": changed(lambda d: d.update(seen=None)),
            "a section missing": changed(lambda d: d["seen"].pop("bop")),
            "a section missing at the start": changed(lambda d: d["start"].pop("bop")),
            "a copy that is no base64": changed(lambda d: d["start"]["bop"].__setitem__(1, "SECRET-text")),
        }
        for what, damage in damages.items():
            with self.subTest(what):
                self.settled()
                self.save("settings", maxCarSlots=30)
                RECORD.write_text(damage(RECORD.read_text()))
                with self.container_log() as log:
                    self.start_app()
                    self.run_app(30)
                    self.assert_state("unknown", unclear=ALL, why="start")
                self.assertLessEqual(len(log), 1, log)
                self.assertNotIn("SECRET-", "".join(log))
                self.server_starts()
                self.assert_state("live")

    def test_a_copy_that_does_not_match_its_hash(self):  # B16
        self.settled()
        self.save("settings", maxCarSlots=30)
        d = json.loads(RECORD.read_text())
        d["start"]["settings"][1] = d["start"]["event"][1]
        RECORD.write_text(json.dumps(d))
        self.start_app()
        self.run_app()
        self.assert_state("unknown", unclear=["settings"], why="start")
        self.assertFalse(self.listed()["settings"]["restore"])

    def test_it_cannot_be_written(self):  # B17
        real_open, real_replace = os.open, os.replace

        def ours(path):
            return isinstance(path, (str, os.PathLike)) and "running-settings" in os.path.basename(path)

        def no_open(path, flags, *args, **kwargs):
            if ours(path) and flags & os.O_CREAT:
                raise OSError(errno.EROFS, os.strerror(errno.EROFS), str(path))
            return real_open(path, flags, *args, **kwargs)

        def no_replace(source, target, **kwargs):
            if ours(target):
                raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC), str(target))
            return real_replace(source, target, **kwargs)

        for what, patch in (("a folder that cannot be written", mock.patch.object(os, "open", no_open)),
                            ("a full disk", mock.patch.object(os, "replace", no_replace))):
            with self.subTest(what):
                RECORD.unlink(missing_ok=True)
                self.start_app()
                with patch, self.container_log() as log:
                    self.settled()
                    self.save("settings", maxCarSlots=30)
                    self.run_app(HOUR)
                    self.assert_state("waiting", 1, ["settings"])
                    self.assert_works()
                self.assertEqual(len(log), 1, log)
                self.assertNotIn("SECRET-", log[0])
                self.assertEqual(list(DATA.glob("running-settings*")), [])

    def test_it_is_deleted_while_the_app_runs(self):  # 6.3
        self.settled()
        self.save("settings", maxCarSlots=30)
        RECORD.unlink()
        self.run_app(10)
        self.assert_state("waiting", 1, ["settings"])
        self.assert_works()


class Differences(RunningCase):
    """What counts as a difference, and how the list describes it."""

    def compare(self, name, before, now):
        """The section in the list after a file was changed outside the app, or None."""
        self.settled(**{name: before})
        self.write(name, now)
        self.run_app(5)
        return self.listed().get(name)

    def assert_same(self, name, before, now):
        self.assertIsNone(self.compare(name, before, now))
        self.assert_state("live")

    def test_what_is_no_difference(self):  # B20, B21, UX-4
        settings = FILES["settings"]
        row = {"drivers": [{"playerID": "S1"}], "raceNumber": 1}
        for what, name, before, now in (
                ("missing, then null", "settings", settings, {**settings, "carGroup": None}),
                ("null, then missing", "settings", {**settings, "carGroup": None}, settings),
                ("another order", "settings", settings, dict(reversed(settings.items()))),
                ("another layout", "settings", settings, json.dumps(settings, indent=7)),
                ("UTF-8", "settings", {**settings, "serverName": "Zürich"},
                 json.dumps({**settings, "serverName": "Zürich"}, ensure_ascii=False).encode()),
                ("1 and true in Server", "settings", {**settings, "isRaceLocked": 1}, {**settings, "isRaceLocked": True}),
                ("1 and true in a row", "entrylist", {"entries": [{**row, "isServerAdmin": True}]}, {"entries": [{**row, "isServerAdmin": 1}]}),
                ("0 and false in Race Rules", "eventRules", {"isRefuellingTimeFixed": 0}, {"isRefuellingTimeFixed": False}),
                ("1 and true in Race Rules, not a switch", "eventRules", {"mandatoryPitstopCount": 1}, {"mandatoryPitstopCount": True})):
            with self.subTest(what):
                self.assert_same(name, before, now)

    def test_one_and_true_for_a_switch_of_race_rules(self):  # B21: the server reads 1 as off
        for before, now in ((1, True), (True, 1)):
            for key in ("isRefuellingAllowedInRace", "isRefuellingTimeFixed", "isMandatoryPitstopRefuellingRequired",
                        "isMandatoryPitstopTyreChangeRequired", "isMandatoryPitstopSwapDriverRequired"):
                with self.subTest(key, before=before):
                    found = self.compare("eventRules", {key: before}, {key: now})
                    self.assertEqual((found["count"], found["kind"]), (1, "changed"))
                    row = found["rows"][0]
                    self.assertEqual([row["key"], row["before"], row["now"]], [key, before, now])
                    self.assertIs(type(row["now"]), type(now))

    def test_the_count(self):  # B22, UX 6.1
        sessions = [{**s, "hourOfDay": 20, "sessionDurationMinutes": 5} for s in SESSIONS]
        for what, name, now, count in (
                ("two sessions", "event", {**FILES["event"], "sessions": sessions}, 1),
                ("two sessions and two settings", "event", {**FILES["event"], "sessions": sessions, "track": "spa", "rain": 0.5}, 3),
                ("five cars", "entrylist", {**FILES["entrylist"], "entries": [{**e, "raceNumber": 100 + n} for n, e in enumerate(ENTRIES[:5])] + ENTRIES[5:]}, 1),
                ("cars and Force Entry List", "entrylist", {"forceEntryList": 1, "entries": ENTRIES[:2]}, 1),
                ("three rows", "bop", {"entries": [{**e, "ballastKg": 30} for e in FILES["bop"]["entries"][:3]] + FILES["bop"]["entries"][3:]}, 1),
                ("three settings", "settings", {**FILES["settings"], "serverName": "New", "maxCarSlots": 9, "carGroup": "GT3"}, 3)):
            with self.subTest(what):
                self.assertEqual(self.compare(name, FILES[name], now)["count"], count)
                self.assert_state("waiting", count, [name])

    def test_changes_in_several_sections_are_added_up_in_the_order_of_the_files(self):  # UX-11
        self.settled()
        self.save("bop", entries=[])
        self.save("event", track="spa", rain=0.4)
        self.save("settings", maxCarSlots=30)
        self.assert_state("waiting", 4, ["settings", "event", "bop"])
        self.assertEqual(list(self.listed()), ["settings", "event", "bop"])

    def test_the_kinds_of_files(self):  # B24, UX-11, UX-19, UX-21
        good, broken = FILES["event"], '{ "track": "SECRET-spa" '
        for what, before, now, expected in (
                #                           kind, count, broken, restore, whether the old values are known
                ("new", None, good, ("new", 1, False, False)),
                ("new and broken", None, broken, ("new", 1, True, False)),
                ("deleted", good, None, ("deleted", 1, False, True)),
                ("broken since", good, broken, ("changed", 1, True, True)),
                ("broken at the start", broken, broken, ("same", 0, True, False)),
                ("broken at the start, then replaced", broken, good, ("changed", 1, False, False)),
                ("broken at the start and in another way now", broken, "[", ("changed", 1, True, False)),
                ("a list", good, "[]", ("changed", 1, False, True)),
                ("a text", good, '"text"', ("changed", 1, False, True))):
            with self.subTest(what):
                found = self.compare("event", before, now)
                self.assertEqual((found["kind"], found["count"], found["broken"], found["restore"]), expected)
                if found["kind"] == "changed":
                    self.assertEqual(found["values"], before is good)
                if found["broken"] or not found.get("values"):
                    self.assertEqual(found["rows"], [])
                self.assert_state("waiting" if expected[1] else "live", expected[1], ["event"] if expected[1] else [],
                                  broken=["event"] if expected[2] else [])
                if now in ("[]", '"text"'):
                    self.assertEqual([(r["key"], r["now"]) for r in found["rows"]], [("event.json", json.loads(now))])

    def test_who_changed_a_file(self):  # design 5.5: "Edited outside the app." only if it was
        self.settled(event="{ broken")
        self.write("event", FILES["event"])
        self.run_app(5)
        self.assertFalse(self.listed()["event"]["by_app"])
        self.save("event", track="spa")
        self.assertTrue(self.listed()["event"]["by_app"])

    @unittest.skipIf(os.geteuid() == 0, "root reads every file")
    def test_a_file_that_the_app_may_not_read(self):  # 6.3
        self.settled()
        path = DATA / "cfg/event.json"
        path.chmod(0)
        self.addCleanup(lambda: path.exists() and path.chmod(0o644))
        self.run_app(10)
        self.assert_state("unknown", unclear=["event"], why="start")
        self.assertFalse(self.listed()["event"]["restore"])
        self.assert_works()
        path.chmod(0o644)
        self.write("bop", FILES["bop"])
        self.run_app(10)
        self.assert_state("live")

    def test_the_folder_is_gone(self):  # 6.3
        self.settled()
        shutil.rmtree(DATA / "cfg")
        self.run_app(10)
        # With cfg/current/ gone too, "cannot tell" is as true as "deleted". Only "live" would be wrong.
        self.assertIn(self.settings()["state"], ("waiting", "unknown"))
        self.assertLessEqual({s["kind"] for s in self.listed().values()}, {"deleted", "unclear"})
        self.assert_works()
        self.settled()
        self.assert_state("live")

    def test_nesting(self):  # 6.2
        def nested(levels):
            return '{"track": "spa", "deep": ' + "[" * (levels - 1) + "]" * (levels - 1) + "}"

        for levels, kind in ((32, "changed"), (33, "unclear"), (900, "unclear"), (100_000, "unclear")):
            for at_the_start in (False, True):
                with self.subTest(levels=levels, at_the_start=at_the_start):
                    before, now = (nested(levels), FILES["event"]) if at_the_start else (FILES["event"], nested(levels))
                    found = self.compare("event", before, now)
                    self.assertEqual((found["kind"], found["restore"]), (kind, kind == "changed"))
                    self.ask("/api/live/drivers")
                    self.assert_works()


class Passwords(RunningCase):
    """B23, UX-12: nothing that leaves the server says more about a password than that it changed."""

    def rows(self, before, now, name="settings"):
        self.settled(**{name: before})
        self.write(name, now)
        self.run_app(5)
        return self.listed()[name]["rows"]  # ask() has looked for SECRET- in the answer

    def test_every_change_of_a_password_looks_the_same(self):
        base = {"serverName": "LIVE-name"}
        found = {}
        for what, before, now in (("changed", "SECRET-old", "SECRET-new"), ("longer", "SECRET-old", "SECRET-" + "x" * 90),
                                  ("set", None, "SECRET-new"), ("removed", "SECRET-old", None),
                                  ("filled", "", "SECRET-new"), ("emptied", "SECRET-old", ""),
                                  ("a number", "SECRET-old", 12345678), ("a list", "SECRET-old", ["SECRET-new"])):
            with self.subTest(what):
                old, new = ({**base, **({} if v is None else {"password": v})} for v in (before, now))
                rows = self.rows(old, new)
                self.assertEqual([r["key"] for r in rows], ["password"])
                self.assertNotIn("12345678", json.dumps(rows))
                found[what] = json.dumps(rows, sort_keys=True)
        self.assertEqual(len(set(found.values())), 1, found)

    def test_every_place_of_a_password(self):
        base = FILES["settings"]
        secret, other = {"password": "SECRET-1", "name": "LIVE-a"}, {"password": "SECRET-2", "name": "LIVE-a"}
        for what, before, now in (
                ("the three of the server", {k: "SECRET-1" for k in ("password", "adminPassword", "spectatorPassword")},
                 {k: "SECRET-2" for k in ("password", "adminPassword", "spectatorPassword")}),
                ("another key with a list", {"myPasswordHint": ["SECRET-1"]}, {"myPasswordHint": ["SECRET-1", "SECRET-2"]}),
                ("another key with an object", {"myPasswordHint": {"a": "SECRET-1"}}, {"myPasswordHint": {"b": "SECRET-2"}}),
                ("in a row", {"rows": [secret]}, {"rows": [other]}),
                ("in a row beside a change", {"rows": [secret]}, {"rows": [{**secret, "name": "LIVE-b"}]}),
                ("in an added row", {"rows": []}, {"rows": [secret]}),
                ("in a removed row", {"rows": [secret, other]}, {"rows": [secret]}),
                ("in an object that became a text", {"extra": secret}, {"extra": "LIVE-text"}),
                ("in an object that became a list", {"extra": secret}, {"extra": [other]}),
                ("in a list that became an object", {"extra": [secret]}, {"extra": other}),
                ("in a text that became an object", {"extra": "LIVE-text"}, {"extra": {"deep": [secret]}})):
            with self.subTest(what):
                self.assertTrue(self.rows({**base, **before}, {**base, **now}))
        with self.subTest("a file that became a list"):
            self.assertTrue(self.rows(base, [secret]))
        with self.subTest("a file that was a list"):
            self.assertTrue(self.rows([secret], base))

    def test_an_added_row_does_not_say_whether_its_password_is_empty(self):
        rows = [json.dumps(self.rows({"rows": []}, {"rows": [{"name": "LIVE-a", "password": p}]})) for p in ("SECRET-1", "")]
        self.assertEqual(rows[0], rows[1])

    def test_errors_and_logs(self):
        with self.container_log() as log:
            self.settled()
            self.save("settings", adminPassword="SECRET-new", password="SECRET-join")
            answers = [self.restore("settings", seen="SECRET-made-up"), self.restore("settings", "event"),
                       self.restore("SECRET-section"), self.post("restart", seen="SECRET-made-up")]
            with Disk() as disk:
                disk.refuse("write", "cfg/settings.json*", errno.ENOSPC)
                answers.append(self.restore("settings"))
            self.write("settings", '{ "adminPassword": "SECRET-cut ')
            self.run_app(5)
            self.ask()
            answers += [self.restore("settings"), self.restore("settings")]
        self.assertEqual([r.status_code for r in answers], [409, 422, 400, 409, 422, 200, 422])
        text = "\n".join([*(r.text for r in answers), *log, *self.log_lines()])
        for value in ("SECRET-new", "SECRET-join", "SECRET-admin", "SECRET-cut", "SECRET-made-up"):
            self.assertNotIn(value, text)
        self.assertIn("restored running settings — settings", self.manager_log())


class RestoreAndRestart(RunningCase):
    """What the list offers. Both do nothing if the list is no longer true."""

    def tree(self):
        return self.files(), self.log_lines(), list(self.server.actions)

    # ---------- restore ----------
    def test_the_very_same_bytes(self):  # B25, UX-16
        as_edited = '{"track":"nordschleife", "ambientTemp" : 99,\r\n\t"rain": 7 , "note": "Zürich"}\n\n'.encode()  # no save would accept this
        self.settled(event=as_edited)
        self.save("settings", maxCarSlots=30)
        self.clock.advance(1)
        self.edit("event", track="spa")
        self.run_app(5)
        replaced = self.raw("event"), (DATA / "cfg/event.json").stat().st_mtime_ns
        backups, log = set(self.backups()), self.manager_log()
        r = self.restore("event")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual((r.json()["restored"], self.raw("event")), (["event"], as_edited))
        self.assertEqual((r.json()["live"]["settings"]["state"], r.json()["live"]["settings"]["changed"]), ("waiting", ["settings"]))
        copies = [p for p in self.backups() if p not in backups]
        self.assertEqual([(p.name.split(".")[0], p.read_bytes(), p.stat().st_mtime_ns) for p in copies], [("event", *replaced)])
        self.assertEqual(self.server.actions, [])
        self.assertEqual(self.manager_log(), [*log, "restored running settings — event"])
        self.assert_state("waiting", 1, ["settings"])

    def test_all_sections_at_once(self):  # UX-16, UX-17
        self.settled()
        before = {name: self.raw(name) for name in ALL}
        self.save("event", track="spa")
        self.save("settings", maxCarSlots=30, adminPassword="SECRET-new")
        r = self.restore("event", "settings")
        self.assertEqual((r.status_code, r.json()["restored"], r.json()["live"]["settings"]["state"]), (200, ["settings", "event"], "live"), r.text)
        self.assertEqual({name: self.raw(name) for name in ALL}, before)
        self.assertEqual(self.manager_log()[-1], "restored running settings — settings, event")
        self.assert_state("live")

    def test_a_deleted_file(self):  # B26
        self.settled()
        before = self.raw("event")
        self.write("event", None)
        self.run_app(5)
        self.assertEqual(self.restore("event").status_code, 200)
        self.assertEqual((self.raw("event"), self.backups()), (before, []))
        self.assert_state("live")

    def test_a_file_that_is_not_valid_json(self):  # B24, UX 7
        self.settled()
        before = self.raw("event")
        self.write("event", "{ broken")
        self.run_app(5)
        self.assertEqual(self.restore("event").status_code, 200)
        self.assertEqual(self.raw("event"), before)

    def three_changes(self):
        self.settled()
        self.save("settings", maxCarSlots=30)
        self.save("event", track="spa")
        self.save("bop", entries=[])

    def test_the_disk_refuses_the_third_file(self):  # B27, UX-17
        self.three_changes()
        before, log = {name: self.raw(name) for name in ALL}, self.manager_log()
        with Disk() as disk:
            disk.refuse("write", "cfg/bop.json*", errno.ENOSPC)
            r = self.restore("settings", "event", "bop")
        self.assertEqual(r.status_code, 422, r.text)
        self.assertEqual(r.json()["detail"]["message"], "The disk is full, so bop.json could not be written.")
        self.assertEqual((r.json()["detail"]["disk"]["unchanged"], r.json()["detail"]["disk"]["advice"]), (True, "Free some space on the server"))
        self.assertEqual({name: self.raw(name) for name in ALL}, before)
        new = self.manager_log()[len(log):]
        self.assertEqual((len(new), new[0].split(" — ")[0], "disk full, nothing changed" in new[0]), (1, "could not restore running settings", True))
        self.assert_state("waiting", 3, ["settings", "event", "bop"])
        self.assertEqual(self.restore("settings", "event", "bop").status_code, 200)  # with the cause gone
        self.assert_state("live")

    def test_the_disk_also_refuses_the_way_back(self):  # B27
        self.three_changes()
        log = self.manager_log()
        with Disk() as disk:
            disk.refuse("rename", "cfg/bop.json", errno.ENOSPC)
            disk.refuse("write", "cfg/bop.json", errno.ENOSPC, anywhere=True)
            disk.refuse("rename", "cfg/event.json", errno.EIO, source="*.old.tmp")
            r = self.restore("settings", "event", "bop")
        self.assertEqual(r.status_code, 500, r.text)
        self.assertEqual(r.json()["detail"]["disk"]["sections"], {"settings": "unchanged", "event": "changed", "bop": "unchanged"})
        new = self.manager_log()[len(log):]
        self.assertEqual((len(new), new[0].split(" — ")[0], new[0].endswith("(disk full, changed: event)")),
                         (1, "partly restored running settings", True), new)
        self.assert_state("waiting", 2, ["settings", "bop"])
        self.assert_works()

    def test_what_cannot_be_restored(self):  # B28, UX-19
        def new():
            self.settled(event=None)
            self.write("event", FILES["event"])

        def broken():
            self.settled(event="{ broken")
            self.write("event", FILES["event"])

        def unclear():
            self.seen()
            self.server.start()
            self.run_app(12, (1, lambda: self.edit("event", track="spa")), (3, self.game_writes))

        for begin in (new, broken, unclear):
            for sections in (["event"], ["settings", "event"], ["event", "settings"]):
                with self.subTest(begin.__name__, sections=sections):
                    begin()
                    self.clock.advance(1)
                    self.edit("settings", maxCarSlots=30)
                    self.run_app(5)
                    self.assertTrue(self.listed()["settings"]["restore"])
                    before = self.tree()
                    r = self.restore(*sections)
                    self.assertEqual((r.status_code, isinstance(r.json()["detail"], str)), (422, True), r.text)
                    self.assertEqual(self.tree(), before)

    def test_requests_that_make_no_sense(self):  # 4.4
        self.settled()
        self.save("settings", maxCarSlots=30)
        seen, before = self.ask()["settings"]["seen"], self.tree()
        for what, path, body, status in (
                ("no section", "restore", {"seen": seen, "sections": []}, 422), ("sections missing", "restore", {"seen": seen}, 422),
                ("seen missing", "restore", {"sections": ["settings"]}, 422), ("seen missing", "restart", {}, 422),
                ("unknown section", "restore", {"seen": seen, "sections": ["settings", "../auth"]}, 400)):
            with self.subTest(what, path=path):
                self.assertEqual(self.client.post(f"/api/running/{path}", json=body).status_code, status)
        self.assertEqual(self.tree(), before)

    # ---------- the list is no longer true ----------
    def test_an_outdated_list(self):  # B29, UX-14
        def new_start():
            self.clock.advance(1)
            self.server.start()

        for what, happens in (("an edit outside", lambda: self.edit("settings", maxCarSlots=31)),
                              ("an edit of another file", lambda: self.edit("bop", entries=[])),
                              ("a save", lambda: self.save("settings", maxCarSlots=31)),
                              ("a new start", new_start), ("the app was started again", self.start_app)):
            for path, body in (("restart", {}), ("restore", {"sections": ["settings"]})):
                with self.subTest(what, path=path):
                    self.settled()
                    self.save("settings", maxCarSlots=30)
                    self.server.actions.clear()
                    seen = self.ask()["settings"]["seen"]
                    happens()
                    before = self.tree()
                    r = self.post(path, seen=seen, **body)
                    self.assert_refused(r, "changed")
                    self.assertEqual(r.json()["detail"]["message"],
                                     "The settings changed while this list was open. Nothing was restarted or restored.")
                    self.assertEqual(self.tree(), before)

    def test_a_made_up_state(self):  # B29
        self.settled()
        self.save("settings", maxCarSlots=30)
        before = self.tree()
        for seen in ("", "0" * 64, "Zürich \u202e 🏁"):
            for path, body in (("restart", {}), ("restore", {"sections": ["settings"]})):
                with self.subTest(seen=ascii(seen), path=path):
                    self.assert_refused(self.client.post(f"/api/running/{path}", content=json.dumps({"seen": seen, **body}),
                                                         headers={"Content-Type": "application/json"}), "changed")
        self.assertEqual(self.tree(), before)

    def test_looking_again_keeps_the_list_valid(self):  # B29: otherwise nobody could ever restart
        self.settled()
        self.save("settings", maxCarSlots=30)
        seen = self.ask()["settings"]["seen"]
        self.run_app(60)
        self.assertEqual(self.ask()["settings"]["seen"], seen)
        self.assertEqual(self.post("restart", seen=seen).json(), {"ok": True, "action": "restart"})

    # ---------- restart ----------
    def test_restart_makes_the_settings_live(self):  # UX-6, UX-14
        self.settled()
        self.save("settings", maxCarSlots=30)
        r = self.post("restart")
        self.assertEqual((r.status_code, r.json()), (200, {"ok": True, "action": "restart"}))
        self.assertEqual(self.server.actions, ["restart"])
        self.assertTrue(self.manager_log()[-1].startswith("restarted game container — "))
        self.assert_state("live")  # the next question already finds the new start
        self.run_app(12, (2, self.game_writes))
        self.assert_state("live")

    def test_the_other_way_to_restart_is_known_at_once_as_well(self):  # UX-6
        for action, state in (("restart", "live"), ("stop", "stopped"), ("start", "live")):
            self.settled()
            self.save("settings", maxCarSlots=30)
            if action == "start":
                self.client.post("/api/docker", json={"action": "stop"})
            self.edit("event", track="spa")  # directly before, so the app has not seen it yet
            self.assertTrue(self.client.post("/api/docker", json={"action": action}).json()["ok"])
            self.assertEqual(self.settings()["state"], state, action)

    def test_a_server_that_is_not_running(self):  # B30, UX-15
        for word in ("exited", "created", "dead", "paused", "restarting"):
            for path, body in (("restart", {}), ("restore", {"sections": ["settings"]})):
                with self.subTest(word, path=path):
                    self.server.status = "running"
                    self.settled()
                    self.save("settings", maxCarSlots=30)
                    seen = self.ask()["settings"]["seen"]
                    self.server.status = word  # and the app has not looked since
                    before = self.tree()
                    self.assert_refused(self.post(path, seen=seen, **body), "stopped")
                    self.assertEqual(self.tree(), before)

    def test_docker_cannot_be_reached_or_refuses(self):  # B31
        for name, actions in (("unreachable", []), ("refuses", ["restart"])):
            with self.subTest(name):
                self.settled()
                self.save("settings", maxCarSlots=30)
                self.server.actions.clear()
                seen, log = self.ask()["settings"]["seen"], self.log_lines()
                setattr(self.server, name, "no response from Docker within 45 seconds")
                r = self.post("restart", seen=seen)
                self.assertEqual((r.status_code, r.json()["ok"], r.json()["error"]), (200, False, "no response from Docker within 45 seconds"))
                self.assertEqual((self.server.actions, self.log_lines()), (actions, log))
                setattr(self.server, name, "")
                self.run_app(1)
                self.assert_state("waiting", 1, ["settings"])

    def test_a_restore_while_docker_cannot_be_reached_writes_nothing(self):  # UX-14
        self.settled()
        self.save("settings", maxCarSlots=30)
        seen = self.ask()["settings"]["seen"]
        self.server.unreachable = "cannot reach Docker"
        before = self.tree()
        self.assertGreaterEqual(self.restore("settings", seen=seen).status_code, 400)
        self.assertEqual(self.tree(), before)

    def test_a_restart_that_takes_long(self):  # 6.3
        self.settled()
        self.save("settings", maxCarSlots=30)
        self.server.takes = 20
        self.assertTrue(self.post("restart").json()["ok"])
        self.assert_state("live")
        self.save("settings", maxCarSlots=24)  # the server may not have read its files yet
        self.run_app(12, (2, self.game_writes))
        self.assert_state("unknown", unclear=["settings"], why="start")

    def test_a_restart_that_docker_does_not_confirm_in_time(self):  # 6.3
        self.settled()
        self.save("settings", maxCarSlots=30)
        self.server.takes, self.server.refuses = 45, "no response from Docker within 45 seconds"
        self.assertFalse(self.post("restart").json()["ok"])
        self.assert_state("waiting", 1, ["settings"])
        self.clock.advance(3)
        self.server_starts()  # it is carried out all the same
        self.assert_state("live")

    # ---------- who may ask ----------
    def test_requests_of_another_page(self):  # B32
        self.settled()
        self.save("settings", maxCarSlots=30)
        before = self.tree()
        for headers in (OTHER_PAGE, {"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Site": "same-site"}):
            for path, body in (("restart", {}), ("restore", {"sections": ["settings"]})):
                with self.subTest(headers, path=path):
                    self.assertEqual(self.post(path, headers=headers, **body).status_code, 403)
        self.assertEqual(self.tree(), before)
        own = {"Origin": str(self.client.base_url).rstrip("/")}
        self.assertEqual(self.restore("settings", headers=own).status_code, 200)
        self.save("settings", maxCarSlots=30)
        self.assertEqual(self.post("restart", headers=own).json()["ok"], True)

    def test_without_a_session(self):  # 4.4
        client = self.new_client()
        client.cookies.clear()
        before = self.tree()
        for method, path in (("GET", "/api/running"), ("GET", "/api/live/status"), ("POST", "/api/running/restart"), ("POST", "/api/running/restore")):
            self.assertEqual(client.request(method, path, json={"seen": "", "sections": ["event"]}).status_code, 401, path)
        self.assertEqual(self.tree(), before)


class TheLoop(RunningCase):
    """The regular look, for as many pages as are open."""

    def test_before_the_first_answer_of_docker(self):  # UX 6.1
        self.assertEqual(main.running.now()["settings"]["state"], "checking")

    def test_the_answers_belong_together(self):  # UX-5, 4.4
        self.settled()
        self.save("settings", maxCarSlots=30)
        status, drivers, found = self.ask("/api/live/status"), self.ask("/api/live/drivers"), self.ask()
        self.assertEqual(set(status), {"docker", "settings", "age"})
        self.assertEqual((drivers["docker"], drivers["settings"]), (status["docker"], status["settings"]))
        self.assertEqual({k: v for k, v in found["settings"].items() if k not in ("list", "seen")}, status["settings"])
        self.assertEqual({k: v for k, v in found.items() if k != "settings"}, {k: v for k, v in drivers.items() if k != "settings"})

    def test_the_age_of_an_answer(self):  # 4.4, UX-2
        self.settled()
        self.run_app()
        self.clock.advance(4)
        self.assertEqual(self.ask("/api/live/status")["age"], 4)
        self.clock.advance(HOUR)  # the computer slept
        self.assertLess(self.ask("/api/live/status")["age"], 15)

    def test_twenty_pages_for_ten_seconds(self):  # B34, UX-23
        self.settled()
        before, pages = self.server.asked, [self.new_client() for _ in range(20)]

        def ask(second):
            for page in pages[second % 5::5]:  # each one every five seconds
                self.assertEqual(page.get("/api/live/status").json()["settings"]["state"], "live")

        self.run_app(10, *((second, lambda second=second: ask(second)) for second in range(1, 11)))
        self.assertLessEqual(self.server.asked - before, 3)

    def test_twenty_pages_at_once_share_one_question(self):  # B34
        self.settled()
        self.clock.advance(HOUR)
        before = self.server.asked

        async def ask():
            cookies = {COOKIE_NAME: main.auth.create_session("tester")}
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://testserver", cookies=cookies) as c:
                return await asyncio.gather(*(c.get("/api/live/status") for _ in range(20)))

        self.assertEqual({r.json()["settings"]["state"] for r in asyncio.run(ask())}, {"live"})
        self.assertEqual(self.server.asked - before, 1)

    def test_a_look_that_fails(self):  # B35
        self.settled()
        real, calls = main.running.look, []

        def fails(*args, **kwargs):
            calls.append(1)
            if len(calls) <= 3:
                raise ValueError("SECRET-value")
            return real(*args, **kwargs)

        with self.container_log() as log, mock.patch.object(main.running, "look", fails):
            self.run_app(4, (2, lambda: self.edit("settings", maxCarSlots=30)))
            self.run_app(30)
        self.assertGreater(len(calls), 3)
        self.assertEqual((len(log), "ValueError" in log[0], "SECRET" in log[0]), (1, True, False), log)
        self.assert_state("waiting", 1, ["settings"])

    def test_the_loop_runs_as_long_as_the_app_does(self):  # design 1: also when no page is open
        begun = []

        async def watch():
            begun.append(1)
            await SLEEP(HOUR)

        # With `with`, the client starts and stops the app as the real server does.
        with mock.patch.object(main.running, "watch", watch), TestClient(main.app) as client:
            client.get("/login")
            self.assertEqual(begun, [1])


if __name__ == "__main__":
    unittest.main()
