"""Automated tests for saving a config tab after its file was changed elsewhere (issue #49).

Run:  .venv/bin/python test_config_save.py

Uses a temporary data folder and no Docker socket, so it never touches ./data
or a running server.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import unittest

from test_helpers import DATA, AppTest, main  # before anything from app

from app.config_compare import canonical, combine, compare, same
from app.config_store import CONFIG_FILES, default_for

EVENT = {"track": "monza", "ambientTemp": 24, "rain": 0.1, "configVersion": 1,
         "sessions": [{"sessionType": "Q", "sessionDurationMinutes": 10},
                      {"sessionType": "R", "sessionDurationMinutes": 30}]}
SETTINGS = {"serverName": "Mine", "adminPassword": "SECRET-old", "password": "", "maxCarSlots": 20}
# The game server needs true and false for these five settings of eventRules.json, and reads 1 as off.
ON_OFF = {"isRefuellingAllowedInRace": True, "isRefuellingTimeFixed": False,
          "isMandatoryPitstopRefuellingRequired": True, "isMandatoryPitstopTyreChangeRequired": False,
          "isMandatoryPitstopSwapDriverRequired": True}
RULES = {"mandatoryPitstopCount": 1, **ON_OFF, "tyreSetCount": 4}
RULES_AS_NUMBERS = {**RULES, **{k: int(v) for k, v in ON_OFF.items()}}
# What older versions of the app wrote for the preparation phase lock, and the game's name for it.
OLD_LOCK, LOCK = "isPrePhaseLocked", "isPrepPhaseLocked"


class ConfigSaveTest(AppTest):
    def setUp(self):
        super().setUp()
        self.write_cfg("event", EVENT)
        self.write_cfg("settings", SETTINGS)

    # ---------- helpers ----------
    def file(self, section="event"):
        return json.loads((DATA / "cfg" / CONFIG_FILES[section]).read_bytes().decode("utf-16"))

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
        return {p.name: p.read_bytes() for p in files}, self.log_lines()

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
        self.assertEqual(self.log_lines()[len(before[1]):], [self.log_lines()[-1]])
        self.assertTrue(self.log_lines()[-1].endswith("tester | saved config — event"))

    def test_save_anyway_writes_the_tab_and_keeps_the_newer_file(self):
        tab = self.load()
        self.write_cfg("event", {**EVENT, "track": "spa"})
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

    # ---------- what the server corrects in a save, for the tab to load again ----------
    def test_a_save_with_the_old_name_is_corrected(self):
        """The old name is gone before write() sees it, and the tab must still hear of it."""
        for lock in ({}, {LOCK: 0}, {LOCK: 1}):
            with self.subTest(lock):
                self.write_cfg("settings", {**SETTINGS, **lock})
                tab = self.load("settings")
                r = self.save(tab, {**tab["base"], OLD_LOCK: 1}, [OLD_LOCK], "settings")
                self.assertEqual(r.status_code, 200, r.text)
                self.assertIs(r.json()["corrected"], True)
                self.assertEqual(self.file("settings"), {**SETTINGS, **lock})
                again = self.load("settings")
                self.assertEqual(r.json()["version"], again["version"])
                r = self.edit(again, "settings", maxCarSlots=21)
                self.assertEqual(r.status_code, 200, r.text)
                self.assertIs(r.json()["corrected"], False)

    # ---------- the on/off settings of Race Rules ----------
    def assert_true_and_false(self):
        """The JSON type in the file: 1 == True, so assertEqual would prove nothing."""
        written = self.file("eventRules")
        for key, value in ON_OFF.items():
            self.assertIs(written[key], value, key)
        self.assertIs(type(written["mandatoryPitstopCount"]), int)

    def test_a_save_that_needs_no_correction(self):
        self.write_cfg("eventRules", RULES_AS_NUMBERS)
        r = self.save(self.load("eventRules"), RULES, [], "eventRules")  # as the form sends it
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIs(r.json()["corrected"], False)
        self.assert_true_and_false()
        r = self.edit(self.load(), ambientTemp=30)
        self.assertIs(r.json()["corrected"], False)

    def test_1_and_0_are_saved_as_true_and_false(self):
        self.write_cfg("eventRules", RULES_AS_NUMBERS)
        first, second = self.load("eventRules"), self.load("eventRules")
        sent = dict(RULES_AS_NUMBERS)  # as typed in Advanced JSON
        r = self.save(first, sent, [], "eventRules")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIs(r.json()["corrected"], True)
        self.assert_true_and_false()
        self.assertEqual(r.json()["version"], self.load("eventRules")["version"])
        # Neither the same tab, nor one that loaded the 1 before the correction, is asked anything.
        for tab in ({"version": r.json()["version"], "base": sent}, self.load("eventRules"), second):
            r = self.save(tab, {**sent, "tyreSetCount": 4}, [], "eventRules")
            self.assertEqual(r.status_code, 200, r.text)
            self.assert_true_and_false()

    def test_a_save_without_the_check_writes_true_and_false(self):
        r = self.client.put("/api/config/eventRules", json={"data": RULES_AS_NUMBERS})
        self.assertEqual(r.status_code, 200, r.text)
        self.assert_true_and_false()

    def test_the_callers_settings_are_not_changed(self):
        data = dict(RULES_AS_NUMBERS)
        main.store.write("eventRules", data)
        self.assert_true_and_false()
        for key in ON_OFF:
            self.assertIs(type(data[key]), int, key)

    def test_values_that_are_not_on_or_off_are_still_refused(self):
        for bad in (2, "1", None):
            with self.subTest(bad):
                r = self.client.put("/api/config/eventRules", json={"data": {**RULES, "isRefuellingTimeFixed": bad}})
                self.assertEqual(r.status_code, 422, r.text)

    def test_other_files_keep_1_and_0(self):
        for section, values in (("settings", {**SETTINGS, "allowAutoDQ": 1, "isRaceLocked": 0}),
                                ("configuration", {**default_for("configuration"), "lanDiscovery": 0}),
                                ("assistRules", default_for("assistRules")),
                                ("entrylist", {"entries": [], "forceEntryList": 1})):
            with self.subTest(section):
                r = self.save(self.load(section), values, list(values), section, choice="all",
                              seen=self.load(section)["version"])
                self.assertEqual(r.status_code, 200, r.text)
                self.assertIs(r.json()["corrected"], False)
                self.assertEqual(json.dumps(self.file(section), sort_keys=True), json.dumps(values, sort_keys=True))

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
                self.write_cfg("event", now)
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
        self.write_cfg("event", {**EVENT, **theirs})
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
        self.write_cfg("event", {**EVENT, "track": "spa"})
        seen = self.edit(tab).json()["detail"]["changed"]["version"]
        before = self.everything()
        self.assertEqual(self.save(tab, EVENT, [], choice="unconflicted", seen=seen).status_code, 422)
        self.assertEqual(self.everything(), before)

    def test_a_combination_that_is_not_valid_is_refused(self):
        tab = self.load()
        self.write_cfg("event", {**EVENT, "rain": 5})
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
        self.write_cfg("bop", default_for("bop"))
        self.assertEqual(self.save(tab, {"entries": rows}, ["entries"], "bop").status_code, 200)

    def test_unreadable_file(self):
        tab = self.load()
        values = ["not json", "", '{"track": NaN}', '{"track": "\\ud800"}', '{"a":' * 5000 + "1" + "}" * 5000, "9" * 5000]
        for text in values:
            with self.subTest(text[:20]):
                self.write_cfg("event", text)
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
        self.write_cfg("event", "{ broken")
        version = self.client.get("/api/config/event").json()["detail"]["unreadable"]["version"]
        tab = {"version": version, "base": None}
        self.write_cfg("event", "{ broken too")
        found = self.assert_asked(self.save(tab, EVENT, []), self.everything())
        self.assertEqual(found["state"], "unreadable")
        self.write_cfg("event", {**EVENT, "track": "spa"})
        found = self.assert_asked(self.save(tab, EVENT, []), self.everything())
        self.assertEqual(found["state"], "changed")
        for now in ("{ broken", EVENT):  # as it was, and repaired in the same way by someone else
            self.write_cfg("event", now)
            self.assertEqual(self.save(tab, EVENT, []).status_code, 200)

    def test_nesting(self):
        tab = self.load()
        for levels in (33, 200, 400, 900):
            with self.subTest(levels):
                deep = json.loads("[" * levels + "]" * levels)
                self.assertEqual(self.save(tab, {**EVENT, "x": deep}, ["x"]).status_code, 422)
                self.write_cfg("event", {**EVENT, "x": deep})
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
        for n in range(10):
            self.write_cfg("event", EVENT)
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
        for n in range(10):
            self.write_cfg("event", EVENT)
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
        self.assertEqual(self.apply("spa").status_code, 200)
        self.assert_asked(self.edit(tab, ambientTemp=30), self.everything(), elsewhere=["track"], yours=["ambientTemp"])

    def test_a_change_while_the_question_is_open(self):
        tab = self.load()
        self.write_cfg("event", {**EVENT, "track": "spa"})
        seen = self.edit(tab, ambientTemp=30).json()["detail"]["changed"]["version"]
        for now, groups in (({**EVENT, "track": "imola"}, {"elsewhere": ["track"], "yours": ["ambientTemp"]}),
                            (EVENT, {"yours": ["ambientTemp"]})):  # changed back: still not what was described
            self.write_cfg("event", now)
            for choice in ("unconflicted", "all"):
                with self.subTest(choice, track=now["track"]):
                    r = self.save(tab, {**EVENT, "ambientTemp": 30}, ["ambientTemp"], choice=choice, seen=seen)
                    self.assert_asked(r, self.everything(), **groups)
        self.write_cfg("event", json.dumps({**EVENT, "track": "spa"}, indent=7))  # only the layout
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
        self.write_cfg("settings", {**SETTINGS, "nested": {"dbPassWord": "SECRET-n1", "list": [{"password": "SECRET-l1", "a": 1}]}})
        tab = self.load("settings")
        self.write_cfg("settings", {**SETTINGS, "adminPassword": "SECRET-theirs", "password": "SECRET-join", "spectatorPassword": "",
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
        self.assertNotIn("SECRET", "\n".join(self.log_lines()))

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
                self.write_cfg("settings", SETTINGS)
                before = self.everything()

    # ---------- the old name of the preparation phase lock ----------
    def assert_version_of_the_file(self, version):
        self.assertEqual(self.load("settings")["version"], version)

    def test_the_old_lock_name_is_dropped_and_locks_nothing(self):
        self.write_cfg("settings", {**SETTINGS, OLD_LOCK: 1})
        tab = self.load("settings")
        self.assertEqual(tab["base"], SETTINGS)
        self.assertNotIn(OLD_LOCK, self.client.get("/api/config").json()["settings"])
        r = self.edit(tab, "settings", **{LOCK: 0})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.file("settings"), {**SETTINGS, LOCK: 0})
        self.assert_version_of_the_file(r.json()["version"])

    def test_of_both_lock_names_the_new_one_stays(self):
        for old, new in ((1, 0), (0, 1)):
            with self.subTest(old=old, new=new):
                self.write_cfg("settings", {**SETTINGS, OLD_LOCK: old, LOCK: new})
                tab = self.load("settings")
                self.assertEqual(tab["base"], {**SETTINGS, LOCK: new})
                self.assertEqual(self.edit(tab, "settings", maxCarSlots=21).status_code, 200)
                self.assertEqual(self.file("settings"), {**SETTINGS, "maxCarSlots": 21, LOCK: new})

    def test_the_old_lock_name_raises_no_question(self):
        content = {**SETTINGS, OLD_LOCK: 1}
        # A tab opened before the update holds the old name, and the version that was given then.
        old_version = "settings-" + hashlib.sha256(canonical(content).encode()).hexdigest()
        for tab_of, changes in (("this version", {LOCK: 1}), ("before the update", {"maxCarSlots": 21}),
                                ("before the update, old switch used", {OLD_LOCK: 0, "maxCarSlots": 21})):
            with self.subTest(tab_of):
                self.write_cfg("settings", content)
                tab = self.load("settings") if tab_of == "this version" else {"version": old_version, "base": content}
                data = {**tab["base"], **changes}
                for slots in (changes.get("maxCarSlots", 20), 22):  # two saves in a row
                    data = {**data, "maxCarSlots": slots}
                    r = self.save(tab, data, list(changes), "settings")
                    self.assertEqual(r.status_code, 200, r.text)
                    self.assertEqual(self.file("settings"), {k: v for k, v in data.items() if k != OLD_LOCK})
                    self.assert_version_of_the_file(r.json()["version"])
                    tab = {"version": r.json()["version"], "base": data}

    def test_a_real_change_is_still_asked_about_beside_the_old_lock_name(self):
        content = {**SETTINGS, OLD_LOCK: 1}
        data = {**content, "maxCarSlots": 21}
        for choice in ("unconflicted", "all"):
            with self.subTest(choice):
                self.write_cfg("settings", content)
                tab = {"version": self.load("settings")["version"], "base": content}
                self.write_cfg("settings", {**content, "serverName": "Theirs"})
                found = self.assert_asked(self.save(tab, data, ["maxCarSlots"], "settings"), self.everything(),
                                          elsewhere=["serverName"], yours=["maxCarSlots"])
                r = self.save(tab, data, ["maxCarSlots"], "settings", choice=choice, seen=found["version"])
                self.assertEqual(r.status_code, 200, r.text)
                name = "Theirs" if choice == "unconflicted" else "Mine"
                self.assertEqual(self.file("settings"), {**SETTINGS, "serverName": name, "maxCarSlots": 21})
                self.assert_version_of_the_file(r.json()["version"])

    def test_a_script_and_a_preset_leave_the_old_lock_name_out(self):
        for value in (1, "yes"):
            with self.subTest(value):
                r = self.client.put("/api/config/settings", json={"data": {**SETTINGS, OLD_LOCK: value}})
                self.assertEqual(r.status_code, 200, r.text)
                self.assertEqual(self.file("settings"), SETTINGS)
        self.write_cfg("settings", {**SETTINGS, OLD_LOCK: 1})
        self.write_preset("gt4", {"settings": {"carGroup": "GT4"}})
        self.assertEqual(self.apply("gt4").status_code, 200)
        self.assertEqual(self.file("settings"), {**SETTINGS, "carGroup": "GT4"})

    def test_only_server_settings_lose_the_old_lock_name(self):
        self.write_cfg("event", {**EVENT, OLD_LOCK: 1})
        self.assertEqual(self.load()["base"], {**EVENT, OLD_LOCK: 1})
        for value in ([], [OLD_LOCK], OLD_LOCK, 5, None):
            with self.subTest(value=value):
                self.write_cfg("settings", json.dumps(value))
                tab = self.load("settings")
                self.assertEqual(tab["base"], value)
                found = self.assert_asked(self.save({**tab, "version": "stale", "base": None}, SETTINGS, [], "settings"),
                                          self.everything())
                self.assertEqual(found["state"], "changed")
                self.assertEqual(self.save(tab, SETTINGS, [], "settings").status_code, 200)
        self.write_cfg("settings", "{ broken " + OLD_LOCK)
        r = self.client.get("/api/config/settings")
        self.assertEqual((r.status_code, r.json()["detail"]["unreadable"]["text"]), (422, "{ broken " + OLD_LOCK))

    # ---------- old pages and scripts ----------
    def test_a_save_without_the_check_works_as_before(self):
        self.write_cfg("event", {**EVENT, "track": "spa"})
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
