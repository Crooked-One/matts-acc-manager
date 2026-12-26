# Saving over newer settings: QA test plan

For an AI agent checking an implementation of [stale-save-design.md](stale-save-design.md) (issue [#49](https://github.com/Crooked-One/matts-acc-manager/issues/49)). "§" refers to its sections, "UX" to [stale-save-ux.md](stale-save-ux.md), which has the texts and the requirements UX-1 to UX-20 and R1 to R21.

## 1. Start and stop the test copy

```bash
python3 docs/qa_server.py start ""    # http://127.0.0.1:8390, sign in with admin / admin
python3 docs/qa_server.py stop
```

`restart` loads backend changes. `reset ""` restores the test data. `clean` stops it and deletes `.qa/`.

- Use `127.0.0.1`, not `localhost`, which shares its login cookie with the dev server.
- Report problems; do not fix them. Do not edit app code or `./data`. Do not run `test_auth_flow.py`.
- One agent per checkout at a time, because `.qa/` is shared. Run `clean` when finished.
- Groups B to L need Node 22 or newer and no packages. They run the real `app.js` with [qa_page.js](qa_page.js). Without Node, mark them NOT RUN.

**Test data:** the base data. The checks write their own live files. Passwords start with `SECRET-`, and that text must never be in the dialog, a refusal or the log.

## 2. Check first

- **An older tab does not undo a newer track, and each button gives its row of UX 3.1 (B).** The reason for the issue.
- **What counts as the user's change (C).** The riskiest part: an edit that is missed here is left out of Save Unconflicted Changes without a word.
- **The dialog says that edits will be discarded before they are (E).** Afterwards nothing holds them any more.

## 3. Command-line tests

```bash
python3 docs/qa_run.py checks docs/stale-save-test-plan.md
```

Then run the tests of the other areas the change impacts, if any.

[stale_save.js](qa_fixtures/stale_save.js) holds the helpers and the texts. A comparison is written as lines: `Track: Monza → Spa`, with `new`, `removed`, `elsewhere` and `yours` for the tags.

What the server asks, refuses, combines, backs up and logs, two saves at once, and unreadable, missing and deeply nested files are covered by `test_config_save.py`.

### A. Rules of the project

These are about every change, not only this one. They are here once, for all plans.

```sh
. .qa/env.sh
t "A1 the app does not refer to docs/ or to tests" "" "$(grep -rlE 'docs/|qa_(page|server|run)|test_[a-z_]+\.py' app --include='*.py' --include='*.js' --include='*.css' --include='*.html')"
missing=""
for f in test_*.py; do
  case $f in test_auth_flow.py|test_helpers.py) continue ;; esac   # needs a server; has no tests
  grep -qw "${f%.py}" .github/workflows/docker.yml || missing="$missing $f"
done
t "A2 the workflow runs every Python test file" "" "$missing"
t "A3 the map in CLAUDE.md names every Python file of the app" "" "$(for f in app/*.py; do grep -q "$f" CLAUDE.md || echo $f; done | grep -v __init__)"
```

### B. Two pages, and what each button does

Two pages run at the same time, each in its own process. The second one waits with its save until the first one is done.

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
for n in 1 2 3 4; do
rm -f .qa/first-saved
{ echo "const N = $n;"; cat docs/qa_fixtures/stale_save.js - <<'JS'
const [label, file, state, said, wrote] = [
  [UNCONFLICTED, ["spa", 30], "Saved ✓", "Your changes were added to the newer settings", [1, 1]],
  [LOAD, ["spa", 24], "", "Newer settings loaded", [0, 0]],
  [ANYWAY, ["monza", 30], "Saved ✓", "event saved", [1, 1]],
  [CANCEL, ["spa", 24], "⚠ Not Saved", null, [0, 0]],
][N - 1];
const now = () => [cfg("event").track, cfg("event").ambientTemp];
await fresh("event", without(EVENT, "metaData"));
t(`B1 ${label}: the second page shows Monza and 24`, ["Monza", "24"], [shown(field("event", "track")), field("event", "ambientTemp").value]);
console.log("READY");
for (const until = Date.now() + 20000; Date.now() < until;) { try { readFile(".qa/first-saved"); break; } catch { await new Promise((r) => setTimeout(r, 30)); } }
const done = watch("event"), was = toastText();
type("event", "ambientTemp", "30");
await pressSave("event");
t(`B1 ${label}: refused, nothing written`, ["⚠ Not Saved", ["spa", 24], [0, 0]], [beside("event"), now(), done()]);
t(`B1 ${label}: the groups`, [THEIRS, "Track: Monza → Spa", YOURS, "Ambient Temperature (°C): 24 → 30"], compared());
await choose(label);
t(`B2 ${label}: the file`, file, now());
t(`B2 ${label}: beside Save, toast, dialog`, [state, said ?? was, "no dialog"], [beside("event"), toastText(), title()]);
t(`B2 ${label}: nothing above the settings`, [], above("event"));
t(`B2 ${label}: backups and log lines`, wrote, done());
if (wrote[0]) t(`B2 ${label}: the backup is the first page's file`, ["spa", 24], [backups("event").at(-1).track, backups("event").at(-1).ambientTemp]);
const tab = { [LOAD]: ["Spa", "24"], [ANYWAY]: ["Monza", "30"], [CANCEL]: ["Monza", "30"] }[label] ?? ["Spa", "30"];
t(`B2 ${label}: what the tab shows`, tab, [shown(field("event", "track")), field("event", "ambientTemp").value]);
await pressSave("event");
t(`B3 ${label}: the next save ${label === CANCEL ? "asks again" : "asks nothing"}`, label === CANCEL ? "Not saved: Race Weekend has changed" : "no dialog", title());
JS
} | node docs/qa_page.js > .qa/second.txt 2>&1 &
second=$!
for i in $(seq 200); do grep -q -e READY -e FAIL .qa/second.txt 2>/dev/null && break; sleep 0.05; done
cat docs/qa_fixtures/stale_save.js - <<'JS' | node docs/qa_page.js
await open("event");
t("B1 the first page loads Monza", "Monza", shown(field("event", "track")));
pick(field("event", "track"), "Spa");
await pressSave("event");
t("B1 the first page saves Spa without a question", ["Saved ✓", "no dialog", "spa"], [beside("event"), title(), cfg("event").track]);
JS
touch .qa/first-saved
wait $second; grep -v '^READY$' .qa/second.txt; rm -f .qa/second.txt
done
```

The example of UX 3.1, with a conflict:

```sh
cat docs/qa_fixtures/stale_save.js - <<'JS' | node docs/qa_page.js
await example();
t("B4 the dialog", ["Not saved: Race Weekend has changed", [SAYS.intro, SAYS.conflicts, SAYS.load, SAYS.anyway]], [title(), says()]);
t("B4 the comparison", [CONFLICTS, "Ambient Temperature (°C): 24 → 18 elsewhere / 24 → 30 yours", THEIRS, "Track: Monza → Spa", "Post-Race (s): 60 new",
  YOURS, "Meta Data: League → — removed"], compared());
t("B4 the buttons, Cancel last", [UNCONFLICTED + "*", LOAD, ANYWAY, CANCEL], choices());
for (const [label, file, state, said, wrote] of [
  [UNCONFLICTED, { ...NEWER, metaData: "" }, "⚠ Partly Saved", ["Some of your changes were not saved", true], [1, 1]],
  [LOAD, NEWER, "", ["Newer settings loaded", false], [0, 0]],
  [ANYWAY, { ...EVENT, ambientTemp: 30, metaData: "" }, "Saved ✓", ["event saved", false], [1, 1]],
  [CANCEL, NEWER, "⚠ Not Saved", null, [0, 0]],
]) {
  await example();
  const done = watch("event");
  toast("before");
  await choose(label);
  holds(`B5 ${label}: the file`, "event", file);
  t(`B5 ${label}: beside Save`, state, beside("event"));
  t(`B5 ${label}: toast, red or not`, said ?? ["before", false], [toastText(), document.querySelector("#toast").classList.contains("err")]);
  t(`B5 ${label}: nothing above the settings`, [], above("event"));
  if ([UNCONFLICTED, LOAD].includes(label)) t(`B5 ${label}: the focus`, label === LOAD ? "Form" : "Save", focusedOn);
  t(`B5 ${label}: backups and log lines`, wrote, done());
  if (wrote[0]) t(`B5 ${label}: the backup is the newer file`, [], diff(NEWER, backups("event").at(-1)));
}
t("B6 Cancel: the edits are still there, in both views", ["30", "", 30], [field("event", "ambientTemp").value, field("event", "metaData").value,
  (view("event", "Advanced JSON"), JSON.parse(area("event").value).ambientTemp)]);

await example(); await choose(UNCONFLICTED);
t("B7 both views show the file", ["Spa", "18", "60", []], [shown(field("event", "track")), field("event", "ambientTemp").value, field("event", "postRaceSeconds").value,
  diff(cfg("event"), JSON.parse(area("event").value))]);
type("event", "ambientTemp", "30");
await pressSave("event");
t("B7 entering 30 again: saved without a question", ["Saved ✓", "no dialog", 30], [beside("event"), title(), cfg("event").ambientTemp]);
JS
```

### C. What counts as the user's change (§5.3)

In each case someone else has changed one other setting. The dialog must list the user's changes and no others, and Save Unconflicted Changes must write the newest settings with exactly these changes.

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/stale_save.js - <<'JS' | node docs/qa_page.js
const toJson = () => view("settings", "Advanced JSON"), toForm = () => view("settings", "Form");
const slots = (v) => type("settings", "maxCarSlots", v), text = (change) => rewrite("settings", change);
// No on/off settings and few others: the form leaves out all the rest.
const FILE = { serverName: "x", centralEntryListPath: "list", carGroup: "GT3", maxCarSlots: 20, latencyStrategy: 1, nested: { a: 1, b: [1, 2] }, future: "f" };
const cases = [
  ["nothing, Form", () => {}, [], {}],
  ["nothing, Advanced JSON", () => toJson(), [], {}],
  ["nothing, there and back", () => { toJson(); toForm(); }, [], {}],
  ["only the layout and the order of the text", () => { toJson(); edit(area("settings"), JSON.stringify(Object.fromEntries(Object.entries(JSON.parse(area("settings").value)).reverse()))); }, [], {}],
  ["an edit in the form", () => slots("9"), ["Max Car Slots: 20 → 9"], { maxCarSlots: 9 }],
  ["an edit in the text", () => { toJson(); text((v) => { v.maxCarSlots = 9; }); }, ["Max Car Slots: 20 → 9"], { maxCarSlots: 9 }],
  ["form, then saved from the text", () => { slots("9"); toJson(); }, ["Max Car Slots: 20 → 9"], { maxCarSlots: 9 }],
  ["text, then saved from the form", () => { toJson(); text((v) => { v.maxCarSlots = 9; }); toForm(); }, ["Max Car Slots: 20 → 9"], { maxCarSlots: 9 }],
  ["form, text, form: all three edits", () => { slots("9"); toJson(); text((v) => { v.future = "g"; }); toForm(); type("settings", "latencyStrategy", "2"); },
    ["Max Car Slots: 20 → 9", "Latency Strategy: 1 → 2", "future: F → G"], { maxCarSlots: 9, latencyStrategy: 2, future: "g" }],
  ["text, form, text: all three edits", () => { toJson(); text((v) => { v.future = "g"; }); toForm(); slots("9"); toJson(); text((v) => { v.latencyStrategy = 2; }); },
    ["Max Car Slots: 20 → 9", "Latency Strategy: 1 → 2", "future: F → G"], { maxCarSlots: 9, latencyStrategy: 2, future: "g" }],
  ["undone in the form", () => { slots("9"); slots("20"); }, [], {}],
  ["undone in the text", () => { toJson(); text((v) => { v.maxCarSlots = 9; }); text((v) => { v.maxCarSlots = 20; }); }, [], {}],
  ["form edit undone in the text", () => { slots("9"); toJson(); text((v) => { v.maxCarSlots = 20; }); }, [], {}],
  ["text edit undone in the form", () => { toJson(); text((v) => { v.maxCarSlots = 9; }); toForm(); slots("20"); }, [], {}],
  ["form edit undone after a visit to the text", () => { slots("9"); toJson(); toForm(); slots("20"); }, [], {}],
  ["one of two edits undone in the other view", () => { slots("9"); type("settings", "serverName", "y"); toJson(); text((v) => { v.serverName = "x"; }); toForm(); }, ["Max Car Slots: 20 → 9"], { maxCarSlots: 9 }],
  ["an on/off setting the file does not have", () => tick("settings", "allowAutoDQ", false), ["Auto Disqualify: Off new"], { allowAutoDQ: 0 }],
  ["the same, saved from the text", () => { tick("settings", "allowAutoDQ", false); toJson(); }, ["Auto Disqualify: Off new"], { allowAutoDQ: 0 }],
  ["the same, undone after a visit to the text", () => { tick("settings", "allowAutoDQ", false); toJson(); toForm(); tick("settings", "allowAutoDQ", null); }, [], {}],
  ["there and back beside an edit: nothing is carried along with it", () => { slots("9"); toJson(); toForm(); toJson(); }, ["Max Car Slots: 20 → 9"], { maxCarSlots: 9 }],
  ["a missing setting typed into the text", () => { toJson(); text((v) => { v.allowAutoDQ = 1; }); }, ["Auto Disqualify: On new"], { allowAutoDQ: 1 }],
  ["the same, saved from the form", () => { toJson(); text((v) => { v.allowAutoDQ = 1; }); toForm(); }, ["Auto Disqualify: On new"], { allowAutoDQ: 1 }],
  ["a number emptied in the form", () => slots(""), ["Max Car Slots: 20 → — removed"], { maxCarSlots: undefined }],
  ["emptied in the form, saved from the text", () => { slots(""); toJson(); }, ["Max Car Slots: 20 → — removed"], { maxCarSlots: undefined }],
  ["deleted in the text", () => { toJson(); text((v) => { delete v.maxCarSlots; delete v.future; }); }, ["Max Car Slots: 20 → — removed", "future: F → — removed"], { maxCarSlots: undefined, future: undefined }],
  ["deleted in the text, saved from the form", () => { toJson(); text((v) => { delete v.maxCarSlots; delete v.future; }); toForm(); }, ["Max Car Slots: 20 → — removed", "future: F → — removed"], { maxCarSlots: undefined, future: undefined }],
  ["a text setting deleted in the text, saved from the form", () => { toJson(); text((v) => { delete v.centralEntryListPath; }); toForm(); }, ["Central Entry List Path: List → — removed"], { centralEntryListPath: undefined }],
  ["deleted in the text, typed again in the form", () => { toJson(); text((v) => { delete v.maxCarSlots; }); toForm(); slots("20"); }, [], {}],
  ["a setting that is not there deleted in the text, beside an edit", () => { slots("9"); toJson(); text((v) => { delete v.allowAutoDQ; }); }, ["Max Car Slots: 20 → 9"], { maxCarSlots: 9 }],
  ["null in the text is a deleted setting", () => { toJson(); text((v) => { v.latencyStrategy = null; v.notThere = null; }); toForm(); }, ["Latency Strategy: 1 → — removed"], { latencyStrategy: undefined }],
  ["a new setting the form does not know", () => { toJson(); text((v) => { v.newKey = { z: 1 }; }); toForm(); }, ['newKey: {"z":1} new'], { newKey: { z: 1 } }],
  ["a group is one setting", () => { toJson(); text((v) => { v.nested.b[1] = 3; }); toForm(); }, ['nested: {"a":1,"b":[1,2]} → {"a":1,"b":[1,3]}'], { nested: { a: 1, b: [1, 3] } }],
];
let n = 0;
for (const [what, act, lines, change] of cases) {
  const id = `C${++n} ${what}`;
  await fresh("settings", FILE);
  act();
  elsewhere("settings", (v) => { v.carGroup = "GT4"; });
  await pressSave("settings");
  t(`${id}: the comparison`, [THEIRS, "Car Group: GT3 → GT4", YOURS, ...(lines.length ? lines : [NONE])], compared());
  t(`${id}: offered`, [lines.length > 0, SAYS[lines.length ? "load" : "loadOnly"]], [choices().includes(UNCONFLICTED + "*"), says().find((s) => s.includes(LOAD))]);
  if (!lines.length) continue;
  await choose(UNCONFLICTED);
  holds(`${id}: the file`, "settings", JSON.parse(JSON.stringify({ ...FILE, carGroup: "GT4", ...change })));
}

// Text that the form shows as a number: converted by every save, and not the user's change. The
// server refuses the combination, because the other side's file still has the text.
await fresh("settings", { ...FILE, maxCarSlots: "20" });
elsewhere("settings", (v) => { v.carGroup = "GT4"; });
await pressSave("settings");
t("C40 a converted value is not an edit", [THEIRS, "Car Group: GT3 → GT4", YOURS, NONE], compared());
await choose(CANCEL); type("settings", "latencyStrategy", "2"); toJson(); await pressSave("settings");
t("C40 nor beside an edit, in the text", [THEIRS, "Car Group: GT3 → GT4", YOURS, "Latency Strategy: 1 → 2"], compared());
await choose(CANCEL); toForm(); slots("21"); await pressSave("settings");
t("C40 changing it is one", [THEIRS, "Car Group: GT3 → GT4", YOURS, "Max Car Slots: 20 → 21", "Latency Strategy: 1 → 2"], compared());

// Counting starts again after a save, and goes on after Cancel.
for (const inJson of [false, true]) {
  const where = inJson ? "Advanced JSON" : "Form";
  await fresh("settings", FILE);
  if (inJson) toJson();
  const set = (v) => (inJson ? text((x) => { x.maxCarSlots = v; }) : slots(String(v)));
  set(9); await pressSave("settings");
  t(`C41 ${where}: a normal save`, ["Saved ✓", 9], [beside("settings"), cfg("settings").maxCarSlots]);
  elsewhere("settings", (v) => { v.carGroup = "GT4"; });
  await pressSave("settings");
  t(`C41 ${where}: what was saved is no longer an unsaved change`, [THEIRS, "Car Group: GT3 → GT4", YOURS, NONE], compared());
  await choose(CANCEL); set(10); await pressSave("settings");
  t(`C41 ${where}: a change after it is`, [THEIRS, "Car Group: GT3 → GT4", YOURS, "Max Car Slots: 9 → 10"], compared());
  await choose(CANCEL); view("settings", inJson ? "Form" : "Advanced JSON"); await pressSave("settings");
  t(`C42 ${where}: Cancel, then saved from the other view`, [THEIRS, "Car Group: GT3 → GT4", YOURS, "Max Car Slots: 9 → 10"], compared());
  await choose(UNCONFLICTED);
  t(`C42 ${where}: written`, ["GT4", 10], [cfg("settings").carGroup, cfg("settings").maxCarSlots]);
  view("settings", where); set(11); elsewhere("settings", (v) => { v.future = "h"; }); await pressSave("settings");
  t(`C43 ${where}: after Save Unconflicted Changes it counts from the new file`, [THEIRS, "future: F → H", YOURS, "Max Car Slots: 10 → 11"], compared());
  await choose(LOAD); view("settings", where); set(12); elsewhere("settings", (v) => { v.future = "i"; }); await pressSave("settings");
  t(`C43 ${where}: and after Load Newer Settings`, [THEIRS, "future: H → I", YOURS, "Max Car Slots: 10 → 12"], compared());
}
JS
```

Lists. A list is one setting, whoever changed a row of it:

```sh
cat docs/qa_fixtures/stale_save.js - <<'JS' | node docs/qa_page.js
const LIST = { forceEntryList: 0, entries: [
  { drivers: [{ playerID: "S1", firstName: "Ann", nationality: 2 }], raceNumber: 5, forcedCarModel: 32, isServerAdmin: 1, future: { a: 1 } },
  { drivers: [{ playerID: "S2" }], raceNumber: "7" }] };
const cards = () => document.querySelector("#entrylist-entries").children;
const role = (node, name) => node.querySelector(`[data-role="${name}"]`);
const OTHER = [THEIRS, "Force Entry List: Off → On", YOURS];
for (const [id, act, lines, want] of [
  ["C50 nothing, with a row that the form converts", () => {}, [NONE], null],
  ["C51 one field of one car", () => edit(role(cards()[0], "raceNumber"), "6"), ["Entry 1 › Race Number: 5 → 6", 'Entry 2 › Race Number: "7" → 7'], (e) => { e[0].raceNumber = 6; e[1].raceNumber = 7; }],
  ["C52 the same, undone", () => { edit(role(cards()[0], "raceNumber"), "6"); edit(role(cards()[0], "raceNumber"), "5"); }, [NONE], null],
  ["C53 the same, saved from the text", () => { edit(role(cards()[0], "raceNumber"), "6"); view("entrylist", "Advanced JSON"); }, ["Entry 1 › Race Number: 5 → 6", 'Entry 2 › Race Number: "7" → 7'], (e) => { e[0].raceNumber = 6; e[1].raceNumber = 7; }],
  ["C54 an empty driver row is no change", () => button(cards()[1], "+ Add Driver").click(), [NONE], null],
  ["C55 a car removed", () => { button(cards()[1], "Remove This Car").click(); }, ['Entry 2: {"drivers":[{"playerID":"S2"}],"raceNumber":"7"} → — removed'], (e) => { e.pop(); }],
  ["C56 the list deleted in the text, saved from the form", () => { view("entrylist", "Advanced JSON"); rewrite("entrylist", (v) => { delete v.entries; }); view("entrylist", "Form"); },
    [`entries: ${JSON.stringify(LIST.entries).slice(0, 57)}… → — removed`], (e, file) => { delete file.entries; }],
]) {
  await fresh("entrylist", LIST);
  act();
  elsewhere("entrylist", (v) => { v.forceEntryList = 1; });
  await pressSave("entrylist");
  t(`${id}: the comparison`, [...OTHER, ...lines], compared());
  if (!want) continue;
  await choose(UNCONFLICTED);
  const file = { ...JSON.parse(JSON.stringify(LIST)), forceEntryList: 1 };
  want(file.entries, file);
  holds(`${id}: the file`, "entrylist", file);
}

// The sessions and Balance of Performance, each edited while something else was changed elsewhere.
await fresh("event", EVENT);
edit(role(document.querySelector("#sessions-table tbody tr"), "dur"), "20");
elsewhere("event", (v) => { v.track = "spa"; });
await pressSave("event");
t("C57 sessions: the comparison", [THEIRS, "Track: Monza → Spa", YOURS, "Session 1 › Duration (min): 15 → 20"], compared());
await choose(UNCONFLICTED);
t("C57 sessions: the file", ["spa", 20, 60], [cfg("event").track, ...cfg("event").sessions.map((s) => s.sessionDurationMinutes)]);
await fresh("bop", { entries: [{ track: "spa", carModel: 3, ballastKg: 5, restrictor: 0 }], future: 1 });
pick(lists("bop", "car")[0], "BMW M4 GT3");
elsewhere("bop", (v) => { v.future = 2; });
await pressSave("bop");
t("C58 Balance of Performance: the comparison", [THEIRS, "future: 1 → 2", YOURS, "Entry 1 › Car: Audi R8 LMS → BMW M4 GT3"], compared());
await choose(UNCONFLICTED);
holds("C58 Balance of Performance: the file", "bop", { entries: [{ track: "spa", carModel: 30, ballastKg: 5, restrictor: 0 }], future: 2 });
// The form shows a session for a file that has none.
await fresh("event", without(EVENT, "sessions"));
elsewhere("event", (v) => { v.track = "spa"; });
await pressSave("event");
t("C59 a session filled in by the form is not an edit", [THEIRS, "Track: Monza → Spa", YOURS, NONE], compared());
JS
```

400 random series of edits, deletions and switches between the views. The page sends the names of the changed settings with a save. A setting that the user touched and that is saved with another value than the file has must be among them, unless it ends as what an untouched form gives. One that the user never touched must not be.

```sh
cat docs/qa_fixtures/stale_save.js - <<'JS' | node docs/qa_page.js
let seed = 49;
const random = (n) => { seed = (seed * 1103515245 + 12345) % 2147483648; return Math.floor(seed / 65536) % n; };
const FILE = { serverName: "x", maxCarSlots: "20", dumpEntryList: 1, centralEntryListPath: "list", future: "f", spare: 1 };
// What each setting can become. "" empties a field and null picks "(not set)"; undefined deletes the setting in the text.
const VALUES = { serverName: ["x", "y", ""], maxCarSlots: [20, 21, ""], latencyStrategy: [0, 1, ""], dumpEntryList: [0, 1, null], allowAutoDQ: [0, 1, null], centralEntryListPath: ["list", "l2", ""], metaKey: ["m", "n"], future: ["f", "g"] };
const TEXT_ONLY = ["metaKey", "future"], KEYS = Object.keys(VALUES);
let sentBody = null;
const missing = [], extra = [], wrong = [];
let untouched, listed = 0;
for (let n = 0; n <= 400; n++) {
  await fresh("settings", FILE);
  fetch = async (to, opts = {}) => { if (opts.method !== "PUT") return realFetch(to, opts); sentBody = JSON.parse(opts.body); return reply(500, { detail: "not sent" })(); };
  const touched = new Map(), log = [];
  let inText = false;
  for (let i = n ? 1 + random(8) : 0; i > 0; i--) {
    if (random(3) === 0) { inText = !inText; view("settings", inText ? "Advanced JSON" : "Form"); log.push(inText ? "text" : "form"); continue; }
    const key = KEYS[random(KEYS.length)];
    if (!inText && TEXT_ONLY.includes(key)) continue;
    let v = VALUES[key][random(VALUES[key].length)];
    if (inText) { if (random(4) === 0 || v === "" || v === null) v = undefined; rewrite("settings", (x) => { if (v === undefined) delete x[key]; else x[key] = v; }); }
    else if (["dumpEntryList", "allowAutoDQ"].includes(key)) {
      if (v === null && field("settings", key).localName !== "select") continue; // a tick box has no "(not set)"
      tick("settings", key, v === null ? null : Boolean(v));
    }
    else type("settings", key, String(v));
    touched.set(key, v); log.push(`${key}=${JSON.stringify(v)}`);
  }
  await pressSave("settings");
  const { data, changed } = sentBody;
  if (!n) { untouched = data; t("C60 an untouched tab names nothing", [], changed ?? "no names sent"); continue; }
  const same = (a, b) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
  for (const key of new Set([...KEYS, ...Object.keys(data)])) {
    const named = Boolean(changed?.includes(key)), differs = !same(data[key], FILE[key]);
    listed += named;
    if (touched.has(key) && differs && !same(data[key], untouched[key]) && !named) missing.push(`${key} after ${log.join(", ")}`);
    if (named && (!touched.has(key) || !differs)) extra.push(`${key} after ${log.join(", ")}`);
    // The last value the user gave it is the one that is saved, unless it is what an untouched form gives.
    if (touched.has(key) && touched.get(key) !== undefined && touched.get(key) !== "" && !same(touched.get(key), untouched[key]) && !same(data[key], touched.get(key))) wrong.push(`${key} after ${log.join(", ")}`);
  }
}
t("C61 no edit is left out", [], missing.slice(0, 3));
t("C61 nothing else is named", [], extra.slice(0, 3));
t("C61 the last value typed is the one that is sent", [], wrong.slice(0, 3));
t("C61 the series did make changes", true, listed > 400);
JS
```

### D. Special cases of the dialog (UX 3.4, §5.5)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/stale_save.js - <<'JS' | node docs/qa_page.js
const HAS_CHANGED = "Not saved: Race Weekend has changed", DELETED = "Not saved: Race Weekend was deleted";
const NOT_OFFERED = [LOAD + "*", ANYWAY, CANCEL];
const missing = () => { try { cfg("event"); return false; } catch { return true; } };
const TEMP = "Ambient Temperature (°C): 24 → 30";
/* Type 30 degrees, unless `idle`, change the file, save. */
async function ask(change, idle = false) {
  await fresh("event", EVENT);
  if (!idle) type("event", "ambientTemp", "30");
  change();
  const done = watch("event");
  await pressSave("event");
  return done;
}

// The settings changed again while the dialog was open.
for (const label of [UNCONFLICTED, ANYWAY]) {
  const done = await ask(() => elsewhere("event", (v) => { v.track = "spa"; }));
  for (const [track, name] of [["imola", "Imola"], ["suzuka", "Suzuka"]]) {
    elsewhere("event", (v) => { v.track = track; });
    await choose(label);
    t(`D1 ${label}, changed again to ${name}: the dialog comes back`, [HAS_CHANGED, SAYS.again, SAYS.intro, [THEIRS, `Track: Monza → ${name}`, YOURS, TEMP]], [title(), ...says().slice(0, 2), compared()]);
    t(`D1 ${label}, changed again to ${name}: nothing written, buttons on`, [track, 24, [0, 0], false],
      [cfg("event").track, cfg("event").ambientTemp, done(), (asked()?.querySelectorAll("button") ?? []).some((b) => b.disabled)]);
  }
  setCfg("event", EVENT);
  await choose(label);
  t(`D2 ${label}, changed back to what the tab loaded: still asked`, [SAYS.again, [YOURS, TEMP], [UNCONFLICTED + "*", LOAD, ANYWAY, CANCEL]], [says()[0], compared(), choices()]);
  await choose(label);
  t(`D2 ${label}: the second answer is carried out`, ["no dialog", "monza", 30, [1, 1]], [title(), cfg("event").track, cfg("event").ambientTemp, done()]);
}
await ask(() => elsewhere("event", (v) => { v.track = "spa"; }));
elsewhere("event", (v) => { v.track = "imola"; });
await choose(LOAD);
t("D3 Load Newer Settings loads the newest", ["Imola", "24", "Newer settings loaded", []], [shown(field("event", "track")), field("event", "ambientTemp").value, toastText(), above("event")]);

// Only conflicts; no edits; edits that the other side made as well.
await ask(() => elsewhere("event", (v) => { v.ambientTemp = 18; }));
t("D4 only conflicts", [HAS_CHANGED, [SAYS.intro, SAYS.only, SAYS.load, SAYS.anyway], NOT_OFFERED, [CONFLICTS, "Ambient Temperature (°C): 24 → 18 elsewhere / 24 → 30 yours"]], [title(), says(), choices(), compared()]);
let done = await ask(() => elsewhere("event", (v) => { v.track = "spa"; }), true);
t("D5 no edits", [HAS_CHANGED, [SAYS.intro, SAYS.loadOnly, SAYS.anyway], NOT_OFFERED, [THEIRS, "Track: Monza → Spa", YOURS, NONE]], [title(), says(), choices(), compared()]);
await choose(LOAD);
t("D5 no edits, loaded", ["Newer settings loaded", "", [], "Spa", [0, 0]], [toastText(), beside("event"), above("event"), shown(field("event", "track")), done()]);
await ask(() => elsewhere("event", (v) => { v.track = "spa"; v.ambientTemp = 30; }));
t("D6 the same edit on both sides is in no group", [[SAYS.intro, SAYS.loadOnly, SAYS.anyway], [THEIRS, "Track: Monza → Spa", YOURS, NONE]], [says(), compared()]);

// The combination is refused.
done = await ask(() => elsewhere("event", (v) => { v.rain = 5; }));
await choose(UNCONFLICTED);
t("D7 combination refused: the usual problem list", ["Not saved", true, "⚠ Not Saved", "30", [0, 0], 24],
  [title(), Boolean(asked()?.textContent.includes("Race Weekend — rain: ")), beside("event"), field("event", "ambientTemp").value, done(), cfg("event").ambientTemp]);
if (asked()) dialog();
await pressSave("event");
t("D7 the next save asks again", HAS_CHANGED, title());

// The file is gone.
done = await ask(() => removeCfg("event"));
t("D8 deleted", [DELETED, ["event.json was deleted after this tab loaded it. Nothing has been saved yet.",
  SAYS.loadDefaults, SAYS.create], NOT_OFFERED, [YOURS, TEMP]], [title(), says(), choices(), compared()]);
await choose(LOAD);
t("D8 deleted, loaded: a form with nothing above it, still no file", [true, "Newer settings loaded", [], true, [0, 0]], [Boolean(field("event", "track")), toastText(), above("event"), missing(), done()]);
done = await ask(() => removeCfg("event"));
await choose(ANYWAY);
t("D8 deleted, saved anyway", ["Saved ✓", 30, "monza", [0, 1]], [beside("event"), missing() || cfg("event").ambientTemp, missing() || cfg("event").track, done()]);
await ask(() => removeCfg("event"), true);
t("D9 deleted, no edits", [["event.json was deleted after this tab loaded it. Nothing has been saved yet.", SAYS.loadOnlyDefaults, SAYS.create], NOT_OFFERED, [YOURS, NONE]], [says(), choices(), compared()]);

// The file can no longer be read.
const GARBLED = "event.json was changed somewhere else and can no longer be read, so the newer changes cannot be shown. Nothing has been saved yet.";
done = await ask(() => setCfg("event", "{ broken"));
t("D10 unreadable", [HAS_CHANGED, [GARBLED, SAYS.loadRepair, SAYS.replace], NOT_OFFERED, [YOURS, TEMP]], [title(), says(), choices(), compared()]);
await choose(LOAD);
t("D10 unreadable, loaded: the text for repair, and above it only the message about the file", ["{ broken", "Newer settings loaded", [true], true, [0, 0]], [area("event").value, toastText(), above("event").map((s) => s.startsWith("event.json is not valid JSON")), button(body("event"), "Form").disabled ?? false, done()]);
rewriteAll(JSON.stringify(EVENT)); await pressSave("event");
t("D10 repaired: the normal form", ["Monza", []], [shown(field("event", "track")), above("event")]);
done = await ask(() => setCfg("event", "{ broken"));
await choose(ANYWAY);
t("D11 unreadable, saved anyway, with the text in the backup", ["Saved ✓", 30, "{ broken", [1, 1]], [beside("event"), cfg("event").ambientTemp, backups("event").at(-1), done()]);
await ask(() => setCfg("event", "{ broken"), true);
t("D11 unreadable, no edits", [[GARBLED, SAYS.loadOnlyRepair, SAYS.replace], [YOURS, NONE]], [says(), compared()]);
await ask(() => setCfg("event", '{"track": NaN}'));
t("D12 a file that no tab can open counts as unreadable", GARBLED, says()[0]);
await choose(LOAD);
t("D12 loading it fails, and the dialog says so", "Could not load the newer settings: HTTP 500. Your changes are still in the tab.", says().at(-1));
await choose(ANYWAY);
t("D12 Save Anyway works", ["no dialog", 30], [title(), cfg("event").ambientTemp]);

// Repair mode.
function rewriteAll(text) { edit(area("event"), text); }
const REPAIR = "event.json was changed somewhere else after this tab opened it for repair. Nothing has been saved yet.";
const FIXED = { ...EVENT, track: "spa" };
async function repair(change) {
  await fresh("event", "{ broken");
  rewriteAll(JSON.stringify(FIXED));
  change();
  const done = watch("event");
  await pressSave("event");
  return done;
}
for (const [what, now] of [["other broken text", "{ broken too"], ["a readable file", EVENT]]) {
  done = await repair(() => setCfg("event", now));
  t(`D13 repair, then ${what}`, [HAS_CHANGED, [REPAIR, SAYS.discard, SAYS.replace], NOT_OFFERED, null], [title(), says(), choices(), compared()]);
  await choose(CANCEL);
  t(`D13 repair, then ${what}: Cancel keeps the text`, [FIXED, "⚠ Not Saved", [0, 0]], [JSON.parse(area("event").value), beside("event"), done()]);
  await pressSave("event"); await choose(ANYWAY);
  t(`D13 repair, then ${what}: Save Anyway, and the normal form`, ["spa", "Spa", [1, 1]], [cfg("event").track, shown(field("event", "track")), done()]);
  await repair(() => setCfg("event", now)); await choose(LOAD);
  t(`D13 repair, then ${what}: Load Newer Settings`, [typeof now === "string" ? now : "Monza", "Newer settings loaded", typeof now === "string" ? 1 : 0], [typeof now === "string" ? area("event").value : shown(field("event", "track")), toastText(), above("event").length]);
}
await repair(() => removeCfg("event"));
t("D14 repair, then deleted", [DELETED, ["event.json was deleted after this tab loaded it. Nothing has been saved yet.", SAYS.discard, SAYS.create], NOT_OFFERED, null], [title(), says(), choices(), compared()]);
for (const [what, now] of [["left alone", "{ broken"], ["repaired elsewhere in the same way", FIXED]]) {
  await repair(() => setCfg("event", now));
  t(`D15 repair, ${what}: no question`, ["no dialog", "spa", "Spa"], [title(), cfg("event").track, shown(field("event", "track"))]);
}

// A file that did not exist when the tab was opened.
for (const [what, rows, want] of [["with other values", [{ track: "spa", carModel: 3, ballastKg: 5, restrictor: 0 }], [YOURS, NONE]], ["with the defaults", [], null]]) {
  removeCfg("bop");
  await fresh("bop");
  setCfg("bop", { entries: rows });
  await pressSave("bop");
  t(`D16 the file exists by now, ${what}`, want, compared()?.slice(-2) ?? null);
}
JS
```

Lists on both sides, long comparisons, text from files, words, and the dialog while an answer is carried out:

```sh
cat docs/qa_fixtures/stale_save.js - <<'JS' | node docs/qa_page.js
const LIST = { forceEntryList: 0, entries: [1, 2].map((n) => ({ drivers: [{ playerID: "S" + n }], raceNumber: n })) };
const number = (card) => document.querySelector("#entrylist-entries").children[card].querySelector('[data-role="raceNumber"]');
await fresh("entrylist", LIST);
edit(number(0), "11");
elsewhere("entrylist", (v) => { v.entries[1].raceNumber = 22; });
await pressSave("entrylist");
t("D20 different cars on the two sides: the whole list is a conflict, yours first", [CONFLICTS, "Entry 1 › Race Number: 1 → 11 yours", "Entry 2 › Race Number: 2 → 22 elsewhere"], compared());
await choose(LOAD);
t("D20 loaded: the whole list is theirs", ["1", "22", []], [number(0).value, number(1).value, above("entrylist")]);

const many = (from) => Array.from({ length: 62 }, (_, i) => ({ drivers: [{ playerID: "S" + i }], raceNumber: from + i }));
await fresh("entrylist", { forceEntryList: 0, entries: many(1) });
elsewhere("entrylist", (v) => { v.entries = many(101); });
await pressSave("entrylist");
t("D21 at most 50 rows in a group, then the rest as a number", [1 + 50 + 1 + 2, "…and 12 more"], [compared()?.length, compared()?.[51]]);

await fresh("event", { ...EVENT, metaData: "<b>old</b>" });
elsewhere("event", (v) => { v.metaData = "<b>new</b>"; v["<b>key</b>"] = "<img>"; });
await pressSave("event");
t("D22 text from files is shown as text", [true, true, 0], [Boolean(asked()?.textContent.includes("<B>New</B>")), Boolean(asked()?.textContent.includes("<b>key</b>")), asked()?.querySelectorAll("b").length]);

await example();
const rows = (asked()?.querySelectorAll(".diff-row") ?? []).map((r) => r.textContent.replaceAll("→", ""));
t("D23 words for screen readers", ["Ambient Temperature (°C)from 24 to 18elsewherefrom 24 to 30yours", "Trackfrom Monza to Spa"], rows.slice(0, 2));
t("D23 the dialog has a name and a description", [title(), SAYS.intro], ["labelledby", "describedby"].map((a) => asked()?.querySelector("#" + asked().getAttribute("aria-" + a))?.textContent ?? "none"));

// While an answer is carried out.
for (const [label, says] of [[UNCONFLICTED, "Saving…"], [ANYWAY, "Saving…"], [LOAD, "Loading…"]]) {
  await example();
  if (!asked()) { t(`D24 ${label}`, "a dialog", "no dialog"); continue; }
  let release; const wait = new Promise((r) => { release = r; });
  fetch = async (to, opts = {}) => { await wait; return realFetch(to, opts); };
  const d = asked();
  button(d, label).click();
  let kept = false;
  d.dispatchEvent({ type: "cancel", preventDefault() { kept = true; } });
  t(`D24 ${label}: says so, all buttons off, Escape does nothing`, [says, [true, true, true, true], true], [d.querySelector('[role="status"]').textContent, d.querySelectorAll("button").map((b) => Boolean(b.disabled)), kept]);
  release(); fetch = realFetch; await new Promise((r) => setTimeout(r, 100)); await settle();
  t(`D24 ${label}: then closes`, "no dialog", title());
}
JS
```

### E. Edits that are discarded

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/stale_save.js - <<'JS' | node docs/qa_page.js
const card = (i) => document.querySelector("#entrylist-entries").children[i];
const role = (i, name) => card(i).querySelector(`[data-role="${name}"]`);

await fresh("event", EVENT);
type("event", "metaData", "gold_cup"); elsewhere("event", (v) => { v.metaData = "theirs"; }); await pressSave("event");
t("E1 the dialog beautifies", "Meta Data: League → Theirs elsewhere / League → Gold Cup yours", compared()?.[1]);

const LIST = { forceEntryList: 0, entries: [{ drivers: [{ playerID: "S1", firstName: "Ann" }], raceNumber: 1 }] };
await fresh("entrylist", LIST);
button(body("entrylist"), "+ Add Car Entry").click();
edit(role(1, "playerID"), "S7777"); edit(role(1, "raceNumber"), "44");
elsewhere("entrylist", (v) => { v.entries[0].raceNumber = 9; });
await pressSave("entrylist");
t("E3 in the dialog an added car is one line", 1, compared()?.filter((l) => l.startsWith("Entry 2")).length);

for (const [label, change, focus] of [[LOAD, (v) => { v.ambientTemp = 30; }, "Advanced JSON"], [UNCONFLICTED, (v) => { v.ambientTemp = 30; v.rain = 0.5; }, "Save"]]) {
  await fresh("event", EVENT); view("event", "Advanced JSON"); rewrite("event", change);
  elsewhere("event", (v) => { v.ambientTemp = 18; }); await pressSave("event"); await choose(label);
  t(`E4 ${label}: the user stays in Advanced JSON, with the text of the file`, [false, [], focus], [area("event").parentNode.classList.contains("hidden"), diff(cfg("event"), JSON.parse(area("event").value)), focusedOn]);
}

await fresh("event", { ...EVENT, rain: 5 });
type("event", "ambientTemp", "31"); elsewhere("event", (v) => { v.ambientTemp = 19; }); await pressSave("event"); await choose(LOAD);
t("E8 a file with problems: above the settings only its own warning", [1, true], [above("event").length, Boolean(above("event")[0]?.startsWith("This file has settings the server may not accept."))]);
type("event", "rain", "0.4"); await pressSave("event");
t("E8 corrected and saved", ["event saved", 0.4, []], [toastText(), cfg("event").rain, above("event")]);

// Only edits in the tab count as unsaved (R13), and an apply takes them away (R12).
t("E9 a change that was discarded is not unsaved", [], unsavedTabs());
type("event", "rain", "0.6"); elsewhere("event", (v) => { v.track = "spa"; }); await pressSave("event"); await choose(CANCEL);
t("E9 after Cancel the tab has unsaved changes", ["Race Weekend"], unsavedTabs());
showTab("presets"); await settle();
applyPreset({ file: "source", name: "source" }); await settle();
t("E10 the apply question names the tab", true, Boolean(asked()?.textContent.includes("Race Weekend")));
await choose(CANCEL); showTab("event"); await settle();
t("E10 Cancel there keeps the edits", "0.6", field("event", "rain").value);
showTab("presets"); await settle(); applyPreset({ file: "source", name: "source" }); await settle();
await choose("No, Apply Only"); showTab("event"); await settle();
t("E10 an apply takes the edits", [[], "Spa", "0.1"], [above("event"), shown(field("event", "track")), field("event", "rain").value]);

// Two answers in a row that leave edits out. Each dialog says so before.
await example();
t("E11 a conflict: told that yours is discarded", true, says().includes(SAYS.conflicts));
await choose(UNCONFLICTED);
t("E11 partly saved, nothing above the settings", ["⚠ Partly Saved", "18", []], [beside("event"), field("event", "ambientTemp").value, above("event")]);
type("event", "rain", "0.4"); elsewhere("event", (v) => { v.cloudLevel = 0.6; }); await pressSave("event");
t("E11 the second dialog: told that the changes are discarded", [true, [THEIRS, YOURS, "Rain: 0.1 → 0.4"]], [warned().includes(SAYS.load), compared()?.filter((l) => !l.startsWith("Cloud Level"))]);
await choose(LOAD);
t("E11 loaded, nothing above the settings", ["Newer settings loaded", "", "18", "0.1", [], "Form"], [toastText(), beside("event"), field("event", "ambientTemp").value, field("event", "rain").value, above("event"), focusedOn]);

// The same with a file that is broken twice, so that the second answer is given in repair mode.
await fresh("event", EVENT); type("event", "metaData", "precious"); type("event", "rain", "0.9"); setCfg("event", "{ broken"); await pressSave("event");
t("E12 broken: told that the changes are discarded", [true, [YOURS, "Rain: 0.1 → 0.9", "Meta Data: League → Precious"]], [warned().includes(SAYS.loadRepair), compared()]);
await choose(LOAD);
t("E12 the text for repair, and above it only the message about the file", ["{ broken", 1, "Advanced JSON"], [area("event").value, above("event").length, focusedOn]);
edit(area("event"), JSON.stringify(EVENT)); setCfg("event", "{ broken too"); await pressSave("event");
t("E12 broken again: told that the text is discarded", true, warned().includes(SAYS.discard));
await choose(LOAD);
t("E12 the newer text, and above it only the message about the file", ["Newer settings loaded", "{ broken too", 1], [toastText(), area("event").value, above("event").length]);

// All texts of every state, in their order, and which of them are yellow.
const GONE = "event.json was deleted after this tab loaded it. Nothing has been saved yet.";
const GARBLED = "event.json was changed somewhere else and can no longer be read, so the newer changes cannot be shown. Nothing has been saved yet.";
const REPAIR = "event.json was changed somewhere else after this tab opened it for repair. Nothing has been saved yet.";
const track = (v) => { v.track = "spa"; }, temp = (v) => { v.ambientTemp = 18; }, break_ = () => setCfg("event", "{ broken"), remove = () => removeCfg("event");
for (const [state, start, edited, change, texts] of [
  ["no conflict", EVENT, true, () => elsewhere("event", track), [SAYS.intro, SAYS.unconflicted, SAYS.load, SAYS.anyway]],
  ["a conflict and more", EVENT, true, () => elsewhere("event", (v) => { v.rain = 0.7; }), [SAYS.intro, SAYS.conflicts, SAYS.load, SAYS.anyway]],
  ["only conflicts", EVENT, true, () => elsewhere("event", (v) => { temp(v); v.rain = 0.7; }), [SAYS.intro, SAYS.only, SAYS.load, SAYS.anyway]],
  ["no edits", EVENT, false, () => elsewhere("event", track), [SAYS.intro, SAYS.loadOnly, SAYS.anyway]],
  ["deleted, edits", EVENT, true, remove, [GONE, SAYS.loadDefaults, SAYS.create]],
  ["deleted, no edits", EVENT, false, remove, [GONE, SAYS.loadOnlyDefaults, SAYS.create]],
  ["unreadable, edits", EVENT, true, break_, [GARBLED, SAYS.loadRepair, SAYS.replace]],
  ["unreadable, no edits", EVENT, false, break_, [GARBLED, SAYS.loadOnlyRepair, SAYS.replace]],
  ["repair", "{ other", null, break_, [REPAIR, SAYS.discard, SAYS.replace]],
  ["repair, deleted", "{ other", null, remove, [GONE, SAYS.discard, SAYS.create]],
]) {
  await fresh("event", start);
  if (edited) { type("event", "ambientTemp", "30"); type("event", "rain", "0.5"); }
  if (edited === null) edit(area("event"), JSON.stringify(EVENT));
  change(); await pressSave("event");
  t(`E13 ${state}: the texts`, texts, says());
  t(`E13 ${state}: yellow are those with ⚠`, texts.filter((s) => s.startsWith("⚠")), warned());
}

// Nothing in the page holds a discarded edit, and nothing is put into the browser's storage but the last tab.
const everything = () => document._all().map((n) => [...n._attrs.values(), n._value ?? ""].join(" ")).join(" ") + document.textContent;
for (const label of [UNCONFLICTED, LOAD]) {
  await fresh("event", EVENT); type("event", "metaData", "precious"); type("event", "rain", "0.9"); elsewhere("event", (v) => { v.metaData = "theirs"; }); await pressSave("event");
  t(`E14 ${label}: the edit is in the page before`, true, everything().includes("precious"));
  await choose(label); showTab("dashboard"); showTab("event"); await settle();
  t(`E14 ${label}: and nowhere after`, [false, "theirs"], [everything().includes("precious"), field("event", "metaData").value]);
}
JS
t "E14 one thing in the browser's storage" 'localStorage.setItem("acc-tab"' "$(grep -ohE '(localStorage|sessionStorage)\.setItem\("[^"]*"|indexedDB' app/static/*.js)"
```

### F. Failures at each step (§5.4)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/stale_save.js - <<'JS' | node docs/qa_page.js
const SAVE = "/api/config/event/save", READ = "/api/config/event";
const edits = () => [field("event", "ambientTemp")?.value, field("event", "metaData")?.value];
const disk500 = reply(500, { detail: "Disk error" });

// The first save.
await fresh("event", EVENT); type("event", "ambientTemp", "30");
let done = watch("event");
offline = true; await pressSave("event"); offline = false;
t("F1 no network: as today", ["⚠ Failed to fetch", "Save failed: Failed to fetch", "30", [0, 0]], [beside("event"), toastText(), field("event", "ambientTemp").value, done()]);
loseAnswer("PUT", SAVE, dropped); await pressSave("event"); fetch = realFetch;
t("F2 the answer is lost: reported as failed, and written", ["⚠ Connection lost", 30], [beside("event"), cfg("event").ambientTemp]);
type("event", "rain", "0.5"); await pressSave("event");
t("F2 saving again, with another edit: no question", ["Saved ✓", "no dialog", 0.5], [beside("event"), title(), cfg("event").rain]);
type("event", "ambientTemp", "31"); toast(""); loseAnswer("PUT", SAVE, garbled); await pressSave("event"); fetch = realFetch;
t("F3 an unreadable good answer: not known, although it was written", ["⚠ Save Not Confirmed", "Save not confirmed", "", 31], [beside("event"), title(), toastText(), cfg("event").ambientTemp]);
if (asked()) dialog();
await pressSave("event");
t("F3 saving again, without an edit, asks nothing", ["Saved ✓", "no dialog", 31], [beside("event"), title(), cfg("event").ambientTemp]);
type("event", "ambientTemp", "32"); await pressSave("event");
t("F3 nor does the next save, with an edit", ["Saved ✓", "no dialog", 32], [beside("event"), title(), cfg("event").ambientTemp]);
type("event", "ambientTemp", "33"); loseAnswer("PUT", SAVE, garbled); await pressSave("event"); fetch = realFetch;
if (asked()) dialog();
elsewhere("event", (v) => { v.track = "spa"; }); type("event", "ambientTemp", "34"); await pressSave("event");
t("F3 unless something newer would be undone. The own value counts as newer too, once it is typed over (the known cost)",
  [CONFLICTS, "Ambient Temperature (°C): 32 → 33 elsewhere / 32 → 34 yours", THEIRS, "Track: Monza → Spa"], compared());
await fresh("event", EVENT); type("event", "ambientTemp", "30");
answerWith("PUT", SAVE, reply(404, { detail: "Not Found" })); await pressSave("event"); fetch = realFetch;
t("F4 a server without the check: not saved", ["⚠ Not Found", 24, "30"], [beside("event"), cfg("event").ambientTemp, field("event", "ambientTemp").value]);
answerWith("PUT", SAVE, reply(401, {})); await pressSave("event"); fetch = realFetch;
t("F4 an expired login goes to the login page", "/login", location.href);

// Save Unconflicted Changes and Save Anyway: the save itself fails.
for (const label of [UNCONFLICTED, ANYWAY]) {
  for (const [what, fail, reason] of [["no network", () => { offline = true; }, "Failed to fetch"], ["a server error", () => answerWith("PUT", SAVE, disk500), "Disk error"]]) {
    await example(); done = watch("event");
    fail(); await choose(label); offline = false; fetch = realFetch;
    t(`F5 ${label}, ${what}: closed, message, edits kept, nothing written`, ["no dialog", `⚠ ${reason}`, `Save failed: ${reason}`, ["30", ""], [], [0, 0]],
      [title(), beside("event"), toastText(), edits(), diff(NEWER, cfg("event")), done()]);
    await pressSave("event");
    t(`F5 ${label}, ${what}: the next save asks again`, [SAYS.intro, 7], [says()[0], compared()?.length]);
  }
}
await example(); loseAnswer("PUT", SAVE, dropped); await choose(ANYWAY); fetch = realFetch;
t("F6 Save Anyway, answer lost: written, edits kept", ["⚠ Connection lost", 30, ["30", ""]], [beside("event"), cfg("event").ambientTemp, edits()]);
await pressSave("event");
t("F6 saving again asks nothing", ["Saved ✓", "no dialog"], [beside("event"), title()]);
await example(); loseAnswer("PUT", SAVE, dropped); await choose(UNCONFLICTED); fetch = realFetch;
t("F7 Save Unconflicted Changes, answer lost: written, edits kept", ["⚠ Connection lost", [], ["30", ""]], [beside("event"), diff({ ...NEWER, metaData: "" }, cfg("event")), edits()]);
await pressSave("event");
t("F7 saving again can ask again, and your saved change is no longer listed", [CONFLICTS, "Ambient Temperature (°C): 24 → 18 elsewhere / 24 → 30 yours", THEIRS, "Track: Monza → Spa", "Post-Race (s): 60 new"], compared());
await choose(LOAD);
t("F7 choosing again does no harm", [[], ["18", ""]], [diff({ ...NEWER, metaData: "" }, cfg("event")), edits()]);
await example(); loseAnswer("PUT", SAVE, garbled); await choose(UNCONFLICTED); fetch = realFetch;
t("F7 an unreadable good answer: not known, although it was written, and the edits are kept", ["⚠ Save Not Confirmed", "Save not confirmed", ["30", ""], []], [beside("event"), title(), edits(), diff({ ...NEWER, metaData: "" }, cfg("event"))]);
if (asked()) dialog();

// Saved, but the tab cannot be read afterwards.
for (const [what, act, said] of [["with a conflict", example, "Some of your changes were not saved"],
  ["without one", async () => { await fresh("event", EVENT); type("event", "ambientTemp", "30"); elsewhere("event", (v) => { v.track = "spa"; }); await pressSave("event"); }, "Your changes were added to the newer settings"]]) {
  await act(); done = watch("event");
  answerWith("GET", READ, disk500); await choose(UNCONFLICTED);
  t(`F8 ${what}: saved, then only Try Again`, [said, [1, 1], "Could not load this fileDisk errorTry Again", true], [toastText(), done(), body("event").textContent, !body("event").querySelector(".save-bar")]);
  fetch = realFetch;
  const again = body("event").querySelectorAll("button").find((b) => b.textContent === "Try Again");
  again?.click(); await settle();
  t(`F8 ${what}: Try Again shows the file`, ["Spa", []], [field("event", "track") && shown(field("event", "track")), above("event")]);
}

// Load Newer Settings fails.
for (const [what, fail, reason] of [["no network", () => { offline = true; }, "Failed to fetch."], ["a server error", () => answerWith("GET", READ, disk500), "Disk error."],
  ["an unreadable answer", () => answerWith("GET", READ, garbled), "The server's reply could not be read."]]) {
  await example(); done = watch("event");
  fail(); await choose(LOAD); offline = false; fetch = realFetch;
  t(`F9 ${what}: the dialog stays and says why`, [`Could not load the newer settings: ${reason} Your changes are still in the tab.`, 7, [false, false, false, false]],
    [says().at(-1), compared()?.length, (asked()?.querySelectorAll("button") ?? []).map((b) => Boolean(b.disabled))]);
  t(`F9 ${what}: the tab is as it was`, [["30", ""], [0, 0]], [edits(), done()]);
  await choose(LOAD);
  t(`F9 ${what}: the second try works`, ["no dialog", ["18", "League"], "Newer settings loaded"], [title(), edits(), toastText()]);
}
answerWith("GET", READ + "/problems", disk500);
await fresh("event", EVENT); type("event", "ambientTemp", "30"); elsewhere("event", (v) => { v.track = "spa"; }); await pressSave("event");
answerWith("GET", READ + "/problems", disk500); await choose(UNCONFLICTED); fetch = realFetch;
t("F10 only the request for the warnings fails: no matter", ["Saved ✓", "Spa", "30"], [beside("event"), shown(field("event", "track")), field("event", "ambientTemp").value]);

// Values that the server refuses: the dialog first, then the problem list.
await fresh("event", EVENT); type("event", "rain", "5"); elsewhere("event", (v) => { v.track = "spa"; }); await pressSave("event");
t("F11 refused values: the dialog comes first", "Not saved: Race Weekend has changed", title());
done = watch("event"); await choose(ANYWAY);
t("F11 then the problem list, with the edits kept", ["Not saved", "⚠ Not Saved", "5", "spa", [0, 0]], [title(), beside("event"), field("event", "rain").value, cfg("event").track, done()]);
if (asked()) dialog();

// "Save anyway?" about removed settings comes before the dialog, and is not repeated.
await fresh("event", EVENT); view("event", "Advanced JSON"); rewrite("event", (v) => { delete v.rain; }); elsewhere("event", (v) => { v.track = "spa"; });
confirms.length = 0; confirmAnswer = false; await pressSave("event");
t("F12 Save anyway?, answered with no: nothing else", [1, "no dialog"], [confirms.length, title()]);
confirmAnswer = true; await pressSave("event"); await choose(UNCONFLICTED);
t("F12 answered with yes: once, then the dialog", [2, "Saved ✓", "spa", false], [confirms.length, beside("event"), cfg("event").track, "rain" in cfg("event")]);

// A preset is applied in this page while a save is under way.
await fresh("event", EVENT); type("event", "ambientTemp", "30"); elsewhere("event", (v) => { v.track = "spa"; });
const release = hold();
button(body("event"), "Save").click(); await settle();
showTab("presets"); await settle(); reloadConfigTabs(); await settle();
release(); await settle();
await choose(CANCEL); showTab("event"); await settle();
t("F13 the refused save keeps its edits", ["30", ["Race Weekend"]], [field("event", "ambientTemp")?.value, unsavedTabs()]);
JS
```

### G. Passwords

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/stale_save.js - <<'JS' | node docs/qa_page.js
const OLD = { serverName: "x", adminPassword: "SECRET-old", password: "SECRET-join", maxCarSlots: 5, nested: { dbPassWord: "SECRET-n1", list: [{ PASSWORD: "SECRET-l1" }], a: 1 } };
const answers = [];
const record = () => { fetch = async (to, opts = {}) => { const r = await realFetch(to, opts); if (opts.method) answers.push([r.status, await r.clone().text()]); return r; }; };
/* Everything a node holds: its text and its attributes. */
const all = (node) => (node ? [node, ...node._all()].map((e) => [...e._attrs.values()].join(" ")).join(" ") + node.textContent : "");
const leak = (...texts) => texts.some((s) => s.includes("SECRET"));

await fresh("settings", OLD); record();
type("settings", "adminPassword", "SECRET-mine"); type("settings", "spectatorPassword", "SECRET-spec"); type("settings", "maxCarSlots", "9");
elsewhere("settings", (v) => { v.adminPassword = "SECRET-theirs"; v.password = ""; v.nested.dbPassWord = "SECRET-n2"; v.nested.list[0].PASSWORD = "SECRET-l2"; v.other_password_list = ["SECRET-z"]; });
await pressSave("settings");
t("G1 the comparison", [CONFLICTS, "Admin Password: changed (not shown) elsewhere / changed (not shown) yours", THEIRS, "Join Password: changed (not shown)",
  "nested: " + '{"dbPassWord":"(not shown)","list":[{"PASSWORD":"(not shown)"}],"a":1}'.slice(0, 57) + "… → " + '{"dbPassWord":"changed (not shown)","list":[{"PASSWORD":"changed (not shown)"}],"a":1}'.slice(0, 57) + "…",
  "other_password_list: changed (not shown)", YOURS, "Max Car Slots: 5 → 9", "Spectator Password: changed (not shown)"], compared());
t("G1 no password in the dialog or in the refusal", [409, false], [answers.at(-1)?.[0], leak(all(asked()), answers.at(-1)?.[1] ?? "")]);
await choose(UNCONFLICTED);
t("G2 yours was not saved, and the messages do not hold it", ["⚠ Partly Saved", false], [beside("settings"), leak(toastText())]);
t("G2 the file has the newer password and yours that did not conflict", ["SECRET-theirs", "SECRET-spec", "", 9], [cfg("settings").adminPassword, cfg("settings").spectatorPassword, cfg("settings").password, cfg("settings").maxCarSlots]);
await fresh("settings", OLD); record();
type("settings", "adminPassword", ""); elsewhere("settings", (v) => { delete v.password; v.adminPassword = "SECRET-theirs"; }); await pressSave("settings");
t("G3 an emptied or removed password looks like any other", [CONFLICTS, "Admin Password: changed (not shown) elsewhere / changed (not shown) yours", THEIRS, "Join Password: changed (not shown)"], compared());

// The problem list and a request that is not valid.
await fresh("settings", OLD); record();
type("settings", "adminPassword", "SECRET-mine"); type("settings", "maxCarSlots", "-5"); await pressSave("settings");
t("G4 refused values", [422, false, "Not saved"], [answers.at(-1)?.[0], leak(answers.at(-1)?.[1] ?? "", all(asked())), title()]);
if (asked()) dialog();
view("settings", "Advanced JSON"); edit(area("settings"), '["SECRET-mine"]'); await pressSave("settings");
t("G5 a list instead of settings: the answer does not repeat it", [422, false], [answers.at(-1)?.[0], leak(answers.at(-1)?.[1] ?? "SECRET")]);
JS
t "G6 no password in the logs" 0 "$(cat .qa/data/log/manager.log .qa/app-output.log | grep -c SECRET-)"
```

### H. Names and values (UX 3.3, §5.1)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/stale_save.js - <<'JS' | node docs/qa_page.js
const send = (path, value) => realFetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(value) });
const ALL = {
  settings: [{ carGroup: "GT3", allowAutoDQ: 1, isRaceLocked: 0 }, { carGroup: "FreeForAll", allowAutoDQ: 0, isRaceLocked: 1 },
    ["Car Group: GT3 → FreeForAll", "Auto Disqualify: On → Off", "Lock Race Settings: Off → On"]],
  event: [{ track: "monza", ambientTemp: 24, cloudLevel: 0.3, weatherRandomness: 2, metaData: "x", configVersion: 1, sessions: [{ sessionType: "Q", dayOfWeekend: 2, sessionDurationMinutes: 15 }, { sessionType: "R", dayOfWeekend: 3, sessionDurationMinutes: 60 }] },
    { track: "red_bull_ring", ambientTemp: 18, cloudLevel: 1, weatherRandomness: 5, metaData: "y", configVersion: 2, sessions: [{ sessionType: "P", dayOfWeekend: 1, sessionDurationMinutes: 15 }, { sessionType: "R", dayOfWeekend: 3, sessionDurationMinutes: 45 }] },
    ["Track: Monza → Red Bull Ring", "Ambient Temperature (°C): 24 → 18", "Cloud Level: Light Clouds → Overcast", "Weather Randomness: 2 — realistic → 5 — dramatic", "Meta Data: X → Y", "configVersion: 1 → 2",
      "Session 1 › Type: Qualifying → Practice", "Session 1 › Day: Saturday → Friday", "Session 2 › Duration (min): 60 → 45"]],
  entrylist: [{ forceEntryList: 0, entries: [{ drivers: [{ playerID: "S1" }] }, { drivers: [{ playerID: "S2", driverCategory: 0, nationality: 2, lastName: "ab_c" }], forcedCarModel: 32, ballastKg: 1, overrideDriverInfo: 0, overrideCarModelForCustomCar: 1, isServerAdmin: 1 }] },
    { forceEntryList: 1, entries: [{ drivers: [{ playerID: "S1" }] }, { drivers: [{ playerID: "S3", driverCategory: 3, nationality: 14, lastName: "abc" }], forcedCarModel: 30, ballastKg: 2, overrideDriverInfo: 1, overrideCarModelForCustomCar: 0, isServerAdmin: 0 }] },
    ["Force Entry List: Off → On", 'Entry 2 › Driver 1 › Steam64 ID: "S2" → "S3"', "Entry 2 › Driver 1 › Category: Bronze → Platinum", "Entry 2 › Driver 1 › Nationality: Germany → Argentina", 'Entry 2 › Driver 1 › Last Name: "ab_c" → "abc"',
      "Entry 2 › Car: Ferrari 296 GT3 → BMW M4 GT3", "Entry 2 › Ballast (kg): 1 → 2", "Entry 2 › Override Driver Info: Off → On", "Entry 2 › Override Custom Car Model: On → Off", "Entry 2 › Server Admin: On → Off"]],
  bop: [{ entries: [{ track: "spa", carModel: 3, ballastKg: 5, restrictor: 1 }] }, { entries: [{ track: "imola", carModel: 32, ballastKg: 6, restrictor: 2 }] },
    ["Entry 1 › Track: Spa → Imola", "Entry 1 › Car: Audi R8 LMS → Ferrari 296 GT3", "Entry 1 › Ballast (kg): 5 → 6", "Entry 1 › Restrictor (%): 1 → 2"]],
};
/* The lines of a preset's Preview, without headings and the count. */
async function preview(label) {
  await fresh("presets");
  const card = body("presets").querySelectorAll(".preset-card").find((c) => c.querySelector("strong").textContent === label);
  if (!card) return "no such preset";
  button(card, "Preview").click(); await settle();
  return card.querySelector(".preview").children.map(line);
}
for (const [name, [old, now, lines]] of Object.entries(ALL)) {
  setCfg(name, old);
  await send("/api/presets", { name: "h-" + name, label: "H " + name, configs: { [name]: now }, overwrite: true });
  t(`H1 ${name}: in Preview`, lines, (await preview("H " + name)).slice(1, -1));
  await fresh(name, old); setCfg(name, now); await pressSave(name);
  t(`H1 ${name}: in the dialog, changed elsewhere`, [THEIRS, ...lines, YOURS, NONE], compared());
  // The same change as the user's own, typed as text, and something else changed elsewhere.
  await fresh(name, old); view(name, "Advanced JSON"); rewrite(name, (v) => Object.assign(v, now)); elsewhere(name, (v) => { v.other = 1; }); await pressSave(name);
  t(`H1 ${name}: in the dialog, yours`, [THEIRS, "other: 1 new", YOURS, ...lines], compared());
}

