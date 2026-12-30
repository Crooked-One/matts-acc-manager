"""Who is on the game server now, read from the output of its container.

`DriverList` turns the output into a list. `WhoIsOnline` fetches the output through Docker and
says why there is no list when there is none.

The container must run with a TTY, or the game holds its output back for minutes. The TTY belongs
to WINE's console, which cuts every line after 80 characters. A driver chooses their own name, so
text that can come from a name must never be taken for a report of the server.
"""
from __future__ import annotations

import asyncio
import logging
import re
import time
import unicodedata
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from .docker_ctl import DockerCtl, OutputUnreadable

# uvicorn's own logger, so that messages show in the container log
log = logging.getLogger("uvicorn.error")

WIDTH = 80                  # of WINE's console, when Docker gives the TTY no size
ONE_WRITE = 1.0             # seconds; the rows of one line arrive much closer together than this
MOST_ROWS = 200             # of the output kept while the end of a name is looked for
SETTLE_SECONDS = 0.3        # before reading again, when the output ended close to a new name
TAILS = (500, 20_000)       # lines asked for to find those that are new
GAP_SECONDS = 30            # after a shorter pause, a list survives that the old output is gone
FIRST_OUTPUT_SECONDS = 120  # output that begins later than this after the start is not complete
DOCKER_SECONDS = 8          # for one answer of Docker
ANSWER_SECONDS = 9          # then the page is told that the reading takes longer

# The console hides the cursor before each thing the game prints, and shows it again after it. So this
# begins a new line of the server, and never a row in the middle of one, such as after a line break in
# a name.
_MARK = re.compile(r"(?:\x1b\[\?25h)?\x1b\[\?25l")
# All that the console adds: that, clearing the rest of a row, colours, movements and its title
_CODES = re.compile(r"\x1b\[\??[\d;]*[A-Za-z]|\x1b\]0;[^\x07]*\x07|\r")

_LOCATED = re.compile(r"Located entryListId -?\d+ for connection (\d+) ([A-Z]?\d+)")
_REQUEST = re.compile(r"New connection request: id (\d+) ")
_CAR = re.compile(r"(?:Creating new car connection|Recognized reconnect): "
                  r"carId (\d+), carModel (-?\d+), raceNumber #(-?\d+)")
_HANDSHAKE = re.compile(r"Sent handshake response for car (\d+) connection (\d+) with")
_LEFT = re.compile(r"Removing dead connection (\d+)(?!\d)")
_CAME = re.compile(r"New connection received ")
_CLIENTS = re.compile(r"(\d+) client\(s\) online")
_TRAFFIC = re.compile(r"Tcp message count \((\d+) clients\)")
_START = re.compile(r"Server starting with version ")
# None ends with "$": what matches must be the same when a name is followed by other text.
_REPORTS = (_LOCATED, _REQUEST, _CAR, _HANDSHAKE, _CAME, _LEFT, _CLIENTS, _TRAFFIC, _START)

# Letters by their category, but nothing is drawn for them
_BLANK_LETTERS = "\u115f\u1160\u2800\u3164\uffa0"


def _clean(name: str) -> str:
    """A name for one line of text, with a space for each character that cannot be seen."""
    return "".join(" " if unicodedata.category(c) in ("Cc", "Cf", "Cs", "Zl", "Zp") or c in _BLANK_LETTERS
                   else c for c in name).strip()


def _report(text: str) -> re.Match | None:
    return next((m for r in _REPORTS if (m := r.match(text))), None)


@dataclass
class _Row:
    at: datetime
    full: bool    # the line may go on in the next row
    marked: bool  # begins a line
    text: str


@dataclass
class _Driver:
    name: str
    player: str
    model: int
    number: int | None = None
    fakes: frozenset[str] = frozenset()  # what in the name could be taken for a report


