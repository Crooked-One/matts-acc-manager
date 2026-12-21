"""Automated tests for preset export and import.

Run:  .venv/bin/python test_preset_transfer.py

Uses a temporary data folder and no Docker socket, so it never touches ./data
or a running server. Cases follow section 8 of
docs/preset-import-export-design.md.
"""
from __future__ import annotations

import asyncio
import io
import json
import os
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path

# app.main reads these when it is imported, so set them first.
_TMP = tempfile.TemporaryDirectory(prefix="acc-preset-test-")
DATA = Path(_TMP.name)
os.environ["ACC_DATA_DIR"] = str(DATA)
os.environ["DOCKER_SOCKET"] = str(DATA / "no-docker.sock")
os.environ.pop("ACC_CONFIG_DIR", None)

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.auth import COOKIE_NAME  # noqa: E402
from app.config_store import default_for  # noqa: E402
from app.docker_ctl import DockerCtl  # noqa: E402

LIVE = {
    "configuration": {"udpPort": 9500, "tcpPort": 9501, "maxConnections": 40},
    "settings": {
        "serverName": "LIVE-name", "password": "LIVE-join", "adminPassword": "LIVE-admin",
        "spectatorPassword": "LIVE-spec", "maxCarSlots": 17, "carGroup": "GT4",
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

EVENT = {"event": {"track": "suzuka", "sessions": [{"sessionType": "Q"}, {"sessionType": "R"}]}}


def doc(configs, **extra):
    return {"format": "acc-manager-preset", "formatVersion": 1, "configs": configs, **extra}


def text(value) -> bytes:
    return json.dumps(value, ensure_ascii=False).encode("utf-8")


def raw_event(value: str) -> bytes:
    """A file holding JSON text that json.dumps would refuse to produce."""
    return ('{"format":"acc-manager-preset","formatVersion":1,"configs":{"event":'
            '{"track":"spa","x":' + value + "}}}").encode("utf-8")


def nested(levels: int) -> bytes:
    """A file whose configs are nested this deep, counting configs and event."""
    return raw_event("[" * (levels - 2) + "]" * (levels - 2))


class PresetTransferTest(unittest.TestCase):
    def setUp(self):
        for name in ("cfg", "cfg-backups", "presets", "log"):
            shutil.rmtree(DATA / name, ignore_errors=True)
        for section, values in LIVE.items():
            main.store.write(section, values)
        self.old_preset("source", SOURCE)
        self.client = TestClient(main.app)
        self.client.cookies.set(COOKIE_NAME, main.auth.create_session("tester"))

    # ---------- helpers ----------
    def old_preset(self, slug, configs):
        """Write a preset the way versions before race-only presets did, unfiltered."""
        path = DATA / "presets" / f"{slug}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        preset = {"name": slug, "label": slug.title(), "configs": configs}
        path.write_bytes(("\ufeff" + json.dumps(preset, ensure_ascii=False)).encode("utf-16-le"))
        return path

    def export(self, slug="source"):
        return self.client.get(f"/api/presets/{slug}/export")

    def upload(self, content: bytes, name="imported", **data):
        return self.client.post("/api/presets/import", data={"name": name, **data},
                                files={"file": ("x.accpreset.json", content, "application/json")})

    def saved(self, name):
        """The preset as the list route returns it; also proves that the list still loads."""
        r = self.client.get("/api/presets")
        self.assertEqual(r.status_code, 200)
        return next((p for p in r.json()["presets"] if p.get("name") == name), None)

    def live_files(self):
        return {p.name: p.read_bytes() for p in (DATA / "cfg").glob("*.json")}

    def log_lines(self):
        log = DATA / "log" / "manager.log"
        return log.read_text(encoding="utf-8").splitlines() if log.is_file() else []

    def assert_rejected(self, content: bytes, **kwargs):
        r = self.upload(content, **kwargs)
        self.assertEqual(r.status_code, 422, r.text)
        self.assertIsInstance(r.json()["detail"], str)
        self.assertIsNone(self.saved("imported"))

    # ---------- export ----------
    def test_export_leaves_private_values_out(self):
        r = self.export()
        self.assertEqual(r.status_code, 200)
        for private in ("SECRET-", "unknownKey", "configuration", "udpPort", "54321", "maxCarSlots"):
            self.assertNotIn(private, r.text)
        configs = r.json()["configs"]
        self.assertEqual(configs["settings"], {"carGroup": "GT3", "allowAutoDQ": 1})
        for section in ("event", "eventRules", "assistRules", "bop"):
            self.assertEqual(configs[section], SOURCE[section])

    def test_export_clears_admin_flag(self):
        entry = self.export().json()["configs"]["entrylist"]["entries"][0]
        self.assertEqual(entry["isServerAdmin"], 0)
        self.assertEqual(entry["drivers"], SOURCE["entrylist"]["entries"][0]["drivers"])

    def test_export_skips_section_with_error_marker(self):
        self.old_preset("p", {**EVENT, "bop": {"_error": "Invalid JSON"}})
        self.assertEqual(list(self.export("p").json()["configs"]), ["event"])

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

    def test_export_logs_one_line(self):
        main.presets.save({"name": "log probe", "configs": EVENT})
        before = len(self.log_lines())
        self.assertEqual(self.export("log%0Aprobe").status_code, 200)
        self.assertEqual(len(self.log_lines()), before + 1)

    # ---------- import ----------
    def test_import_does_not_touch_live_config(self):
        before = self.live_files()
        self.assertEqual(self.upload(self.export().content).status_code, 200)
        self.assertEqual(self.live_files(), before)

    def test_round_trip_keeps_server_identity(self):
        self.assertEqual(self.upload(self.export().content).status_code, 200)
        self.assertEqual(self.client.post("/api/presets/imported/apply").status_code, 200)
        settings = main.store.read("settings")
        self.assertEqual(main.store.read("event")["track"], "spa")
        self.assertEqual(settings["carGroup"], "GT3")
        for key in ("serverName", "password", "adminPassword", "spectatorPassword", "maxCarSlots"):
            self.assertEqual(settings[key], LIVE["settings"][key])
        self.assertEqual(main.store.read("configuration")["udpPort"], 9500)

    def test_import_strips_private_values(self):
        r = self.upload(text(doc(SOURCE)))
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("configuration", r.json()["sections"])
        saved = self.saved("imported")
        self.assertNotIn("SECRET-", json.dumps(saved))
        self.assertNotIn("configuration", saved["configs"])
        self.assertEqual(saved["configs"]["entrylist"]["entries"][0]["isServerAdmin"], 0)

    def test_existing_name_needs_overwrite(self):
        for name in ("source", "SOURCE"):
            with self.subTest(name):
                r = self.upload(text(doc(EVENT)), name=name)
                self.assertEqual(r.status_code, 409)
                self.assertIsInstance(r.json()["detail"], str)
        self.assertEqual(self.saved("source")["configs"]["event"]["track"], "spa")
        r = self.upload(text(doc(EVENT)), name="source", overwrite="true")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["replaced"])
        self.assertEqual(self.saved("source")["configs"]["event"]["track"], "suzuka")

    def test_rejects_files_that_are_not_presets(self):
        zipped = io.BytesIO()
        with zipfile.ZipFile(zipped, "w") as z:
            z.writestr("preset.json", text(doc(EVENT)))
        cases = {
            "empty": b"",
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

    def test_rejects_values_that_cannot_be_stored(self):
        for value in ("NaN", "1e999", '"\\ud800"'):
            with self.subTest(value):
                self.assert_rejected(raw_event(value))

    def test_nesting_limit(self):
        self.assertEqual(self.upload(nested(32), name="deep").status_code, 200)
        self.assertIsNotNone(self.saved("deep"))
        for levels in (33, 975, 100_000):
            with self.subTest(levels):
                self.assert_rejected(nested(levels))

    def test_rejects_wrong_shapes(self):
        for configs in ({"event": {"track": "spa", "sessions": "Q"}},
                        {"entrylist": {"entries": [None]}},
                        {"entrylist": {"entries": [{"drivers": None}]}}):
            with self.subTest(configs):
                self.assert_rejected(text(doc(configs)))

    def test_size_and_name_limits(self):
        self.assert_rejected(text(doc({"event": {"track": "spa", "x": "a" * (1024 * 1024)}})))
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

    def test_import_logs_one_line(self):
        before = len(self.log_lines())
        self.assertEqual(self.upload(text(doc(EVENT)), name="two\nlines").status_code, 200)
        self.assertEqual(len(self.log_lines()), before + 1)

    def test_rejects_wrong_types(self):
        for configs in ({"settings": {"carGroup": 7}},
                        {"settings": {"allowAutoDQ": "yes"}},
                        {"event": {"track": None}},
                        {"event": {"sessions": [{"sessionType": ["Q"]}]}},
                        {"event": {"sessions": [{"sessionType": "Q", "hourOfDay": "10"}]}},
                        {"eventRules": {"tyreSetCount": "4"}},
                        {"assistRules": {"disableAutosteer": {}}},
                        {"entrylist": {"entries": [{"raceNumber": "x"}]}},
                        {"entrylist": {"entries": [{"drivers": [{"playerID": 7}]}]}},
                        {"bop": {"entries": [{"track": 5}]}}):
            with self.subTest(configs):
                self.assert_rejected(text(doc(configs)))

    def test_accepts_every_default_and_unknown_keys(self):
        configs = {s: default_for(s) for s in ("settings", "event", "eventRules", "assistRules", "entrylist")}
        configs["event"]["someNewKey"] = {"a": [1]}
        r = self.upload(text(doc(configs)))  # eventRules defaults include true and false
        self.assertEqual(r.status_code, 200, r.text)

    # ---------- presets hold race settings only ----------
    def test_save_leaves_server_values_out(self):
        body = {"name": "mine", "label": "Mine", "configs": SOURCE}
        self.assertEqual(self.client.post("/api/presets", json=body).status_code, 200)
        stored = (DATA / "presets" / "mine.json").read_bytes().decode("utf-16-le")
        for private in ("SECRET-", "unknownKey", "configuration", "maxCarSlots"):
            self.assertNotIn(private, stored)
        configs = self.saved("mine")["configs"]
        self.assertEqual(configs["entrylist"], SOURCE["entrylist"])  # admin tick kept
        body["configs"] = {"configuration": {"udpPort": 1}}
        self.assertEqual(self.client.post("/api/presets", json=body).status_code, 422)

    def test_old_presets_do_not_change_server_values(self):
        path = DATA / "presets" / "source.json"
        before = path.read_bytes()
        self.assertNotIn("SECRET-", self.client.get("/api/presets").text)
        self.assertEqual(self.client.post("/api/presets/source/apply").status_code, 200)
        settings = main.store.read("settings")
        for key in ("serverName", "password", "adminPassword", "spectatorPassword", "maxCarSlots"):
            self.assertEqual(settings[key], LIVE["settings"][key])
        self.assertEqual(main.store.read("configuration"), LIVE["configuration"])
        self.assertEqual(settings["carGroup"], "GT3")
        self.assertEqual(main.store.read("entrylist")["entries"][0]["isServerAdmin"], 1)
        self.assertEqual(path.read_bytes(), before)

    def test_save_limits(self):
        for name, label, status in (("a" * 64, "b" * 100, 200), ("a" * 65, "", 422), ("ok", "b" * 101, 422)):
            with self.subTest(len(name)):
                r = self.client.post("/api/presets", json={"name": name, "label": label, "configs": EVENT})
                self.assertEqual(r.status_code, status)
        before = len(self.log_lines())
        self.client.post("/api/presets", json={"name": "two\nlines", "configs": EVENT})
        self.assertEqual(len(self.log_lines()), before + 1)

    # ---------- Docker messages ----------
    def test_docker_errors_are_readable(self):
        def timeout(request):
            raise httpx.ReadTimeout("", request=request)

        cases = (
            (lambda r: httpx.Response(404, json={"message": "No such container"}), "container “acc” not found"),
            (lambda r: httpx.Response(500, json={"message": "port in use"}),
             "Docker reported an error (HTTP 500): port in use"),
            (lambda r: httpx.Response(500, text="oops"), "Docker reported an error (HTTP 500)"),
            (timeout, "no response from Docker within 15 seconds"),
        )
        ctl = DockerCtl(socket=str(DATA), container="acc")  # any path that exists
        for handler, expected in cases:
            with self.subTest(expected):
                ctl._client = lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://x")
                for result in (asyncio.run(ctl.action("restart")), asyncio.run(ctl.status())):
                    self.assertEqual((result["ok"], result["error"]), (False, expected))

    # ---------- login ----------
    def test_both_routes_need_a_session(self):
        self.client.cookies.clear()
        for r in (self.export(), self.upload(text(doc(EVENT)))):
            self.assertEqual(r.status_code, 401)
            self.assertEqual(r.json(), {"detail": "Not authenticated"})


if __name__ == "__main__":
    unittest.main()