// Values that need care. Preview counts 1 → true as a change; a save does not.
setCfg("eventRules", { isRefuellingAllowedInRace: 1, mandatoryPitstopCount: 1 });
await send("/api/presets", { name: "h-same", label: "H same", configs: { eventRules: { isRefuellingAllowedInRace: true, mandatoryPitstopCount: 1 } } });
t("H2 two values that look the same in the form are shown as in the file", ["Race Rules", "Refuelling Allowed: 1 → true", "1 change — everything else stays as it is."], await preview("H same"));
setCfg("event", { ...EVENT, cloudLevel: 0.35, track: "new_track" });
await send("/api/presets", { name: "h-odd", label: "H odd", configs: { event: { cloudLevel: 0.3, track: "monza", metaData: "" } } });
t("H3 values without an option, and emptied text", ["Cloud Level: 0.35 → Light Clouds", "Track: New Track → Monza", "Meta Data: League → —"], (await preview("H odd")).slice(1, -1));

// The heads of the tables and the labels of the cards, as before this change.
const HEADS = {
  sessions: ["Type", "Day", "Hour", "Duration (min)", "Time Multiplier"], bop: ["Track", "Car", "Ballast (kg)", "Restrictor (%)"],
  drivers: ["Steam64 ID", "First Name", "Last Name", "Short Name", "Category", "Nationality"],
  card: ["Race Number", "Car", "Ballast (kg)", "Restrictor (%)", "Grid Position", "Custom Car", "Override Custom Car Model", "Override Driver Info", "Server Admin"] };
