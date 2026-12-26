"""Automated tests for who is online: the Connected drivers panel and Clients Online (issue #51).

Run:  .venv/bin/python test_online.py

They ask the app's own route. Docker is replaced by an imitation of the game container that prints
what a real server prints (docs/qa_container.py), so no Docker and no ./data is touched. Expected
results come from docs/connected-drivers-ux.md and section 6 of docs/connected-drivers-design.md
(in git, see the top of that document), whose numbers (B1, UX-3) are in the comments.
"""
from __future__ import annotations

import asyncio
import importlib.util
import json
import re
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

from test_helpers import DATA, AppTest, main  # before anything from app

import httpx
from fastapi.testclient import TestClient

DOCS = Path(__file__).resolve().parent / "docs"
sys.path.insert(0, str(DOCS))
from qa_container import START, Container, as_output, console_rows, player  # noqa: E402

ROUTE = "/api/live/drivers"
LONG = "Maximiliana Bernadette Featherstone-Cholmondeley van der Testwijk Smit"  # 70 characters
JANE, SAM, MAX = ("Jane Doe", 64, 36), ("Sam Sample", 5, 32), (LONG, 118, 30)
TRAFFIC = "Tcp message count ({} clients): 46=2, 50=1, 79=2,"  # comes often
REFUSED = (404, 500, 501)
# From the real server, as `cat -v` shows them: a join (the first of these is in game_output.txt too) and a leave
REAL_ROWS = (
    "2026-12-25T17:59:28.195734088Z ^[[?25l1 client(s) online^[[?25h^M^M",
    "2026-12-25T17:59:28.199352805Z ^[[?25lSent handshake response for car 1001 connection 0 with 1250 bytes^[[?25h^M^M",
    "2026-12-25T18:01:26.209720865Z ^[[?25lRemoving dead connection 0  (last lastUdpPaketReceived 5262)^[[?25h^M^M",
    "2026-12-25T18:01:26.211711985Z ^[[?25l0 client(s) online^[[?25h^M^M",
)


def squeezed(name: str) -> str:
    """Without spaces: how many a line break or an erased end of a row becomes is not promised."""
    return "".join(name.split())


class FakeDocker:
    """Answers the app's requests to Docker from a Container."""

    def __init__(self, box: Container):
        self.box = box
        self.asked: list[tuple[str, str, dict]] = []  # method, last part of the path, parameters
        self.problem: dict[str, object] = {}  # "json" or "logs" -> what happens instead of the answer
        self.missing_rows = 0   # rows that the next output does not have yet
        self.pauses = 0         # seconds that an output takes
        self.limits: list[float] = []

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        what = request.url.path.rsplit("/", 1)[-1]
        self.asked.append((request.method, what, dict(request.url.params)))
        problem = self.problem.get(what)
        if problem == "timeout":  # gives up at once and notes how long it would have waited
            self.limits.append(request.extensions["timeout"]["read"])
            raise httpx.ReadTimeout("", request=request)
        if problem in REFUSED:
            return httpx.Response(problem, json={"message": "QA says no"})
        if request.method == "POST":
            return httpx.Response(204)
        if what == "json":
            return httpx.Response(200, json=self.box.details() if problem is None else problem)
        params = request.url.params
        raw = self.box.output(float(params.get("since", 0)), params.get("tail", "all"))
        if self.missing_rows:
            raw = b"".join(line + b"\n" for line in raw.split(b"\n")[:-1][:-self.missing_rows])
            self.missing_rows = 0
        if problem == "error line":
            raw += b"Error grabbing logs: unexpected EOF\n"
        return httpx.Response(200, content=self.pieces(raw))

    async def pieces(self, raw: bytes):
        """In pieces that end within lines and characters."""
        size = 7 if len(raw) < 20_000 else 65_521
        for _ in range(self.pauses):
            yield raw[:size]
            raw = raw[size:]
            await asyncio.sleep(1)
        for i in range(0, len(raw), size):
            yield raw[i:i + size]


