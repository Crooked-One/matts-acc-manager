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
- Group G needs Node 22 or newer and no packages. It runs the real `app.js` with [qa_page.js](qa_page.js). Without Node, mark it NOT RUN.

**Test data** ([value_ranges.py](qa_fixtures/value_ranges.py), which also holds the Python helpers of group B): the base live config, which is within the limits, and these presets besides `source`:

| Preset | Contents |
| --- | --- |
| `old-range` | Stored before there were limits: rain 5, hour 40 in session 2, BoP ballast 101 |
| `old-rating` | The same with a safety rating of 100 |
| `wide` | Valid: values that only the wider limits allow, such as ballast -40 and 5 s of pre-race waiting |

The dashboard data has three drivers: car 99, car 36 and no car.

## 2. Check first

- **Refused on all five paths, nothing written (B).** The reason for the issue. Apply is the riskiest path, because it writes several files.
- **Valid values are never refused** (`test_config_rules.py`). The issue asks for this as much as for the limits. -1 and 0 are often valid "off" values, and the app's own defaults must pass.
- **A live file that is already out of range (G12 to G17).** It must open, be correctable, and block only what §1 names.

## 3. Command-line tests

```bash
python3 docs/qa_run.py checks docs/value-ranges-test-plan.md
```

Then run the tests of the other areas the change impacts, if any.

Every limit, on it and just outside it, wrong types, and what an out-of-range file or preset blocks are covered by `test_config_rules.py`. The label `(Custom Value)` in every list is covered by groups C to G of [track-car-lists-test-plan.md](track-car-lists-test-plan.md).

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

def refused(name, answer, want):
    got = problems(answer)
    t(f"{name}: 422 with every problem", sorted(want), sorted(got) if isinstance(got, list) else got)
    t(f"{name}: nothing written, no backup", [], changed(before))

refused("B1 save config", put("event", event), [RAIN, HOUR])
refused("B2 save preset", save_preset("new", bad), ALL)
refused("B3 apply preset", apply_preset("stored"), ALL)
refused("B4 import preset", import_preset("new", bad), ALL)
refused("B5 export preset", export_preset("stored"), ALL)
t("B6 lists and pages still load", [200] * 4, [call("GET", p)[0] for p in ("/api/presets", "/api/config", "/api/live", "/api/config/event/problems")])

# The same values corrected pass on all five paths, so it was the range that was refused.
good = {"event": {**event, "rain": 1, "sessions": [PRACTICE, SESSION]}, "eventRules": {"tyreSetCount": 1},
        "bop": {"entries": [{"track": "spa", "carModel": 3, "ballastKg": 100}]}}
write_preset("stored", good)
t("B7 corrected values pass on all five paths", [200] * 5, [put("event", good["event"])[0], save_preset("new", good)[0],
  apply_preset("stored")[0], import_preset("new2", good)[0], export_preset("stored")[0]])
t("B7 and are live", good["bop"], read("bop"))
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
  t(`${id} refused, and the dialog names it`, ["⚠ Not Saved", []], [state, names.concat("Your changes are still in the form.").filter((n) => !said.includes(n))]);
  t(`${id} the form keeps what was typed`, typed, Object.fromEntries(Object.keys(typed).map((k) => [k, at(k).value])));
  t(`${id} the file is unchanged`, [], diff(was, cfg(file)));
  for (const [key, value] of Object.entries(corrected)) edit(at(key), value);
  t(`${id} corrected, it saves`, ["Saved ✓", ""], [await save(tab), dialog()]);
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

