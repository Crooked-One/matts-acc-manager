"""Automated tests for saving a config tab after its file was changed elsewhere (issue #49).

Run:  .venv/bin/python test_config_save.py

Uses a temporary data folder and no Docker socket, so it never touches ./data
or a running server.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import threading
import time
import unittest
from pathlib import Path

# app.main reads these when it is imported, so set them first.
_TMP = tempfile.TemporaryDirectory(prefix="acc-save-test-")
DATA = Path(_TMP.name)
os.environ["ACC_DATA_DIR"] = str(DATA)
os.environ["DOCKER_SOCKET"] = str(DATA / "no-docker.sock")
os.environ.pop("ACC_CONFIG_DIR", None)

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.auth import COOKIE_NAME  # noqa: E402
from app.config_compare import combine, compare, same  # noqa: E402
from app.config_store import CONFIG_FILES, ConfigChanged, default_for  # noqa: E402

# In one process with the other test files, app.main already uses the first one's folder.
DATA = Path(main.DATA_DIR)
if not DATA.name.startswith(("acc-save-test-", "acc-rules-test-", "acc-preset-test-")):
    raise SystemExit(f"app.main uses {DATA}, which is not a test folder")

EVENT = {"track": "monza", "ambientTemp": 24, "rain": 0.1, "configVersion": 1,
         "sessions": [{"sessionType": "Q", "sessionDurationMinutes": 10},
                      {"sessionType": "R", "sessionDurationMinutes": 30}]}
SETTINGS = {"serverName": "Mine", "adminPassword": "SECRET-old", "password": "", "maxCarSlots": 20}


class ConfigSaveTest(unittest.TestCase):
    def setUp(self):
        for name in ("cfg", "cfg-backups", "presets", "log"):
            shutil.rmtree(DATA / name, ignore_errors=True)
        self.client = self.new_client()
        self.put("event", EVENT)
        self.put("settings", SETTINGS)

    # ---------- helpers ----------
    def new_client(self):
        client = TestClient(main.app)
        client.cookies.set(COOKIE_NAME, main.auth.create_session("tester"))
        return client

    def put(self, section, value):
        """Change a live file as something outside the app would: no backup, no log line."""
        text = value if isinstance(value, str) else json.dumps(value)
        path = DATA / "cfg" / CONFIG_FILES[section]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"\xff\xfe" + text.encode("utf-16-le"))

    def file(self, section="event"):
        return json.loads((DATA / "cfg" / CONFIG_FILES[section]).read_bytes().decode("utf-16"))

    def backups(self):
        return sorted((DATA / "cfg-backups").glob("*")) if (DATA / "cfg-backups").is_dir() else []

    def log(self):
        log = DATA / "log" / "manager.log"
        return log.read_text(encoding="utf-8").splitlines() if log.is_file() else []

    def load(self, section="event"):
        """What a tab keeps when it loads a section."""
        r = self.client.get(f"/api/config/{section}")
        self.assertEqual(r.status_code, 200, r.text)
        return {"version": r.headers["X-Config-Version"], "base": r.json()}

    def save(self, tab, data, changed, section="event", client=None, **answer):
        return (client or self.client).put(f"/api/config/{section}/save", json={
            **tab, "data": data, "changed": changed, **answer})

    def edit(self, tab, section="event", **values):
        """Save a tab in which the user changed `values`; None removes a setting."""
        data = {k: v for k, v in {**tab["base"], **values}.items() if v is not None}
        return self.save(tab, data, list(values), section)

    def assert_asked(self, r, before, **groups):
        """409 with these settings in each group, and nothing written, backed up or logged."""
        self.assertEqual(r.status_code, 409, r.text)
        found = r.json()["detail"]["changed"]
        self.assertEqual({g: [s["key"] for s in found["settings"] if s["group"] == g]
                          for g in ("conflict", "elsewhere", "yours")},
                         {"conflict": [], "elsewhere": [], "yours": [], **groups})
        self.assertEqual(self.everything(), before)
        return found

    def everything(self):
        files = [p for d in ("cfg", "cfg-backups") if (DATA / d).is_dir() for p in sorted((DATA / d).glob("*"))]
        return {p.name: p.read_bytes() for p in files}, self.log()

    # ---------- the issue ----------
    def test_an_older_tab_does_not_undo_a_newer_track(self):
        first, second = self.load(), self.load()
        self.assertEqual(self.edit(first, track="spa").status_code, 200)
        before = self.everything()
        found = self.assert_asked(self.edit(second, ambientTemp=30), before, elsewhere=["track"], yours=["ambientTemp"])
        self.assertEqual(found["settings"][0]["now"], "spa")

        r = self.save(second, {**EVENT, "ambientTemp": 30}, ["ambientTemp"], choice="unconflicted", seen=found["version"])
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.file(), {**EVENT, "track": "spa", "ambientTemp": 30})
        self.assertEqual(len(self.backups()), len(before[0]) - 2 + 1)
        self.assertEqual(self.log()[len(before[1]):], [self.log()[-1]])
        self.assertTrue(self.log()[-1].endswith("tester | saved config — event"))

    def test_save_anyway_writes_the_tab_and_keeps_the_newer_file(self):
        tab = self.load()
        self.put("event", {**EVENT, "track": "spa"})
        found = self.edit(tab, ambientTemp=30).json()["detail"]["changed"]
        r = self.save(tab, {**EVENT, "ambientTemp": 30}, ["ambientTemp"], choice="all", seen=found["version"])
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.file(), {**EVENT, "ambientTemp": 30})
        self.assertEqual(json.loads(self.backups()[-1].read_bytes().decode("utf-16"))["track"], "spa")

    def test_a_tab_can_save_again_and_again(self):
        tab, data = self.load(), dict(EVENT)
        for temp in (25, 26, 27):
            data = {**data, "ambientTemp": temp}
            r = self.save(tab, data, ["ambientTemp"])
            self.assertEqual(r.status_code, 200, r.text)
            tab = {"version": r.json()["version"], "base": data}
        self.assertEqual(self.load()["version"], tab["version"])

    # ---------- when it asks ----------
    def test_no_question_when_nothing_is_undone(self):
        tab = self.load()
        for name, now, data in (
            ("other layout", json.dumps(dict(reversed(EVENT.items())), indent=8), {**EVENT, "ambientTemp": 30}),
            ("same change twice", {**EVENT, "ambientTemp": 30}, {**EVENT, "ambientTemp": 30}),
            ("newer values already entered", {**EVENT, "track": "spa"}, {**EVENT, "track": "spa", "ambientTemp": 30}),
            ("true, 1.0 and null", {**EVENT, "configVersion": True, "ambientTemp": 24.0, "x": None}, {**EVENT, "rain": 0.5}),
            ("nothing changed", EVENT, EVENT),
        ):
            with self.subTest(name):
                self.put("event", now)
                r = self.save(tab, data, ["ambientTemp"])
                self.assertEqual(r.status_code, 200, r.text)
                self.assertEqual(self.file(), data)

    def test_utf8_file_is_the_same_file(self):
        tab = self.load()
        for bom in (b"", b"\xef\xbb\xbf"):
            (DATA / "cfg/event.json").write_bytes(bom + json.dumps(EVENT).encode())
            self.assertEqual(self.load()["version"], tab["version"])
            self.assertEqual(self.edit(tab, ambientTemp=30).status_code, 200)

    def test_groups(self):
        old, new, mine = {"a": 1}, {"a": 2}, {"a": 3}
        rows = [  # base, now, data, changed -> groups
            (old, old, mine, ["a"], {"a": "yours"}),
            (old, new, old, [], {"a": "elsewhere"}),
            (old, new, mine, ["a"], {"a": "conflict"}),
            (old, new, new, ["a"], {}),  # the same change twice
            (old, old, mine, [], {}),  # filled in by the form
            (old, new, mine, [], {"a": "elsewhere"}),  # filled in, and it would undo the newer value
            (old, new, old, ["a"], {"a": "elsewhere"}),  # changed and changed back
            (old, {}, old, [], {"a": "elsewhere"}),  # removed elsewhere
            (old, {}, mine, ["a"], {"a": "conflict"}),
            ({}, new, {}, [], {"a": "elsewhere"}),  # added elsewhere
            (old, new, {}, ["a"], {"a": "conflict"}),  # removed by the user
            (old, old, {}, ["a"], {"a": "yours"}),
            (old, {}, {}, ["a"], {}),  # removed by both
            ({"a": None}, {}, {}, [], {}),
            ([], new, mine, ["a"], {"a": "conflict"}),  # a file that held no object
            (old, None, old, [], {"a": "elsewhere"}),
            ({"a": [1, {"b": 1}]}, {"a": [1, {"b": 2}]}, {"a": [2, {"b": 1}]}, ["a"], {"a": "conflict"}),  # a list is one setting
        ]
        for base, now, data, changed, groups in rows:
            with self.subTest(base=base, now=now, data=data, changed=changed):
                found = compare(base, now, data, changed)
                self.assertEqual({s["key"]: s["group"] for s in found}, groups)
                if "yours" in groups.values():
                    self.assertTrue(same(combine(now, data, found), {**now, **data} if data else {}))
                # What the first two groups name is what saving `data` would undo.
                held = {"a"} if isinstance(now, dict) or isinstance(base, dict) else set()
                was, is_now = (v.get("a") if isinstance(v, dict) else None for v in (base, now))
                undone = {k for k in held if not same(was, is_now) and not same(is_now, data.get("a"))}
                self.assertEqual({k for k, g in groups.items() if g != "yours"}, undone)

    def test_combining_keeps_every_other_setting(self):
        tab = self.load()
        theirs = {"track": "spa", "ambientTemp": 18, "postRaceSeconds": 60, "future": {"a": [None, 1]}}
        self.put("event", {**EVENT, **theirs})
        data = {**EVENT, "ambientTemp": 30, "metaData": "x", "filledIn": ""}
        del data["rain"]
        r = self.save(tab, data, ["ambientTemp", "metaData", "rain"])
        found = self.assert_asked(r, self.everything(), conflict=["ambientTemp"],
                                  elsewhere=["track", "postRaceSeconds", "future"], yours=["rain", "metaData"])
        r = self.save(tab, data, ["ambientTemp", "metaData", "rain"], choice="unconflicted", seen=found["version"])
        self.assertEqual(r.status_code, 200, r.text)
        want = {**EVENT, **theirs, "metaData": "x"}
        del want["rain"]
        self.assertEqual(self.file(), want)
        self.assertEqual(self.load()["version"], r.json()["version"])

    def test_nothing_to_combine_is_refused(self):
        tab = self.load()
        self.put("event", {**EVENT, "track": "spa"})
        seen = self.edit(tab).json()["detail"]["changed"]["version"]
        before = self.everything()
        self.assertEqual(self.save(tab, EVENT, [], choice="unconflicted", seen=seen).status_code, 422)
        self.assertEqual(self.everything(), before)

    def test_a_combination_that_is_not_valid_is_refused(self):
        tab = self.load()
        self.put("event", {**EVENT, "rain": 5})
        seen = self.edit(tab, ambientTemp=30).json()["detail"]["changed"]["version"]
        before = self.everything()
        r = self.save(tab, {**EVENT, "ambientTemp": 30}, ["ambientTemp"], choice="unconflicted", seen=seen)
        self.assertEqual((r.status_code, r.json()["detail"]["problems"][0]["setting"]), (422, "rain"))
        self.assertEqual(self.everything(), before)

    # ---------- the file is not there, or not readable ----------
    def test_deleted_file(self):
        tab = self.load()
        (DATA / "cfg/event.json").unlink()
        for data in (EVENT, {**EVENT, "ambientTemp": 30}):
            found = self.assert_asked(self.save(tab, data, ["ambientTemp"]), self.everything())
            self.assertEqual(found["state"], "deleted")
        r = self.save(tab, EVENT, [], choice="all", seen=found["version"])
        self.assertEqual((r.status_code, r.json()["backup"], self.file()), (200, None, EVENT))

    def test_file_that_did_not_exist_when_loaded(self):
        tab = self.load("bop")
        self.assertEqual(tab["base"], default_for("bop"))
        rows = [{"track": "spa", "carModel": 3, "ballastKg": 5, "restrictor": 0}]
        self.assertEqual(self.save(tab, {"entries": rows}, ["entries"], "bop").status_code, 200)  # still missing
        self.assert_asked(self.save(tab, {"entries": []}, [], "bop"), self.everything(), elsewhere=["entries"])
        self.put("bop", default_for("bop"))
        self.assertEqual(self.save(tab, {"entries": rows}, ["entries"], "bop").status_code, 200)

    def test_unreadable_file(self):
        tab = self.load()
        values = ["not json", "", '{"track": NaN}', '{"track": "\\ud800"}', '{"a":' * 5000 + "1" + "}" * 5000, "9" * 5000]
        for text in values:
            with self.subTest(text[:20]):
                self.put("event", text)
                found = self.assert_asked(self.save(tab, EVENT, []), self.everything())
                self.assertEqual(found["state"], "unreadable")
                r = self.save(tab, EVENT, [], choice="all", seen=found["version"])
                self.assertEqual((r.status_code, self.file()), (200, EVENT), r.text)

    def test_file_that_cannot_be_checked(self):
        tab, path = self.load(), DATA / "cfg/event.json"
        path.chmod(0)
        try:
            r = self.edit(tab, ambientTemp=30)
        finally:
            path.chmod(0o644)
        if os.geteuid():  # root reads it all the same
            self.assertEqual((r.status_code, "nothing was saved" in r.json()["detail"]), (422, True))
            self.assertEqual((self.file(), self.backups()), (EVENT, []))

    def test_repair(self):
        self.put("event", "{ broken")
        version = self.client.get("/api/config/event").json()["detail"]["unreadable"]["version"]
        tab = {"version": version, "base": None}
        self.put("event", "{ broken too")
        found = self.assert_asked(self.save(tab, EVENT, []), self.everything())
        self.assertEqual(found["state"], "unreadable")
        self.put("event", {**EVENT, "track": "spa"})
        found = self.assert_asked(self.save(tab, EVENT, []), self.everything())
        self.assertEqual(found["state"], "changed")
        for now in ("{ broken", EVENT):  # as it was, and repaired in the same way by someone else
            self.put("event", now)
            self.assertEqual(self.save(tab, EVENT, []).status_code, 200)

    def test_nesting(self):
        tab = self.load()
        for levels in (33, 200, 400, 900):
            with self.subTest(levels):
                deep = json.loads("[" * levels + "]" * levels)
                self.assertEqual(self.save(tab, {**EVENT, "x": deep}, ["x"]).status_code, 422)
                self.put("event", {**EVENT, "x": deep})
                self.assertIn(self.edit(tab, ambientTemp=30).status_code, (409, 422))
                self.assertEqual(self.file()["ambientTemp"], 24)

    # ---------- at the same moment ----------
    def together(self, *jobs):
        """Run the jobs at the same time and return their results."""
        out, gate = [None] * len(jobs), threading.Barrier(len(jobs))

        def run(i):
            gate.wait()
            out[i] = jobs[i]()
        threads = [threading.Thread(target=run, args=(i,)) for i in range(len(jobs))]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        return out

    def slowly(self, name):
        """Make a step of the store take longer, so that others get their chance in the middle."""
        real = getattr(main.store, name)

        def slow(*args, **kwargs):
            time.sleep(0.002)
            return real(*args, **kwargs)
        setattr(main.store, name, slow)
        self.addCleanup(delattr, main.store, name)

    def test_of_two_saves_at_once_one_is_asked(self):
        self.slowly("_backup")
        clients = [self.new_client(), self.new_client()]
        for n in range(40):
            self.put("event", EVENT)
            tab, before = self.load(), len(self.backups())
            changes = [{"track": "spa"}, {"ambientTemp": 30}]
            answers = self.together(*(lambda c=c, v=v: self.save(tab, {**EVENT, **v}, list(v), client=c)
                                      for c, v in zip(clients, changes)))
            self.assertEqual(sorted(r.status_code for r in answers), [200, 409], n)
            winner = [r.status_code for r in answers].index(200)
            self.assertEqual(self.file(), {**EVENT, **changes[winner]})
            self.assertEqual(len(self.backups()), before + 1)

    def test_a_save_and_an_apply_at_once(self):
        main.presets.save({"name": "spa", "configs": {"event": {"track": "spa"}, "assistRules": {"disableAutosteer": 1}}})
        self.slowly("_backup")
        self.slowly("validate")
        clients, seen = [self.new_client(), self.new_client()], set()
        for n in range(40):
            self.put("event", EVENT)
            tab = self.load()
            saved, applied = self.together(
                lambda: (time.sleep(0.002 * (n % 4)), self.save(tab, {**EVENT, "ambientTemp": 30}, ["ambientTemp"], client=clients[0]))[1],
                lambda: clients[1].post("/api/presets/spa/apply"))
            self.assertEqual(applied.status_code, 200)
            self.assertEqual(self.file(), {**EVENT, "track": "spa", "ambientTemp": 30 if saved.status_code == 200 else 24}, n)
            seen.add(saved.status_code)
        self.assertLessEqual(seen, {200, 409})

    def test_an_apply_between_loading_and_saving(self):
        main.presets.save({"name": "spa", "configs": {"event": {"track": "spa"}}})
        tab = self.load()
        self.assertEqual(self.client.post("/api/presets/spa/apply").status_code, 200)
        self.assert_asked(self.edit(tab, ambientTemp=30), self.everything(), elsewhere=["track"], yours=["ambientTemp"])

    def test_a_change_while_the_question_is_open(self):
        tab = self.load()
        self.put("event", {**EVENT, "track": "spa"})
        seen = self.edit(tab, ambientTemp=30).json()["detail"]["changed"]["version"]
        for now, groups in (({**EVENT, "track": "imola"}, {"elsewhere": ["track"], "yours": ["ambientTemp"]}),
                            (EVENT, {"yours": ["ambientTemp"]})):  # changed back: still not what was described
            self.put("event", now)
            for choice in ("unconflicted", "all"):
                with self.subTest(choice, track=now["track"]):
                    r = self.save(tab, {**EVENT, "ambientTemp": 30}, ["ambientTemp"], choice=choice, seen=seen)
                    self.assert_asked(r, self.everything(), **groups)
        self.put("event", json.dumps({**EVENT, "track": "spa"}, indent=7))  # only the layout
        r = self.save(tab, {**EVENT, "ambientTemp": 30}, ["ambientTemp"], choice="all", seen=seen)
        self.assertEqual(r.status_code, 200)

    # ---------- backups ----------
    def test_saves_within_one_second_all_leave_a_backup(self):
        for temp in range(12):
            self.assertEqual(self.edit(self.load(), ambientTemp=temp).status_code, 200)
        kept = [json.loads(p.read_bytes().decode("utf-16"))["ambientTemp"] for p in self.backups()]
        self.assertEqual(kept, [24, *range(11)])  # sorting by name is sorting by time

    # ---------- passwords ----------
    def test_no_password_leaves_the_server_in_a_refusal(self):
        self.put("settings", {**SETTINGS, "nested": {"dbPassWord": "SECRET-n1", "list": [{"password": "SECRET-l1", "a": 1}]}})
        tab = self.load("settings")
        self.put("settings", {**SETTINGS, "adminPassword": "SECRET-theirs", "password": "SECRET-join", "spectatorPassword": "",
                              "nested": {"dbPassWord": "SECRET-n2", "list": [{"password": "SECRET-l1", "a": 2}, {"password": "SECRET-l2"}]}})
        r = self.save(tab, {**tab["base"], "adminPassword": "SECRET-mine"}, ["adminPassword"], "settings")
        self.assertEqual(r.status_code, 409)
        self.assertNotIn("SECRET", r.text)
        now = {s["key"]: s.get("now") for s in r.json()["detail"]["changed"]["settings"]}
        self.assertEqual(now["nested"], {"dbPassWord": "changed (not shown)", "list": [
            {"password": "(not shown)", "a": 2}, {"password": "changed (not shown)"}]})
        self.assertEqual({now[k] for k in ("adminPassword", "password", "spectatorPassword")}, {"changed (not shown)"})
        self.assertEqual(self.save(tab, {**SETTINGS, "adminPassword": "SECRET-mine"}, ["adminPassword"], "settings",
                                   choice="all", seen=r.json()["detail"]["changed"]["version"]).status_code, 200)
        self.assertNotIn("SECRET", "\n".join(self.log()))

    def test_no_password_in_the_answer_to_a_request_that_is_not_valid(self):
        body = {"data": {"adminPassword": "SECRET-x"}, "version": "v", "base": {"password": "SECRET-y"}, "changed": []}
        bad = [{k: v for k, v in body.items() if k != key} for key in body]
        bad += [{**body, "data": ["SECRET-x"]}, {**body, "version": None}, {**body, "changed": "SECRET"}, {**body, "choice": "SECRET"}]
        before = self.everything()
        for sent in bad:
            for url in ("/api/config/settings/save", "/api/config/settings"):
                r = self.client.put(url, json=sent)
                if url.endswith("/save"):
                    self.assertEqual(r.status_code, 422, sent)
                if r.status_code == 422:
                    self.assertNotIn("SECRET", r.text)
                self.assertEqual(self.everything(), before) if url.endswith("/save") else None
                self.put("settings", SETTINGS)
                before = self.everything()

    # ---------- old pages and scripts ----------
    def test_a_save_without_the_check_works_as_before(self):
        self.put("event", {**EVENT, "track": "spa"})
        r = self.client.put("/api/config/event", json={"data": EVENT})
        self.assertEqual((r.status_code, self.file(), len(self.backups())), (200, EVENT, 1))

    def test_unknown_version_compares_the_settings(self):
        tab = {**self.load(), "version": "unknown"}
        self.assertEqual(self.edit(tab, ambientTemp=30).status_code, 200)
        self.assert_asked(self.edit(tab, rain=0.5), self.everything(), elsewhere=["ambientTemp"], yours=["rain"])

    def test_unknown_section(self):
        r = self.save(self.load(), EVENT, [], "nope")
        self.assertEqual(r.status_code, 400)


if __name__ == "__main__":
    unittest.main()