class OnlineTestCase(AppTest):
    def setUp(self):
        super().setUp()
        self.new_box()
        for patch in (mock.patch("httpx.AsyncHTTPTransport", lambda **_: httpx.MockTransport(self.docker)),
                      mock.patch.object(main.docker, "socket", str(DATA))):  # any path that exists
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(self.restart_manager)

    def new_box(self, **more):
        """Another game container, and an app that has never seen one."""
        self.box = Container(**more)
        self.docker = FakeDocker(self.box)
        self.restart_manager()

    def restart_manager(self):
        """ACC Manager was restarted: it remembers nothing."""
        if importlib.util.find_spec("app.online"):
            from app.online import WhoIsOnline
            main.online = WhoIsOnline(main.docker)

    def who(self, *, ids_in_names=False, client=None):
        r = (client or self.client).get(ROUTE)
        self.assertEqual(r.status_code, 200, f"GET {ROUTE}")
        answer = r.json()
        self.assertNotIn("SECRET-", r.text)
        if not ids_in_names:
            self.assertNotIn("S7656", r.text)
        if answer["state"] == "online":
            self.assertGreaterEqual(answer["clients"], len(answer["drivers"]))
        else:
            self.assertFalse({"clients", "drivers"} & set(answer), "a number or a list without knowing it")
        return answer

    def shown(self, **more):
        """The number, then a tuple for each row."""
        answer = self.who(**more)
        self.assertEqual(answer["state"], "online")
        return (answer["clients"], *((d["name"], d["raceNumber"], d["carModel"]) for d in answer["drivers"]))

    def shows(self, *expected, **more):
        self.assertEqual(self.shown(**more), expected)

    def requests(self, what):
        return [params for _, asked, params in self.docker.asked if asked == what]


