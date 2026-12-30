"""An imitation of the game server's container, as Docker shows it: its details and its output.

The fake Docker of qa_server.py and test_online.py both use it, so there is one place that says
what a real server prints and how. The text of the lines and the look of the rows come from a real
server: docs/qa_fixtures/game_output.txt is a part of its output, REAL_ROWS in test_online.py another. All names and IDs are invented.

Standard library only.
"""
from __future__ import annotations

import datetime as dt
import json
import os
from itertools import count
from pathlib import Path

WIDTH = 80  # of WINE's console
UTC = dt.timezone.utc
SHOW, HIDE, ERASE = "\x1b[?25h", "\x1b[?25l", "\x1b[K"  # cursor on and off; clear the rest of the row

# From the start script and from WINE itself. They do not go through the console, so nothing cuts them.
BEFORE_START = (
    "---Checking if 'accServer.exe' is present---",
    "---Start Server---",
    "error: XDG_RUNTIME_DIR is invalid or not set in the environment.",
    "0078:err:winediag:nodrv_CreateWindow Application tried to create a window, but no driver could be loaded.",
    r'00ac:err:ntoskrnl:ZwLoadDriver failed to create driver L"\\Registry\\Machine\\System\\CurrentControlSet'
    r'\\Services\\winebth": c00000e5',
    '003c:fixme:service:scmdatabase_autostart_services Auto-start service L"winebth" failed to start: 1359',
)
START = (
    "Server starting with version 256",
    "Starting server Example Racing Server",
    "        EntryList entry: id 0, isAdmin 0, overrideDI 0",
    "Using entry list with 1 drivers",
    "FileToStruct cfg/eventRules.json",
    "Track brands_hatch was set and updated",
    "Listening to TCP 9201 | UDP 9201",
    "Trying to connect to lobby (0 times, interval 10000 s)",
    "Detected sessionPhase <waiting for drivers> -> <waiting for drivers> (Practice)",
    "RegisterToLobby succeeded",
    "==ERR: This server is only supported on Windows operating systems. Running WINE may work dependent on "
    "your settings, but there are differences that affect the user's experience negatively.",
    "Updated lobby with 0 drivers",
)


def console_rows(line: str, cursor: int = 0) -> list[str]:
    """One line of the server as the rows that WINE's console makes of it, without Docker's time stamps.

    This is the only place that knows this. Checked against game_output.txt and REAL_ROWS:
    - a row has at most 80 characters, and a longer line goes on in the next one, also within a word
    - a line of exactly 80 characters is one row
    - a line break in a name begins a new row, and a carriage return goes back to the start of the row
    - four or more spaces at the end of a row are not sent, but erased
    - the cursor is hidden before a line and shown again after it: at its end (cursor 0), at the
      beginning of the next row (1, which the caller adds) or in a row of its own (2)
    """
    rows: list[list[str]] = [[]]
    col = 0
    for c in line:
        if c == "\r":
            col = 0
        elif c == "\n":
            rows.append([])
            col = 0
        else:
            if col == WIDTH:
                rows.append([])
                col = 0
            rows[-1][col:col + 1] = [c]
            col += 1
    texts = ["".join(row) for row in rows]
    texts = [bare + ERASE if len(text) - len(bare := text.rstrip(" ")) >= 4 else text for text in texts]
    texts[0] = HIDE + texts[0]
    if cursor == 0:
        texts[-1] += SHOW
    elif cursor == 2:
        texts.append(SHOW)
    return [text + "\r\r" for text in texts]


def as_output(sample: str) -> bytes:
    """What `docker logs --timestamps … | cat -v` shows, back as the bytes that Docker sent."""
    return sample.replace("^[", "\x1b").replace("^M", "\r").encode()


def player(n: int) -> str:
    return f"S7656119{n:010d}"


