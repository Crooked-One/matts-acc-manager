"""Automated tests for the shared config checks (issue #3).

Run:  .venv/bin/python test_config_rules.py

Uses a temporary data folder and no Docker socket, so it never touches ./data
or a running server. Cases follow section 6 of docs/config-validation-design.md
(in git, see the top of that document).
"""
from __future__ import annotations

import json
import re
import unittest

from test_helpers import DATA, AppTest, main  # before anything from app

from app.config_rules import check
from app.config_store import CONFIG_FILES, default_for
from app.preset_transfer import PORTABLE_SETTINGS

SESSIONS = [{"sessionType": "Q", "hourOfDay": 10, "dayOfWeekend": 2, "timeMultiplier": 1,
             "sessionDurationMinutes": 15},
            {"sessionType": "R", "hourOfDay": 14, "dayOfWeekend": 3, "timeMultiplier": 1,
             "sessionDurationMinutes": 30}]
# What the forms in app.js send (collectForm), with an unknown key in each section.
FORMS = {
    "configuration": {"udpPort": 9201, "tcpPort": 9202, "maxConnections": 30, "registerToLobby": 1,
                      "lanDiscovery": 0, "configVersion": 1, "futureKey": [None]},
    "settings": {"serverName": "Mine", "carGroup": "GT3", "maxCarSlots": 30, "password": "",
                 "adminPassword": "x", "spectatorPassword": "", "safetyRatingRequirement": -1,
                 "racecraftRatingRequirement": -1, "trackMedalsRequirement": 0, "dumpLeaderboards": 1,
                 "dumpEntryList": 0, "isRaceLocked": 0, "isPrepPhaseLocked": 1, "doDriverSwapBroadcast": 1,
                 "shortFormationLap": 1, "formationLapType": 3, "allowAutoDQ": 1,
                 "randomizeTrackWhenEmpty": 0, "ignorePrematureDisconnects": 1, "latencyStrategy": 0,
                 "centralEntryListPath": "", "futureKey": {"a": 1}},
    "event": {"track": "some_new_track", "ambientTemp": 22, "cloudLevel": 0.3, "rain": 0.1,
              "weatherRandomness": 2, "preRaceWaitingTimeSeconds": 80, "sessionOverTimeSeconds": 120,
              "postQualySeconds": 10, "postRaceSeconds": 15, "metaData": "", "sessions": SESSIONS,
              "futureKey": None},
    "eventRules": {**default_for("eventRules"), "futureKey": "x"},  # holds true and false
    "assistRules": {**default_for("assistRules"), "futureKey": 2},
    "entrylist": {"forceEntryList": 1, "entries": [
        {"drivers": [{"playerID": "S76561198000000001", "firstName": "Zoë", "lastName": "D",
                      "shortName": "ZOE", "driverCategory": 2, "nationality": 0}],
         "raceNumber": 7, "forcedCarModel": 30, "overrideDriverInfo": 0, "isServerAdmin": 1,
         "defaultGridPosition": 2, "ballastKg": 10, "restrictor": 5, "customCar": "a.json"},
        {"drivers": [{"playerID": ""}], "raceNumber": -1, "forcedCarModel": -1,
         "overrideDriverInfo": 0, "isServerAdmin": 0}]},
    "bop": {"entries": [{"track": "spa", "carModel": 3, "ballastKg": 0, "restrictor": 0}],
            "futureKey": 1},
}