class JoinAndLeaveTest(OnlineTestCase):
    def entry_list(self, *entries):
        self.write_cfg("entrylist", {"entries": list(entries)})
        current = DATA / "cfg/current/entrylist.txt"
        current.parent.mkdir(exist_ok=True)
        current.write_bytes(("\ufeff" + json.dumps({"entries": list(entries)})).encode("utf-16-le"))

    def test_the_real_join_and_leave(self):  # B1, the central check
        self.entry_list({"drivers": [{"playerID": ""}], "raceNumber": -1, "forcedCarModel": -1})
        self.shows(0)
        first = self.box.join(*MAX)
        self.shows(1, MAX)
        second = self.box.join(*JANE)
        self.shows(2, MAX, JANE)
        third = self.box.connect()
        self.shows(3, MAX, JANE)
        self.box.leave(first)
        self.shows(2, JANE)
        self.box.leave(third)
        self.shows(1, JANE)
        self.box.leave(second)
        self.shows(0)

    def test_the_entry_list_does_not_decide_who_is_listed(self):  # B1, UX-1
        self.entry_list({"drivers": [{"playerID": player(1), "firstName": "Reserved", "lastName": "Place"}],
                         "raceNumber": 7, "forcedCarModel": 3, "isServerAdmin": 1})
        self.shows(0)
        self.box.join(*JANE, who=player(1))
        self.shows(1, JANE)  # as the server reports it, not as in the entry list

    def test_the_output_of_a_real_server(self):
        sample = as_output((DOCS / "qa_fixtures/game_output.txt").read_text(encoding="utf-8"))
        self.box.lines = sample.split(b"\n")[:-1]
        self.box.started = "2026-12-25T17:58:57.9Z"
        self.box.clock = self.box.clock.replace(year=2026, month=12, day=25, hour=17, minute=59, second=28,
                                                microsecond=199_000)
        self.assertIn(as_output(REAL_ROWS[0]), self.box.lines)  # the count comes before the handshake
        self.shows(1)  # connected, but not accepted yet
        for row, *expected in ((REAL_ROWS[1], 1, ("Jane Sample", 64, 36)), (REAL_ROWS[2], 1), (REAL_ROWS[3], 0)):
            self.box.lines.append(as_output(row))
            with self.subTest(row):
                self.shows(*expected)

    def test_the_imitation_prints_the_real_rows(self):
        for row in REAL_ROWS:
            text = as_output(row).decode().split(" ", 1)[1]
            with self.subTest(row):
                self.assertEqual(console_rows(re.sub(r"\x1b\[\?25[lh]|\r", "", text)), [text])

    def test_names_of_every_length(self):  # B2: the line is cut at every possible place
        letters = "Ab cde fghi ünö " * 9
        for tens in range(13):
            self.new_box()
            drivers = []
            for i in range(10):
                length = tens * 10 + i + 1
                name = "A" * length if length < 3 else "N" + letters[:length - 2] + "z"
                self.assertEqual(len(name), length)
                drivers.append((name, length, (3, 36, 80, 0)[length % 4]))
                self.box.join(*drivers[-1])
            self.box.quiet()
            with self.subTest(f"{tens * 10 + 1} to {tens * 10 + 10} characters"):
                self.shows(10, *drivers)

    def test_read_after_every_line(self):  # B3
        self.box.join(*JANE)
        conn, lines = self.box.join_lines(*MAX)
        self.box.wait(2)
        for line in lines:
            self.box.say(line)
            clients, *rows = self.shown()
            with self.subTest(joining=line):
                self.assertEqual(clients, 1 if line.startswith("New connection received") else 2)
                self.assertEqual(rows, [JANE, MAX] if line.startswith("Sent handshake") else [JANE])
        self.box.wait(2)
        gone = False
        for line in self.box.leave_lines(conn):
            self.box.say(line)
            gone = gone or line.startswith("Removing")
            clients, *rows = self.shown()
            with self.subTest(leaving=line):
                self.assertEqual(clients, 1 if line.startswith("1 client(s)") else 2)
                self.assertEqual(rows, [JANE] if gone else [JANE, MAX])

    def test_unusual_names(self):  # B4, UX 5.2. The page writes "Unnamed driver" for an empty one
        for name, expected in (("Two\nLines", "Two Lines"), ("", ""), ("   ", ""), (" " * 60, ""), ("?? ????", "?? ????"),
                               ("<img src=x onerror=window.PWN=1>", "<img src=x onerror=window.PWN=1>"),
                               ("Zero\u200bWidth", "Zero Width"), ("Right\u202eLeft", "Right Left"), ("Zoë Übung", "Zoë Übung"),
                               (f"Max {player(9)} on car model 3", f"Max {player(9)} on car model 3")):
            with self.subTest(name):
                self.new_box()
                self.box.join(name, 5, 36)
                self.box.quiet()
                self.shows(1, (expected, 5, 36), ids_in_names=True)

    def test_a_name_with_many_spaces(self):  # the console does not send those at the end of a row
        self.box.join("Wide" + " " * 60 + "Name", 5, 36)
        clients, (name, *rest) = self.shown()
        self.assertEqual((clients, squeezed(name), rest), (1, "WideName", [5, 36]))

    def test_same_name_twice(self):  # UX 5.2
        self.box.join(*JANE)
        self.box.join("Jane Doe", 5, 36)
        self.shows(2, JANE, ("Jane Doe", 5, 36))

    def test_numbers_and_cars_are_passed_on(self):  # limits; what the page shows for them is in the plan
        drivers = [("A", 0, -1), ("B", 1, 0), ("C", 998, 99)]
        for driver in drivers:
            self.box.join(*driver)
        self.shows(3, *drivers)

    def test_a_line_that_just_fills_a_row_before_a_leave(self):  # B6
        for length in (79, 80, 81):
            with self.subTest(length):
                self.new_box()
                self.box.join(*JANE)
                conn = self.box.join(*SAM)
                self.shows(2, JANE, SAM)
                self.box.wait(2)
                self.box.say("x" * length, cursor=0)
                self.box.say(*self.box.leave_lines(conn, closed=False))
                self.shows(1, JANE)

    def test_a_refused_connection_is_only_in_the_number(self):  # B7
        self.box.join(*JANE)
        conn = self.box.join("Wrong Password", 5, 36, refused=True)
        self.shows(2, JANE)
        self.box.leave(conn)
        self.shows(1, JANE)

    def test_a_reconnect_is_one_row(self):  # B8
        old = self.box.join(*JANE, who=player(7))
        self.shows(1, JANE)
        new = self.box.join(*JANE, who=player(7), reconnect=True)
        self.shows(2, JANE)
        self.box.leave(old)
        self.shows(1, JANE)
        self.box.leave(new)
        self.shows(0)