// The form says at the field that 0 is not accepted (§5.1).
const ZERO = "0 is not accepted. Use -1, or 1 or more.";
const note = (body) => body.querySelector('[data-key="maxDriversCount"]').parentNode.querySelector('[role="status"]')?.textContent || "";
const rules = await open("eventRules"), drivers = rules.querySelector('[data-key="maxDriversCount"]');
t("G18 0 shows the note; -1, 1 and an empty field do not", [ZERO, "", "", ""], ["0", "-1", "1", ""].map((v) => { edit(drivers, v); return note(rules); }));
const rulesWere = cfg("eventRules");
setCfg("eventRules", { ...rulesWere, maxDriversCount: 0 });
t("G19 0 already in the file shows the note on opening", ZERO, note(await open("eventRules")));
setCfg("eventRules", rulesWere);

// Empty fields (§5.3).
let body = await open("event");
edit(body.querySelector('[data-role="dur"]'), "");
t("G9 empty session minutes are refused", ["⚠ Not Saved", true], [await save("event"), dialog().includes("Session 1 › sessionDurationMinutes: must be a number of 1 or more")]);
edit(body.querySelector('[data-role="dur"]'), "15"); edit(body.querySelector('[data-role="hour"]'), "");
const hourWas = cfg("event").sessions[0].hourOfDay;
t("G9 an empty hour is refused", ["⚠ Not Saved", true, hourWas], [await save("event"), dialog().includes("Session 1 › hourOfDay: must be a whole number from 0 to 23"), cfg("event").sessions[0].hourOfDay]);
body = await open(NETWORK);
edit(body.querySelector('[data-key="maxConnections"]'), "");
t("G9 empty Max Connections is missing, as before", ["⚠ Not Saved", true], [await save(NETWORK), dialog().includes("maxConnections: is missing")]);

// Advanced JSON.
body = await open("event");
button(body, "Advanced JSON").click();
const area = body.querySelector("textarea"), text = JSON.stringify({ ...cfg("event"), rain: 5 }, null, 2), was = cfg("event");
edit(area, text);
t("G10 Advanced JSON: refused, the text and the file are kept", ["⚠ Not Saved", true, true, []],
  [await save("event"), dialog().includes("rain: must be a number from 0 to 1"), area.value === text, diff(was, cfg("event"))]);

