"""Automated tests for preset export and import, and for preset requests from other origins.

Run:  .venv/bin/python test_preset_transfer.py

Uses a temporary data folder and no Docker socket, so it never touches ./data
or a running server. Cases follow section 8 of
docs/preset-import-export-design.md and section 6 of docs/preset-origin-design.md.
The parts removed from both documents are in git (see the top of each).
"""
from __future__ import annotations

import asyncio
import io
import json
import shutil
import unittest
import zipfile
from unittest import mock

import httpx
from fastapi.testclient import TestClient

from test_helpers import DATA, AppTest, main, preset_doc as doc  # before anything from app

from app.config_rules import ROWS
from app.config_store import CONFIG_FILES, default_for
from app.docker_ctl import DockerCtl

LIVE = {
    "configuration": {"udpPort": 9500, "tcpPort": 9501, "maxConnections": 40},
    "settings": {
        "serverName": "LIVE-name", "password": "LIVE-join", "adminPassword": "LIVE-admin",
        "spectatorPassword": "LIVE-spec", "maxCarSlots": 17, "carGroup": "GT4", "centralEntryListPath": "LIVE-path",
    },
    "event": {"track": "monza", "sessions": [{"sessionType": "P"}, {"sessionType": "R"}]},
    "entrylist": {"entries": [{"raceNumber": 1, "isServerAdmin": 1, "drivers": []}], "forceEntryList": 0},
}

SECRETS = {
    "serverName": "SECRET-name", "password": "SECRET-join", "adminPassword": "SECRET-admin",
    "spectatorPassword": "SECRET-spec", "centralEntryListPath": "SECRET-path", "unknownKey": "SECRET-unknown",
}

SOURCE = {
    "configuration": {"udpPort": 54321},
    "settings": {**SECRETS, "maxCarSlots": 63, "carGroup": "GT3", "allowAutoDQ": 1},
    "event": {"track": "spa", "sessions": [{"sessionType": "Q"}, {"sessionType": "R"}]},
    "eventRules": {"qualifyStandingType": 1},
    "assistRules": {"disableAutosteer": 1},
    "entrylist": {
        "entries": [{
            "raceNumber": 23, "isServerAdmin": 1,
            "drivers": [{"firstName": "Zoë", "lastName": "Driver", "playerID": "S76561198000000023"}],
        }],
        "forceEntryList": 1,
    },
    "bop": {"entries": [{"track": "spa", "carModel": 1, "ballastKg": 5, "restrictor": 2}]},
}

CHECK = "/api/presets/import/check"
EVENT = {"event": {"track": "suzuka", "sessions": [{"sessionType": "Q"}, {"sessionType": "R"}]}}


def text(value) -> bytes:
    return json.dumps(value, ensure_ascii=False).encode("utf-8")


def raw_event(value: str) -> bytes:
    """A file holding JSON text that json.dumps would refuse to produce."""
    return ('{"format":"acc-manager-preset","formatVersion":1,"configs":{"event":'
            '{"track":"spa","x":' + value + "}}}").encode("utf-8")


def nested(levels: int) -> bytes:
    """A file whose configs are nested this deep, counting configs and event."""
    return raw_event("[" * (levels - 2) + "]" * (levels - 2))