class FalseReportsTest(OnlineTestCase):
    """B5, UX-11: what a driver puts in their name must not count as a report of the server."""

    REMOVED = "Removing dead connection 0  (last lastUdpPaketReceived 5262)"
    LEAVE = "\n".join(["Client 0 closed the connection (10054)", REMOVED, "Alive connections: 1",
                       "car 1001 has no driving connection anymore, will remove it", "Updated lobby with 1 drivers",
                       "Alive cars: 1", "1 client(s) online"])
    JOIN = "\n".join(["3 client(s) online", f"Located entryListId -1 for connection 2 {player(1)}",
                      f"New connection request: id 2 Jane Fake {player(1)} on car model 3",
                      "Creating new car connection: carId 1009, carModel 3, raceNumber #9",
                      "Sent handshake response for car 1009 connection 2 with 1250 bytes"])
    REPORTS = {"a removed connection": REMOVED, "a complete leave": LEAVE, "nobody online": "0 client(s) online",
               "one online": "1 client(s) online", "a start": START[0], "a false join": JOIN}
    ID = "New connection request: id 1 "
    # A carriage return writes over the row, so then nothing can tell what the name is.
    PLACES = {"before a line break": "{}\nEvil", "between line breaks": "Evil\n{}\nEnd", "after a line break": "Evil\n{}",
              "after a carriage return": "x\r{}", "at the start of the next row": "x" * (80 - len(ID)) + "{}",
              "the same in a chat line": "x" * (80 - len("CHAT ")) + "{}"}

    def cases(self):
        """Jane Doe is on the server, then somebody with a report in their name joins."""
        for what, report in self.REPORTS.items():
            for where, place in self.PLACES.items():
                self.new_box()
                self.box.join(*JANE, who=player(1))
                evil = place.format(report)
                self.box.join(evil, 5, 30, who=player(2))
                self.box.quiet()
                yield f"{what}, {where}", evil

    def expect(self, clients, *rows, evil):
        """Rows as in shows(). The one of `evil` is compared without spaces, and only if it can be known."""
        found, *drivers = self.shown(ids_in_names=True)
        self.assertEqual(found, clients)
        self.assertEqual([d[1:] for d in drivers], [r[1:] for r in rows])
        for (name, *_), (expected, *_) in zip(drivers, rows):
            if expected != evil:
                self.assertEqual(name, expected)
            elif "\r" not in evil:
                self.assertEqual(squeezed(name), squeezed(evil))

    def test_joining_with_a_report_as_name(self):
        for title, evil in self.cases():
            with self.subTest(title):
                self.expect(2, JANE, (evil, 5, 30), evil=evil)

    def test_the_name_printed_again_in_chat(self):
        for title, evil in self.cases():
            with self.subTest(title):
                self.box.chat(evil)
                self.box.quiet()
                self.expect(2, JANE, (evil, 5, 30), evil=evil)

    def test_a_chat_text_that_begins_a_row(self):
        for report in self.REPORTS.values():
            with self.subTest(report):
                self.new_box()
                self.box.join(*JANE)
                self.box.join(*SAM)
                self.box.chat("Sam Sample", "x" * (80 - len("CHAT Sam Sample: ")) + report.split("\n")[0])
                self.shows(2, JANE, SAM)

    def test_a_chat_text_with_a_line_break(self):
        for report in self.REPORTS.values():
            for text in (f"hi\n{report}", f"hi\n{report}\nbye"):
                with self.subTest(text):
                    self.new_box()
                    self.box.join(*JANE)
                    self.box.join(*SAM)
                    self.box.chat("Sam Sample", text)
                    self.box.quiet()
                    self.shows(2, JANE, SAM)
                    self.restart_manager()
                    self.shows(2, JANE, SAM)
                    self.box.leave(0)
                    self.shows(1, SAM)

    def test_a_name_with_the_lines_of_a_join_that_follows(self):
        """Without any control character: the console cuts the line so that a report begins the next row."""
        handshake = "Sent handshake response for car {} connection {} with"
        car = "Creating new car connection: carId 1002, carModel 32, raceNumber #5"
        for title, report in (("their own", handshake.format(1001, 0)), ("the next one's", handshake.format(1002, 1)),
                              ("the next one's car", car)):
            with self.subTest(title):
                self.new_box()
                evil = "y" * (80 - len(self.ID)) + report
                self.box.join(evil, 118, 30)
                self.shows(1, (evil, 118, 30))
                self.box.join(*SAM)
                self.shows(2, (evil, 118, 30), SAM)
                self.box.chat(evil)
                self.shows(2, (evil, 118, 30), SAM)

    def test_the_first_driver_leaves_and_then_the_one_with_the_report(self):
        for title, evil in self.cases():
            with self.subTest(title):
                self.expect(2, JANE, (evil, 5, 30), evil=evil)
                self.box.leave(0)
                self.expect(1, (evil, 5, 30), evil=evil)
                self.box.leave(1)
                self.expect(0, evil=evil)

    def test_the_one_with_the_report_leaves_first(self):
        for title, evil in self.cases():
            with self.subTest(title):
                self.expect(2, JANE, (evil, 5, 30), evil=evil)
                self.box.leave(1)
                self.expect(1, JANE, evil=evil)
                self.box.leave(0)
                self.expect(0, evil=evil)


