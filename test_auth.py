"""Automated tests for signing in and out, sessions and the password change.

Run:  .venv/bin/python test_auth.py

Uses a temporary data folder and no Docker socket, so it never touches ./data
or a running server. test_auth_flow.py is something else: it needs a server.

"""
from __future__ import annotations

import json
import os
import re
import tempfile
import threading
import time
import unittest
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

from fastapi import HTTPException  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from starlette.requests import Request  # noqa: E402

from app import main  # noqa: E402
from app.activity_log import ActivityLog  # noqa: E402
from app.auth import COOKIE_NAME, SESSION_TTL_SECONDS, AuthFileDamaged, AuthManager  # noqa: E402

# In one process with the other test files, app.main already uses the first one's folder.
DATA = Path(main.DATA_DIR)
if not re.match(r"acc-[a-z]+-test-", DATA.name):
    raise SystemExit(f"app.main uses {DATA}, which is not a test folder")

USER, PASSWORD, NEW = "boss", "first-pass", "second-pass"
SOMETHING_WRONG = "Something went wrong. Please try again, or check the container log."


class AuthTestCase(unittest.TestCase):
    """Starts each test with the login USER / PASSWORD, and nobody signed in."""

    def setUp(self):
        """A folder and an AuthManager for each test, so that no password or session
        reaches the other test files."""
        tmp = tempfile.TemporaryDirectory(dir=DATA)
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        for patch in (mock.patch.object(main, "auth", AuthManager(self.dir)),
                      mock.patch.object(main, "activity", ActivityLog(self.dir))):
            patch.start()
            self.addCleanup(patch.stop)
        main.auth.set_password(USER, PASSWORD)
        self.client = self.new_client()

    # ---------- helpers ----------
    def new_client(self):
        """A browser that is not signed in and shows redirects instead of following them."""
        return TestClient(main.app, follow_redirects=False)

    def sign_in(self, password=PASSWORD, user=USER, client=None):
        return (client or self.client).post("/login", data={"username": user, "password": password})

    def assert_signed_in(self, r, page="/"):
        self.assertEqual((r.status_code, r.headers["location"]), (303, page))
        self.assertTrue(r.cookies.get(COOKIE_NAME))

    def assert_refused(self, r):
        self.assertEqual((r.status_code, r.headers["location"]), (303, "/login?error=1"))
        self.assertNotIn("set-cookie", r.headers)

    def me(self, client=None):
        """The signed-in user, or None."""
        r = (client or self.client).get("/api/auth/me")
        if r.status_code == 401:
            return None
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["user"]

    def change(self, current=PASSWORD, new=NEW, confirm=None):
        return self.client.post("/api/auth/password", json={
            "current_password": current, "new_password": new,
            "confirm_password": new if confirm is None else confirm})

    def restart(self):
        """What a restart of the app does: everything in memory is read from the folder again."""
        main.auth = AuthManager(self.dir)

    def at(self, seconds):
        """The clock of app.auth, this many seconds from now."""
        now = time.time() + seconds
        return mock.patch("app.auth.time", SimpleNamespace(time=lambda: now))

    def stored(self):
        return json.loads((self.dir / "sessions.json").read_text())

    def log(self):
        """What was logged, without the times."""
        path = self.dir / "log" / "manager.log"
        lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
        return [line.split(" | ", 1)[1] for line in lines]

    def files(self):
        """What the folder holds, without the manager log."""
        return {p.name: p.read_bytes() for p in self.dir.iterdir() if p.is_file()}