// New rows and cards, as the app adds them, are within the limits.
for (const [tab, add] of [["event", "+ Add Session"], ["entrylist", "+ Add Car Entry"], ["bop", "+ Add BoP Entry"]]) {
  button(await open(tab), add).click();
  t(`G11 ${add}: a new row saves`, ["Saved ✓", ""], [await save(tab), dialog()]);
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
t("G13 saving as it is: refused, all four named", ["⚠ Not Saved", 4], [state, ["rain:", "weatherRandomness:", "cloudLevel:", "Session 2 › dayOfWeekend:"].filter((n) => said.includes(n)).length]);
edit(body.querySelector('[data-key="rain"]'), "0.1");
pick(lists("event", "cloudLevel")[0], "Clear"); pick(lists("event", "weatherRandomness")[0], "0 — static weather"); pick(lists("event", "day")[1], "Sunday");
await save("event");
t("G13 corrected: saved, no dialog, no warning", ["", "", [0.1, 0, 0, 3]], [dialog(), warning(), [cfg("event").rain, cfg("event").cloudLevel, cfg("event").weatherRandomness, cfg("event").sessions[1].dayOfWeekend]]);
t("G13 no custom value is left in the lists", false, ["cloudLevel", "weatherRandomness", "day"].some((k) => lists("event", k).some((s) => labels(s).some((l) => l.includes("Custom Value")))));

// Cloud level 0.37 is a custom value within the limits.
setCfg("event", { ...cfg("event"), cloudLevel: 0.37 });
body = await open("event");
t("G14 cloud level 0.37: no warning, saved as it is", ["", "0.37 (Custom Value)", "Saved ✓", 0.37], [warning(), shown(lists("event", "cloudLevel")[0]), await save("event"), cfg("event").cloudLevel]);

// Presets page.
body = await open("presets");
const card = (name) => body.querySelectorAll(".preset-card").find((c) => c.querySelector("strong").textContent === name);
t("G15 marks", ["needs fixing (3 problems)", "needs fixing (1 problem)", undefined], ["Old Range", "Old Rating", "Wide"].map((n) => card(n).querySelector(".needs-fixing")?.textContent.replace("⚠ ", "")));
for (const [b, title] of [["Apply", "Preset not applied"], ["Export", "Preset not exported"]]) {
  button(card("Old Range"), b).click(); await settle();
  if (b === "Apply") { button(document.querySelector("dialog"), "No, Apply Only").click(); await settle(); }
  const said = dialog();
  t(`G16 ${b} on Old Range lists the problems`, [], [title, "rain: must be a number from 0 to 1", "Session 2 › hourOfDay: must be a whole number from 0 to 23", "Entry 1 › ballastKg: must be a number from -40 to 100"].filter((x) => !said.includes(x)));
}
setCfg("event", { ...cfg("event"), rain: 5 });
const name = body.querySelectorAll("input")[0];
edit(name, "from-bad"); button(body, "Save Current Race Settings as Preset").click(); await settle();
const refused = dialog();
t("G17 saving a preset from a bad live file", [true, true, true, "from-bad"], [refused.includes("Preset not saved"), refused.includes("rain: must be a number from 0 to 1"), refused.includes("Open the tabs named"), name.value]);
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
| W2 | Click Save, read the dialog, press Escape | Dialog "Not saved" with both problems and "Your changes are still in the form." After Escape the values are still there and the text beside Save is "⚠ Not Saved". |
| W3 | Type 0.45 in Rain, choose `1 — realistic`, Save | Saved. The tab reloads without the warning, and the list has no `9` any more. |
| W4 | In the first session type 10.5 as Hour, Save. Then 10, Save. | First refused with "Session 1 › hourOfDay: must be a whole number from 0 to 23", and 10.5 is still in the field. Then saved. |
| W5 | Balance of Performance: type -40 as Ballast, Save. Then hold the down arrow in the field. | Saved. The arrow does not go below -40. Track and car show `some_new_track (Custom Value)` and `99 (Custom Value)`. In a narrow window the end of the track's label is cut off in the table, which is an existing flaw. |
| W6 | Server: show the hint of Formation Lap Type (focus or hover its "i") | The whole hint is readable, not cut off by the edge of the window |
| W7 | Dashboard, after `python3 docs/qa_server.py game join "Driver1 Test" 1 99` | (changed by issue #51) Within 10 seconds Driver1 Test is listed with the chip "Car model 99", and nobody else: the entry list does not decide who is shown |
| W8 | 375 px wide (`resize_window`, preset mobile, then reload): Presets, Apply on Old Range, choose "No, Apply Only" | The mark "needs fixing (3 problems)" is readable. The dialog fits the screen, its three lines wrap, Close can be reached. |
| W9 | Still 375 px: repeat the block above without its first line, open Race Weekend and Server, and show the hint of W6 | The warning wraps. `document.documentElement.scrollWidth` is not larger than `clientWidth`. The hint can be read. Reset the size afterwards. |
| W10 | Read the console messages | No errors, apart from the 422 answers of the refused requests |

## 5. What this plan cannot cover

- **A real ACC server.** Nothing shows that the game accepts every value within the limits, or that it refuses every value outside them. §3.3 says where the evidence is weak.
- **Whether the limits in §3.2 are right.** The Python tests compare the app with the same values, not with the handbook.
- **Working configs outside the limits.** The design worker compared 174 public files; those files are not in the repository.
- **qa_page.js is an imitation**, without layout, focus or keyboard. Safari, Firefox and real phones are not tested.

## 6. Report

Write `.qa/report.md` and summarise it in your reply: the commit tested, PASS / FAIL / NOT RUN per ID, steps and evidence for each failure, and a verdict. Blockers are any failure in B, a refused request that changes a file, a refused save that loses what was typed, and a failure in the other plans. Then run `python3 docs/qa_server.py clean`.
