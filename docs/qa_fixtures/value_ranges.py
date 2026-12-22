"""Seed data and helpers for docs/value-ranges-test-plan.md.

Loaded by `python3 docs/qa_server.py reset value_ranges`. `qa` is the qa_server
module; the base data (live config, preset "source") already exists and is within
the limits. The plan's checks also import this file for the helpers below seed().
"""
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent.parent
QA = ROOT / ".qa"
CFG, PRESETS, BACKUPS = QA / "data/cfg", QA / "data/presets", QA / "data/cfg-backups"

PRACTICE = {"hourOfDay": 9, "dayOfWeekend": 1, "timeMultiplier": 1, "sessionType": "P", "sessionDurationMinutes": 10}
SESSION = {"hourOfDay": 14, "dayOfWeekend": 2, "timeMultiplier": 1, "sessionType": "Q", "sessionDurationMinutes": 15}


def seed(qa):
    # Stored before there were limits: written to the disk past the save check.
    qa.preset("old-range", "old-range", "Old Range", {
        "event": {"track": "spa", "rain": 5, "sessions": [PRACTICE, {**SESSION, "hourOfDay": 40}]},
        "bop": {"entries": [{"track": "spa", "carModel": 3, "ballastKg": 101, "restrictor": 0}]}})
    qa.preset("old-rating", "old-rating", "Old Rating", {"settings": {"carGroup": "GT3", "safetyRatingRequirement": 100}})
    qa.preset("old-decimal", "old-decimal", "Old Decimal", {"event": {"sessions": [{**SESSION, "hourOfDay": 10.5}]}})
    # Within the limits, among them values that only the wider limits allow.
    qa.preset("wide", "wide", "Wide", {
        "settings": {"formationLapType": 5, "trackMedalsRequirement": -1},
        "event": {"preRaceWaitingTimeSeconds": 5, "ambientTemp": -30, "cloudLevel": 0.37},
        "eventRules": {"maxDriversCount": -1, "driverStintTimeSec": -1},
        "bop": {"entries": [{"track": "spa", "carModel": 3, "ballastKg": -40, "restrictor": 0}]}})
    qa.preset("track-only", "track-only", "Track Only", {"event": {"track": "suzuka"}})
    qa.preset("dry", "dry", "Dry", {"event": {"rain": 0}})
    qa.preset("race-options", "race-options", "Race Options", {"settings": {"carGroup": "GT3"}})
    qa.preset("bop-only", "bop-only", "BoP Only", {"bop": {"entries": []}})
    # What the running game server reports, for the dashboard: an unknown car, a known one, no car.
    qa.put_json(QA / "data/cfg/current/entrylist.txt", {"entries": [
        {"raceNumber": n, "forcedCarModel": car, "drivers": [{"playerID": qa.steam(n), "firstName": f"Driver{n}", "lastName": "Test"}]}
        for n, car in ((1, 99), (2, 36), (3, -1))]})


# ---------- helpers for the checks ----------
def t(name, expected, actual):
    """PASS or FAIL, like t() of qa_page.js: 1 and 1.0 differ."""
    a, b = (json.dumps(v, ensure_ascii=False) for v in (expected, actual))
    print(f"PASS {name}" if a == b else f"FAIL {name}: expected {a[:250]}, got {b[:250]}")


def _env(name):
    return re.search(rf"^{name}='(.*)'$", (QA / "env.sh").read_text(), re.M).group(1)


def call(method, path, body=None, upload=None):
    """Signed-in request. Returns the status and the answer (JSON if it is JSON, else text).
    `upload` is {field: text}; its "file" becomes a file named x.json."""
    cookie = "; ".join(f"{f[5]}={f[6]}" for f in (l.replace("#HttpOnly_", "", 1).split("\t")
                       for l in (QA / "cookies.txt").read_text().splitlines()) if len(f) == 7)
    data, headers = None, {"Cookie": cookie}
    if upload is not None:
        parts = "".join(f'--qa\r\nContent-Disposition: form-data; name="{k}"'
                        + ('; filename="x.json"\r\nContent-Type: application/json' if k == "file" else "")
                        + f"\r\n\r\n{v}\r\n" for k, v in upload.items())
        data, headers["Content-Type"] = (parts + "--qa--\r\n").encode(), "multipart/form-data; boundary=qa"
    elif body is not None:
        data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
    request = urllib.request.Request(_env("U") + path, data, headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=30) as r:
            status, text = r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        status, text = e.code, e.read().decode()
    try:
        return status, json.loads(text)
    except ValueError:
        return status, text