const TIPS = {
  sessions: ["P = Practice, Q = Qualifying, R = Race", "Which weekend day the session runs on — affects grip and weather simulation", "Session start hour (0-23)", "Session length in minutes", "How fast session time advances relative to real time (0-24)"],
  bop: ["Circuit this BoP entry applies to", "Car model this BoP entry applies to", "Kilograms added for this track/car combination", "Engine power reduction in %"],
  drivers: ["Player's Steam ID with an 'S' in front, e.g. S76561198000000000", "Used when overriding driver info", "Used when overriding driver info", "In-car HUD name, used when overriding driver info", "Driver rating category (bronze to platinum)", "Not in the Kunos handbook, so the game may ignore it"],
  card: ["1–998, blank = driver picks", null, "-40 to 100", "0–20", "blank = auto without qualy", "livery file in cfg/cars/", "Only used with a Custom Car. On: everyone drives the car model in that file. Off: the driver picks the car, and only the team name and livery are applied.",
    "Use the names and category below instead of the player's own", "Automatically elevated to server admin when this driver joins"] };
await fresh("event", EVENT); await fresh("bop", ALL.bop[0]); await fresh("entrylist", ALL.entrylist[0]); await open("event"); await open("bop"); await open("entrylist");
const label = (n) => n.childNodes[0]?.textContent.trim() ?? "", tip = (n) => n.querySelector(".tip-text")?.textContent ?? null;
const card = document.querySelector("#entrylist-entries").children[1];
const found = { sessions: document.querySelectorAll("#sessions-table th"), bop: document.querySelectorAll("#bop-table th"), drivers: card.querySelectorAll("th"), card: card.querySelectorAll("label") };
for (const [where, nodes] of Object.entries(found)) {
  t(`H4 ${where}: names`, HEADS[where], nodes.map(label).filter(Boolean));
  t(`H4 ${where}: hints`, TIPS[where], nodes.filter(label).map(tip));
}
t("H4 the number of columns", [6, 5, 8], [found.sessions.length, found.bop.length, found.drivers.length]);
const force = document.querySelector("#forceEntryList").parentNode.querySelector("label");
t("H4 Force Entry List", ["Force Entry List", "Reject drivers not on the list — private servers only"], [label(force), tip(force)]);
JS
```

### I. The page and the server agree on what is the same setting

20,000 random pairs. Half of them differ in one place only, or in ways that must not count.

```sh
. .qa/env.sh
PY=.venv/bin/python
[ -x "$PY" ] || PY="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/.venv/bin/python"
PYTHONDONTWRITEBYTECODE=1 "$PY" - <<'PY'
import copy, json, random, sys
sys.path.insert(0, ".")
try:
    from app.config_compare import same, without_passwords