class DriverList:
    """Feed it every row of the output, in order. Call finish() when there is no more for now."""

    def __init__(self) -> None:
        self.gap = False      # rows may be missing
        self._block: list[_Row] = []
        self._after_full = False
        self._marks = False   # whether this console marks lines at all
        self._clear()

    def _clear(self) -> None:
        self.clients: int | None = None        # as the server last reported
        self.traffic: int | None = None        # from a report that comes often, if the other is gone
        self.drivers: dict[int, _Driver] = {}  # by connection, in the order they joined
        self._asking: dict[int, _Driver] = {}  # sent a name, but not accepted yet
        self._cars: dict[int, tuple[int, int]] = {}  # carId -> model, race number
        # Since the last count: connections that came and went, and those that may have gone
        self._came = self._went = 0
        self._maybe_left: set[int] = set()

    def feed(self, at: datetime, raw: str) -> None:
        mark = _MARK.match(raw)
        text = _CODES.sub("", raw)
        # A name can hold codes too, and then they take up room in the row. So they count here: that can
        # only make a row look full that is not. Rows with more text than fits do not come from the
        # console. They are WINE's own messages, and nothing cuts them.
        full = len(text) <= WIDTH <= len(raw[mark.end() if mark else 0:].rstrip("\r"))
        row = _Row(at, full, mark is not None, text)
        while self._block and ((at - self._block[0].at).total_seconds() > ONE_WRITE
                               or len(self._block) >= MOST_ROWS):
            self._end_block()
        if self._block:
            self._block.append(row)
        else:
            self._read(row)

    @property
    def unfinished(self) -> bool:
        return bool(self._block)

    def finish(self) -> None:
        while self._block:
            self._end_block()

    # ---------- a line with a name ----------
    def _end_block(self) -> None:
        rows, self._block = self._block, []
        rest = self._read_name(rows)
        for i, row in enumerate(rest):
            self._read(row)
            if self._block:
                self._block += rest[i + 1:]
                return

    def _read_name(self, rows: list[_Row]) -> list[_Row]:
        """Take the driver out of these rows and return the rows that are not part of the name.

        The server first says which ID the connection has, then prints "<name> <ID> on car model <n>".
        The name can hold line breaks, and so anything that looks like reports, even the ID itself. All
        of it arrives in one write. So the name ends at the last place in these rows that fits."""
        self._after_full = False
        located = _LOCATED.match(rows[0].text)
        text, ends = "", {}  # ends: position in the text -> the row that ends there
        starts = []
        for i, row in enumerate(rows):
            starts.append(len(text))
            text += row.text
            ends[len(text)] = i
            if not row.full:
                text += "\n"
        found = None
        player = re.escape(located[2]) if located else r"S\d+"
        for m in re.finditer(rf"({player}) on car model (-?\d+)", text):
            # A full row can end here too, and then digits after it belong to the next line.
            end = next((e for e in range(m.end(), m.start(2), -1) if e in ends and text[e - 1] != "-"), None)
            if end is not None and (found is None or m[1] == found[0]):
                found = (m[1], int(text[m.start(2):end]), m.start(), end)
        if found is None:
            self._after_full = rows[0].full
            return rows[1:]
        player, model, name_end, end = found
        conn = int((located or _REQUEST.match(rows[0].text))[1])
        request = re.search(rf"^New connection request: id {conn} ", text[:name_end], re.M)
        name = text[request.end():name_end] if request else ""
        # The name can be printed again, for example in chat, and there it can look like a report.
        # A carriage return lets it write over the beginning of its row, even of the request itself. Then
        # there is no telling what the name is, and all of the rows can be part of it.
        fakes = set()
        for i in range(1, len(rows)):
            if starts[i] >= name_end:
                break
            m = _report(text[starts[i]:name_end].split("\n", 1)[0])
            if m and not (request and starts[i] <= request.start()):
                # A copy without the mark is no report anyway. But after a full row, a carriage return in
                # the name can move the copy to the beginning of a line, where it has the mark.
                if rows[i].marked or rows[i - 1].full or not self._marks:
                    fakes.add(m[0])
        self.drivers.pop(conn, None)  # the number is in use again, so whoever had it has left
        self._asking[conn] = _Driver(_clean(name), player, model, fakes=frozenset(fakes))
        before = [row for row, start in zip(rows[1:], starts[1:]) if request and start < request.start()]
        return before + rows[ends[end] + 1:]

    # ---------- every other line ----------
    def _read(self, row: _Row) -> None:
        after_full, self._after_full = self._after_full, row.full
        self._marks = self._marks or row.marked
        found = _report(row.text)
        if not found or (self._marks and not row.marked):
            return  # without the mark: the rest of a longer line, or a line break in a name or in chat
        fake = any(found[0] in d.fakes for d in (*self.drivers.values(), *self._asking.values()))
        report = found.re
        # A false one of these two changes nothing for those in the list. Ignoring a real one would hide
        # a driver or their number, only because somebody has that line in their name.
        harmless = row.marked and report in (_CAR, _HANDSHAKE)
        sure = harmless or not (after_full or fake)
        if report is _CLIENTS:
            self._count(int(found[1]), sure)
        elif report is _LEFT and not sure:
            self._maybe_left.add(int(found[1]))
        elif not sure:
            return
        elif report is _LEFT:
            self._went += 1
            self._leave(int(found[1]))
        elif report is _CAME:
            self._came += 1
        elif report in (_LOCATED, _REQUEST):
            self._block = [row]
        elif report is _CAR:
            self._cars[int(found[1])] = (int(found[2]), int(found[3]))
        elif report is _HANDSHAKE:
            self._join(int(found[2]), int(found[1]))
        elif report is _TRAFFIC:
            self.traffic = int(found[1])
        elif report is _START:
            self._clear()
            self.clients, self.gap = 0, False

    def _join(self, conn: int, car: int) -> None:
        driver = self._asking.pop(conn, None)
        if driver is None:
            return
        driver.model, driver.number = self._cars.get(car, (driver.model, None))
        for other in [c for c, d in self.drivers.items() if d.player == driver.player]:
            del self.drivers[other]
        self.drivers[conn] = driver

    def _leave(self, conn: int) -> None:
        self.drivers.pop(conn, None)
        self._asking.pop(conn, None)

    def _count(self, clients: int, sure: bool) -> None:
        expected = None if self.clients is None else self.clients + self._came - self._went
        if not sure and clients != expected:
            return
        if expected is not None and len(self._maybe_left) <= expected - clients:
            for conn in self._maybe_left:  # more have gone than were reported for sure
                self._leave(conn)
        self.clients = clients
        self._came = self._went = 0
        self._maybe_left.clear()
        if clients == 0:
            self.drivers.clear()
            self._asking.clear()
        if self.gap and len(self.drivers) > clients:
            self.drivers.clear()  # somebody left unnoticed, and nothing says who