def put(section, data):
    return call("PUT", f"/api/config/{section}", {"data": data})


def save_preset(name, configs, **more):
    return call("POST", "/api/presets", {"name": name, "configs": configs, **more})


def import_preset(name, configs, **more):
    doc = {"format": "acc-manager-preset", "formatVersion": 1, "preset": {"name": name}, "configs": configs}
    return call("POST", "/api/presets/import", upload={"name": name, **more, "file": json.dumps(doc)})


def apply_preset(name):
    return call("POST", f"/api/presets/{name}/apply")


def export_preset(name):
    return call("GET", f"/api/presets/{name}/export")


def problems(answer):
    """["setting: message", ...] of a refusal with the problem list of issue #3, else the answer itself."""
    status, body = answer
    detail = body.get("detail") if isinstance(body, dict) else None
    if status != 422 or not isinstance(detail, dict) or not isinstance(detail.get("problems"), list):
        return f"{status}, no problem list: {str(body)[:120]}"
    return [f"{p['setting']}: {p['message']}" for p in detail["problems"]]


def on_disk():
    """Everything a save, import or apply could write: name -> bytes."""
    return {str(p.relative_to(QA)): p.read_bytes()
            for d in (CFG, PRESETS, BACKUPS) if d.is_dir() for p in sorted(d.rglob("*")) if p.is_file()}


def changed(before):
    now = on_disk()
    return sorted(k for k in {*before, *now} if before.get(k) != now.get(k))


def read(section):
    return json.loads((CFG / f"{section}.json").read_bytes().decode("utf-16"))


def write(path, value):
    path.write_bytes(("\ufeff" + json.dumps(value, indent=2, ensure_ascii=False)).encode("utf-16-le"))


def write_cfg(section, value):
    """Change a live file by hand, past the save check."""
    write(CFG / f"{section}.json", value)


def write_preset(slug, configs):
    write(PRESETS / f"{slug}.json", {"name": slug, "label": slug, "configs": configs})


def in_section(row, key, value):
    """The section to save, its data with this one value, and the setting as a problem names it."""
    if row == "session":
        return "event", {"track": "spa", "sessions": [PRACTICE, {**SESSION, key: value}]}, f"Session 2 › {key}"
    if row in ("entry", "bopEntry"):
        section = "entrylist" if row == "entry" else "bop"
        return section, {"entries": [{}, {key: value}]}, f"Entry 2 › {key}"
    whole = {"configuration": {"udpPort": 9201, "tcpPort": 9201, "maxConnections": 30},
             "settings": {"serverName": "QA"}, "event": {"track": "spa", "sessions": [PRACTICE, SESSION]}}
    return row, {**whole.get(row, {}), key: value}, key


def limits():
    """The table in section 3.2 of the design: (row kind, setting, accepted, refused, message)."""
    text = (ROOT / "docs/value-ranges-design.md").read_text()
    table = text[text.index("### 3.2"):text.index("### 3.3")]
    kinds = {"event, session": "session", "entrylist, entry": "entry", "bop, entry": "bopEntry"}
    out = []
    for where, key, accepted, whole in re.findall(r"^\| ([\w, ]+) \| `(\w+)` \| ([^|]+) \| (yes)? ?\|", table, re.M):
        m = re.fullmatch(r"(?:(-?\d+), or )?(-?\d+) (?:to (-?\d+)|or more)", accepted)
        also, low, high = (None if g is None else int(g) for g in m.groups())
        good, bad = [low, float(low), low + 1], [low - 1]
        (bad if whole else good).append(low + 0.5)
        if not whole:
            bad.append(low - 0.01)
        if high is None:
            good.append(100000)
        else:
            good += [high, float(high)]
            bad += [high + 1, high + (0.5 if whole else 0.01)]
        if also is not None:
            good += [also, float(also)]
            bad += [also - 1, also + 0.5]
        good = [v for i, v in enumerate(good) if (high is None or v <= high) and repr(v) not in map(repr, good[:i])]
        noun = "a whole number" if whole else "a number"
        text_ = f"of {low} or more" if high is None else f"from {low} to {high}"
        message = f"must be {'' if also is None else f'{also} or '}{noun} {text_}"
        out.append((kinds.get(where, where), key, good, sorted(set(bad)), message))
    return out