class AuthTest(AuthTestCase):
    # ---------- what needs a session ----------
    def test_without_a_session_only_the_login_page_and_its_files_are_served(self):
        for path in ("/login", "/static/styles.css"):
            self.assertEqual(self.client.get(path).status_code, 200, path)
        for path in ("/api/auth/me", "/api/status", "/api/config", "/api/live", "/api/nothing"):
            r = self.client.get(path)
            self.assertEqual((r.status_code, r.json()), (401, {"detail": "Not authenticated"}), path)
        for path in ("/", "/nothing"):
            r = self.client.get(path)
            self.assertEqual((r.status_code, r.headers["location"]), (303, "/login"), path)

    def test_a_made_up_cookie_is_not_a_session(self):
        self.client.cookies.set(COOKIE_NAME, "made-up")
        self.assertIsNone(self.me())

    # ---------- signing in ----------
    def test_the_right_password_signs_in(self):
        r = self.sign_in()
        self.assert_signed_in(r)
        cookie = r.headers["set-cookie"].lower()
        for part in ("httponly", "samesite=lax", "path=/", f"max-age={SESSION_TTL_SECONDS}"):
            self.assertIn(part, cookie)
        r = self.client.get("/api/auth/me")
        self.assertEqual((r.status_code, r.json()), (200, {"user": USER, "version": main.APP_VERSION}))
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.log(), [f"{USER} | signed in"])

    def test_spaces_around_the_name_are_ignored_but_not_around_the_password(self):
        self.assert_signed_in(self.sign_in(user=f" {USER} "))
        self.assert_refused(self.sign_in(PASSWORD + " ", client=self.new_client()))

    def test_a_wrong_name_or_password_does_not_sign_in(self):
        for user, password in ((USER, "wrong"), (USER, ""), (USER, PASSWORD.upper()),
                               ("other", PASSWORD), ("", PASSWORD), ("", "")):
            with self.subTest(user=user, password=password):
                self.assert_refused(self.sign_in(password, user))
                self.assertIsNone(self.me())
        self.assertEqual(self.log(), [])
        self.assertFalse((self.dir / "sessions.json").exists())

    def test_sign_in_takes_only_a_small_plain_form(self):
        """Anyone can send to /login, so nothing large or stored on disk may be accepted there."""
        good = {"username": USER, "password": PASSWORD}
        form = {"content-type": "application/x-www-form-urlencoded"}
        big = b"username=" + b"a" * main.LOGIN_MAX_BYTES
        for name, status, body in (
            ("no form", 415, {}),
            ("JSON", 415, {"json": good}),
            ("file upload", 415, {"data": good, "files": {"file": ("a.bin", b"x")}}),
            ("too large", 413, {"content": big, "headers": form}),
            ("too large, size not declared", 413, {"content": iter([big[:5000], big[5000:]]), "headers": form}),
            ("not UTF-8", 400, {"content": b"username=\xff", "headers": form}),
            ("too many fields", 400, {"content": b"a=1&" * 11, "headers": form}),
        ):
            with self.subTest(name), mock.patch.object(Request, "form", side_effect=AssertionError("parsed")):
                r = self.client.post("/login", **body)
                self.assertEqual(r.status_code, status)
                self.assertNotIn("set-cookie", r.headers)
        self.assertEqual(self.log(), [])
        self.assert_signed_in(self.sign_in())

    def test_a_wrong_password_with_an_accent_is_refused(self):
        self.assert_refused(self.sign_in("pässword"))

    # ---------- signing out ----------
    def test_logout_ends_this_session_only(self):
        other = self.new_client()
        self.sign_in()
        self.sign_in(client=other)
        token = self.client.cookies[COOKIE_NAME]
        r = self.client.get("/logout")
        self.assertEqual((r.status_code, r.headers["location"]), (303, "/login"))
        self.assertNotIn(COOKIE_NAME, self.client.cookies)
        self.assertEqual(self.me(other), USER)

        # The token is dead, not only gone from this browser, and a restart does not revive it.
        self.client.cookies.set(COOKIE_NAME, token)
        self.assertIsNone(self.me())
        self.restart()
        self.assertIsNone(self.me())
        self.assertEqual(self.me(other), USER)

    def test_logout_without_a_session_goes_to_the_login_page(self):
        r = self.client.get("/logout")
        self.assertEqual((r.status_code, r.headers["location"]), (303, "/login"))

    # ---------- changing the password ----------
    def test_the_new_password_replaces_the_old_one(self):
        self.sign_in()
        r = self.change()
        self.assertEqual((r.status_code, r.json()), (200, {"ok": True, "user": USER}))
        self.assertEqual(self.log()[-1], f"{USER} | changed account password")
        self.assertEqual(self.me(), USER)  # still signed in
        for when in ("at once", "after a restart"):
            with self.subTest(when):
                self.assert_refused(self.sign_in(PASSWORD, client=self.new_client()))
                self.assert_refused(self.sign_in(NEW, user="other", client=self.new_client()))
                self.assert_signed_in(self.sign_in(NEW, client=self.new_client()))
            self.restart()
        # And it can be changed again, now from the stored one.
        self.assertEqual(self.change(current=PASSWORD, new="third-pass").status_code, 403)
        self.assertEqual(self.change(current=NEW, new="third-pass").status_code, 200)
        self.assert_signed_in(self.sign_in("third-pass", client=self.new_client()))

    def test_a_change_leaves_other_sessions_alone(self):
        other = self.new_client()
        self.sign_in()
        self.sign_in(client=other)
        self.change()
        self.restart()
        self.assertEqual((self.me(), self.me(other)), (USER, USER))

    def test_an_installation_that_already_stored_admin_admin_is_left_alone(self):
        main.auth.set_password("admin", "admin")
        self.assert_signed_in(self.sign_in("admin", "admin"))
        self.assertEqual(self.me(), "admin")

    def test_the_password_itself_is_not_stored(self):
        main.auth.set_password(USER, NEW)
        first = (self.dir / "auth.json").read_text()
        self.assertNotIn(NEW, first)
        main.auth.set_password(USER, NEW)
        again = json.loads((self.dir / "auth.json").read_text())
        self.assertNotEqual(again["salt"], json.loads(first)["salt"])
        self.assertNotEqual(again["password_hash"], json.loads(first)["password_hash"])

    def test_a_new_password_may_hold_any_characters(self):
        self.sign_in()
        self.assertEqual(self.change(new="pässwörd ✓").status_code, 200)
        self.assert_signed_in(self.sign_in("pässwörd ✓", client=self.new_client()))
        self.assert_refused(self.sign_in("passwörd ✓", client=self.new_client()))

    def test_a_refused_change_leaves_the_password_alone(self):
        self.sign_in()
        before = self.files()
        for status, detail, sent in (
            (403, "Current password is incorrect", {"current": "wrong"}),  # 401 would lead to the login page
            (403, "Current password is incorrect", {"current": "wrong", "new": "abc", "confirm": "x"}),
            (422, "New password and confirmation do not match", {"confirm": NEW + "x"}),
            (422, "New password and confirmation do not match", {"new": "admin", "confirm": "x"}),
            (422, "The default password cannot be used", {"new": "admin"}),
            (422, "New password must be at least 4 characters", {"new": "abc"}),
            (422, "New password must be at least 4 characters", {"new": ""}),
        ):
            with self.subTest(sent):
                r = self.change(**sent)
                self.assertEqual((r.status_code, r.json()), (status, {"detail": detail}))
                self.assertEqual(self.files(), before)
        self.assertEqual(self.log(), [f"{USER} | signed in"])
        self.assertEqual(self.change(new="abcd").status_code, 200)  # the shortest one allowed
        for new in ("abcd", "Admin", "admin "):  # the current one again, and what only looks like the default
            self.assertEqual(self.change(current="abcd", new=new).status_code, 200, new)
            self.assertEqual(self.change(current=new, new="abcd").status_code, 200, new)

    def test_an_incomplete_request_does_not_repeat_the_passwords(self):
        self.sign_in()
        r = self.client.post("/api/auth/password", json={"current_password": PASSWORD, "new_password": NEW})
        self.assertEqual(r.status_code, 422)
        self.assertEqual(r.json()["detail"][0]["loc"], ["body", "confirm_password"])
        self.assertNotIn(PASSWORD, r.text)
        self.assertNotIn(NEW, r.text)

    def test_the_password_cannot_be_changed_without_a_session(self):
        before = self.files()
        r = self.change()
        self.assertEqual((r.status_code, r.json()), (401, {"detail": "Not authenticated"}))
        # The middleware gave that answer. The route has a check of its own, for a session
        # that ends in between.
        body = main.PasswordChange(current_password=PASSWORD, new_password=NEW, confirm_password=NEW)
        with self.assertRaises(HTTPException) as caught:
            main.change_password(body, Request({"type": "http", "headers": []}))
        self.assertEqual((caught.exception.status_code, caught.exception.detail), (401, "Not authenticated"))
        self.assertEqual(self.files(), before)

    # ---------- sessions ----------
    def test_a_session_survives_a_restart(self):
        self.sign_in()
        self.restart()
        self.assertEqual(self.me(), USER)

    def test_a_session_ends_after_its_time(self):
        self.sign_in()
        with self.at(SESSION_TTL_SECONDS - 60):
            self.assertEqual(self.me(), USER)
        with self.at(SESSION_TTL_SECONDS + 60):
            self.assertIsNone(self.me())
            self.assertEqual(self.client.get("/").headers["location"], "/login")
        self.assertIsNone(self.me())  # forgotten, not only refused

    def test_expired_sessions_are_dropped_at_a_restart(self):
        self.sign_in()
        with self.at(SESSION_TTL_SECONDS + 60):
            self.restart()
        self.assertIsNone(self.me())

    def test_expired_sessions_are_removed_from_the_file_at_the_next_sign_in(self):
        self.sign_in()
        old = self.client.cookies[COOKIE_NAME]
        self.assertEqual(list(self.stored()), [old])
        with self.at(SESSION_TTL_SECONDS + 60):
            new = main.auth.create_session(USER)
        self.assertEqual(list(self.stored()), [new])

    def test_signing_in_works_when_sessions_cannot_be_stored(self):
        with mock.patch("app.auth.open", side_effect=OSError("read-only"), create=True):
            self.assert_signed_in(self.sign_in())
        self.assertEqual(self.me(), USER)
        self.assertEqual(list(self.files()), ["auth.json"])

    # ---------- damaged files ----------
    def test_only_whole_sessions_are_read_from_the_file(self):
        later = time.time() + 1000
        (self.dir / "sessions.json").write_text(json.dumps({
            "good": {"user": USER, "expires": later}, "no-user": {"expires": later},
            "no-time": {"user": USER}, "text": "x",
            "time-is-text": {"user": USER, "expires": "soon"}, "time-is-null": {"user": USER, "expires": None},
            "time-is-list": {"user": USER, "expires": [later]}, "user-is-list": {"user": [USER], "expires": later}}))
        damaged = set(self.stored()) - {"good"}
        with self.assertLogs("uvicorn.error", "ERROR") as logged:
            self.restart()
        self.assertIn(f"Sessions ended: {len(damaged)}.", logged.output[0])
        self.assertNotIn("no-user", logged.output[0])  # tokens are secret
        self.assertEqual(list(self.stored()), ["good"])
        self.assertEqual(main.auth.session_user("good"), USER)
        self.assertEqual({t for t in damaged if main.auth.lost_to_damage(t)}, damaged)
        self.assertFalse(main.auth.lost_to_damage("good") or main.auth.lost_to_damage("other"))
        with self.assertNoLogs("uvicorn.error"):
            self.restart()  # nothing is damaged any more

    def test_an_expired_session_is_not_damage(self):
        (self.dir / "sessions.json").write_text(json.dumps({"old": {"user": USER, "expires": 1}}))
        with self.assertNoLogs("uvicorn.error"):
            self.restart()
        self.assertFalse(main.auth.lost_to_damage("old"))

    def test_only_a_browser_that_damage_signed_out_is_told_and_only_once(self):
        told, other, kept = "/?sessions-damaged", self.new_client(), self.new_client()
        self.assert_signed_in(self.sign_in())
        self.assert_signed_in(self.sign_in(client=kept))
        sessions = self.stored()
        sessions[self.client.cookies[COOKIE_NAME]]["expires"] = "soon"
        (self.dir / "sessions.json").write_text(json.dumps(sessions))
        with self.assertLogs("uvicorn.error", "ERROR"):
            self.restart()
        self.assertEqual((self.me(), self.me(kept)), (None, USER))
        self.assert_refused(self.sign_in("wrong"))
        self.assert_signed_in(self.sign_in(client=other))
        self.assert_signed_in(self.sign_in(), told)
        self.assert_signed_in(self.sign_in())

    def test_a_first_password_comes_before_the_message(self):
        self.sign_in()
        (self.dir / "sessions.json").write_text("{")
        (self.dir / "auth.json").unlink()
        with self.assertLogs("uvicorn.error", "ERROR"):
            self.restart()
        self.assert_signed_in(self.sign_in("admin", "admin"), "/new-password")

    def test_a_damaged_sessions_file_means_signing_in_again(self):
        for content in (b"", b"{", b'{"t":', b"[]", b"null", b"\xff\xfe{}", b"[" * 200_000):
            with self.subTest(content[:10]):
                self.client = self.new_client()
                self.sign_in()
                (self.dir / "sessions.json").write_bytes(content)
                with self.assertLogs("uvicorn.error", "ERROR") as logged:
                    self.restart()
                self.assertIn("Sessions ended: all.", logged.output[0])
                self.assertEqual(self.stored(), {})
                self.assertIsNone(self.me())
                self.assert_signed_in(self.sign_in(client=self.new_client()))
                self.assert_signed_in(self.sign_in(), "/?sessions-damaged")
                self.assert_signed_in(self.sign_in())

    def test_a_damaged_sessions_file_that_cannot_be_replaced_does_not_stop_the_app(self):
        (self.dir / "sessions.json").write_text("{")
        with mock.patch.object(AuthManager, "_write", side_effect=OSError("read-only")):
            with self.assertLogs("uvicorn.error", "ERROR"):
                self.restart()
            self.assert_signed_in(self.sign_in())

    def test_a_damaged_password_file_refuses_every_sign_in(self):
        path = self.dir / "auth.json"
        main.auth.set_password(USER, NEW)
        whole = path.read_text()
        good = json.loads(whole)
        damaged = [b"", b"{", b"{}", b"[]", b"null", b"\xff\xfe", whole[:len(whole) // 2].encode()]
        damaged += [json.dumps({k: v for k, v in good.items() if k != gone}).encode()
                    for gone in ("username", "salt", "password_hash")]
        damaged += [json.dumps({**good, **bad}).encode() for bad in (
            {"username": ""}, {"username": 1}, {"salt": "xyz"}, {"salt": 1},
            {"password_hash": good["password_hash"][:20]}, {"password_hash": "ä"},
            {"iterations": 0}, {"iterations": "many"}, {"iterations": None})]
        for content in damaged:
            with self.subTest(content):
                path.write_bytes(content)
                with self.assertLogs("uvicorn.error", "ERROR"):
                    self.restart()
                    for user, password in ((USER, PASSWORD), (USER, NEW), ("admin", "admin")):
                        self.assert_refused(self.sign_in(password, user, self.new_client()))
                self.assertEqual(main.auth.current_username(), "")
                self.assertEqual(path.read_bytes(), content)
        path.unlink()  # deleting the file is the way back in
        self.assert_signed_in(self.sign_in("admin", "admin"), "/new-password")

    def test_a_password_file_that_cannot_be_opened_refuses_every_sign_in(self):
        self.sign_in()
        (self.dir / "auth.json").unlink()
        (self.dir / "auth.json").mkdir()
        with self.assertLogs("uvicorn.error", "ERROR"):
            self.assert_refused(self.sign_in("admin", "admin", self.new_client()))
        self.assertEqual(self.me(), USER)  # who is signed in keeps working, and is not asked for a password

    def test_only_a_missing_password_file_means_the_default_login(self):
        for error, missing in ((FileNotFoundError, True), (NotADirectoryError, True),
                               (PermissionError, False), (OSError, False)):
            with self.subTest(error), mock.patch.object(Path, "stat", side_effect=error), \
                    mock.patch.object(Path, "read_text", side_effect=error):
                self.assertEqual(main.auth.must_change_password(), missing)
                try:
                    self.assertEqual((main.auth._persisted(), missing), (None, True))
                except AuthFileDamaged:
                    self.assertFalse(missing)

    def test_a_damaged_password_file_is_logged_without_its_contents_or_a_flood(self):
        (self.dir / "auth.json").write_text('{"username": "secret-name", "salt": "secret-salt"')
        with self.assertLogs("uvicorn.error", "ERROR") as at_start:
            self.restart()
        with self.assertLogs("uvicorn.error", "ERROR") as at_sign_in:
            for _ in range(5):
                self.sign_in()
        with self.at(3600), self.assertLogs("uvicorn.error", "ERROR") as later:
            self.sign_in()
        for logged in (at_start, at_sign_in, later):
            self.assertEqual(len(logged.output), 1)
            self.assertIn("auth.json", logged.output[0])
            self.assertIn("Delete the file to reset the login to admin / admin", logged.output[0])
            self.assertNotIn("secret", logged.output[0])

    def test_a_password_change_that_fails_says_so_and_logs_the_reason(self):
        self.sign_in()
        before = self.files()
        with mock.patch("app.auth.os.fsync", side_effect=OSError(28, "No space left on device")), \
                self.assertLogs("uvicorn.error", "ERROR") as logged:
            r = self.change()
        self.assertEqual((r.status_code, r.json()), (500, {"detail": SOMETHING_WRONG}))
        self.assertIn("No space left on device", logged.output[0])
        self.assertEqual(self.files(), before)

        (self.dir / "auth.json").write_text("{")
        with self.assertLogs("uvicorn.error", "ERROR") as logged:
            r = self.change()
        self.assertEqual((r.status_code, r.json()), (500, {"detail": SOMETHING_WRONG}))
        self.assertIn("cannot be read or is incomplete", logged.output[0])
        self.assertEqual((self.dir / "auth.json").read_text(), "{")
        self.assertEqual(self.me(), USER)  # still signed in

    def test_an_interrupted_password_change_keeps_the_old_password(self):
        main.auth.set_password(USER, NEW)
        for step in ("fsync", "replace"):
            with self.subTest(step), mock.patch(f"app.auth.os.{step}", side_effect=OSError("disk full")):
                with self.assertRaises(OSError):
                    main.auth.set_password(USER, "third-pass")
            self.assertEqual([p.name for p in self.dir.glob("auth.json*")], ["auth.json"])
            self.assert_refused(self.sign_in("third-pass", client=self.new_client()))
            self.assert_signed_in(self.sign_in(NEW, client=self.new_client()))


class Untouched:
    """In place of a part of the app that must not be used."""

    def __getattr__(self, name):
        raise AssertionError(f"{name} was used")


class FirstPasswordTest(AuthTestCase):
    """Without auth.json the login is admin / admin, and a session can only change that."""

    def setUp(self):
        super().setUp()
        (self.dir / "auth.json").unlink()
        self.assert_signed_in(self.sign_in("admin", "admin"), "/new-password")

    def first(self, new=NEW, confirm=None, client=None):
        return (client or self.client).post("/api/auth/first-password", json={
            "new_password": new, "confirm_password": new if confirm is None else confirm})

    def signed_in_as(self, name):
        client = self.new_client()
        client.cookies.set(COOKIE_NAME, main.auth.create_session(name))
        return client

    def assert_still_required(self, *clients):
        """Now and after a restart: nothing was stored, and every session leads to the new page."""
        for _ in range(2):
            self.assertFalse((self.dir / "auth.json").exists())
            for client in clients or [self.client]:
                self.assertEqual(client.get("/").headers["location"], "/new-password")
            self.assert_signed_in(self.sign_in("admin", "admin", self.new_client()), "/new-password")
            self.restart()

    # ---------- what is refused ----------
    def test_every_route_but_three_is_refused_and_does_nothing(self):
        parts = ("store", "live", "presets", "docker", "api", "activity")
        before, seen = self.files(), set()
        with mock.patch.multiple(main, **{name: Untouched() for name in parts}):
            for route in main.app.routes:
                path = re.sub(r"\{.*?\}", "event", route.path)
                if path in ("/login", "/static"):  # open to everyone
                    continue
                for method in getattr(route, "methods", None) or ["GET"]:
                    if (method, path) in (("GET", "/new-password"), ("POST", "/api/auth/first-password"),
                                          ("GET", "/logout")):
                        continue
                    seen.add((method, path))
                    with self.subTest(method=method, path=path):
                        r = self.client.request(method, path, json={"action": "restart", "data": {}})
                        if path.startswith("/api/"):
                            self.assertEqual(r.status_code, 401)
                            self.assertEqual(r.json(), {"detail": "The default password must be changed first"})
                        else:
                            self.assertEqual((r.status_code, r.headers["location"]), (303, "/new-password"))
        for route in (("GET", "/"), ("GET", "/api/config/event"), ("PUT", "/api/config/event/save"),
                      ("POST", "/api/docker"), ("POST", "/api/auth/password"), ("GET", "/openapi.json")):
            self.assertIn(route, seen)  # the loop did not pass by what matters
        self.assertEqual(self.files(), before)

    def test_where_each_page_leads(self):
        out = self.new_client()
        r = self.client.get("/new-password")
        self.assertEqual((r.status_code, r.headers["cache-control"]), (200, "no-store"))
        for client, path, to in ((self.client, "/login", "/new-password"), (self.client, "/nothing", "/new-password"),
                                 (out, "/", "/login"), (out, "/new-password", "/login")):
            r = client.get(path)
            self.assertEqual((r.status_code, r.headers["location"]), (303, to), path)
        self.first()
        self.assertEqual(self.client.get("/new-password").headers["location"], "/")
        self.assertEqual(out.get("/new-password").headers["location"], "/login")
        for path in ("/", "/login"):  # asked again each time, or a browser would show an old copy
            r = self.client.get(path)
            self.assertEqual((r.status_code, r.headers["cache-control"]), (200, "no-cache"), path)

    def test_signing_out_changes_nothing(self):
        self.assertEqual(self.client.get("/logout").headers["location"], "/login")
        self.assertIsNone(self.me())
        self.sign_in("admin", "admin")
        self.assert_still_required()

    def test_the_environment_has_no_effect(self):
        with mock.patch.dict(os.environ, ACC_AUTH_USER=USER, ACC_AUTH_PASS=PASSWORD):
            self.restart()
            self.assert_refused(self.sign_in(client=self.new_client()))
            self.assert_still_required()
            self.first()
            self.assert_refused(self.sign_in(client=self.new_client()))
            self.assert_signed_in(self.sign_in(NEW, "admin", self.new_client()))

    # ---------- the change ----------
    def test_the_change_opens_the_app_for_this_session_only(self):
        other = self.signed_in_as("admin")
        r = self.first()
        self.assertEqual((r.status_code, r.json()), (200, {"ok": True}))
        for _ in range(2):  # at once and after a restart
            self.assertEqual((self.me(), self.me(other)), ("admin", None))
            self.assertEqual(self.client.get("/").status_code, 200)
            self.assertEqual(other.get("/").headers["location"], "/login")
            self.assertEqual(list(self.stored()), [self.client.cookies[COOKIE_NAME]])
            self.assert_refused(self.sign_in("admin", "admin", self.new_client()))
            self.restart()
        self.assert_signed_in(self.sign_in(NEW, "admin", self.new_client()))
        self.assertEqual(self.log()[:2], ["admin | signed in", "admin | changed account password"])

        (self.dir / "auth.json").unlink()  # the password was forgotten: asked again, without a restart
        self.assert_still_required()

    def test_a_session_with_an_old_name_becomes_admin(self):
        self.client = self.signed_in_as(USER)
        self.assertEqual(self.first().status_code, 200)
        for _ in range(2):
            self.assertEqual(self.me(), "admin")
            self.restart()
        self.assertEqual(self.log()[-1], "admin | changed account password")
        self.assertEqual(self.change(current=NEW, new="third-pass").status_code, 200)
        self.assert_signed_in(self.sign_in("third-pass", "admin", self.new_client()))

    def test_a_password_that_is_not_allowed_changes_nothing(self):
        for detail, new, confirm in (
            ("New password and confirmation do not match", NEW, NEW + "x"),
            ("New password and confirmation do not match", "abc", "admin"),
            ("New password must be at least 4 characters", "abc", "abc"),
            ("New password must be at least 4 characters", "", ""),
            ("New password must be different from the current one", "admin", "admin"),
        ):
            with self.subTest(new=new, confirm=confirm):
                r = self.first(new, confirm)
                self.assertEqual((r.status_code, r.json()), (422, {"detail": detail}))
        self.assert_still_required()
        self.assertEqual(self.first("Admin").status_code, 200)

    def test_only_json_is_accepted(self):
        """The cookie also goes along with requests from pages on other ports of this host. They
        cannot send JSON without asking the server first, and it does not allow that."""
        body = json.dumps({"new_password": NEW, "confirm_password": NEW})
        for sent in ({"content": body, "headers": {"content-type": "text/plain"}}, {"content": body},
                     {"data": {"new_password": NEW, "confirm_password": NEW}}, {}):
            with self.subTest(sent):
                r = self.client.post("/api/auth/first-password", **sent)
                self.assertEqual(r.status_code, 422)
                self.assertNotIn(NEW, r.text)
        r = self.client.options("/api/auth/first-password", headers={
            "origin": "http://testserver:81", "access-control-request-method": "POST"})
        self.assertNotIn("access-control-allow-origin", r.headers)
        self.assert_still_required()

    # ---------- more than one submission ----------
    def test_only_the_first_password_counts(self):
        other = self.signed_in_as("admin")
        self.first()
        before = self.files()
        for name, client, new, status in (
            ("the same again, after a lost answer", self.client, NEW, 200),
            ("another one from this browser", self.client, "third-pass", 409),
            ("the same from a browser that was signed out", other, NEW, 401),
            ("another one from there", other, "third-pass", 401),
            ("the same without a session", self.new_client(), NEW, 401),
        ):
            with self.subTest(name):
                self.assertEqual(self.first(new, client=client).status_code, status)
                self.assertEqual(self.files(), before)
        self.assertEqual(self.log().count("admin | changed account password"), 1)
        self.assertIsNone(self.me(other))

    def test_simultaneous_submissions(self):
        """Two windows of each of three browsers, all at the same moment."""
        browsers = [self.signed_in_as("admin") for _ in range(3)]
        start, answers = threading.Barrier(6), {}

        def submit(new, token):
            client = self.new_client()
            client.cookies.set(COOKIE_NAME, token)
            start.wait()
            answers[new] = (self.first(new, client=client).status_code, token)

        threads = [threading.Thread(target=submit, args=(f"pass-{n}", browsers[n % 3].cookies[COOKIE_NAME]))
                   for n in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        won = [new for new, (status, _) in answers.items() if status == 200]
        self.assertEqual(len(won), 1, answers)
        self.assertEqual({status for new, (status, _) in answers.items() if new != won[0]} - {401, 409}, set())
        for _ in range(2):
            self.assertEqual([p for p in answers if main.auth.verify("admin", p)], won)
            self.assertEqual(list(self.stored()), [answers[won[0]][1]])
            self.restart()

    def test_nobody_gets_in_with_the_default_password_during_the_change(self):
        write, found = main.auth._write, []
        thread = threading.Thread(target=lambda: found.append(main.auth.sign_in("admin", "admin")))

        def slow_write(*files):
            thread.start()
            thread.join(0.2)  # as far as it gets while the password is being written
            write(*files)

        with mock.patch.object(main.auth, "_write", slow_write):
            self.assertEqual(self.first().status_code, 200)
            thread.join()
        self.assertEqual(found, [None])
        self.assertEqual(len(self.stored()), 1)

    def test_an_ended_session_gets_nothing_while_the_change_is_written(self):
        """Asked at every step, from before the first file is replaced until after the last."""
        browsers = [self.new_client(), self.signed_in_as("admin")]
        browsers[0].cookies.set(COOKIE_NAME, self.client.cookies[COOKIE_NAME])
        replace, seen = os.replace, []

        def look():
            seen.append([c.get("/api/auth/me").status_code for c in browsers])

        def replace_and_look(source, target):
            look()
            replace(source, target)
            look()

        with mock.patch("app.auth.os.replace", replace_and_look):
            self.assertEqual(self.first().status_code, 200)
        self.assertEqual(seen, [[401, 401], [401, 401], [401, 401], [200, 401]])

    def test_a_request_during_which_the_change_happens_is_refused(self):
        """The middleware asks two questions. The whole change fits between them, or after both."""
        for question in ("session_user", "must_change_password"):
            with self.subTest(question):
                (self.dir / "auth.json").unlink(missing_ok=True)
                staying, other = main.auth.create_session("admin"), self.signed_in_as("admin")
                real, outcome = getattr(main.auth, question), []

                def answer_then_change(*args):
                    answer = real(*args)
                    asked.stop()
                    outcome.append(main.auth.set_first_password(staying, NEW))
                    return answer

                asked = mock.patch.object(main.auth, question, answer_then_change)
                asked.start()
                r = other.get("/api/auth/me")
                self.assertEqual((outcome, r.status_code), (["changed"], 401))

    # ---------- failures ----------
    def test_a_failed_write_changes_nothing(self):
        other = self.signed_in_as("admin")
        replace = os.replace

        def no_password_file(source, target):
            if Path(target).name == "auth.json":
                raise OSError(28, "No space left on device")
            replace(source, target)

        before = self.stored()
        for step, how in (("fsync", OSError(28, "No space left on device")),
                          ("replace", OSError(28, "No space left on device")), ("replace", no_password_file)):
            with self.subTest(step, how=how), mock.patch(f"app.auth.os.{step}", side_effect=how), \
                    self.assertLogs("uvicorn.error", "ERROR") as logged:
                r = self.first()
            self.assertEqual((r.status_code, r.json()), (500, {"detail": SOMETHING_WRONG}))
            self.assertEqual(len(logged.output), 1)
            self.assertIn("No space left on device", logged.output[0])
            self.assertNotIn(NEW, logged.output[0])
            self.assertEqual(self.stored(), before)
            self.assertEqual(list(self.files()), ["sessions.json"])  # no temporary files
        self.assert_still_required(self.client, other)
        self.assertEqual(self.first().status_code, 200)

    def test_a_change_that_fails_leaves_every_session_alone(self):
        """Whichever file operation fails. A sign-in and a sign-out that had to wait count as usual."""
        self.client = self.signed_in_as(USER)  # it must not keep the name that the change gives it
        other = self.signed_in_as("admin")
        for step, failing in (("fsync", 1), ("fsync", 2), ("replace", 1), ("replace", 2)):
            with self.subTest(step=step, failing=failing):
                expected = self.stored()
                leaving = main.auth.create_session("admin")
                real, calls, during, came = getattr(os, step), [], [], []
                waiting = [threading.Thread(target=lambda: came.append(main.auth.sign_in("admin", "admin"))),
                           threading.Thread(target=main.auth.destroy_session, args=(leaving,))]

                def fail(*args):
                    calls.append(args)
                    if len(calls) != failing:
                        return real(*args)
                    for t in waiting:
                        t.start()
                        t.join(0.05)  # as far as it gets
                    # Refused as before the change. The page then opens /login
                    during.extend(other.get(path) for path in ("/api/config", "/login"))
                    raise OSError(28, "No space left on device")

                with mock.patch(f"app.auth.os.{step}", fail), self.assertLogs("uvicorn.error", "ERROR"):
                    self.assertEqual(self.first().status_code, 500)
                    for t in waiting:
                        t.join()
                self.assertEqual(during[0].json(), {"detail": "The default password must be changed first"})
                self.assertEqual(during[1].headers["location"], "/new-password")
                self.assertEqual({t: s["user"] for t, s in self.stored().items()},
                                 {**{t: s["user"] for t, s in expected.items()}, came[0]: "admin"})
                self.assertEqual(main.auth._sessions, self.stored())
                for _ in range(2):  # at once and after a restart
                    for client in (self.client, other):
                        self.assertEqual(client.get("/login").headers["location"], "/new-password")
                    self.assertEqual(main.auth.session_user(self.client.cookies[COOKIE_NAME]), USER)
                    main.auth.set_password("admin", NEW)  # as if auth.json came back from a backup
                    self.assertEqual((self.me(), self.me(other)), (USER, "admin"))
                    (self.dir / "auth.json").unlink()
                    self.restart()
        self.assertEqual(self.first().status_code, 200)
        self.assertEqual((self.me(), self.me(other)), ("admin", None))

    def test_the_sessions_end_before_the_password_changes(self):
        """If the app is killed in between, people sign in again. The other way round, sessions
        that were ended would come back."""
        with mock.patch("app.auth.os.replace", side_effect=os.replace) as replaced:
            self.first()
        self.assertEqual([Path(c.args[1]).name for c in replaced.call_args_list], ["sessions.json", "auth.json"])

    def test_a_folder_that_cannot_be_written(self):
        (self.dir / "a-file").write_text("")
        main.auth = AuthManager(self.dir / "a-file")
        self.assert_signed_in(self.sign_in("admin", "admin"), "/new-password")
        with self.assertLogs("uvicorn.error", "ERROR"):
            self.assertEqual(self.first().json(), {"detail": SOMETHING_WRONG})
        self.assertEqual(self.client.get("/").headers["location"], "/new-password")

    def test_a_password_file_that_became_damaged_is_not_replaced(self):
        (self.dir / "auth.json").write_text("{")
        with self.assertLogs("uvicorn.error", "ERROR") as logged:
            for _ in range(3):
                r = self.first()
                self.assertEqual((r.status_code, r.json()), (500, {"detail": SOMETHING_WRONG}))
        self.assertEqual(len(logged.output), 1)  # not once for each try
        self.assertEqual((self.dir / "auth.json").read_text(), "{")
        self.assertEqual(self.client.get("/").status_code, 200)  # who is signed in keeps working


if __name__ == "__main__":
    unittest.main()