class PresetTransferTest(AppTest):
    def setUp(self):
        super().setUp()
        for section, values in LIVE.items():
            main.store.write(section, values)
        self.write_preset("source", SOURCE)

    # ---------- helpers ----------
    def saved(self, name):
        """The preset as the list route returns it; also proves that the list still loads."""
        r = self.client.get("/api/presets")
        self.assertEqual(r.status_code, 200)
        return next((p for p in r.json()["presets"] if p.get("name") == name), None)

    def assert_rejected(self, content: bytes, **kwargs):
        r = self.upload(content, **kwargs)
        self.assertEqual(r.status_code, 422, r.text)
        detail = r.json()["detail"]  # text, or an object with a problem list
        self.assertIsInstance(detail if isinstance(detail, str) else detail["message"], str)
        self.assertIsNone(self.saved("imported"))

    # ---------- import check ----------
    def test_check_answers_like_the_import_and_writes_nothing(self):
        content = self.export("source").content

        def everything():
            return {str(p): p.read_bytes() for p in DATA.rglob("*") if p.is_file()}

        def send(path, **data):
            return self.upload(content, route="/api/presets/import" + path, **data)

        before = everything()
        for data, status in (({"name": "new", "label": "New One"}, 200), ({"name": "source"}, 409),
                             ({"name": "source", "overwrite": "true"}, 200), ({"name": ""}, 422),
                             ({"name": "x" * 65}, 422)):
            with self.subTest(data=data):
                checked = send("/check", **data)
                self.assertEqual(checked.status_code, status, checked.text)
                self.assertEqual(everything(), before)
        content = json.dumps({**json.loads(content), "configs": {"event": {"track": 7}}}).encode()
        refused = send("/check", name="new")
        self.assertEqual(refused.status_code, 422)
        self.assertEqual(refused.json()["detail"]["problems"][0]["setting"], "track")
        self.assertEqual(everything(), before)
        content = self.export("source").content
        for data in ({"name": "new", "label": "New One"}, {"name": "source", "overwrite": "true"}):
            self.assertEqual(send("/check", **data).json(), send("", **data).json())

    def test_check_does_not_reserve_the_name(self):
        """A preset made by someone else after the check is not overwritten."""
        content = self.export("source").content
        self.assertEqual(self.upload(content, name="race", route=CHECK).status_code, 200)
        theirs = self.write_preset("race", EVENT)
        was = theirs.read_bytes()
        self.assertEqual(self.upload(content, name="race").status_code, 409)
        self.assertEqual(theirs.read_bytes(), was)

    # ---------- export ----------
    def test_export_leaves_private_values_out(self):
        r = self.export("source")
        self.assertEqual(r.status_code, 200)
        for private in ("SECRET-", "unknownKey", "configuration", "udpPort", "54321", "maxCarSlots"):
            self.assertNotIn(private, r.text)
        configs = r.json()["configs"]
        self.assertEqual(configs["settings"], {"carGroup": "GT3", "allowAutoDQ": 1})
        for section in ("event", "eventRules", "assistRules", "bop"):
            self.assertEqual(configs[section], SOURCE[section])
        entry = configs["entrylist"]["entries"][0]
        self.assertEqual(entry["isServerAdmin"], 0)
        self.assertEqual(entry["drivers"], SOURCE["entrylist"]["entries"][0]["drivers"])
        self.assertEqual(set(configs), set(SOURCE) - {"configuration"})
        self.assertEqual({k: r.json()[k] for k in ("format", "formatVersion", "preset")},
                         {"format": "acc-manager-preset", "formatVersion": 1, "preset": {"name": "source", "label": "Source"}})

    def test_which_server_settings_travel(self):
        """Exactly these. Adding one here means that it leaves the server."""
        travel = {"carGroup", "safetyRatingRequirement", "racecraftRatingRequirement", "trackMedalsRequirement",
                  "isRaceLocked", "isPrepPhaseLocked", "shortFormationLap", "formationLapType",
                  "doDriverSwapBroadcast", "allowAutoDQ", "randomizeTrackWhenEmpty"}
        values = {k: "x" if kind == "text" else 1 for k, kind in ROWS["settings"].items()}
        self.assertLess(travel, set(values))
        self.write_preset("all", {"settings": values})
        self.assertEqual(set(self.export("all").json()["configs"]["settings"]), travel)
        self.assertEqual(self.upload(text(doc({"settings": values}))).status_code, 200)
        self.assertEqual(self.client.post("/api/presets", json={"name": "saved", "configs": {"settings": values}}).status_code, 200)
        for name in ("all", "imported", "saved"):
            self.assertEqual(set(self.saved(name)["configs"]["settings"]), travel, name)

    def test_the_preparation_phase_lock_travels(self):
        body = {"name": "locked", "configs": {"settings": {"isPrepPhaseLocked": 1}}}
        self.assertEqual(self.client.post("/api/presets", json=body).status_code, 200)
        r = self.export("locked")
        self.assertEqual(r.json()["configs"], body["configs"])
        self.assertEqual(self.upload(r.content).status_code, 200)
        self.assertEqual(self.apply("imported").status_code, 200)
        self.assertEqual(main.store.read("settings")["isPrepPhaseLocked"], 1)

    def test_the_old_lock_name_is_dropped_from_presets(self):
        """Older versions wrote a name that the game never read. It locks nothing now."""
        old = {"settings": {"carGroup": "GT3", "isPrePhaseLocked": 1}}
        kept = {"settings": {"carGroup": "GT3"}}
        self.write_preset("stored", old)
        self.assertEqual(self.saved("stored")["configs"], kept)
        self.assertEqual(self.export("stored").json()["configs"], kept)
        for value in (1, "yes"):
            with self.subTest(value):
                configs = {"settings": {**old["settings"], "isPrePhaseLocked": value}}
                r = self.upload(text(doc(configs)), overwrite="true")
                self.assertEqual(r.status_code, 200, r.text)
                self.assertEqual(self.saved("imported")["configs"], kept)
        for name in ("stored", "imported"):
            with self.subTest(name):
                self.assertEqual(self.apply(name).status_code, 200)
                settings = main.store.read("settings")
                self.assertNotIn("isPrePhaseLocked", settings)
                self.assertFalse(settings.get("isPrepPhaseLocked"))

    def test_export_skips_section_with_error_marker(self):
        self.write_preset("p", {**EVENT, "bop": {"_error": "Invalid JSON"}})
        self.assertEqual(list(self.export("p").json()["configs"]), ["event"])
        self.assertEqual(self.apply("p").json()["applied"], ["event"])
        self.assertNotIn("bop.json", self.live())  # the marker never becomes a live file

    def test_export_headers(self):
        main.presets.save({"name": "Cup A/B", "configs": EVENT})
        r = self.export("cup-a-b")
        self.assertEqual(r.headers["content-disposition"], 'attachment; filename="cup-a-b.accpreset.json"')
        self.assertEqual(r.headers["cache-control"], "no-store")

    def test_export_missing_or_unusable_preset(self):
        self.assertEqual(self.export("nope").status_code, 404)
        for content in ("not json", "[]"):
            with self.subTest(content):
                (DATA / "presets" / "bad.json").write_bytes(("\ufeff" + content).encode("utf-16-le"))
                self.assertEqual(self.export("bad").status_code, 422)
        (DATA / "presets" / "bad.json").write_bytes(b"\xef\xbb\xbf[]")  # UTF-8, as an editor saves it
        self.assertEqual(self.export("bad").status_code, 422)
        (DATA / "presets" / "bad.json").write_bytes(b"\xef\xbb\xbf" + text({"name": "bad", "configs": EVENT}))
        self.assertEqual(self.export("bad").json()["configs"], EVENT)

    def test_preset_with_network_settings_only(self):
        """From an old version. It has nothing to export and changes nothing."""
        self.write_preset("network", {"configuration": {"udpPort": 54321}})
        r = self.export("network")
        self.assertEqual((r.status_code, r.json()["detail"]), (422, "Cannot export this preset: this preset has no race settings to export"))
        before = self.live()
        r = self.apply("network")
        self.assertEqual((r.status_code, r.json()["applied"]), (200, []))
        self.assertEqual(self.live(), before)

    def test_export_logs_one_line(self):
        main.presets.save({"name": "log probe", "configs": EVENT})
        before = len(self.log_lines())
        self.assertEqual(self.export("log%0Aprobe").status_code, 200)
        self.assertEqual(len(self.log_lines()), before + 1)

    # ---------- import ----------
    def test_round_trip_keeps_server_identity(self):
        before = self.live()
        self.assertEqual(self.upload(self.export("source").content).status_code, 200)
        self.assertEqual(self.live(), before)  # an import alone changes nothing on the server
        r = self.apply("imported")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(sorted(r.json()["applied"]), sorted(set(SOURCE) - {"configuration"}))
        settings = main.store.read("settings")
        self.assertEqual(main.store.read("event")["track"], "spa")
        self.assertEqual(settings["carGroup"], "GT3")
        for key in ("serverName", "password", "adminPassword", "spectatorPassword", "centralEntryListPath", "maxCarSlots"):
            self.assertEqual(settings[key], LIVE["settings"][key])
        self.assertEqual(main.store.read("configuration")["udpPort"], 9500)
        self.assertEqual([(e["raceNumber"], e["isServerAdmin"]) for e in main.store.read("entrylist")["entries"]], [(23, 0)])

    def test_apply_leaves_sections_the_preset_does_not_hold(self):
        before = self.live()
        self.assertEqual(self.upload(text(doc(EVENT))).status_code, 200)
        self.assertEqual(self.apply("imported").status_code, 200)
        after = self.live()
        self.assertNotEqual(after.pop("event.json"), before.pop("event.json"))
        self.assertEqual(after, before)

    def test_import_strips_private_values(self):
        r = self.upload(text(doc(SOURCE)))
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("configuration", r.json()["sections"])
        saved = self.saved("imported")
        self.assertNotIn("SECRET-", json.dumps(saved))
        self.assertNotIn("configuration", saved["configs"])
        self.assertEqual(saved["configs"]["settings"], {"carGroup": "GT3", "allowAutoDQ": 1})
        self.assertEqual(saved["configs"]["entrylist"]["entries"][0]["isServerAdmin"], 0)

    def test_existing_name_needs_overwrite(self):
        for name in ("source", "SOURCE"):
            with self.subTest(name):
                r = self.upload(text(doc(EVENT)), name=name)
                self.assertEqual(r.status_code, 409)
                self.assertIsInstance(r.json()["detail"], str)
        self.assertEqual(self.saved("source")["configs"]["event"]["track"], "spa")
        self.write_preset("source", json.dumps({"name": "source", "configs": SOURCE, "created_at": "2026-01-02T03:04:05"}))
        r = self.upload(text(doc(EVENT)), name="source", overwrite="true")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["replaced"])
        saved = self.saved("source")
        self.assertEqual(saved["configs"]["event"]["track"], "suzuka")
        self.assertEqual(saved["created_at"], "2026-01-02T03:04:05")
        self.assertGreater(saved["updated_at"], saved["created_at"])

    def test_rejects_files_that_are_not_presets(self):
        zipped = io.BytesIO()
        with zipfile.ZipFile(zipped, "w") as z:
            z.writestr("preset.json", text(doc(EVENT)))
        cases = {
            "empty": b"",
            "not JSON": b"hello",
            "zip": zipped.getvalue(),
            "array": b"[]",
            "other JSON": b'{"track": "spa"}',
            "version 2": text(doc(EVENT, formatVersion=2)),
            "version true": text(doc(EVENT, formatVersion=True)),
            "network settings only": text(doc({"configuration": {"udpPort": 1}})),
        }
        for label, content in cases.items():
            with self.subTest(label):
                self.assert_rejected(content)
                self.assertIsInstance(self.upload(content).json()["detail"], str)  # no problem list

    def test_rejects_values_that_cannot_be_stored(self):
        for value in ("NaN", "1e999", '"\\ud800"'):
            with self.subTest(value):
                self.assert_rejected(raw_event(value))

    def test_nesting_limit(self):
        self.assertEqual(self.upload(nested(32), name="deep").status_code, 200)
        self.assertIsNotNone(self.saved("deep"))
        # From about 970 levels a file could once be imported and then broke the list of presets.
        for levels in (33, *range(900, 1001, 5), 100_000):
            with self.subTest(levels):
                self.assert_rejected(nested(levels))

    def test_rejects_wrong_shapes(self):
        for configs in ({"event": {"track": "spa", "sessions": "Q"}},
                        {"entrylist": {"entries": [None]}},
                        {"entrylist": {"entries": [{"drivers": None}]}}):
            with self.subTest(configs):
                self.assert_rejected(text(doc(configs)))

    def test_size_and_name_limits(self):
        limit = 1024 * 1024
        room = limit - len(text(doc({"event": {"track": "spa", "x": ""}})))
        largest, too_large = (text(doc({"event": {"track": "spa", "x": "a" * n}})) for n in (room, room + 1))
        self.assertEqual((len(largest), self.upload(largest, name="large").status_code), (limit, 200))
        self.assert_rejected(too_large)
        self.assertEqual(self.upload(too_large).json()["detail"], "the file is too large (limit 1 MB)")
        for name in ("   ", "a" * 65):
            with self.subTest(name):
                self.assert_rejected(text(doc(EVENT)), name=name)
        self.assert_rejected(text(doc(EVENT)), label="a" * 101)
        self.assertEqual(self.upload(text(doc(EVENT)), name="a" * 64).status_code, 200)

    def test_accepts_common_encodings(self):
        # "{" plus a newline is what ConfigStore._decode would misread as UTF-16.
        good = json.dumps(doc(EVENT, note="Zoë"), indent=2, ensure_ascii=False)
        utf8 = good.encode("utf-8")
        cases = {"utf8": utf8, "utf8-other-parity": utf8 + b"\n",
                 "utf8-bom": b"\xef\xbb\xbf" + utf8, "utf16": good.encode("utf-16")}
        self.assertNotEqual(len(cases["utf8"]) % 2, len(cases["utf8-other-parity"]) % 2)
        for name, content in cases.items():
            with self.subTest(name):
                self.assertEqual(self.upload(content, name=name).status_code, 200)
                self.assertEqual(self.saved(name)["configs"], EVENT)

    def test_name_of_the_file_does_not_matter(self):
        for name in ("copy (1).json", "UPPERCASE.JSON", "no-extension"):
            with self.subTest(name):
                r = self.upload(text(doc(EVENT)), route=CHECK, filename=name)
                self.assertEqual(r.status_code, 200, r.text)

    def test_import_logs_one_line(self):
        before = len(self.log_lines())
        self.assertEqual(self.upload(text(doc(EVENT)), name="two\nlines").status_code, 200)
        self.assertEqual(len(self.log_lines()), before + 1)

    def test_rejects_wrong_types(self):
        for configs in ({"settings": {"carGroup": 7}},
                        {"settings": {"allowAutoDQ": "yes"}},
                        {"event": {"track": None}},
                        {"event": {"track": {"a": 1}}},
                        {"event": {"sessions": [{"sessionType": ["Q"]}]}},
                        {"event": {"sessions": [{"sessionType": "Q", "hourOfDay": "10"}]}},
                        {"eventRules": {"tyreSetCount": "4"}},
                        {"assistRules": {"disableAutosteer": {}}},
                        {"entrylist": {"entries": [{"raceNumber": "x"}]}},
                        {"entrylist": {"entries": [{"drivers": [{"playerID": 7}]}]}},
                        {"bop": {"entries": [{"track": 5}]}}):
            with self.subTest(configs):
                self.assert_rejected(text(doc(configs)))
                problems = self.upload(text(doc(configs))).json()["detail"]["problems"]
                self.assertTrue(any("must be" in p["message"] for p in problems), problems)

    def test_rejects_integers_too_large_for_a_float(self):
        for value in (10 ** 400, -10 ** 400):
            with self.subTest(negative=value < 0):
                content = text(doc({"event": {"track": "spa", "ambientTemp": value}}))
                self.assert_rejected(content)
                detail = self.upload(content).json()["detail"]
                self.assertEqual([p["setting"] for p in detail["problems"]], ["ambientTemp"])
                self.assertEqual([p.name for p in (DATA / "presets").iterdir()], ["source.json"])

    def test_list_marks_a_preset_with_an_integer_too_large_for_a_float(self):
        self.write_preset("huge", {"event": {"track": "spa", "ambientTemp": 10 ** 400}})
        self.assertEqual(self.listed("huge").get("problems"), 1)
        self.assertNotIn("problems", self.listed("source"))

    def test_accepts_every_default_and_unknown_keys(self):
        configs = {s: default_for(s) for s in ("settings", "event", "eventRules", "assistRules", "entrylist")}
        configs["event"]["someNewKey"] = {"a": [1]}
        r = self.upload(text(doc(configs)))  # eventRules defaults include true and false
        self.assertEqual(r.status_code, 200, r.text)

    def test_new_installation(self):
        """Without any files the app shows its defaults. They save, and work as a preset."""
        shutil.rmtree(DATA / "cfg")
        defaults = {s: self.client.get(f"/api/config/{s}").json() for s in CONFIG_FILES}
        self.assertEqual((defaults["event"]["track"], defaults["settings"]["formationLapType"],
                          defaults["eventRules"]["tyreSetCount"]), ("monza", 3, 50))
        for section, values in defaults.items():
            with self.subTest(section):
                self.assertEqual(self.client.get(f"/api/config/{section}/problems").json()["count"], 0)
                self.assertEqual(self.client.put(f"/api/config/{section}", json={"data": values}).status_code, 200)
        self.assertEqual(self.client.post("/api/presets", json={"name": "defaults", "configs": defaults}).status_code, 200)
        r = self.export("defaults")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.upload(r.content).status_code, 200)
        for name in ("defaults", "imported"):
            self.assertEqual(self.apply(name).status_code, 200, name)

    def test_values_outside_the_app_lists_survive(self):
        """Unlisted tracks, cars and so on pass through save, export, import and apply unchanged,
        and so do values that only the wider limits allow."""
        configs = {
            "settings": {"carGroup": "LMP", "formationLapType": 5, "trackMedalsRequirement": -1},
            "event": {"track": "some_new_track", "cloudLevel": 0.37, "ambientTemp": -30,
                      "preRaceWaitingTimeSeconds": 5, "sessions": [{"sessionType": "P"}]},
            "eventRules": {"qualifyStandingType": 7, "maxDriversCount": -1, "driverStintTimeSec": -1},
            "entrylist": {"entries": [{"forcedCarModel": 99, "isServerAdmin": 0,
                                       "drivers": [{"playerID": "S1", "driverCategory": 0}]}]},
            "bop": {"entries": [{"track": "monza_2020", "carModel": -1, "ballastKg": -40}]},
        }
        body = {"name": "unlisted", "configs": configs}
        self.assertEqual(self.client.post("/api/presets", json=body).status_code, 200)
        r = self.upload(self.export("unlisted").content)
        self.assertEqual(r.status_code, 200, r.text)
        for name in ("unlisted", "imported"):
            with self.subTest(name):
                self.assertEqual(self.saved(name)["configs"], configs)
                self.assertEqual(self.apply(name).status_code, 200)
                for section, values in configs.items():
                    live = main.store.read(section)
                    self.assertEqual({k: live[k] for k in values}, values)

    def test_entry_list_details_survive_the_round_trip(self):
        """Save, export, import and apply keep every entry setting but the admin tick (#16)."""
        entries = [
            {"drivers": [{"playerID": "S1", "firstName": "Zoë", "nationality": 14, "futureKey": [1, None]},
                         {"playerID": "", "firstName": "No", "lastName": "Id", "nationality": 86}],
             "overrideDriverInfo": 1, "overrideCarModelForCustomCar": 0, "customCar": "a.json",
             "isServerAdmin": 1, "futureKey": {"a": 1}},
            {"drivers": [{"playerID": "S2", "nationality": -1}], "overrideDriverInfo": 0,
             "overrideCarModelForCustomCar": 1, "isServerAdmin": 0},
            {"drivers": [{"playerID": "S3"}], "isServerAdmin": 0},  # all three settings missing
        ]
        body = {"name": "details", "configs": {
            "entrylist": {"entries": entries, "forceEntryList": 0},
            "bop": {"entries": [{"track": "spa", "carModel": 1, "futureKey": 1}]},
            "event": {"track": "spa", "sessions": [{"sessionType": "P", "futureKey": 1}]}}}
        self.assertEqual(self.client.post("/api/presets", json=body).status_code, 200)
        r = self.upload(self.export("details").content)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.apply("imported").status_code, 200)
        self.assertEqual(main.store.read("entrylist")["entries"], [{**e, "isServerAdmin": 0} for e in entries])
        for section, key in (("bop", "entries"), ("event", "sessions")):
            self.assertEqual(main.store.read(section)[key], body["configs"][section][key])

    # ---------- presets hold race settings only ----------
    def test_save_leaves_server_values_out(self):
        body = {"name": "mine", "label": "Mine", "configs": SOURCE}
        self.assertEqual(self.client.post("/api/presets", json=body).status_code, 200)
        stored = (DATA / "presets" / "mine.json").read_bytes().decode("utf-16-le")
        for private in ("SECRET-", "unknownKey", "configuration", "maxCarSlots"):
            self.assertNotIn(private, stored)
        configs = self.saved("mine")["configs"]
        self.assertEqual(set(configs), set(SOURCE) - {"configuration"})
        self.assertEqual(configs["settings"], {"carGroup": "GT3", "allowAutoDQ": 1})
        self.assertEqual(configs["entrylist"], SOURCE["entrylist"])  # admin tick kept
        body.update(configs={"configuration": {"udpPort": 1}}, overwrite=True)
        self.assertEqual(self.client.post("/api/presets", json=body).status_code, 422)

    def test_old_presets_do_not_change_server_values(self):
        path = DATA / "presets" / "source.json"
        before = path.read_bytes()
        for private in ("SECRET-", "udpPort", "maxCarSlots"):
            self.assertNotIn(private, self.client.get("/api/presets").text)
        self.assertEqual(self.apply("source").status_code, 200)
        settings = main.store.read("settings")
        for key in ("serverName", "password", "adminPassword", "spectatorPassword", "centralEntryListPath", "maxCarSlots"):
            self.assertEqual(settings[key], LIVE["settings"][key])
        self.assertEqual(main.store.read("configuration"), LIVE["configuration"])
        self.assertEqual(settings["carGroup"], "GT3")
        self.assertEqual(main.store.read("entrylist")["entries"][0]["isServerAdmin"], 1)
        self.assertEqual(path.read_bytes(), before)

    def test_on_off_settings_of_race_rules_travel_as_true_and_false(self):
        """However they come in: the game server reads 1 as off."""
        numbers = {"isRefuellingAllowedInRace": 1, "isRefuellingTimeFixed": 0,
                   "isMandatoryPitstopRefuellingRequired": 1, "isMandatoryPitstopTyreChangeRequired": 0,
                   "isMandatoryPitstopSwapDriverRequired": 1}
        configs = {"eventRules": {**numbers, "tyreSetCount": 1}, "assistRules": {"disableAutosteer": 1}}

        def check(found, where):
            with self.subTest(where):
                for key, value in numbers.items():
                    self.assertIs(found["eventRules"][key], bool(value), key)
                self.assertIs(type(found["eventRules"]["tyreSetCount"]), int)
                self.assertIs(type(found["assistRules"]["disableAutosteer"]), int)

        def stored(name):
            return json.loads((DATA / "presets" / f"{name}.json").read_bytes().decode("utf-16"))["configs"]

        def applied(name):
            main.store.write("eventRules", default_for("eventRules"))
            self.assertEqual(self.apply(name).status_code, 200)
            return {s: main.store.read(s) for s in configs}

        self.assertEqual(self.client.post("/api/presets", json={"name": "saved", "configs": configs}).status_code, 200)
        check(stored("saved"), "stored by a save")
        self.assertEqual(self.upload(configs, name="in").status_code, 200)
        check(stored("in"), "stored by an import")
        old = self.write_preset("old", configs)  # stored before, with 1 and 0
        before = old.read_bytes()
        check(self.saved("old")["configs"], "listed")
        r = self.export("old")
        self.assertEqual(r.status_code, 200, r.text)
        check(r.json()["configs"], "exported")
        check(applied("old"), "applied")
        self.assertEqual(old.read_bytes(), before)
        self.assertIs(type(configs["eventRules"]["isRefuellingAllowedInRace"]), int)

    def test_an_old_preset_with_both_wrong_settings(self):
        """The old name of the preparation phase lock, and 1 where the game server needs true."""
        configs = {"settings": {"carGroup": "GT4", "isPrePhaseLocked": 1},
                   "eventRules": {"isRefuellingAllowedInRace": 1, "isRefuellingTimeFixed": 0}}
        self.write_preset("old", configs)
        self.assertEqual(self.upload(configs, name="in").status_code, 200)
        for name in ("old", "in"):
            with self.subTest(name):
                main.store.write("settings", {**default_for("settings"), "isPrepPhaseLocked": 0})
                main.store.write("eventRules", default_for("eventRules"))
                self.assertEqual(self.apply(name).status_code, 200)
                settings, rules = (json.loads((DATA / "cfg" / f"{s}.json").read_bytes().decode("utf-16"))
                                   for s in ("settings", "eventRules"))
                self.assertNotIn("isPrePhaseLocked", settings)
                self.assertEqual((settings["carGroup"], settings["isPrepPhaseLocked"]), ("GT4", 0))
                self.assertIs(rules["isRefuellingAllowedInRace"], True)
                self.assertIs(rules["isRefuellingTimeFixed"], False)

    def test_save_limits(self):
        for name, label, status in (("a" * 64, "b" * 100, 200), ("a" * 65, "", 422), ("ok", "b" * 101, 422)):
            with self.subTest(len(name)):
                r = self.client.post("/api/presets", json={"name": name, "label": label, "configs": EVENT})
                self.assertEqual(r.status_code, status)
        before = len(self.log_lines())
        self.client.post("/api/presets", json={"name": "two\nlines", "configs": EVENT})
        self.assertEqual(len(self.log_lines()), before + 1)

    def test_a_preset_without_a_label_shows_its_name(self):
        for route, send in (
                ("save", lambda label: self.save_as("日本", label=label, overwrite=True)),
                ("update", lambda label: self.client.put("/api/presets/x", json={"name": "日本", "label": label, "configs": EVENT})),
                ("import", lambda label: self.upload(EVENT, name="日本", label=label, overwrite="true"))):
            for label in ("", "  "):
                with self.subTest(route, label=label):
                    self.write_preset("preset", {})  # the file all three replace
                    self.assertEqual(send(label).status_code, 200)
                    self.assertEqual(self.saved("日本")["label"], "日本")

    # ---------- saving asks before replacing (#19) ----------
    def save_as(self, name, configs=EVENT, **extra):
        return self.client.post("/api/presets", json={"name": name, "configs": configs, **extra})

    def test_save_does_not_replace_without_overwrite(self):
        other = {"event": {"track": "spa", "sessions": EVENT["event"]["sessions"]}}
        for first, second, stem in (("日本", "中国", "preset"), ("Spa (Wet)", "Spa Wet", "spa-wet"),
                                    ("same", "same", "same")):
            with self.subTest(second):
                self.assertEqual(self.save_as(first).status_code, 200)
                path = DATA / "presets" / f"{stem}.json"
                before, lines = path.read_bytes(), self.log_lines()
                for extra in ({}, {"overwrite": False}):
                    r = self.save_as(second, other, **extra)
                    self.assertEqual(r.status_code, 409, r.text)
                    self.assertIn(f"“{stem}” already exists", r.json()["detail"])
                self.assertEqual(path.read_bytes(), before)
                self.assertEqual(self.log_lines(), lines)

    def test_save_with_overwrite_replaces_and_says_so(self):
        first = self.save_as("日本")
        self.assertEqual(first.status_code, 200, first.text)
        self.assertIs(first.json()["replaced"], False)
        other = {"event": {"track": "spa", "sessions": EVENT["event"]["sessions"]}}
        r = self.save_as("中国", other, overwrite=True)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIs(r.json()["replaced"], True)
        self.assertEqual(self.listed("preset")["name"], "中国")
        self.assertEqual(self.listed("preset")["configs"], other)
        new = self.save_as("brand-new", overwrite=True)  # nothing was there to replace
        self.assertIs(new.json()["replaced"], False)

    def test_update_route(self):
        """PUT replaces without asking. The page does not use it, but scripts may."""
        url = "/api/presets/source"
        r = self.client.put(url, json={"name": "source", "label": "New", "configs": EVENT})
        self.assertEqual((r.status_code, r.json()["replaced"]), (200, True))
        self.assertEqual((self.saved("source")["label"], self.saved("source")["configs"]), ("New", EVENT))
        self.assertTrue(self.log_lines()[-1].endswith("tester | updated preset — source"))
        path = DATA / "presets" / "source.json"
        before, lines = path.read_bytes(), self.log_lines()
        for configs in ({"event": {"rain": 5}}, {"configuration": {"udpPort": 1}}, {"nope": {}}, {}):
            with self.subTest(configs):
                self.assertEqual(self.client.put(url, json={"name": "source", "configs": configs}).status_code, 422)
        self.assertEqual((path.read_bytes(), self.log_lines()), (before, lines))

    def test_presets_that_do_not_exist(self):
        self.assertEqual(self.client.delete("/api/presets/source").status_code, 200)
        lines = self.log_lines()
        self.assertTrue(lines[-1].endswith("tester | deleted preset — source"))
        self.assertEqual(self.client.delete("/api/presets/source").status_code, 404)
        self.assertEqual(self.apply("source").status_code, 404)
        self.assertEqual(self.log_lines(), lines)

    def test_the_log_names_the_deleted_file_and_not_the_address(self):
        self.assertEqual(self.save_as("a b").status_code, 200)  # takes a-b.json
        lines = self.log_lines()
        self.assertEqual(self.client.delete("/api/presets/a%0Ab").status_code, 200)
        new = self.log_lines()[len(lines):]
        self.assertEqual(len(new), 1, new)
        self.assertTrue(new[0].endswith("tester | deleted preset — a-b"), new)

    def test_new_name_saves_and_empty_name_is_still_refused(self):
        self.assertEqual(self.save_as("日本").status_code, 200)  # takes preset.json
        self.assertEqual(self.save_as("another").status_code, 200)
        for name in ("", "   ", "a" * 65):
            with self.subTest(name):
                self.assertEqual(self.save_as(name).status_code, 422)

    # ---------- buttons act on the listed file (QA finding N1) ----------
    def listed(self, stem):
        r = self.client.get("/api/presets")
        self.assertEqual(r.status_code, 200)
        return next((p for p in r.json()["presets"] if p.get("file") == stem), None)

    def test_nameless_preset_is_not_confused_with_slug_preset(self):
        nameless = self.write_preset("zz-noname", '{"configs":{"event":{"track":"imola"}}}')
        self.assertEqual(self.upload(text(doc(EVENT)), name="日本").status_code, 200)
        other = DATA / "presets" / "preset.json"  # the slug of both "日本" and ""
        self.assertTrue(other.is_file())
        for key in ("name", "label", "_error"):
            self.assertNotIn(key, self.listed("zz-noname"))
        self.assertEqual(self.listed("preset")["name"], "日本")
        self.assertEqual(self.apply("zz-noname").status_code, 200)
        self.assertEqual(main.store.read("event")["track"], "imola")
        r = self.export("zz-noname")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["configs"]["event"]["track"], "imola")
        self.assertEqual(self.client.delete("/api/presets/zz-noname").status_code, 200)
        self.assertFalse(nameless.exists())
        self.assertTrue(other.is_file())

    def test_file_stem_that_is_not_a_slug(self):
        path = self.write_preset("My Cup", json.dumps({"name": "My Cup", "configs": EVENT}))
        self.assertEqual(self.listed("My Cup")["name"], "My Cup")
        self.assertEqual(self.apply("My%20Cup").status_code, 200)
        self.assertEqual(main.store.read("event")["track"], "suzuka")
        r = self.export("My%20Cup")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers["content-disposition"], 'attachment; filename="my-cup.accpreset.json"')
        self.assertEqual(self.client.delete("/api/presets/My%20Cup").status_code, 200)
        self.assertFalse(path.exists())

    def test_files_that_are_not_presets_are_listed_and_deletable(self):
        before = self.live()
        for stem, content in (("array", "[]"), ("text", "not json"), ("number", "5")):
            with self.subTest(stem):
                path = self.write_preset(stem, content)
                entry = self.listed(stem)
                self.assertEqual((entry["name"], entry["label"]), (stem, stem))
                self.assertIn("_error", entry)
                r = self.apply(stem)
                self.assertEqual(r.status_code, 422)
                self.assertIsInstance(r.json()["detail"], str)
                self.assertEqual(self.export(stem).status_code, 422)
                self.assertEqual(self.client.delete(f"/api/presets/{stem}").status_code, 200)
                self.assertFalse(path.exists())
        self.assertEqual(self.live(), before)  # apply stopped before writing

    def test_file_field_is_never_stored_or_exported(self):
        self.assertEqual(self.listed("source")["file"], "source")
        on_disk = json.loads((DATA / "presets" / "source.json").read_bytes().decode("utf-16-le").lstrip("\ufeff"))
        self.assertNotIn("file", on_disk)
        self.assertNotIn('"file"', self.export("source").text)
        body = {"name": "fresh", "file": "source", "configs": EVENT}
        self.assertEqual(self.client.post("/api/presets", json=body).status_code, 200)
        self.assertNotIn('"file"', (DATA / "presets" / "fresh.json").read_bytes().decode("utf-16-le"))

    def test_exact_file_lookup_stays_in_presets_folder(self):
        (DATA / "cfg" / "x.json").write_text("{}")
        for name in ("../cfg/x", "..", "", "a/b"):
            with self.subTest(name):
                self.assertEqual(main.presets._find(name).parent, DATA / "presets")

    # ---------- entry list warning (QA finding N3) ----------
    def test_import_says_whether_entries_are_replaced(self):
        cases = (({"entrylist": {"entries": [{"raceNumber": 5, "drivers": []}]}}, True),
                 ({"entrylist": {"entries": []}}, True),
                 ({"entrylist": {"forceEntryList": 1}}, False),
                 ({**EVENT, "entrylist": {"forceEntryList": 0}}, False),
                 (EVENT, False))
        for i, (configs, expected) in enumerate(cases):
            with self.subTest(configs):
                r = self.upload(text(doc(configs)), name=f"entries{i}")
                self.assertEqual(r.status_code, 200, r.text)
                self.assertIs(r.json()["has_entries"], expected)

    # ---------- Docker messages ----------
    def docker_results(self, handler):
        """The answers for start, stop, restart and status when `handler` stands for Docker.
        Only the connection is replaced, so the client keeps the settings the app gives it."""
        ctl = DockerCtl(socket=str(DATA), container="acc")  # any path that exists
        with mock.patch("httpx.AsyncHTTPTransport", lambda **_: httpx.MockTransport(handler)):
            actions = [asyncio.run(ctl.action(a)) for a in ("start", "stop", "restart")]
            return actions, asyncio.run(ctl.status())

    def test_docker_errors_are_readable(self):
        cases = (
            (lambda r: httpx.Response(404, json={"message": "No such container"}), "container “acc” not found"),
            (lambda r: httpx.Response(500, json={"message": "port in use"}),
             "Docker reported an error (HTTP 500): port in use"),
            (lambda r: httpx.Response(500, text="oops"), "Docker reported an error (HTTP 500)"),
        )
        for handler, expected in cases:
            with self.subTest(expected):
                actions, status = self.docker_results(handler)
                for result in (*actions, status):
                    self.assertEqual((result["ok"], result["error"]), (False, expected))

    def test_docker_has_longer_to_answer_an_action_than_a_status_request(self):
        limits = []

        def timeout(request):  # gives up at once and notes how long it would have waited
            limits.append((request.method, request.extensions["timeout"]["read"]))
            raise httpx.ReadTimeout("", request=request)

        actions, status = self.docker_results(timeout)
        self.assertEqual(limits, [("POST", 45)] * 3 + [("GET", 15)])
        for result in actions:
            self.assertEqual((result["ok"], result["error"]), (False, "no response from Docker within 45 seconds"))
        self.assertEqual((status["ok"], status["error"]), (False, "no response from Docker within 15 seconds"))

    # ---------- login ----------
    def test_import_and_export_need_a_session(self):
        self.client.cookies.clear()
        for r in (self.export("source"), self.upload(text(doc(EVENT))), self.upload(text(doc(EVENT)), route=CHECK)):
            self.assertEqual(r.status_code, 401)
            self.assertEqual(r.json(), {"detail": "Not authenticated"})


