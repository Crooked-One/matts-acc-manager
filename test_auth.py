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
from app.auth import COOKIE_NAME, SESSION_TTL_SECONDS, AuthManager  # noqa: E402

# In one process with the other test files, app.main already uses the first one's folder.
DATA = Path(main.DATA_DIR)
if not re.match(r"acc-[a-z]+-test-", DATA.name):
    raise SystemExit(f"app.main uses {DATA}, which is not a test folder")

USER, PASSWORD, NEW = "boss", "first-pass", "second-pass"


class AuthTest(unittest.TestCase):
    def setUp(self):
        """A folder and an AuthManager for each test, so that no password or session
        reaches the other test files."""
        tmp = tempfile.TemporaryDirectory(dir=DATA)
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        for patch in (mock.patch.dict(os.environ, ACC_AUTH_USER=USER, ACC_AUTH_PASS=PASSWORD),
                      mock.patch.object(main, "auth", AuthManager(self.dir)),
                      mock.patch.object(main, "activity", ActivityLog(self.dir))):
            patch.start()
            self.addCleanup(patch.stop)
        self.client = self.new_client()

    # ---------- helpers ----------
    def new_client(self):
        """A browser that is not signed in and shows redirects instead of following them."""
        return TestClient(main.app, follow_redirects=False)

    def sign_in(self, password=PASSWORD, user=USER, client=None):
        return (client or self.client).post("/login", data={"username": user, "password": password})

    def assert_signed_in(self, r):
        self.assertEqual((r.status_code, r.headers["location"]), (303, "/"))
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

    def test_admin_admin_is_the_default(self):
        del os.environ["ACC_AUTH_USER"], os.environ["ACC_AUTH_PASS"]
        self.assert_refused(self.sign_in())
        self.assert_signed_in(self.sign_in("admin", "admin"))
        self.assertEqual(main.auth.current_username(), "admin")

    def test_a_wrong_password_with_an_accent_is_refused(self):
        self.assert_refused(self.sign_in("pässword"))

    def test_the_password_from_the_environment_may_have_an_accent(self):
        os.environ["ACC_AUTH_PASS"] = "pässword"
        for wrong in ("password", "pàssword"):
            self.assert_refused(self.sign_in(wrong))
        self.assert_signed_in(self.sign_in("pässword"))
        self.assertEqual(self.change(current="pàssword").status_code, 401)
        self.assertEqual(self.change(current="pässword").status_code, 200)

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
        self.assertEqual(self.change(current=PASSWORD, new="third-pass").status_code, 401)
        self.assertEqual(self.change(current=NEW, new="third-pass").status_code, 200)
        self.assert_signed_in(self.sign_in("third-pass", client=self.new_client()))

    def test_a_changed_password_wins_over_the_environment(self):
        self.sign_in()
        self.change()
        os.environ.update(ACC_AUTH_USER="other", ACC_AUTH_PASS="from-env")
        self.restart()
        self.assertEqual(main.auth.current_username(), USER)
        self.assert_refused(self.sign_in("from-env", "other", self.new_client()))
        self.assert_signed_in(self.sign_in(NEW, client=self.new_client()))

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
        for status, detail, sent in (
            (401, "Current password is incorrect", {"current": "wrong"}),
            (401, "Current password is incorrect", {"current": "wrong", "new": "abc", "confirm": "x"}),
            (422, "New password and confirmation do not match", {"confirm": NEW + "x"}),
            (422, "New password must be at least 4 characters", {"new": "abc"}),
            (422, "New password must be at least 4 characters", {"new": ""}),
        ):
            with self.subTest(sent):
                r = self.change(**sent)
                self.assertEqual((r.status_code, r.json()), (status, {"detail": detail}))
                self.assertFalse((self.dir / "auth.json").exists())
        self.assertEqual(self.log(), [f"{USER} | signed in"])
        self.assertEqual(self.change(new="abcd").status_code, 200)  # the shortest one allowed

    def test_an_incomplete_request_does_not_repeat_the_passwords(self):
        self.sign_in()
        r = self.client.post("/api/auth/password", json={"current_password": PASSWORD, "new_password": NEW})
        self.assertEqual(r.status_code, 422)
        self.assertEqual(r.json()["detail"][0]["loc"], ["body", "confirm_password"])
        self.assertNotIn(PASSWORD, r.text)
        self.assertNotIn(NEW, r.text)

    def test_the_password_cannot_be_changed_without_a_session(self):
        r = self.change()
        self.assertEqual((r.status_code, r.json()), (401, {"detail": "Not authenticated"}))
        # The middleware gave that answer. The route has a check of its own, for a session
        # that ends in between.
        body = main.PasswordChange(current_password=PASSWORD, new_password=NEW, confirm_password=NEW)
        with self.assertRaises(HTTPException) as caught:
            main.change_password(body, Request({"type": "http", "headers": []}))
        self.assertEqual((caught.exception.status_code, caught.exception.detail), (401, "Not authenticated"))
        self.assertFalse((self.dir / "auth.json").exists())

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

    def test_signing_in_works_when_the_folder_cannot_be_written(self):
        (self.dir / "a-file").write_text("")
        main.auth = AuthManager(self.dir / "a-file")
        self.assert_signed_in(self.sign_in())
        self.assertEqual(self.me(), USER)

    # ---------- damaged files ----------
    def test_only_whole_sessions_are_read_from_the_file(self):
        later = time.time() + 1000
        (self.dir / "sessions.json").write_text(json.dumps({
            "good": {"user": USER, "expires": later}, "no-user": {"expires": later},
            "no-time": {"user": USER}, "text": "x"}))
        self.restart()
        found = {t: main.auth.session_user(t) for t in ("good", "no-user", "no-time", "text")}
        self.assertEqual(found, {"good": USER, "no-user": None, "no-time": None, "text": None})

    def test_a_damaged_sessions_file_means_signing_in_again(self):
        for text in ("", "{", "[]", "null"):
            with self.subTest(text):
                self.client = self.new_client()
                self.sign_in()
                (self.dir / "sessions.json").write_text(text)
                self.restart()
                self.assertIsNone(self.me())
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
                    for password in (PASSWORD, NEW, "admin"):
                        self.assert_refused(self.sign_in(password, client=self.new_client()))
                self.assertEqual(main.auth.current_username(), "")
                self.assertEqual(path.read_bytes(), content)
        path.unlink()
        self.assert_signed_in(self.sign_in())  # deleting the file is the way back in

    def test_a_password_file_that_cannot_be_opened_refuses_every_sign_in(self):
        (self.dir / "auth.json").mkdir()
        with self.assertLogs("uvicorn.error", "ERROR"):
            self.assert_refused(self.sign_in())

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
            self.assertIn("Delete the file", logged.output[0])
            self.assertNotIn("secret", logged.output[0])

    def test_a_password_change_says_that_the_password_file_is_damaged(self):
        self.sign_in()
        (self.dir / "auth.json").write_text("{")
        with self.assertLogs("uvicorn.error", "ERROR"):
            r = self.change()
        self.assertEqual(r.status_code, 409)
        self.assertIn("auth.json cannot be read", r.json()["detail"])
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


if __name__ == "__main__":
    unittest.main()