class ReadingTest(OnlineTestCase):
    def test_a_long_output(self):  # B9
        self.box.join(*JANE)
        self.box.quiet(100_000)
        self.shows(1, JANE)
        self.docker.asked.clear()
        self.shows(1, JANE)
        self.assertEqual([asked.get("tail") for asked in self.requests("logs")], ["500"])
        self.box.join(*SAM)
        self.box.quiet(5000)
        self.shows(2, JANE, SAM)
        self.restart_manager()
        self.shows(2, JANE, SAM)

    def test_as_many_new_rows_as_are_asked_for(self):
        for new in (499, 500, 501):
            with self.subTest(new):
                self.new_box()
                self.box.join(*JANE)
                self.shows(1, JANE)
                before = len(self.box.lines)
                self.box.join(*SAM)
                self.box.quiet(new - (len(self.box.lines) - before))
                self.assertEqual(len(self.box.lines) - before, new)
                self.shows(2, JANE, SAM)

    def test_restarted_with_the_old_output_still_there(self):  # B10, UX-4
        self.box.join(*JANE)
        self.shows(1, JANE)
        self.box.stop()
        self.box.start(silent=True)
        self.shows(0)
        self.restart_manager()
        self.shows(0)
        self.box.wait(1)
        self.box.begin()
        self.shows(0)
        self.box.join(*SAM)
        self.shows(1, SAM)

    def test_old_output_from_the_second_of_the_restart(self):  # B10: `since` has whole seconds
        self.box.clock = self.box.clock.replace(microsecond=100_000)
        self.box.join(*JANE)
        self.box.start(silent=True, after=0.3)
        self.assertEqual(self.box.started[:19], self.box.lines[-1].decode()[:19])
        self.shows(0)

    def test_created_again(self):  # B10
        self.box.join(*JANE)
        self.shows(1, JANE)
        self.box.create()
        self.shows(0)

    def test_the_game_starts_again_inside_its_container(self):  # B10
        for title, begin in (("only its own lines", lambda: self.box.say(*START)),
                             ("long lines of WINE directly before them", self.begin_after_wine)):
            with self.subTest(title):
                self.new_box()
                self.box.join(*JANE)
                self.shows(1, JANE)
                run = (self.box.id, self.box.started)
                self.box.wait(5)
                begin()
                self.assertEqual((self.box.id, self.box.started), run)
                self.shows(0)
                self.restart_manager()
                self.shows(0)
                self.box.online.clear()
                self.box.join(*SAM)
                self.shows(1, SAM)

    def begin_after_wine(self):
        self.box.begin()
        before = next(i for i, line in enumerate(self.box.lines) if START[0].encode() in line and i > 20) - 1
        self.assertGreater(len(self.box.lines[before].split(b" ", 1)[1]), 81)  # no console, so not cut

    def test_docker_deletes_the_old_output(self):  # B11, UX-3
        self.box.join(*JANE)
        self.shows(1, JANE)
        self.box.wait(600)
        self.box.forget()
        self.box.say(TRAFFIC.format(1))
        self.shows(1, JANE)
        self.restart_manager()
        self.shows(1)  # connected, but the name is gone
        self.box.join(*SAM)
        self.shows(2, SAM)

    def test_somebody_left_in_the_output_that_was_deleted(self):  # 4.2
        self.box.join(*JANE)
        self.box.join(*SAM)
        self.shows(2, JANE, SAM)
        self.box.leave(1)
        self.box.forget()
        self.box.say("1 client(s) online")
        self.shows(1)  # nothing says who of the two it was

    def test_the_beginning_is_gone_and_nothing_gives_the_number(self):  # 4.1, unreadable
        self.box.join(*JANE)
        self.box.wait(600)
        self.box.forget()
        self.box.quiet(3)
        with self.assertLogs(level="ERROR"):
            self.assertEqual(self.who()["state"], "unreadable")
        self.box.say(TRAFFIC.format(1))
        self.shows(1)

    def test_an_answer_that_ends_within_a_name(self):  # B13
        begin = "New connection request: id 0 "
        in_model = "N" * (80 - len(f"{begin} {player(1)} on car model 3"))
        for name in (LONG, in_model, "Two\nLines"):
            with self.subTest(name):
                self.new_box()
                self.box.join(name, 5, 36)
                row = next(i for i, line in enumerate(self.box.lines) if begin.encode() in line)
                self.docker.missing_rows = len(self.box.lines) - row - 1
                self.shows(1, (name.replace("\n", " "), 5, 36))

    def test_ten_requests_at_once(self):  # B14
        self.box.join(*JANE)
        self.box.quiet()

        async def ask():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://testserver",
                                         cookies=dict(self.client.cookies)) as client:
                return await asyncio.gather(*(client.get(ROUTE) for _ in range(10)))

        answers = asyncio.run(ask())
        self.assertEqual([r.status_code for r in answers], [200] * 10)
        self.assertEqual([len(r.json()["drivers"]) for r in answers], [1] * 10)
        self.assertEqual((len(self.requests("json")), len(self.requests("logs"))), (1, 1))

    def test_an_output_that_takes_long(self):  # 4.1, checking. Takes 11 seconds
        self.box.join(*JANE)
        self.box.quiet()
        self.docker.pauses = 11
        with self.new_client() as client:  # one event loop for both requests
            began = time.monotonic()
            answer = self.who(client=client)
            self.assertLess(time.monotonic() - began, 10)
            self.assertEqual((answer["state"], answer["docker"]["status"]), ("checking", "running"))
            self.shows(1, JANE, client=client)
        self.assertEqual(len(self.requests("logs")), 1, "the second request joins the reading")


