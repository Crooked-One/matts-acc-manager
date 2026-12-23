"""Automated tests for the dashboard data and for the client of the game server's HTTP API.

Run:  .venv/bin/python test_live.py

Uses a temporary data folder, no Docker socket and a stub in place of the game
server, so it never touches ./data or a running server.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import tempfile
import unittest
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

# app.main reads these when it is imported, so set them first. The other test files
# only accept some folder names when they share a process, and this is one of them.
_TMP = tempfile.TemporaryDirectory(prefix="acc-rules-test-")
DATA = Path(_TMP.name)
os.environ["ACC_DATA_DIR"] = str(DATA)
os.environ["DOCKER_SOCKET"] = str(DATA / "no-docker.sock")
os.environ.pop("ACC_CONFIG_DIR", None)

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.acc_api import DEFAULT_LIVE_URL, PROBE_ENDPOINTS, AccApi  # noqa: E402
from app.auth import COOKIE_NAME, AuthManager  # noqa: E402
from app.live_store import LiveStore  # noqa: E402

# In one process with the other test files, app.main already uses the first one's folder.
DATA = Path(main.DATA_DIR)
if not re.match(r"acc-[a-z]+-test-", DATA.name):
    raise SystemExit(f"app.main uses {DATA}, which is not a test folder")

LIVE, ADMIN = "http://live.test:1", "http://admin.test:2"


class LiveTestCase(unittest.TestCase):
    def setUp(self):
        """A folder for each test, so that nothing reaches the other test files."""
        tmp = tempfile.TemporaryDirectory(dir=DATA)
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.patch(mock.patch.object(main, "live", LiveStore(self.dir)))
        self.patch(mock.patch.object(main, "auth", AuthManager(self.dir)))
        main.auth.set_password("tester", "test-pass")  # without one, a session can only choose a password
        self.client = TestClient(main.app)
        self.client.cookies.set(COOKIE_NAME, main.auth.create_session("tester"))

    def patch(self, patch):
        patch.start()
        self.addCleanup(patch.stop)

    def get(self, path, status=200):
        r = self.client.get(path)
        self.assertEqual(r.status_code, status, r.text)
        return r.json()

    def assert_needs_a_session(self, *paths):
        for path in paths:
            r = TestClient(main.app).get(path)
            self.assertEqual((r.status_code, r.json()), (401, {"detail": "Not authenticated"}), path)


class ResultsTest(LiveTestCase):
    def put(self, name, value):
        """A results file as the game server writes it, or these bytes."""
        if not isinstance(value, bytes):
            value = json.dumps(value).encode("utf-16-le")
        path = self.dir / "results" / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(value)

    def test_no_results_folder_is_an_empty_list(self):
        self.assertEqual(self.get("/api/live/results"), {"results": []})
        self.assertEqual(self.get("/api/live/results/250101_200000_R.json", 404), {"detail": "250101_200000_R.json"})

    def test_the_list_has_the_newest_first_and_only_results(self):
        for name in ("250101_200000_R.json", "250301_200000_Q.json", "250201_200000_FP.json", "notes.txt"):
            self.put(name, {})
        self.assertEqual(self.get("/api/live/results")["results"],
                         ["250301_200000_Q.json", "250201_200000_FP.json", "250101_200000_R.json"])

    def test_the_list_stops_at_the_newest_100(self):
        for i in range(105):
            self.put(f"{i:03}.json", {})
        found = self.get("/api/live/results")["results"]
        self.assertEqual((len(found), found[0], found[-1]), (100, "104.json", "005.json"))
        self.assertEqual(self.get("/api/live/results/000.json"), {})  # older ones can still be read

    def test_one_result_in_each_encoding(self):
        result = {"trackName": "spa", "sessionResult": {"leaderBoardLines": [{"lastName": "Zoë"}]}}
        text = json.dumps(result, ensure_ascii=False)
        for name, raw in (("game", text.encode("utf-16-le")), ("bom", b"\xff\xfe" + text.encode("utf-16-le")),
                          ("editor", text.encode("utf-8")), ("editor-bom", text.encode("utf-8-sig"))):
            with self.subTest(name):
                self.put(f"{name}.json", raw)
                self.assertEqual(self.get(f"/api/live/results/{name}.json"), result)

    def test_a_name_cannot_leave_the_results_folder(self):
        self.put("good.json", {})
        (self.dir / "secret.json").write_text('{"secret": 1}')
        for name in ("good.txt", "good.json.bak", "good", "..%5Csecret.json"):
            with self.subTest(name):
                self.assertEqual(self.get(f"/api/live/results/{name}", 400), {"detail": "invalid result filename"})
        self.assertEqual(self.client.get("/api/live/results/..%2Fsecret.json").status_code, 404)  # no such route
        for name in ("../secret.json", str(self.dir / "secret.json"), "..\\secret.json", "good.txt", ""):
            with self.subTest(name), self.assertRaisesRegex(ValueError, "invalid result filename"):
                main.live.read_result(name)

    def test_a_folder_is_not_a_result(self):
        (self.dir / "results" / "folder.json").mkdir(parents=True)
        self.get("/api/live/results/folder.json", 404)

    def test_a_damaged_result_is_refused_and_the_others_still_work(self):
        self.put("good.json", {"trackName": "spa"})
        whole = json.dumps({"trackName": "monza"}).encode("utf-16-le")
        for name, raw in (("empty", b""), ("cut", whole[:-6]), ("odd", whole[:-1]), ("binary", b"\x80\x81\x82")):
            with self.subTest(name):
                self.put(f"{name}.json", raw)
                self.assertIn("line 1 column", self.get(f"/api/live/results/{name}.json", 400)["detail"])
        self.assertEqual(len(self.get("/api/live/results")["results"]), 5)
        self.assertEqual(self.get("/api/live/results/good.json"), {"trackName": "spa"})

    def test_results_need_a_session(self):
        self.assert_needs_a_session("/api/live/results", "/api/live/results/good.json")


class DashboardTest(LiveTestCase):
    def write_log(self, *lines):
        path = self.dir / "log" / "server.log"
        path.parent.mkdir(exist_ok=True)
        path.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")

    def test_a_server_that_never_ran(self):
        self.assertEqual(self.get("/api/live"), {
            "current": {}, "clients_online": None, "log_tail": [], "events": [],
            "health": {"window_lines": 0, "errors": 0, "warnings": 0}, "results_count": 0})
        self.assertEqual(self.get("/api/live/log"), {"lines": [], "clients_online": None})

    def test_current_settings_and_a_damaged_file(self):
        current = self.dir / "cfg" / "current"
        current.mkdir(parents=True)
        (current / "event.txt").write_bytes('{"track": "spa"}'.encode("utf-16-le"))
        (current / "settings.txt").write_bytes("{".encode("utf-16-le"))
        (current / "other.txt").write_text("{}")
        (self.dir / "results").mkdir()
        (self.dir / "results" / "a.json").write_text("{}")
        state = self.get("/api/live")
        self.assertEqual(state["results_count"], 1)
        self.assertEqual(sorted(state["current"]), ["event", "settings"])
        self.assertEqual(state["current"]["event"], {"track": "spa"})
        self.assertEqual(list(state["current"]["settings"]), ["_error"])

    def test_the_last_count_of_clients_is_used(self):
        self.write_log("1: 3 client(s) online", "2: 12 client(s) online", "3: something else")
        self.assertEqual(self.get("/api/live/log")["clients_online"], 12)
        self.write_log("1: something else")
        self.assertIsNone(self.get("/api/live/log")["clients_online"])

    def test_the_number_of_log_lines_is_kept_in_range(self):
        self.write_log(*(f"line {i}" for i in range(1200)), "")
        self.assertEqual(self.get("/api/live/log?lines=3")["lines"], ["line 1198", "line 1199"])  # and an empty one
        self.assertEqual(len(self.get("/api/live/log?lines=5000")["lines"]), 999)
        self.write_log("first", "last")
        for lines in (0, -5):
            self.assertEqual(self.get(f"/api/live/log?lines={lines}")["lines"], ["last"])

    def test_events_have_a_kind_and_an_age(self):
        self.write_log("1000: RegisterToLobby succeeded", "2000: Track spa was set", "3000: nothing of note",
                       "4000: ==ERR: bad thing", "5000: New connection received", "6000: Removing dead connection",
                       "without a time: running late", "9000: nothing of note")
        self.assertEqual(self.get("/api/live")["events"], [
            {"kind": "lobby", "text": "RegisterToLobby succeeded", "age_ms": 8000},
            {"kind": "session", "text": "Track spa was set", "age_ms": 7000},
            {"kind": "error", "text": "==ERR: bad thing", "age_ms": 5000},
            {"kind": "join", "text": "New connection received", "age_ms": 4000},
            {"kind": "leave", "text": "Removing dead connection", "age_ms": 3000},
            {"kind": "warning", "text": "without a time: running late", "age_ms": None}])

    def test_repeated_events_are_shown_once_and_only_the_newest_12(self):
        self.write_log(*(f"{i}: New connection received" for i in range(5)))
        self.assertEqual(self.get("/api/live")["events"],
                         [{"kind": "join", "text": "New connection received", "age_ms": 0}])
        self.write_log(*(f"{i}: ==ERR {i}" for i in range(20)))
        self.assertEqual([e["text"] for e in self.get("/api/live")["events"]], [f"==ERR {i}" for i in range(8, 20)])

    def test_health_counts_errors_and_warnings(self):
        self.write_log("1: ==ERR a", "2: ==ERR b", "3: Running late", "4: not enough CPU", "5: fine",
                       "6: Not Enough cpu")
        self.assertEqual(self.get("/api/live")["health"], {"window_lines": 6, "errors": 2, "warnings": 3})


class AccApiTest(LiveTestCase):
    """The game server is `self.answer`: a function from request to response."""

    def setUp(self):
        super().setUp()
        self.requests = []
        self.answer = lambda request: httpx.Response(200, json={"path": request.url.path})

        def handle(request):
            self.requests.append(request)
            return self.answer(request)

        # Replaces every client that app.acc_api makes, so no request can reach a network.
        client = partial(httpx.AsyncClient, transport=httpx.MockTransport(handle))
        self.patch(mock.patch("app.acc_api.httpx", SimpleNamespace(AsyncClient=client)))
        self.patch(mock.patch.object(main, "api", AccApi(LIVE, ADMIN)))

    def refuse(self, request):
        raise httpx.ConnectError("no server", request=request)

    def control(self, *args):
        return asyncio.run(main.api.control(*args))

    def sent(self):
        return [(r.method, str(r.url)) for r in self.requests]

    # ---------- addresses ----------
    def test_where_the_addresses_come_from(self):
        for env, args, expected in (
            ({}, (), (DEFAULT_LIVE_URL, DEFAULT_LIVE_URL)),
            ({}, (LIVE + "/",), (LIVE, LIVE)),
            ({"ACC_LIVE_API_URL": LIVE + "/"}, (), (LIVE, LIVE)),
            ({"ACC_LIVE_API_URL": LIVE, "ACC_ADMIN_API_URL": ADMIN + "/"}, (), (LIVE, ADMIN)),
            ({"ACC_LIVE_API_URL": "http://env", "ACC_ADMIN_API_URL": "http://env"}, (LIVE, ADMIN), (LIVE, ADMIN)),
        ):
            with self.subTest(env=env, args=args), mock.patch.dict(os.environ, env):
                for name in {"ACC_LIVE_API_URL", "ACC_ADMIN_API_URL"} - set(env):
                    os.environ.pop(name, None)
                api = AccApi(*args)
                self.assertEqual((api.live_url, api.admin_url), expected)

    # ---------- /api/http/{endpoint} ----------
    def test_fetch_returns_what_the_server_said(self):
        self.assertEqual(self.get("/api/http/sessions"), {"ok": True, "status": 200, "data": {"path": "/sessions"}})
        self.assertEqual(self.sent(), [("GET", LIVE + "/sessions")])

    def test_fetch_accepts_a_path_with_or_without_a_slash(self):
        for path in ("live", "/live"):
            self.assertTrue(asyncio.run(main.api.fetch(path))["ok"])
        self.assertEqual(self.sent(), [("GET", LIVE + "/live")] * 2)

    def test_fetch_of_something_that_is_not_json(self):
        self.answer = lambda request: httpx.Response(200, text="x" * 3000)
        self.assertEqual(self.get("/api/http/live"), {"ok": True, "status": 200, "data": {"raw": "x" * 2000}})

    def test_fetch_reports_a_failure_instead_of_failing(self):
        self.answer = lambda request: httpx.Response(404, json={})
        found = self.get("/api/http/nothing")
        self.assertEqual((found["ok"], found["endpoint"]), (False, "/nothing"))
        self.assertIn("404", found["error"])
        self.answer = self.refuse
        self.assertEqual(self.get("/api/http/live"), {"ok": False, "error": "no server", "endpoint": "/live"})

    # ---------- /api/live/probe ----------
    def test_probe_tries_every_endpoint(self):
        def answer(request):
            if request.url.path == "/live":
                self.refuse(request)
            return httpx.Response(200 if request.url.path == "/status" else 500, text="hello")

        self.answer = answer
        found = self.get("/api/live/probe")
        self.assertEqual(self.sent(), [("GET", LIVE + path) for path in PROBE_ENDPOINTS])
        self.assertEqual((found["live_url"], found["reachable"]), (LIVE, True))
        self.assertEqual({path: e["ok"] for path, e in found["endpoints"].items()},
                         {path: path == "/status" for path in PROBE_ENDPOINTS})
        self.assertEqual(found["endpoints"]["/status"], {"ok": True, "status": 200})
        self.assertEqual(found["endpoints"]["/live"], {"ok": False, "error": "no server"})
        self.assertIn("500", found["endpoints"]["/"]["error"])

    def test_probe_without_a_server(self):
        self.answer = self.refuse
        found = self.get("/api/live/probe")
        self.assertIs(found["reachable"], False)
        self.assertEqual(found["endpoints"], {p: {"ok": False, "error": "no server"} for p in PROBE_ENDPOINTS})

    def test_the_routes_need_a_session(self):
        self.assert_needs_a_session("/api/live/probe", "/api/http/live")
        self.assertEqual(self.requests, [])

    # ---------- race control (no route uses it yet) ----------
    def test_control_sends_each_action_to_the_admin_address(self):
        for action, path in (("next_session", "/admin/next"), ("restart_session", "/admin/restart"),
                             ("kick", "/admin/kick"), ("message", "/admin/message"),
                             ("restart_server", "/admin/restart")):
            with self.subTest(action):
                self.requests.clear()
                self.assertEqual(self.control(action), {"ok": True, "status": 200, "data": {"path": path}})
                self.assertEqual(self.sent(), [("POST", ADMIN + path)])
                self.assertEqual(json.loads(self.requests[0].content), {})
        self.control("kick", {"name": "Zoë"})
        self.assertEqual(json.loads(self.requests[-1].content), {"name": "Zoë"})

    def test_control_refuses_an_unknown_action(self):
        found = self.control("explode")
        self.assertIs(found["ok"], False)
        self.assertIn("Unknown action 'explode'. Known: next_session,", found["error"])
        self.assertEqual(self.requests, [])

    def test_control_returns_an_error_from_the_server(self):
        self.answer = lambda request: httpx.Response(403, text="x" * 3000)
        self.assertEqual(self.control("kick"), {"ok": False, "status": 403, "data": {"raw": "x" * 2000}})

    def test_control_without_a_server_points_to_the_game_chat(self):
        self.answer = self.refuse
        found = self.control("kick")
        self.assertEqual((found["ok"], found["error"]), (False, "no server"))
        self.assertIn("in-game chat", found["hint"])


if __name__ == "__main__":
    unittest.main()
