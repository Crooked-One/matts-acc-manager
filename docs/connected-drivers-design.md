# Connected Drivers shows who is really online: technical design

Status: **approved** by the user on 2026-12-25. Written against commit `5e69d7a` on 2026-12-25. Covers [#51](https://github.com/Crooked-One/matts-acc-manager/issues/51) only.

Specification: [connected-drivers-ux.md](connected-drivers-ux.md) at commit `9250384`, approved. "UX 5.1" means its section 5.1; UX-1 to UX-18 and R1 to R13 are its requirements and its list of what must not change. Test plan: `connected-drivers-test-plan.md`, written after approval.

## 1. Summary

The app reads the output of the game container through the Docker socket it already uses, and builds the list of drivers from the server's own reports. While the Dashboard is on screen, the page asks for the list every 5 seconds. The panel, Clients Online and the two status lines are drawn from that one answer, so they cannot contradict each other.

**How the app knows that `--tty` is missing (UX-6):** Docker says so. `Config.Tty` is part of the container details that the app already requests for the status line. It is looked at on every update, so the setup text goes by itself.

**What never happens:** the entry list decides who is listed; the app changes or restarts the game container by itself; names or Steam IDs are written to a file or a log; an update leaves the page.

**Out of scope:** UX section 11.

## 2. Decisions

All by design. The user's decisions are in the UX document.

| Topic | Decision | Alternative, and why not |
| --- | --- | --- |
| Source | The container's output, only with a TTY | `server.log`: minutes late, tested on the real server |
| How it is read | A short request for the last 500 lines at each update, continued from the newest line already read | **One connection that stays open** (`follow`): a little sooner and less work per update, but it must be started, stopped, noticed when dead and renewed after restarts. **`since` = the last time read:** Docker then reads its file from the start each time, and lines are lost when the clock is set back |
| First reading | Everything since the container started, once | Only the end: drivers who joined hours ago would be missing (UX-3) |
| When nobody looks | Nothing is read | Reading all the time would keep names through a deleted log, at a cost for everybody |
| Where a name ends | At the last fitting place among the lines that arrived within 1 second (4.3) | The first fitting place, or one line at a time: a name with a line break, or one that contains the ID, could then forge reports |
| What counts as a report | Only a row that begins with the console's mark for a new line (4.3) | The text alone: a line break in a chat text, or in a name that is printed again, makes a row that looks the same as a report. Ignoring reports that equal a part of somebody's name also hides the real ones, so that people who left stay listed |
| Rows that stay doubtful | A leave counts if the server's next number is lower than the known joins and leaves explain; a number counts if it is the one they lead to | Always believing them lets a name remove others; never believing them keeps people who left |
| Route | A new one, `/api/live/drivers`, with the container's status in it | In `/api/live`: a slow Docker would hold up the whole Dashboard (R6) |
| Steam IDs | Not sent to the page | They are not shown (Q3), so nothing needs them |
| Time limits | Docker 8 s, the app's answer 9 s, the page 12 s | The 15 s of the status route: the page would say "ACC Manager does not answer" when it is Docker that does not |
| Age of an answer | Counted from its arrival. One that comes more than 12 s after its request is dropped, and the page asks again | Counting from the request: an answer that takes 8 s would leave only 7 s for the next one, and a slow Docker would make the list flicker. Without the 12 s, an answer that waited while the computer slept would show an old list as new (UX-9) |
| 401 in an update that no click asked for | `api(path, { stay: true })` only fails. Also for auto-refresh | Leaving `api()` as it is: with auto-refresh ticked, the page would still jump and lose unsaved changes (UX-14) |
| `clients_online` in `/api/live` and `/api/live/log` | Stays, not used by the page any more | Removing it: could break scripts, gains nothing |
| Unraid template | Three descriptions change (4.6). No version, no entry under Changes | Leaving it: it says the socket is for the buttons only, and somebody who leaves it out would not know what is missing |

## 3. What the systems do

Read on 2026-12-25, in the source where the documentation is silent.

| Fact | Source |
| --- | --- |
| `GET /containers/{id}/json` has `Config.Tty` ("Attach standard streams to a TTY"), `Id`, `State.Status` and `State.StartedAt` ("when this container was last started") | [Docker API 1.47](https://docs.docker.com/reference/api/engine/version/v1.47/) |
| `GET /containers/{id}/logs`: with a TTY the stream is raw, without one it is multiplexed with 8-byte headers. `since` is documented in whole seconds, `tail` as a number of lines or `all` | The same, `ContainerLogs` and `ContainerAttach` |
| `timestamps` puts the time and a space before **each row that ends in a line feed**. A line that the console cuts is several rows, each with its own time, microseconds apart | [moby 27.5.1, `write_log_stream.go`](https://github.com/moby/moby/blob/v27.5.1/api/server/httputils/write_log_stream.go), [`copier.go`](https://github.com/moby/moby/blob/v27.5.1/daemon/logger/copier.go) |
| `tail` searches backwards from the end. `since` alone reads from the beginning, and stops filtering at the first line that is new enough | [`logfile.go`](https://github.com/moby/moby/blob/v27.5.1/daemon/logger/loggerutils/logfile.go) |
| After a restart the old output is still there, before the new one. A container that is created again has a new ID and no old output | `StartedAt` and `Id` above; the log belongs to the container |
| Docker keeps all output by default. With `max-size`, `max-file` is 1 unless set, and then the only file is emptied when it is full | [json-file driver](https://docs.docker.com/engine/logging/drivers/json-file/), `rotate()` in `logfile.go` |
| A log driver that cannot be read gives HTTP 501. An error after the answer has begun comes as a line "Error grabbing logs: …" | [`logger.go`](https://github.com/moby/moby/blob/v27.5.1/daemon/logger/logger.go), `write_log_stream.go` |
| WINE's console is 80 wide if the TTY has no size. A line that is too long goes on in the next row after a real line break, also within a word | [WINE 9.0, `conhost.c`](https://github.com/wine-mirror/wine/blob/wine-9.0/programs/conhost/conhost.c): `wmain`, `write_char`, `set_tty_cursor`; the same in 10.0. **Real output** |
| Each time the game prints something, the console first hides the cursor (`ESC[?25l`) and afterwards shows it (`ESC[?25h`, at the end of the row, at the beginning of the next one or in a row of its own). So `ESC[?25l`, alone or after `ESC[?25h`, begins every line. **Rows in the middle of a line do not have it**, whether they come from the cut or from a line break in the text | `update_output`, `tty_sync`. **Real output:** each of the 31 lines in it that went through the console begins so, and none of the 3 rows that go on |
| Instead of 4 or more spaces at the end of a row it sends `ESC[K` | `update_output`. **Real output** |
| Rows end in `\r\r\n`, and in `\r\n` if they did not go through the console | **Real output** |
| WINE's own messages do not go through the console. They have no codes, are not cut, can be longer than 80, and stand directly before "Server starting with version" | **Real output** |
| Codes in a name (`ESC`) are passed on as they are. A carriage return writes over the beginning of the row | `update_output`, `write_console` |
| A line of **exactly** 80 characters is followed directly by the next line, without an empty row | `write_console` |
| A name can contain a line break, and then the server prints one | [accweb#270](https://github.com/assetto-corsa-web/accweb/issues/270) |
| Names are printed again in chat lines, `CHAT <name>: <text>` | [accweb's log parser](https://github.com/assetto-corsa-web/accweb/blob/master/internal/pkg/server_manager/events/logparser/logparser.go) |

"Real output" is a part of the output of a real server (version 256), from the start to the middle of a join: [game_output.txt](qa_fixtures/game_output.txt), with invented names and IDs. Later the same server also showed the rows of "Sent handshake response", "Removing dead connection" and "client(s) online"; they are in `test_online.py` (`REAL_ROWS`). The time stamps of the rows of one line are less than 1 ms apart in it.

**Where sources disagree:** the API reference says that reading the output works only with the `json-file` and `journald` drivers. [Docker's page on dual logging](https://docs.docker.com/engine/logging/dual-logging/) says that others work too, through a copy that Docker keeps. The design does not depend on it: it tries, and any refusal is state 7.

**Not known:** which WINE version the container has. The raw rows of chat, of "Recognized reconnect" and of "Tcp message count"; only their text has been seen. The lines of a refused connection, a reconnect and a driver swap (7).

## 4. Backend

Apply with `python3 docs/qa_run.py apply docs/connected-drivers-design.md`. It covers all the code blocks in this document, the page and the README too.

### 4.1 The answer

`GET /api/live/drivers`, only with a session (the middleware covers every `/api/` path). Always 200 with a session.

```json
{"state": "online", "docker": {"ok": true, "container": "…", "status": "running", "running": true},
 "clients": 2, "drivers": [{"name": "Jane Doe", "raceNumber": 64, "carModel": 36}]}
```

| `state` | When, in this order | State in UX 5.1 |
| --- | --- | --- |
| `unreachable` | Docker gave no container details. The reason is in `docker.error` | 4 |
| `stopped` | The status is any word but `running`, so also `paused` and `restarting` | 5 |
| `no-tty` | `Config.Tty` is not `true` | 6 |
| `unreadable` | The output cannot be read, or its beginning is gone and nothing in it gives the number. The reason goes to the container log, once and not at every update | 7 |
| `checking` | The reading takes more than 9 seconds. It goes on, and the next request joins it | 1 |
| `online` | Otherwise | 8, 9 |

- `docker` is what `/api/docker/status` answers. `clients` and `drivers` are only in `online`. `clients` is never less than the number of drivers; the page shows the difference as connections without a name.
- `name` is cleaned: line breaks and invisible characters are spaces, and it can be empty. `raceNumber` can be `null`.
- The container details also hold the container's environment. They must not leave the app.
- States 2 and 3 are found by the page.

### 4.2 Reading the output

- **The run** is the container's ID and `StartedAt`. When either changes, the app forgets everything and reads all output since the start. Output of the run before is skipped (UX-4). "Server starting with version" also empties the list, for a game that starts again inside its container.
- **After that** it asks for the last 500 lines, finds the newest line it knows and goes on from there. If that line is not among them, it asks for 20,000, then for everything again.
- **When Docker has deleted the old output,** the list survives if the last reading was at most 30 seconds ago. If the server then counts fewer clients than there are names, somebody left unnoticed: all names go, and the connections stay in the number. After a longer pause, or a restart of ACC Manager, only drivers who join later have names, as UX-3 allows. The number then comes from the next "client(s) online", or until then from the frequent "Tcp message count (n clients)".
- **No start line yet:** if there is no output, or it begins within 2 minutes of the container's start, the server is starting and the number is 0.
- **Work:** with invented output, a first reading of 100,000 lines took 0.3 s and of a million 3 s, without holding up other requests. It is processed as it arrives and not kept. What has been read is noted line by line, so an error in the middle makes nothing count twice. An update after that moved about 45 KB from Docker and took about 10 ms. Browsers that ask at the same moment share one reading.

### 4.3 From lines to drivers

A driver is listed at "Sent handshake response", with the name and model of "New connection request" and the race number of "Creating new car connection" or "Recognized reconnect". They go at "Removing dead connection", at 0 clients, when their connection number is used again, or when the same Steam ID joins again.

**The name.** Before the name, the server prints "Located entryListId … for connection 0 S…", which has the ID. From there on, the rows of one second are held back. The name ends at the last " S… on car model n" with that ID that ends a row. Everything before it belongs to the name, whatever it looks like. This also puts names and IDs back together that were cut. If the output ends within that second, the app reads once more after 0.3 s, so that half a line is never taken for a whole one.

**Other lines.** All reports that count are shorter than 80 characters and stand at the beginning of a row. How far a row is trusted depends on the mark of the console for a new line (3):

| Row | Trusted |
| --- | --- |
| With the mark | Yes. Exceptions, which are doubtful: it follows a full row, or it equals a report in the name of somebody who is connected **and** that copy can have the mark too. That needs a carriage return or codes in the name, or a copy that follows a full row. "Sent handshake response" and the line with the race number are never doubtful |
| Without the mark | No. It is the rest of a line that was cut, or follows a line break in a name or in a chat text. All reports of the real server that have been seen have the mark (7) |
| As long as no row had a mark | By the text alone: yes, unless it follows a full row or equals a report in such a name. Then it is doubtful |

- **A full row** has room for nothing more: 80 characters, counting codes that can come from a name. A row with **more** text than 80 is one of WINE's own messages. It is complete, and the next row begins a new line.
- **A doubtful leave** is remembered until the next number. It counts if more connections are missing than were reported for certain, so also while somebody without a name is online.
- **A handshake and a race number** with the mark always count. A false one cannot remove or change anybody in the list: a handshake only lists somebody who is connected and has sent their name, and the real line with the number follows directly before it. Doubting them would let a driver hide the next one who joins, with that driver's exact line in their own name and no control characters.
- **A doubtful number** counts if it is what the last number, the new connections and the certain leaves lead to. Any other doubtful report is ignored.

**What remains possible:**

- Somebody with a carriage return or codes in their name can keep one other driver, whose exact leave line is in that name, listed until the next number that is certain. The list then settles by itself.
- If the carriage return or the codes also damage the end of the line, so that the ID and the car are not found, the parts of that name count as reports. They can then remove others from the list.
- A chat **text** with a carriage return or codes can put the mark before a false report, and nothing tells it from a real one. A line break alone cannot. Whether the game lets any of these into a chat text is not known.
- Somebody whose name has at least 160 characters can hide the next driver who joins, if it holds the exact "Located entryListId" line of that driver, with their Steam ID, and the beginning of their "New connection request", both where the console cuts the row.
- If Docker has deleted the beginning of the output, rows before the first mark are judged by their text alone.
- With codes in the name they can hide their own row. They are then a connection without a name.
- In an output without marks, which WINE's console does not make, a real leave **and** its number that both stand in a name are missed until the next certain number, and codes in a name can remove somebody else's row or keep the list from changing.

```python file=app/online.py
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
    def __init__(self, docker: DockerCtl) -> None:
        self.docker = docker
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

    async def look(self) -> dict[str, Any]:
        """The answer for the page. Requests at the same time share one reading."""
        task = self._task
        if task is None or task.done() or task.get_loop() is not asyncio.get_running_loop():
            self._status = {}
            task = self._task = asyncio.create_task(self._look())
        # A long output takes a while the first time. The reading goes on when this stops waiting.
        done, _ = await asyncio.wait({task}, timeout=ANSWER_SECONDS)
        return task.result() if done else {"state": "checking", "docker": self._status}

    async def _look(self) -> dict[str, Any]:
        status, details = await self.docker.inspect(DOCKER_SECONDS)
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
```

**Traps:**

- The mark is looked for in the row as it came, before the codes are taken out.
- The patterns have no `$` at the end: a copy of a name in chat is followed by more text, and must still equal what was found in the name.
- The Docker lines have no "1000: " in front, unlike `server.log`. A pattern for one does not fit the other.
- `aiter_bytes()` can cut a line, or a character, anywhere. Lines are split as bytes and decoded afterwards.
- A task belongs to the event loop it was made in. Test clients make a new loop for each request, hence the check in `look()`.
- The text of an unexpected error can contain a name. Only its type is logged.
- A name that contains another player's ID, or a whole false join, must be tested with the real end of the line after it.

### 4.4 Docker

```python file=app/docker_ctl.py
<<<<<<<
from pathlib import Path
from typing import Any
=======
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
>>>>>>>
<<<<<<<
class DockerCtl:
=======
class OutputUnreadable(Exception):
    """Why the output of the game container says nothing. For the container log, so without names
    of drivers."""


class DockerCtl:
>>>>>>>
<<<<<<<
    async def status(self) -> dict[str, Any]:
        if not Path(self.socket).exists():
            return self._unavailable(f"docker socket not found at {self.socket}")
        try:
            async with self._client(STATUS_TIMEOUT_SECONDS) as c:
                r = await c.get(f"/containers/{self.container}/json")
                r.raise_for_status()
                d = r.json()
                state = d.get("State", {})
                return {
                    "ok": True,
                    "container": self.container,
                    "status": state.get("Status", "unknown"),
                    "running": state.get("Running", False),
                }
        except httpx.HTTPError as e:
            return {"ok": False, "error": self._explain(e, STATUS_TIMEOUT_SECONDS)}
        except FileNotFoundError:
            return {"ok": False, "error": f"docker socket not found at {self.socket}",
                    "hint": "mount /var/run/docker.sock into the manager container to enable control"}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}
=======
    async def status(self) -> dict[str, Any]:
        return (await self.inspect())[0]

    async def inspect(self, timeout: int = STATUS_TIMEOUT_SECONDS) -> tuple[dict[str, Any], dict[str, Any]]:
        """The status for the page, and all that Docker says about the container. The second one
        holds the container's environment, so it must not leave the app."""
        if not Path(self.socket).exists():
            return self._unavailable(f"docker socket not found at {self.socket}"), {}
        try:
            async with self._client(timeout) as c:
                r = await c.get(f"/containers/{self.container}/json")
                r.raise_for_status()
                d = r.json()
                state = d.get("State", {})
                return {
                    "ok": True,
                    "container": self.container,
                    "status": state.get("Status", "unknown"),
                    "running": state.get("Running", False),
                }, d
        except httpx.HTTPError as e:
            return {"ok": False, "error": self._explain(e, timeout)}, {}
        except FileNotFoundError:
            return {"ok": False, "error": f"docker socket not found at {self.socket}",
                    "hint": "mount /var/run/docker.sock into the manager container to enable control"}, {}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}, {}

    async def output(self, *, since: int = 0, tail: int | None = None) -> AsyncIterator[list[bytes]]:
        """What the container has printed, a batch of whole lines at a time. Each line begins with
        Docker's time stamp. Only for a container with a TTY: without one, Docker mixes binary
        headers into it."""
        params = {"stdout": 1, "stderr": 1, "timestamps": 1, "since": since, "tail": tail or "all"}
        try:
            async with self._client(OUTPUT_TIMEOUT_SECONDS) as c:
                async with c.stream("GET", f"/containers/{self.container}/logs", params=params) as r:
                    if r.is_error:
                        await r.aread()
                        r.raise_for_status()
                    rest = b""
                    async for chunk in r.aiter_bytes():
                        *lines, rest = (rest + chunk).split(b"\n")
                        if lines:
                            yield lines
        except httpx.HTTPError as e:
            raise OutputUnreadable(self._explain(e, OUTPUT_TIMEOUT_SECONDS)) from e
>>>>>>>
<<<<<<<
STATUS_TIMEOUT_SECONDS = 15
=======
STATUS_TIMEOUT_SECONDS = 15
OUTPUT_TIMEOUT_SECONDS = 8  # without any new data
>>>>>>>
```

### 4.5 Route

```python file=app/main.py
<<<<<<<
from .live_store import LiveStore
from .preset_store import PresetStore, slugify
=======
from .live_store import LiveStore
from .online import WhoIsOnline
from .preset_store import PresetStore, slugify
>>>>>>>
<<<<<<<
docker = DockerCtl()
=======
docker = DockerCtl()
online = WhoIsOnline(docker)
>>>>>>>
<<<<<<<
@app.get("/api/live/log")
=======
@app.get("/api/live/drivers")
async def live_drivers():
    """Who is online, from the output of the game container. See WhoIsOnline.look()."""
    return await online.look()


@app.get("/api/live/log")
>>>>>>>
```

```text file=CLAUDE.md
<<<<<<<
| `app/docker_ctl.py` | Start, stop and restart the game container |
=======
| `app/docker_ctl.py` | Start, stop and restart the game container; its state and its output |
| `app/online.py` | Who is online, read from the output of the game container |
>>>>>>>
```

### 4.6 README and Unraid template

The setup steps have the same words as the app (UX 5.6). The section comes right after the first steps, so that installing leads to it.

```text file=README.md
<<<<<<<
  `results/*.json`. Shows track, sessions, clients online, a parsed activity
  feed, health chips and recent results — with optional auto-refresh.
=======
  `results/*.json`. Shows track, sessions, a parsed activity feed, health chips
  and recent results — with optional auto-refresh. The server writes its log in
  blocks, so the activity feed can be minutes behind.
- **Connected drivers** — who is on the server now, with race number and car, and
  how many clients are online. It keeps itself up to date. This comes from the
  output of the game container, through the Docker socket, and needs `--tty` on
  the **game server's** container, set once: see
  [Show who is online](#show-who-is-online).
>>>>>>>
<<<<<<<
- (Optional) the Docker socket mounted, so the dashboard can start/stop/
  restart the game container for you.
=======
- (Optional) the Docker socket mounted. Without it the app cannot start, stop or
  restart the game container, and cannot show who is online. Everything else
  works.
- (Optional) a TTY for the game server's container, to show who is online: see
  [Show who is online](#show-who-is-online).
>>>>>>>
<<<<<<<
   | Docker socket | `/var/run/docker.sock` — keep the default to enable the start/stop/restart buttons |
=======
   | Docker socket | `/var/run/docker.sock` — keep the default to enable the start/stop/restart buttons and to show who is online |
>>>>>>>
<<<<<<<
5. Click **Apply**. Unraid pulls `ghcr.io/matthewaasi/acc-manager:latest` and
   starts the container.
=======
5. Click **Apply**. Unraid pulls `ghcr.io/matthewaasi/acc-manager:latest` and
   starts the container.

6. **Set up the game server's container** once, so that the app can
   [show who is online](#show-who-is-online).
>>>>>>>
<<<<<<<
  - `ACC_DOCKER_CONTAINER` = `AssettoCorsaCompetizione` (your game container's name)
=======
  - `ACC_DOCKER_CONTAINER` = `AssettoCorsaCompetizione` (your game container's name)

Then set up the game server's container once, so that the app can
[show who is online](#show-who-is-online).
>>>>>>>
<<<<<<<
## First steps after installing
=======
This is the container of ACC Manager. The container of the game server needs a
setting too, so that the app can [show who is online](#show-who-is-online).

## First steps after installing
>>>>>>>
<<<<<<<
5. Once things are configured the way you like, save a **Preset** so you can
   roll back later.
=======
5. Set up the **game server's** container so that the dashboard can show who is
   online. The steps are in the next section.
6. Once things are configured the way you like, save a **Preset** so you can
   roll back later.

### Show who is online

The game server reports joins and leaves minutes late until its container gets
one extra setting, a TTY. Add it once, to the container of the **game server**,
not to the container of ACC Manager. ACC Manager also needs the Docker socket.

⚠ Do this while nobody is racing. It disconnects everyone who is on the server.

**Unraid**

1. On the Docker tab, click the icon of the game container and choose Edit.
2. Switch on Advanced View at the top right.
3. In Extra Parameters, add `--tty`. Keep what is already there, with a space in between.
4. Click Apply.

**Docker Compose**

1. Add `tty: true` to the service of the game server.
2. Run `docker compose up -d`.

**docker run**

1. Remove the game container. The folder it shares with this app stays.
2. Create it again with the same command plus `--tty`.

**Another tool**

Switch on the container option called TTY, then let the tool create the container again.

Restart Server in this app is not enough, because a restart keeps the old
container settings. Once the game server runs with the new setting, the
**Connected drivers** panel shows the drivers by itself.
>>>>>>>
<<<<<<<
- **"The app could not tell that this request came from its own page"** — reload the
=======
- **"The app cannot show who is online yet"** — the game server's container runs
  without a TTY. Add `--tty` to it as in [Show who is online](#show-who-is-online).
  Adding it to the container of ACC Manager, or only restarting the game server,
  does not help.
- **"The app could not tell that this request came from its own page"** — reload the
>>>>>>>
<<<<<<<
| `ACC_DOCKER_CONTAINER` | `AssettoCorsaCompetizione` | Game container name to control. |
=======
| `ACC_DOCKER_CONTAINER` | `AssettoCorsaCompetizione` | Game container name, to control it and to read who is online. |
>>>>>>>
<<<<<<<
  HTTP API; the dashboard reads the snapshots, log and results the server
=======
  HTTP API. Who is online comes from the output of the game container, because
  the log is minutes late. For everything else the dashboard reads the snapshots,
  log and results the server
>>>>>>>
```

The template says what the socket is for, in the places where somebody decides whether to mount it.

```xml file=unraid/acc-server-manager.xml
<<<<<<<
  <Description>Matt's ACC Manager (v0.3.2): full web GUI for managing an Assetto Corsa Competizione dedicated server — built-in sign-in (first sign-in with admin/admin, then you choose your own password), form-driven editors for server identity, network, race weekend (with session builder), race rules, assists, entry list and BoP, plus presets, results history and file-based live monitoring (track, sessions, clients online, server log). Can start/stop/restart the game container via the Docker socket. Config files are written as UTF-16LE with BOM as Kunos requires, with automatic backups before each save.</Description>
=======
  <Description>Matt's ACC Manager (v0.3.2): full web GUI for managing an Assetto Corsa Competizione dedicated server — built-in sign-in (first sign-in with admin/admin, then you choose your own password), form-driven editors for server identity, network, race weekend (with session builder), race rules, assists, entry list and BoP, plus presets, results history and live monitoring (track, sessions, connected drivers, server log). Can start/stop/restart the game container and show who is online via the Docker socket; showing who is online also needs --tty in the Extra Parameters of the game server's container. Config files are written as UTF-16LE with BOM as Kunos requires, with automatic backups before each save.</Description>
>>>>>>>
<<<<<<<
  <Config Name="Docker socket" Target="/var/run/docker.sock" Default="/var/run/docker.sock" Mode="rw" Description="Required for the start/stop/restart buttons on the dashboard." Type="Path" Display="always" Required="false" Mask="false">/var/run/docker.sock</Config>
=======
  <Config Name="Docker socket" Target="/var/run/docker.sock" Default="/var/run/docker.sock" Mode="rw" Description="Required for the start/stop/restart buttons and for showing who is online on the dashboard. To show who is online, the game server's container also needs --tty in its Extra Parameters." Type="Path" Display="always" Required="false" Mask="false">/var/run/docker.sock</Config>
>>>>>>>
<<<<<<<
  <Config Name="Game container name" Target="ACC_DOCKER_CONTAINER" Default="AssettoCorsaCompetizione" Mode="" Description="Name of the ACC game container to control." Type="Variable" Display="always" Required="false" Mask="false">AssettoCorsaCompetizione</Config>
=======
  <Config Name="Game container name" Target="ACC_DOCKER_CONTAINER" Default="AssettoCorsaCompetizione" Mode="" Description="Name of the ACC game container to control and to read who is online from." Type="Variable" Display="always" Required="false" Mask="false">AssettoCorsaCompetizione</Config>
>>>>>>>
```

## 5. Frontend

### 5.1 What is shown when

`whoNow()` takes the first that applies:

| # | Situation | Shown |
| --- | --- | --- |
| 1 | The browser tab is hidden | Checking. Nobody sees it, and so no old list can flash up on return. The setup steps stay |
| 2 | The last answer was 401 | Signed out, at once |
| 3 | A **good** answer (`online`, `stopped`, `no-tty`) that is less than 15 s old | That answer |
| 4 | A later answer that is not good, or none | Its state: `unreachable`, `unreadable`, `checking` or no answer |
| 5 | On screen for less than 15 s | Checking |
| 6 | Otherwise | No answer |

- `whoTick()` runs every second. While the Dashboard is on screen it asks if the last request is 5 s old, and removes an answer that has become too old. A request without an answer is given up after 12 s, and an answer that comes later than that is dropped, for example after the computer has slept.
- `resumeWho()` runs when the Dashboard or the browser tab comes back. It drops what is older than 15 s, draws before the browser does, and asks at once.
- **The setup text is the exception on return:** it stays until the first answer, also after more than 15 s. It holds no list and no number, and somebody who comes back from Unraid must find the steps open and where they were (UX 5.3). UX 5.1 would show "Checking" for a moment.
- `loadDockerStatus()` keeps its name and its callers. On the Dashboard it only asks for a new common answer. On other tabs it works as today.

### 5.2 Drawing

- Each part is drawn only when what it shows has changed, so marked text stays marked and the steps stay open.
- Clients Online is one element that lives as long as the page. `loadDashboard()` puts it between the other cards, so auto-refresh cannot show another number. When `/api/live` fails, it stays beside the error.
- If the focus is on Show Setup Steps or Sign In and the button goes, the heading gets the focus, without scrolling.
- The line about connections is not part of the list, so a screen reader counts only drivers.
- A paused or restarting container has a red dot and "server stopped" in the sidebar, on every tab. Today it says "server running", next to "paused".

| Status lines | Game container | Sidebar |
| --- | --- | --- |
| Docker answered, or gave a reason | As today | As today |
| Checking | checking… | checking… |
| No answer, with an error | ⚠ and the error, as today | ⚠ status unavailable, as today |
| Signed out, or no answer and no error | status unknown | status unknown |

```js file=app/static/app.js
<<<<<<<
  if (r.status === 401) { window.location.href = "/login"; throw Object.assign(new Error("Not authenticated"), { status: 401 }); }
=======
  if (r.status === 401) {
    if (!opts.stay) window.location.href = "/login";
    throw Object.assign(new Error("Not authenticated"), { status: 401 });
  }
>>>>>>>
<<<<<<<
/* `withVersion`: answer { body, version }, for a config file.
=======
/* `withVersion`: answer { body, version }, for a config file.
   `opts.stay`: for a request that no click asked for. Without a session it only fails: leaving the
   page by itself would discard unsaved changes in the other tabs.
>>>>>>>
<<<<<<<
  if (location.hash.replace("#", "") !== id) location.hash = id;
=======
  if (location.hash.replace("#", "") !== id) location.hash = id;
  if (id === "dashboard") resumeWho();
>>>>>>>
<<<<<<<
    const live = await api("/api/live");
=======
    const live = await api("/api/live", { stay: true });
>>>>>>>
<<<<<<<
      liveCard("Clients Online", live.clients_online != null ? String(live.clients_online) : "—", "from server log"),
=======
      whoCard,
>>>>>>>
<<<<<<<
    renderClients(live);

    // recent results shortcuts
    try {
      const { results } = await api("/api/live/results");
=======

    // recent results shortcuts
    try {
      const { results } = await api("/api/live/results", { stay: true });
>>>>>>>
<<<<<<<
    $("#live-cards").innerHTML = `<div class="card">⚠ ${e.message}</div>`;
  }
=======
    // Signed out: the panel says so, and the rest stays as it was.
    if (e.status !== 401) $("#live-cards").replaceChildren(el("div", { class: "card" }, "⚠ " + e.message), whoCard);
  }
>>>>>>>
<<<<<<<
    const { lines } = await api("/api/activity?lines=15");
=======
    const { lines } = await api("/api/activity?lines=15", { stay: true });
>>>>>>>
<<<<<<<
  } catch (e) {
    box.textContent = "⚠ " + e.message;
    box.className = "muted";
  }
}

function liveCard(label, value, sub) {
=======
  } catch (e) {
    if (e.status === 401) return;
    box.textContent = "⚠ " + e.message;
    box.className = "muted";
  }
}

function liveCard(label, value, sub) {
>>>>>>>
<<<<<<<
/* Connected drivers — the server writes who is connected into its live
   entry list snapshot (cfg/current/entrylist.txt); the online count comes
   from the server log. One row per driver, grouped by car slot. */
function renderClients(live) {
  const box = $("#clients-list");
  const note = $("#clients-note");
  if (!box) return;
  const entries = live.current?.entrylist?.entries || [];
  const online = live.clients_online;
  if (note) note.textContent = online != null ? `${online} client(s) online per server log` : "";

  const rows = [];
  for (const e of entries) {
    const drivers = Array.isArray(e.drivers) && e.drivers.length ? e.drivers : [null];
    for (const d of drivers) rows.push({ entry: e, driver: d });
  }

  box.innerHTML = "";
  if (!rows.length) {
    box.className = "muted";
    box.textContent = online
      ? `${online} client(s) online, but the server hasn't written driver details to its live entry list yet.`
      : "No drivers connected yet — they appear here as clients join (live entry list).";
    return;
  }
  box.className = "";
  const catName = (n) => (DRIVER_CATEGORIES.find(([v]) => v === listValue(DRIVER_CATEGORIES, n)) || [])[1];
  const carName = (n) => (CARS.find(([v]) => v === listValue(CARS, n)) || [])[1] || `Car ${notInList(n, true)}`;
  for (const { entry, driver } of rows) {
    const row = el("div", { class: "client-row" });
    if (driver) {
      const name = [driver.firstName, driver.lastName].filter(Boolean).join(" ")
        || driver.shortName
        || (driver.playerID ? `Driver ${driver.playerID}` : "Unnamed driver");
      row.appendChild(el("span", { class: "client-name" }, name));
      const cat = catName(driver.driverCategory);
      if (cat) row.appendChild(el("span", { class: "chip cat-" + cat.toLowerCase() }, cat));
    } else {
      row.appendChild(el("span", { class: "client-name muted" }, "Open car slot"));
    }
    if (entry.raceNumber != null && Number(entry.raceNumber) > 0) {
      row.appendChild(el("span", { class: "chip" }, `#${entry.raceNumber}`));
    }
    if (entry.forcedCarModel != null && Number(entry.forcedCarModel) >= 0) {
      row.appendChild(el("span", { class: "chip" }, carName(entry.forcedCarModel)));
    }
    if (entry.isServerAdmin === 1) {
      row.appendChild(el("span", { class: "chip cat-platinum" }, "admin"));
    }
    box.appendChild(row);
  }
}
=======
/* ---------- who is online: Connected drivers, Clients Online and the two status lines ----------
   All four are drawn from one answer of /api/live/drivers, so they cannot contradict each other.
   The names come from the output of the game container. The entry list has no part in it: it says
   who has a reserved place, not who is there. */
const WHO_EVERY = 5000;     // ms between requests while the Dashboard is on screen
const WHO_GOOD_FOR = 15000; // an answer older than this is not shown
const WHO_GIVE_UP = 12000;  // then the next request does not wait for this one
const who = {
  good: null, goodAt: 0,  // the last answer that says who is online, or that the server is off or needs the setting
  bad: null,              // a later answer that does not, or that there was none
  signedOut: false,
  since: Date.now(),      // when the Dashboard came on screen
  asked: 0, waiting: null,
  stepsOpen: false,
  drawn: {}, button: null,
};
const whoCard = liveCard("Clients Online", "…", "checking");
/* Not Date.now() - t alone: a clock that is set back must not keep an old answer alive. */
const within = (t, ms) => Math.abs(Date.now() - t) < ms;
const dashboardShown = () => !document.hidden && $("#tab-dashboard").classList.contains("active");

const WHO_TEXTS = {
  checking: ["Checking who is online…", "…", "checking"],
  "signed-out": ["You are signed out. Sign in again and this page carries on, with your unsaved changes.", "—", "unknown"],
  "no-answer": ["ACC Manager does not answer, so this page cannot tell who is online. Trying again…", "—", "unknown"],
  unreachable: ["The app cannot tell who is online, because it cannot reach the game container. The reason is under Game container above.", "—", "unknown"],
  stopped: ["The server is not running.", "0", "server not running"],
  "no-tty": ["The app cannot show who is online yet. The game server reports joins and leaves minutes late until its container gets one extra setting.", "—", "setup needed, see Connected drivers"],
  unreadable: ["The app cannot tell who is online, because it cannot read the game container's output. The reason is in the container log of ACC Manager.", "—", "unknown"],
};

/* What is true now. The first rule that applies counts. */
function whoNow() {
  // While nobody can see the page, it holds no list and no number, so none can flash up on return.
  if (document.hidden && who.good && who.good.state !== "no-tty") return { state: "checking" };
  if (who.signedOut) return { state: "signed-out" };
  if (who.good && within(who.goodAt, WHO_GOOD_FOR)) return who.good;
  if (who.bad) return who.bad;
  return { state: within(who.since, WHO_GOOD_FOR) ? "checking" : "no-answer" };
}

async function askWho() {
  if (who.waiting && within(who.asked, WHO_GIVE_UP)) return;
  const mine = who.waiting = {};
  who.asked = Date.now();
  let answer;
  try {
    answer = await api("/api/live/drivers", { stay: true });
    if (answer?.state !== "online" && !WHO_TEXTS[answer?.state]) throw new Error("The server's reply could not be read");
  } catch (e) {
    answer = { state: e.status === 401 ? "signed-out" : "no-answer", error: e.message };
  }
  if (who.waiting !== mine) return; // a newer request has taken over
  who.waiting = null;
  if (!within(who.asked, WHO_GIVE_UP)) return askWho(); // the computer slept: the answer can be hours old
  who.signedOut = answer.state === "signed-out";
  if (["online", "stopped", "no-tty"].includes(answer.state)) {
    Object.assign(who, { good: answer, goodAt: Date.now(), bad: null });
    if (answer.state === "online") who.stepsOpen = false; // the setting is there
  } else if (who.signedOut) Object.assign(who, { good: null, bad: null });
  else who.bad = answer;
  drawWho();
}

/* The Dashboard, or the browser tab with it, comes on screen. */
function resumeWho() {
  who.since = Date.now();
  if (who.good?.state === "no-tty") who.goodAt = who.since; // no list, and the steps may be open
  if (!within(who.goodAt, WHO_GOOD_FOR)) who.good = null;
  if (!within(who.asked, WHO_GOOD_FOR)) Object.assign(who, { bad: null, signedOut: false });
  drawWho();
  askWho();
}

function whoTick() {
  if (!dashboardShown()) return;
  if (!within(who.asked, WHO_EVERY)) askWho();
  drawWho(); // an old answer goes, also when no new one comes
}

/* Changes only what differs from what is there, so that marked text stays marked. */
function drawWho() {
  const now = whoNow();
  const draw = (part, key, how) => {
    if (who.drawn[part] === (key = JSON.stringify(key))) return;
    who.drawn[part] = key;
    how();
  };
  const [, number, below] = WHO_TEXTS[now.state] || ["", String(now.clients), "live"];
  draw("card", [number, below], () => {
    whoCard.querySelector(".value").textContent = number;
    whoCard.querySelector(".sub").textContent = below;
  });
  draw("panel", [now.state, now.clients, now.drivers], () => drawWhoPanel(now));
  if (dashboardShown()) draw("lines", [now.state, now.docker, now.error], () => drawDockerStatus(now));
}

function drawWhoPanel(now) {
  const box = $("#clients-list");
  const hadFocus = who.button && document.activeElement === who.button;
  who.button = null;
  const text = WHO_TEXTS[now.state]?.[0];
  if (now.state === "no-tty") box.replaceChildren(el("p", { class: "setup-text muted" }, text), ...setupSteps());
  else if (now.state === "signed-out") {
    who.button = el("button", { class: "setup-btn", onclick: () => window.open("/login", "_blank", "noopener") }, "Sign In");
    box.replaceChildren(el("p", { class: "setup-text muted" }, text), who.button);
  } else if (text || !now.clients) box.replaceChildren(el("div", { class: "muted" }, text || "Nobody is on the server."));
  else box.replaceChildren(...driverRows(now));
  if (hadFocus) $("#clients-title").focus({ preventScroll: true });
}

function driverRows({ clients, drivers }) {
  // role: Safari does not take a list without bullets as a list
  const list = el("ul", { class: "clients", role: "list" }, ...drivers.map((d) => {
    const car = (CARS.find(([v]) => v === d.carModel) || [])[1] || `Car model ${d.carModel}`;
    return el("li", { class: "client-row" },
      el("span", { class: "client-name" }, d.name || "Unnamed driver"),
      d.raceNumber > 0 ? el("span", { class: "chip" }, `#${d.raceNumber}`) : null,
      d.carModel >= 0 && d.carModel != null ? el("span", { class: "chip" }, car) : null);
  }));
  const rest = clients - drivers.length;
  const line = `${rest}${drivers.length ? " more" : ""} connection${rest === 1 ? "" : "s"} without a driver name`;
  return [drivers.length ? list : null, rest > 0 ? el("div", { class: "client-row muted" }, line) : null].filter(Boolean);
}

/* The README has the same steps in the same words. */
const SETUP_STEPS = [
  ["Unraid", [
    "On the Docker tab, click the icon of the game container and choose Edit.",
    "Switch on Advanced View at the top right.",
    "In Extra Parameters, add `--tty`. Keep what is already there, with a space in between.",
    "Click Apply."]],
  ["Docker Compose", [
    "Add `tty: true` to the service of the game server.",
    "Run `docker compose up -d`."]],
  ["docker run", [
    "Remove the game container. The folder it shares with this app stays.",
    "Create it again with the same command plus `--tty`."]],
  ["Another tool", "Switch on the container option called TTY, then let the tool create the container again."],
];

function setupSteps() {
  const withCode = (tag, text, attrs = {}) => el(tag, attrs, ...text.split("`").map((t, i) => (i % 2 ? el("code", {}, t) : t)));
  const steps = el("div", { class: "setup-steps", id: "setup-steps" },
    el("p", { class: "dialog-warning" }, "⚠ Do this while nobody is racing. It disconnects everyone who is on the server."),
    ...SETUP_STEPS.flatMap(([title, todo]) => [el("h3", {}, title),
      Array.isArray(todo) ? el("ol", {}, ...todo.map((t) => withCode("li", t))) : withCode("p", todo)]),
    el("p", { class: "muted" }, "Restart Server in this app is not enough, because a restart keeps the old container settings. Once the game server runs with the new setting, this panel shows the drivers by itself."));
  const button = who.button = el("button", { class: "setup-btn", "aria-controls": "setup-steps", onclick: () => show(!who.stepsOpen) });
  const show = (open) => {
    who.stepsOpen = open;
    steps.classList.toggle("hidden", !open);
    button.setAttribute("aria-expanded", String(open));
    button.textContent = open ? "Hide Setup Steps" : "Show Setup Steps";
  };
  show(who.stepsOpen);
  return [button, steps];
}
>>>>>>>
<<<<<<<
async function loadDockerStatus() {
  const box = $("#docker-status");
  const side = $("#sidebar-docker-status");
  try {
    const s = await api("/api/docker/status");
    if (s.ok) {
      box.innerHTML = `<span class="dot ${s.running ? "ok" : "bad"}"></span>${s.container}: <strong>${s.status}</strong>`;
      if (side) side.innerHTML = `<span class="dot ${s.running ? "ok" : "bad"}"></span>server ${s.running ? "running" : "stopped"}`;
    } else {
      box.replaceChildren(el("span", { class: "dot warn" }), `${s.error}${s.hint ? " — " + s.hint : ""}`);
      if (side) side.innerHTML = `<span class="dot warn"></span>status unknown`;
    }
  } catch (e) {
    box.textContent = "⚠ " + e.message;
    if (side) side.textContent = "⚠ status unavailable";
  }
}
=======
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
  if (docker?.ok) {
    // Docker counts a paused or restarting container as running. Nobody can play on it.
    const up = docker.status === "running";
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
  }
}
>>>>>>>
<<<<<<<
$("#log-auto").onchange = (ev) => {
=======
setInterval(whoTick, 1000);
// Before the page is hidden its list goes, and it comes back only if it is still new enough.
document.addEventListener("visibilitychange", () => (dashboardShown() ? resumeWho() : drawWho()));

$("#log-auto").onchange = (ev) => {
>>>>>>>
```

```html file=app/static/index.html
<<<<<<<
        <div class="panel-head"><h2>Connected drivers</h2><span id="clients-note" class="muted" style="font-size:.75rem"></span></div>
        <div id="clients-list" class="muted">waiting for log…</div>
=======
        <div class="panel-head"><h2 id="clients-title" tabindex="-1">Connected drivers</h2></div>
        <div id="clients-list"><div class="muted">Checking who is online…</div></div>
>>>>>>>
<<<<<<<
<h2>Recent activity</h2><span id="health-chips" class="row"></span></div>
=======
<h2>Recent activity</h2><span class="row"><span class="muted" style="font-size:.75rem">can be minutes behind</span><span id="health-chips" class="row"></span></span></div>
>>>>>>>
<<<<<<<
          <label class="auto"><input type="checkbox" id="log-auto"> auto-refresh</label>
=======
          <span class="row"><span class="muted" style="font-size:.75rem">can be minutes behind</span><label class="auto"><input type="checkbox" id="log-auto"> auto-refresh</label></span>
>>>>>>>
```

```css file=app/static/styles.css
<<<<<<<
.client-name { font-weight: 600; }
.chip.cat-bronze { color: #d09a6a; }
.chip.cat-silver { color: #c3ccd4; }
.chip.cat-gold { color: #e3b45c; }
.chip.cat-platinum { color: #eef1f4; }
=======
.client-name { font-weight: 600; min-width: 0; overflow-wrap: anywhere; }
.clients { list-style: none; margin: 0; padding: 0; }
.clients + .client-row { border-top: 1px solid #232b34; }
.setup-text { margin: 0 0 10px; max-width: 760px; line-height: 1.45; }
.setup-steps { margin-top: 14px; max-width: 760px; line-height: 1.5; }
.setup-steps h3 { font-size: .88rem; margin: 14px 0 4px; }
.setup-steps ol { margin: 0; padding-left: 20px; }
.setup-steps li { margin: 3px 0; }
.setup-steps p { margin: 0 0 6px; }
.setup-steps > p:last-child { margin-top: 14px; }
.setup-steps code {
  background: #0b0e11; border: 1px solid var(--border); border-radius: 4px; padding: 1px 5px;
  font-family: Consolas, monospace; overflow-wrap: anywhere;
}
>>>>>>>
<<<<<<<
  .login-card button { min-height: 44px; }
=======
  .login-card button, .setup-btn { min-height: 44px; }
>>>>>>>
```

**Traps:**

- `api()` without `stay` must still lead to the sign-in page, for every click (R11) and for the requests while the page opens.
- `document.hidden` is still false when a tab of the app is left. `dashboardShown()` checks both.
- `Date.now()` and not `performance.now()`: the latter can stand still while a computer sleeps.

## 6. What the tests must prove

**The central check:** the join and the leave of the real server (UX document and issue; 6.1), cut at 80 characters, with a name of about 70 characters, while the entry list has a blank row. After each step the list and the number are right: nobody and 0; the driver and 1; a second driver and 2; a connection without a name and 3; the first one gone and 2; nobody and 0.

### 6.1 Test tools

[qa_container.py](qa_container.py) imitates the game container, its details and its output, for `test_online.py` and for the fake Docker in `docs/qa_server.py`. `console_rows()` there makes the rows of the real output from a line: cut after 80 characters; `ESC[?25l` only at the beginning of a line; `ESC[?25h` after it, in one of three places; `ESC[K` instead of 4 or more spaces at the end of a row; each row `<time with 9 digits>Z <text>\r\r\n`. A test compares it with the rows of the real join and leave. The rows of one line are microseconds apart, separate joins seconds. WINE's own messages end in `\r\n`, are not cut and have no codes.

In `docs/qa_page.js`, `setInterval` only runs in `later(seconds)`, which stops the page's clock and moves it forward. `hide()` hides the page.

The lines of a join, in this order; car number, model and numbers vary:

```
New connection received 184
1 client(s) online
TCPQueue now: 434
New TCP incoming pakSizeMax, 0 => 432
Located entryListId -1 for connection 0 S76561190000000001
New connection request: id 0 Jane Doe S76561190000000001 on car model 36
Creating new car connection: carId 1001, carModel 36, raceNumber #64
Special Rules for carid 1001:
        max_total_driving_time is -1 (from -1), pitCount 0
startingTime is not set?
Starting stint for car 1001 driver 0 at 26205.472400
Updated lobby with 1 drivers
Assigning gridNumber 1 to new carId 1001
Sent handshake response for car 1001 connection 0 with 1250 bytes
```

Of a leave:

```
Client 0 closed the connection (10054)
Removing dead connection 0  (last lastUdpPaketReceived 5262)
Alive connections: 0
car 1001 has no driving connection anymore, will remove it
Updated lobby with 0 drivers
Alive cars: 0
0 client(s) online
No drivers around, resetting session
```

A start begins with "Server starting with version 256" and ends with "Listening to TCP 9201 | UDP 9201".

### 6.2 Behaviours

| # | Behaviour | For |
| --- | --- | --- |
| B1 | The central check. Also with a filled entry list and nobody online: nobody | UX-1, UX-2 |
| B2 | Names of every length from 1 to 130 are complete, with the right number and car. So the cut falls on a space, in the ID, in "on car model" and in the model number | UX-10 |
| B3 | Read after every single line of a join and a leave: no name before the handshake, and never more drivers than `clients` | UX-5, UX-12 |
| B4 | A name with a line break; empty; only spaces; "?? ????"; with HTML; with a zero-width space; with an ID and "on car model 3" in it: one row, as in UX 5.2 | UX-10, R8 |
| B5 | Another driver's name holds a complete leave, "0 client(s) online", a start line, or a false join of the first driver: before, between and after line breaks, after a carriage return, and moved so that it begins a row after 80 characters. The first driver stays as they are, and the second has one row. The same when the name is printed again in a chat line, and when the reports follow a line break in a chat text. A name whose second row begins with the handshake line of its own driver or of the next one, or with the next one's race number, hides nobody. Both then leave normally, in either order, although the real reports are the same as those in the name | UX-11 |
| B6 | A line of exactly 80 characters directly before a leave without "Client … closed": the driver goes. Also while a connection without a name is online | UX-2 |
| B7 | A connection that gets no handshake is only in the number, and goes with "Removing" and the count | UX-12 |
| B8 | The same ID joins on a new connection while the old one is still counted: one row, and one connection without a name | UX-12 |
| B9 | A driver joins, then 100,000 other lines: still listed, also by a new `WhoIsOnline`. The next update asks for 500 lines and not for everything. After 5,000 new lines nothing is missing | UX-3 |
| B10 | Restart with the old output still there and no start line yet: nobody. Created again: nobody. A start line without a restart of the container: nobody, also directly after WINE's messages that are longer than 80 | UX-4 |
| B11 | Old output deleted between two updates: the driver stays. With a new `WhoIsOnline`: a connection without a name | UX-3 |
| B12 | Each `state` of 4.1, and that it changes by itself when the cause goes. `exited`, `created`, `paused`, `restarting` and `dead` are all `stopped` | UX-6, UX-7 |
| B13 | An answer that ends within a name: after the second reading the name is complete | UX-10 |
| B14 | Ten requests at once cause one request for the details and one for the output | 4.2 |
| B15 | The page shows the exact texts of UX 5.1, 5.2 and 5.6 for every state, with the matching card and status lines, for `paused` too | UX-5, UX-7, UX-15 |
| B16 | One and two answers missed: nothing changes. At 15 s: no list, no number. The next good answer brings the list back | UX-8 |
| B17 | Away for 5 s: the list is there at once. Away for more than 15 s: Checking, before any answer. While away: no requests. For another tab of the app and for a hidden page. An answer that comes an hour after its request is not shown, and the page asks again | UX-9, UX-13 |
| B18 | The same answer twice: the same elements are still there. Open steps stay open, with the focus on their button, also through auto-refresh and a return after a minute | UX-13 |
| B19 | A 401 during an update or an auto-refresh: signed out in the panel, no other page, the other cards stay. The next good answer brings the list back. A click on Restart Server without a session still leads to `/login` | UX-14, R11 |
| B20 | The button that has the focus goes: the heading has it. Sign In opens `/login` in a new browser tab | UX-16 |
| B21 | The README has every step of the app in the same words, and the warning; its links to the section work | UX-17 |

**Limits:** 79, 80 and 81 characters in a row; 14.9 and 15 s for the list; 500 and 501 new lines; a race number of 0 and 1; car model -1, 0 and one that is not in the list.

**Failure cases:** no socket; Docker answers 404, 500, 501, or not at all (an answer within 9 s, and the rest of the Dashboard is not held up, R6); "Error grabbing logs" in the middle, also after a join, which then is listed once and without the ID in the name; details that are not as expected. After each: `/api/live`, `/api/docker/status` and the buttons still work, the log has the reason once and no name or ID, and the list returns when the cause is gone.

**Private data:** the answer has no Steam ID and nothing of the container's environment. No file in the data folder and no line in the app's log has a name or an ID (R13). Without a session: 401 (R10).

**In the browser (QA):** the states against the mock-up, at desktop width, 375 px and 320 px with a long name without spaces; buttons of 44 px; keyboard; marked text stays marked over two updates; no scrolling; returning to the browser tab after a minute without seeing the old list.

**Impacted areas:** `test_live.py`; `test_preset_transfer.py` (a test of `docker_ctl.py`); `test_auth.py` and `test_config_rules.py` (they request `/api/live`); a new file for this feature, named in `.github/workflows/docker.yml`. Plans: `track-car-lists` G, `apply-dialog` B to D, `first-sign-in` A, F, G and H, `preset-import-export` D, `stale-save` A.

**Older checks this contradicts:** `track-car-lists-test-plan.md`, group G and step W7. They read the panel's rows from the entry list.

| Check | Correction |
| --- | --- |
| G1, both | With the same entry list and nobody online there are no rows. The names of cars are checked with drivers who are online: an unlisted car is "Car model 99", car 36 is "Ford Mustang GT3", car 0 is "Porsche 991 GT3 R", none and -1 have no car |
| G3 "numbers as text, null and HTML as the car" | Falls away: the server's reports have only numbers. That HTML in a **name** is only text takes its place |
| W7, in the browser | It read a car from the entry list. With Driver1 Test online in car 99: "Car model 99", and nobody else listed |
| G2, and G3 "HTML is only text" | Unchanged |

## 7. For the final check on the real server (UX-18)

**Confirmed on the real server**, with one driver who joined and left: "client(s) online", "Sent handshake response" and "Removing dead connection" begin with `^[[?25l` and end with `^[[?25h^M^M`, as in the fake. The number comes before the handshake at a join, and after "Removing" at a leave. In the sample, all other reports the app reads have the mark too, except the two that are not in it: "Recognized reconnect" and "Tcp message count".

**Still open.** Only the real server can show:

1. The raw rows of a chat line: `docker logs --timestamps --tail 200 <game container> | cat -v`. It should have `^[[?25l` only at its beginning. Names and IDs must be masked before any of it is kept or posted.
2. One driver joins and leaves; the panel shows both within 10 seconds.
3. A restart from the app while the driver is on the server: not running, then nobody.
4. That a leave after a broken connection ends in "Removing dead connection" and a new count.
5. With two people: a reconnect and a driver swap. The panel must list each person once. "Recognized reconnect" should begin with `^[[?25l`; without it, the driver is listed without a race number.
6. What a refused connection prints, with a wrong password.
7. That ACC Manager, restarted while a driver is online, lists that driver again.

If the console has another width than 80, for example because somebody attached a terminal to the container, long names can be missing. Their connections are then in the line about connections. Nothing false is shown.

## 8. Requirements

| # | Where | Proof |
| --- | --- | --- |
| UX-1 | 4.3; `renderClients()` goes | B1 |
| UX-2 | 4.3; every 5 s, 5.1 | B1, B6; 7 |
| UX-3 | 4.2 | B9, B11 |
| UX-4 | 4.2, the run | B10 |
| UX-5 | 4.1 `clients`; one answer and one card, 5.2 | B3, B15 |
| UX-6 | `Config.Tty`, 3 and 4.1 | B12 |
| UX-7 | 4.1, 5.1 | B12, B15 |
| UX-8 | 5.1 | B16 |
| UX-9 | 5.1, `resumeWho()`, rule 1 and the 12 s | B17 |
| UX-10 | 4.3, the name | B2, B4, B13 |
| UX-11 | 4.3 | B5 |
| UX-12 | 4.3, only after the handshake | B3, B7, B8 |
| UX-13 | 5.1, 5.2 | B17, B18 |
| UX-14 | `stay`, 5 | B19 |
| UX-15 | One answer for all, 5.2 | B15 |
| UX-16 | 5.2, styles | B20; browser |
| UX-17 | 4.6; the wrong comment goes with `renderClients()` | B21 |
| UX-18 | 7 | The final check |

| # | At risk? | Why it still holds |
| --- | --- | --- |
| R1 | Slightly: `loadDashboard()` changes | Track, Server and Results Collected are built by the same lines |
| R2 | Slightly | `live_store.py` and `renderActivity()` are unchanged; the notes are in the HTML beside what they fill |
| R3 | No | `action()` and the click handler are unchanged |
| R4 | Yes: the lines are drawn by new code | The same texts from the same `status()`. On the Dashboard a Docker that does not answer is reported "within 8 seconds" instead of 15, because the app waits only that long |
| R5 | No | Without the socket the panel has state 4, and nothing else asks for it |
| R6 | Yes: one more request | It is separate, and `loadDashboard()` does not wait for it |
| R7 | Yes: its requests use `stay` | Same box, same 5 seconds. When signed out it no longer jumps, as UX-14 asks |
| R8 | Yes: new text from outside | Only `el()` and `textContent`. The container's name and an error text, today set as HTML, are text now |
| R9 | Changed as approved | "Car model 99" here; `notInList()` and the forms are unchanged |
| R10 | Yes: a new route | The middleware covers `/api/` as a whole |
| R11 | Yes: `api()` changes | Without `stay` it does what it did. Only the Dashboard's own requests use it |
| R12 | No | Only GET requests are new |
| R13 | Yes: names pass through the app | They are kept in memory only. Logged are Docker's errors, fixed texts and the type of an error |

## 9. Existing issues nearby

Not fixed here.

- `/api/live` reads all of `server.log` several times per request (`LiveStore.log_tail()`), which gets slower as the file grows.
- The sidebar status is not updated on other tabs (#48), Track and Server show the old run after a restart (#68), and the manager log is not updated (#30).
- The apply dialog takes a paused container as running (`presets.js`).

## 10. Definition of done

- Behaviour in place, tests and test plan passing, older checks corrected as in 6, README and template updated.
- Checked on the real server as in 7.
- No new dependency, no new version number, and existing behaviour unchanged except as the UX document says.