class ConfigRulesTest(AppTest):
    def setUp(self):
        super().setUp()
        self.write_forms()

    # ---------- helpers ----------
    def write_forms(self):
        for section, values in FORMS.items():
            main.store.write(section, values, backup=False)

    def put(self, section, data):
        return self.client.put(f"/api/config/{section}", json={"data": data})

    def assert_refused(self, r, *settings):
        """422 with a problem list naming these settings, in this order."""
        self.assertEqual(r.status_code, 422, r.text)
        detail = r.json()["detail"]
        self.assertIsInstance(detail["message"], str)
        self.assertEqual([p["setting"] for p in detail["problems"]], list(settings))
        self.assertEqual(detail["count"], len(settings))
        return detail

    def assert_everything_loads(self):
        for path in ("/api/presets", "/api/config", "/api/live"):
            self.assertEqual(self.client.get(path).status_code, 200, path)

    # ---------- saving a config tab ----------
    def test_issue_examples_are_refused_and_nothing_is_written(self):
        before = self.live()
        cases = [
            ("entrylist", {"entries": [{"raceNumber": "23", "drivers": []}]}, ["Entry 1 › raceNumber"]),
            ("settings", {"serverName": "x", "carGroup": 7, "maxCarSlots": "lots"}, ["carGroup", "maxCarSlots"]),
            ("event", {"track": None, "sessions": "Q"}, ["track", "sessions"]),
            ("event", {"track": "spa", "sessions": [{"sessionType": "R"}]}, ["sessions"]),
            ("configuration", {"udpPort": True}, ["udpPort", "tcpPort", "maxConnections"]),
            ("bop", {"entries": [None]}, ["Entry 1"]),
        ]
        for section, data, settings in cases:
            with self.subTest(data):
                detail = self.assert_refused(self.put(section, data), *settings)
                self.assertTrue(all(p["section"] == section for p in detail["problems"]))
                self.assertTrue(detail["message"].startswith("Nothing was saved"))
        r = self.put("bop", [1, 2])
        self.assertEqual(r.status_code, 422, r.text)
        self.assertEqual(self.live(), before)
        self.assertEqual(self.backups(), [])

    def test_a_section_saves_back_as_it_was_read(self):
        before = self.live()
        for section in CONFIG_FILES:
            with self.subTest(section):
                r = self.put(section, self.client.get(f"/api/config/{section}").json())
                self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.live(), before)

    def test_names_of_unknown_settings_are_not_checked(self):
        data = {**FORMS["event"], "futureRain": 500, "future": {"rain": 5}}
        self.assertEqual(self.put("event", data).status_code, 200)
        self.assertEqual(self.client.get("/api/config/event").json(), data)

    def test_forms_defaults_and_unknown_keys_still_save(self):
        for section in CONFIG_FILES:
            for data in (FORMS[section], default_for(section)):
                with self.subTest(section=section, data=data):
                    r = self.put(section, data)
                    self.assertEqual(r.status_code, 200, r.text)

    # Every setting that has a list in app.js: section, value -> section data, name in a problem.
    LIST_SETTINGS = [
        ("settings", lambda v: {"serverName": "x", "carGroup": v}, "carGroup"),
        ("event", lambda v: {"track": v, "sessions": SESSIONS}, "track"),
        ("event", lambda v: {"track": "spa", "sessions": SESSIONS, "cloudLevel": v}, "cloudLevel"),
        ("event", lambda v: {"track": "spa", "sessions": SESSIONS, "weatherRandomness": v}, "weatherRandomness"),
        ("event", lambda v: {"track": "spa", "sessions": [{"sessionType": "P", "dayOfWeekend": v}]},
         "Session 1 › dayOfWeekend"),
        ("eventRules", lambda v: {"qualifyStandingType": v}, "qualifyStandingType"),
        ("entrylist", lambda v: {"entries": [{"forcedCarModel": v}]}, "Entry 1 › forcedCarModel"),
        ("entrylist", lambda v: {"entries": [{"drivers": [{"driverCategory": v}]}]},
         "Entry 1 › Driver 1 › driverCategory"),
        ("bop", lambda v: {"entries": [{"track": v}]}, "Entry 1 › track"),
        ("bop", lambda v: {"entries": [{"carModel": v}]}, "Entry 1 › carModel"),
    ]

    def test_values_outside_the_lists_are_stored_as_they_are(self):
        for section, build, setting in self.LIST_SETTINGS:
            if setting.endswith(("cloudLevel", "weatherRandomness", "dayOfWeekend")):
                continue  # these have limits: see LIMITS
            is_text = setting.endswith(("carGroup", "track"))
            for value in ("some_new_value", "123", "", " spa") if is_text else (99, 0, -1, 0.37):
                with self.subTest(setting=setting, value=value):
                    self.assertEqual(self.put(section, build(value)).status_code, 200)
                    stored = self.client.get(f"/api/config/{section}").text  # text, so types count too
                    self.assertEqual(json.loads(stored), build(value))
                    self.assertEqual(json.dumps(json.loads(stored)), json.dumps(build(value)))

    def test_wrong_types_in_list_settings_are_refused_by_name(self):
        before = self.live()
        for section, build, setting in self.LIST_SETTINGS:
            is_text = setting.endswith(("carGroup", "track"))
            for value in (None, True, [3], {"a": 1}, 3 if is_text else "3"):
                with self.subTest(setting=setting, value=value):
                    self.assert_refused(self.put(section, build(value)), setting)
        self.assertEqual(self.live(), before)

    # section, name of the row's list or None, setting, accepted values, refused values, message.
    # edge_values() adds the values on the limits that the message names and just outside them.
    LIMITS = [
        ("configuration", None, "maxConnections", (1, 85, 5000), (0, -1),
         "must be a number of 1 or more"),
        ("settings", None, "maxCarSlots", (1, 60), (0, -1),
         "must be a number of 1 or more"),
        ("settings", None, "trackMedalsRequirement", (-1, 0, 3, 3.0), (-2, 4, 1.5),
         "must be a whole number from -1 to 3"),
        ("settings", None, "safetyRatingRequirement", (-1, 0, 99), (-2, 100, 50.5),
         "must be a whole number from -1 to 99"),
        ("settings", None, "racecraftRatingRequirement", (-1, 0, 99), (-2, 100, 50.5),
         "must be a whole number from -1 to 99"),
        ("settings", None, "formationLapType", (0, 1, 2, 3, 4, 5), (-1, 6, 1.5),
         "must be a whole number from 0 to 5"),
        ("settings", None, "latencyStrategy", (-1, 0, 9), (),
         "must be a number"),
        ("event", None, "preRaceWaitingTimeSeconds", (5, 30, 300), (4, 0, -1),
         "must be a number of 5 or more"),
        ("event", None, "sessionOverTimeSeconds", (0, 185), (-1,),
         "must be a number of 0 or more"),
        ("event", None, "postQualySeconds", (0, 120), (-1,),
         "must be a number of 0 or more"),
        ("event", None, "postRaceSeconds", (0, 200), (-1,),
         "must be a number of 0 or more"),
        ("event", None, "ambientTemp", (-30, 5, 70, 21.5), (),
         "must be a number"),
        ("event", None, "cloudLevel", (0, 0.25, 0.37, 0.30000001192092896, 1, 1.0), (-0.1, 1.01, 5),
         "must be a number from 0 to 1"),
        ("event", None, "rain", (0, 0.0, 0.45, 1), (-0.1, 1.01, 5),
         "must be a number from 0 to 1"),
        ("event", None, "weatherRandomness", (0, 7, 7.0), (-1, 8, 2.5),
         "must be a whole number from 0 to 7"),
        ("event", "sessions", "hourOfDay", (0, 23, 10.0), (-1, 24, 40, 10.5),
         "must be a whole number from 0 to 23"),
        ("event", "sessions", "dayOfWeekend", (1, 3), (0, 4, 1.5),
         "must be a whole number from 1 to 3"),
        ("event", "sessions", "timeMultiplier", (0, 24), (-1, 25, 1.5),
         "must be a whole number from 0 to 24"),
        ("event", "sessions", "sessionDurationMinutes", (1, 1440, 5000), (0, -5),
         "must be a number of 1 or more"),
        ("eventRules", None, "qualifyStandingType", (0, 1, 2, 7), (),
         "must be a number"),
        ("eventRules", None, "pitWindowLengthSec", (-1, 0, 600), (-2,),
         "must be a number of -1 or more"),
        ("eventRules", None, "driverStintTimeSec", (-1, 0, 4200), (-2,),
         "must be a number of -1 or more"),
        ("eventRules", None, "maxTotalDrivingTime", (-1, 0, 4200), (-2,),
         "must be a number of -1 or more"),
        ("eventRules", None, "mandatoryPitstopCount", (0, 5), (-1,),
         "must be a number of 0 or more"),
        ("eventRules", None, "maxDriversCount", (-1, 1, 5), (-2, 0),
         "must be -1 or a number of 1 or more"),
        ("eventRules", None, "tyreSetCount", (1, 50), (0, -1),
         "must be a number of 1 or more"),
        ("assistRules", None, "stabilityControlLevelMax", (0, 25, 100), (-1, 101),
         "must be a number from 0 to 100"),
        ("entrylist", "entries", "raceNumber", (-1, 1, 998), (-2, 0, 999, 7.5),
         "must be -1 or a whole number from 1 to 998"),
        ("entrylist", "entries", "defaultGridPosition", (-1, 0, 1, 60), (-2,),
         "must be a number of -1 or more"),
        ("entrylist", "entries", "ballastKg", (-40, 0, 2.5, 100), (-41, 101),
         "must be a number from -40 to 100"),
        ("entrylist", "entries", "restrictor", (0, 20), (-1, 21),
         "must be a number from 0 to 20"),
        ("bop", "entries", "ballastKg", (-40, 0, 2.5, 100), (-41, 101),
         "must be a number from -40 to 100"),
        ("bop", "entries", "restrictor", (0, 20), (-1, 21),
         "must be a number from 0 to 20"),
    ]

    @staticmethod
    def with_value(section, rows, key, value):
        """A whole section with this one value, and the setting as a problem names it."""
        if rows == "sessions":
            return {**FORMS["event"], "sessions": [SESSIONS[0], {**SESSIONS[1], key: value}]}, f"Session 2 › {key}"
        if rows == "drivers":
            return {"entries": [{"drivers": [{}, {key: value}]}]}, f"Entry 1 › Driver 2 › {key}"
        if rows:
            return {"entries": [{}, {key: value}]}, f"Entry 2 › {key}"
        return {**FORMS[section], key: value}, key

    # Numbers without limits. They must still be numbers.
    FREE = [
        ("entrylist", "entries", "forcedCarModel", (-2, 99, 1000), (), "must be a number"),
        ("entrylist", "drivers", "driverCategory", (-1, 7), (), "must be a number"),
        ("entrylist", "drivers", "nationality", (-1, 9999), (), "must be a number"),
        ("bop", "entries", "carModel", (-1, 99), (), "must be a number"),
        *((section, None, "configVersion", (-1, 0, 99), (), "must be a number") for section in CONFIG_FILES),
    ]

    @staticmethod
    def edge_values(message):
        """Accepted and refused values at the limits that a message names."""
        found = re.fullmatch(r"must be (?:(-1) or )?a (whole )?number (?:of (-?\d+) or more|from (-?\d+) to (\d+))", message)
        if not found:
            return [], []
        also, whole, *limits = found.groups()
        low, high = int(limits[0] or limits[1]), limits[2] and int(limits[2])
        good, bad = [low, float(low), low + 1], [low - 1, low - 0.01]
        (bad if whole else good).append(low + 0.5)
        if high is None:
            good.append(100_000)
        else:
            good += [high, float(high)]
            bad += [high + 1, high + 0.01, high + 0.5]
        if also:
            good += [-1, -1.0]
            bad += [-2, -0.5]
        return good, bad

    def test_every_number_setting(self):
        for section, rows, key, good, bad, message in self.LIMITS + self.FREE:
            more_good, more_bad = self.edge_values(message)
            self.assertEqual(bool(more_good), message != "must be a number", message)
            for value in (*good, *more_good):
                with self.subTest(section=section, setting=key, accepted=value):
                    self.assertEqual(check(section, self.with_value(section, rows, key, value)[0]), [])
            for value in (*bad, *more_bad, "7", True, False, None, [1], {}):  # True counts as 1 in Python
                with self.subTest(section=section, setting=key, refused=value):
                    data, name = self.with_value(section, rows, key, value)
                    self.assertEqual(check(section, data), [{"section": section, "setting": name, "message": message}])

    # One setting for each kind of row, with an accepted and a refused value. test_every_number_setting
    # has the limits; this shows that every path uses them.
    ONE_OF_EACH_ROW = [
        ("configuration", None, "maxConnections", 1, 0),
        ("settings", None, "maxCarSlots", 1, 0),
        ("settings", None, "safetyRatingRequirement", 99, 100),
        ("event", None, "rain", 1.0, 1.01),
        ("event", None, "track", "some_new_track", 5),
        ("event", "sessions", "hourOfDay", 23, 24),
        ("eventRules", None, "maxDriversCount", -1, 0),
        ("assistRules", None, "stabilityControlLevelMax", 100, 101),
        ("entrylist", "entries", "raceNumber", 998, 999),
        ("entrylist", "drivers", "nationality", 9999, "7"),
        ("bop", "entries", "ballastKg", -40, -41),
    ]

    def test_one_value_of_each_row_on_every_path(self):
        never = ("configuration", "maxCarSlots")  # presets do not hold these
        for section, rows, key, good, bad in self.ONE_OF_EACH_ROW:
            for value, ok in ((good, True), (bad, False)):
                data, name = self.with_value(section, rows, key, value)
                with self.subTest(section=section, setting=name, value=value):
                    self.empty_folder()
                    self.write_forms()
                    before = self.live()
                    answers = {"save tab": self.put(section, data)}
                    stored = json.loads(self.client.get(f"/api/config/{section}").text)
                    if ok:  # compared as text, because 1 == 1.0
                        self.assertEqual(json.dumps(stored), json.dumps(data))
                    if section not in never and key not in never:
                        self.write_preset("old", {section: data})  # as stored before there were limits
                        listed = self.client.get("/api/presets").json()["presets"][0].get("problems")
                        self.assertEqual(listed, None if ok else 1)
                        body = {"name": "new", "configs": {section: data}}
                        answers.update({"save": self.client.post("/api/presets", json=body),
                                        "import": self.upload({section: data}, name="in"),
                                        "export": self.export("old"),
                                        "apply": self.apply("old")})
                    for path, r in answers.items():
                        with self.subTest(path):
                            if ok:
                                self.assertEqual(r.status_code, 200, r.text)
                            else:
                                self.assert_refused(r, name)
                    if not ok:
                        self.assertEqual((self.live(), self.backups()), (before, []))
                        self.assertEqual([p.name for p in (DATA / "presets").glob("*")],
                                         [] if len(answers) == 1 else ["old.json"])

    # An integer with 401 digits is too large for a float (issue #28).
    HUGE = 10 ** 400

    def test_integers_too_large_for_a_float_are_problems(self):
        for section, data, message in (
                ("event", lambda v: {"ambientTemp": v}, "must be a number"),
                ("event", lambda v: {"rain": v}, "must be a number from 0 to 1"),
                ("configuration", lambda v: {"maxConnections": v}, "must be a number of 1 or more"),
                ("assistRules", lambda v: {"disableAutosteer": v}, "must be 0 or 1 (or true or false)"),
                ("event", lambda v: {"track": v}, "must be text")):
            for value in (self.HUGE, -self.HUGE):
                with self.subTest(message, negative=value < 0):
                    self.assertEqual([p["message"] for p in check(section, data(value))], [message])
        for value in (10 ** 308, -10 ** 308):  # large, but a float can hold it
            with self.subTest("float-sized", negative=value < 0):
                self.assertEqual(check("event", {"ambientTemp": value}), [])

    def test_saving_an_integer_too_large_for_a_float_is_refused(self):
        before = self.live()
        for value in (self.HUGE, -self.HUGE):
            with self.subTest(negative=value < 0):
                detail = self.assert_refused(self.put("event", {**FORMS["event"], "ambientTemp": value}),
                                             "ambientTemp")
                self.assertEqual(detail["problems"][0]["message"], "must be a number")
        self.assertEqual(self.live(), before)
        self.assertEqual(self.backups(), [])

    def test_live_file_out_of_range_opens_and_can_be_corrected(self):
        bad = {**FORMS["event"], "rain": 5}
        self.write_cfg("event", bad)
        self.assertEqual(self.client.get("/api/config/event").json(), bad)
        problems = self.client.get("/api/config/event/problems").json()["problems"]
        self.assertEqual(problems, [{"section": "event", "setting": "rain", "message": "must be a number from 0 to 1"}])
        before = self.live()
        # Blocked until corrected: this tab, presets that touch the file, a preset made from it.
        self.assert_refused(self.put("event", {**bad, "ambientTemp": 20}), "rain")
        self.write_preset("track", {"event": {"track": "spa"}})
        self.assert_refused(self.apply("track"), "rain")
        body = {"name": "now", "configs": self.client.get("/api/config").json()}
        self.assert_refused(self.client.post("/api/presets", json=body), "rain")
        self.assertEqual((self.live(), self.backups()), (before, []))
        # Not blocked: other tabs, presets that do not touch it, everything that only reads,
        # a preset that replaces the value.
        for section in CONFIG_FILES:
            if section != "event":
                self.assertEqual(self.put(section, FORMS[section]).status_code, 200, section)
        self.write_preset("bop", {"bop": {"entries": []}})
        self.write_preset("options", {"settings": {"carGroup": "GT4"}})
        for name in ("bop", "options"):
            self.assertEqual(self.apply(name).status_code, 200, name)
        self.assertEqual(self.export("track").status_code, 200)
        self.assert_everything_loads()
        self.assertEqual(self.client.get("/api/config/event").json(), bad)
        self.write_preset("dry", {"event": {"rain": 0}})
        self.assertEqual(self.apply("dry").status_code, 200)
        self.assertEqual(self.client.get("/api/config/event/problems").json()["count"], 0)
        self.assertEqual(main.store.read("event")["rain"], 0)
        # And then nothing is blocked. A save corrects the value too.
        body["configs"] = self.client.get("/api/config").json()
        self.assertEqual(self.client.post("/api/presets", json=body).status_code, 200)
        self.assertEqual(self.apply("track").status_code, 200)
        self.write_cfg("event", bad)
        self.assertEqual(self.put("event", {**bad, "rain": 0.5}).status_code, 200)
        self.assertEqual(self.client.get("/api/config/event/problems").json()["count"], 0)

    def test_a_preset_with_sessions_repairs_a_bad_session(self):
        bad = {**FORMS["event"], "sessions": [SESSIONS[0], {**SESSIONS[1], "hourOfDay": 40}]}
        self.write_cfg("event", bad)
        self.write_preset("track", {"event": {"track": "spa"}})
        self.assert_refused(self.apply("track"), "Session 2 › hourOfDay")
        self.write_preset("weekend", {"event": {"sessions": SESSIONS}})  # a list is replaced as a whole
        self.assertEqual(self.apply("weekend").status_code, 200)
        self.assertEqual(self.client.get("/api/config/event/problems").json()["count"], 0)

    def test_bad_live_values_that_presets_never_hold(self):
        self.write_preset("track", {"event": {"track": "spa"}})
        self.write_preset("both", {"event": {"track": "imola"}, "settings": {"carGroup": "GT4"}})  # event comes later
        for section, key, blocked in (("configuration", "maxConnections", False), ("settings", "maxCarSlots", True)):
            with self.subTest(key):
                bad = {**FORMS[section], key: 0}
                self.write_cfg(section, bad)
                self.assertEqual(self.client.get(f"/api/config/{section}/problems").json()["count"], 1)
                self.assert_refused(self.put(section, bad), key)
                before, r = self.live(), self.apply("both")
                if blocked:  # a preset that touches the file, also its sections that are fine
                    self.assert_refused(r, key)
                    self.assertEqual(self.live(), before)
                else:
                    self.assertEqual(r.status_code, 200, r.text)
                body = {"name": "now", "overwrite": True, "configs": self.client.get("/api/config").json()}
                self.assertEqual(self.client.post("/api/presets", json=body).status_code, 200)
                self.assertEqual(self.apply("track").status_code, 200)

    def test_ports(self):
        net = FORMS["configuration"]
        for value in (True, 0, 65536, 70000, 9201.0, "9201", None):
            with self.subTest(value):
                detail = self.assert_refused(self.put("configuration", {**net, "udpPort": value}), "udpPort")
                self.assertEqual(detail["problems"][0]["message"], "must be a whole number from 1 to 65535")
        self.assertEqual(self.put("configuration", {**net, "udpPort": 1, "tcpPort": 65535}).status_code, 200)

    def test_required_settings(self):
        net = {k: v for k, v in FORMS["configuration"].items() if k != "maxConnections"}
        detail = self.assert_refused(self.put("configuration", net), "maxConnections")
        self.assertTrue(detail["problems"][0]["message"].startswith("is missing"))
        self.assert_refused(self.put("settings", {"carGroup": "GT3"}), "serverName")
        self.assert_refused(self.put("event", {"sessions": SESSIONS}), "track")
        self.assert_refused(self.put("event", {"track": "spa", "sessions": []}), "sessions")
        for section in ("eventRules", "assistRules", "entrylist", "bop"):
            with self.subTest(section):
                self.assertEqual(self.put(section, {}).status_code, 200)
        # Presets hold parts of sections: no required settings there.
        body = {"name": "part", "configs": {"event": {"track": "spa"}}}
        self.assertEqual(self.client.post("/api/presets", json=body).status_code, 200)

    def test_server_name_that_is_blank(self):
        before = self.live()
        for name in ("", "  ", "\n"):
            with self.subTest(name):
                detail = self.assert_refused(self.put("settings", {**FORMS["settings"], "serverName": name}), "serverName")
                self.assertEqual(detail["problems"][0]["message"], "must not be empty")
        self.assertEqual(self.live(), before)

    def test_apply_checks_required_settings_on_the_merged_file(self):
        self.write_cfg("event", {k: v for k, v in FORMS["event"].items() if k != "track"})
        self.write_preset("p", {"event": {"ambientTemp": 20}})
        before = self.live()
        self.assert_refused(self.apply("p"), "track")
        self.assertEqual(self.live(), before)
        self.write_preset("q", {"event": {"track": "spa"}})  # supplies what is missing
        self.assertEqual(self.apply("q").status_code, 200)

    def test_apply_creates_a_missing_file_with_the_presets_settings_only(self):
        """No starting values of the app come with them (#104)."""
        values = {
            "event": {"track": "spa", "sessions": SESSIONS},
            "eventRules": {"tyreSetCount": 8, "isRefuellingTimeFixed": True},
            "assistRules": {"disableAutosteer": 0},
            "entrylist": {"entries": []},
            "bop": {"entries": [{"track": "spa", "carModel": 3, "ballastKg": 5}]},
        }
        for section, wanted in values.items():
            with self.subTest(section):
                (DATA / "cfg" / CONFIG_FILES[section]).unlink()
                self.write_preset("p", {section: wanted})
                r = self.apply("p")
                self.assertEqual(r.status_code, 200, r.text)
                self.assertEqual(main.store.read(section), wanted)

    def test_apply_creates_a_missing_settings_file_with_the_server_settings(self):
        (DATA / "cfg" / "settings.json").unlink()
        race = {"carGroup": "GT4", "allowAutoDQ": 0}
        self.write_preset("p", {"settings": race})
        r = self.apply("p")
        self.assertEqual(r.status_code, 200, r.text)
        server = {k: v for k, v in default_for("settings").items() if k not in PORTABLE_SETTINGS}
        self.assertIn("serverName", server)
        self.assertIn("configVersion", server)
        self.assertEqual(main.store.read("settings"), {**server, **race})

    def test_apply_keeps_the_other_settings_of_an_existing_file(self):
        race = {"settings": {"carGroup": "GT4"}, "eventRules": {"tyreSetCount": 8}}
        self.write_preset("p", race)
        self.assertEqual(self.apply("p").status_code, 200)
        for section, values in race.items():
            with self.subTest(section):  # unknown settings too
                self.assertEqual(main.store.read(section), {**FORMS[section], **values})

    def test_apply_is_refused_if_a_missing_event_file_would_lack_a_required_setting(self):
        (DATA / "cfg" / "event.json").unlink()
        for setting, event in (("track", {"sessions": SESSIONS}), ("sessions", {"track": "spa"})):
            with self.subTest(setting):
                self.write_preset("p", {"settings": {"carGroup": "GT4"}, "event": event, "bop": {"entries": []}})
                before = self.live()
                detail = self.assert_refused(self.apply("p"), setting)
                self.assertTrue(detail["problems"][0]["message"].startswith("is missing"))
                self.assertEqual(self.live(), before)  # no event.json, and the others as they were
                self.assertEqual(self.backups(), [])

    def test_flags_and_numbers(self):
        for value in (True, False, 0, 1, 1.0):
            with self.subTest(value):
                self.assertEqual(self.put("assistRules", {"disableAutosteer": value}).status_code, 200)
        for value in (2, -1, "1", None, [1]):
            with self.subTest(value):
                self.assert_refused(self.put("assistRules", {"disableAutosteer": value}), "disableAutosteer")
        self.assert_refused(self.put("assistRules", {"stabilityControlLevelMax": True}), "stabilityControlLevelMax")

    def test_custom_car_override_accepts_minus_1(self):
        """Entry lists in use hold -1 (#27). It passes every path unchanged; the other flags refuse it."""
        def entrylist(**more):
            return {"forceEntryList": 0, "entries": [{"drivers": [{"playerID": "S1"}], **more}]}

        name = "overrideCarModelForCustomCar"
        for value in (-1, 0, 1, True, False):
            with self.subTest(value):
                self.assertEqual(check("entrylist", entrylist(**{name: value})), [])
        for value in (2, -2, 0.5, "-1", None, [-1]):
            with self.subTest(value):
                self.assertEqual([p["message"] for p in check("entrylist", entrylist(**{name: value}))],
                                 ["must be -1, 0 or 1 (or true or false)"])
        for other in ("overrideDriverInfo", "isServerAdmin"):
            with self.subTest(other):
                self.assert_refused(self.put("entrylist", entrylist(**{other: -1})), f"Entry 1 › {other}")

        data = entrylist(**{name: -1, "isServerAdmin": 0})
        self.assertEqual(self.put("entrylist", data).status_code, 200)
        saved = self.client.post("/api/presets", json={"name": "minus", "configs": {"entrylist": data}})
        self.assertEqual(saved.status_code, 200, saved.text)
        r = self.upload(self.export("minus").content, name="in")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.put("entrylist", entrylist()).status_code, 200)
        self.assertEqual(self.apply("in").status_code, 200)
        self.assertEqual(self.client.get("/api/config/entrylist").json(), data)

    def test_race_weekend_needs_a_practice_or_qualifying_session(self):
        detail = self.assert_refused(
            self.put("event", {"track": "spa", "sessions": [{"sessionType": "R"}, {"sessionType": "R"}]}), "sessions")
        self.assertIn("practice or qualifying", detail["problems"][0]["message"])
        self.assert_refused(self.put("event", {"track": "spa", "sessions": [{"sessionType": "X"}]}),
                            "Session 1 › sessionType", "sessions")
        self.assert_refused(self.put("event", {"track": "spa", "sessions": [{"sessionType": "X"}, {"sessionType": "Q"}]}),
                            "Session 1 › sessionType")
        self.assertEqual(self.put("event", {"track": "spa", "sessions": [{"sessionType": "P"}]}).status_code, 200)

    def test_values_that_cannot_be_stored(self):
        before = self.live()
        for raw in ('{"data": {"futureKey": NaN}}', '{"data": {"futureKey": "\\ud800"}}'):
            with self.subTest(raw):
                r = self.client.put("/api/config/bop", content=raw, headers={"Content-Type": "application/json"})
                self.assert_refused(r, "")
        raw = json.dumps({"data": {**FORMS["event"], "ambientTemp": float("nan")}})  # and in a setting with a rule
        r = self.client.put("/api/config/event", content=raw, headers={"Content-Type": "application/json"})
        self.assert_refused(r, "ambientTemp", "")
        self.assertEqual(self.live(), before)
        self.assert_everything_loads()

    def test_nesting_limit_matches_import(self):
        def deep(levels):  # levels of lists and objects, counting the section itself
            return {"entries": [], "x": json.loads("[" * (levels - 1) + "]" * (levels - 1))}
        self.assertEqual(self.put("bop", deep(31)).status_code, 200)
        self.assertEqual(self.client.post("/api/presets", json={"name": "deep", "configs": {"bop": deep(31)}}).status_code, 200)
        r = self.upload(self.export("deep").content, name="deep2")
        self.assertEqual(r.status_code, 200, r.text)
        for levels in (32, 900):
            with self.subTest(levels):
                detail = self.assert_refused(self.put("bop", deep(levels)), "")
                self.assertEqual(detail["problems"][0]["message"], "is nested too deeply")
        self.assert_everything_loads()

    def test_problem_list_is_capped(self):
        detail = self.put("bop", {"entries": [{"track": 1}] * 200}).json()["detail"]
        self.assertEqual((len(detail["problems"]), detail["count"]), (50, 200))

    def test_labels(self):
        problems = check("entrylist", {"entries": [{}, {"drivers": [{}, {"playerID": 7}]}]})
        self.assertEqual(problems, [{"section": "entrylist", "setting": "Entry 2 › Driver 2 › playerID",
                                     "message": "must be text"}])
        self.assertEqual(check("bop", []), [{"section": "bop", "setting": "", "message": "must be a JSON object"}])

    # ---------- unreadable live files ----------
    def test_unreadable_file_is_offered_for_repair(self):
        self.write_cfg("bop", '{"entries": [\n  {"track": "spa" "carModel": 3}\n]}')
        r = self.client.get("/api/config/bop")
        self.assertEqual(r.status_code, 422)
        detail = r.json()["detail"]
        self.assertIn("bop.json is not valid JSON", detail["message"])
        self.assertEqual((detail["unreadable"]["line"], detail["unreadable"]["column"]), (2, 19))
        self.assertTrue(detail["unreadable"]["text"].startswith('{"entries"'))  # BOM removed
        everything = self.client.get("/api/config").json()
        self.assertEqual(everything["bop"]["_error"], detail["message"])
        self.assertEqual(everything["event"], FORMS["event"])
        broken = self.live()["bop.json"]
        self.assertEqual(self.put("bop", {"entries": []}).status_code, 200)  # repair works
        self.assertEqual([p.read_bytes() for p in self.backups()], [broken])
        self.assertEqual(self.client.get("/api/config/bop").status_code, 200)

    def test_files_without_a_bom(self):
        text = '{\n  "entries": [{"track": "spa", "carModel": 3}]\n}'
        for label, raw in (("utf-8, even length", text.encode()), ("utf-8, odd length", (text + " ").encode()),
                           ("utf-8 with BOM", b"\xef\xbb\xbf" + text.encode()),
                           ("utf-16le without BOM", text.encode("utf-16-le")),
                           ("utf-8, not ASCII", '{"entries": [], "x": "Zoë"}'.encode())):
            with self.subTest(label):
                (DATA / "cfg" / "bop.json").write_bytes(raw)
                r = self.client.get("/api/config/bop")
                self.assertEqual(r.status_code, 200, r.text)
                self.assertIn("entries", r.json())
        self.assertEqual(self.client.get("/api/config/bop").json()["x"], "Zoë")
        self.assertEqual(len(self.client.get("/api/config/bop").json()), 2)

    def test_problems_of_a_live_file(self):
        self.assertEqual(self.client.get("/api/config/event/problems").json(), {"problems": [], "count": 0})
        self.write_cfg("event", {**FORMS["event"], "ambientTemp": "hot"})
        r = self.client.get("/api/config/event/problems").json()
        self.assertEqual(([p["setting"] for p in r["problems"]], r["count"]), (["ambientTemp"], 1))
        self.write_preset("track", {"event": {"track": "spa"}})  # does not replace the bad value
        before = self.live()
        self.assert_refused(self.apply("track"), "ambientTemp")
        self.assertEqual(self.live(), before)
        hand_edited = {**FORMS["event"], "ambientTemp": "hot"}
        del hand_edited["track"]
        self.write_cfg("event", hand_edited)
        r = self.client.get("/api/config/event/problems").json()
        self.assertEqual([p["setting"] for p in r["problems"]], ["ambientTemp", "track"])
        self.assertEqual(self.client.get("/api/config/event").json(), hand_edited)
        self.write_cfg("bop", "not json")
        r = self.client.get("/api/config/bop/problems").json()
        self.assertIn("bop.json is not valid JSON", r["problems"][0]["message"])
        self.assertEqual(self.client.get("/api/config/nope/problems").status_code, 400)

    def test_on_off_settings_that_hold_1_are_named(self):
        """The server reads 1 as off. A warning only: nothing is refused for it."""
        on = ["isRefuellingAllowedInRace", "isRefuellingTimeFixed", "isMandatoryPitstopRefuellingRequired",
              "isMandatoryPitstopTyreChangeRequired", "isMandatoryPitstopSwapDriverRequired"]
        ask = lambda section="eventRules": self.client.get(f"/api/config/{section}/problems").json()
        self.write_cfg("eventRules", dict.fromkeys(on, 1))
        found = ask()
        self.assertEqual((found["count"], [p["setting"] for p in found["problems"]]), (5, on))
        self.assertEqual({(p["section"], p["message"]) for p in found["problems"]},
                         {("eventRules", "is 1, which the server reads as off. "
                                         "Saving this tab turns it on, unless you turn it off first")})
        for value in (0, True, False):
            with self.subTest(value):
                self.write_cfg("eventRules", dict.fromkeys(on, value))
                self.assertEqual(ask(), {"problems": [], "count": 0})
        self.write_cfg("eventRules", "[1]")  # not an object: only the usual problem
        self.assertEqual(ask()["count"], 1)
        self.assertEqual(ask("settings"), {"problems": [], "count": 0})  # holds 1, which is right there

    def test_a_preset_applies_over_a_live_file_that_holds_1(self):
        self.write_cfg("eventRules", {"isRefuellingAllowedInRace": 1, "isRefuellingTimeFixed": 0, "tyreSetCount": 4})
        self.write_preset("sets", {"eventRules": {"tyreSetCount": 8}})  # holds none of the on/off settings
        self.assertEqual(self.apply("sets").status_code, 200)
        live = main.store.read("eventRules")
        self.assertIs(live["isRefuellingAllowedInRace"], True)
        self.assertIs(live["isRefuellingTimeFixed"], False)
        self.assertEqual(live["tyreSetCount"], 8)

    def test_several_problems_are_named_on_every_path(self):
        """All problems of three sections in one answer, with the count, and nothing is written."""
        event = {"track": "spa", "rain": 5, "sessions": [SESSIONS[0], {**SESSIONS[1], "hourOfDay": 40}]}
        bad = {"event": event, "eventRules": {"tyreSetCount": 0}, "bop": {"entries": [{"ballastKg": 101}]}}
        good = {"event": {**event, "rain": 1, "sessions": SESSIONS}, "eventRules": {"tyreSetCount": 1},
                "bop": {"entries": [{"ballastKg": 100}]}}
        in_event = ["rain: must be a number from 0 to 1", "Session 2 › hourOfDay: must be a whole number from 0 to 23"]
        everywhere = [*in_event, "tyreSetCount: must be a number of 1 or more",
                      "Entry 1 › ballastKg: must be a number from -40 to 100"]

        def answers(configs):
            """Path, answer, problems when refused, how the message starts."""
            def body(name, **more):
                return {"name": name, "configs": configs, **more}
            yield "save tab", self.put("event", configs["event"]), in_event, "Nothing was saved"
            yield "save", self.client.post("/api/presets", json=body("new")), everywhere, "The preset was not saved"
            yield ("save over", self.client.post("/api/presets", json=body("old", overwrite=True)), everywhere,
                   "The preset was not saved")
            yield "update", self.client.put("/api/presets/old", json=body("old")), everywhere, "The preset was not saved"
            yield "import", self.upload(configs, name="in"), everywhere, "The preset was not imported"
            yield "import over", self.upload(configs, name="old", overwrite="true"), everywhere, "The preset was not imported"
            yield "export", self.export("stored"), everywhere, "This preset cannot be exported"
            yield "apply", self.apply("stored"), everywhere, "No changes were made"

        def on_disk():
            return self.live(), self.backups(), {p.name: p.read_bytes() for p in (DATA / "presets").iterdir()}

        self.write_preset("stored", bad)
        self.write_preset("old", {"event": {"track": "imola"}})
        listed = {p["file"]: p for p in self.client.get("/api/presets").json()["presets"]}
        self.assertEqual((listed["stored"]["problems"], listed["stored"]["configs"]), (4, bad))  # Preview still shows it
        before = on_disk()
        for path, r, problems, message in answers(bad):
            with self.subTest(path):
                self.assertEqual(r.status_code, 422, r.text)
                detail = r.json()["detail"]
                self.assertEqual(sorted(f"{p['setting']}: {p['message']}" for p in detail["problems"]), sorted(problems))
                self.assertEqual({p["section"] for p in detail["problems"]}, {"event"} if path == "save tab" else set(bad))
                self.assertEqual(detail["count"], len(problems))
                self.assertTrue(detail["message"].startswith(message), detail["message"])
                self.assertEqual(on_disk(), before)
        self.assert_everything_loads()
        self.write_preset("stored", good)  # the same with the values corrected
        for path, r, _, _ in answers(good):
            with self.subTest(path, corrected=True):
                self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual({s: main.store.read(s) for s in ("event", "bop")},
                         {"event": good["event"], "bop": {**FORMS["bop"], **good["bop"]}})

    def test_saving_a_refused_preset_again_repairs_it(self):
        self.write_preset("old", {"event": {"rain": 5}})
        body = {"name": "old", "overwrite": True, "configs": self.client.get("/api/config").json()}
        self.assertEqual(self.client.post("/api/presets", json=body).status_code, 200)
        self.assertNotIn("problems", self.client.get("/api/presets").json()["presets"][0])
        self.assertEqual(self.apply("old").status_code, 200)

    def test_preset_list_marks_presets_that_fail_the_check(self):
        self.write_preset("race-only", {"event": {"track": "spa", "sessions": [{"sessionType": "R"}]}})
        self.write_preset("good", {"event": {"track": "spa"}})
        listed = {p["file"]: p for p in self.client.get("/api/presets").json()["presets"]}
        self.assertEqual(listed["race-only"].get("problems"), 1)
        self.assertNotIn("problems", listed["good"])
        stored = (DATA / "presets" / "race-only.json").read_bytes().decode("utf-16-le")
        self.assertNotIn('"problems"', stored)  # added by list() only, never written

    def test_saving_a_preset_refuses_an_unreadable_section(self):
        self.write_cfg("bop", "not json")
        body = {"name": "n4", "configs": self.client.get("/api/config").json()}
        detail = self.assert_refused(self.client.post("/api/presets", json=body), "")
        self.assertEqual(detail["problems"][0]["section"], "bop")
        self.assertFalse((DATA / "presets" / "n4.json").exists())

    def test_saving_a_preset_ignores_sections_presets_never_hold(self):
        self.write_cfg("configuration", "not json")
        body = {"name": "fine", "configs": self.client.get("/api/config").json()}
        self.assertEqual(self.client.post("/api/presets", json=body).status_code, 200)

    def test_apply_writes_nothing_when_a_live_file_is_bad(self):
        self.write_preset("p", {"event": {"track": "spa"}, "bop": {"entries": []}})
        for text, message in (("not json", "bop.json is not valid JSON"), ("[1, 2]", "must be a JSON object")):
            with self.subTest(text):
                self.write_cfg("bop", text)
                before = self.live()
                detail = self.assert_refused(self.apply("p"), "")
                self.assertIn(message, detail["problems"][0]["message"])
                self.assertTrue(detail["message"].startswith("No changes were made"))
                self.assertEqual(self.live(), before)
                self.assertEqual(self.backups(), [])
        self.write_preset("track", {"event": {"track": "spa"}})  # does not touch the bad file
        self.assertEqual(self.apply("track").status_code, 200)

    def test_old_invalid_presets_are_refused_by_apply_and_export(self):
        self.write_preset("race-only", {"event": {"track": "spa", "sessions": [{"sessionType": "R"}]}})
        before = self.live()
        self.assert_refused(self.apply("race-only"), "sessions")
        self.assert_refused(self.export("race-only"), "sessions")
        self.assertEqual(self.live(), before)
        self.assertEqual(self.client.delete("/api/presets/race-only").status_code, 200)


if __name__ == "__main__":
    unittest.main()