except ImportError:
    sys.exit("FAIL I1 app/config_compare.py is there: expected [yes], got [no]")
random.seed(49)
LEAVES = [0, 1, -1, -0.0, 1.0, 2.0, 0.1, 0.30000000000000004, 1e-7, 1e15, 2**53 - 1, True, False, None, "", "1", "true", "é😀", "a", "a ", " a", "\n", "\u2028"]
KEYS = ["a", "b", "B", "2", "10", "é", "😀", "password", "myPassWord", "list"]

def value(depth=0):
    r = random.random()
    if depth > 3 or r < 0.4:
        return random.choice(LEAVES)
    if r < 0.7:
        return [value(depth + 1) for _ in range(random.randint(0, 3))]
    return {random.choice(KEYS): value(depth + 1) for _ in range(random.randint(0, 4))}

def alike(v):
    """The same settings, written differently."""
    if isinstance(v, dict):
        items = [(k, alike(x)) for k, x in v.items() if x is not None] + [("none" + str(n), None) for n in range(random.randint(0, 1))]
        random.shuffle(items)
        return dict(items)
    if isinstance(v, list):
        return [alike(x) for x in v]
    if isinstance(v, bool):
        return random.choice([v, int(v), float(v)])
    return float(v) if isinstance(v, int) and random.random() < 0.5 else v

