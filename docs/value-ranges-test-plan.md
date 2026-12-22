# Value ranges in config files: QA test plan

For an AI agent checking an implementation of [value-ranges-design.md](value-ranges-design.md) ([issue #5](https://github.com/Crooked-One/matts-acc-manager/issues/5)). "§" refers to its sections.

The feature in two sentences: a number outside its limits is refused with the problem list of issue #3 when a config tab is saved and when a preset is saved, applied, imported or exported, and nothing is written. The label `(not in list)` becomes `(Custom Value)`.

## 1. Start and stop the test copy

```bash
python3 docs/qa_server.py start value_ranges    # http://127.0.0.1:8390, sign in with admin / admin
python3 docs/qa_server.py stop
```

`restart` loads backend changes. `reset value_ranges` restores the test data. Set `QA_PORT` if 8390 is in use. `clean` stops it and deletes `.qa/`.

- Use `127.0.0.1`, not `localhost`, which shares its login cookie with the dev server. The prototype on port 8391 shares the cookie of 8390, so sign in again after switching.
- Report problems; do not fix them. Do not edit app code or `./data`. Do not run `test_auth_flow.py`: it changes the password of the dev server.
- One agent per checkout at a time. Run `clean` when finished.
- Groups G and H need Node 22 or newer and no packages. They run the real `app.js` with [qa_page.js](qa_page.js). Without Node, mark them NOT RUN.

**Test data** ([value_ranges.py](qa_fixtures/value_ranges.py), which also holds the Python helpers of the checks): the base live config, which is within the limits, and these presets besides `source`:

| Preset | Contents |
| --- | --- |
| `old-range` | Stored before there were limits: rain 5, hour 40 in session 2, BoP ballast 101 |
| `old-rating`, `old-decimal` | The same with a safety rating of 100, and with hour 10.5 |
| `wide` | Valid: values that only the wider limits allow, such as ballast -40 and 5 s of pre-race waiting |
| `track-only`, `dry`, `race-options`, `bop-only` | Valid: only the track; only rain 0; only the car group; only an empty BoP list |

The dashboard data has three drivers: car 99, car 36 and no car.

## 2. Check first

- **Refused on all five paths, nothing written (B).** The reason for the issue. Apply is the riskiest path, because it writes several files.
- **Valid values are never refused (C, D).** The issue asks for this as much as for the limits. -1 and 0 are often valid "off" values, and the app's own defaults must pass.
- **A live file that is already out of range (F).** It must open, be correctable, and block only what §1 names.
- **Checks that look for an absent text.** `(not in list)` must be gone (A5), but this proves the change only together with H, which looks for `(Custom Value)`.

Known and not part of this feature. Do not report them as failures:

- `overrideCarModelForCustomCar: -1` is refused since #3, and a number with more than 300 digits gives HTTP 500 ([issue #27](https://github.com/Crooked-One/matts-acc-manager/issues/27) and [issue #28](https://github.com/Crooked-One/matts-acc-manager/issues/28)).
- An empty hour or time multiplier in the form is saved as 0 (§5.3).

## 3. Command-line tests

```bash
python3 docs/qa_run.py checks docs/value-ranges-test-plan.md
```

Then the other plans, one after the other, because they share `.qa/`:

```bash
python3 docs/qa_run.py checks docs/config-validation-test-plan.md
```

```bash
python3 docs/qa_run.py checks docs/preset-import-export-test-plan.md
```

```bash
python3 docs/qa_run.py checks docs/track-car-lists-test-plan.md
```

All must report 0 failed. The second one also prints a list of changed files, which is not a failure.

### A. Scope and automated tests

```sh
. .qa/env.sh
PY=.venv/bin/python
[ -x "$PY" ] || PY="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/.venv/bin/python"
export PYTHONDONTWRITEBYTECODE=1
"$PY" test_config_rules.py > .qa/unit-rules.log 2>&1; t "A1 test_config_rules.py passes" 0 $?
"$PY" test_preset_transfer.py > .qa/unit-transfer.log 2>&1; t "A1 test_preset_transfer.py passes" 0 $?
for n in test_limits_when_a_tab_is_saved test_limits_on_every_preset_path test_limit_messages test_live_file_out_of_range_opens_and_can_be_corrected; do
  t "A2 $n was added" 1 "$(grep -c "def $n(" test_config_rules.py)"
done
t "A3 README says that ranges are checked" 1 "$(grep -c 'value types and ranges' README.md)"
t "A4 no change to requirements.txt" "" "$(git show 1d6ea99:requirements.txt | diff - requirements.txt)"
t "A5 no '(not in list)' left in the app" "" "$(grep -rniI 'not in list' app README.md)"
```

Read the diff of the implementation: only `app/config_rules.py`, `app/static/app.js`, `README.md` and the two test files change. No version bump.

### B. Refused on all five paths, nothing written

```sh
python3 docs/qa_server.py reset value_ranges && . .qa/env.sh
python3 - <<'PY'
import sys; sys.path.insert(0, "docs/qa_fixtures")
from value_ranges import *

# Several bad values at once, in three sections. In a preset all of them are named.
event = {"track": "spa", "rain": 5, "sessions": [PRACTICE, {**SESSION, "hourOfDay": 40}]}
bad = {"event": event, "eventRules": {"tyreSetCount": 0}, "bop": {"entries": [{"track": "spa", "carModel": 3, "ballastKg": 101}]}}
RAIN, HOUR = "rain: must be a number from 0 to 1", "Session 2 › hourOfDay: must be a whole number from 0 to 23"
ALL = sorted([RAIN, HOUR, "tyreSetCount: must be a number of 1 or more", "Entry 1 › ballastKg: must be a number from -40 to 100"])
write_preset("stored", bad)
before = on_disk()

def refused(name, answer, want, begins):
    got = problems(answer)
    t(f"{name}: 422 with every problem", sorted(want), sorted(got) if isinstance(got, list) else got)
    detail = answer[1].get("detail") if isinstance(answer[1], dict) else None
    detail = detail if isinstance(detail, dict) else {}
    t(f"{name}: count and message", [len(want), True], [detail.get("count"), str(detail.get("message")).startswith(begins)])
    t(f"{name}: nothing written, no backup", [], changed(before))

refused("B1 save config", put("event", event), [RAIN, HOUR], "Nothing was saved")
refused("B2 save preset", save_preset("new", bad), ALL, "")
refused("B2 save preset over an existing one", save_preset("source", bad), ALL, "")
refused("B2 update preset", call("PUT", "/api/presets/source", {"name": "source", "configs": bad}), ALL, "")
refused("B3 apply preset", apply_preset("stored"), ALL, "No changes were made")
refused("B4 import preset", import_preset("new", bad), ALL, "The preset was not imported")
refused("B4 import over an existing one", import_preset("source", bad, overwrite="true"), ALL, "The preset was not imported")
refused("B5 export preset", export_preset("stored"), ALL, "This preset cannot be exported")
t("B6 the section is named", ["event", "event"], [p.get("section") for p in (put("event", event)[1].get("detail") or {}).get("problems", [])])
t("B7 lists and pages still load", [200] * 4, [call("GET", p)[0] for p in ("/api/presets", "/api/config", "/api/live", "/api/config/event/problems")])

# The same values corrected pass on all five paths, so it was the range that was refused.
good = {"event": {**event, "rain": 1, "sessions": [PRACTICE, SESSION]}, "eventRules": {"tyreSetCount": 1},
        "bop": {"entries": [{"track": "spa", "carModel": 3, "ballastKg": 100}]}}
write_preset("stored", good)
t("B8 corrected values pass on all five paths", [200] * 5, [put("event", good["event"])[0], save_preset("new", good)[0],
  apply_preset("stored")[0], import_preset("new2", good)[0], export_preset("stored")[0]])
t("B8 and are live", good["bop"], read("bop"))
PY
```

### C. Every limit, on it and just outside it

The values and messages come from the table in §3.2, not from the code. For each setting: the lowest and highest value, also written as `10.0`, one value inside, a decimal, and the nearest values outside. A failure lists the values that went wrong.

```sh
python3 docs/qa_server.py reset value_ranges && . .qa/env.sh
python3 - <<'PY'
import sys; sys.path.insert(0, "docs/qa_fixtures")
from value_ranges import *

LIMITS = limits()
by_name = {(row, key): (good, bad, message) for row, key, good, bad, message in LIMITS}
t("C0 the design's table was read", 30, len(LIMITS))
t("C0 hour", [[0, 0.0, 1, 23, 23.0], [-1, 0.5, 23.5, 24]], list(by_name["session", "hourOfDay"][:2]))
t("C0 race number refuses 0", True, 0 in by_name["entry", "raceNumber"][1] and -1 in by_name["entry", "raceNumber"][0])

NOT_IN_PRESETS = ("maxConnections", "maxCarSlots")  # presets never hold these
for row, key, good, bad, message in LIMITS:
    wrong, wrong_preset = [], []
    for value in good + bad:
        section, data, name = in_section(row, key, value)
        want = f"{name}: {message}"
        write_cfg(section, in_section(row, key, good[0])[1])
        before = on_disk()
        answer = put(section, data)
        if value in good:
            if answer[0] != 200 or json.dumps(read(section)) != json.dumps(data):
                wrong.append(f"{value!r} not saved as it is: {problems(answer)}")
        elif problems(answer) != [want] or changed(before):
            wrong.append(f"{value!r}: {problems(answer)}, written: {changed(before)}")
        if key in NOT_IN_PRESETS:
            continue
        for p in ("new", "in", "stored"):
            (PRESETS / f"{p}.json").unlink(missing_ok=True)
        write_preset("stored", {section: data})
        before = on_disk()
        listed = next(p for p in call("GET", "/api/presets")[1]["presets"] if p["file"] == "stored").get("problems")
        if listed != (None if value in good else 1):
            wrong_preset.append(f"{value!r} in the list: {listed}")
        for path, answer in (("export", export_preset("stored")), ("save", save_preset("new", {section: data})),
                             ("import", import_preset("in", {section: data})), ("apply", apply_preset("stored"))):
            if value in good and answer[0] != 200:
                wrong_preset.append(f"{path} {value!r}: {problems(answer)}")
            elif value in bad and problems(answer) != [want]:
                wrong_preset.append(f"{path} {value!r}: {problems(answer)}")
        if value in bad and changed(before):
            wrong_preset.append(f"{value!r} written: {changed(before)}")
    t(f"C1 {row} {key}: saving the tab", [], wrong)
    if key not in NOT_IN_PRESETS:
        t(f"C2 {row} {key}: the preset paths", [], wrong_preset)
PY
```

### D. Values that must keep working, and wrong types

```sh
python3 docs/qa_server.py reset value_ranges && . .qa/env.sh
python3 - <<'PY'
import sys; sys.path.insert(0, "docs/qa_fixtures")
from value_ranges import *

# 1. No limit on these (§3.2), and still a number.
FREE = [("event", "ambientTemp", (-50, 5, 21.5, 70)), ("settings", "latencyStrategy", (-1, 1.5, 99)), ("eventRules", "qualifyStandingType", (-1, 0, 7)),
        ("entry", "forcedCarModel", (-2, 99, 1000)), ("bopEntry", "carModel", (-1, 99)),
        *((s, "configVersion", (-1, 0, 99)) for s in ("configuration", "settings", "event", "eventRules", "assistRules", "entrylist", "bop"))]
for row, key, values in FREE:
    wrong = []
    for value in values:
        section, data, _ = in_section(row, key, value)
        if put(section, data)[0] != 200 or read(section) != data:
            wrong.append(f"{value} refused")
    section, data, name = in_section(row, key, "7")
    got = problems(put(section, data))
    t(f"D1 {row} {key}: any number, but no text", [[], [f"{name}: must be a number"]], [wrong, got])
for key, values in (("driverCategory", (-1, 7)), ("nationality", (-1, 9999))):
    t(f"D1 driver {key}: any number", [200] * 2, [put("entrylist", {"entries": [{"drivers": [{"playerID": "S1", key: v}]}]})[0] for v in values])
t("D1 a setting the app does not know may hold anything", 200, put("event", {"track": "spa", "sessions": [SESSION], "futureRain": 500, "x": {"rain": 5}})[0])
t("D2 ports keep their rule", ["udpPort: must be a whole number from 1 to 65535"], problems(put("configuration", {"udpPort": 0, "tcpPort": 65535, "maxConnections": 1})))

# 2. Wrong types of a limited setting. True counts as 1 in Python and must not pass.
for row, key, _, _, message in limits():
    if key in ("rain", "hourOfDay", "raceNumber", "ballastKg", "maxConnections"):
        got = []
        for value in ("1", True, False, None, [1], {}):
            section, data, name = in_section(row, key, value)
            got.append(problems(put(section, data)) == [f"{name}: {message}"])
        t(f"D3 {row} {key}: text, true, false, null, list and object refused", [True] * 6, got)

# 3. The app's defaults: a new installation without any files.
SECTIONS = ("configuration", "settings", "event", "eventRules", "assistRules", "entrylist", "bop")
for s in SECTIONS:
    (CFG / f"{s}.json").unlink(missing_ok=True)
defaults = {s: call("GET", f"/api/config/{s}")[1] for s in SECTIONS}
t("D4 defaults have no problems", [0] * 7, [call("GET", f"/api/config/{s}/problems")[1]["count"] for s in SECTIONS])
t("D4 defaults were given", ["monza", 3, 50], [defaults["event"]["track"], defaults["settings"]["formationLapType"], defaults["eventRules"]["tyreSetCount"]])
t("D4 defaults save", [200] * 7, [put(s, defaults[s])[0] for s in SECTIONS])
t("D4 defaults as a preset: save, export, apply", [200] * 3, [save_preset("defaults", defaults)[0], export_preset("defaults")[0], apply_preset("defaults")[0]])
t("D4 defaults imported", 200, import_preset("defaults2", {s: v for s, v in defaults.items() if s != "configuration"})[0])

# 4. Values that only the wider limits allow survive every path.
def content(slug): return json.loads((PRESETS / f"{slug}.json").read_bytes().decode("utf-16"))["configs"]
t("D5 'wide': export", 200, export_preset("wide")[0])
exported = export_preset("wide")[1]
t("D5 'wide': import of the export", 200, call("POST", "/api/presets/import", upload={"name": "wide2", "file": json.dumps(exported)})[0])
t("D5 'wide': same content", content("wide"), content("wide2"))
t("D5 'wide': apply", 200, apply_preset("wide2")[0])
live = {**read("event"), **read("eventRules"), **read("settings")}
t("D5 'wide': live values", [5, -30, 0.37, -1, -1, 5, -1, -40], [live[k] for k in ("preRaceWaitingTimeSeconds", "ambientTemp", "cloudLevel",
  "maxDriversCount", "driverStintTimeSec", "formationLapType", "trackMedalsRequirement")] + [read("bop")["entries"][0]["ballastKg"]])
PY
```

### E. Presets stored before there were limits

```sh
python3 docs/qa_server.py reset value_ranges && . .qa/env.sh
python3 - <<'PY'
import sys; sys.path.insert(0, "docs/qa_fixtures")
from value_ranges import *

def marks(): return {p["file"]: p["problems"] for p in call("GET", "/api/presets")[1]["presets"] if "problems" in p}
WANT = {"old-range": ["rain: must be a number from 0 to 1", "Session 2 › hourOfDay: must be a whole number from 0 to 23", "Entry 1 › ballastKg: must be a number from -40 to 100"],
        "old-rating": ["safetyRatingRequirement: must be a whole number from -1 to 99"],
        "old-decimal": ["Session 1 › hourOfDay: must be a whole number from 0 to 23"]}
before = on_disk()
t("E1 only the old presets are marked, with their number of problems", {"old-decimal": 1, "old-range": 3, "old-rating": 1}, marks())
for slug, want in WANT.items():
    t(f"E2 {slug}: apply and export name the problems", [want, want], [problems(apply_preset(slug)), problems(export_preset(slug))])
t("E2 nothing written, also not to the presets", [], changed(before))
row = next(p for p in call("GET", "/api/presets")[1]["presets"] if p["file"] == "old-range")
t("E3 its content is still listed for Preview", [5, 40], [row["configs"]["event"]["rain"], row["configs"]["event"]["sessions"][1]["hourOfDay"]])
t("E4 saving it again under the same name repairs it", 200, save_preset("old-range", call("GET", "/api/config")[1])[0])
t("E4 the mark is gone and it applies", [False, 200], ["old-range" in marks(), apply_preset("old-range")[0]])
t("E5 an old preset can be deleted", [200, False], [call("DELETE", "/api/presets/old-rating")[0], (PRESETS / "old-rating.json").exists()])
PY
```

### F. A live file that is already out of range

```sh
python3 docs/qa_server.py reset value_ranges && . .qa/env.sh
python3 - <<'PY'
import sys; sys.path.insert(0, "docs/qa_fixtures")
from value_ranges import *

SECTIONS = ("configuration", "settings", "event", "eventRules", "assistRules", "entrylist", "bop")
good = {s: read(s) for s in SECTIONS}
def restore():
    for s in SECTIONS: write_cfg(s, good[s])
def current(): return call("GET", "/api/config")[1]
RAIN = ["rain: must be a number from 0 to 1"]

bad = {**good["event"], "rain": 5}
write_cfg("event", bad)
before = on_disk()
t("F1 it opens as it is", [200, bad], list(call("GET", "/api/config/event")))
answer = call("GET", "/api/config/event/problems")[1]
t("F1 the problems for the warning", [1, "event", "rain", "must be a number from 0 to 1"], [answer["count"], *(answer["problems"] or [{}])[0].values()])
t("F2 blocked: saving that tab", RAIN, problems(put("event", {**bad, "ambientTemp": 20})))
t("F2 blocked: a preset that touches the file", [RAIN, RAIN], [problems(apply_preset("track-only")), problems(apply_preset("wide"))])
t("F2 blocked: a preset from the current settings", RAIN, problems(save_preset("now", current())))
t("F2 nothing written", [], changed(before))
t("F3 not blocked: every other tab", [200] * 6, [put(s, good[s])[0] for s in SECTIONS if s != "event"])
t("F3 not blocked: presets that do not touch it", [200, 200], [apply_preset("bop-only")[0], apply_preset("race-options")[0]])
t("F3 not blocked: export, import, delete, lists, dashboard", [200] * 6, [export_preset("source")[0], import_preset("in", {"event": {"track": "spa"}})[0],
  call("DELETE", "/api/presets/in")[0], call("GET", "/api/presets")[0], call("GET", "/api/config")[0], call("GET", "/api/live")[0]])
t("F3 the bad file is still as it was", bad, read("event"))
t("F4 a preset that replaces the bad value applies", [200, 0], [apply_preset("dry")[0], read("event")["rain"]])
t("F4 and then nothing is blocked", [0, 200, 200], [call("GET", "/api/config/event/problems")[1]["count"], save_preset("now", current())[0], apply_preset("track-only")[0]])
write_cfg("event", bad)
t("F5 correcting it by a save", [200, 0], [put("event", {**bad, "rain": 0.5})[0], call("GET", "/api/config/event/problems")[1]["count"]])

# A preset's sessions replace the whole list, so a bad hour goes with them.
restore(); write_cfg("event", {**good["event"], "sessions": [PRACTICE, {**SESSION, "hourOfDay": 40}]})
t("F6 bad hour: a preset without sessions is blocked, one with sessions repairs it",
  [["Session 2 › hourOfDay: must be a whole number from 0 to 23"], 200, 0],
  [problems(apply_preset("track-only")), apply_preset("source")[0], call("GET", "/api/config/event/problems")[1]["count"]])

# Values that presets never hold do not block saving a preset.
restore(); write_cfg("configuration", {**good["configuration"], "maxConnections": 0})
t("F7 bad maxConnections: warning, tab blocked, presets not", [1, ["maxConnections: must be a number of 1 or more"], 200, 200, 200],
  [call("GET", "/api/config/configuration/problems")[1]["count"], problems(put("configuration", {**good["configuration"], "maxConnections": 0})),
   save_preset("now2", current())[0], apply_preset("source")[0], apply_preset("track-only")[0]])
restore(); write_cfg("settings", {**good["settings"], "maxCarSlots": 0})
SLOTS = ["maxCarSlots: must be a number of 1 or more"]
t("F8 bad maxCarSlots: blocks its tab and presets that touch Server, not saving a preset or the others", [SLOTS, SLOTS, 200, 200],
  [problems(put("settings", {**good["settings"], "maxCarSlots": 0})), problems(apply_preset("race-options")), save_preset("now3", current())[0], apply_preset("track-only")[0]])

# Half a preset must never be written: source has event and settings, and only settings is bad.
before = on_disk()
t("F9 a preset with one bad and several good sections writes nothing", [SLOTS, []], [problems(apply_preset("source")), changed(before)])
PY
```

### G. Forms

```sh
python3 docs/qa_server.py reset value_ranges && . .qa/env.sh
node docs/qa_page.js <<'JS'
const limit = (i, k) => { const v = i[k] ?? i.getAttribute(k); return v === null || v === undefined || v === "" ? null : Number(v); };
const limitsOf = (i) => [limit(i, "min"), limit(i, "max")];
const page = {};
for (const id of ["settings", "event", "eventRules", "assistRules", "entrylist", "bop"]) page[id] = await open(id);
const NETWORK = CONFIG_TABS.find((x) => x.file === "configuration").id;
page.configuration = await open(NETWORK);
const field = (tab, key) => page[tab].querySelector(`[data-key="${key}"]`) || page[tab].querySelector(`[data-role="${key}"]`);
const hint = (key) => Object.values(FIELDS).flat().find((f) => f.key === key).hint;

// §5.1, then the fields that already agreed.
const WANT = {
  settings: { safetyRatingRequirement: [-1, 99], racecraftRatingRequirement: [-1, 99], trackMedalsRequirement: [-1, 3], formationLapType: [0, 5], latencyStrategy: [null, null], maxCarSlots: [1, null] },
  configuration: { maxConnections: [1, null], udpPort: [1, 65535], tcpPort: [1, 65535] },
  event: { ambientTemp: [null, null], preRaceWaitingTimeSeconds: [5, null], rain: [0, 1], sessionOverTimeSeconds: [0, null], postQualySeconds: [0, null], postRaceSeconds: [0, null], hour: [0, 23], dur: [1, null], mul: [0, 24] },
  eventRules: { maxDriversCount: [-1, null], pitWindowLengthSec: [-1, null], driverStintTimeSec: [-1, null], maxTotalDrivingTime: [-1, null], mandatoryPitstopCount: [0, null], tyreSetCount: [1, null] },
  assistRules: { stabilityControlLevelMax: [0, 100] },
  entrylist: { ballast: [-40, 100], restrictor: [0, 20], raceNumber: [1, 998], gridPos: [1, null] },
  bop: { ballast: [-40, 100], restrictor: [0, 20] },
};
for (const [tab, fields] of Object.entries(WANT)) for (const [key, want] of Object.entries(fields)) t(`G1 ${tab} ${key}: min and max`, want, limitsOf(field(tab, key)));
const lap = hint("formationLapType");
t("G2 the formation lap hint names the handbook's types", [true, true, true, false], [/\b3 = default/.test(lap), /\b0 = /.test(lap), /\b1 = /.test(lap), lap.includes("0-3")]);
t("G2 the waiting hint still names 30 s, but not as the minimum", [true, false], [hint("preRaceWaitingTimeSeconds").includes("30s"), hint("preRaceWaitingTimeSeconds").includes("(minimum 30s)")]);
t("G2 the medals hint names the highest value", true, /up to 3/.test(hint("trackMedalsRequirement")));
t("G2 the ballast hint in the Entry List names the limits", "-40 to 100", field("entrylist", "ballast").parentNode.querySelector(".tip-text").textContent);

// A refused save keeps what was typed, and the file. Then correct it and save again.
const refuse = async (id, tab, file, typed, corrected, names) => {
  const was = cfg(file), body = await open(tab);
  const at = (key) => body.querySelectorAll(`[data-key="${key}"]`).concat(body.querySelectorAll(`[data-role="${key}"]`))[0];
  for (const [key, value] of Object.entries(typed)) edit(at(key), value);
  const state = await save(tab), said = dialog();
  t(`${id} refused, and the dialog names it`, ["⚠ not saved", []], [state, names.concat("Your changes are still in the form.").filter((n) => !said.includes(n))]);
  t(`${id} the form keeps what was typed`, typed, Object.fromEntries(Object.keys(typed).map((k) => [k, at(k).value])));
  t(`${id} the file is unchanged`, [], diff(was, cfg(file)));
  for (const [key, value] of Object.entries(corrected)) edit(at(key), value);
  t(`${id} corrected, it saves`, ["saved ✓", ""], [await save(tab), dialog()]);
};
await refuse("G3 Race Weekend", "event", "event", { rain: "5", ambientTemp: "-12.5", hour: "10.5" }, { rain: "0.45", hour: "10" },
  ["Race Weekend — rain: must be a number from 0 to 1", "Race Weekend — Session 1 › hourOfDay: must be a whole number from 0 to 23"]);
t("G3 saved values", [0.45, -12.5, 10], [cfg("event").rain, cfg("event").ambientTemp, cfg("event").sessions[0].hourOfDay]);
await refuse("G4 Server", "settings", "settings", { safetyRatingRequirement: "100" }, { safetyRatingRequirement: "99" }, ["safetyRatingRequirement: must be a whole number from -1 to 99"]);
await refuse("G5 Entry List", "entrylist", "entrylist", { ballast: "-41", raceNumber: "0", restrictor: "3" }, { ballast: "-40", raceNumber: "" },
  ["Entry 1 › ballastKg: must be a number from -40 to 100", "Entry 1 › raceNumber: must be -1 or a whole number from 1 to 998"]);
t("G5 negative ballast and an empty race number", [-40, -1], [cfg("entrylist").entries[0].ballastKg, cfg("entrylist").entries[0].raceNumber]);
await refuse("G6 Balance of Performance", "bop", "bop", { ballast: "101" }, { ballast: "-40" }, ["Entry 1 › ballastKg: must be a number from -40 to 100"]);
t("G6 negative ballast", -40, cfg("bop").entries[0].ballastKg);
await refuse("G7 Network", NETWORK, "configuration", { maxConnections: "0" }, { maxConnections: "5000" }, ["maxConnections: must be a number of 1 or more"]);
await refuse("G8 Race Rules", "eventRules", "eventRules", { maxDriversCount: "0" }, { maxDriversCount: "-1" }, ["maxDriversCount: must be -1 or a number of 1 or more"]);

// Empty fields (§5.3).
let body = await open("event");
edit(body.querySelector('[data-role="dur"]'), "");
t("G9 empty session minutes are refused", ["⚠ not saved", true], [await save("event"), dialog().includes("Session 1 › sessionDurationMinutes: must be a number of 1 or more")]);
edit(body.querySelector('[data-role="dur"]'), "15"); edit(body.querySelector('[data-role="hour"]'), "");
t("G9 an empty hour is saved as 0, as before", ["saved ✓", 0], [await save("event"), cfg("event").sessions[0].hourOfDay]);
body = await open(NETWORK);
edit(body.querySelector('[data-key="maxConnections"]'), "");
t("G9 empty Max Connections is missing, as before", ["⚠ not saved", true], [await save(NETWORK), dialog().includes("maxConnections: is missing")]);

// Advanced JSON.
body = await open("event");
button(body, "Advanced JSON").click();
const area = body.querySelector("textarea"), text = JSON.stringify({ ...cfg("event"), rain: 5 }, null, 2), was = cfg("event");
edit(area, text);
t("G10 Advanced JSON: refused, the text and the file are kept", ["⚠ not saved", true, true, []],
  [await save("event"), dialog().includes("rain: must be a number from 0 to 1"), area.value === text, diff(was, cfg("event"))]);

// New rows and cards, as the app adds them, are within the limits.
for (const [tab, add] of [["event", "+ Add Session"], ["entrylist", "+ Add Car Entry"], ["bop", "+ Add BoP Entry"]]) {
  button(await open(tab), add).click();
  t(`G11 ${add}: a new row saves`, ["saved ✓", ""], [await save(tab), dialog()]);
}
JS
python3 docs/qa_server.py reset value_ranges >/dev/null; . .qa/env.sh
node docs/qa_page.js <<'JS'
// A file that is out of range: warning, values shown, corrected in the form.
const bad = { ...cfg("event"), rain: 5, weatherRandomness: 9, cloudLevel: 2 };
bad.sessions[1].dayOfWeekend = 0;
setCfg("event", bad);
let body = await open("event");
const warning = () => body.querySelector(".repair-warning")?.textContent || "";
t("G12 the warning lists every problem", [true, true, true, true, true], [warning().includes("settings the server may not accept"), warning().includes("Race Weekend — rain: must be a number from 0 to 1"),
  warning().includes("weatherRandomness: must be a whole number from 0 to 7"), warning().includes("cloudLevel: must be a number from 0 to 1"), warning().includes("Session 2 › dayOfWeekend: must be a whole number from 1 to 3")]);
const LISTS = [["cloudLevel", 0, "2 (Custom Value)"], ["weatherRandomness", 0, "9 (Custom Value)"], ["day", 1, "0 (Custom Value)"]];
t("G12 the form shows the values", ["5", ...LISTS.map((l) => l[2])], [body.querySelector('[data-key="rain"]').value, ...LISTS.map(([k, i]) => shown(lists("event", k)[i]))]);
t("G12 as the last option of each list", LISTS.map((l) => l[2]), LISTS.map(([k, i]) => labels(lists("event", k)[i]).pop()));
t("G12 opening changed nothing", [], diff(bad, cfg("event")));
const state = await save("event"), said = dialog();
t("G13 saving as it is: refused, all four named", ["⚠ not saved", 4], [state, ["rain:", "weatherRandomness:", "cloudLevel:", "Session 2 › dayOfWeekend:"].filter((n) => said.includes(n)).length]);
edit(body.querySelector('[data-key="rain"]'), "0.1");
pick(lists("event", "cloudLevel")[0], "Clear"); pick(lists("event", "weatherRandomness")[0], "0 — static weather"); pick(lists("event", "day")[1], "Sunday");
await save("event");
t("G13 corrected: saved, no dialog, no warning", ["", "", [0.1, 0, 0, 3]], [dialog(), warning(), [cfg("event").rain, cfg("event").cloudLevel, cfg("event").weatherRandomness, cfg("event").sessions[1].dayOfWeekend]]);
t("G13 no custom value is left in the lists", false, ["cloudLevel", "weatherRandomness", "day"].some((k) => lists("event", k).some((s) => labels(s).some((l) => l.includes("Custom Value")))));

// Cloud level 0.37 is a custom value within the limits.
setCfg("event", { ...cfg("event"), cloudLevel: 0.37 });
body = await open("event");
t("G14 cloud level 0.37: no warning, saved as it is", ["", "0.37 (Custom Value)", "saved ✓", 0.37], [warning(), shown(lists("event", "cloudLevel")[0]), await save("event"), cfg("event").cloudLevel]);

// Presets page.
body = await open("presets");
const card = (name) => body.querySelectorAll(".preset-card").find((c) => c.querySelector("strong").textContent === name);
t("G15 marks", ["needs fixing (3 problems)", "needs fixing (1 problem)", undefined], ["Old Range", "Old Rating", "Wide"].map((n) => card(n).querySelector(".needs-fixing")?.textContent.replace("⚠ ", "")));
for (const [b, title] of [["Apply", "Preset not applied"], ["Export", "Preset not exported"]]) {
  button(card("Old Range"), b).click(); await settle();
  const said = dialog();
  t(`G16 ${b} on Old Range lists the problems`, [], [title, "rain: must be a number from 0 to 1", "Session 2 › hourOfDay: must be a whole number from 0 to 23", "Entry 1 › ballastKg: must be a number from -40 to 100"].filter((x) => !said.includes(x)));
}
setCfg("event", { ...cfg("event"), rain: 5 });
const name = body.querySelectorAll("input")[0];
edit(name, "from-bad"); button(body, "💾 Save Current Race Settings as Preset").click(); await settle();
const refused = dialog();
t("G17 saving a preset from a bad live file", [true, true, true, "from-bad"], [refused.includes("Preset not saved"), refused.includes("rain: must be a number from 0 to 1"), refused.includes("Open the tabs named"), name.value]);
JS
```

### H. The label "(Custom Value)"

The label in every list is covered by groups C to F of [track-car-lists-test-plan.md](track-car-lists-test-plan.md). Here is the short form, with the dashboard.

```sh
python3 docs/qa_server.py reset value_ranges && . .qa/env.sh
node docs/qa_page.js <<'JS'
await open("dashboard"); await loadDashboard(); await settle();
const rows = document.querySelectorAll("#clients-list .client-row").map((r) => r.children.map((c) => c.textContent).filter((c) => c !== "Bronze"));
t("H1 dashboard: unknown car, known car, no car", [["Driver1 Test", "#1", "Car 99 (Custom Value)"], ["Driver2 Test", "#2", "Ford Mustang GT3"], ["Driver3 Test", "#3"]], rows);

setCfg("eventRules", { qualifyStandingType: 7, tyreSetCount: 4 });
setCfg("bop", { entries: [{ track: "some_new_track", carModel: 99, ballastKg: 0, restrictor: 0 }, { ballastKg: 0, restrictor: 0 }] });
setCfg("entrylist", { entries: [{ raceNumber: 5, forcedCarModel: 99, drivers: [{ playerID: "S1", firstName: "A", lastName: "B", shortName: "C", driverCategory: 7 }] }] });
await open("eventRules"); await open("entrylist"); await open("bop");
const all = () => [["eventRules", "qualifyStandingType"], ["entrylist", "car"], ["entrylist", "category"], ["bop", "track"], ["bop", "car"]].map(([tab, key]) => shown(lists(tab, key)[0]));
t("H2 forms: values that no list has", ["7 (Custom Value)", "99 (Custom Value)", "7 (Custom Value)", "some_new_track (Custom Value)", "99 (Custom Value)"], all());
t("H3 a missing value is still (not set)", ["(not set)", "(not set)"], [shown(lists("bop", "track")[1]), shown(lists("bop", "car")[1])]);
for (const [tab, get, want] of [["eventRules", () => cfg("eventRules").qualifyStandingType, 7], ["bop", () => cfg("bop").entries[0].carModel, 99], ["entrylist", () => cfg("entrylist").entries[0].drivers[0].driverCategory, 7]]) {
  await open(tab);
  t(`H4 ${tab}: a custom value without a limit still saves`, ["saved ✓", want], [await save(tab), get()]);
}
t("H5 a missing track and car stay missing", [undefined, undefined], [cfg("bop").entries[1].track, cfg("bop").entries[1].carModel]);
JS
```

## 4. Browser tests

The command line covers the values. This section shows that the messages can be read and used in a real browser. Run the block below, open the address, sign in, and keep the Browser pane visible.

```bash
python3 docs/qa_server.py reset value_ranges
python3 - <<'PY'
import sys; sys.path.insert(0, "docs/qa_fixtures")
from value_ranges import *
write_cfg("event", {**read("event"), "rain": 5, "weatherRandomness": 9})
write_cfg("bop", {"entries": [{"track": "some_new_track", "carModel": 99, "ballastKg": 0, "restrictor": 0}]})
PY
```

| ID | Do this | Expected |
| --- | --- | --- |
| W1 | Open Race Weekend | A warning above the form lists rain ("must be a number from 0 to 1") and weatherRandomness ("must be a whole number from 0 to 7"). Rain shows 5, Weather Randomness shows `9 (Custom Value)`. |
| W2 | Click Save, read the dialog, press Escape | Dialog "Not saved" with both problems and "Your changes are still in the form." After Escape the values are still there and the text beside Save is "⚠ not saved". |
| W3 | Type 0.45 in Rain, choose `1 — realistic`, Save | Saved. The tab reloads without the warning, and the list has no `9` any more. |
| W4 | In the first session type 10.5 as Hour, Save. Then 10, Save. | First refused with "Session 1 › hourOfDay: must be a whole number from 0 to 23", and 10.5 is still in the field. Then saved. |
| W5 | Balance of Performance: type -40 as Ballast, Save. Then hold the down arrow in the field. | Saved. The arrow does not go below -40. Track and car show `some_new_track (Custom Value)` and `99 (Custom Value)`. In a narrow window the end of the track's label is cut off in the table, which is an existing flaw. |
| W6 | Server: show the hint of Formation Lap Type (focus or hover its "i") | The whole hint is readable, not cut off by the edge of the window |
| W7 | Dashboard | Driver1 has the chip "Car 99 (Custom Value)", Driver2 "Ford Mustang GT3", Driver3 no car |
| W8 | 375 px wide (`resize_window`, preset mobile, then reload): Presets, Apply on Old Range | The mark "needs fixing (3 problems)" is readable. The dialog fits the screen, its three lines wrap, Close can be reached. |
| W9 | Still 375 px: repeat the block above without its first line, open Race Weekend and Server, and show the hint of W6 | The warning wraps. `document.documentElement.scrollWidth` is not larger than `clientWidth`. The hint can be read. Reset the size afterwards. |
| W10 | Read the console messages | No errors, apart from the 422 answers of the refused requests |

## 5. What this plan cannot cover

- **A real ACC server.** Nothing shows that the game accepts every value within the limits, or that it refuses every value outside them. §3.3 says where the evidence is weak.
- **Whether the limits in §3.2 are right.** C compares the app with the design's table, not the table with the handbook.
- **Working configs outside the limits.** The design worker compared 174 public files; those files are not in the repository.
- **qa_page.js is an imitation**, without layout, focus or keyboard. Safari, Firefox and real phones are not tested.

## 6. Report

Write `.qa/report.md` and summarise it in your reply: the commit tested, PASS / FAIL / NOT RUN per ID, steps and evidence for each failure, and a verdict. Blockers are any failure in B, C, D or F, a refused request that changes a file, a refused save that loses what was typed, and a failure in the other plans. Then run `python3 docs/qa_server.py clean`.

**Implementation, 2026-12-21:** 244 pass, 0 fail: the 243 below and the ballast hint check in G2, which was added with the implementation and fails without that change. The other plans pass with the counts below. Browser: only a short check that every tab loads and that a refused save lists its problems; W1 to W10 are left to QA.

**Validation runs before the implementation, 2026-12-21**, on macOS with Node 26. "Prototype" is the design's code (`qa_run.py proto`), "unchanged app" is `1d6ea99`.

| Group | Prototype: pass / fail | Unchanged app: pass / fail | What passes on the unchanged app |
| --- | --- | --- | --- |
| A | 9 / 0 | 3 / 6 | The old unit tests, `requirements.txt` |
| B | 28 / 0 | 3 / 25 | B7 and B8, which guard valid values and lists |
| C | 61 / 0 | 3 / 58 | C0, the check of the design's table |
| D | 32 / 0 | 26 / 6 | Settings without a limit, ports, defaults, `wide`: they guard that nothing valid is refused |
| E | 9 / 0 | 4 / 5 | Preview, saving again, deleting |
| F | 17 / 0 | 7 / 10 | What must not be blocked |
| G | 80 / 0 | 43 / 37 | Form limits that do not change, valid saves, new rows |
| H | 7 / 0 | 5 / 2 | "(not set)", saving a custom value |
| **Total** | **243 / 0** | **94 / 149** | |

- Browser tests W1 to W10 pass on the prototype in the Browser pane (Chromium).
- On the prototype the other plans pass: `config-validation` 115, `preset-import-export` 166, `track-car-lists` 201 checks. Their browser tests were not run.
- Thirteen mistakes were put into the prototype one at a time, such as a rating limit of 100, race number 0 accepted, `true` accepted as 1, or no check on apply, on export or on saving a preset. Groups B to H caught each one.