class Container:
    """Its own clock starts at `now` and moves only when something is printed or with wait(). It can so
    run ahead of the real time. With `real`, Docker's StartedAt is the real time all the same."""

    def __init__(self, now: dt.datetime | None = None, tty: bool = True, name: str = "game", *, real: bool = False):
        self.name, self.tty, self.real, self.generation = name, tty, real, 0
        self.clock = now or dt.datetime(2026, 1, 2, 3, 4, 5, 250_000, UTC)
        self.create()

    # ---------- the container ----------
    def create(self, tty: bool | None = None) -> None:
        """Create it (again) and start it: a new ID, and the old output is gone."""
        self.tty = self.tty if tty is None else tty
        self.generation += 1
        self.id = f"{self.generation:064x}"
        self.lines: list[bytes] = []
        self.start()

    def start(self, *, silent: bool = False, after: float = 1) -> None:
        """Docker starts the container. With `silent`, the game has not printed anything yet."""
        if self.real:
            self._back_to(dt.datetime.now(UTC))
        else:
            self.wait(after)
        self.status, self.started = "running", self._stamp()
        self.online: dict[int, str] = {}  # connection -> ID
        self._cars = count(1001)
        self._said = 0
        self._show = False
        if not silent:
            self.wait(0.4)
            self.begin()

    def begin(self) -> None:
        """The game itself starts, or starts again inside its container."""
        self.begun = self._stamp()  # tells the fake Docker that the game writes cfg/current/ now
        self.online.clear()
        self.say_plain(*BEFORE_START)
        self.wait(1)
        self.say(*START)

    def stop(self, status: str = "exited") -> None:
        self.wait(1)
        self.status = status

    def forget(self) -> None:
        """Docker deletes the output so far, as with a size limit."""
        self.lines.clear()

    def details(self) -> dict:
        """GET /containers/<name>/json, the parts that matter and one that must not get out."""
        return {"Id": self.id, "Name": "/" + self.name,
                "Config": {"Tty": self.tty, "Env": ["STEAM_PASSWORD=SECRET-container-env"]},
                "State": {"Status": self.status, "StartedAt": self.started,
                          "Running": self.status in ("running", "paused", "restarting"),
                          "Paused": self.status == "paused", "Restarting": self.status == "restarting"}}

    def output(self, since: float = 0, tail: str = "all") -> bytes:
        """GET /containers/<name>/logs with timestamps=1. `since` filters up to the first line that is
        new enough, then `tail` takes the last ones."""
        first = 0
        if since:
            first = next((i for i, line in enumerate(self.lines) if self._seconds(line) >= since), len(self.lines))
        lines = self.lines[first:]
        if tail != "all":
            lines = lines[-int(tail):] if int(tail) else []
        if not self.tty:  # then each line has a header of 8 bytes: the stream, and its length
            lines = [b"\x01\0\0\0" + (len(line) + 1).to_bytes(4, "big") + line for line in lines]
        return b"".join(line + b"\n" for line in lines)

    # ---------- printing ----------
    def wait(self, seconds: float) -> None:
        self.clock += dt.timedelta(seconds=seconds)

    def _back_to(self, now: dt.datetime) -> None:
        """Set the clock back to `now`. What was printed ahead of it is from before, so it gets a time before."""
        for i, line in enumerate(self.lines):
            if self._seconds(line) >= now.timestamp():
                self.clock = now - dt.timedelta(microseconds=len(self.lines) - i)
                self.lines[i] = self._stamp().encode() + b" " + line.split(b" ", 1)[1]
        self.clock = now

    def _stamp(self) -> str:
        return f"{self.clock:%Y-%m-%dT%H:%M:%S.%f}123Z"

    @staticmethod
    def _seconds(line: bytes) -> float:
        return dt.datetime.fromisoformat(line.split(b" ", 1)[0].decode()).timestamp()

    def _print(self, row: str) -> None:
        self.wait(0.00002)
        self.lines.append(f"{self._stamp()} {row}".encode())

    def say(self, *lines: str, cursor: int | None = None) -> None:
        """The game prints these lines. The three ways to show the cursor take turns, unless told."""
        for line in lines:
            way = self._said % 3 if cursor is None else cursor
            self._said += 1
            for i, row in enumerate(console_rows(line, way)):
                self._print(SHOW + row if i == 0 and self._show else row)
            self._show = way == 1

    def say_plain(self, *lines: str) -> None:
        """Lines that do not go through the console."""
        for line in lines:
            self._print(line + "\r")

    # ---------- drivers ----------
    def connect_lines(self) -> tuple[int, list[str]]:
        """A connection that has not said who it is. Like the real server, it takes the first free number."""
        conn = next(n for n in count() if n not in self.online)
        self.online[conn] = ""
        return conn, [f"New connection received {184 + conn}", f"{len(self.online)} client(s) online",
                      "TCPQueue now: 434", "New TCP incoming pakSizeMax, 0 => 432"]

    def join_lines(self, name: str = "Jane Doe", number: int = 64, model: int = 36, who: str | None = None,
                   *, refused: bool = False, reconnect: bool = False) -> tuple[int, list[str]]:
        """Everything the server prints when somebody joins. The connection number is the first value."""
        conn, lines = self.connect_lines()
        who = self.online[conn] = who or player(conn + 1)
        lines += [f"Located entryListId -1 for connection {conn} {who}",
                  f"New connection request: id {conn} {name} {who} on car model {model}"]
        if refused:
            return conn, lines
        car = next(self._cars)
        kind = "Recognized reconnect" if reconnect else "Creating new car connection"
        return conn, lines + [
            f"{kind}: carId {car}, carModel {model}, raceNumber #{number}",
            f"Special Rules for carid {car}:", "        max_total_driving_time is -1 (from -1), pitCount 0",
            "startingTime is not set?", f"Starting stint for car {car} driver 0 at 26205.472400",
            f"Updated lobby with {len(self.online)} drivers", f"Assigning gridNumber 1 to new carId {car}",
            f"Sent handshake response for car {car} connection {conn} with 1250 bytes"]

    def leave_lines(self, conn: int, *, closed: bool = True) -> list[str]:
        del self.online[conn]
        left = len(self.online)
        return [*([f"Client {conn} closed the connection (10054)"] if closed else []),
                f"Removing dead connection {conn}  (last lastUdpPaketReceived 5262)", f"Alive connections: {left}",
                "car 1001 has no driving connection anymore, will remove it", f"Updated lobby with {left} drivers",
                f"Alive cars: {left}", f"{left} client(s) online",
                *([] if left else ["No drivers around, resetting session"])]

    def _later(self, made: tuple[int, list[str]]) -> int:
        self.wait(2)
        self.say(*made[1])
        return made[0]

    def connect(self) -> int:
        return self._later(self.connect_lines())

    def join(self, *args, **more) -> int:
        return self._later(self.join_lines(*args, **more))

    def leave(self, conn: int) -> None:
        self._later((conn, self.leave_lines(conn)))

    def chat(self, name: str, text: str = "hello") -> None:
        self._later((0, [f"CHAT {name}: {text}"]))

    def quiet(self, lines: int = 1) -> None:
        """Lines that say nothing about who is there, some seconds later."""
        self.wait(2)
        self.say(*["Updated leaderboard for 1 clients (Practice-<session> 90 min)"] * lines, cursor=0)

    # ---------- for the fake Docker, which is a process of its own ----------
    def save(self, path: Path) -> None:
        kept = {k: v for k, v in vars(self).items() if k not in ("lines", "clock", "_cars")}
        kept.update(clock=self.clock.isoformat(), car=next(self._cars),
                    lines=[line.decode("utf-8", "surrogateescape") for line in self.lines])
        new = path.with_suffix(".new")
        new.write_text(json.dumps(kept))
        os.replace(new, path)  # whoever reads it gets all of the old one or all of the new one

    @classmethod
    def load(cls, path: Path) -> Container:
        kept = json.loads(path.read_text())
        self = cls.__new__(cls)
        now = dt.datetime.now(UTC)
        self.clock = max(now, dt.datetime.fromisoformat(kept.pop("clock")))
        self.lines = [line.encode("utf-8", "surrogateescape") for line in kept.pop("lines")]
        self._cars = count(kept.pop("car"))
        vars(self).update(kept)
        self.online = {int(conn): who for conn, who in self.online.items()}
        return self