def nearly(v):
    """One place changed."""
    v = copy.deepcopy(v)
    if isinstance(v, (dict, list)) and v:
        k = random.choice(list(v) if isinstance(v, dict) else range(len(v)))
        v[k] = nearly(v[k])
        return v
    return random.choice(LEAVES)

rows, wrong = [], 0
for n in range(20000):
    a = value()
    b = [value, lambda: alike(a), lambda: nearly(a), lambda: nearly(alike(a))][n % 4]()
    wrong += n % 4 == 1 and not same(a, b)
    rows.append([a, b, same(a, b), without_passwords(a, b)])
json.dump(rows, open(".qa/pairs.json", "w"))
print("PASS" if not wrong else "FAIL", "I1 the server takes other layouts of a value as the same")
share = sum(r[2] for r in rows) / len(rows)
print("PASS" if 0.2 < share < 0.6 else "FAIL", "I1 the pairs hold both kinds")
PY
cat docs/qa_fixtures/stale_save.js - <<'JS' | node docs/qa_page.js
let pairs = []; try { pairs = JSON.parse(readFile(".qa/pairs.json")); } catch { /* reported by the count */ }
t("I2 pairs", 20000, pairs.length);
const known = typeof sameSetting === "function" && typeof withoutPasswords === "function";
t("I2 the page agrees on what is the same", known ? [] : "sameSetting()", known ? pairs.filter(([a, b, same]) => sameSetting(a, b) !== same).slice(0, 3) : "not there");
t("I3 and on what is left of a value with passwords", known ? [] : "withoutPasswords()", known ? pairs.filter(([a, b, , want]) => JSON.stringify(withoutPasswords(a, b)) !== JSON.stringify(want)).slice(0, 3) : "not there");
JS
rm -f .qa/pairs.json
```

### J. Preview is otherwise as it was (R19 to R21)

I2 to I5 in [entry-list-settings-test-plan.md](entry-list-settings-test-plan.md) check the names of rows, the limit of 50 and "No changes". These add the rest. Only the names and the values of UX 3.3 may differ from the app before this change.

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/stale_save.js - <<'JS' | node docs/qa_page.js
const LIVE = { settings: { carGroup: "GT3" }, event: { rain: 0.1, metaData: "abc", x: null, sessions: [{ sessionType: "Q" }] }, eventRules: { tyreSetCount: 4 },
  entrylist: { entries: [{ drivers: [{ playerID: "S1", firstName: "Jo_e" }] }] } };
const configs = { event: { sessions: [{ sessionType: "Q", hourOfDay: 9 }, { sessionType: "R" }], unknown_key: "<b>some_text</b>", rain: 0.2, metaData: "b_c", x: null, long: "y".repeat(80) },
  eventRules: { tyreSetCount: 4 }, entrylist: { entries: [{ drivers: [{ playerID: "S1", firstName: "<i>Al_x</i>" }] }] }, settings: { carGroup: "GT4", dumpEntryList: 1 } };
for (const [name, value] of Object.entries(LIVE)) setCfg(name, value);
async function show(p) {
  const card = document.createElement("div"), btn = document.createElement("button");
  await togglePreview(p, card, btn);
  return card.querySelector(".preview");
}
let box = await show({ configs });
t("J1 sections and rows in the order of the preset; new, quotes, cut text, count", ["Race Weekend", "Session 1 › Hour: 9 new", 'Session 2: {"sessionType":"R"} new', "unknown_key: <B>Some Text</B> new", "Rain: 0.1 → 0.2", "Meta Data: Abc → B C",
  `long: ${"Y" + "y".repeat(56)}… new`, "Entry List", 'Entry 1 › Driver 1 › First Name: "Jo_e" → "<i>Al_x</i>"', "Race Options", "Car Group: GT3 → GT4", "Dump Entry List: On new", "9 changes — everything else stays as it is."], box.children.map(line));
t("J2 text is text, and no words or tags that only the dialog has", [0, 0, 0, 0], ["b", "i", ".sr-only", ".gone"].map((s) => box.querySelectorAll(s).length));
box = await show({ configs: { event: { metaData: "" }, eventRules: { tyreSetCount: 4 } } });
t("J3 one change, emptied text", ["Race Weekend", "Meta Data: Abc → —", "1 change — everything else stays as it is."], box.children.map(line));
setCfg("event", "{ broken");
box = await show({ configs });
t("J4 a file that cannot be read is named, not compared", [true, 0, "3 changes — everything else stays as it is."],
  [box.children[1].textContent.startsWith("Current Race Weekend: event.json is not valid JSON"), box.children.map(line).filter((l) => l.startsWith("Session")).length, box.children.at(-1).textContent]);
JS
```

