# Entry list settings the form drops: QA test plan

For an AI agent checking an implementation of [entry-list-settings-design.md](entry-list-settings-design.md) ([issue #16](https://github.com/Crooked-One/matts-acc-manager/issues/16), [issue #27](https://github.com/Crooked-One/matts-acc-manager/issues/27)). "§" refers to its sections.

The feature in three sentences: saving Entry List, Balance of Performance or Race Weekend in the form changes only what the user changed. Cars and drivers get fields for three settings the form used to drop, and a driver without a Steam ID is kept and marked with a yellow triangle. `overrideCarModelForCustomCar: -1` is accepted, and the preset preview names each changed setting of a row.

## 1. Start and stop the test copy

```bash
python3 docs/qa_server.py start entry_list_settings    # http://127.0.0.1:8390, sign in with admin / admin
python3 docs/qa_server.py stop
```

`restart` loads backend changes. `reset entry_list_settings` restores the test data. Set `QA_PORT` if 8390 is in use. `clean` stops it and deletes `.qa/`.

- Use `127.0.0.1`, not `localhost`, which shares its login cookie with the dev server.
- Report problems; do not fix them. Do not edit app code or `./data`. Do not run `test_auth_flow.py`: it changes the password of the dev server.
- One agent per checkout at a time. Run `clean` when finished.
- Groups B to I need Node 22 or newer and no packages. They run the real `app.js` with [qa_page.js](qa_page.js). Without Node, mark them NOT RUN.

**Test data** ([entry_list_settings.py](qa_fixtures/entry_list_settings.py)): a live entry list, BoP list and session list that are valid and hold everything the old form lost. Unknown keys start with `future`.

| Car | What is special |
| --- | --- |
| 1 | All three settings, an admin, unknown keys. Driver 1 has no first name; driver 2 has a name, no Steam ID and nationality 86 |
| 2 | -1 for the custom car. **Its first driver has no Steam ID**; the second has only an unknown key |
| 3 | A Steam ID and nothing else |
| 4, 5 | `true` and `false` in the on/off settings |
| 6 | No drivers |

Presets: `one-change` differs from the live list in one nationality, `many-changes` in more settings than the preview lists, and `names` is for the wording of the preview (I5). [entry_list_settings.js](qa_fixtures/entry_list_settings.js) holds the helpers of the checks.

## 2. Check first

- **An unedited save changes nothing (B).** The reason for the issue. Also after a second save, because the form is not rebuilt in between.
- **The round trip (H).** The user asked for it by name: form, preset, export, import, apply.
- **Nothing passes from one row to another (D).** Rows are deleted and added while others hold hidden settings.
- **The hidden triangle is really hidden (W2).** No command-line check can show this: `qa_page.js` has no styles and only sees the class.

Known and not part of this feature. Do not report them as failures: the issues in §7, among them that other hints can be cut off at phone width (#29).

## 3. Command-line tests

```bash
python3 docs/qa_run.py checks docs/entry-list-settings-test-plan.md
```

Then every other plan in `docs/`, one after the other, because they share `.qa/`. All must report 0 failed.

### A. Scope and automated tests

```sh
. .qa/env.sh
PY=.venv/bin/python
[ -x "$PY" ] || PY="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/.venv/bin/python"
export PYTHONDONTWRITEBYTECODE=1
"$PY" test_config_rules.py > .qa/unit-rules.log 2>&1; t "A1 test_config_rules.py passes" 0 $?
"$PY" test_preset_transfer.py > .qa/unit-transfer.log 2>&1; t "A1 test_preset_transfer.py passes" 0 $?
t "A2 the test for -1 was added" 1 "$(grep -c 'def test_custom_car_override_accepts_minus_1(' test_config_rules.py)"
t "A2 the round trip test was added" 1 "$(grep -c 'def test_entry_list_details_survive_the_round_trip(' test_preset_transfer.py)"
t "A3 README names nationalities" 1 "$(tr '\n' ' ' < README.md | tr -s ' ' | grep -c 'driver names, nationalities and Steam IDs')"
t "A4 no change to requirements.txt" "" "$(git show 5c64444:requirements.txt | diff - requirements.txt)"
```

Read the diff of the implementation: only `app/config_rules.py`, `app/static/app.js`, `app/static/styles.css`, `README.md` and the two test files change. No version bump.

### B. An unedited save keeps the file

```sh
python3 docs/qa_server.py reset entry_list_settings && . .qa/env.sh
rm -rf .qa/before && cp -R .qa/data/cfg .qa/before
cat docs/qa_fixtures/entry_list_settings.js - <<'JS' | node docs/qa_page.js
for (const n of ["entrylist", "bop", "event"]) {
  const was = cfg(n);
  await open(n);
  t(`B1 ${n}: saved`, ["saved ✓", ""], [await save(n), dialog()]);
  t(`B1 ${n}: nothing changed`, [], diff(was, cfg(n)));
  t(`B2 ${n}: saved again without a reload`, ["saved ✓", ""], [await save(n), dialog()]);
  t(`B2 ${n}: nothing changed`, text(was), text(cfg(n)));
  await open(n); await save(n);
  t(`B3 ${n}: saved again after a reload`, text(was), text(cfg(n)));
}
JS
for n in entrylist bop event; do t "B4 $n.json is the same, byte for byte" 0 "$(cmp -s .qa/before/$n.json .qa/data/cfg/$n.json; echo $?)"; done
```

### C. What a save writes (§3.3)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/entry_list_settings.js - <<'JS' | node docs/qa_page.js
const event = cfg("event");
const weekend = (...sessions) => ({ ...event, metaData: "", sessions });
const P = { sessionType: "P", dayOfWeekend: 1, hourOfDay: 9, sessionDurationMinutes: 10, timeMultiplier: 1 };
const CAR = ["raceNumber", "car", "ballast", "restrictor", "gridPos", "customCar", "customModel", "overrideInfo", "admin"];
const DRIVER = ["playerID", "firstName", "lastName", "shortName", "category", "nationality"];
let r;

// Missing: shown as such, and still missing afterwards.
r = await pass("entrylist", list({ drivers: [{}] }), () => {
  t("C1 missing car settings", ["", "(not set)", "0", "0", "", "", "Default (On)", false, false], sees(cards()[0], ...CAR));
  t("C1 missing driver settings", ["", "", "", "", "(not set)", "(not set)"], sees(driverRows(cards()[0])[0], ...DRIVER));
});
t("C1 stay missing", ["saved ✓", text({ drivers: [{}] })], [r.state, text(r.now.entries[0])]);
r = await pass("event", weekend({ sessionType: "P" }), () => {
  t("C1 missing session settings", ["Practice", "(not set)", "", "", ""], sees(sessionRows()[0], "type", "day", "hour", "dur", "mul"));
  t("C1 number fields say so", ["not set", "not set", "not set"], ["hour", "dur", "mul"].map((k) => field(sessionRows()[0], k).getAttribute("placeholder")));
});
t("C1 stay missing in a session", ["saved ✓", [{ sessionType: "P" }]], [r.state, r.now.sessions]);
r = await pass("bop", { entries: [{ track: "spa" }] }, () => t("C1 missing BoP settings", ["(not set)", "0", "0"], sees(bopRows()[0], "car", "ballast", "restrictor")));
t("C1 stay missing in a BoP row", ["saved ✓", [{ track: "spa" }]], [r.state, r.now.entries]);

// null counts as missing: the key goes, where the form has a field. Without a field it stays.
const nulls = (keys) => Object.fromEntries(keys.map((k) => [k, null]));
r = await pass("entrylist", list({ drivers: [{ playerID: "S1", ...nulls(["firstName", "lastName", "shortName", "driverCategory", "nationality", "futureKey"]) }],
  ...nulls(["raceNumber", "forcedCarModel", "ballastKg", "restrictor", "defaultGridPosition", "customCar", "overrideDriverInfo", "overrideCarModelForCustomCar", "isServerAdmin", "futureKey"]) }),
  () => t("C2 null in the custom car list", "Default (On)", see(field(cards()[0], "customModel"))));
t("C2 null in an entry", ["", { drivers: [{ playerID: "S1", futureKey: null }], futureKey: null }], [r.said, r.now.entries[0]]);
r = await pass("entrylist", list({ drivers: null, raceNumber: 5 }), () => t("C2 null as drivers: one empty row", 1, driverRows(cards()[0]).length));
t("C2 null as drivers", ["", { raceNumber: 5 }], [r.said, r.now.entries[0]]);
r = await pass("event", weekend({ sessionType: "P", ...nulls(["dayOfWeekend", "hourOfDay", "sessionDurationMinutes", "timeMultiplier"]) }));
t("C2 null in a session", ["", [{ sessionType: "P" }]], [r.said, r.now.sessions]);
r = await pass("bop", { entries: [{ track: "spa", ...nulls(["carModel", "ballastKg", "restrictor"]) }] });
t("C2 null in a BoP row", ["", [{ track: "spa" }]], [r.said, r.now.entries]);

// A number stored as text, and text stored as a number.
r = await pass("entrylist", list(car({ raceNumber: "5", forcedCarModel: "3", ballastKg: "5", restrictor: "2", defaultGridPosition: "4", customCar: 5, overrideCarModelForCustomCar: "-1" },
  { firstName: 7, driverCategory: "2", nationality: "14" })));
t("C3 the right types in an entry", ["", car({ raceNumber: 5, forcedCarModel: 3, ballastKg: 5, restrictor: 2, defaultGridPosition: 4, customCar: "5", overrideCarModelForCustomCar: -1 }, { firstName: "7", driverCategory: 2, nationality: 14 })],
  [r.said, r.now.entries[0]]);
r = await pass("entrylist", list(car({ ballastKg: "0", restrictor: "0" })));
t("C3 \"0\" as ballast or restrictor of a car is removed, which means the same", ["", car({})], [r.said, r.now.entries[0]]);
r = await pass("event", weekend({ sessionType: "P", dayOfWeekend: "1", hourOfDay: "9", sessionDurationMinutes: "10", timeMultiplier: "1" }));
t("C3 the right types in a session", ["", [P]], [r.said, r.now.sessions]);
r = await pass("bop", { entries: [{ track: "spa", carModel: "3", ballastKg: "5", restrictor: "0" }] });
t("C3 the right types in a BoP row", ["", [{ track: "spa", carModel: 3, ballastKg: 5, restrictor: 0 }]], [r.said, r.now.entries]);

// Any other wrong value: refused by name, the file is kept, and the field shows what §3.3 says.
for (const [key, value, role, look] of [["raceNumber", "abc", "raceNumber", ""], ["ballastKg", "abc", "ballast", ""], ["defaultGridPosition", -5, "gridPos", "-5"], ["overrideDriverInfo", 2, "overrideInfo", false],
  ["isServerAdmin", 2, "admin", false], ["overrideCarModelForCustomCar", 2, "customModel", "2 (Custom Value)"]]) {
  const bad = list(car({ [key]: value }));
  r = await pass("entrylist", bad, () => t(`C4 ${key} ${value} is shown`, look, see(field(cards()[0], role))));
  t(`C4 ${key} ${value} is refused and kept`, ["⚠ not saved", true, []], [r.state, r.said.includes(`Entry 1 › ${key}: `), diff(bad, r.now)]);
}
let bad = list(car({}, { nationality: "abc" }));
r = await pass("entrylist", bad);
t("C4 nationality abc is refused and kept", ["⚠ not saved", true, []], [r.state, r.said.includes("Entry 1 › Driver 1 › nationality: "), diff(bad, r.now)]);
bad = weekend({ ...P, hourOfDay: "x" });
r = await pass("event", bad);
t("C4 hour x is refused and kept", ["⚠ not saved", true, []], [r.state, r.said.includes("Session 1 › hourOfDay: "), diff(bad, r.now)]);
bad = { entries: [{ track: "spa", carModel: 3, restrictor: "x" }] };
r = await pass("bop", bad);
t("C4 restrictor x is refused and kept", ["⚠ not saved", true, []], [r.state, r.said.includes("Entry 1 › restrictor: "), diff(bad, r.now)]);

// Changing a field and back repairs it.
const flip = (node, role, first, second) => { set(node, role, first); set(node, role, second); };
r = await pass("entrylist", list(car({ raceNumber: "abc", ballastKg: "x", overrideDriverInfo: 2, isServerAdmin: 2, overrideCarModelForCustomCar: 2 })), () => {
  flip(cards()[0], "raceNumber", "5", ""); flip(cards()[0], "ballast", "5", "");
  flip(cards()[0], "overrideInfo", true, false); flip(cards()[0], "admin", true, false); set(cards()[0], "customModel", "Off");
});
t("C5 an entry is repaired in the form", ["", car({ raceNumber: -1, overrideDriverInfo: 0, isServerAdmin: 0, overrideCarModelForCustomCar: 0 })], [r.said, r.now.entries[0]]);
r = await pass("event", weekend({ ...P, hourOfDay: "x" }), () => set(sessionRows()[0], "hour", "5"));
t("C5 a session is repaired in the form", ["", [{ ...P, hourOfDay: 5 }]], [r.said, r.now.sessions]);

// Changed and changed back: the same up to its form.
r = await pass("entrylist", list(car({})), () => {
  flip(cards()[0], "overrideInfo", true, false); flip(cards()[0], "customModel", "On", "Default (On)"); flip(cards()[0], "raceNumber", "5", "");
  flip(driverRows(cards()[0])[0], "nationality", "Italy", "(not set)"); flip(driverRows(cards()[0])[0], "firstName", "x", "");
});
t("C6 changed and changed back", car({ raceNumber: -1, overrideDriverInfo: 0 }), r.now.entries[0]);

// Cleared fields.
const full = car({ raceNumber: 5, forcedCarModel: 3, ballastKg: 5, restrictor: 5, defaultGridPosition: 5, customCar: "a.json", futureKey: 1 }, { firstName: "A", lastName: "B", shortName: "C", driverCategory: 1 });
r = await pass("entrylist", list(full), () => {
  for (const k of ["raceNumber", "ballast", "restrictor", "gridPos", "customCar"]) set(cards()[0], k, "");
  for (const k of ["playerID", "firstName", "lastName", "shortName"]) set(driverRows(cards()[0])[0], k, "");
});
t("C7 cleared fields of an entry", { drivers: [{ playerID: "", driverCategory: 1 }], raceNumber: -1, forcedCarModel: 3, futureKey: 1 }, r.now.entries[0]);
r = await pass("bop", { entries: [{ track: "spa", carModel: 3, ballastKg: 5, restrictor: 5 }] }, () => { set(bopRows()[0], "ballast", ""); set(bopRows()[0], "restrictor", ""); });
t("C7 cleared fields of a BoP row", [{ track: "spa", carModel: 3, ballastKg: 0, restrictor: 0 }], r.now.entries);
r = await pass("event", weekend(P), () => { set(sessionRows()[0], "hour", ""); set(sessionRows()[0], "mul", ""); });
t("C7 cleared fields of a session are refused", ["⚠ not saved", true, true, [P]],
  [r.state, r.said.includes("Session 1 › hourOfDay: "), r.said.includes("Session 1 › timeMultiplier: "), r.now.sessions]);

// Settings of the whole list.
await pass("entrylist", { forceEntryList: true, entries: [car({ isServerAdmin: true })] }, () =>
  t("C8 true is shown as ticked", [true, true], [document.querySelector("#forceEntryList").checked, see(field(cards()[0], "admin"))]));

// An emptied session number is refused by name. A typed 0 is a value.
const NUMBERS = [["hour", "hourOfDay", "11"], ["dur", "sessionDurationMinutes", "25"], ["mul", "timeMultiplier", "2"]];
const named = (said, n) => NUMBERS.map(([, key]) => said.includes(`Session ${n} › ${key}: `));
const only = (key) => NUMBERS.map(([, k]) => k === key);
for (const [role, key, value] of NUMBERS) {
  r = await pass("event", weekend(P), () => set(sessionRows()[0], role, ""));
  t(`C10 ${key} emptied: refused, named, file kept`, ["⚠ not saved", only(key), [P], ""], [r.state, named(r.said, 1), r.now.sessions, see(field(sessionRows()[0], role))]);
  set(sessionRows()[0], role, value);
  t(`C10 ${key} corrected: saved`, ["saved ✓", "", [{ ...P, [key]: Number(value) }]], [await save("event"), dialog(), cfg("event").sessions]);

  r = await pass("event", weekend(P), () => { addTo("event", "+ Add Session"); set(sessionRows()[1], role, ""); });
  t(`C11 ${key} emptied in a new row: refused, named, file kept`, ["⚠ not saved", only(key), [P]], [r.state, named(r.said, 2), r.now.sessions]);

  // Typed into a setting the file lacks, then emptied again: emptied by the user, so refused.
  const { [key]: _, ...without } = P;
  r = await pass("event", weekend(without), () => { set(sessionRows()[0], role, value); set(sessionRows()[0], role, ""); });
  t(`C12 missing ${key} typed and emptied: refused, file kept`, ["⚠ not saved", only(key), [without]], [r.state, named(r.said, 1), r.now.sessions]);
}
r = await pass("event", weekend(P), () => { set(sessionRows()[0], "hour", "0"); set(sessionRows()[0], "mul", "0"); });
t("C13 a typed 0 is saved", ["saved ✓", [{ ...P, hourOfDay: 0, timeMultiplier: 0 }]], [r.state, r.now.sessions]);

// An emptied field stays empty through Advanced JSON and back.
await pass("event", weekend(P), () => {
  set(sessionRows()[0], "hour", "");
  button(document.querySelector("#body-event"), "Advanced JSON").click();
});
const area = document.querySelector("#body-event").querySelector("textarea");
t("C14 refused from the form before switching back", ["⚠ not saved", [P]], [await save("event"), (dialog(), cfg("event").sessions)]);
edit(area, JSON.stringify({ ...JSON.parse(area.value), futureTop: 2 }, null, 2));
button(document.querySelector("#body-event"), "Form").click();
t("C14 still empty in the form", "", see(field(sessionRows()[0], "hour")));
t("C14 after switching back: refused, named, file kept", ["⚠ not saved", only("hourOfDay"), [P]], [await save("event"), named(dialog(), 1), cfg("event").sessions]);
JS
cat docs/qa_fixtures/entry_list_settings.js - <<'JS' | node docs/qa_page.js
// Rows that are not objects, and drivers that are not a list.
let r = await pass("entrylist", list(null, "abc", car({})), () => t("C9 a form is built", 3, cards().length));
t("C9 not an object: refused by name", ["⚠ not saved", true, true, [null, "abc", car({})]], [r.state, r.said.includes("Entry 1: must be an object"), r.said.includes("Entry 2: must be an object"), r.now.entries]);
set(cards()[0], "raceNumber", "7"); set(cards()[1], "raceNumber", "8");
t("C9 once edited they are objects", ["", [7, 8]], [(await save("entrylist"), dialog()), cfg("entrylist").entries.slice(0, 2).map((e) => e?.raceNumber)]);
for (const drivers of [[null], "x"]) {
  r = await pass("entrylist", list({ drivers }));
  t(`C9 drivers ${text(drivers)}: refused and kept`, ["⚠ not saved", { drivers }], [r.state, r.now.entries[0]]);
}
r = await pass("bop", { entries: [null] });
t("C9 a BoP row", ["⚠ not saved", [null]], [r.state, r.now.entries]);
r = await pass("event", { ...cfg("event"), sessions: [null, { sessionType: "P" }] });
t("C9 a session", ["⚠ not saved", [null, { sessionType: "P" }]], [r.state, r.now.sessions]);
JS
```

### D. Rows added, removed and saved again

```sh
python3 docs/qa_server.py reset entry_list_settings && . .qa/env.sh
cat docs/qa_fixtures/entry_list_settings.js - <<'JS' | node docs/qa_page.js
const was = { entrylist: cfg("entrylist").entries, bop: cfg("bop").entries, event: cfg("event").sessions };
const newCar = { drivers: [{ playerID: "" }], raceNumber: -1, forcedCarModel: -1, overrideDriverInfo: 0, isServerAdmin: 0 };

// Remove rows above ones with hidden settings; add new ones.
await open("entrylist");
button(driverRows(cards()[0])[0], "✕").click();
button(cards()[2], "Remove This Car").click();
addTo("entrylist", "+ Add Car Entry");
await save("entrylist");
let now = cfg("entrylist").entries;
t("D1 only the removed driver and car are gone", [{ ...was.entrylist[0], drivers: [was.entrylist[0].drivers[1]] }, was.entrylist[1], ...was.entrylist.slice(3)], now.slice(0, -1));
t("D2 a new car holds nothing from the removed one", newCar, now.at(-1));

await open("bop"); button(bopRows()[0], "✕").click(); addTo("bop", "+ Add BoP Entry"); await save("bop");
t("D1 BoP", [...was.bop.slice(1), { track: "barcelona", carModel: 50, ballastKg: 0, restrictor: 0 }], cfg("bop").entries);
await open("event"); button(sessionRows()[0], "✕").click(); addTo("event", "+ Add Session"); await save("event");
t("D1 sessions", [...was.event.slice(1), { sessionType: "P", dayOfWeekend: 1, hourOfDay: 17, sessionDurationMinutes: 20, timeMultiplier: 1 }], cfg("event").sessions);

// One form, several saves.
const one = { drivers: [{ playerID: "S1", nationality: 14, futureKey: 1 }], futureKey: 2 };
await pass("entrylist", list(one), () => set(cards()[0], "raceNumber", "5"));
t("D3 the changed field", { ...one, raceNumber: 5 }, cfg("entrylist").entries[0]);
button(cards()[0], "+ Add Driver").click();
const added = driverRows(cards()[0])[1];
set(added, "playerID", "S2"); await save("entrylist");
t("D3 second save: the first change stays, a driver is added", { ...one, raceNumber: 5, drivers: [one.drivers[0], { playerID: "S2", driverCategory: 0 }] }, cfg("entrylist").entries[0]);
set(added, "lastName", "New"); set(cards()[0], "raceNumber", ""); await save("entrylist");
t("D3 third save: the new row changed again", { ...one, raceNumber: -1, drivers: [one.drivers[0], { playerID: "S2", lastName: "New", driverCategory: 0 }] }, cfg("entrylist").entries[0]);
set(added, "playerID", ""); set(added, "lastName", "  "); await save("entrylist");
t("D3 the new row emptied: left out", one.drivers, cfg("entrylist").entries[0].drivers);

// A refused save changes nothing for the next one.
set(cards()[0], "raceNumber", "5000"); set(cards()[0], "customModel", "On");
t("D4 refused", ["⚠ not saved", true], [await save("entrylist"), dialog().includes("Entry 1 › raceNumber: ")]);
set(cards()[0], "raceNumber", "6"); await save("entrylist");
t("D4 corrected", { ...one, raceNumber: 6, overrideCarModelForCustomCar: 1 }, cfg("entrylist").entries[0]);

// Which driver rows are blank.
await pass("entrylist", list(car({})), () => {
  for (let i = 0; i < 6; i++) button(cards()[0], "+ Add Driver").click();
  const rows = driverRows(cards()[0]);
  set(rows[2], "nationality", "Italy"); set(rows[3], "category", "Gold"); set(rows[4], "firstName", "  "); set(rows[5], "shortName", "ABC");
});
t("D5 only blank new rows are left out", [{ playerID: "S1" }, { playerID: "", driverCategory: 0, nationality: 1 }, { playerID: "", driverCategory: 2 }, { playerID: "", shortName: "ABC", driverCategory: 0 }], cfg("entrylist").entries[0].drivers);
await pass("entrylist", list(car({})), () => set(driverRows(cards()[0])[0], "playerID", ""));
t("D5 an existing driver without anything is kept", [{ playerID: "" }], cfg("entrylist").entries[0].drivers);

// Cars without drivers.
await pass("entrylist", list(car({ futureKey: 1 })), () => button(driverRows(cards()[0])[0], "✕").click());
t("D6 all drivers removed", { drivers: [{ playerID: "" }], futureKey: 1 }, cfg("entrylist").entries[0]);
for (const none of [{ drivers: [] }, {}]) {
  await pass("entrylist", list({ ...none, futureKey: 1 }), () => {});
  t(`D6 ${text(none)}: kept as it is`, { ...none, futureKey: 1 }, cfg("entrylist").entries[0]);
  set(driverRows(cards()[0])[0], "playerID", "S9"); await save("entrylist");
  t(`D6 ${text(none)}: a driver added`, [], diff({ drivers: [{ playerID: "S9", driverCategory: 0 }], futureKey: 1 }, cfg("entrylist").entries[0]));
}
JS
```

### E. The new fields

```sh
python3 docs/qa_server.py reset entry_list_settings && . .qa/env.sh
cat docs/qa_fixtures/entry_list_settings.js - <<'JS' | node docs/qa_page.js
await open("entrylist");
t("E1 Override Driver Info: 1, missing, true, false", [true, false, true, false], [0, 2, 3, 4].map((i) => see(field(cards()[i], "overrideInfo"))));
t("E1 Override Custom Car Model: 0, -1, missing, true, false", ["Off", "-1 (Custom Value)", "Default (On)", "On", "Off"], [0, 1, 2, 3, 4].map((i) => see(field(cards()[i], "customModel"))));
t("E1 Nationality: 14, 86, -1, missing, 0, 84", ["Argentina", "86 (Custom Value)", "-1 (Custom Value)", "(not set)", "Any", "Madagascar"],
  [[0, 0], [0, 1], [1, 0], [2, 0], [3, 0], [4, 0]].map(([c, d]) => see(field(driverRows(cards()[c])[d], "nationality"))));
t("E2 the choices for a custom car", ["On", "Off", "Default (On)"], field(cards()[2], "customModel") && labels(field(cards()[2], "customModel")));

// All codes, against the list in the design.
const design = readFile("docs/entry-list-settings-design.md");
const part = design.slice(design.indexOf("const NATIONALITIES = ["), design.indexOf("\n];", design.indexOf("const NATIONALITIES = [")));
const codes = [...part.matchAll(/\[(\d+), "([^"]+)"\]/g)].map((m) => [Number(m[1]), m[2]]);
t("E3 the design has the codes 0 to 84", Array.from({ length: 85 }, (_, i) => i), codes.map((c) => c[0]).sort((a, b) => a - b));
await pass("entrylist", list({ drivers: codes.map(([nationality], i) => ({ playerID: "S" + i, nationality })) }), () => {
  const rows = driverRows(cards()[0]);
  t("E3 every code shows its country", codes.map((c) => c[1]), rows.map((r) => see(field(r, "nationality"))));
  t("E3 in this order, and nothing else", codes.map((c) => c[1]), field(rows[0], "nationality") && labels(field(rows[0], "nationality")));
  t("E3 Any first, then alphabetical", ["Any", ...codes.slice(1).map((c) => c[1]).sort((a, b) => a.localeCompare(b, "en"))], codes.map((c) => c[1]));
});

// Choosing, on a car that has none of them.
await pass("entrylist", list(car({})), () => { set(cards()[0], "overrideInfo", true); set(cards()[0], "customModel", "Off"); set(driverRows(cards()[0])[0], "nationality", "Germany"); });
t("E4 chosen values are saved as numbers", car({ overrideDriverInfo: 1, overrideCarModelForCustomCar: 0 }, { nationality: 2 }), cfg("entrylist").entries[0]);
set(cards()[0], "overrideInfo", false); set(cards()[0], "customModel", "Default (On)"); set(driverRows(cards()[0])[0], "nationality", "(not set)");
await save("entrylist");
t("E4 off, default and not set", car({ overrideDriverInfo: 0 }), cfg("entrylist").entries[0]);

// The line above the drivers.
const hint = () => { const h = field(cards()[0], "unusedHint"); return h ? !h.classList.contains("hidden") : "no such line"; };
const seen = [hint()];
for (const on of [true, false]) { set(cards()[0], "overrideInfo", on); seen.push(hint()); }
t("E5 the line about names is there only while the box is off", [true, false, true], seen);
addTo("entrylist", "+ Add Car Entry");
t("E6 a new car: off, default, not set", [false, "Default (On)", "(not set)"], [...sees(cards().at(-1), "overrideInfo", "customModel"), see(field(driverRows(cards().at(-1))[0], "nationality"))]);

// Names on the page.
const has = (s) => cards()[0].querySelectorAll("label").some((l) => l.childNodes[0]?.textContent === s);
t("E7 labels", [true, true], ["Override Driver Info", "Override Custom Car Model"].map(has));
const th = cards()[0].querySelectorAll("th").find((h) => h.textContent.startsWith("Nationality"));
t("E7 the Nationality header says that the handbook lacks it", true, Boolean(th?.textContent.includes("Not in the Kunos handbook")));
await open("presets");
t("E8 the Export tooltip names nationalities", true, document.querySelectorAll("button").filter((b) => b.textContent === "Export").every((b) => b.getAttribute("title").includes("driver names, nationalities and Steam IDs")));
JS
```

### F. -1 for `overrideCarModelForCustomCar` (#27)

The Python tests try the values. Here: the form, and that the other settings still refuse it.

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/entry_list_settings.js - <<'JS' | node docs/qa_page.js
const minus = list(car({ overrideCarModelForCustomCar: -1, customCar: "a.json" }));
let r = await pass("entrylist", minus, () => {
  t("F1 no warning, and shown", [false, "-1 (Custom Value)"], [Boolean(document.querySelector("#body-entrylist .repair-warning")), see(field(cards()[0], "customModel"))]);
  addTo("entrylist", "+ Add Car Entry");
  t("F1 not offered to another car", false, field(cards()[1], "customModel") ? labels(field(cards()[1], "customModel")).some((l) => l.includes("-1")) : "no such field");
  button(cards()[1], "Remove This Car").click();
});
t("F2 saved unedited", ["saved ✓", "", []], [r.state, r.said, diff(minus, r.now)]);
await save("entrylist");
t("F2 saved again", [], diff(minus, cfg("entrylist")));
set(cards()[0], "customModel", "On"); await save("entrylist"); set(cards()[0], "customModel", "-1 (Custom Value)"); await save("entrylist");
t("F3 chosen away and back", [], diff(minus, cfg("entrylist")));

const two = list(car({ overrideCarModelForCustomCar: 2 }));
r = await pass("entrylist", two);
t("F4 2 is refused with the new message", ["⚠ not saved", true, []], [r.state, r.said.includes("Entry 1 › overrideCarModelForCustomCar: must be -1, 0 or 1 (or true or false)"), diff(two, r.now)]);
set(cards()[0], "customModel", "Off");
await save("entrylist");
t("F4 Off saves", ["", 0], [dialog(), cfg("entrylist").entries[0].overrideCarModelForCustomCar]);
r = await pass("entrylist", list(car({ overrideDriverInfo: -1, isServerAdmin: -1 })));
t("F5 the other two still refuse -1", [true, true], ["overrideDriverInfo", "isServerAdmin"].map((k) => r.said.includes(`${k}: must be 0 or 1 (or true or false)`)));
JS
```

### G. The warning triangle

`qa_page.js` sees the class `hidden`, not whether the triangle can be seen. That is W2.

```sh
python3 docs/qa_server.py reset entry_list_settings && . .qa/env.sh
cat docs/qa_fixtures/entry_list_settings.js - <<'JS' | node docs/qa_page.js
await open("entrylist");
t("G1 on every saved driver without a Steam ID, and no other", [[false, true], [true, true], [false], [false], [false], [false]], cards().map((c) => driverRows(c).map(warned)));
const icon = field(driverRows(cards()[0])[1], "noId");
t("G2 text, name and keyboard", ["No Steam ID: the server cannot recognize this driver.", "No Steam ID: the server cannot recognize this driver.", "img", "0"],
  [icon?.querySelector(".tip-text")?.textContent, ...["aria-label", "role", "tabindex"].map((k) => icon?.getAttribute(k))]);
t("G3 in the first cell of the row", true, Boolean(icon && driverRows(cards()[0])[1].children[0].querySelectorAll("span").includes(icon)));
t("G3 as many cells as headers", cards().map((c) => c.querySelectorAll("th").length), cards().map((c) => driverRows(c)[0].children.length));

const card = cards()[2];
button(card, "+ Add Driver").click();
const row = driverRows(card)[1], seen = [warned(row)];
const step = (role, value) => { set(row, role, value); seen.push(warned(row)); };
step("firstName", "New"); step("playerID", "S7"); step("playerID", "   "); step("firstName", ""); step("nationality", "Italy"); step("nationality", "(not set)"); step("category", "Gold");
t("G4 new row: blank, name, ID, spaces as ID, blank, nationality, blank, category", [false, true, false, true, false, true, false, true], seen);
const old = driverRows(card)[0];
set(old, "playerID", ""); const cleared = warned(old); set(old, "playerID", "S3");
t("G5 an existing driver: cleared, and typed again", [true, false], [cleared, warned(old)]);
t("G6 it never blocks a save", ["saved ✓", { playerID: "", driverCategory: 2 }], [await save("entrylist"), cfg("entrylist").entries[2].drivers[1]]);
JS
```

### H. Form, preset, export, import, apply

The whole way through the page and the server. Only the download itself is replaced: the exported file is fetched from its address.

```sh
python3 docs/qa_server.py reset entry_list_settings && . .qa/env.sh
cat docs/qa_fixtures/entry_list_settings.js - <<'JS' | node docs/qa_page.js
const dialogBox = () => document.querySelector("dialog");
/* Drop a file on the import dialog, type a name and a label, press Import. Returns the text of the dialog
   that follows, after pressing `then` in it. */
async function importFile(content, name, label, then) {
  await open("presets");
  addTo("presets", "Import Preset");
  const file = new Blob([content]);
  file.name = "x.accpreset.json";
  dialogBox().querySelector(".drop-zone").dispatchEvent({ type: "drop", dataTransfer: { files: [file] } });
  await settle(); await new Promise((r) => setTimeout(r, 50));
  edit(dialogBox().querySelector("#import-name"), name); edit(dialogBox().querySelector("#import-label"), label);
  button(dialogBox(), "Import").click();
  await settle(); await new Promise((r) => setTimeout(r, 50)); await settle();
  const said = dialogBox()?.textContent ?? "";
  if (then) { button(dialogBox(), then).click(); await settle(); }
  dialog();
  return said;
}
const exported = async (slug) => (await fetch(`/api/presets/${slug}/export`)).text();

// 1. Save each form, with one new value of each new field.
await open("entrylist");
set(cards()[2], "overrideInfo", true); set(cards()[2], "customModel", "On"); set(driverRows(cards()[2])[0], "nationality", "Germany");
t("H1 the forms save", ["saved ✓", "saved ✓", "saved ✓"], [await save("entrylist"), (await open("bop"), await save("bop")), (await open("event"), await save("event"))]);
const NAMES = ["entrylist", "bop", "event"], was = Object.fromEntries(NAMES.map((n) => [n, cfg(n)]));
t("H1 with the new values", [1, 1, 2], [was.entrylist.entries[2].overrideDriverInfo, was.entrylist.entries[2].overrideCarModelForCustomCar, was.entrylist.entries[2].drivers[0].nationality]);
const cleared = { ...was.entrylist, entries: was.entrylist.entries.map((e) => ({ ...e, isServerAdmin: 0 })) };

// 2. Save a preset on its page, export it, import it under a new name.
await open("presets");
const input = document.querySelector("#body-presets").querySelectorAll("input").find((i) => i.getAttribute("placeholder").startsWith("preset name"));
edit(input, "trip"); addTo("presets", "💾 Save Current Race Settings as Preset"); await settle();
t("H2 the preset is saved and valid", ["", true, false], [dialog(), Boolean(presetCard("Trip")), Boolean(presetCard("Trip")?.querySelector(".needs-fixing"))]);
const doc = JSON.parse(await exported("trip"));
t("H2 the exported file: all but the admin ticks", [[], [], []], [diff(cleared, doc.configs?.entrylist), diff(was.bop, doc.configs?.bop), diff(was.event, doc.configs?.event)]);
t("H3 the question", true, (await importFile(JSON.stringify(doc), "trip-back", "Trip Back", "Import Only")).startsWith("Import “Trip Back”?"));
await open("presets");
t("H3 imported", true, Boolean(presetCard("Trip Back")));

// 3. Apply over other lists.
setCfg("entrylist", list(car({ overrideDriverInfo: 0, overrideCarModelForCustomCar: 0, futureOther: 1 }, { nationality: 3 })));
setCfg("bop", { entries: [{ track: "imola", carModel: 1, futureOther: 1 }] });
setCfg("event", { track: "imola", sessions: [{ sessionType: "Q", hourOfDay: 3 }] });
await open("presets");
await applyOnly("Trip Back");
t("H4 applied", "", dialog());
for (const n of NAMES) t(`H4 ${n}: everything is back${n === "entrylist" ? ", without admin ticks" : ""}`, [], diff(n === "entrylist" ? cleared : was[n], cfg(n)));

// 4. The form shows it, and another save keeps it.
await open("entrylist");
t("H5 the form after Apply", ["Off", "-1 (Custom Value)", "On", "86 (Custom Value)", true], [...[0, 1, 2].map((i) => see(field(cards()[i], "customModel"))), see(field(driverRows(cards()[0])[1], "nationality")), see(field(cards()[2], "overrideInfo"))]);
for (const n of NAMES) { await open(n); await save(n); t(`H5 ${n}: a form save keeps it`, [], diff(n === "entrylist" ? cleared : was[n], cfg(n))); }

// 5. The preset without an export keeps the admin ticks.
await open("presets"); await applyOnly("Trip");
t("H6 a preset that stayed here keeps the admin ticks", [], diff(was.entrylist, cfg("entrylist")));

// 6. A wrong value in a file.
if (doc.configs) doc.configs.entrylist.entries[2].overrideCarModelForCustomCar = 2;
const said = await importFile(JSON.stringify(doc), "bad-two", "Bad Two");
t("H7 2 is refused by name", true, said.includes("Entry 3 › overrideCarModelForCustomCar: must be -1, 0 or 1 (or true or false)"));
await open("presets");
t("H7 nothing was imported", false, Boolean(presetCard("Bad Two")));
JS
```

### I. Both views, and the preview

```sh
python3 docs/qa_server.py reset entry_list_settings && . .qa/env.sh
cat docs/qa_fixtures/entry_list_settings.js - <<'JS' | node docs/qa_page.js
// Advanced JSON, then the form, in one visit.
for (const [n, change] of [["entrylist", (d) => { d.entries[0].futureKey = "edited"; d.entries[0].drivers[0].nationality = 85; d.entries[3].overrideDriverInfo = 0; d.entries.reverse(); }],
  ["bop", (d) => { d.entries[0].futureKey = "edited"; d.entries.reverse(); }], ["event", (d) => { d.sessions[1].futureKey = "edited"; d.sessions.reverse(); }]]) {
  const body = await open(n), want = cfg(n);
  change(want);
  button(body, "Advanced JSON").click(); edit(body.querySelector("textarea.editor"), JSON.stringify(want));
  t(`I1 ${n}: Advanced JSON saved`, "saved ✓", await save(n));
  button(body, "Form").click(); await save(n);
  t(`I1 ${n}: a form save after it undoes nothing`, text(want), text(cfg(n)));
}
JS
python3 docs/qa_server.py reset entry_list_settings >/dev/null; . .qa/env.sh
cat docs/qa_fixtures/entry_list_settings.js - <<'JS' | node docs/qa_page.js
async function preview(name) {
  await open("presets");
  await press(name, "Preview");
  return presetCard(name).querySelector(".preview").children;
}
const lines = (nodes) => nodes.map((n) => n.textContent);
t("I2 one changed nationality is one line", ["Entry List", "Entry 1 › Driver 1 › NationalityArgentina→Germany", "1 change — everything else stays as it is."], lines(await preview("One Change")));

let shownRows = await preview("Many Changes");
t("I3 HTML in a name is text", [true, 0], [lines(shownRows).some((l) => l.includes("<b>Bold</b>")), presetCard("Many Changes").querySelectorAll("b").length]);
const rows = shownRows.filter((n) => n.classList.contains("diff-row")).length;
const total = Number(/^(\d+) changes/.exec(shownRows.at(-1).textContent)?.[1]);
t("I3 50 lines, then the rest as a number", [50, `…and ${total - 50} more`, true], [rows, shownRows.at(-2).textContent, total > 50]);

for (const name of ["One Change", "Many Changes"]) {
  await applyOnly(name);
  t(`I4 ${name}: No changes after Apply`, ["No changes — the preset matches the current config."], lines(await preview(name)));
}

// Names of changes: rows that one side does not have, exact text, and other settings as before.
setCfg("entrylist", list({ ...car({ customCar: "My Car.json" }), isServerAdmin: 1 })); setCfg("event", { track: "spa", sessions: [{ sessionType: "P", hourOfDay: 8 }, { sessionType: "R" }] });
t("I5 the names of the changes", ["Race Weekend", "TrackSpa→Red Bull Ring", "Session 1 › Hour8→9", 'Session 2{"sessionType":"R"}→—',
  "Entry List", 'Entry 1 › Custom Car"My Car.json"→"my_car.json"', "Entry 1 › Server AdminOn→—", "Entry 1 › Override Custom Car Model-1new", 'Entry 2{"drivers":[{"playerID":"S2"}]}new',
  "7 changes — everything else stays as it is."], lines(await preview("Names")));
JS
```

## 4. Browser tests

Only what the command line cannot show. Run `reset entry_list_settings` first and open Entry List. For 375 px use `resize_window` with the preset mobile, then reload.

| ID | Do this | Expected |
| --- | --- | --- |
| W1 | Look at cars 1 and 2, and hover the triangle of car 1, driver 2 | A yellow triangle with a dark exclamation point at the left of each driver without a Steam ID: driver 2 of car 1, both drivers of car 2. The tooltip says "No Steam ID: the server cannot recognize this driver." and opens to the right |
| W2 | Car 3: look left of the Steam ID. Run `getComputedStyle(document.querySelectorAll("#entrylist-entries > *")[2].querySelector('[data-role="noId"]')).display`. Then put the focus in Server Admin of that car and press Tab until the focus is in Steam64 ID | No triangle. The result is `none`. The focus passes the header hints and never stops on something invisible before the Steam ID |
| W3 | Car 3: note `getBoundingClientRect().left` of the Steam ID field. Clear the field, look, read the position again, type `S3` again | The triangle appears as soon as the field is empty and goes with the first character. The position never changes |
| W4 | Car 2, driver 1 (the first row): show the tooltip by hover, then by focus with Tab, then after a click elsewhere by clicking the icon | The whole text can be read each time. It may cover the table header (§5.4). It closes when the pointer or the focus leaves |
| W5 | Add a driver to car 3. Type a first name, clear it again | No triangle on the empty row, a triangle with the name, none after clearing |
| W6 | Car 3, keyboard only: Tab to Override Custom Car Model, choose Off with the arrow keys; Tab to Override Driver Info, press Space; Tab to Nationality, type "ger". Save and reload | The line about unused names goes when the box is ticked. After the reload: Off, ticked, Germany, and no field of the other cars has changed |
| W7 | Show the tips of Override Custom Car Model, Override Driver Info and the Nationality header | Each can be read at full width. On a phone, or at the edge of a driver table that scrolls, they may be cut off at the side, which is #29 |
| W8 | Run snippet 1 at 375, 768, 800, 1024, 1280 and 1440 px wide. At 375 and 768 px also scroll the table of car 1 sideways, and show the tooltip of car 2, driver 1 as in W4 | `cut` is empty, `outOfCard` and `sideways` are 0 at every width. The table scrolls inside its card up to 1024 px and fits from 1280 px. At 375 px it is wider than 900. The tooltip is complete at both widths, and the fields do not move when it opens |
| W9 | Race Weekend: look at session 1. Type 12 as its hour, Save, reload | Hour, duration and multiplier were empty and said "not set". Now the hour is 12 and the other two still say "not set" |
| W10 | Presets, Preview on One Change and on Many Changes, at normal width and at 375 px | One line `Entry 1 › Driver 1 › Nationality`, Argentina → Germany. Many Changes ends with "…and N more" and the number of changes. `<b>` is shown as text. Long lines, old values included, wrap inside the box: snippet 2 gives 0 for Many Changes at 375 px |
| W11 | Export One Change, import the file as `copy`, choose Yes, Apply and Restart. Open Entry List | The download holds `"nationality": 2`. Car 1, driver 1 shows Germany; car 2 still shows `-1 (Custom Value)`; the ticks of Server Admin are off |
| W12 | Read the console messages | No errors |

Snippet 1. It puts a full Steam ID and ordinary names in the first row, without saving; reload afterwards:

```js
(() => {
  const row = document.querySelector("#entrylist-entries tbody tr"), table = row.closest("table");
  const card = document.querySelector("#entrylist-entries > *"), main = document.querySelector("main"), page = document.documentElement;
  const cut = Object.entries({ playerID: "S76561198888888888", firstName: "Christopher", lastName: "Fittipaldi", shortName: "FIT" }).filter(([role, value]) => {
    const input = row.querySelector(`[data-role="${role}"]`);
    input.value = value;
    return input.scrollWidth > input.clientWidth;
  }).map(([role]) => role);
  let box = table; // the part that can be seen: the table, or the box it scrolls in
  if (getComputedStyle(table.parentElement).overflowX === "auto") box = table.parentElement;
  return { cut, table: table.offsetWidth, box: box.clientWidth,
    outOfCard: Math.max(0, Math.round(box.getBoundingClientRect().right - card.getBoundingClientRect().right)),
    sideways: Math.max(page.scrollWidth - page.clientWidth, main.scrollWidth - main.clientWidth) };
})()
```

Snippet 2, with the preview of Many Changes open. How many pixels its text sticks out of the box:

```js
(() => { const box = document.querySelector(".preset-diff"); return box.scrollWidth - box.clientWidth; })()
```

## 5. What this plan cannot cover

- What the game does with the three settings, with -1 and with a driver without a Steam ID. That needs a real ACC server.
- Screen readers, a real touch screen, and browsers other than the one used.

## 6. Report

Report in your reply: the commit tested, PASS / FAIL / NOT RUN per ID, steps and evidence for each failure, and a verdict. Put longer notes in `.claude/run/qa.md`, because `clean` deletes `.qa/`. Do not record results in this plan. Blockers are a setting lost or changed by a save or by the round trip, a refused valid list, and a row that cannot be edited.