# ---------- requests from other origins (#91) ----------
OWN = "nas.example:8383"  # Host when the page is opened without a proxy
OTHER_PORT = {"Origin": "http://nas.example:8399"}  # what a browser sends for a page there, plain http
SAME_SITE = {**OTHER_PORT, "Sec-Fetch-Site": "same-site"}  # the same over https or on localhost
PAGE = {"X-ACC-Manager": "1"}  # what the app's own page adds
NOT_FROM_THIS_PAGE = "The app could not tell that this request came from its own page. Reload the page and try again."


class UnsendablePresetTest(AppTest):
    """A preset file that reads as JSON but cannot be sent as such counts as damaged (#131)."""

    BROKEN = "bad\ud800"  # half of a character pair; json.dumps writes it as an escape
    EVENT = {"ambientTemp": 19}

    def setUp(self):
        super().setUp()
        for section, values in LIVE.items():
            main.store.write(section, values)
        main.store.write("event", {**LIVE["event"], "ambientTemp": 22})  # leaves a backup
        self.write_preset("good", {"event": self.EVENT})

    def listed(self):
        r = self.client.get("/api/presets")
        self.assertEqual(r.status_code, 200, r.text)
        return {p["file"]: p for p in r.json()["presets"]}

    def test_it_is_shown_as_damaged_and_can_only_be_deleted(self):
        bad, event = self.BROKEN, self.EVENT
        driver = {"entries": [{"raceNumber": 2, "drivers": [{"firstName": bad}]}]}
        cases = {
            "name": {"name": bad, "configs": {"event": event}},
            "label": {"name": "x", "label": bad, "configs": {"event": event}},
            "other-field": {"name": "x", "created_at": bad, "configs": {"event": event}},
            "setting": {"name": "x", "configs": {"event": event, "entrylist": driver}},
            "setting-name": {"name": "x", "configs": {"event": {**event, bad: 1}}},
            "nan": {"name": "x", "configs": {"event": {**event, "note": float("nan")}}},
            "infinity": {"name": "x", "extra": float("inf"), "configs": {"event": event}},
        }
        good = self.listed()["good"]
        for stem, preset in cases.items():
            with self.subTest(stem):
                for left in (DATA / "presets").glob("*.json"):  # by a case that failed
                    if left.stem != "good":
                        left.unlink()
                path = self.write_preset(stem, json.dumps(preset))
                before = self.live(), self.backups()
                listed = self.listed()
                self.assertEqual(listed["good"], good)
                self.assertEqual(listed[stem], {"name": stem, "label": stem, "file": stem,
                                                "_error": "unparseable preset file"})
                for r in (self.apply(stem), self.export(stem)):
                    self.assertEqual(r.status_code, 422, r.text)
                    self.assertIn("the preset file is damaged", r.json()["detail"])
                self.assertEqual((self.live(), self.backups()), before)
                r = self.client.delete(f"/api/presets/{stem}")
                self.assertEqual(r.status_code, 200, r.text)
                self.assertFalse(path.exists())
                self.assertEqual(self.listed(), {"good": good})

    def test_a_whole_character_pair_still_works(self):
        name = "Night \U0001F3C1"
        for stem, ensure_ascii in (("escaped", True), ("as-it-is", False)):
            with self.subTest(stem):
                preset = {"name": name, "label": name, "configs": {"event": self.EVENT}}
                self.write_preset(stem, json.dumps(preset, ensure_ascii=ensure_ascii))
                listed = self.listed()[stem]
                self.assertNotIn("_error", listed)
                self.assertEqual((listed["name"], listed["label"]), (name, name))
                r = self.apply(stem)
                self.assertEqual(r.status_code, 200, r.text)
                self.assertEqual(r.json()["preset"], name)
                self.assertEqual(main.store.read("event")["ambientTemp"], 19)
                self.assertTrue(self.log_lines()[-1].endswith(f"applied preset \u2014 {name} (event)"))