### K. No question when nothing is undone (UX 2 and 4, R1 to R5)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/stale_save.js - <<'JS' | node docs/qa_page.js
const sent = async (act) => { const from = requests.length; await act(); return requests.slice(from); };
// A normal save is one request, and three in a row work in each view.
for (const label of ["Form", "Advanced JSON"]) {
  await fresh("event", EVENT);
  if (label !== "Form") view("event", label);
  for (const temp of [30, 31, 32]) {
    const done = watch("event");
    if (label === "Form") type("event", "ambientTemp", String(temp)); else rewrite("event", (v) => { v.ambientTemp = temp; });
    const made = await sent(() => pressSave("event"));
    t(`K1 ${label}, ${temp}: one request, saved, one backup, one log line`, [["PUT /api/config/event/save"], "Saved ✓", "event saved", "no dialog", temp, [1, 1]],
      [made, beside("event"), toastText(), title(), cfg("event").ambientTemp, done()]);
  }
  view("event", label === "Form" ? "Advanced JSON" : "Form");
  t(`K2 ${label}: the other view shows it`, [32, "32"], [JSON.parse(area("event").value).ambientTemp, field("event", "ambientTemp").value]);
  await pressSave("event");
  t(`K2 ${label}: and saves without a question`, ["Saved ✓", "no dialog", 32], [beside("event"), title(), cfg("event").ambientTemp]);
}
// New rows, saved twice.
await fresh("event", EVENT);
for (const n of [3, 4]) {
  button(body("event"), "+ Add Session").click(); await pressSave("event");
  t(`K3 a new session, ${n} in all`, ["Saved ✓", "no dialog", n], [beside("event"), title(), cfg("event").sessions.length]);
}
// The file changed, but nothing in it would be undone.
for (const [what, now] of [["only the layout", JSON.stringify(Object.fromEntries(Object.entries(EVENT).reverse()), null, 7)], ["true, 1.0 and null", JSON.stringify({ ...EVENT, nothing: null }).replace('"configVersion":1', '"configVersion":true').replace('"timeMultiplier":1', '"timeMultiplier":1.0')],
  ["the same change", { ...EVENT, ambientTemp: 30 }]]) {
  await fresh("event", EVENT); type("event", "ambientTemp", "30"); setCfg("event", now); await pressSave("event");
  t(`K4 ${what}: no question`, ["no dialog", "Saved ✓", 30], [title(), beside("event"), cfg("event").ambientTemp]);
}
await fresh("event", EVENT); type("event", "ambientTemp", "30"); pick(field("event", "track"), "Spa"); elsewhere("event", (v) => { v.track = "spa"; }); await pressSave("event");
t("K4 the newer value was entered here as well: no question", ["no dialog", "Saved ✓", 30], [title(), beside("event"), cfg("event").ambientTemp]);
// The tab is locked while a save is under way.
await fresh("event", EVENT); type("event", "ambientTemp", "30");
const release = hold(); button(body("event"), "Save").click(); await settle();
t("K5 locked while saving", ["Saving…", false], [beside("event"), edit(field("event", "ambientTemp"), "31")]);
release(); await settle();
t("K5 open afterwards", ["Saved ✓", true], [beside("event"), edit(field("event", "ambientTemp"), "31")]);
JS
code() { q -o /dev/null -w '%{http_code}' "$@"; }
t "K6 a script that uses the old request still replaces the whole file" "200 1" "$(code -X PUT -H 'Content-Type: application/json' -d '{"data":{"entries":[],"old":1}}' $U/api/config/bop) $(iconv -f utf-16 -t utf-8 .qa/data/cfg/bop.json | grep -c '"old": 1')"
t "K7 the version is in a header, and the answer is the file" "1 1" "$(q -D - -o .qa/out.json $U/api/config/bop | grep -ci '^x-config-version: settings-') $(grep -c '^{"entries":\[\],"old":1}$' .qa/out.json)"
```

### L. The text beside Save fades

"Saved ✓" fades after 3.5 seconds and is then emptied; every other text stays until it is replaced. The timers are real, so each config tab holds one case and they all share one wait.

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/stale_save.js - <<'JS' | node docs/qa_page.js
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const until = (at) => sleep(Math.max(0, at - Date.now()));
const span = (tab) => body(tab).querySelector(".save-bar .muted");
const fading = (tab) => span(tab).classList.contains("fading");
const seen = (...tabs) => tabs.map((tab) => [beside(tab), fading(tab)]);
const FULL = ["Saved ✓", false], GONE = ["", false];
const json = (tab, change) => { view(tab, "Advanced JSON"); rewrite(tab, change); };

// Not open(), which forgets the other tabs, so that their next save would draw them again.
const visit = async (tab) => { showTab(tab); await settle(); };

// Texts that stay. Two of them follow a save that worked, whose timer must not remove them.
await visit("entrylist"); await pressSave("entrylist");
json("entrylist", (v) => { v.forceEntryList = "x"; }); await pressSave("entrylist"); dialog();
await visit("bop"); await pressSave("bop");
offline = true; await pressSave("bop"); offline = false;
await visit("assistRules");
json("assistRules", (v) => { v.stabilityControlLevelMax = 30; v.disableAutosteer = 0; });
elsewhere("assistRules", (v) => { v.stabilityControlLevelMax = 60; });
await pressSave("assistRules"); await choose(UNCONFLICTED);
const STAYING = [["⚠ Partly Saved", false], ["⚠ Not Saved", false], ["⚠ Failed to fetch", false]];
t("L1 the texts that are to stay", STAYING, seen("assistRules", "entrylist", "bop"));

// Texts that go: Save Anyway, Save Unconflicted Changes, then Form and Advanced JSON.
const first = Date.now();
await visit("configuration");
json("configuration", (v) => { v.maxConnections = 30; });
elsewhere("configuration", (v) => { v.lanDiscovery = 1; });
await pressSave("configuration"); await choose(ANYWAY);
await visit("settings");
json("settings", (v) => { v.maxCarSlots = 10; });
elsewhere("settings", (v) => { v.serverName = "Other"; });
await pressSave("settings"); await choose(UNCONFLICTED);
await visit("event"); await pressSave("event");
await visit("eventRules"); view("eventRules", "Advanced JSON"); await pressSave("eventRules");
await until(first + 2800);
t("L2 still there after about 3 seconds", [FULL, FULL, FULL, FULL], seen("configuration", "settings", "event", "eventRules"));

// A second save, during the wait in Form and during the fade in Advanced JSON.
const second = Date.now();
await pressSave("event");
for (const end = Date.now() + 3000; !fading("eventRules") && Date.now() < end;) await sleep(20);
t("L3 the text fades before it is emptied", ["Saved ✓", true], seen("eventRules")[0]);
const third = Date.now();
await pressSave("eventRules");
t("L3 saved during the fade: fully visible at once", [FULL], seen("eventRules"));
await until(second + 3000);
t("L4 saved again: there for the full time", [FULL, FULL], seen("event", "eventRules"));
t("L5 gone after Save Anyway and after Save Unconflicted Changes", [GONE, GONE], seen("configuration", "settings"));
await until(third + 5500);
t("L6 gone in Form and in Advanced JSON", [GONE, GONE], seen("event", "eventRules"));
t("L7 the other texts stay", STAYING, seen("assistRules", "entrylist", "bop"));

// Edits.
json("assistRules", (v) => { v.disableAutosteer = 1; });
rewrite("entrylist", (v) => { v.forceEntryList = 1; });
edit(body("bop").querySelector('input[type="number"]'), "11");
t("L8 an edit leaves the other texts", STAYING, seen("assistRules", "entrylist", "bop"));
await pressSave("event");
t("L9 Form: there after a save", [FULL], seen("event"));
type("event", "ambientTemp", "31");
t("L9 Form: an edit removes it at once", [GONE], seen("event"));
await pressSave("eventRules");
t("L10 Advanced JSON: there after a save", [FULL], seen("eventRules"));
rewrite("eventRules", (v) => { v.tyreSetCount = 5; });
t("L10 Advanced JSON: an edit removes it at once", [GONE], seen("eventRules"));
JS
```

