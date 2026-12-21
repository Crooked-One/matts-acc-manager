"""Seed data for docs/preset-import-export-test-plan.md.

Loaded by `python3 docs/qa_server.py reset preset_transfer`. `qa` is the
qa_server module; the base data (live config, preset "source") already exists.
"""
import io
import json
import zipfile


def seed(qa):
    source = qa.configs("SECRET", "spa", "GT3", 1, 23, 9700)
    qa.preset("network-only", "network-only", "Network Only", {"configuration": source["configuration"]})
    qa.preset("bop-error", "bop-error", "BoP Error", {"event": source["event"], "bop": {"_error": "Invalid JSON: QA"}})
    qa.preset("cup-a-b", "Cup A/B", "Cup A/B", {"event": source["event"]})
    (qa.DATA / "presets" / "unreadable.json").write_bytes("\ufeffnot json".encode("utf-16-le"))

    # Files to import.
    def text(value: object) -> bytes:
        return json.dumps(value, indent=2, ensure_ascii=False).encode("utf-8")

    def doc(cfg: object, name: str = "league-night", label: str = "League Night", **extra: object) -> dict:
        return {"format": "acc-manager-preset", "formatVersion": 1, "exportedAt": "2026-12-21T16:00:00+00:00",
                "appVersion": "0.2.7", "preset": {"name": name, "label": label}, "configs": cfg, **extra}

    portable = {k: v for k, v in qa.configs("FRIEND", "suzuka", "GT2", 0, 31, 9900).items() if k != "configuration"}
    keep = ("carGroup", "safetyRatingRequirement", "racecraftRatingRequirement", "trackMedalsRequirement",
            "isRaceLocked", "isPrePhaseLocked", "shortFormationLap", "formationLapType",
            "doDriverSwapBroadcast", "allowAutoDQ", "randomizeTrackWhenEmpty")
    portable["settings"] = {k: portable["settings"][k] for k in keep}
    event = {"event": portable["event"]}
    good = text(doc(portable))

    def raw(extra: str) -> bytes:  # values json.dumps cannot produce
        return ('{"format":"acc-manager-preset","formatVersion":1,"configs":{"event":{"track":"spa","x":'
                + extra + "}}}").encode()

    zipped = io.BytesIO()
    with zipfile.ZipFile(zipped, "w") as z:
        z.writestr("preset.json", good)

    xss = '<img src=x onerror="window.__xss=1">'
    files = {
        # accepted
        "valid.accpreset.json": good,
        "valid-copy (1).json": good,
        "valid-UPPERCASE.JSON": good,
        "valid-event-only.accpreset.json": text(doc(event, "event-only", "Event Only")),
        "valid-no-preset-names.accpreset.json": text({k: v for k, v in doc(event).items() if k != "preset"}),
        "valid-clash-with-source.accpreset.json": text(doc(event, "SOURCE", "Clash")),
        "valid-slash-name.accpreset.json": text(doc(event, "Night 1/2", "Night 1/2")),
        "valid-even-length.accpreset.json": good if len(good) % 2 == 0 else good + b"\n",
        "valid-odd-length.accpreset.json": good if len(good) % 2 else good + b"\n",
        "valid-utf8-bom.accpreset.json": b"\xef\xbb\xbf" + good,
        "valid-utf16.accpreset.json": good.decode("utf-8").encode("utf-16"),
        "hostile-secrets.accpreset.json": text(doc(qa.configs("EVIL", "zolder", "GTC", 1, 99, 6666), "hostile", "Hostile")),
        "hostile-html.accpreset.json": text(doc(
            {"event": {**portable["event"], "track": xss, xss: xss},
             "entrylist": {"entries": [{"drivers": [{"firstName": xss, "lastName": xss, "playerID": qa.steam(1)}],
                                        "customCar": xss}]}}, xss, xss)),
        # rejected
        "bad-empty.json": b"",
        "bad-not-json.json": b"hello",
        "bad-zip-renamed.json": zipped.getvalue(),
        "bad-array.json": b"[]",
        "bad-other-json.json": b'{"track": "spa"}',
        "bad-version-2.json": text(doc(event, formatVersion=2)),
        "bad-version-true.json": text(doc(event, formatVersion=True)),
        "bad-network-only.json": text(doc({"configuration": {"udpPort": 6666}})),
        "bad-nan.json": raw("NaN"),
        "bad-1e999.json": raw("1e999"),
        "bad-surrogate.json": raw('"\\ud800"'),
        "bad-nesting-100000.json": raw("[" * 100000 + "]" * 100000),
        "bad-sessions-text.json": text(doc({"event": {"track": "spa", "sessions": "Q"}})),
        "bad-entries-null.json": text(doc({"entrylist": {"entries": [None]}})),
        "bad-drivers-null.json": text(doc({"entrylist": {"entries": [{"drivers": None}]}})),
        "bad-too-large.json": text(doc({"event": {"track": "spa", "x": "a" * (1024 * 1024)}})),
        "not-a-preset.txt": b"hello",
    }
    for name, content in files.items():
        (qa.FIXTURES / name).write_bytes(content)
