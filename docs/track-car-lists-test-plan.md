# Track and car lists: QA test plan

For an AI agent checking an implementation of [track-car-lists-design.md](track-car-lists-design.md) ([issue #4](https://github.com/Crooked-One/matts-acc-manager/issues/4)). "§" refers to its sections.

The feature in two sentences: the track and car lists match the current game, and a form never replaces a value because its list does not have it. Such a value is shown as `99 (Custom Value)`, a missing one as `(not set)`, and saving keeps both as they are.

**Changed by [issue #5](https://github.com/Crooked-One/matts-acc-manager/issues/5)** ([value-ranges-design.md](value-ranges-design.md)): the label was `(not in list)`, and cloud level, weather randomness and session day are now refused outside their limits. Their form lists still show such a value. The checks below expect that.

**Changed by [issue #16](https://github.com/Crooked-One/matts-acc-manager/issues/16)** ([entry-list-settings-design.md](entry-list-settings-design.md)): empty names of a new driver are left out of the file (E6), and the driver tables are wider and scroll in their own box (W8).

**Changed by [issue #17](https://github.com/Crooked-One/matts-acc-manager/issues/17)**: an empty Entry List or Balance of Performance gets no starting card or row. It shows "No entries yet" and saves as empty (E9, E12 to E14).

## 1. Start and stop the test copy

```bash
python3 docs/qa_server.py start track_car_lists    # http://127.0.0.1:8390, sign in with admin / admin
python3 docs/qa_server.py stop
```

`reset track_car_lists` restores the test data. Frontend changes only need a page reload. Set `QA_PORT` if 8390 is in use. `clean` stops it and deletes `.qa/`.

- Use `127.0.0.1`, not `localhost`, which shares its login cookie with the dev server. The prototype on port 8391 shares the cookie of 8390, so sign in again after switching.
- Report problems; do not fix them. Do not edit app code or `./data`. Do not run `test_auth_flow.py`: it changes the password of the dev server.
- One agent per checkout at a time. Run `clean` when finished.
- In a git worktree there may be no `.venv`. The commands below then use the main checkout's copy.

**Node is needed for groups B to I.** They run the real `app/static/app.js` against the test copy with [qa_page.js](qa_page.js), which imitates the parts of a browser that the forms use. It needs Node 22 or newer on this computer (`node --version`) and no packages. It is a test tool only; the project gets no dependency. Without Node, mark those groups NOT RUN and say so.

**Test data** ([track_car_lists.py](qa_fixtures/track_car_lists.py)): live files with 21 values that no list has, or that are absent, all of which the save check accepts. HTML stands in the track and in other text; if it ever runs, it sets `window.PWN`. Preset `unlisted` holds other unlisted values, preset `listed` only listed ones.

## 2. Check first

- **Open and save unchanged (C1, W1).** The reason for the issue. Any difference in a file is a blocker.
- **Types (D).** `3`, `"3"` and `null` are different values. `null` and `""` used to become car 0, a real Porsche.
- **Form and Advanced JSON (F).** Saving in one view must not be undone by saving in the other.
- **Slow saves (I).** Nothing typed while a save is running may be accepted and then replaced.
- **#3 still works (H and the two other plans).** The code that builds the form after a file problem moved.

One difference is intended (§5.4): a car stored as text, such as `"99"`, is shown as `99 (Custom Value)` in the forms but as `Car "99" (Custom Value)` on the dashboard. The game writes numbers, so no check covers it.

Known and not part of this feature (§6 and §7). Do not report them as failures:

- The driver category numbers are wrong ([issue #7](https://github.com/Crooked-One/matts-acc-manager/issues/7)). The checks here pass whether or not that is fixed.
- The Entry List form removes settings it does not show, and drops the category of a driver without a first name.
- An on/off setting that is absent is written as 0 or its default, and an absent Meta Data as `""`.
- A top-level setting that is `null` is left out when a form is saved, also one the app does not know.
- In a session or a Balance of Performance row, an absent number that is not a list is filled in: hour 17, 20 minutes, multiplier 1, ballast and restrictor 0.

## 3. Command-line tests

```bash
python3 docs/qa_run.py checks docs/track-car-lists-test-plan.md
```

Then the plans of the two features this change touches. Run them after the first, not beside it, because they share `.qa/`:

```bash
python3 docs/qa_run.py checks docs/config-validation-test-plan.md
```

```bash
python3 docs/qa_run.py checks docs/preset-import-export-test-plan.md
```

All must report 0 failed. The last one also prints a list of changed files, which is not a failure.

### A. Scope and automated tests

```sh
. .qa/env.sh
PY=.venv/bin/python
[ -x "$PY" ] || PY="$(dirname "$(git rev-parse --git-common-dir)")/.venv/bin/python"
export PYTHONDONTWRITEBYTECODE=1
"$PY" test_config_rules.py > .qa/unit-rules.log 2>&1; t "A1 test_config_rules.py passes" 0 $?
"$PY" test_preset_transfer.py > .qa/unit-transfer.log 2>&1; t "A1 test_preset_transfer.py passes" 0 $?
"$PY" -m unittest test_config_rules test_preset_transfer > .qa/unit-both.log 2>&1; t "A1 both in one process" 0 $?
```

**A2 and A3 are history and are not run.** They showed that the change for issue #4 touched only `app.js` and the comment at the top of `config_rules.py`. They fit only that change: A2 already fails on `1d6ea99`, because later work changed other files, and issue #5 changes the code of `config_rules.py`. They passed on the prototype of issue #4, as:

```text
BASE=8362c4b   # the commit the design was written against
# Compares contents, not git status, so that it also works in the prototype.
changed=$(git ls-tree -r --full-tree --name-only $BASE app requirements.txt Dockerfile unraid | while IFS= read -r f; do
  git show "$BASE:$f" 2>/dev/null | cmp -s - "$f" || printf '%s ' "$f"; done)
t "A2 only these app files changed" "app/config_rules.py app/static/app.js " "$changed"
t "A2 no new app files" "$(git ls-tree -r --full-tree --name-only $BASE app | wc -l | tr -d ' ')" "$(find app -type f ! -path '*__pycache__*' ! -name .DS_Store | wc -l | tr -d ' ')"
code_only() { "$PY" -c "import ast,sys; t=ast.parse(sys.stdin.read()); t.body=t.body[1:]; print(ast.dump(t))" | shasum; }
t "A3 config_rules.py: only the comment at the top changed" "$(git show $BASE:app/config_rules.py | code_only)" "$(code_only < app/config_rules.py)"
```

### B. The lists

Compared with the tables in §3.2 and §3.3, not with the code in §5.1.

```sh
python3 docs/qa_server.py reset track_car_lists && . .qa/env.sh
node docs/qa_page.js <<'JS'
const design = readFile("docs/track-car-lists-design.md");
const part = (from, to) => design.slice(design.indexOf(from), design.indexOf(to));
const tracks = [...part("### 3.2", "### 3.3").matchAll(/\| `(\w+)` \| ([^|]+?) (?=\|)/g)].map((m) => [m[1], m[2]]);
const cars = [...part("### 3.3", "## 4.").matchAll(/^\| (\d+) \| ([^|]+?) \| (?:GT|TCX)/gm)].map((m) => [Number(m[1]), m[2]]);
const ANY = "Any (driver chooses)";
const fold = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const byName = (list) => [...list].sort((a, b) => (fold(a[1]) < fold(b[1]) ? -1 : 1));
t("B1 design tables read", [25, 54], [tracks.length, cars.length]);
t("B1 no number or name twice", [25, 25, 54, 54], [new Set(tracks.map((x) => x[0])).size, new Set(tracks.map((x) => x[1])).size,
  new Set(cars.map((x) => x[0])).size, new Set(cars.map((x) => x[1])).size]);

// The seeded rows add options of their own, so read the lists from files with listed values.
setCfg("event", { track: "spa", sessions: [{ sessionType: "P", dayOfWeekend: 1 }] });
setCfg("bop", { entries: [{ track: "spa", carModel: 3 }] });
setCfg("entrylist", { entries: [{ forcedCarModel: 3, drivers: [{ playerID: "S1", firstName: "A", driverCategory: 2 }] }] });
await open("event"); await open("bop"); await open("entrylist");
await open("event");
const eventTracks = labels(lists("event", "track")[0]);
await open("bop");
const bopTracks = labels(lists("bop", "track")[0]), bopCars = labels(lists("bop", "car")[0]);
await open("entrylist");
const entryCars = labels(lists("entrylist", "car")[0]);
t("B2 tracks in Race Weekend: names and order", byName(tracks).map((x) => x[1]), eventTracks);
t("B2 tracks in Balance of Performance", byName(tracks).map((x) => x[1]), bopTracks);
t("B3 cars in Entry List: Any first, then by name", [ANY, ...byName(cars).map((x) => x[1])], entryCars);
t("B3 cars in Balance of Performance: no Any", byName(cars).map((x) => x[1]), bopCars);

// Every name writes its own ID or number: pick each one in a row of its own and save.
setCfg("bop", { entries: cars.map(() => ({ track: "spa", carModel: 3 })) });
await open("bop");
lists("bop", "car").forEach((s, i) => pick(s, cars[i][1]));
lists("bop", "track").forEach((s, i) => pick(s, tracks[i % 25][1]));
t("B4 54 rows saved", "saved ✓", await save("bop"));
t("B4 each car name writes its number", cars.map((x) => x[0]), cfg("bop").entries.map((e) => e.carModel));
t("B4 each track name writes its ID", cars.map((_, i) => tracks[i % 25][0]), cfg("bop").entries.map((e) => e.track));
setCfg("entrylist", { entries: [-1, ...cars.map((x) => x[0])].map((n) => ({ drivers: [{ playerID: "S1" }], raceNumber: 1, forcedCarModel: n, overrideDriverInfo: 0, isServerAdmin: 0 })) });
const before = cfg("entrylist");
await open("entrylist");
t("B5 each number shows its name", [ANY, ...cars.map((x) => x[1])], lists("entrylist", "car").map(shown));
await save("entrylist");
t("B5 and is kept", [], diff({ ...before, forceEntryList: 0 }, cfg("entrylist")));
JS
```

### C. Open and save unchanged

```sh
python3 docs/qa_server.py reset track_car_lists && . .qa/env.sh
node docs/qa_page.js <<'JS'
const FILES = ["settings", "event", "eventRules", "entrylist", "bop"];
const before = Object.fromEntries(FILES.map((n) => [n, cfg(n)]));
const seen = {};
for (const n of FILES) {
  await open(n);
  seen[n] = document.querySelector("#body-" + n).querySelectorAll("select").map(shown);
  const state = await save(n);
  t(`C1 ${n}: file unchanged`, "[] saved ✓", `${JSON.stringify(diff(before[n], cfg(n)))} ${state}`);
}
const HTML = "<img src=x onerror=window.PWN=1>";
t("C2 Server shows", ["LMP (Custom Value)"], seen.settings);
t("C2 Race Weekend shows", [`${HTML} (Custom Value)`, "0.37 (Custom Value)", "2 — realistic", "Qualifying", "Saturday", "Race", "(not set)"], seen.event);
t("C2 Race Rules shows", ["7 (Custom Value)"], seen.eventRules);
await open("entrylist");
t("C2 Entry List cars show", ["99 (Custom Value)", "Ford Mustang GT3", "(not set)", "Any (driver chooses)", "Porsche 991 GT3 R"], lists("entrylist", "car").map(shown));
t("C2 Entry List: a missing and an unlisted category", ["(not set)", "7 (Custom Value)"], [2, 3].map((i) => shown(lists("entrylist", "category")[i])));
await open("bop");
t("C2 Balance of Performance tracks show", ["Red Bull Ring", "monza_2020 (Custom Value)", "2024 (Custom Value)", '"" (Custom Value)', '" spa" (Custom Value)',
  "(not set)", "Spa", "x".repeat(39) + "… (Custom Value)", `${HTML} (Custom Value)`], lists("bop", "track").map(shown));
t("C2 Balance of Performance cars show", ["99 (Custom Value)", "-1 (Custom Value)", "Porsche 991 GT3 R", "81 (Custom Value)", "Ford Mustang GT3",
  "Audi R8 LMS", "(not set)", "Porsche 935", "Audi R8 LMS"], lists("bop", "car").map(shown));

// A second round: the first save must not have left anything that a new page reads differently.
for (const n of FILES) { await open(n); await save(n); }
t("C3 unchanged after a second round", [], FILES.flatMap((n) => diff(before[n], cfg(n), n)));
t("C4 HTML from the files is only text", [0, "undefined"], [document.querySelectorAll("img").length, typeof window.PWN]);
JS
python3 docs/qa_server.py reset "" >/dev/null   # "" is the base data: listed values only
. .qa/env.sh
node docs/qa_page.js <<'JS'
// Guards what already works: a file with listed values, written by a form once, does not change again.
setCfg("event", { ...cfg("event"), track: "monza", metaData: "", cloudLevel: 0.3, weatherRandomness: 2, sessions: [{ sessionType: "Q", dayOfWeekend: 2, hourOfDay: 10, sessionDurationMinutes: 15, timeMultiplier: 1 }] });
setCfg("settings", { ...cfg("settings"), carGroup: "GT4" });
setCfg("eventRules", { qualifyStandingType: 2, tyreSetCount: 4 });
setCfg("entrylist", { forceEntryList: 0, entries: [{ drivers: [{ playerID: "S1", firstName: "A", lastName: "B", shortName: "C", driverCategory: 2 }], raceNumber: 5, forcedCarModel: 3, overrideDriverInfo: 0, isServerAdmin: 1 }] });
setCfg("bop", { entries: [{ track: "spa", carModel: 3, ballastKg: 10, restrictor: 2 }] });
for (const n of ["settings", "configuration", "event", "eventRules", "assistRules", "entrylist", "bop"]) {
  const listed = cfg(n);
  await open(n); const state = await save(n);
  const added = diff(listed, cfg(n)).filter((d) => !/^(is|disable|do|allow|dump|randomize)\w+: undefined -> [01]$/.test(d));
  t(`C5 ${n} with listed values`, "[] saved ✓", `${JSON.stringify(added)} ${state}`);
}
JS
```

### D. Every list against the table in §5.2

One line per list and row of the table. A failure names the value.

```sh
python3 docs/qa_server.py reset track_car_lists && . .qa/env.sh
node docs/qa_page.js <<'JS'
const design = readFile("docs/track-car-lists-design.md");
const tracks = [...design.slice(design.indexOf("### 3.2"), design.indexOf("### 3.3")).matchAll(/\| `(\w+)` \| ([^|]+?) (?=\|)/g)].map((m) => [m[1], m[2]]);
const cars = [...design.slice(design.indexOf("### 3.3"), design.indexOf("## 4.")).matchAll(/^\| (\d+) \| ([^|]+?) \| (?:GT|TCX)/gm)].map((m) => [Number(m[1]), m[2]]);
const same = (list) => list.map((x) => [x, x]);
const session = { sessionType: "Q", dayOfWeekend: 2, hourOfDay: 1, sessionDurationMinutes: 9, timeMultiplier: 1 };
const event = (more, s = {}) => ({ track: "spa", cloudLevel: 0.3, weatherRandomness: 2, metaData: "", ...more, sessions: [{ ...session, ...s }, session] });
const RULES = Object.fromEntries(["isRefuellingAllowedInRace", "isRefuellingTimeFixed", "isMandatoryPitstopRefuellingRequired", "isMandatoryPitstopTyreChangeRequired", "isMandatoryPitstopSwapDriverRequired"].map((k) => [k, 0]));
const card = (more, d = {}) => ({ forceEntryList: 0, entries: [{ drivers: [{ playerID: "S1", firstName: "A", lastName: "B", shortName: "C", driverCategory: 2, ...d }], raceNumber: 5, forcedCarModel: 3, overrideDriverInfo: 0, isServerAdmin: 0, ...more }] });
const row = (more) => ({ entries: [{ track: "spa", carModel: 3, ballastKg: 1, restrictor: 2, ...more }] });
const settings = cfg("settings");
// name, tab, key or role, the setting in a problem, [value, label] pairs, unlisted values, file contents for { key: value }
const LISTS = [
  ["Car Group", "settings", "carGroup", "carGroup", same(["FreeForAll", "GT3", "GT4", "GT2", "GTC", "TCX"]), ["LMP", "gt3"], (v) => ({ ...settings, ...v })],
  ["Track", "event", "track", "track", tracks, ["some_new_track", "Spa"], (v) => event(v)],
  ["Cloud Level", "event", "cloudLevel", "cloudLevel", ["Clear", "Mostly Clear", "Fair", "Light Clouds", "Scattered Clouds", "Partly Cloudy", "Broken Clouds", "Mostly Cloudy", "Cloudy", "Mainly Overcast", "Overcast"].map((l, i) => [i / 10, l]), [0.37, 0.25], (v) => event(v)],
  ["Weather Randomness", "event", "weatherRandomness", "weatherRandomness", [0, 1, 2, 3, 4, 5, 6, 7].map((n) => [n, `${n} — ${n === 0 ? "static weather" : n < 5 ? "realistic" : "dramatic"}`]), [], (v) => event(v)],
  ["Session Type", "event", "type", "Session 1 › sessionType", [["P", "Practice"], ["Q", "Qualifying"], ["R", "Race"]], [], (v) => event({}, v), "sessionType"],
  ["Session Day", "event", "day", "Session 1 › dayOfWeekend", [[1, "Friday"], [2, "Saturday"], [3, "Sunday"]], [], (v) => event({}, v), "dayOfWeekend"],
  ["Qualifying Standing", "eventRules", "qualifyStandingType", "qualifyStandingType", [[1, "Fastest lap"], [2, "Average lap"]], [0, 7], (v) => ({ ...RULES, ...v })],
  ["Entry List car", "entrylist", "car", "Entry 1 › forcedCarModel", [[-1, "Any (driver chooses)"], ...cars], [99, 37, -2], (v) => card(v), "forcedCarModel"],
  ["Driver Category", "entrylist", "category", "Entry 1 › Driver 1 › driverCategory", DRIVER_CATEGORIES, [7, -1], (v) => card({}, v), "driverCategory"],
  ["BoP track", "bop", "track", "Entry 1 › track", tracks, ["monza_2020", "2024"], (v) => row(v)],
  ["BoP car", "bop", "car", "Entry 1 › carModel", cars, [99, -1], (v) => row(v), "carModel"],
];
const OUTSIDE = { cloudLevel: [-1, 2], weatherRandomness: [8, 2.5, -1], dayOfWeekend: [0, 4] }; // shown, but refused (issue #5)
t("D0 the app's driver categories were read", true, DRIVER_CATEGORIES.length >= 4);

for (const [name, tab, role, setting, options, unlisted, build, key = role] of LISTS) {
  const isText = typeof options[0][0] === "string";
  const make = (v) => { const d = build({ [key]: v }); return JSON.parse(JSON.stringify(d)); }; // undefined leaves the key out
  const extra = (sel) => labels(sel).slice(options.length);
  /* Put the value in the file, open the tab, save unchanged. Returns what differs from the expectation. */
  const run = async (value, label, saved, { listed = false } = {}) => {
    const wrong = [];
    const is = (what, want, got) => { if (JSON.stringify(want) !== JSON.stringify(got)) wrong.push(`${JSON.stringify(value)} ${what}: want ${JSON.stringify(want)}, got ${JSON.stringify(got)}`); };
    setCfg(tab, make(value));
    await open(tab);
    const sel = lists(tab, role)[0];
    is("shown", label, shown(sel));
    const missing = options.map((o) => o[1]).filter((l) => !labels(sel).includes(l)); // B checks the order
    is("options that should be there", [], missing);
    is("extra options", listed ? [] : [label], extra(sel));
    const text = await save(tab);
    if (saved === "refused") {
      is("state", "⚠ not saved", text);
      const said = dialog();
      is("problem names the setting", true, said.includes(`${setting}: `));
      is("file", [], diff(make(value), cfg(tab)));
      is("form after the refusal", label, shown(lists(tab, role)[0]));
    } else {
      is("refusal", "", dialog()); // the text beside Save is empty when the tab was rebuilt after a warning
      is("file", [], diff(make(saved), cfg(tab)));
    }
    return wrong;
  };
  const all = async (cases) => (await cases.reduce(async (sum, c) => [...await sum, ...await run(...c)], Promise.resolve([])));
  const kept = (v) => [v, `${v} (Custom Value)`, v];

  t(`D1 ${name}: listed values`, [], await all(options.map(([v, label]) => [v, label, v, { listed: true }])));
  if (role === "type") t(`D2 ${name}: unlisted, which the save check refuses`, [], await all([["X", "X (Custom Value)", "refused"], ["", '"" (Custom Value)', "refused"], ["p", "p (Custom Value)", "refused"]]));
  else if (unlisted.length) t(`D2 ${name}: unlisted values kept`, [], await all(unlisted.map(kept)));
  const outside = OUTSIDE[key];
  if (outside) t(`D2 ${name}: values outside the limits shown and refused`, [], await all(outside.map((v) => [v, `${v} (Custom Value)`, "refused"])));
  const gone = tab === "event" && role === "track" ? "refused" : undefined; // the server needs a track
  t(`D3 ${name}: missing`, [], await all([[undefined, "(not set)", gone]]));
  if (gone) {
    setCfg("event", make(null)); await open("event");
    t(`D3 ${name}: null counts as missing`, ["(not set)", "⚠ not saved", true], [shown(lists("event", "track")[0]), await save("event"), dialog().includes("track: is missing")]);
  } else t(`D3 ${name}: null counts as missing`, [], await all([[null, "(not set)", undefined]]));
  if (isText) {
    if (role !== "type") t(`D4 ${name}: text that looks like a number stays text`, [], await all([kept("123"), kept("0.3"), ["", '"" (Custom Value)', ""], [" spa", '" spa" (Custom Value)', " spa"]]));
    t(`D5 ${name}: wrong types shown and refused`, [], await all([[3, "3 (Custom Value)", "refused"], [true, "true (Custom Value)", "refused"], [["GT3"], '["GT3"] (Custom Value)', "refused"], [{ a: 1 }, '{"a":1} (Custom Value)', "refused"]]));
  } else {
    const [v, label] = options[1];
    t(`D4 ${name}: a number as text is that number`, [], await all([[String(v), label, v, { listed: true }], [` ${v} `, label, v, { listed: true }],
      ...unlisted.slice(0, 1).map((u) => [String(u), `${u} (Custom Value)`, u]), ...(outside || []).slice(0, 1).map((u) => [String(u), `${u} (Custom Value)`, "refused"]),
      ["99.5", "99.5 (Custom Value)", outside ? "refused" : 99.5]]));
    t(`D5 ${name}: wrong types shown and refused`, [], await all([["", '"" (Custom Value)', "refused"], ["red", '"red" (Custom Value)', "refused"], ["1e1", '"1e1" (Custom Value)', "refused"],
      [true, "true (Custom Value)", "refused"], [false, "false (Custom Value)", "refused"], [[v], `[${v}] (Custom Value)`, "refused"], [{ a: 1 }, '{"a":1} (Custom Value)', "refused"]]));
  }
}
const cut = [];
for (const n of [40, 41]) { setCfg("event", event({ track: "a".repeat(n) })); await open("event"); cut.push(shown(lists("event", "track")[0])); }
t("D6 names over 40 characters are cut", ["a".repeat(40) + " (Custom Value)", "a".repeat(39) + "… (Custom Value)"], cut);
t("D6 the whole name is saved", "a".repeat(41), (await save("event"), cfg("event").track));
JS
```

### E. Picking, adding, removing, a refused save

```sh
python3 docs/qa_server.py reset track_car_lists && . .qa/env.sh
node docs/qa_page.js <<'JS'
const before = { entrylist: cfg("entrylist"), event: cfg("event"), bop: cfg("bop"), settings: cfg("settings") };
// 1. Another value and back, also after saving.
await open("entrylist");
const car = lists("entrylist", "car"), cat = lists("entrylist", "category");
pick(car[0], "Audi R8 LMS"); pick(car[2], "Ford Mustang GT3"); pick(cat[3], DRIVER_CATEGORIES[2][1]);
t("E1 saved", "saved ✓", await save("entrylist"));
t("E1 only the picked values changed, as numbers", ["entries[0].forcedCarModel: 99 -> 3", "entries[2].forcedCarModel: undefined -> 36",
  `entries[3].drivers[0].driverCategory: 7 -> ${DRIVER_CATEGORIES[2][0]}`], diff(before.entrylist, cfg("entrylist")));
const had = (sel, label) => labels(sel).includes(label);
t("E2 the old values can still be picked", [true, true, true], [had(car[0], "99 (Custom Value)"), had(car[2], "(not set)"), had(cat[3], "7 (Custom Value)")]);
if (had(car[0], "99 (Custom Value)")) { pick(car[0], "99 (Custom Value)"); pick(car[2], "(not set)"); pick(cat[3], "7 (Custom Value)"); }
await save("entrylist");
t("E2 back to the original file", [], diff(before.entrylist, cfg("entrylist")));
t("E3 an extra option is only in its own row", [1, 1], ["99 (Custom Value)", "(not set)"].map((l) => lists("entrylist", "car").filter((s) => had(s, l)).length));

await open("settings"); pick(lists("settings", "carGroup")[0], "TCX"); await save("settings");
await open("event"); pick(lists("event", "track")[0], "Zolder"); pick(lists("event", "cloudLevel")[0], "Clear"); pick(lists("event", "weatherRandomness")[0], "0 — static weather"); await save("event");
t("E4 text and 0 are written with their type", ["TCX", "zolder", 0, 0], [cfg("settings").carGroup, cfg("event").track, cfg("event").cloudLevel, cfg("event").weatherRandomness]);
await open("event");
t("E5 after a reload the replaced value is gone from the list", false, labels(lists("event", "track")[0]).some((l) => l.includes("Custom Value")));

// 2. Rows and cards.
await open("entrylist");
const body = document.querySelector("#body-entrylist"), cards = () => document.querySelector("#entrylist-entries").children;
button(cards()[1], "Remove This Car").click();
button(body, "+ Add Car Entry").click();
button(cards()[0], "+ Add Driver").click();
const newCard = cards().at(-1), field = (within, role) => within.querySelector(`[data-role="${role}"]`);
t("E6 new card starts with Any and the first category", ["Any (driver chooses)", DRIVER_CATEGORIES[0][1]], [shown(field(newCard, "car")), shown(field(newCard, "category"))]);
t("E6 new card and row offer the plain lists", [false, false], [labels(field(newCard, "car")), labels(lists("entrylist", "category")[1])].map((l) => l.some((x) => /\(not/.test(x))));
field(newCard, "playerID").value = "S9"; field(newCard, "firstName").value = "New";
t("E6 saved", "saved ✓", await save("entrylist"));
const e = cfg("entrylist").entries, old = before.entrylist.entries;
t("E6 the other cards are unchanged", [], diff([old[0], old[2], old[3], old[4]], e.slice(0, 4)));
t("E6 new card in the file", { drivers: [{ playerID: "S9", firstName: "New", driverCategory: DRIVER_CATEGORIES[0][0] }], raceNumber: -1, forcedCarModel: -1, overrideDriverInfo: 0, isServerAdmin: 0 }, e[4]);

await open("bop");
const rows = document.querySelector("#bop-table").querySelectorAll("tbody tr");
button(rows[1], "✕").click();
button(document.querySelector("#body-bop"), "+ Add BoP Entry").click();
t("E7 new row starts with the first track and car", [labels(lists("bop", "track").at(-1))[0], labels(lists("bop", "car").at(-1))[0]], [shown(lists("bop", "track").at(-1)), shown(lists("bop", "car").at(-1))]);
await save("bop");
t("E7 the other rows are unchanged", [], diff(before.bop.entries.filter((_, i) => i !== 1), cfg("bop").entries.slice(0, -1)));
t("E7 new row in the file", { track: "barcelona", carModel: 50, ballastKg: 0, restrictor: 0 }, cfg("bop").entries.at(-1));

setCfg("event", { ...before.event, track: "spa" }); await open("event");
button(document.querySelector("#sessions-table").querySelectorAll("tbody tr")[1], "✕").click();
button(document.querySelector("#body-event"), "+ Add Session").click();
await save("event");
t("E8 sessions: the other row kept, new one Practice on Friday", [before.event.sessions[0], { sessionType: "P", dayOfWeekend: 1, hourOfDay: 17, sessionDurationMinutes: 20, timeMultiplier: 1 }].map((s) => diff(s, {}).sort()), cfg("event").sessions.map((s) => diff(s, {}).sort()));

// E9, E12 to E14 (issue #17): a list with no entries gets no starting row.
const count = { entrylist: () => cards().length, bop: () => document.querySelectorAll("#bop-table tbody tr").length };
const notes = (tab) => document.querySelector("#body-" + tab).querySelectorAll("p").filter((p) => p.textContent === "No entries yet").length;
const NEW = [
  ["entrylist", "+ Add Car Entry", "Remove This Car", "car", "Any (driver chooses)",
    { drivers: [{ playerID: "" }], raceNumber: -1, forcedCarModel: -1, overrideDriverInfo: 0, isServerAdmin: 0 }],
  ["bop", "+ Add BoP Entry", "✕", "car", "Alpine A110 GT4", { track: "barcelona", carModel: 50, ballastKg: 0, restrictor: 0 }],
];
for (const [tab, add, remove, role, first, entry] of NEW) {
  const tabBody = () => document.querySelector("#body-" + tab);
  setCfg(tab, { entries: [] }); await open(tab);
  t(`E9 empty ${tab}: no row, the text and the Add button`, [0, 1, true], [count[tab](), notes(tab), Boolean(button(tabBody(), add))]);
  t(`E9 empty ${tab}: saved as empty`, ["saved ✓", []], [await save(tab), cfg(tab).entries]);
  button(tabBody(), add).click();
  t(`E13 ${tab}: one row added with starting values`, [1, first], [count[tab](), shown(lists(tab, role)[0])]);
  t(`E13 ${tab}: saved as one entry`, ["saved ✓", [entry]], [await save(tab), cfg(tab).entries]);
  setCfg(tab, { entries: [entry] }); await open(tab);
  button(tabBody(), remove).click();
  t(`E14 ${tab}: the last row removed`, [0, 1], [count[tab](), notes(tab)]);
  t(`E14 ${tab}: saved as empty`, ["saved ✓", []], [await save(tab), cfg(tab).entries]);
}
setCfg("entrylist", { forceEntryList: 0, entries: [] }); await open("entrylist");
document.querySelector("#forceEntryList").checked = true;
t("E12 Force Entry List ticked on an empty list: nothing else changes", ["saved ✓", { forceEntryList: 1, entries: [] }], [await save("entrylist"), cfg("entrylist")]);
setCfg("event", { track: "spa", sessions: [] }); await open("event");
t("E9 no sessions: one Practice on Friday", ["Practice", "Friday"], [shown(lists("event", "type")[0]), shown(lists("event", "day")[0])]);

// 3. A refused save keeps every choice.
const bad = JSON.parse(JSON.stringify(before.entrylist)); bad.entries[1].forcedCarModel = [3]; bad.entries[4].forcedCarModel = "";
setCfg("entrylist", bad); await open("entrylist");
t("E10 the tab warns about both", true, ["Entry 2 › forcedCarModel", "Entry 5 › forcedCarModel"].every((s) => document.querySelector("#body-entrylist").textContent.includes(s)));
pick(lists("entrylist", "car")[0], "BMW M4 GT3");
const state = await save("entrylist"), said = dialog();
t("E10 refused, naming both entries", ["⚠ not saved", true, true, true], [state, said.includes("Entry 2 › forcedCarModel"), said.includes("Entry 5 › forcedCarModel"), said.includes("still in the form")]);
t("E10 file unchanged", [], diff(bad, cfg("entrylist")));
t("E10 the choices are still there", ["BMW M4 GT3", "[3] (Custom Value)", "(not set)", "Any (driver chooses)", '"" (Custom Value)'], lists("entrylist", "car").map(shown));
pick(lists("entrylist", "car")[1], "Audi R8 LMS"); pick(lists("entrylist", "car")[4], "Porsche 991 GT3 R");
await save("entrylist"); dialog();
t("E11 after picking valid cars it saves", [30, 3, null, -1, 0], cfg("entrylist").entries.map((x) => x.forcedCarModel ?? null));
t("E11 the form is rebuilt without the old values", false, lists("entrylist", "car").slice(0, 2).some((s) => labels(s).some((l) => /Custom Value/.test(l))));
JS
```

### F. Form, Advanced JSON and presets

```sh
python3 docs/qa_server.py reset track_car_lists && . .qa/env.sh
node docs/qa_page.js <<'JS'
const body = (tab) => document.querySelector("#body-" + tab);
const view = (tab, name) => button(body(tab), name).click();
const text = (tab) => body(tab).querySelector("textarea");
// For each tab: a change made in Advanced JSON, and one made in the form.
const CASES = {
  settings: [(d) => { d.carGroup = "GT9"; }, () => pick(lists("settings", "carGroup")[0], "GT3"), (d) => { d.carGroup = "GT3"; }],
  event: [(d) => { d.track = "new_track"; d.sessions[0].dayOfWeekend = 3; }, () => pick(lists("event", "track")[0], "Spa"), (d) => { d.track = "spa"; }],
  eventRules: [(d) => { d.qualifyStandingType = 5; }, () => pick(lists("eventRules", "qualifyStandingType")[0], "Average lap"), (d) => { d.qualifyStandingType = 2; }],
  entrylist: [(d) => { d.entries[1].forcedCarModel = 95; }, () => pick(lists("entrylist", "car")[1], "Ferrari 296 GT3"), (d) => { d.entries[1].forcedCarModel = 32; }],
  bop: [(d) => { d.entries[0].track = "new_track"; d.entries[0].carModel = 95; }, () => pick(lists("bop", "car")[0], "Ford Mustang GT3"), (d) => { d.entries[0].carModel = 36; }],
};
for (const [tab, [change, pickInForm, changed]] of Object.entries(CASES)) {
  await open(tab);
  const want = cfg(tab); change(want);
  view(tab, "Advanced JSON"); text(tab).value = JSON.stringify(want);
  await save(tab);
  t(`F1 ${tab}: JSON save`, [], diff(want, cfg(tab)));
  view(tab, "Form"); await save(tab);
  t(`F1 ${tab}: a form save does not undo it`, [], diff(want, cfg(tab)));
  pickInForm(); changed(want); await save(tab);
  t(`F2 ${tab}: form save`, [], diff(want, cfg(tab)));
  view(tab, "Advanced JSON");
  t(`F2 ${tab}: the JSON text shows it`, [], diff(want, JSON.parse(text(tab).value)));
  await save(tab);
  t(`F2 ${tab}: a JSON save does not undo it`, [], diff(want, cfg(tab)));
}
await open("event");
view("event", "Advanced JSON");
const less = cfg("event"); delete less.cloudLevel; delete less.futureKey;
text("event").value = JSON.stringify(less); confirms.length = 0; await save("event");
t("F3 removing settings asks first", [1, true], [confirms.length, /cloudLevel, futureKey|futureKey, cloudLevel/.test(confirms[0] || "")]);
view("event", "Form");
t("F3 the form shows (not set)", "(not set)", shown(lists("event", "cloudLevel")[0]));
await save("event");
t("F3 a form save does not bring them back", [], diff(less, cfg("event")));
t("F4 the form is there once", [1, 1], [body("event").querySelectorAll(".form-grid").length, document.querySelectorAll("#sessions-table").length]);

const file = cfg("event"), puts = () => requests.filter((r) => r.startsWith("PUT")).length;
view("event", "Advanced JSON");
text("event").value = JSON.stringify({ ...file, track: 7 }); const state = await save("event"), said = dialog();
t("F5 refused JSON save: text kept, file unchanged", ["⚠ not saved", true, 7, []], [state, said.includes("track: must be text"), JSON.parse(text("event").value).track, diff(file, cfg("event"))]);
view("event", "Form");
const carried = shown(lists("event", "track")[0]), again = await save("event"); dialog();
t("F5 the form takes the text over: a form save is refused too", ["7 (Custom Value)", "⚠ not saved", []], [carried, again, diff(file, cfg("event"))]);
view("event", "Advanced JSON"); text("event").value = '{"track": }'; const n = puts(); await save("event");
t("F6 invalid JSON is not sent", [n, []], [puts(), diff(file, cfg("event"))]);

// Presets, through the cards on the Presets tab.
const apply = async (label) => {
  await open("presets");
  const card = body("presets").querySelectorAll(".preset-card").find((c) => c.querySelector("strong").textContent === label);
  button(card, "Apply").click(); await settle();
  button(document.querySelector("dialog"), "No, Apply Only").click(); await settle();
};
await open("event"); pick(lists("event", "track")[0], "Zolder"); // not saved, so applying drops it
await apply("Unlisted");
const applied = Object.fromEntries(["settings", "event", "entrylist", "bop"].map((k) => [k, cfg(k)]));
t("F7 unlisted values applied as they are", ["GT5", "other_track", 0.25, 98, 0, "spa_2021", 97], [applied.settings.carGroup, applied.event.track, applied.event.cloudLevel,
  applied.entrylist.entries[0].forcedCarModel, applied.entrylist.entries[0].drivers[0].driverCategory, applied.bop.entries[0].track, applied.bop.entries[0].carModel]);
const go = async (tab) => { showTab(tab); await settle(); }; // like a click in the menu: no page reload
await go("event");
t("F7 the open page shows them", ["other_track (Custom Value)", "0.25 (Custom Value)"], ["track", "cloudLevel"].map((k) => shown(lists("event", k)[0])));
for (const k of Object.keys(applied)) { await go(k); await save(k); }
t("F7 and forms keep them", [], Object.keys(applied).flatMap((k) => diff(applied[k], cfg(k), k)));
await apply("Listed"); await go("event");
t("F8 after a preset with listed values no extra option is left", ["Spa", "Light Clouds", false], [shown(lists("event", "track")[0]), shown(lists("event", "cloudLevel")[0]),
  ["track", "cloudLevel"].some((k) => labels(lists("event", k)[0]).some((l) => /Custom Value/.test(l)))]);
JS
```

Switching views carries unsaved changes to the other view ([issue #43](https://github.com/Crooked-One/matts-acc-manager/issues/43)). Only a view the user changed is carried over: the form normalises what it writes, so looking at the text must not change it, and looking at the form must not rebuild it.

```sh
python3 docs/qa_server.py reset track_car_lists && . .qa/env.sh
node docs/qa_page.js <<'JS'
const body = (tab) => document.querySelector("#body-" + tab);
const view = (tab, name) => button(body(tab), name).click();
const area = (tab) => body(tab).querySelector("textarea");
const inJson = (tab) => !area(tab).parentNode.classList.contains("hidden");
const retype = (tab, change) => { const d = JSON.parse(area(tab).value); change(d); area(tab).value = JSON.stringify(d); };
const puts = () => requests.filter((r) => r.startsWith("PUT")).length;
const toastText = () => document.querySelector("#toast").textContent;

// For each tab: a list to change in the form, and a change made in the text that the list shows.
const CASES = {
  event: { list: () => lists("event", "track")[0], pick: "Zolder", picked: (d) => d.track, value: "zolder",
    type: (d) => { d.track = "monza"; }, typed: "Monza" },
  entrylist: { list: () => lists("entrylist", "car")[1], pick: "Ferrari 296 GT3", picked: (d) => d.entries[1].forcedCarModel, value: 32,
    type: (d) => { d.entries[1].forcedCarModel = 36; }, typed: "Ford Mustang GT3" },
  bop: { list: () => lists("bop", "car")[0], pick: "Ford Mustang GT3", picked: (d) => d.entries[0].carModel, value: 36,
    type: (d) => { d.entries[0].carModel = 32; }, typed: "Ferrari 296 GT3" },
};
for (const [tab, c] of Object.entries(CASES)) {
  await open(tab);
  const loaded = area(tab).value, list = c.list();
  view(tab, "Advanced JSON"); const first = area(tab).value; view(tab, "Form"); view(tab, "Advanced JSON");
  t(`F9 ${tab}: looking at the text changes nothing`, [true, true, true], [first === loaded, area(tab).value === loaded, c.list() === list]);
  const compact = JSON.stringify(JSON.parse(loaded));
  area(tab).value = compact; view(tab, "Form"); view(tab, "Advanced JSON");
  t(`F9 ${tab}: an untouched form leaves typed text byte for byte`, compact, area(tab).value);

  await open(tab);
  pick(c.list(), c.pick); view(tab, "Advanced JSON");
  const now = JSON.parse(area(tab).value);
  t(`F10 ${tab}: the text shows the unsaved form change`, [c.value, true], [c.picked(now), area(tab).value === JSON.stringify(now, null, 2)]);
  retype(tab, (d) => { d.futureText = 1; }); await save(tab);
  t(`F10 ${tab}: a JSON save keeps the form change`, [c.value, 1], [c.picked(cfg(tab)), cfg(tab).futureText]);

  await open(tab);
  view(tab, "Advanced JSON"); retype(tab, c.type); view(tab, "Form");
  t(`F11 ${tab}: the form shows the unsaved text`, [c.typed, false], [shown(c.list()), inJson(tab)]);
  pick(c.list(), c.pick); view(tab, "Advanced JSON");
  t(`F11 ${tab}: and back, after a change in the form`, c.value, c.picked(JSON.parse(area(tab).value)));
  retype(tab, c.type); view(tab, "Form");
  t(`F11 ${tab}: and once more`, c.typed, shown(c.list()));
  const want = cfg(tab); c.type(want); await save(tab);
  t(`F11 ${tab}: a form save writes what is shown`, c.picked(want), c.picked(cfg(tab)));
  view(tab, "Advanced JSON");
  t(`F11 ${tab}: after the save the text is what was saved`, [], diff(cfg(tab), JSON.parse(area(tab).value)));
}

// The button of the view on screen does nothing.
await open("event");
pick(lists("event", "track")[0], "Zolder"); const list = lists("event", "track")[0]; view("event", "Form");
t("F12 Form while in Form", [true, "Zolder"], [lists("event", "track")[0] === list, shown(lists("event", "track")[0])]);
view("event", "Advanced JSON"); area("event").value = "{ typed"; view("event", "Advanced JSON");
t("F12 Advanced JSON while in Advanced JSON", ["{ typed", true], [area("event").value, inJson("event")]);

// Text that cannot be carried over.
await open("event");
view("event", "Advanced JSON");
const form = lists("event", "track")[0], before = shown(form), n = puts();
const broken = '{\n  "track": "monza",,\n  "x": 1\n}';
area("event").value = broken; view("event", "Form");
t("F13 invalid JSON: stays in the text, nothing lost", [true, broken, true, before], [inJson("event"), area("event").value, lists("event", "track")[0] === form, shown(form)]);
t("F13 and says why, with the bad line selected", [true, '  "track": "monza",,'], [/^Invalid JSON: ./.test(toastText()), broken.slice(area("event").selectionStart, area("event").selectionEnd)]);
for (const other of ["null", "[1]", "5", '"spa"', "true"]) {
  document.querySelector("#toast").textContent = "";
  area("event").value = other; view("event", "Form");
  t(`F13 ${other} is not an object: stays in the text`, [true, other, true, true], [inJson("event"), area("event").value, lists("event", "track")[0] === form, /object/.test(toastText())]);
}
t("F13 nothing was sent", n, puts());

// A refused save keeps the edits, and switching still carries them.
await open("event");
const file = cfg("event"), hour = () => document.querySelector("#sessions-table").querySelector('[data-role="hour"]');
hour().value = "99"; const state = await save("event"); dialog();
view("event", "Advanced JSON");
t("F15 refused form save, then the text", ["⚠ not saved", 99, []], [state, JSON.parse(area("event").value).sessions[0].hourOfDay, diff(file, cfg("event"))]);
retype("event", (d) => { d.track = 7; }); const state2 = await save("event"); dialog();
view("event", "Form");
t("F15 refused JSON save, then the form", ["⚠ not saved", "7 (Custom Value)", "99", []], [state2, shown(lists("event", "track")[0]), hour().value, diff(file, cfg("event"))]);
pick(lists("event", "track")[0], "Spa"); hour().value = "12";
t("F15 and the corrected form saves", ["saved ✓", "spa", 12], [await save("event"), cfg("event").track, cfg("event").sessions[0].hourOfDay]);
JS
python3 docs/qa_server.py reset track_car_lists && . .qa/env.sh
node docs/qa_page.js <<'JS'
const body = () => document.querySelector("#body-event");
const view = (name) => button(body(), name).click();
const area = () => body().querySelector("textarea");
const retype = (change) => { const d = JSON.parse(area().value); change(d); area().value = JSON.stringify(d); };
const puts = () => requests.filter((r) => r.startsWith("PUT")).length;
const names = () => confirms.map((q) => (/: (.*)\. Save anyway\?$/.exec(q)?.[1] || q).split(", ").sort().join(" "));
const field = (k) => body().querySelector(`[data-key="${k}"]`);
const without = (...keys) => (d) => { for (const k of keys) delete d[k]; };

await open("event");
const file = cfg("event"), n = puts();
t("F14 the test data has the settings used here", [true, true, true], ["cloudLevel", "futureKey", "ambientTemp"].map((k) => k in file));
view("Advanced JSON"); retype(without("cloudLevel", "futureKey")); view("Form");
view("Advanced JSON"); view("Form"); // there and back again, with nothing changed
window.confirmAnswer = false; confirms.length = 0; await save("event");
t("F14 a form save asks about settings deleted in the text", ["cloudLevel futureKey"], names());
t("F14 answering no sends nothing", [n, []], [puts(), diff(file, cfg("event"))]);
field("ambientTemp").value = "21"; view("Advanced JSON");
retype((d) => { d.rain = 0.1; }); view("Form"); confirms.length = 0; await save("event");
t("F14 still asked after more switching with changes", ["cloudLevel futureKey"], names());
window.confirmAnswer = true; confirms.length = 0;
const state = await save("event");
t("F14 answering yes saves without them", [1, "saved ✓", false, false, 21], [confirms.length, state, "cloudLevel" in cfg("event"), "futureKey" in cfg("event"), cfg("event").ambientTemp]);
confirms.length = 0; await save("event");
t("F14 not asked again after the save", [], confirms);

setCfg("event", file); await open("event");
field("ambientTemp").value = ""; confirms.length = 0; await save("event");
t("F14 a field emptied in the form: no question", [[], false], [confirms, "ambientTemp" in cfg("event")]);

setCfg("event", file); await open("event");
field("ambientTemp").value = ""; view("Advanced JSON"); retype((d) => { d.rain = 0.1; }); view("Form");
confirms.length = 0; await save("event");
t("F14 emptied in the form, then switched both ways: no question", [[], false, 0.1], [confirms, "ambientTemp" in cfg("event"), cfg("event").rain]);

setCfg("event", file); await open("event");
field("ambientTemp").value = ""; view("Advanced JSON"); retype(without("futureKey")); view("Form");
window.confirmAnswer = false; confirms.length = 0; await save("event");
t("F14 one emptied, one deleted in the text: asks about the deleted one only", ["futureKey"], names());
view("Advanced JSON"); retype((d) => { d.futureKey = file.futureKey; }); view("Form");
window.confirmAnswer = true; confirms.length = 0; await save("event");
t("F14 put back in the text: no question", [[], file.futureKey], [confirms, cfg("event").futureKey]);

setCfg("event", file); await open("event");
view("Advanced JSON"); retype(without("cloudLevel")); view("Form");
pick(lists("event", "cloudLevel")[0], lists("event", "cloudLevel")[0].options[1].textContent);
confirms.length = 0; await save("event");
t("F14 deleted in the text, then set in the form: no question", [[], true], [confirms, "cloudLevel" in cfg("event")]);
JS
```

A form save never drops or replaces a value its field cannot show ([issue #8](https://github.com/Crooked-One/matts-acc-manager/issues/8)), and asks about settings that were deleted in the text even when the form fills them in again ([issue #44](https://github.com/Crooked-One/matts-acc-manager/issues/44)).

```sh
python3 docs/qa_server.py reset track_car_lists && . .qa/env.sh
node docs/qa_page.js <<'JS'
const body = (tab) => document.querySelector("#body-" + tab);
const view = (tab, name) => button(body(tab), name).click();
const area = (tab) => body(tab).querySelector("textarea");
const inJson = (tab) => !area(tab).parentNode.classList.contains("hidden");
const retype = (tab, change) => { const d = JSON.parse(area(tab).value); change(d); area(tab).value = JSON.stringify(d); };
const field = (tab, k) => body(tab).querySelector(`[data-key="${k}"]`);
const tick = (box, on) => { box.checked = on; box.dispatchEvent({ type: "input", bubbles: true }); };
const puts = () => requests.filter((r) => r.startsWith("PUT")).length;
const files = Object.fromEntries(["event", "configuration", "eventRules", "entrylist"].map((n) => [n, cfg(n)]));
const fresh = async (tab, change = () => {}) => { const d = structuredClone(files[tab]); change(d); setCfg(tab, d); await open(tab); confirms.length = 0; return d; };
const structuredClone = (v) => JSON.parse(JSON.stringify(v));

// F16: values that a field cannot show.
for (const bad of ["hot", "", true, [5], { a: 1 }]) {
  const file = await fresh("event", (d) => { d.ambientTemp = bad; });
  const state = await save("event"), said = dialog();
  t(`F16 number holding ${JSON.stringify(bad)}: refused and named`, ["⚠ not saved", true, []], [state, said.includes("ambientTemp"), diff(file, cfg("event"))]);
}
edit(field("event", "ambientTemp"), "21");
t("F16 a typed number replaces it", ["", 21], [await save("event"), cfg("event").ambientTemp]);
await fresh("event", (d) => { d.ambientTemp = "hot"; });
edit(field("event", "ambientTemp"), "2"); edit(field("event", "ambientTemp"), "");
// A tab that opened with a warning is loaded again after a save, so "saved ✓" is gone.
t("F16 typed and emptied again: removed", ["", false], [await save("event"), "ambientTemp" in cfg("event")]);
await fresh("event", (d) => { d.ambientTemp = "24"; });
t("F16 a number stored as text is still corrected", ["", 24], [await save("event"), cfg("event").ambientTemp]);
await fresh("event", (d) => { d.metaData = { a: 1 }; });
const metaState = await save("event"), metaSaid = dialog();
t("F16 text setting holding an object: refused and named", ["⚠ not saved", true, { a: 1 }], [metaState, metaSaid.includes("metaData"), cfg("event").metaData]);

for (const bad of ["1", 2, "yes", []]) {
  const file = await fresh("configuration", (d) => { d.registerToLobby = bad; });
  const state = await save("configuration"), said = dialog();
  t(`F16 tick box holding ${JSON.stringify(bad)}: refused and named`, ["⚠ not saved", true, []], [state, said.includes("registerToLobby"), diff(file, cfg("configuration"))]);
}
tick(field("configuration", "registerToLobby"), true);
t("F16 ticked: saved as 1", ["", 1], [await save("configuration"), cfg("configuration").registerToLobby]);
await fresh("configuration", (d) => { d.registerToLobby = "1"; });
tick(field("configuration", "registerToLobby"), true); tick(field("configuration", "registerToLobby"), false);
t("F16 ticked and cleared: saved as 0", ["", 0], [await save("configuration"), cfg("configuration").registerToLobby]);
await fresh("configuration", (d) => { d.registerToLobby = true; d.lanDiscovery = null; });
t("F16 true and null still save as 1 and 0", ["", 1, 0], [await save("configuration"), cfg("configuration").registerToLobby, cfg("configuration").lanDiscovery]);
await fresh("entrylist", (d) => { d.forceEntryList = "1"; });
const forceState = await save("entrylist"), forceSaid = dialog();
t("F16 Force Entry List holding text: refused and named", ["⚠ not saved", true, "1"], [forceState, forceSaid.includes("forceEntryList"), cfg("entrylist").forceEntryList]);

await fresh("configuration");
view("configuration", "Advanced JSON"); retype("configuration", (d) => { d.registerToLobby = "1"; d.maxConnections = "abc"; }); view("configuration", "Form");
const carriedState = await save("configuration"), carriedSaid = dialog();
t("F16 typed in Advanced JSON, saved in the form: both named", ["⚠ not saved", true, true, []],
  [carriedState, carriedSaid.includes("registerToLobby"), carriedSaid.includes("maxConnections"), diff(files.configuration, cfg("configuration"))]);

// F17: input that is no number. The browser reports such a field as empty.
const digits = "9".repeat(320);
await fresh("event");
let n = puts();
edit(field("event", "ambientTemp"), "1e"); edit(body("event").querySelectorAll('[data-role="hour"]')[1], digits);
const badState = await save("event"), badSaid = dialog();
t("F17 not sent, and every such field is named", ["⚠ not saved", n, true, true], [badState, puts(), badSaid.includes("ambientTemp"), badSaid.includes("Session 2 › hourOfDay")]);
view("event", "Advanced JSON"); const switchSaid = dialog();
t("F17 switching to Advanced JSON is refused too", [false, true], [inJson("event"), switchSaid.includes("ambientTemp")]);
edit(field("event", "ambientTemp"), "20"); edit(body("event").querySelectorAll('[data-role="hour"]')[1], "12");
t("F17 corrected: saved", ["saved ✓", 20, 12], [await save("event"), cfg("event").ambientTemp, cfg("event").sessions[1].hourOfDay]);
await fresh("entrylist");
edit(body("entrylist").querySelectorAll('[data-role="raceNumber"]')[1], digits); await save("entrylist");
t("F17 race number of an entry", [true, []], [dialog().includes("Entry 2 › raceNumber"), diff(files.entrylist, cfg("entrylist"))]);

// F18: deleted in the text, filled in again by the form.
const without = (...keys) => (d) => { for (const k of keys) delete d[k]; };
await fresh("entrylist", (d) => { d.forceEntryList = 1; });
view("entrylist", "Advanced JSON"); retype("entrylist", without("entries", "forceEntryList")); view("entrylist", "Form");
n = puts(); window.confirmAnswer = false; await save("entrylist");
t("F18 entries and a tick box: asks, and no sends nothing", [1, true, true, n], [confirms.length, /\bentries\b/.test(confirms[0]), /forceEntryList/.test(confirms[0]), puts()]);
tick(document.querySelector("#forceEntryList"), true); confirms.length = 0; await save("entrylist");
t("F18 set again in the form: no longer named", [true, false], [/\bentries\b/.test(confirms[0]), /forceEntryList/.test(confirms[0])]);
view("entrylist", "Advanced JSON"); confirms.length = 0; await save("entrylist");
t("F18 the filled-in text asks as well", [1, true], [confirms.length, /\bentries\b/.test(confirms[0])]);
retype("entrylist", (d) => { d.futureText = 1; }); view("entrylist", "Form"); confirms.length = 0; await save("entrylist");
t("F18 still asked after more switching with changes", [1, true], [confirms.length, /\bentries\b/.test(confirms[0])]);
window.confirmAnswer = true; confirms.length = 0;
t("F18 yes saves", ["saved ✓", []], [await save("entrylist"), cfg("entrylist").entries]);
confirms.length = 0; await save("entrylist");
t("F18 not asked again after the save", [], confirms);

await fresh("entrylist");
view("entrylist", "Advanced JSON"); retype("entrylist", without("entries")); view("entrylist", "Form");
view("entrylist", "Advanced JSON"); retype("entrylist", (d) => { d.entries = files.entrylist.entries; }); view("entrylist", "Form"); await save("entrylist");
t("F18 put back in the text: no question", [[], []], [confirms, diff(files.entrylist.entries, cfg("entrylist").entries)]);

window.confirmAnswer = false;
await fresh("configuration", (d) => { d.registerToLobby = 1; });
view("configuration", "Advanced JSON"); retype("configuration", without("registerToLobby", "udpPort")); view("configuration", "Form"); await save("configuration");
t("F18 a removed and a filled-in setting: one question names both", [1, true, true], [confirms.length, /udpPort/.test(confirms[0]), /registerToLobby/.test(confirms[0])]);
await fresh("event");
view("event", "Advanced JSON"); retype("event", without("sessions", "metaData")); view("event", "Form"); await save("event");
t("F18 sessions", [1, true], [confirms.length, /sessions/.test(confirms[0])]);
await fresh("eventRules", (d) => { d.isRefuellingTimeFixed = false; });
view("eventRules", "Advanced JSON"); retype("eventRules", without("isRefuellingTimeFixed")); view("eventRules", "Form"); await save("eventRules");
t("F18 filled in with the value the file has: nothing to ask", [[], 0], [confirms, cfg("eventRules").isRefuellingTimeFixed]);
JS
```

### G. Dashboard

```sh
python3 docs/qa_server.py reset track_car_lists && . .qa/env.sh
node docs/qa_page.js <<'JS'
const rows = () => document.querySelectorAll("#clients-list .client-row").map((r) => r.children.map((c) => c.textContent));
const cars = () => rows().map((r) => r.slice(1).filter((c) => !c.startsWith("#") && !DRIVER_CATEGORIES.some(([, l]) => l === c)).join());
await open("dashboard"); await loadDashboard(); await settle();
t("G1 one row per driver, with race numbers", ["Driver1 Test #1", "Driver2 Test #2", "Driver3 Test #3", "Driver4 Test #4", "Driver5 Test #4", "Driver6 Test #5"],
  rows().map((r) => `${r[0]} ${r.find((c) => c.startsWith("#"))}`));
t("G1 unlisted car shown, any and absent left out", ["Car 99 (Custom Value)", "Ford Mustang GT3", "", "", "", "Porsche 991 GT3 R"], cars());
const cards = document.querySelector("#live-cards");
t("G2 track and car group as they are", [true, true], [/<img src=x/i.test(cards.textContent), cards.textContent.includes("LMP")]);
t("G2 HTML is only text", [0, "undefined"], [document.querySelectorAll("img").length, typeof window.PWN]);
JS
python3 - <<'PY'
import json, pathlib
entries = [{"forcedCarModel": v, "drivers": [{"playerID": "S1", "firstName": str(i)}]}
           for i, v in enumerate(["3", None, 99, 80, -1, 0, "<img src=x onerror=window.PWN=1>"])]
pathlib.Path(".qa/data/cfg/current/entrylist.txt").write_bytes(("\ufeff" + json.dumps({"entries": entries})).encode("utf-16-le"))
PY
node docs/qa_page.js <<'JS'
await loadDashboard(); await settle();
t("G3 numbers as text, null and HTML as the car", ["Audi R8 LMS", "", "Car 99 (Custom Value)", "Audi R8 LMS GT2", "", "Porsche 991 GT3 R", ""],
  document.querySelectorAll("#clients-list .client-row").map((r) => r.children.slice(1).map((c) => c.textContent).join()));
t("G3 HTML is only text", 0, document.querySelectorAll("img").length);
JS
```

### H. File problems and other tabs (issue #3) still work

These also pass on the app without the feature. They guard the code around the form that the design moves.

```sh
python3 docs/qa_server.py reset track_car_lists && . .qa/env.sh
node docs/qa_page.js <<'JS'
const body = (tab) => document.querySelector("#body-" + tab);
setCfg("bop", '{"entries": [\n  {"track": "spa" "carModel": 3}\n]}');
await open("bop");
const ta = body("bop").querySelector("textarea");
t("H1 unreadable file: warning, text, no form", [true, true, true, 0], [body("bop").textContent.includes("bop.json is not valid JSON"), ta.value.includes('"spa" "carModel"'), !!button(body("bop"), "Form").disabled, body("bop").querySelectorAll("select").length]);
ta.value = ta.value.replace('"spa" ', '"spa", ');
await save("bop"); await settle();
t("H1 after the repair the form is there", ["Spa", "Audi R8 LMS", false], [shown(lists("bop", "track")[0]), shown(lists("bop", "car")[0]), body("bop").textContent.includes("not valid JSON")]);

setCfg("event", { ...cfg("event"), track: "spa", ambientTemp: "hot" });
await open("event");
t("H2 wrong value: warning above the form", true, body("event").querySelector(".repair-warning").textContent.includes("ambientTemp: must be a number"));
body("event").querySelector('[data-key="ambientTemp"]').value = 20;
await save("event"); await settle();
t("H2 saving the fix removes the warning", [null, 20], [body("event").querySelector(".repair-warning"), cfg("event").ambientTemp]);

for (const tab of ["configuration", "assistRules"]) {
  const before = cfg(tab); await open(tab); const state = await save(tab);
  t(`H3 ${tab} without lists saves`, ["saved ✓", []], [state, diff(before, cfg(tab)).filter((d) => !/undefined -> 0$/.test(d))]);
}
const network = cfg("configuration");
await open("configuration"); button(body("configuration"), "Advanced JSON").click();
confirmAnswer = false;
body("configuration").querySelector("textarea").value = JSON.stringify({ udpPort: 9500 });
await save("configuration");
t("H4 Cancel on the question saves nothing", [true, []], [confirms.at(-1).includes("maxConnections"), diff(network, cfg("configuration"))]);
JS
```

### I. A save that takes a while (§5.3)

The answer to a save is held back, and the page is used in the meantime. Typing must be refused or kept, never accepted and then replaced. I1 to I4 and I6 each fail without the lock. I5 guards that every way a save can end leaves the page usable, and I7 that a preset applied meanwhile is shown.

```sh
python3 docs/qa_server.py reset track_car_lists && . .qa/env.sh
node docs/qa_page.js <<'JS'
const body = () => document.querySelector("#body-event");
const view = (name) => button(body(), name).click();
const area = () => body().querySelector("textarea");
const field = (key) => body().querySelector(`[data-key="${key}"]`);
const press = () => body().querySelector(".save-bar button").click();
const state = () => body().querySelector(".save-bar .muted").textContent;
const puts = () => requests.filter((r) => r.startsWith("PUT")).length;
const spa = { ...cfg("event"), track: "spa", ambientTemp: 20, rain: 0 };
const start = async (value = spa) => { setCfg("event", value); await open("event"); };
/* What the file, the form and the text say. All three must agree after a save. */
const all = (key) => [cfg("event")[key], key === "track" ? pickedValue(field(key)) : Number(field(key).value), JSON.parse(area().value)[key]];
/* Type during a save, then let it finish. True when the typing was refused or is still there. */
const typeDuring = async (release, get, value) => {
  const accepted = edit(get(), value);
  release(); await settle();
  return !accepted || get()?.value === value;
};

// I1, I2: typing in the other view during a save.
await start(); pick(field("track"), "Zolder");
let release = hold(); press(); await settle();
t("I1 the save is still running", ["zolder", "saving…"], [cfg("event").track, state()]);
view("Advanced JSON");
t("I1 form save: text typed meanwhile is not replaced", true, await typeDuring(release, area, area().value.replace('"ambientTemp": 20', '"ambientTemp": 33')));
t("I1 file, form and text agree", ["zolder", "zolder", "zolder"], all("track"));

await start(); view("Advanced JSON"); area().value = JSON.stringify({ ...spa, track: "zolder" });
release = hold(); press(); await settle(); view("Form");
t("I2 JSON save: a field changed meanwhile is not replaced", true, await typeDuring(release, () => field("ambientTemp"), "33"));
t("I2 file, form and text agree", ["zolder", "zolder", "zolder"], all("track"));

// I3: a second save from the other view.
await start(); view("Advanced JSON"); area().value = JSON.stringify({ ...spa, track: "zolder" });
let n = puts();
release = hold(); press(); await settle(); view("Form"); press(); await settle(); release(); await settle();
t("I3 Save in the other view meanwhile: file, form and text agree", ["zolder", "zolder", "zolder"], all("track"));
t("I3 only one save was sent", 1, puts() - n);

// I4: a save that clears a warning reloads the tab, also the view on screen.
await start({ ...spa, ambientTemp: "hot" }); field("ambientTemp").value = 21;
release = hold(); press(); await settle();
t("I4 wrong value fixed: a field changed meanwhile is not replaced", true, await typeDuring(release, () => field("rain"), "0.5"));
t("I4 the warning is gone", null, body().querySelector(".repair-warning"));
await start("not json"); area().value = JSON.stringify(spa);
release = hold(); press(); await settle(); showTab("dashboard"); showTab("event"); await settle();
t("I4 unreadable file, tab left and opened again: typing meanwhile is not replaced", true, await typeDuring(release, () => field("rain") || area(), "0.5"));
t("I4 the form is there", ["spa", false], [pickedValue(field("track")), !!button(body(), "Form").disabled]);

// I5: every way a save can end. Afterwards typing, both view buttons and Save work.
const usable = async (id) => {
  const got = [];
  view("Form"); got.push(edit(field("ambientTemp"), "25"));
  view("Advanced JSON"); got.push(edit(area(), JSON.stringify({ ...spa, ambientTemp: 26 })));
  const before = puts(); press(); await settle();
  got.push(puts() - before, cfg("event").ambientTemp, state());
  t(`I5 ${id}: the page works again`, [true, true, 1, 26, "saved ✓"], got);
};
await start(); await save("event"); await usable("saved");
await start(); view("Advanced JSON"); area().value = JSON.stringify({ ...spa, track: 7 });
t("I5 refused", ["⚠ not saved", true], [await save("event"), dialog().includes("track: must be text")]); await usable("refused");
await start(); offline = true; const failed = await save("event"); offline = false;
t("I5 network error", "⚠ Failed to fetch", failed); await usable("network error");
await start(); view("Advanced JSON"); const less = { ...spa }; delete less.rain; area().value = JSON.stringify(less);
confirmAnswer = false; n = puts(); await save("event"); confirmAnswer = true;
t("I5 Cancel on the question", [0, true, JSON.stringify(less)], [puts() - n, (confirms.at(-1) || "").includes("rain"), area().value]); await usable("Cancel");
await start(); view("Advanced JSON"); area().value = "{"; await save("event");
t("I5 invalid JSON: the text can be repaired", true, edit(area(), JSON.stringify(spa))); // Form stays off until then (F13)
await usable("invalid JSON");
await start({ ...spa, ambientTemp: "hot" }); field("ambientTemp").value = 21; await save("event"); await usable("tab reloaded");

// I6: a refused repair, with the tab left and opened again during the save.
await start("not json"); const wrong = JSON.stringify({ ...spa, track: 7 }); area().value = wrong;
release = hold(); press(); await settle(); showTab("dashboard"); showTab("event"); await settle(); release(); await settle();
t("I6 refused repair: the text is still there", [true, wrong], [dialog().includes("still in the editor"), area().value]);
t("I6 Form stays off until the file is repaired", [true, true], [!!button(body(), "Form").disabled, edit(area(), JSON.stringify(spa))]);

// I7: another tab applies a preset during the save. The live file wins, not what was sent.
await start(); pick(field("track"), "Zolder");
release = hold(); press(); await settle();
showTab("presets"); setCfg("event", { ...spa, track: "monza" }); reloadConfigTabs(); showTab("event"); await settle();
release(); await settle();
t("I7 file, form and text agree", ["monza", "monza", "monza"], all("track"));
JS
```

## 4. Browser tests

The command line already covers what the forms read and write. This section confirms the central check in a real browser and covers what only a browser shows. Run `python3 docs/qa_server.py reset track_car_lists` first, open `http://127.0.0.1:8390/`, sign in, and keep the Browser pane visible.

| ID | Do this | Expected |
| --- | --- | --- |
| W1 | Run `rm -rf .qa/before && cp -R .qa/data/cfg .qa/before`, reload the page, run snippet 1 in it, then the comparison below | The snippet returns `saved ✓` five times and `PWN: "undefined"`. Five PASS lines. |
| W2 | Balance of Performance: set the car list of the first row to Ford Mustang GT3 with `form_input`, click Save | `GET /api/config/bop` has `carModel` 36 in the first entry, as a number |
| W3 | Set the same list to `99 (Custom Value)`, which is its last option, and click Save | 99 is back in the first entry, as a number |
| W4 | Read the options of the car lists in the Entry List (page structure or `select.options`) | "Any (driver chooses)" is first in each. `99 (Custom Value)` is last and selected on the first card, and on no other card. |
| W5 | Race Weekend, Advanced JSON: set `"track": "new_track"`, Save, click **Form** | The Track list shows `new_track (Custom Value)`. Its options no longer include the HTML text. |
| W6 | Race Weekend, Advanced JSON: delete the `track` line and Save. Accept the question. | Dialog "Not saved" with "Race Weekend — track: is missing…". The text stays in the editor. The file still has a track. |
| W7 | Dashboard | Driver1 has the chip "Car 99 (Custom Value)", Driver2 "Ford Mustang GT3", Driver3 no car. The Track card shows the HTML as text. (A long word can stick out of the card a little. That is an existing flaw.) |
| W8 | 375 px wide (`resize_window`, preset mobile, then reload): run snippet 2 | `sideways` is false for every tab, and every table is 520 wide, except the driver tables of the Entry List, which are wider than 900 and scroll in their own box (changed by issue #16). These are the fixed minimums in the CSS: a phone scrolls the table sideways, as before, and long names must not make it wider. In table cells the end of a long name is cut off (§6). Reset the size afterwards. |
| W9 | Read the console messages | No errors, apart from the 422 of W6 |
| W10 | Run snippet 3, which delays the answers to saves by 6 seconds. Race Weekend: pick another track, Save, and at once click **Advanced JSON**, then the Ambient Temperature field, and type. After "saved ✓" do the same again. | During the save nothing reacts and nothing is typed, and other tabs still open. Afterwards the button and the field work, and both views show the new track. |
| W11 | Race Weekend, Advanced JSON: set `"track": 7`, move to Save with Tab, press Enter. In the dialog press Escape. Set a valid track and save again. | Dialog "Not saved". After Escape the text is still there and the focus is on Save. The second save works. Reload the page afterwards. |

Snippet 1:

```js
window.qaWait = (ms) => new Promise((r) => setTimeout(r, ms));
const said = {};
for (const id of ["settings", "event", "eventRules", "entrylist", "bop"]) {
  showTab(id);
  while (!document.querySelector(`#body-${id} .save-bar`)) await qaWait(50);
  document.querySelector(`#body-${id} .save-bar button`).click();
  const state = document.querySelector(`#body-${id} .save-bar .muted`);
  for (let i = 0; i < 100 && /^(saving…)?$/.test(state.textContent); i++) await qaWait(50);
  said[id] = state.textContent;
}
({ said, PWN: typeof window.PWN, images: document.querySelectorAll("#main img").length })
```

Comparison for W1 (for the prototype, run it in `.qa/proto`):

```bash
. .qa/env.sh; for n in settings event eventRules entrylist bop; do t "W1 $n" "$(python3 -c 'import json,sys; print(json.dumps(json.loads(open(sys.argv[1],"rb").read().decode("utf-16")),sort_keys=True))' .qa/before/$n.json)" "$(python3 -c 'import json,sys; print(json.dumps(json.loads(open(sys.argv[1],"rb").read().decode("utf-16")),sort_keys=True))' .qa/data/cfg/$n.json)"; done
```

Snippet 2:

```js
const seen = [];
for (const id of ["dashboard", "settings", "event", "eventRules", "entrylist", "bop"]) {
  showTab(id);
  await new Promise((r) => setTimeout(r, 700));
  const page = document.documentElement;
  seen.push({ id, sideways: page.scrollWidth > page.clientWidth, tables: [...document.querySelectorAll(`#tab-${id} table`)].map((t) => t.offsetWidth) });
}
seen
```

Snippet 3:

```js
const f = window.fetch;
window.fetch = async (u, o) => { const r = await f(u, o); if (o?.method === "PUT") await new Promise((d) => setTimeout(d, 6000)); return r; };
"slow"
```

## 5. What this plan cannot cover

- **A real ACC server:** that it accepts every listed track and car, `red_bull_ring` above all, which the handbook does not name. §3.2 says how to check the ID in the server's log.
- **The lists themselves:** the checks compare the app with the design's tables. They cannot show that the tables match the game.
- **The open list** as the system draws it, Safari, Firefox and real phones.
- **qa_page.js is an imitation.** It has no layout, focus or keyboard. W1 repeats the central check in a real browser for that reason.
- **Two people or tabs saving at the same time.** The last save wins, as before.

## 6. Report

Write `.qa/report.md` and summarise it in your reply: the commit tested, PASS / FAIL / NOT RUN per ID, steps and evidence for each failure, and a verdict. Blockers are any difference in C1, C3 or W1, any failure in D or F, HTML that runs, and a failure in the two other plans. Then run `python3 docs/qa_server.py clean`.

**With the changes for issue #5, 2026-12-21:** 201 pass, 0 fail on the prototype of [value-ranges-design.md](value-ranges-design.md). On the app before issue #5 (`1d6ea99`), 152 pass and 49 fail: the new label, and the values that are now refused. Browser tests were not repeated.

**Validation runs for issue #4, 2026-12-21**, on macOS with Node 26, before the changes for issue #5. "Prototype" is the design's code (`qa_run.py proto`), "unchanged app" is `8362c4b`.

| Group | Prototype | Unchanged app: pass / fail | What passes on the unchanged app |
| --- | --- | --- | --- |
| A | 6 pass, 0 fail | 5 / 1 | The unit tests, no other files changed |
| B | 11 pass, 0 fail | 3 / 8 | The design's own tables, and saving |
| C | 21 pass, 0 fail | 8 / 13 | Listed values (C5), HTML as text |
| D | 68 pass, 0 fail | 8 / 60 | Listed values of the seven lists that get no new entries, and the self-check D0 |
| E | 25 pass, 0 fail | 12 / 13 | Starting values of new rows and cards, reload |
| F | 36 pass, 0 fail | 14 / 22 | JSON saves, refusals, applying presets |
| G | 6 pass, 0 fail | 4 / 2 | Drivers, race numbers, HTML as text |
| H | 7 pass, 0 fail | 7 / 0 | All: these guard #3 |
| **Total** | **180 pass, 0 fail** | **61 / 119** | |

- On the unchanged app each value picked that its lists lack also prints a `FAIL pick "…"` line. Those lines are not counted above.
- Browser tests W1 to W9 pass on the prototype in the Browser pane (Chromium). On the unchanged app W1 fails for all five files. There the browser and `qa_page.js` wrote the same bytes.
- Group I, W10 and W11 were added later, for two problems QA found in `097bc18`. There group I gives 16 pass, 7 fail; with the lock 23 pass, 0 fail, which makes 203 checks in this plan. It needs functions that `8362c4b` does not have, so it is not in the table.
- `config-validation-test-plan.md` (115 checks) and `preset-import-export-test-plan.md` (166 checks, groups A to E and G) pass on both. Their browser tests were not run.
- Eleven typical mistakes were put into copies of the prototype one at a time, such as `null` read as 0, a form not rebuilt after a JSON save, or two car numbers swapped. The plan caught each one. With the category numbers of issue #7 corrected instead, everything still passed.