class StatesTest(OnlineTestCase):
    def test_each_state_and_back(self):  # B12, UX-6, UX-7
        self.box.join(*JANE)
        self.shows(1, JANE)
        for word in ("exited", "created", "paused", "restarting", "dead"):
            with self.subTest(word):
                self.box.status = word
                answer = self.who()
                self.assertEqual((answer["state"], answer["docker"]["status"]), ("stopped", word))
        self.box.status = "running"
        self.shows(1, JANE)
        self.box.create(tty=False)
        self.box.join(*JANE)
        self.docker.asked.clear()
        self.assertEqual(self.who()["state"], "no-tty")
        self.assertEqual(self.requests("logs"), [])  # it could not be read
        self.box.create(tty=True)
        self.shows(0)
        main.docker.socket = str(DATA / "no-docker.sock")
        answer = self.who()
        self.assertEqual((answer["state"], answer["docker"]["ok"]), ("unreachable", False))
        self.assertIn("docker socket not found", answer["docker"]["error"])
        main.docker.socket = str(DATA)
        self.shows(0)

    def test_the_status_is_that_of_the_status_route(self):  # UX-15
        for status, problem in (("running", None), ("paused", None), ("running", 404), ("running", 500)):
            with self.subTest(status=status, problem=problem):
                self.box.status = status
                self.docker.problem["json"] = problem
                self.assertEqual(self.who()["docker"], self.client.get("/api/docker/status").json())

    def test_the_status_route_is_as_before(self):  # R4, and nothing of the container's environment
        self.assertEqual(self.client.get("/api/docker/status").json(),
                         {"ok": True, "container": main.docker.container, "status": "running", "running": True})

    def test_a_session_is_needed(self):  # R10
        r = TestClient(main.app).get(ROUTE)
        self.assertEqual((r.status_code, r.json()), (401, {"detail": "Not authenticated"}))