## 4. Browser tests

Only what the command line cannot show. Run `reset ""` first. For the widths use `resize_window`, then reload.

**A change from elsewhere:** a second tab of the browser, or this in the console, which writes past the check as an old page would. `null` removes a setting:

```js
const elsewhere = async (name, change) => {
  const data = { ...(await (await fetch("/api/config/" + name)).json()), ...change };
  for (const k of Object.keys(data)) if (data[k] === null) delete data[k];
  return (await fetch("/api/config/" + name, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ data }) })).status;
};
```

**The example:** run `await elsewhere("event", { track: "monza", ambientTemp: 24, metaData: "League", postRaceSeconds: null })`, reload, open Race Weekend, type 30 as the temperature and empty Meta Data. Then `await elsewhere("event", { track: "spa", ambientTemp: 18, postRaceSeconds: 60 })`, and Save.

**Snippet 1**, with the dialog open, for the layout:

```js
(() => {
  const d = document.querySelector("dialog"), r = (e) => e.getBoundingClientRect(), page = document.documentElement;
  const buttons = [...d.querySelectorAll(".dialog-actions button")], rows = d.querySelector(".newer-changes");
  return { focus: document.activeElement.textContent, top: d.scrollTop, sideways: [d, rows, page].map((e) => e && e.scrollWidth - e.clientWidth),
    buttons: buttons.map((b) => [b.textContent, Math.round(r(b).left), Math.round(r(b).top), Math.round(r(b).width), Math.round(r(b).height)]),
    rows: rows && [rows.clientHeight, rows.scrollHeight] };
})()
```

