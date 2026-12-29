# Items removed in Advanced JSON: QA test plan

For an AI agent checking an implementation of [nested-removals-design.md](nested-removals-design.md) ([issue #22](https://github.com/Crooked-One/matts-acc-manager/issues/22)). "§" refers to its sections, and §B1 to §B23 to the behaviours in its section 6.1. The checks have numbers of their own. "UX", UX-1 to UX-16 and R1 to R12 refer to [nested-removals-ux.md](nested-removals-ux.md).

The feature in two sentences: if a deletion in Advanced JSON leaves a file with fewer sessions, car entries, drivers or BoP entries, Save asks first in a dialog of the app and says how many go. Settings that a save removes or resets are named in the same dialog, and no save uses the browser's own pop-up any more.

## 1. Start and stop the test copy

```bash
python3 docs/qa_server.py start ""    # http://127.0.0.1:8390, sign in with admin / admin
python3 docs/qa_server.py stop
```

`restart` loads backend changes. `reset ""` restores the test data. `clean` stops it and deletes `.qa/`. If port 8390 is in use, set `QA_PORT=8391` for every command.

- Use `127.0.0.1`, not `localhost`, which shares its login cookie with the dev server.
- Report problems; do not fix them. Do not edit app code or `./data`.
- One agent per checkout at a time. Run `clean` when finished.

**Test data:** each check writes the file it needs. [nested_removals.js](qa_fixtures/nested_removals.js) holds a weekend with three sessions, one with one session, an entry list of three cars with four drivers, and two BoP entries.

## 2. Check first

- **A session deleted in the text is asked about, from the text and, after several switches, from the form. The same removal with ✕ is not (A).** Nothing is sent before Save is chosen.
- **The number is what the file loses (B, C)**, also when the text and the form removed something each.
- **Sessions that the form fills in again are named as reset, also when the file had one (D).** Otherwise it is lost silently.
- **One dialog at a time (F)**, and the tab is not loaded again behind it.
- **The second click of a double click reaches nothing (W6, W7)**, neither in the dialog nor on the page behind.

## 3. Command-line tests

```bash
python3 docs/qa_run.py checks docs/nested-removals-test-plan.md
```

Then the tests of the other impacted areas. No Python test file: the server does not change.

| Plan | Groups |
| --- | --- |
| `missing-settings` | A C E F G |
| `track-car-lists` | F H I M |
| `stale-save` | C D F K M |
| `untrue-replies` | A F |
| `config-validation` | M |
| `entry-list-settings` | C D I |
| `safe-config-writes` | B |

The helpers come from [stale_save.js](qa_fixtures/stale_save.js), [untrue_replies.js](qa_fixtures/untrue_replies.js) and [nested_removals.js](qa_fixtures/nested_removals.js). `asks()` presses Save, compares every text of the dialog and checks that nothing is sent or written yet. `savesAtOnce()` presses Save and expects no dialog. **Every dialog must be answered:** the tab is locked while one is open.

### A. The central check (§B1 to §B4)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/{stale_save,untrue_replies,nested_removals}.js - <<'JS' | node docs/qa_page.js
const E = "event", TWO = { ...THREE, sessions: THREE.sessions.slice(1) };

await fresh(E, THREE); inText(E, (v) => { v.sessions.shift(); });
await asks("A1 deleted and saved in the text", E, ["1 session"]);
t("A1 the buttons, Save red, Cancel last", ["Save*", "Cancel"], choices());
await agreed("A1", E);
holds("A1 the file has the two others", E, TWO);

await fresh(E, THREE);
const from = requests.length;
inText(E, (v) => { v.sessions.shift(); }); view(E, FORM); view(E, TEXT); view(E, FORM);
t("A2 switching asks nothing, sends nothing and is no save", ["no dialog", [], [], "", ["Race Weekend"]], [title(), [...confirms], requests.slice(from), beside(E), unsavedTabs()]);
await asks("A2 deleted in the text, saved from the form after several switches", E, ["1 session"]);
await agreed("A2", E);
holds("A2 the file has the two others", E, TWO);

for (const [what, act] of [
  ["at once", () => {}],
  ["after two switches", () => { view(E, TEXT); view(E, FORM); }],
  ["after another edit in the text", () => { inText(E, (v) => { v.rain = 0.5; }); view(E, FORM); }],
  ["after an edit of a session in the text", () => { inText(E, (v) => { v.sessions[0].sessionDurationMinutes = 25; }); view(E, FORM); }],
]) {
  await fresh(E, THREE); cross(0); act();
  await savesAtOnce(`A3 removed with ✕, saved from the form ${what}`, E);
  t(`A3 ${what}: two sessions are left`, 2, cfg(E).sessions.length);
}

await fresh(E, THREE); cross(0); view(E, TEXT);
await asks("A4 removed with ✕, saved from the text", E, ["1 session"]);
await agreed("A4", E);
JS
```

### B. Who removed how many (§B5 to §B9, §B16)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/{stale_save,untrue_replies,nested_removals}.js - <<'JS' | node docs/qa_page.js
const E = "event", add = () => button(body(E), "+ Add Session").click();
const first = (v) => { v.sessions.shift(); }, extra = (n) => ({ hourOfDay: 10 + n, dayOfWeekend: 1, timeMultiplier: 1, sessionType: "P", sessionDurationMinutes: 10 });

// In each case the save is from the form. `lines`: what must be asked, or null for no question.
for (const [id, act, lines, left] of [
  ["B1 one deleted in the text, then one with ✕", () => { inText(E, first); view(E, FORM); cross(1); }, ["2 sessions"], 1],
  ["B2 one with ✕, then one deleted in the text", () => { cross(2); inText(E, first); view(E, FORM); }, ["2 sessions"], 1],
  ["B3 deleted and put back in the text", () => { inText(E, first); view(E, FORM); inText(E, (v) => { v.sessions.unshift(copyOf(THREE.sessions[0])); }); view(E, FORM); }, null, 3],
  ["B4 deleted in the text, one added in the form", () => { inText(E, first); view(E, FORM); add(); }, null, 3],
  ["B5 two deleted in the text, one added in the form", () => { inText(E, (v) => { v.sessions.splice(1, 2); }); view(E, FORM); add(); }, ["1 session"], 2],
  ["B6 deleted one by one, in two visits to the text", () => { inText(E, first); view(E, FORM); inText(E, (v) => { v.sessions.pop(); }); view(E, FORM); }, ["2 sessions"], 1],
  ["B7 two added in the text and removed with ✕, then one deleted in the text",
    () => { inText(E, (v) => { v.sessions.push(extra(1), extra(2)); }); view(E, FORM); cross(4); cross(3); inText(E, first); view(E, FORM); }, ["1 session"], 2],
  ["B8 the list emptied, another field edited in the form, the list put back in the text, then ✕",
    () => { inText(E, (v) => { v.sessions = []; }); view(E, FORM); type(E, "ambientTemp", "30"); inText(E, (v) => { v.sessions = copyOf(THREE.sessions); }); view(E, FORM); cross(0); }, null, 2],
  ["B9 more added in the form than the text deleted", () => { inText(E, first); view(E, FORM); add(); add(); }, null, 4],
]) {
  await fresh(E, THREE); act();
  if (lines) { await asks(id, E, lines); await agreed(id, E); } else await savesAtOnce(id, E);
  t(`${id}: the sessions in the file`, left, cfg(E).sessions.length);
}

// Items that only change (UX-4, UX-11).
for (const [what, change] of [
  ["edited", (v) => { v.sessions[0].sessionDurationMinutes = 20; }],
  ["reordered", (v) => { v.sessions.reverse(); }],
  ["one replaced by another", (v) => { v.sessions[0] = extra(3); }],
  ["one added", (v) => { v.sessions.push(extra(3)); }],
  ["a setting deleted inside a session that stays", (v) => { delete v.sessions[0].timeMultiplier; }],
]) for (const from of [TEXT, FORM]) {
  await fresh(E, THREE); inText(E, change);
  const want = JSON.parse(area(E).value).sessions;
  view(E, from);
  await savesAtOnce(`B10 ${what}, saved from ${from}`, E);
  t(`B10 ${what}, saved from ${from}: the file`, [], diff(want, cfg(E).sessions));
}

// The user's decision of 2026-12-28 (§2): what was removed with a button is named only if the text removed items too.
await fresh(E, THREE); inText(E, (v) => { delete v.rain; }); view(E, FORM); cross(0);
await asks("B11 a setting deleted in the text and a session removed with ✕: only the setting", E, ["1 setting: rain"]);
await agreed("B11", E);
t("B11 both are gone", [false, 2], ["rain" in cfg(E), cfg(E).sessions.length]);
JS
```

### C. Cars, drivers and BoP entries (§B10 to §B12, R3, R12)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/{stale_save,untrue_replies,nested_removals}.js - <<'JS' | node docs/qa_page.js
const L = "entrylist", P = "bop";
for (const from of [TEXT, FORM]) {
  // `after`: the cars and drivers in the file, or null where the server refuses the text.
  for (const [what, change, lines, after] of [
    ["a car with two drivers", (v) => { v.entries.shift(); }, ["1 car entry", "2 drivers"], [2, 2]],
    ["two cars", (v) => { v.entries.splice(0, 2); }, ["2 car entries", "3 drivers"], [1, 1]],
    ["all cars", (v) => { v.entries = []; }, ["3 car entries", "4 drivers"], [0, 0]],
    ["one driver", (v) => { v.entries[0].drivers.pop(); }, ["1 driver"], [3, 3]],
    ["all drivers of a car, an emptied list", (v) => { v.entries[0].drivers = []; }, ["2 drivers"], [3, 2]],
    ["all drivers of a car, no list", (v) => { delete v.entries[0].drivers; }, ["2 drivers"], [3, 2]],
    ["all drivers of a car, null", (v) => { v.entries[0].drivers = null; }, ["2 drivers"], from === TEXT ? null : [3, 2]],
    ["a driver moved to another car", (v) => { v.entries[1].drivers.push(v.entries[0].drivers.pop()); }, null, [3, 4]],
    ["a car deleted, its drivers moved", (v) => { v.entries[1].drivers.push(...v.entries.shift().drivers); }, ["1 car entry"], [2, 4]],
    ["a car replaced by another", (v) => { v.entries[0] = { drivers: [{ playerID: "S8" }, { playerID: "S9" }], raceNumber: 9 }; }, null, [3, 4]],
  ]) {
    const id = `C1 ${what}, saved from ${from}`;
    await fresh(L, CREWS); inText(L, change); view(L, from);
    if (!lines) await savesAtOnce(id, L);
    else {
      await asks(id, L, lines);
      if (after) await agreed(id, L); else { await choose("Save"); t(`${id}: then refused`, "Not saved", title()); }
    }
    t(`${id}: cars and drivers in the file`, after ?? [3, 4], crews());
  }
  for (const [what, change, lines, left] of [
    ["one of two", (v) => { v.entries.pop(); }, ["1 BoP entry"], 1], ["both", (v) => { v.entries = []; }, ["2 BoP entries"], 0], ["reordered", (v) => { v.entries.reverse(); }, null, 2]]) {
    const id = `C2 BoP, ${what}, saved from ${from}`;
    await fresh(P, WEIGHTS); inText(P, change); view(P, from);
    if (lines) { await asks(id, P, lines); await agreed(id, P); } else await savesAtOnce(id, P);
    t(`${id}: entries in the file`, left, cfg(P).entries.length);
  }
  // The whole list is named as a setting. Its items are not counted as well (UX-6).
  for (const [tab, file] of [[L, CREWS], [P, WEIGHTS]]) {
    await fresh(tab, file); inText(tab, (v) => { delete v.entries; }); view(tab, from);
    await asks(`C3 ${tab}: entries deleted, saved from ${from}`, tab, ["1 setting: entries"]);
    await agreed(`C3 ${tab}, ${from}`, tab);
    t(`C3 ${tab}: entries are gone, saved from ${from}`, false, "entries" in cfg(tab));
  }
}

// Something added in the form after that: now the items are counted.
await fresh(L, CREWS); inText(L, (v) => { delete v.entries; }); view(L, FORM);
button(body(L), "+ Add Car Entry").click(); edit(inRow(carCards()[0], "playerID"), "S7");
await asks("C4 entries deleted in the text, a car added in the form", L, ["2 car entries", "3 drivers"]);
await agreed("C4", L); t("C4 the file", [1, 1], crews());
await fresh(P, WEIGHTS); inText(P, (v) => { delete v.entries; }); view(P, FORM); button(body(P), "+ Add BoP Entry").click();
await asks("C4 entries deleted in the text, a BoP entry added in the form", P, ["1 BoP entry"]);
await agreed("C4 BoP", P);

// The form's own buttons (R3), and a driver row that nobody filled in (R12).
await fresh(L, CREWS); button(carCards()[0], "Remove This Car").click(); await savesAtOnce("C5 Remove This Car", L);
await fresh(L, CREWS); button(carCards()[0], "✕").click(); await savesAtOnce("C5 a driver removed with ✕", L);
await fresh(P, WEIGHTS); button(body(P), "✕").click(); await savesAtOnce("C5 a BoP entry removed with ✕", P);
await fresh(L, CREWS); button(carCards()[0], "+ Add Driver").click(); await savesAtOnce("C6 a blank driver row", L);
t("C6 a blank driver row is left out", [3, 4], crews());
await fresh(L, CREWS); inText(L, (v) => { v.entries[0].drivers.pop(); }); view(L, FORM); button(carCards()[0], "+ Add Driver").click();
await asks("C6 a blank row does not make up for a driver deleted in the text", L, ["1 driver"]);
await choose("Cancel");
JS
```

### D. Settings, and sessions that the form fills in again (§B13 to §B15)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/{stale_save,untrue_replies,nested_removals}.js - <<'JS' | node docs/qa_page.js
const E = "event", RESET_ONE = ["1 setting: sessions"];
const empties = [["emptied", (v) => { v.sessions = []; }], ["deleted", (v) => { delete v.sessions; }]];
for (const [count, file] of [["one session", ONE], ["three sessions", THREE]]) for (const [how, change] of empties) {
  const id = `${count}, ${how} in the text`;
  for (const [when, act] of [
    ["at once", () => {}],
    ["after further switches", () => { view(E, TEXT); view(E, FORM); }],
    ["after another edit in the text", () => { inText(E, (v) => { v.rain = 0.5; }); view(E, FORM); }],
    ["after another edit in the form", () => type(E, "ambientTemp", "30")],
    ["after an edit in the form, then one in the text", () => { type(E, "ambientTemp", "30"); inText(E, (v) => { v.rain = 0.5; }); view(E, FORM); }],
  ]) {
    await fresh(E, file); inText(E, change); view(E, FORM); act();
    await asks(`D1 ${id}, saved from the form ${when}`, E, [], RESET_ONE);
    if (when === "at once") {
      await agreed(`D1 ${id}`, E);
      t(`D1 ${id}: the starting session is in the file`, STARTING, types());
    } else await choose("Cancel");
  }
  // From the text itself, where nothing is filled in. The server refuses it.
  await fresh(E, file); inText(E, change);
  await asks(`D2 ${id}, saved from the text`, E, [how === "deleted" ? "1 setting: sessions" : count === "one session" ? "1 session" : "3 sessions"]);
  await choose("Save");
  t(`D2 ${id}: then refused, nothing written`, ["Not saved", 1, true, []], [title(), dialogs().length, dialogTexts().some((s) => s.includes("sessions")), diff(file, cfg(E))]);
  // Once the starting session is changed, or others are added, sessions are counted like all items.
  for (const [what, act, lines] of [
    ["the starting session changed", () => edit(inRow(sessionRows()[0], "dur"), "45"), count === "one session" ? null : ["2 sessions"]],
    ["a second session added", () => button(body(E), "+ Add Session").click(), count === "one session" ? null : ["1 session"]],
  ]) {
    await fresh(E, file); inText(E, change); view(E, FORM); act();
    if (lines) { await asks(`D3 ${id}, ${what}`, E, lines); await choose("Cancel"); } else await savesAtOnce(`D3 ${id}, ${what}`, E);
  }
}

// Settings and items in one dialog, in the order of UX 5.1: settings, cars, drivers; removed before reset.
const L = "entrylist";
for (const from of [TEXT, FORM]) {
  for (const [id, tab, file, change, removes] of [
    ["D4 a setting and a session", E, THREE, (v) => { delete v.rain; v.sessions.shift(); }, ["1 setting: rain", "1 session"]],
    ["D4 two settings and two sessions", E, THREE, (v) => { delete v.metaData; delete v.rain; v.sessions.splice(1, 2); }, ["2 settings: rain, metaData", "2 sessions"]],
    ["D4 a setting, a car and its drivers", L, CREWS, (v) => { delete v.forceEntryList; v.entries.shift(); }, ["1 setting: forceEntryList", "1 car entry", "2 drivers"]],
    ["D4 a name that looks like HTML", E, { ...THREE, "<b>x</b>": 1 }, (v) => { delete v["<b>x</b>"]; }, ["1 setting: <b>x</b>"]],
  ]) {
    await fresh(tab, file); inText(tab, change); view(tab, from);
    await asks(`${id}, saved from ${from}`, tab, removes);
    if (id.includes("HTML")) t(`${id}, saved from ${from}: is only text`, 0, asked()?.querySelectorAll("b").length ?? "no dialog");
    await choose("Cancel");
  }
  // Only settings, in the tabs without lists: at most 10 names.
  for (const n of [10, 11, 14]) {
    const names = Array.from({ length: n }, (_, i) => "custom" + (i + 1)), file = { serverName: "x", ...Object.fromEntries(names.map((k) => [k, 1])) };
    await fresh("settings", file); inText("settings", (v) => { for (const k of names) delete v[k]; }); view("settings", from);
    await asks(`D5 ${n} settings, saved from ${from}`, "settings", [`${n} settings: ${names.slice(0, 10).join(", ")}${n > 10 ? ` and ${n - 10} more` : ""}`]);
    await agreed(`D5 ${n} settings, ${from}`, "settings");
    t(`D5 ${n} settings, saved from ${from}: the file`, { serverName: "x" }, cfg("settings"));
  }
  for (const [tab, file, key] of [["configuration", { udpPort: 9500, tcpPort: 9501, maxConnections: 40, lanDiscovery: 1 }, "lanDiscovery"], ["eventRules", { tyreSetCount: 4, pitWindowLengthSec: 600 }, "tyreSetCount"], ["assistRules", { disableAutosteer: 1 }, "disableAutosteer"]]) {
    await fresh(tab, file); inText(tab, (v) => { delete v[key]; }); view(tab, from);
    await asks(`D6 ${tab}, saved from ${from}`, tab, [`1 setting: ${key}`]);
    await agreed(`D6 ${tab}, ${from}`, tab);
  }
}
for (const [how, change] of empties) {
  await fresh(E, THREE); inText(E, (v) => { change(v); delete v.metaData; }); view(E, FORM);
  await asks(`D7 a setting deleted and the sessions ${how}, saved from the form: removed, then reset`, E, ["1 setting: metaData"], RESET_ONE);
  t(`D7 ${how}: both warnings are yellow`, [GOES, RESETS], warned());
  await agreed(`D7 ${how}`, E);
}
t("D8 the browser's own pop-up was never used", [], [...confirms]);
JS
```

### E. The answers (§B17 to §B19)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/{stale_save,untrue_replies,nested_removals}.js - <<'JS' | node docs/qa_page.js
const E = "event", first = (v) => { v.sessions.shift(); };
/* Everything in the tab that Cancel must leave alone. */
const tab = () => [area(E).value, area(E).parentNode.classList.contains("hidden"), field(E, "ambientTemp").value, sessionRows().length, beside(E), unsavedTabs()];
for (const from of [TEXT, FORM]) for (const [how, dismiss] of [["Cancel", () => choose("Cancel")], ["Escape", escape]]) {
  const id = `E1 ${how}, from ${from}`;
  await fresh(E, THREE);
  inText(E, (v) => { v.rain = 5; }); await pressSave(E); await choose("Close"); // refused: a text beside Save that must stay
  rewrite(E, (v) => { v.rain = 0.1; v.ambientTemp = 30; first(v); }); view(E, from);
  const was = tab(), file = fileText(E), n = puts();
  t(`${id}: before`, "⚠ Not Saved", beside(E));
  await asks(id, E, ["1 session"]); await dismiss();
  t(`${id}: text, view, form, edits and the text beside Save stay`, ["no dialog", was], [title(), tab()]);
  t(`${id}: nothing sent, the file unchanged`, [0, true], [puts() - n, fileText(E) === file]);
  t(`${id}: the tab can be used`, true, edit(from === TEXT ? area(E) : field(E, "ambientTemp"), from === TEXT ? area(E).value + " " : "31"));
  await asks(`${id}: the next Save asks again`, E, ["1 session"]); await agreed(id, E);
}

for (const from of [TEXT, FORM]) {
  const id = `from ${from}`;
  await fresh(E, THREE); inText(E, first); view(E, from);
  await asks(`E2 ${id}`, E, ["1 session"]); await agreed(`E2 ${id}`, E);
  await savesAtOnce(`E2 ${id}: saved again`, E);
  inText(E, (v) => { v.sessions.pop(); }); view(E, from);
  await asks(`E2 ${id}: one more deleted: counted from the last save`, E, ["1 session"]); await agreed(`E2 ${id}, one more`, E);
}
// What the text removed before a save does not count after it.
await fresh(E, THREE); inText(E, first); view(E, FORM); await agree(E);
t("E3 two sessions are left", 2, sessionRows().length);
cross(1); await savesAtOnce("E3 then one removed with ✕", E);

// The reply to the save is not the app's own: it is not known whether it was written.
for (const from of [TEXT, FORM]) for (const [how, written] of HOW) {
  const id = `E4 not confirmed, ${how}, from ${from}`;
  const start = async () => {
    await fresh(E, THREE); inText(E, first); view(E, from);
    await asks(id, E, ["1 session"]);
    spoil("PUT", "/api/config/event/save", written); await choose("Save"); honest();
    t(`${id}: this dialog has closed, the message is open`, ["Save not confirmed", 1, written ? 2 : 3], [title(), dialogs().length, cfg(E).sessions.length]);
    await closeMessage();
  };
  await start();
  await savesAtOnce(`${id}: the same Save again`, E);
  t(`${id}: in the file`, 2, cfg(E).sessions.length);
  await start();
  if (from === TEXT) rewrite(E, (v) => { v.ambientTemp = 31; }); else type(E, "ambientTemp", "31");
  await asks(`${id}: edited first: it is a new save`, E, ["1 session"]); await agreed(`${id}, edited`, E);
  t(`${id}, edited: in the file`, [2, 31], [cfg(E).sessions.length, cfg(E).ambientTemp]);
}
JS
```

### F. Together with the other messages (§B20 to §B23, R6, R8)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/{stale_save,untrue_replies,nested_removals}.js - <<'JS' | node docs/qa_page.js
const E = "event", CHANGED = "Not saved: Race Weekend changed elsewhere", last = (v) => { v.sessions.pop(); };
const sessions = () => cfg(E).sessions.length;

// The file was changed elsewhere. This question first, then the one about newer settings, alone.
for (const [label, track, left] of [[UNCONFLICTED, "spa", 2], [LOAD, "spa", 3], [ANYWAY, "monza", 2], [CANCEL, "spa", 3]]) {
  await fresh(E, THREE); inText(E, last); view(E, FORM); elsewhere(E, (v) => { v.track = "spa"; });
  await asks(`F1 ${label}`, E, ["1 session"]); await choose("Save");
  t(`F1 ${label}: then the question about newer settings, alone`, [CHANGED, 1, "spa", 3], [title(), dialogs().length, cfg(E).track, sessions()]);
  t(`F1 ${label}: Your Changes lists the session`, true, Boolean(compared()?.some((l) => l.startsWith("Session 3: ") && l.endsWith("removed"))));
  await choose(label);
  t(`F1 ${label}: no question comes back, and the file`, [0, track, left], [dialogs().length, cfg(E).track, sessions()]);
  if (label === CANCEL) {
    await asks("F1 after its Cancel, Save asks again", E, ["1 session"]); await choose("Save");
    t("F1 and then the other question again", [CHANGED, 1], [title(), dialogs().length]); await choose(ANYWAY);
  } else await savesAtOnce(`F1 after ${label}, the next Save`, E);
}
await fresh(E, THREE); inText(E, last); elsewhere(E, (v) => { v.track = "spa"; }); await agree(E);
elsewhere(E, (v) => { v.track = "imola"; }); await choose(ANYWAY);
t("F2 changed once more while the other question is open: only that one comes again", [CHANGED, 1, SAYS.again], [title(), dialogs().length, says()[0]]);
await choose(ANYWAY); t("F2 then saved", ["no dialog", 2], [title(), sessions()]);
await fresh(E, THREE); inText(E, last); elsewhere(E, (v) => { v.sessions = v.sessions.slice(0, 1); });
await asks("F3 the number compares with what the tab loaded, not with the newer file", E, ["1 session"]); await choose("Cancel");

// Refused values.
await fresh(E, THREE); inText(E, (v) => { last(v); v.rain = 5; });
await asks("F4 a refused value", E, ["1 session"]); await choose("Save");
t("F4 then the list of problems, alone", ["Not saved", 1, true, "⚠ Not Saved", 3], [title(), dialogs().length, dialogTexts().some((s) => s.includes("rain")), beside(E), sessions()]);
await choose("Close");
await asks("F4 the next Save asks again", E, ["1 session"]); await choose("Cancel");
rewrite(E, (v) => { v.rain = 0.2; });
await asks("F4 corrected", E, ["1 session"]); await agreed("F4 corrected", E);

// The disk refuses the file, or its backup (§B21).
for (const from of [TEXT, FORM]) for (const [what, path, closed, open] of [["the file", "cfg/event.json", 0o444, 0o644], ["the backup", "cfg-backups", 0o555, 0o755]]) {
  const id = `F5 the disk refuses ${what}, from ${from}`;
  await fresh(E, THREE); await pressSave(E); // so that there is a folder with backups
  inText(E, last); view(E, from); chmod(path, closed);
  await asks(id, E, ["1 session"]); await choose("Save");
  t(`${id}: then the message, alone`, ["Not saved", 1, true, ["Close*"]], [title(), dialogs().length, Boolean(says()[0]?.includes("no permission")), choices()]);
  t(`${id}: nothing written`, ["⚠ Not Saved", 3], [beside(E), sessions()]);
  await choose("Close");
  t(`${id}: closed, no question comes back`, "no dialog", title());
  await asks(`${id}: the next Save asks again`, E, ["1 session"]);
  chmod(path, open); await agreed(`${id}, then allowed`, E);
  t(`${id}: in the end the file has two`, 2, sessions());
}
// The old file could not be put back. The answer is imitated.
await fresh(E, THREE); inText(E, last);
answerWith("PUT", "/api/config/event/save", reply(500, { detail: { message: "The disk is full, so event.json could not be written.", disk: { existed: true, unchanged: false, advice: "Free some space on the server", version: null } } }));
await asks("F6 Save failed", E, ["1 session"]); await choose("Save"); fetch = realFetch;
t("F6 then that message, alone", ["Save failed", 1], [title(), dialogs().length]); await choose("Close");
await asks("F6 the next Save asks again", E, ["1 session"]); await choose("Cancel");
// No network: no dialog follows, and the next Save asks again.
await fresh(E, THREE); inText(E, last); await asks("F7 no network", E, ["1 session"]);
offline = true; await choose("Save"); offline = false;
t("F7 only the text beside Save and the toast", ["no dialog", "⚠ Failed to fetch", 3], [title(), beside(E), sessions()]);
await asks("F7 the next Save asks again", E, ["1 session"]); await choose("Cancel");

// The checks before this question. If one fails, it does not come.
await fresh(E, THREE); inText(E, last); view(E, FORM); edit(field(E, "ambientTemp"), "1e");
let n = puts(); await pressSave(E);
t("F8 a number field that cannot be read: only that message", [["Not saved", "Some fields do not hold a number."], 1, 0], [dialogTexts().slice(0, 2), dialogs().length, puts() - n]);
await choose("Close"); type(E, "ambientTemp", "20");
await asks("F8 corrected", E, ["1 session"]); await choose("Cancel");
await fresh(E, THREE); inText(E, last); edit(area(E), area(E).value.replace('"sessions": [', '"sessions": [,'));
n = puts(); toast(""); await pressSave(E);
t("F9 text that is not JSON: only the toast", ["no dialog", true, 0], [title(), toastText().startsWith("Invalid JSON"), puts() - n]);

// While the question is open the tab stays as it is, whatever happens around it (§B23).
for (const from of [TEXT, FORM]) for (const forgotten of [false, true]) {
  const id = `F10 another tab and back, from ${from}${forgotten ? ", the file forgotten meanwhile" : ""}`;
  await fresh(E, THREE); inText(E, last); view(E, from);
  await asks(id, E, ["1 session"]);
  const since = requests.length;
  showTab("bop"); await settle(); if (forgotten) delete loadedData.event; showTab(E); await settle();
  t(`${id}: the tab is not loaded again, and is locked`, [[], false, 1], [requests.slice(since).filter((r) => r.includes("/config/event")), edit(from === TEXT ? area(E) : field(E, "ambientTemp"), "9"), dialogs().length]);
  await choose("Save");
  holds(`${id}: saved is what the question was about`, E, { ...THREE, sessions: THREE.sessions.slice(0, 2) });
  t(`${id}: the tab shows it`, ["no dialog", 2], [title(), sessionRows().length]);
}

// Repair mode has nothing to compare with. A file that does not exist is compared with what the tab shows.
await fresh(E, "{ broken"); edit(area(E), JSON.stringify(ONE)); n = puts(); await pressSave(E);
t("F11 repair: no question", ["no dialog", [], 1, 1], [title(), [...confirms], puts() - n, sessions()]);
removeCfg(E); await fresh(E); const shows = sessionRows().length; inText(E, last);
await asks("F12 no file yet", E, ["1 session"]); await agreed("F12", E);
t("F12 one less than the tab showed", shows - 1, sessions());
chmod("cfg/event.json", 0o644); chmod("cfg-backups", 0o755);
JS
```

### G. Damaged lists (UX-10, §6.2)

Any error in the page also fails the group.

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/{stale_save,untrue_replies,nested_removals}.js - <<'JS' | node docs/qa_page.js
const LISTS = [["event", THREE, "sessions", ["3 sessions"]], ["entrylist", CREWS, "entries", ["3 car entries", "4 drivers"]], ["bop", WEIGHTS, "entries", ["2 BoP entries"]]];
const NO_LIST = [null, "text", 5, { a: 1 }], say = (v) => JSON.stringify(v);
const MIXED = [null, 5, "text", { drivers: "text" }];
/* The server has refused the save, in its own words. */
const refused = (id, tab, file) => t(`${id}: refused by the server, nothing written`, ["Not saved", 1, "⚠ Not Saved", []], [title(), dialogs().length, beside(tab), diff(file, cfg(tab))]);

for (const [tab, file, key, all] of LISTS) {
  for (const bad of NO_LIST) {
    const id = `G1 ${tab}: ${key} becomes ${say(bad)} in the text`;
    await fresh(tab, file); inText(tab, (v) => { v[key] = bad; });
    await asks(id, tab, all); await choose("Save"); refused(id, tab, file); await choose("Close");
  }
  for (const [bad, lines] of { event: [[[null, 5], ["1 session"]], [[...MIXED], null]], entrylist: [[[null], ["2 car entries", "4 drivers"]], [[...MIXED], ["4 drivers"]]], bop: [[[null], ["1 BoP entry"]], [[...MIXED], null]] }[tab]) {
    const id = `G2 ${tab}: ${key} becomes ${say(bad)} in the text`;
    await fresh(tab, file); inText(tab, (v) => { v[key] = bad; });
    if (lines) { await asks(id, tab, lines); await choose("Save"); } else { const n = puts(); await pressSave(tab); t(`${id}: no question`, 1, puts() - n); }
    refused(id, tab, file); await choose("Close");
  }
  // The damage is in the file already. Nothing readable goes, so nothing is asked.
  for (const bad of [...NO_LIST, MIXED]) for (const from of [TEXT, FORM]) {
    const id = `G3 ${tab}: ${key} is ${say(bad)} in the file, saved from ${from}`, damaged = { ...file, [key]: bad };
    await fresh(tab, damaged); view(tab, from);
    const n = puts(); await pressSave(tab);
    t(`${id}: no question, and Save works`, [false, 0, 1], [title() === HEADING[tab], confirms.length, puts() - n]);
    if (from === TEXT) refused(id, tab, damaged);
  }
}
await fresh("entrylist", { ...CREWS, entries: MIXED }); inText("entrylist", (v) => { v.entries = [null, 5]; });
await asks("G4 fewer damaged cars than in a damaged file", "entrylist", ["2 car entries"]); await choose("Cancel");

for (const text of ["null", "[]", "5"]) {
  await fresh("event", THREE); view("event", TEXT); edit(area("event"), text);
  const n = puts(); await pressSave("event");
  t(`G5 the whole text is ${text}: no question, refused`, [false, 0, 1, []], [title() === HEADING.event, confirms.length, puts() - n, diff(THREE, cfg("event"))]);
}

// From the form, which shows no items for such a list.
for (const bad of [null, "text"]) {
  await fresh("event", THREE); inText("event", (v) => { v.sessions = bad; }); view("event", FORM);
  await asks(`G6 sessions ${say(bad)}, saved from the form: reset`, "event", [], ["1 setting: sessions"]);
  await agreed(`G6 sessions ${say(bad)}`, "event"); t(`G6 sessions ${say(bad)}: the file`, STARTING, types());
  for (const [tab, file, key, all] of LISTS.slice(1)) {
    await fresh(tab, file); inText(tab, (v) => { v[key] = bad; }); view(tab, FORM);
    await asks(`G6 ${tab}: entries ${say(bad)}, saved from the form: counted like an emptied list`, tab, all);
    await agreed(`G6 ${tab}: entries ${say(bad)}`, tab); t(`G6 ${tab}: entries ${say(bad)}: none are left`, 0, cfg(tab).entries?.length ?? 0);
  }
}
JS
```

## 4. Browser tests

Only what the command line cannot show. A script does the steps, in [nested_removals.py](qa_steps/nested_removals.py); do not repeat them by hand. After a failure, run that step alone (`python3 docs/qa_browser.py nested_removals W3`) and look at `.qa/shots/FAIL-W3.png`.

| Step | What | §6 |
| --- | --- | --- |
| W1 | The central check: text, form after switches, ✕ | §B1 to §B3 |
| W2 | Look and size at four widths, and in a window 300 px high | W-a |
| W3 | Enter, Space, Escape, Tab, a held Enter, and the focus afterwards | W-b |
| W4 | A click outside | W-c |
| W5 | Name and description for a screen reader | W-d |
| W6 | Double click on Save in the tab, with Save and then Cancel of the dialog under the pointer | W-e |
| W7 | Double click on Save and on Cancel in the dialog, with a button of the page exactly behind | W-e |
| W8 | The browser's Back and Forward buttons while the dialog is open | §B23 |

W6 and W7 do each double click in four ways: counted by the browser, the same but slow, two clicks that are each reported as the first, and two taps on a touch screen.

### M. In a real browser

```sh
python3 docs/qa_server.py reset "" && python3 docs/qa_browser.py nested_removals
```

Look at these pictures in `.qa/shots/`, and at no others unless a check failed:

| Picture | Expected |
| --- | --- |
| `W2-import.png` | The import dialog, the style guide for the others |
| `W2-1280-short.png` | The same panel, grey heading in capitals, yellow warning and red main button. The list looks like that of "Not saved". Nothing is crowded |
| `W2-1280-both.png` | Two groups, removed before reset, easy to tell apart |
| `W2-375-both.png` | The same on a phone: Save above Cancel, both full width |
| `W2-320-long.png` | Long names wrap inside the panel, also in the middle of a name |

By hand: nothing. Then explore freely: that finds what no script looks for.

## 5. What this plan cannot cover

- Real phones, their back gesture and real screen readers. The back gesture closes a dialog the way Escape does.
- Browsers other than Chrome. The taps are those of Chrome's imitated touch screen.
- One item deleted and another added in the same save. The app cannot notice it, and says so in UX section 2.
- The two questions that still use the browser's pop-up, both on the Presets tab ([#128](https://github.com/Crooked-One/matts-acc-manager/issues/128)).

## 6. Report

Report in your reply: the commit tested, PASS / FAIL / NOT RUN per ID, steps and evidence for each failure, and a verdict. Put longer notes in `.claude/run/qa.md`, because `clean` deletes `.qa/`. Do not record results in this plan. Blockers are any failure in A, a removal from the text that is saved without a question, a number that is not what the file loses, something sent before the answer, two dialogs at once, and an error in the page.