class WhoIsOnline:
    def __init__(self, docker: DockerCtl, inspect: Callable[[int], Awaitable[tuple]] | None = None) -> None:
        self.docker = docker
        self._inspect = inspect or docker.inspect  # RunningSettings.inspect() learns from each answer
        self._task: asyncio.Task | None = None
        self._status: dict[str, Any] = {}
        self._complaint = ""
        self._forget(None)

    def _forget(self, run: tuple | None) -> None:
        self._run = run                 # container and time of its start
        self._list = DriverList()
        self._last: bytes | None = None  # the newest line that was read
        self._read_at = 0.0
        self._complete = True  # nothing from before the first line is missing

    async def look(self, wait: float = ANSWER_SECONDS) -> dict[str, Any]:
        """The answer for the page, after `wait` seconds at most. Requests at the same time share one
        reading."""
        task = self._task
        if task is None or task.done() or task.get_loop() is not asyncio.get_running_loop():
            self._status = {}
            task = self._task = asyncio.create_task(self._look())
        # A long output takes a while the first time. The reading goes on when this stops waiting.
        done, _ = await asyncio.wait({task}, timeout=wait)
        return task.result() if done else {"state": "checking", "docker": self._status}

    async def _look(self) -> dict[str, Any]:
        status, details = await self._inspect(DOCKER_SECONDS)
        self._status = status
        if not status["ok"]:
            return {"state": "unreachable", "docker": status}
        if status["status"] != "running":
            return {"state": "stopped", "docker": status}
        try:
            if details["Config"].get("Tty") is not True:
                return {"state": "no-tty", "docker": status}
            await self._update((details["Id"], details["State"]["StartedAt"]))
            clients = self._clients()
        except OutputUnreadable as e:
            return self._unreadable(status, str(e))
        except Exception as e:  # noqa: BLE001
            self._forget(None)
            return self._unreadable(status, type(e).__name__)  # its text could hold a name
        self._complaint = ""
        drivers = [{"name": d.name, "raceNumber": d.number, "carModel": d.model} for d in self._list.drivers.values()]
        return {"state": "online", "docker": status, "clients": max(clients, len(drivers)), "drivers": drivers}

    def _unreadable(self, status: dict[str, Any], reason: str) -> dict[str, Any]:
        if reason != self._complaint:  # once, not every few seconds
            log.error("Cannot tell who is online from the output of the game container: %s", reason)
        self._complaint = reason
        return {"state": "unreadable", "docker": status}

    def _clients(self) -> int:
        if self._list.clients is not None:
            return self._list.clients
        if self._complete:
            return 0  # the game is still starting
        if self._list.traffic is not None:
            return self._list.traffic
        raise OutputUnreadable("Docker no longer has the beginning of it, and what is left "
                               "does not say how many clients are connected")

    # ---------- reading ----------
    async def _update(self, run: tuple[str, str]) -> None:
        if run != self._run:
            self._forget(run)
        await self._read_new()
        if self._list.unfinished:
            await asyncio.sleep(SETTLE_SECONDS)
            await self._read_new()
        self._list.finish()

    async def _read_new(self) -> None:
        for tail in TAILS if self._last else ():
            lines = [line async for some in self.docker.output(tail=tail) for line in some]
            at = next((i for i in range(len(lines) - 1, -1, -1) if lines[i] == self._last), None)
            if at is not None:
                return self._feed(lines[at + 1:])
            if len(lines) < tail:  # all there is: Docker has begun a new file and deleted the old one
                if time.monotonic() - self._read_at > GAP_SECONDS:
                    break
                self._list.gap = True
                return self._feed(lines)
        await self._read_all()

    async def _read_all(self) -> None:
        self._forget(self._run)
        started = datetime.fromisoformat(self._run[1])
        first = None
        async for lines in self.docker.output(since=int(started.timestamp())):
            if first is None:  # `since` is in whole seconds: leave out the end of the run before
                stamps = [(self._stamp(line)[0], i) for i, line in enumerate(lines)]
                first, i = next(((at, i) for at, i in stamps if at and at >= started), (None, 0))
                if first is None:
                    continue
                self._complete = (first - started).total_seconds() < FIRST_OUTPUT_SECONDS
                lines = lines[i:]
            self._feed(lines)

    def _feed(self, lines: list[bytes]) -> None:
        for line in lines:
            at, text = self._stamp(line)
            if at:
                self._list.feed(at, text)
                self._last = line  # at once: an error in the next line must not make it count twice
        self._read_at = time.monotonic()

    @staticmethod
    def _stamp(line: bytes) -> tuple[datetime | None, str]:
        """Docker's time stamp and the rest of the line."""
        stamp, _, text = line.decode("utf-8", "replace").partition(" ")
        try:
            return datetime.fromisoformat(stamp), text
        except ValueError:
            if line.startswith(b"Error grabbing logs"):  # an error after the answer has begun
                raise OutputUnreadable("Docker stopped with an error while reading it") from None
            return None, text