class OtherOriginTest(AppTest):
    """A page of another origin makes the browser of someone who is signed in send a request.
    The session cookie comes with it, so only the other headers tell the two apart."""

    def setUp(self):
        super().setUp()
        self.fresh()

    # ---------- helpers ----------
    def fresh(self):
        """Live is Monza, the preset "source" is Spa, and the log has a line."""
        self.empty_folder()
        for section, values in LIVE.items():
            main.store.write(section, values)
        self.write_preset("source", SOURCE)
        self.assertEqual(self.export("source").status_code, 200)
        self.assertEqual(len(self.log_lines()), 1)

    def files(self):
        return {str(p.relative_to(DATA)): p.read_bytes() for folder in ("cfg", "cfg-backups", "presets", "log")
                for p in (DATA / folder).rglob("*") if p.is_file()}

    def send(self, action, headers, host=OWN):
        """Any of the requests that change presets or apply one. Each succeeds when it is allowed."""
        headers = {"Host": host, **headers}
        if action == "apply":  # what a plain HTML form sends
            return self.client.post("/api/presets/source/apply", content=b"",
                                    headers={"Content-Type": "application/x-www-form-urlencoded", **headers})
        if action in ("import", "import/check"):
            return self.client.post(f"/api/presets/{action}", data={"name": "source", "overwrite": "true"},
                                    files={"file": ("x.json", text(doc(EVENT)), "application/json")}, headers=headers)
        if action == "delete":
            return self.client.delete("/api/presets/source", headers=headers)
        body = {"name": "source", "configs": EVENT, "overwrite": True}
        if action == "save":
            return self.client.post("/api/presets", json=body, headers=headers)
        return self.client.put("/api/presets/source", json=body, headers=headers)

    def tracks(self):
        """The live track, and that of the preset "source" or None without the preset."""
        path = DATA / "presets" / "source.json"
        preset = json.loads(path.read_bytes().decode("utf-16")) if path.is_file() else None
        return main.store.read("event")["track"], preset and preset["configs"]["event"]["track"]

    def assert_refused(self, action, headers, host=OWN):
        before = self.files()
        r = self.send(action, headers, host)
        self.assertEqual((r.status_code, r.json()), (403, {"detail": NOT_FROM_THIS_PAGE}))
        self.assertEqual(self.files(), before)

    def assert_works(self, action, headers, host=OWN):
        r = self.send(action, headers, host)
        self.assertEqual(r.status_code, 200, r.text)
        after = {"apply": ("spa", "spa"), "import/check": ("monza", "spa"), "delete": ("monza", None)}
        self.assertEqual(self.tracks(), after.get(action, ("monza", "suzuka")))

    # ---------- tests ----------
    def test_every_change_of_presets_from_another_origin_is_refused(self):
        """Apply and import are the two requests of the issue. Afterwards the same request without
        the foreign headers works, so it was refused for them and for nothing else."""
        for action in ("apply", "import", "import/check", "save", "update", "delete"):
            for headers in (SAME_SITE, OTHER_PORT):
                with self.subTest(action, headers=headers):
                    self.fresh()
                    self.assert_refused(action, headers)
                    self.assert_works(action, {})

    def test_who_is_refused(self):
        own = {"Origin": f"http://{OWN}"}
        for why, headers, host in (
            ("another site", {**OTHER_PORT, "Sec-Fetch-Site": "cross-site"}, OWN),
            ("the browser's word is enough", {"Sec-Fetch-Site": "cross-site"}, OWN),
            ("the browser's word is enough, same site", {"Sec-Fetch-Site": "same-site"}, OWN),
            ("a word that is not known", {"Sec-Fetch-Site": "something-new"}, OWN),
            ("the browser's word comes before the header", {**SAME_SITE, **PAGE}, OWN),
            ("the browser's word comes before the header, another site", {"Sec-Fetch-Site": "cross-site", **PAGE}, OWN),
            ("the browser's word comes before Origin", {**own, "Sec-Fetch-Site": "same-site"}, OWN),
            ("a header without a value", {**OTHER_PORT, "X-ACC-Manager": ""}, OWN),
            ("a page that hides its origin", {"Origin": "null"}, OWN),
            ("an empty origin", {"Origin": ""}, OWN),
            ("another host", {"Origin": "http://other.example:8383"}, OWN),
            ("only starts with the own address", {"Origin": f"http://{OWN}.example"}, OWN),
            ("only starts with the own address, no port", {"Origin": "http://nas.example.other.example"}, "nas.example"),
            ("only ends with the own address", {"Origin": f"http://not-{OWN}"}, OWN),
            ("another scheme", {"Origin": f"ftp://{OWN}"}, OWN),
            ("not an address", {"Origin": "http://[nas.example:8383"}, OWN),
            ("a page from before the update, port dropped", {"Origin": "http://nas.example:8080"}, "nas.example"),
            ("a page from before the update, Host changed", {"Origin": "http://acc.example"}, OWN),
        ):
            for action in ("apply", "import"):
                with self.subTest(why, action=action):
                    self.fresh()
                    self.assert_refused(action, headers, host)

    def test_who_is_allowed(self):
        """The app's own page as it arrives directly and through proxies, and scripts."""
        same = {"Sec-Fetch-Site": "same-origin"}
        for why, headers, host in (
            ("a script", {}, OWN),
            ("opened by the user", {"Sec-Fetch-Site": "none"}, OWN),
            ("the page, plain http", {"Origin": f"http://{OWN}", **PAGE}, OWN),
            ("the page, localhost", {"Origin": "http://127.0.0.1:8383", **same, **PAGE}, "127.0.0.1:8383"),
            ("https proxy", {"Origin": "https://acc.example", **same, **PAGE}, "acc.example"),
            ("https proxy that changes Host", {"Origin": "https://acc.example", **same, **PAGE}, OWN),
            ("https proxy, a browser without Sec-Fetch-Site", {"Origin": "https://acc.example", **PAGE}, OWN),
            ("http proxy that drops the port", {"Origin": "http://nas.example:8080", **PAGE}, "nas.example"),
            ("http proxy that changes Host", {"Origin": "http://acc.example", **PAGE}, OWN),
            # A page that was open during the update does not send the header yet.
            ("old page, plain http", {"Origin": f"http://{OWN}"}, OWN),
            ("old page, plain http on port 80", {"Origin": "http://nas.example"}, "nas.example"),
            ("old page, upper and lower case", {"Origin": "http://NAS.example:8383"}, "nas.EXAMPLE:8383"),
            ("old page, https proxy", {"Origin": "https://acc.example"}, "acc.example"),
            ("old page, https proxy that changes Host", {"Origin": "https://acc.example", **same}, OWN),
        ):
            for action in ("apply", "import"):
                with self.subTest(why, action=action):
                    self.fresh()
                    self.assert_works(action, headers, host)

    def test_another_spelling_of_the_address_is_refused_too(self):
        for path in ("/api/%70resets/source/apply", "/api/presets/sourc%65/apply", "/api/presets/source%3F/apply",
                     "/api/presets/source%23/apply", "/api/presets/source/apply/", "/api/presets/source/apply?x=/static/"):
            with self.subTest(path):
                before = self.files()
                r = self.client.post(path, headers={"Host": OWN, **SAME_SITE})
                self.assertEqual((r.status_code, r.json()), (403, {"detail": NOT_FROM_THIS_PAGE}))
                self.assertEqual(self.files(), before)

    def test_reading_presets_is_not_refused(self):
        for path in ("/api/presets", "/api/presets/source/export"):
            for headers in (SAME_SITE, OTHER_PORT):
                with self.subTest(path, headers=headers):
                    r = self.client.get(path, headers={"Host": OWN, **headers})
                    self.assertEqual(r.status_code, 200, r.text)

    def test_without_a_session_the_answer_is_still_401(self):
        self.client.cookies.clear()
        before = self.files()
        for headers in (SAME_SITE, OTHER_PORT, PAGE, {}):
            for action in ("apply", "import"):
                with self.subTest(action, headers=headers):
                    r = self.send(action, headers)
                    self.assertEqual((r.status_code, r.json()), (401, {"detail": "Not authenticated"}))
        self.assertEqual(self.files(), before)

    def test_no_other_origin_is_given_leave_to_send_the_header(self):
        """X-ACC-Manager says something only because a browser asks first and never gets a yes."""
        ask = {"Host": OWN, **OTHER_PORT, "Access-Control-Request-Method": "POST",
               "Access-Control-Request-Headers": "x-acc-manager"}
        for client in (self.client, TestClient(main.app)):  # a browser asks without the cookie
            for path in ("/api/presets/source/apply", "/api/presets/import"):
                with self.subTest(path, signed_in=client is self.client):
                    r = client.options(path, headers=ask)
                    self.assertGreaterEqual(r.status_code, 400)
                    self.assertEqual([h for h in r.headers if h.startswith("access-control-")], [])


if __name__ == "__main__":
    unittest.main()
