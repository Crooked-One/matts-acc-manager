"""Automated tests for the shared config checks (issue #3).

Run:  .venv/bin/python test_config_rules.py

Uses a temporary data folder and no Docker socket, so it never touches ./data
or a running server. Cases follow section 6 of docs/config-validation-design.md.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

# app.main reads these when it is imported, so set them first.
_TMP = tempfile.TemporaryDirectory(prefix="acc-rules-test-")
DATA = Path(_TMP.name)
os.environ["ACC_DATA_DIR"] = str(DATA)
os.environ["DOCKER_SOCKET"] = str(DATA / "no-docker.sock")
os.environ.pop("ACC_CONFIG_DIR", None)

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.auth import COOKIE_NAME  # noqa: E402
from app.config_rules import check  # noqa: E402
from app.config_store import CONFIG_FILES, default_for  # noqa: E402

# In one process with the other test file, app.main already uses that file's folder.
DATA = Path(main.DATA_DIR)
if not DATA.name.startswith(("acc-rules-test-", "acc-preset-test-")):
    raise SystemExit(f"app.main uses {DATA}, which is not a test folder")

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
                 "dumpEntryList": 0, "isRaceLocked": 0, "isPrePhaseLocked": 1, "doDriverSwapBroadcast": 1,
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


class ConfigRulesTest(unittest.TestCase):
    def setUp(self):
        for name in ("cfg", "cfg-backups", "presets", "log"):
            shutil.rmtree(DATA / name, ignore_errors=True)
        for section, values in FORMS.items():
            main.store.write(section, values, backup=False)
        self.client = TestClient(main.app)
        self.client.cookies.set(COOKIE_NAME, main.auth.create_session("tester"))

    # ---------- helpers ----------
    def live(self):
        return {p.name: p.read_bytes() for p in (DATA / "cfg").glob("*.json")}

    def backups(self):
        return sorted(p.name for p in (DATA / "cfg-backups").glob("*")) if (DATA / "cfg-backups").is_dir() else []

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

    def corrupt(self, section, text="not json"):
        (DATA / "cfg" / CONFIG_FILES[section]).write_bytes(("\ufeff" + text).encode("utf-16-le"))

    def preset(self, slug, configs):
        path = DATA / "presets" / f"{slug}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(("\ufeff" + json.dumps({"name": slug, "configs": configs})).encode("utf-16-le"))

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
        self.assertEqual(self.live(), before)
        self.assertEqual(self.backups(), [])

    def test_forms_defaults_and_unknown_keys_still_save(self):
        for section in CONFIG_FILES:
            for data in (FORMS[section], default_for(section)):
                with self.subTest(section=section, data=data):
                    self.assertEqual(self.put(section, data).status_code, 200, self.put(section, data).text)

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

    # section, name of the row's list or None, setting, accepted values, refused values
    LIMITS = [
        ("configuration", None, "maxConnections", (1, 85, 5000), (0, -1)),
        ("settings", None, "maxCarSlots", (1, 60), (0, -1)),
        ("settings", None, "trackMedalsRequirement", (-1, 0, 3, 3.0), (-2, 4, 1.5)),
        ("settings", None, "safetyRatingRequirement", (-1, 0, 99), (-2, 100, 50.5)),
        ("settings", None, "racecraftRatingRequirement", (-1, 0, 99), (-2, 100, 50.5)),
        ("settings", None, "formationLapType", (0, 1, 2, 3, 4, 5), (-1, 6, 1.5)),
        ("settings", None, "latencyStrategy", (-1, 0, 9), ()),
        ("event", None, "preRaceWaitingTimeSeconds", (5, 30, 300), (4, 0, -1)),
        ("event", None, "sessionOverTimeSeconds", (0, 185), (-1,)),
        ("event", None, "postQualySeconds", (0, 120), (-1,)),
        ("event", None, "postRaceSeconds", (0, 200), (-1,)),
        ("event", None, "ambientTemp", (-30, 5, 70, 21.5), ()),
        ("event", None, "cloudLevel", (0, 0.25, 0.37, 0.30000001192092896, 1, 1.0), (-0.1, 1.01, 5)),
        ("event", None, "rain", (0, 0.0, 0.45, 1), (-0.1, 1.01, 5)),
        ("event", None, "weatherRandomness", (0, 7, 7.0), (-1, 8, 2.5)),
        ("event", "sessions", "hourOfDay", (0, 23, 10.0), (-1, 24, 40, 10.5)),
        ("event", "sessions", "dayOfWeekend", (1, 3), (0, 4, 1.5)),
        ("event", "sessions", "timeMultiplier", (0, 24), (-1, 25, 1.5)),
        ("event", "sessions", "sessionDurationMinutes", (1, 1440, 5000), (0, -5)),
        ("eventRules", None, "qualifyStandingType", (0, 1, 2, 7), ()),
        ("eventRules", None, "pitWindowLengthSec", (-1, 0, 600), (-2,)),
        ("eventRules", None, "driverStintTimeSec", (-1, 0, 4200), (-2,)),
        ("eventRules", None, "maxTotalDrivingTime", (-1, 0, 4200), (-2,)),
        ("eventRules", None, "mandatoryPitstopCount", (0, 5), (-1,)),
        ("eventRules", None, "maxDriversCount", (-1, 1, 5), (-2, 0)),
        ("eventRules", None, "tyreSetCount", (1, 50), (0, -1)),
        ("assistRules", None, "stabilityControlLevelMax", (0, 25, 100), (-1, 101)),
        ("entrylist", "entries", "raceNumber", (-1, 1, 998), (-2, 0, 999, 7.5)),
        ("entrylist", "entries", "defaultGridPosition", (-1, 0, 1, 60), (-2,)),
        ("entrylist", "entries", "ballastKg", (-40, 0, 2.5, 100), (-41, 101)),
        ("entrylist", "entries", "restrictor", (0, 20), (-1, 21)),
        ("bop", "entries", "ballastKg", (-40, 0, 2.5, 100), (-41, 101)),
        ("bop", "entries", "restrictor", (0, 20), (-1, 21)),
    ]

    def limit_cases(self):
        """Section, whole section data, setting as a problem names it, value, whether it is accepted."""
        for section, rows, key, good, bad in self.LIMITS:
            for value, ok in [(v, True) for v in good] + [(v, False) for v in bad]:
                if rows == "sessions":
                    data = {**FORMS["event"], "sessions": [SESSIONS[0], {**SESSIONS[1], key: value}]}
                    name = f"Session 2 › {key}"
                elif rows:
                    data, name = {"entries": [{}, {key: value}]}, f"Entry 2 › {key}"
                else:
                    data, name = {**FORMS[section], key: value}, key
                yield section, data, name, value, ok

    def test_limits_when_a_tab_is_saved(self):
        for section, data, name, value, ok in self.limit_cases():
            with self.subTest(section=section, setting=name, value=value):
                before = self.live()
                r = self.put(section, data)
                if ok:
                    self.assertEqual(r.status_code, 200, r.text)
                    self.assertEqual(self.client.get(f"/api/config/{section}").json(), data)
                else:
                    self.assert_refused(r, name)
                    self.assertEqual(self.live(), before)

    def test_limits_on_every_preset_path(self):
        def upload(configs):
            doc = {"format": "acc-manager-preset", "formatVersion": 1, "preset": {"name": "x"}, "configs": configs}
            return self.client.post("/api/presets/import", data={"name": "in"},
                                    files={"file": ("x.accpreset.json", json.dumps(doc), "application/json")})
        never = ("configuration", "maxCarSlots", "latencyStrategy")  # presets do not hold these
        for section, data, name, value, ok in self.limit_cases():
            if section in never or name in never:
                continue
            with self.subTest(section=section, setting=name, value=value):
                shutil.rmtree(DATA / "presets", ignore_errors=True)
                before = self.live()
                self.preset("old", {section: data})  # as stored before there were limits
                listed = self.client.get("/api/presets").json()["presets"][0].get("problems")
                self.assertEqual(listed, None if ok else 1)
                saved = self.client.post("/api/presets", json={"name": "new", "configs": {section: data}})
                answers = {"save": saved, "import": upload({section: data}),
                           "export": self.client.get("/api/presets/old/export"),
                           "apply": self.client.post("/api/presets/old/apply")}
                for path, r in answers.items():
                    with self.subTest(path):
                        if ok:
                            self.assertEqual(r.status_code, 200, r.text)
                        else:
                            self.assert_refused(r, name)
                if not ok:
                    self.assertEqual(self.live(), before)
                    self.assertEqual([p.name for p in (DATA / "presets").iterdir()], ["old.json"])

    def test_limit_messages(self):
        for section, data, message in (
                ("event", {"rain": 5}, "must be a number from 0 to 1"),
                ("event", {"weatherRandomness": 8}, "must be a whole number from 0 to 7"),
                ("event", {"preRaceWaitingTimeSeconds": 4}, "must be a number of 5 or more"),
                ("eventRules", {"maxDriversCount": 0}, "must be -1 or a number of 1 or more"),
                ("entrylist", {"entries": [{"raceNumber": 0}]}, "must be -1 or a whole number from 1 to 998")):
            with self.subTest(message):
                self.assertEqual([p["message"] for p in check(section, data)], [message])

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
        self.corrupt("event", json.dumps(bad))
        self.assertEqual(self.client.get("/api/config/event").json(), bad)
        problems = self.client.get("/api/config/event/problems").json()["problems"]
        self.assertEqual([p["setting"] for p in problems], ["rain"])
        # Blocked until corrected: this tab, presets that touch the file, a preset made from it.
        self.assert_refused(self.put("event", {**bad, "ambientTemp": 20}), "rain")
        self.preset("track", {"event": {"track": "spa"}})
        self.assert_refused(self.client.post("/api/presets/track/apply"), "rain")
        body = {"name": "now", "configs": self.client.get("/api/config").json()}
        self.assert_refused(self.client.post("/api/presets", json=body), "rain")
        # Not blocked: other tabs, presets that do not touch it, a preset that replaces the value.
        self.assertEqual(self.put("bop", FORMS["bop"]).status_code, 200)
        self.preset("bop", {"bop": {"entries": []}})
        self.assertEqual(self.client.post("/api/presets/bop/apply").status_code, 200)
        self.preset("dry", {"event": {"rain": 0}})
        self.assertEqual(self.client.post("/api/presets/dry/apply").status_code, 200)
        self.assertEqual(self.client.get("/api/config/event/problems").json()["count"], 0)

    def test_ports(self):
        net = FORMS["configuration"]
        for value in (True, 0, 70000, 9201.0, "9201", None):
            with self.subTest(value):
                self.assert_refused(self.put("configuration", {**net, "udpPort": value}), "udpPort")
        self.assertEqual(self.put("configuration", {**net, "udpPort": 1, "tcpPort": 65535}).status_code, 200)

    def test_required_settings(self):
        net = {k: v for k, v in FORMS["configuration"].items() if k != "maxConnections"}
        self.assert_refused(self.put("configuration", net), "maxConnections")
        self.assert_refused(self.put("settings", {"carGroup": "GT3"}), "serverName")
        self.assert_refused(self.put("event", {"sessions": SESSIONS}), "track")
        self.assert_refused(self.put("event", {"track": "spa", "sessions": []}), "sessions")
        for section in ("eventRules", "assistRules", "entrylist", "bop"):
            with self.subTest(section):
                self.assertEqual(self.put(section, {}).status_code, 200)
        # Presets hold parts of sections: no required settings there.
        body = {"name": "part", "configs": {"event": {"track": "spa"}}}
        self.assertEqual(self.client.post("/api/presets", json=body).status_code, 200)

    def test_apply_checks_required_settings_on_the_merged_file(self):
        self.corrupt("event", json.dumps({k: v for k, v in FORMS["event"].items() if k != "track"}))
        self.preset("p", {"event": {"ambientTemp": 20}})
        before = self.live()
        self.assert_refused(self.client.post("/api/presets/p/apply"), "track")
        self.assertEqual(self.live(), before)
        self.preset("q", {"event": {"track": "spa"}})  # supplies what is missing
        self.assertEqual(self.client.post("/api/presets/q/apply").status_code, 200)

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

        def upload(content):
            return self.client.post("/api/presets/import", data={"name": "in"},
                                    files={"file": ("x.accpreset.json", content, "application/json")})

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
        r = upload(self.client.get("/api/presets/minus/export").content)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.put("entrylist", entrylist()).status_code, 200)
        self.assertEqual(self.client.post("/api/presets/in/apply").status_code, 200)
        self.assertEqual(self.client.get("/api/config/entrylist").json(), data)

    def test_race_weekend_needs_a_practice_or_qualifying_session(self):
        detail = self.assert_refused(
            self.put("event", {"track": "spa", "sessions": [{"sessionType": "R"}, {"sessionType": "R"}]}), "sessions")
        self.assertIn("practice or qualifying", detail["problems"][0]["message"])
        self.assert_refused(self.put("event", {"track": "spa", "sessions": [{"sessionType": "X"}]}),
                            "Session 1 › sessionType", "sessions")
        self.assertEqual(self.put("event", {"track": "spa", "sessions": [{"sessionType": "P"}]}).status_code, 200)

    def test_values_that_cannot_be_stored(self):
        before = self.live()
        for raw in ('{"data": {"futureKey": NaN}}', '{"data": {"futureKey": "\\ud800"}}'):
            with self.subTest(raw):
                r = self.client.put("/api/config/bop", content=raw, headers={"Content-Type": "application/json"})
                self.assert_refused(r, "")
        self.assertEqual(self.live(), before)

    def test_nesting_limit_matches_import(self):
        def deep(levels):  # levels of lists and objects, counting the section itself
            return {"entries": [], "x": json.loads("[" * (levels - 1) + "]" * (levels - 1))}
        self.assertEqual(self.put("bop", deep(31)).status_code, 200)
        self.assertEqual(self.client.post("/api/presets", json={"name": "deep", "configs": {"bop": deep(31)}}).status_code, 200)
        exported = self.client.get("/api/presets/deep/export")
        r = self.client.post("/api/presets/import", data={"name": "deep2"},
                             files={"file": ("x.accpreset.json", exported.content, "application/json")})
        self.assertEqual(r.status_code, 200, r.text)
        for levels in (32, 900):
            with self.subTest(levels):
                self.assert_refused(self.put("bop", deep(levels)), "")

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
        self.corrupt("bop", '{"entries": [\n  {"track": "spa" "carModel": 3}\n]}')
        r = self.client.get("/api/config/bop")
        self.assertEqual(r.status_code, 422)
        detail = r.json()["detail"]
        self.assertIn("bop.json is not valid JSON", detail["message"])
        self.assertEqual((detail["unreadable"]["line"], detail["unreadable"]["column"]), (2, 19))
        self.assertTrue(detail["unreadable"]["text"].startswith('{"entries"'))  # BOM removed
        self.assertEqual(self.client.get("/api/config").json()["bop"]["_error"], detail["message"])
        self.assertEqual(self.put("bop", {"entries": []}).status_code, 200)  # repair works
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
        self.corrupt("event", json.dumps({**FORMS["event"], "ambientTemp": "hot"}))
        r = self.client.get("/api/config/event/problems").json()
        self.assertEqual(([p["setting"] for p in r["problems"]], r["count"]), (["ambientTemp"], 1))
        self.corrupt("bop")
        r = self.client.get("/api/config/bop/problems").json()
        self.assertIn("bop.json is not valid JSON", r["problems"][0]["message"])
        self.assertEqual(self.client.get("/api/config/nope/problems").status_code, 400)

    def test_preset_list_marks_presets_that_fail_the_check(self):
        self.preset("race-only", {"event": {"track": "spa", "sessions": [{"sessionType": "R"}]}})
        self.preset("good", {"event": {"track": "spa"}})
        listed = {p["file"]: p for p in self.client.get("/api/presets").json()["presets"]}
        self.assertEqual(listed["race-only"].get("problems"), 1)
        self.assertNotIn("problems", listed["good"])
        stored = (DATA / "presets" / "race-only.json").read_bytes().decode("utf-16-le")
        self.assertNotIn('"problems"', stored)  # added by list() only, never written

    def test_saving_a_preset_refuses_an_unreadable_section(self):
        self.corrupt("bop")
        body = {"name": "n4", "configs": self.client.get("/api/config").json()}
        detail = self.assert_refused(self.client.post("/api/presets", json=body), "")
        self.assertEqual(detail["problems"][0]["section"], "bop")
        self.assertFalse((DATA / "presets" / "n4.json").exists())

    def test_saving_a_preset_ignores_sections_presets_never_hold(self):
        self.corrupt("configuration")
        body = {"name": "fine", "configs": self.client.get("/api/config").json()}
        self.assertEqual(self.client.post("/api/presets", json=body).status_code, 200)

    def test_saving_a_preset_refuses_invalid_values(self):
        body = {"name": "bad", "configs": {"event": {"track": 5, "sessions": SESSIONS}}}
        self.assert_refused(self.client.post("/api/presets", json=body), "track")
        self.assertFalse((DATA / "presets" / "bad.json").exists())

    def test_apply_writes_nothing_when_a_live_file_is_bad(self):
        self.preset("p", {"event": {"track": "spa"}, "bop": {"entries": []}})
        for text, message in (("not json", "bop.json is not valid JSON"), ("[1, 2]", "must be a JSON object")):
            with self.subTest(text):
                self.corrupt("bop", text)
                before = self.live()
                detail = self.assert_refused(self.client.post("/api/presets/p/apply"), "")
                self.assertIn(message, detail["problems"][0]["message"])
                self.assertTrue(detail["message"].startswith("No changes were made"))
                self.assertEqual(self.live(), before)
                self.assertEqual(self.backups(), [])

    def test_apply_checks_live_values_the_preset_does_not_replace(self):
        self.corrupt("event", json.dumps({**FORMS["event"], "ambientTemp": "hot"}))
        self.preset("p", {"event": {"track": "spa"}})
        before = self.live()
        self.assert_refused(self.client.post("/api/presets/p/apply"), "ambientTemp")
        self.assertEqual(self.live(), before)

    def test_old_invalid_presets_are_refused_by_apply_and_export(self):
        self.preset("race-only", {"event": {"track": "spa", "sessions": [{"sessionType": "R"}]}})
        before = self.live()
        self.assert_refused(self.client.post("/api/presets/race-only/apply"), "sessions")
        self.assert_refused(self.client.get("/api/presets/race-only/export"), "sessions")
        self.assertEqual(self.live(), before)
        self.assertEqual(self.client.delete("/api/presets/race-only").status_code, 200)

    def test_apply_and_round_trip_still_work(self):
        self.preset("good", {"event": {"track": "spa", "sessions": SESSIONS}, "bop": FORMS["bop"]})
        r = self.client.post("/api/presets/good/apply")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(sorted(r.json()["applied"]), ["bop", "event"])
        self.assertEqual(main.store.read("event")["track"], "spa")
        exported = self.client.get("/api/presets/good/export")
        self.assertEqual(exported.status_code, 200)
        r = self.client.post("/api/presets/import", data={"name": "again"},
                             files={"file": ("x.accpreset.json", exported.content, "application/json")})
        self.assertEqual(r.status_code, 200, r.text)


if __name__ == "__main__":
    unittest.main()