class ProblemsTest(OnlineTestCase):
    def assert_the_rest_works(self):
        self.assertEqual(self.client.get("/api/live").status_code, 200)
        self.assertEqual(self.client.get("/api/docker/status").status_code, 200)
        self.assertIs(self.client.post("/api/docker", json={"action": "start"}).json()["ok"], True)

    def test_no_details_from_docker(self):
        self.box.join(*JANE)
        self.shows(1, JANE)
        for problem, reason in ((404, "not found"), (500, "HTTP 500"), ("timeout", "no response from Docker within")):
            with self.subTest(problem):
                self.docker.problem["json"] = problem
                answer = self.who()
                self.assertEqual(answer["state"], "unreachable")
                self.assertIn(reason, answer["docker"]["error"])
                self.assertLessEqual(max(self.docker.limits, default=0), 8)  # the app answers within 9
                self.assert_the_rest_works()
                self.docker.problem.clear()
                self.docker.limits.clear()
                self.shows(1, JANE)

    def test_details_that_are_not_as_expected(self):
        self.box.join(*JANE)
        good = self.box.details()
        for odd in ([], {}, {"State": None}, {**good, "Config": None}, {k: v for k, v in good.items() if k != "Config"},
                    {k: v for k, v in good.items() if k != "Id"}, {**good, "State": {"Status": "running"}}):
            with self.subTest(odd):
                self.docker.problem["json"] = odd
                self.assertNotIn(self.who()["state"], ("online", "checking"))
                self.assertEqual(self.client.get("/api/live").status_code, 200)
                self.docker.problem.clear()
                self.shows(1, JANE)

    def test_the_output_cannot_be_read(self):
        self.box.join(*JANE)
        self.shows(1, JANE)
        for problem, reason in ((500, "HTTP 500"), (501, "HTTP 501"), ("timeout", "within 8 seconds"), ("error line", "")):
            with self.subTest(problem):
                self.docker.problem["logs"] = problem
                self.box.quiet()
                with self.assertLogs(level="ERROR") as logged:
                    for _ in range(3):
                        self.assertEqual(self.who()["state"], "unreadable")
                self.assertEqual(len(logged.output), 1, "the reason once, not at every update")
                self.assertIn(reason, logged.output[0])
                self.assertNotRegex(logged.output[0], "Jane|S7656|SECRET-")
                self.assert_the_rest_works()
                self.docker.problem.clear()
                self.shows(1, JANE)

    def test_an_error_after_a_join_in_the_same_answer(self):  # "Error grabbing logs" in the middle
        self.box.join(*JANE)
        self.shows(1, JANE)
        self.box.join(*MAX)
        self.docker.problem["logs"] = "error line"
        with self.assertLogs(level="ERROR"):
            self.assertEqual(self.who()["state"], "unreadable")
        self.docker.problem.clear()
        self.shows(2, JANE, MAX)

    def test_names_and_ids_are_not_kept(self):  # R13
        with self.assertLogs(level="DEBUG") as logged:
            conn = self.box.join(*MAX)
            self.shows(1, MAX)
            self.docker.problem["logs"] = 501
            self.who()
            self.docker.problem.clear()
            self.shows(1, MAX)
            self.box.leave(conn)
            self.shows(0)
        self.assertNotRegex("\n".join(logged.output), "Maximiliana|S7656|SECRET-")
        for path in (p for p in DATA.rglob("*") if p.is_file()):
            for text in ("Maximiliana", "S7656"):
                for code in ("utf-8", "utf-16-le"):
                    self.assertNotIn(text.encode(code), path.read_bytes(), path.name)


if __name__ == "__main__":
    unittest.main()