| ID | Do this | Expected |
| --- | --- | --- |
| W1 | Two browser tabs on Race Weekend, both showing Monza. In the first choose Spa and save. In the second type another temperature and save, then **Save Unconflicted Changes** | The second tab shows the dialog, and the first tab's Spa is still in the file. Afterwards it shows Spa and the new temperature, "Saved ✓", a green toast and nothing new above Form and Advanced JSON |
| W2 | The example at desktop width. Snippet 1 | The dialog looks like the mock-up in UX 3.1: conflicts first, headings, tags in different colours, old values crossed out. The four buttons are in one row, in the order Save Unconflicted Changes (red), Load Newer Settings, Save Anyway, Cancel. `focus` is Cancel, `top` is 0, `sideways` is 0 everywhere |
| W3 | The example at 760, 375 and 320 px, each after a reload. Snippet 1, and scroll the dialog to its end | The buttons are stacked in the same order, full width, at least 44 px high. Names are above their values, and closer to them than to the next name. In the conflict both values with their tags are below one name. `sideways` is 0. `top` is 0 |
| W4 | The example. Press Enter at once. Save again, press Escape | Both close it. Nothing is saved, "⚠ Not Saved", and 30 is still typed. The focus is on Save |
| W5 | The example, but with a real double click on Save | The dialog stays open, and no button was pressed. The file has 18 |
| W6 | The dialog of the example, keyboard only: press Tab from Cancel through the whole dialog | Comparison, then Save Unconflicted Changes, Load Newer Settings, Save Anyway, Cancel, each with a visible focus |
| W7 | Save an entry list of 60 cars, reload, change every race number with `elsewhere`, save. Focus the comparison and press the down arrow. Also at 375 px | At most 50 rows, then "…and 10 more". Only the comparison scrolls, with the arrow keys too, and the texts and the buttons stay close. Snippet 1: the first number of `rows` is smaller than the second |
| W8 | Slow the answers: `const f = window.fetch; window.fetch = async (...a) => { await new Promise((r) => setTimeout(r, 4000)); return f(...a); }`. Open the dialog, choose Save Anyway, press Escape five times. Repeat with Load Newer Settings. Reload afterwards | "Saving…" and "Loading…" appear, the buttons look disabled, and the dialog stays or comes straight back until it is done |
| W9 | The example, Save Unconflicted Changes | "⚠ Partly Saved" and the red toast "Some of your changes were not saved". The focus is on Save: `document.activeElement.textContent`. The tab shows 18. Nothing is above Form and Advanced JSON |
| W10 | The example, and look at the texts. Load Newer Settings. Then once without any edit of your own | "⚠ Load Newer Settings discards your changes and shows the newer settings." is yellow, like the text about Save Anyway. The text about Save Unconflicted Changes is not, and ends with "Conflicts keep the newer value, and yours is discarded." Without edits the Load text is not yellow. Both times: the toast "Newer settings loaded", nothing beside Save, nothing above Form and Advanced JSON, and the focus is on Form |
| W11 | As W10, saved from Advanced JSON. Then Save Unconflicted Changes there, without a conflict | You stay in Advanced JSON, with the newer text. The focus is on Advanced JSON, then in the second case on Save |
| W13 | Type 300 letters without a space as Meta Data, against a newer Meta Data, and save. At 320 px too | The dialog cuts the text after 57 letters and wraps it inside the frame. Nothing scrolls sideways |
| W14 | The example, with a screen reader or the accessibility tree (`read_page`) | The dialog has the title as its name and the first text as its description. A row reads "from Monza to Spa". The words for screen readers are not visible, also at 320 px |
| W15 | Server: type a new Admin Password against a newer one, save. Search the dialog: `document.querySelector("dialog").outerHTML`. Then Load Newer Settings | "Admin Password: changed (not shown)" twice, once as "elsewhere" and once as "yours". No password. Nothing above Form and Advanced JSON afterwards |
| W16 | `python3 -c "open('.qa/data/cfg/event.json','w').write('{ broken')"` with an edited tab open, save, Load Newer Settings. Repair the text, but break the file differently first, and save | The texts of UX 3.4, and the one about Load Newer Settings is yellow in both dialogs. After loading, only the message about the broken file is above Form and Advanced JSON, the focus is on Advanced JSON, and Form is greyed out. In the second dialog there is no comparison, and the warning about your text is yellow |
| W17 | Presets, Preview of Source Preset at desktop width and at 375 px | Friendly names and values, such as "Track", "Monza → Spa", in the layout of before. No tags but "new" |
| W18 | Race Weekend, Entry List and Balance of Performance: look at all heads and labels and open three of their hints | Nothing differs from before |
| W19 | Read the console messages | No errors, apart from the 409 answers themselves |
| W20 | The example, Save Unconflicted Changes. Type 0.4 as Rain, `await elsewhere("event", { cloudLevel: 0.6 })`, Save, Load Newer Settings. Switch to another tab and back | The first dialog says that yours is discarded, the second that your changes are. Afterwards 18 and the old Rain, the toast "Newer settings loaded", and nothing above Form and Advanced JSON, also after coming back |
| W21 | Race Weekend: click Save and watch the text beside it. Then Save again, and while the text is fading (about 3.5 seconds later) click Save once more. Then Save and change a setting at once. The same in Advanced JSON | "Saved ✓" stays about 3.5 seconds, fades smoothly over about half a second and is gone. Saved during the fade, it is fully visible at once and stays for the full time. A change of a number, a list or a tick box, or typing in the text, removes it at once |
| W22 | At desktop width and at 375 px (reload after resizing): click Save, note `JSON.stringify([...document.querySelectorAll("#body-event .save-bar, #body-event .save-bar button")].map((e) => e.getBoundingClientRect()))` while the text shows, and again when it is gone. The same for Change Password on the Account tab, after changing the password | Both are the same: neither the bar nor the button moves or changes its size, and nothing below them moves. "Password Updated ✓" fades like "Saved ✓" |

Then the browser steps of the older plans that this change touches:

| Plan | IDs | Why |
| --- | --- | --- |
| `failed-load-test-plan.md` | W1 to W4 | Loading a tab is split up |
| `config-validation-test-plan.md` | F1 to F4, F9 to F13, F15 | Saving, the problem list, repair mode, "Save anyway?", Preview of an unreadable file |
| `track-car-lists-test-plan.md` | W1 to W3, W5, W6, W8, W10, W11 | Saving, the lock, focus after a save, widths of the tables |
| `value-ranges-test-plan.md` | W1 to W5, W9 | Warnings, refused and repeated saves |
| `entry-list-settings-test-plan.md` | W4, W6 to W10 | Heads and labels of the cards, saving, Preview |
| `apply-dialog-test-plan.md` | W1, W3, W9, W11 | Shared styles, unsaved changes |
| `preset-import-export-test-plan.md` | F18, F22 | Preview |

## 5. What this plan cannot cover

- Another program that writes in the milliseconds between the check and the write (§4.2).
- A real phone, a real screen reader, and browsers other than the one used.
- More than one server process: the lock works within one.
- A real connection that drops: F2, F6 and F7 imitate it.

## 6. Report

Report in your reply: the commit tested, PASS / FAIL / NOT RUN per ID, steps and evidence for each failure, and a verdict. Put longer notes in `.claude/run/qa.md`, because `clean` deletes `.qa/`. Do not record results in this plan. Blockers are: a newer setting undone without a question, an edit that is neither saved nor still in the tab although the dialog did not say that it would be discarded, "Saved ✓" for a save that left something out, and a password anywhere in the dialog, a refusal or the log.
