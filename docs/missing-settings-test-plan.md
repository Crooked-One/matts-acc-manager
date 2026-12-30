# Settings missing from a file: QA test plan

For an AI agent checking an implementation of [missing-settings-design.md](missing-settings-design.md) ([issue #73](https://github.com/Crooked-One/matts-acc-manager/issues/73)). "§" refers to its sections, UX-1 to UX-15 and R1 to R18 to [missing-settings-ux.md](missing-settings-ux.md).

The feature in two sentences: a setting that is missing from a config file stays missing until the user gives it a value. A missing on/off setting is a list with On, Off and "(not set)" instead of an empty tick box, and a line above the form explains it.

## 1. Start and stop the test copy

```bash
python3 docs/qa_server.py start ""    # http://127.0.0.1:8390, sign in with admin / admin
python3 docs/qa_server.py stop
```

`reset ""` restores the test data. Frontend changes only need a page reload. Set `QA_PORT` if 8390 is in use. `clean` stops it and deletes `.qa/`.

- Use `127.0.0.1`, not `localhost`, which shares its login cookie with the dev server.
- Report problems; do not fix them. Do not edit app code or `./data`.
- One agent per checkout at a time. Run `stop` when finished.

**Test data:** each check writes the file it needs. "Smallest file" means a file with only what a save requires: Server Name; the two ports and Max Connections; Track and one session; and `{}` for the other four. [missing_settings.js](qa_fixtures/missing_settings.js) holds them.

## 2. Check first

- **Open and save changes nothing, in all seven tabs (A).** The reason for the issue.
- **One change writes one setting, in the form its file needs (B), and can be taken back (C).** The game server reads `1` in Race Rules as off.
- **What the user empties is saved as empty only if the file has the setting (E).** Else a join password could not be removed, or an empty one would be added.
- **A setting deleted in Advanced JSON stays deleted, and the question says "removes" (F).**

## 3. Command-line tests

```bash
python3 docs/qa_run.py checks docs/missing-settings-test-plan.md
```

Then run the tests of the other areas the change impacts, if any.

The helpers come from [stale_save.js](qa_fixtures/stale_save.js) and [missing_settings.js](qa_fixtures/missing_settings.js). What the server accepts, refuses, compares and writes is covered by `test_config_rules.py` and `test_config_save.py`.

### A. Open and save without a change (UX-1, UX-11, R11, R12, R18)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/{stale_save,missing_settings}.js - <<'JS' | node docs/qa_page.js
for (const tab of TABS) {
  await start(tab, SMALLEST[tab]);
  const before = raw(tab), done = watch(tab), unsaved = [];
  const look = () => unsaved.push(...unsavedTabs());
  t(`A1 ${tab}: opens without a warning, nothing unsaved`, [[], []], [above(tab), unsavedTabs()]);
  const states = [await saveNow(tab)], same = [raw(tab) === before];
  t(`A1 ${tab}: the file after one save`, SMALLEST[tab], cfg(tab));
  look(); states.push(await saveNow(tab)); same.push(raw(tab) === before);
  view(tab, "Advanced JSON"); look();
  t(`A2 ${tab}: Advanced JSON shows the file`, SMALLEST[tab], JSON.parse(area(tab).value));
  states.push(await saveNow(tab)); same.push(raw(tab) === before);
  view(tab, "Form"); look();
  states.push(await saveNow(tab)); same.push(raw(tab) === before); look();
  t(`A3 ${tab}: saved again, from the text, and from the form again: the same text each time`, [true, true, true, true], same);
  t(`A3 ${tab}: saved each time, no question, nothing unsaved`, [Array(4).fill(GOES_LIVE), [], []], [states, askedSince(), unsaved]);
  t(`A4 ${tab}: a backup and a log line for each save`, [4, 4], done());
}
JS
```

### B. One change at a time (UX-2, UX-5, R2)

Every setting that the smallest file lacks gets a value. Only that setting may be added.

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/{stale_save,missing_settings}.js - <<'JS' | node docs/qa_page.js
let tried = 0;
for (const tab of TABS) for (const f of outsideRows(tab)) {
  if (f.key in SMALLEST[tab]) continue;
  const ways = f.type === "toggle" ? [["On", stored(tab, true)], ["Off", stored(tab, false)]]
    : f.type === "select" ? [optionsOf(f)[1].slice().reverse()]
      : f.type === "number" ? [[String(Math.max(f.min ?? 1, 1)), Math.max(f.min ?? 1, 1)]] : [["typed", "typed"]];
  for (const [label, value] of ways) {
    await start(tab, SMALLEST[tab]);
    if (["toggle", "select"].includes(f.type)) choice(tab, f.key, label); else write(tab, f.key, label);
    const state = await saveNow(tab);
    t(`B1 ${tab}.${f.key} as ${label}`, [GOES_LIVE, { ...SMALLEST[tab], [f.key]: value }], [state, cfg(tab)]);
    tried++;
  }
}
t("B1 every setting was tried", TABS.flatMap((tab) => outsideRows(tab).filter((f) => !(f.key in SMALLEST[tab]))).length + WITH_TOGGLES.flatMap(toggles).length, tried);

// Changing a setting that is there adds none of the missing ones either.
for (const [tab, key, value] of [["settings", "serverName", "y"], ["configuration", "maxConnections", 41]]) {
  await start(tab, SMALLEST[tab]);
  write(tab, key, String(value)); await saveNow(tab);
  t(`B2 ${tab}.${key} changed`, { ...SMALLEST[tab], [key]: value }, cfg(tab));
}
await start("event", SMALLEST.event);
choice("event", "track", "Spa"); await saveNow("event");
t("B2 event.track changed", { ...SMALLEST.event, track: "spa" }, cfg("event"));
// The example of the issue: a Race Rules file with one setting.
await start("eventRules", { mandatoryPitstopCount: 1 });
write("eventRules", "mandatoryPitstopCount", "2"); await saveNow("eventRules");
t("B3 Race Rules with one setting: only that one changes", { mandatoryPitstopCount: 2 }, cfg("eventRules"));
JS
```

### C. And back to "(not set)" (UX-3, UX-5, UX-11, R13)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/{stale_save,missing_settings}.js - <<'JS' | node docs/qa_page.js
for (const tab of WITH_TOGGLES) for (const { key } of toggles(tab)) {
  await start(tab, SMALLEST[tab]);
  const before = raw(tab), own = [configLabel(tab)];
  choice(tab, key, "On"); const on = unsavedTabs();
  choice(tab, key, NOT_SET); const back = unsavedTabs();
  choice(tab, key, "Off"); const off = unsavedTabs();
  choice(tab, key, NOT_SET);
  t(`C1 ${tab}.${key}: On and Off are unsaved changes, going back is none`, [own, [], own, []], [on, back, off, unsavedTabs()]);
  choice(tab, key, "On"); await saveNow(tab);
  t(`C2 ${tab}.${key}: saved as On; the list and the line stay`, [stored(tab, true), CHOICES, "On", [NOTE], []], [cfg(tab)[key], labels(control(tab, key)), see(tab, key), notes(tab), unsavedTabs()]);
  choice(tab, key, NOT_SET); const removing = unsavedTabs(); const state = await saveNow(tab);
  t(`C3 ${tab}.${key}: "(not set)" removes it, without a question`, [own, GOES_LIVE, true, [], []], [removing, state, raw(tab) === before, askedSince(), unsavedTabs()]);
}
// Opened again after a save: a tick box, because the file has the setting now.
for (const [label, on] of [["On", true], ["Off", false]]) {
  await start("configuration", SMALLEST.configuration);
  choice("configuration", "registerToLobby", label); await saveNow("configuration");
  reloadConfigTabs(); await open("configuration");
  t(`C4 ${label}, saved and opened again: a tick box, and the other is still a list`, ["tick box", on, "list", NOT_SET, [NOTE]],
    [kind("configuration", "registerToLobby"), see("configuration", "registerToLobby"), kind("configuration", "lanDiscovery"), see("configuration", "lanDiscovery"), notes("configuration")]);
}
JS
```

### D. What is shown (UX-4, UX-6, UX-7, UX-12, UX-13, R1, R3, R9)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/{stale_save,missing_settings}.js - <<'JS' | node docs/qa_page.js
/* A file with every setting of the form that is not in rows. */
const complete = (tab) => ({ ...Object.fromEntries(outsideRows(tab).map((f) => [f.key,
  f.type === "toggle" ? stored(tab, true) : f.type === "select" ? optionsOf(f)[0][0] : f.type === "number" ? Math.max(f.min ?? 1, 1) : "text"])),
  ...SMALLEST[tab], ...(["entrylist", "bop"].includes(tab) ? { entries: [] } : {}) });
/* Everything in the form that holds a setting, top to bottom. */
const keys = (tab) => body(tab).querySelectorAll("select").concat(body(tab).querySelectorAll("input")).map((c) => c.dataset.key || c.id).filter(Boolean);
const inOrder = (tab) => body(tab).querySelectorAll("[data-key]").map((c) => c.dataset.key);
/* The label beside or above a control, with its hint. */
const labelOf = (tab, key) => control(tab, key).parentNode.querySelector("label")?.textContent;
const described = (tab) => body(tab).querySelectorAll("[aria-describedby]").map((c) => c.dataset.key);

const listLabels = {};
for (const tab of WITH_TOGGLES) {
  await start(tab, SMALLEST[tab]);
  for (const f of toggles(tab)) {
    t(`D1 ${tab}.${f.key}: a list with its three options, "(not set)" chosen, named by its label`, ["list", CHOICES, NOT_SET, f.label],
      [kind(tab, f.key), labels(control(tab, f.key)), see(tab, f.key), control(tab, f.key).getAttribute("aria-label")]);
    listLabels[f.key] = labelOf(tab, f.key);
  }
  t(`D1 ${tab}: no tick box`, 0, body(tab).querySelectorAll("input").filter((i) => i.getAttribute("type") === "checkbox").length);
  t(`D2 ${tab}: the settings are in their usual order`, outsideRows(tab).map((f) => f.key), inOrder(tab));
  t(`D3 ${tab}: the line, once, small and grey, above all settings`, [[NOTE], true, true], [notes(tab),
    Boolean(body(tab).querySelector("p.muted")?.textContent === NOTE), body(tab)._all().findIndex((e) => e.textContent === NOTE) < body(tab)._all().findIndex((e) => e.localName === "label")]);
  // Lists can be "(not set)" for other reasons too: Car Group, Qualifying Standing, Cloud Level.
  const lists = body(tab).querySelectorAll("select[data-key]").filter((s) => shown(s) === NOT_SET);
  t(`D4 ${tab}: the line describes each list that says "(not set)" and nothing else`, [lists.map((s) => s.dataset.key), 1], [described(tab), new Set(lists.map((s) => s.getAttribute("aria-describedby"))).size]);
  t(`D4 ${tab}: and is found by its id`, NOTE, document.getElementById(lists[0]?.getAttribute("aria-describedby") ?? "none")?.textContent ?? "no line");
}
for (const tab of TABS) {
  await start(tab, complete(tab));
  const before = raw(tab);
  t(`D5 ${tab}, complete: only tick boxes, all ticked, no line`, [toggles(tab).map(() => ["tick box", true]), [], []],
    [toggles(tab).map((f) => [kind(tab, f.key), see(tab, f.key)]), notes(tab), described(tab)]);
  t(`D5 ${tab}, complete: label and hint as in the list`, toggles(tab).map((f) => f.label + "i" + f.hint), toggles(tab).map((f) => labelOf(tab, f.key)));
  t(`D5 ${tab}: and the list has the same`, toggles(tab).map((f) => f.label + "i" + f.hint), toggles(tab).map((f) => listLabels[f.key]));
  await saveNow(tab);
  t(`D6 ${tab}, complete: saved unchanged, every character`, true, raw(tab) === before);
}
// A missing file: the app's starting values, which have every on/off setting. Save creates it with them.
for (const tab of TABS) {
  removeCfg(tab); await start(tab);
  const first = JSON.parse(area(tab).value);
  t(`D7 ${tab}, no file: tick boxes, no line`, [toggles(tab).map(() => "tick box"), []], [toggles(tab).map((f) => kind(tab, f.key)), notes(tab)]);
  await saveNow(tab);
  t(`D7 ${tab}, no file: created with what was shown`, first, cfg(tab));
}
// The line and lists that could say "(not set)" before.
await start("settings", without(complete("settings"), "carGroup"));
t("D8 only Car Group missing: the line", [NOT_SET, [NOTE], ["carGroup"]], [see("settings", "carGroup"), notes("settings"), described("settings")]);
await start("event", SMALLEST.event);
t("D8 Race Weekend without Cloud Level: the line", [NOT_SET, [NOTE], ["cloudLevel", "weatherRandomness"]], [see("event", "cloudLevel"), notes("event"), described("event")]);
await start("event", without(complete("event"), "track"));
t("D8 Track missing: the line, and the yellow warning above", [NOT_SET, [NOTE], 1], [see("event", "track"), notes("event"), above("event").length]);
// Rows do not count.
await start("event", { ...complete("event"), sessions: [{ sessionType: "Q" }] });
t("D9 a session without a day: no line", [NOT_SET, []], [shown(lists("event", "day")[0]), notes("event")]);
await start("entrylist", { forceEntryList: 0, entries: [{ drivers: [{ playerID: "S1" }] }] });
t("D9 a driver without a nationality: no line", [NOT_SET, []], [shown(lists("entrylist", "nationality")[0]), notes("entrylist")]);
await start("bop", { entries: [{ track: "spa" }] });
t("D9 a row without a car: no line", [NOT_SET, []], [shown(lists("bop", "car")[0]), notes("bop")]);
JS
```

### E. Text fields and lists of rows (UX-8, UX-9, R5, R8)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/{stale_save,missing_settings}.js - <<'JS' | node docs/qa_page.js
for (const tab of ["settings", "event"]) for (const { key } of outsideRows(tab).filter((f) => f.type === "text" && !(f.key in SMALLEST[tab]))) {
  await start(tab, SMALLEST[tab]);
  const before = raw(tab);
  write(tab, key, "a"); write(tab, key, "");
  t(`E1 ${key}: typed and emptied is no unsaved change`, [], unsavedTabs());
  await saveNow(tab);
  t(`E1 ${key}: and is left out`, true, raw(tab) === before);
  write(tab, key, "a"); await saveNow(tab); write(tab, key, ""); await saveNow(tab);
  t(`E2 ${key}: saved, then emptied: saved as empty, because the file has it`, { ...SMALLEST[tab], [key]: "" }, cfg(tab));
  await start(tab, { ...SMALLEST[tab], [key]: "a" });
  write(tab, key, ""); await saveNow(tab);
  t(`E2 ${key}: emptied when the file has it`, [{ ...SMALLEST[tab], [key]: "" }, []], [cfg(tab), askedSince()]);
  await saveNow(tab);
  t(`E2 ${key}: an empty one in the file stays`, { ...SMALLEST[tab], [key]: "" }, cfg(tab));
}
// Section 3: the form's data has the password, the file does not.
await start("settings", SMALLEST.settings);
write("settings", "password", "pw"); view("settings", "Advanced JSON");
rewrite("settings", (v) => { v.latencyStrategy = 1; }); view("settings", "Form");
t("E3 typed in the form, seen after a visit to the text", "pw", see("settings", "password"));
write("settings", "password", ""); await saveNow("settings");
t("E3 then emptied: left out, without a question", [{ ...SMALLEST.settings, latencyStrategy: 1 }, []], [cfg("settings"), askedSince()]);
// Empty values that the user wrote in Advanced JSON.
for (const [tab, key, empty] of [["settings", "password", ""], ["event", "metaData", ""], ["entrylist", "entries", []], ["bop", "entries", []]]) {
  for (const from of ["Advanced JSON", "Form"]) {
    await start(tab, SMALLEST[tab]);
    view(tab, "Advanced JSON"); rewrite(tab, (v) => { v[key] = empty; }); view(tab, "Form");
    if (from === "Advanced JSON") view(tab, from);
    await saveNow(tab);
    t(`E4 ${tab}.${key}: empty in the text, saved from ${from}: kept`, { ...SMALLEST[tab], [key]: empty }, cfg(tab));
  }
}
// Rows.
for (const [tab, add, remove, row] of [["entrylist", "+ Add Car Entry", "Remove This Car", { drivers: [{ playerID: "S1" }], raceNumber: 5 }],
  ["bop", "+ Add BoP Entry", "✕", { track: "spa", carModel: 3, ballastKg: 5, restrictor: 0 }]]) {
  await start(tab, {});
  t(`E5 ${tab}: no entries yet`, true, body(tab).querySelectorAll("p").some((p) => p.textContent === "No entries yet"));
  button(body(tab), add).click(); button(body(tab), remove).click();
  t(`E5 ${tab}: a row added and removed is no unsaved change`, [], unsavedTabs());
  await saveNow(tab);
  t(`E5 ${tab}: and entries stay missing`, {}, cfg(tab));
  button(body(tab), add).click(); await saveNow(tab);
  t(`E5 ${tab}: a row added: entries and nothing else`, [["entries"], 1], [Object.keys(cfg(tab)), cfg(tab).entries?.length]);
  button(body(tab), remove).click(); await saveNow(tab);
  t(`E6 ${tab}: removed after that save: an empty list`, { entries: [] }, cfg(tab));
  await start(tab, { entries: [row] });
  button(body(tab), remove).click(); await saveNow(tab);
  t(`E6 ${tab}: the only row of the file removed`, { entries: [] }, cfg(tab));
  await saveNow(tab);
  t(`E6 ${tab}: an empty list in the file stays`, { entries: [] }, cfg(tab));
}
JS
```

### F. Form, Advanced JSON and repair (UX-3, UX-10, R11 to R13, R17)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/{stale_save,missing_settings}.js - <<'JS' | node docs/qa_page.js
const inText = (tab) => JSON.parse(area(tab).value);
const REMOVES = (tab, key) => [`Save ${configLabel(tab)}?`, GOES, `1 setting: ${key}`];
/* Delete settings in the text, and show the form again. */
const deleteInText = (tab, ...keys) => { view(tab, "Advanced JSON"); rewrite(tab, (v) => { for (const k of keys) delete v[k]; }); view(tab, "Form"); };

for (const [tab, one, other] of [["configuration", "registerToLobby", "lanDiscovery"], ["eventRules", "isRefuellingAllowedInRace", "isRefuellingTimeFixed"]]) {
  // Everything else that could be "(not set)" is there, so that the line can only come from these two.
  const small = tab === "eventRules" ? { qualifyStandingType: 1, isMandatoryPitstopRefuellingRequired: true, isMandatoryPitstopTyreChangeRequired: true, isMandatoryPitstopSwapDriverRequired: true } : SMALLEST[tab];
  await start(tab, small);
  choice(tab, one, "On"); view(tab, "Advanced JSON");
  t(`F1 ${tab}: On is in the text, "(not set)" is not`, { ...small, [one]: stored(tab, true) }, inText(tab));
  rewrite(tab, (v) => { v[other] = stored(tab, false); }); view(tab, "Form");
  t(`F1 ${tab}: both are tick boxes in the form`, ["tick box", true, "tick box", false], [kind(tab, one), see(tab, one), kind(tab, other), see(tab, other)]);
  deleteInText(tab, one);
  t(`F2 ${tab}: deleted in the text: a list, and the line`, ["list", NOT_SET, [NOTE]], [kind(tab, one), see(tab, one), notes(tab)]);
  t(`F2 ${tab}: saved: only the other one is added, and the file never had the first`, [GOES_LIVE, { ...small, [other]: stored(tab, false) }, []], [await saveNow(tab), cfg(tab), askedSince()]);

  for (const on of [true, false]) {
    const has = { ...small, [one]: stored(tab, on), [other]: stored(tab, true) }, what = `${tab}, ${on ? "on" : "off"} in the file, deleted in the text`;
    await start(tab, has);
    const before = raw(tab); let puts = sent();
    t(`F3 ${what}: no line before`, [], notes(tab));
    deleteInText(tab, one);
    await pressSave(tab);
    t(`F3 ${what}: the question`, REMOVES(tab, one), dialogTexts());
    await choose(CANCEL);
    t(`F3 ${what}: Cancel writes and sends nothing`, ["no dialog", true, puts], [title(), raw(tab) === before, sent()]);
    view(tab, "Advanced JSON"); await pressSave(tab);
    t(`F3 ${what}: the same question from the text`, REMOVES(tab, one), dialogTexts());
    await choose(CANCEL); view(tab, "Form"); await agree(tab);
    t(`F3 ${what}: Save removes it`, ["no dialog", GOES_LIVE, without(has, one)], [title(), beside(tab), cfg(tab)]);
    await saveNow(tab);
    t(`F3 ${what}: not asked again, still gone`, [[], without(has, one)], [askedSince(), cfg(tab)]);

    await start(tab, has); deleteInText(tab, one);
    choice(tab, one, "Off"); await saveNow(tab);
    t(`F4 ${what}, then Off chosen: saved without a question`, [[], []], [askedSince(), diff({ ...has, [one]: stored(tab, false) }, cfg(tab))]);
  }
  // Saved from the text: the hidden form is brought up to date.
  await start(tab, { ...small, [one]: stored(tab, true), [other]: stored(tab, true) });
  view(tab, "Advanced JSON"); rewrite(tab, (v) => { delete v[one]; }); await agree(tab); view(tab, "Form");
  t(`F5 ${tab}: deleted and saved in the text: the form has the list and the line`, ["list", NOT_SET, [NOTE], "tick box"], [kind(tab, one), see(tab, one), notes(tab), kind(tab, other)]);
}
await start("settings", { ...SMALLEST.settings, password: "pw", centralEntryListPath: "list" });
deleteInText("settings", "password", "centralEntryListPath"); await pressSave("settings");
t("F6 two texts deleted in Advanced JSON", ["Save Server?", GOES, "2 settings: password, centralEntryListPath"], dialogTexts());
await choose("Save"); t("F6 the file", SMALLEST.settings, cfg("settings"));
await start("event", EVENT);
deleteInText("event", "sessions", "metaData"); await pressSave("event");
t("F7 Sessions and Meta Data deleted: one is reset, one removed", ["Save Race Weekend?", GOES, "1 setting: metaData", RESETS, "1 setting: sessions"], dialogTexts());
await choose("Save");
t("F7 the file: one practice session, no Meta Data", [["P"], false], [cfg("event").sessions.map((s) => s.sessionType), "metaData" in cfg("event")]);
await start("event", { track: "monza" });
t("F8 a file without sessions: the yellow warning and one practice session", [1, ["Practice"]], [above("event").length, lists("event", "type").map(shown)]);
await saveNow("event");
t("F8 saved: the session is added, and nothing else", ["track", "sessions"], Object.keys(cfg("event")));
// An unchanged view leaves the text alone, layout included.
await start("eventRules", {});
view("eventRules", "Advanced JSON"); const layout = area("eventRules").value; view("eventRules", "Form"); view("eventRules", "Advanced JSON");
t("F9 there and back without a change: the text is the same", [layout, []], [area("eventRules").value, unsavedTabs()]);
// After a repair the form follows the same rules.
await start("configuration", '{"udpPort": 9500, "tcpPort": 9501 "maxConnections": 40}');
t("F10 repair: only text, no line", [[], 1], [notes("configuration"), above("configuration").length]);
edit(area("configuration"), JSON.stringify(SMALLEST.configuration)); await pressSave("configuration");
t("F10 repaired: nothing is added, and the form has lists and the line", [SMALLEST.configuration, [], NOT_SET, NOT_SET, [NOTE]],
  [cfg("configuration"), above("configuration"), see("configuration", "registerToLobby"), see("configuration", "lanDiscovery"), notes("configuration")]);
JS
```

### G. Newer changes from elsewhere (UX-3, UX-11, R14)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/{stale_save,missing_settings}.js - <<'JS' | node docs/qa_page.js
const tab = "configuration", HAS = { ...SMALLEST.configuration, registerToLobby: 1, lanDiscovery: 1 };
const slots = (v) => write(tab, "maxConnections", String(v));
/* Someone else changes the file, and the user presses Save. */
const meanwhile = async (change) => { elsewhere(tab, change); await pressSave(tab); };

await start(tab, SMALLEST[tab]); slots(41);
await meanwhile((v) => { v.registerToLobby = 1; });
t("G1 added elsewhere, while the tab says (not set)", [THEIRS, "Register to Lobby: On new", YOURS, "Max Connections: 40 → 41"], compared());
await choose(UNCONFLICTED);
holds("G1 merged: the newer setting and the user's own, no other", tab, { ...SMALLEST[tab], registerToLobby: 1, maxConnections: 41 });
t("G1 the tab: a tick box now, and a list for the one still missing", ["tick box", true, NOT_SET, [NOTE]], [kind(tab, "registerToLobby"), see(tab, "registerToLobby"), see(tab, "lanDiscovery"), notes(tab)]);
await start(tab, SMALLEST[tab]);
await meanwhile((v) => { v.registerToLobby = 0; });
t("G2 without an edit: missing settings are not the user's changes", [THEIRS, "Register to Lobby: Off new", YOURS, NONE], compared());
await choose(LOAD);
t("G2 Load Newer Settings: the tick box", ["tick box", false, NOT_SET, [NOTE], []], [kind(tab, "registerToLobby"), see(tab, "registerToLobby"), see(tab, "lanDiscovery"), notes(tab), unsavedTabs()]);
await pressSave(tab);
holds("G2 saved after that: nothing is added", tab, { ...SMALLEST[tab], registerToLobby: 0 });

// The other tabs, untouched, while an unknown setting is added elsewhere.
for (const other of TABS.filter((x) => x !== tab)) {
  await start(other, SMALLEST[other]);
  elsewhere(other, (v) => { v.future = 1; }); await pressSave(other);
  t(`G3 ${other}: nothing is listed as the user's`, [THEIRS, "future: 1 new", YOURS, NONE], compared());
}

for (const [how, act, first] of [
  ["(not set) after a save", async () => { choice(tab, "registerToLobby", "On"); await saveNow(tab); choice(tab, "registerToLobby", NOT_SET); }, []],
  ["deleted in the text", async () => { choice(tab, "registerToLobby", "On"); await saveNow(tab); view(tab, "Advanced JSON"); rewrite(tab, (v) => { delete v.registerToLobby; }); view(tab, "Form"); }, ["Save Network?", GOES, "1 setting: registerToLobby"]],
]) {
  await start(tab, SMALLEST[tab]); await act();
  await meanwhile((v) => { v.maxConnections = 50; });
  // What was deleted in the text is asked about first. Then comes the dialog about newer settings.
  t(`G4 ${how}: ${first.length ? "asked first" : "not asked first"}`, first[0] ?? "Not saved: Network changed elsewhere", title());
  if (first.length) { t(`G4 ${how}: that question`, first, dialogTexts()); await choose("Save"); }
  t(`G4 ${how}: listed as removed`, [THEIRS, "Max Connections: 40 → 50", YOURS, "Register to Lobby: On → — removed"], compared());
  await choose(UNCONFLICTED);
  holds(`G4 ${how}: the merge leaves it out`, tab, { ...SMALLEST[tab], maxConnections: 50 });
}
await start(tab, SMALLEST[tab]); choice(tab, "registerToLobby", "Off");
await meanwhile((v) => { v.registerToLobby = 1; });
t("G5 both chose, and differently: a conflict", [CONFLICTS, "Register to Lobby: On new elsewhere / Off new yours"], compared());
await choose(ANYWAY);
holds("G5 Save Anyway: the user's", tab, { ...SMALLEST[tab], registerToLobby: 0 });
await start(tab, SMALLEST[tab]); choice(tab, "registerToLobby", "On");
await meanwhile((v) => { v.registerToLobby = 1; });
t("G5 both chose the same: no question", ["no dialog", GOES_LIVE], [title(), beside(tab)]);
// Rows that are missing.
await start("bop", {}); elsewhere("bop", (v) => { v.entries = [{ track: "spa", carModel: 3 }]; }); await pressSave("bop");
t("G6 entries added elsewhere: the untouched tab does not undo them silently", [true, NONE], [compared()?.[1]?.startsWith("BoP Entries: [{"), compared()?.at(-1)]);
JS
```

### H. Special values (UX-1, UX-6, R2, R6, R7, R10)

Wrong values in tick boxes are refused by name in F16 of the [track-car-lists plan](track-car-lists-test-plan.md). Here: they are not taken for missing ones.

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/{stale_save,missing_settings}.js - <<'JS' | node docs/qa_page.js
for (const tab of WITH_TOGGLES) {
  const nulls = Object.fromEntries(toggles(tab).map((f) => [f.key, null]));
  await start(tab, { ...SMALLEST[tab], ...nulls });
  t(`H1 ${tab}: null says "(not set)", with the line`, [toggles(tab).map(() => NOT_SET), [NOTE], []], [toggles(tab).map((f) => see(tab, f.key)), notes(tab), unsavedTabs()]);
  await pressSave(tab);
  t(`H1 ${tab}: a save drops each null`, SMALLEST[tab], cfg(tab));
}
for (const [tab, key] of [["settings", "password"], ["event", "metaData"], ["entrylist", "entries"], ["bop", "entries"]]) {
  await start(tab, { ...SMALLEST[tab], [key]: null }); await pressSave(tab);
  t(`H2 ${tab}.${key}: null is dropped`, SMALLEST[tab], cfg(tab));
}
for (const [tab, key] of [["configuration", "registerToLobby"], ["entrylist", "forceEntryList"], ["eventRules", "isRefuellingTimeFixed"]]) for (const bad of [2, "yes", []]) {
  await start(tab, { ...SMALLEST[tab], [key]: bad });
  const before = raw(tab), seen = [kind(tab, key), see(tab, key), above(tab).length];
  const state = await saveNow(tab), said = dialog();
  t(`H3 ${tab}.${key} holding ${JSON.stringify(bad)}: an empty tick box and the warning`, ["tick box", false, 1], seen);
  t(`H3 ${tab}.${key} holding ${JSON.stringify(bad)}: refused by name, file unchanged`, ["⚠ Not Saved", true, true], [state, said.includes(key), raw(tab) === before]);
}
await start("eventRules", { isRefuellingTimeFixed: 1 });
t("H4 1 in Race Rules: a tick box and the warning, as before", ["tick box", true, 1], [kind("eventRules", "isRefuellingTimeFixed"), see("eventRules", "isRefuellingTimeFixed"), above("eventRules").length]);
await pressSave("eventRules");
t("H4 saved as true, and nothing added", { isRefuellingTimeFixed: true }, cfg("eventRules"));
await start("settings", { carGroup: "GT3" });
const state = await saveNow("settings"), said = dialog();
t("H5 no Server Name: refused, the reason is that it is missing", ["⚠ Not Saved", true, false], [state, /serverName: is missing/.test(said), said.includes("must not be empty")]);
t("H5 nothing written", { carGroup: "GT3" }, cfg("settings"));
await start("settings", { ...SMALLEST.settings, isPrePhaseLocked: 1 });
t("H6 only the old name of Lock Preparation Phase: (not set)", NOT_SET, see("settings", "isPrepPhaseLocked"));
await pressSave("settings");
t("H6 neither name is written", SMALLEST.settings, cfg("settings"));
await start("settings", { ...SMALLEST.settings, future: { a: null }, spare: [1] });
await pressSave("settings");
t("H7 settings that the form does not know are kept", { ...SMALLEST.settings, future: { a: null }, spare: [1] }, cfg("settings"));
JS
```

## 4. Browser tests

Only what the command line cannot show.

### M. In a real browser

A script does W6: saving both ways with the keyboard. It is in [missing_settings.py](qa_steps/missing_settings.py); [qa_browser.py](qa_browser.py) says what it needs. Do not repeat it by hand. After a failure look at `.qa/shots/FAIL-W6.png`.

```sh
python3 docs/qa_server.py reset "" && python3 docs/qa_browser.py missing_settings
```

### By hand

Run this first, then sign in. It gives Race Rules one setting of each kind, and leaves both on/off settings out of Network:

```bash
python3 docs/qa_server.py reset ""
python3 - <<'PY'
import json, pathlib
def put(name, value):
    pathlib.Path(f".qa/data/cfg/{name}.json").write_bytes(("\ufeff" + json.dumps(value, indent=2)).encode("utf-16-le"))
put("eventRules", {"qualifyStandingType": 1, "pitWindowLengthSec": 600, "isRefuellingTimeFixed": True})
put("configuration", {"udpPort": 9500, "tcpPort": 9501, "maxConnections": 40})
put("entrylist", {})
PY
```

**Snippet 1**, the layout of the open tab:

```js
(() => {
  const tab = [...document.querySelectorAll('[id^="body-"]')].find((b) => b.offsetParent && b.querySelector(".save-bar"));
  const box = (e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height].map(Math.round); };
  const note = tab.querySelector(".not-set-note"), page = document.documentElement;
  return { sideways: page.scrollWidth - page.clientWidth, note: note && [box(note), getComputedStyle(note).fontSize, getComputedStyle(note).color],
    fields: [...tab.querySelectorAll("[data-key]")].map((e) => [e.dataset.key, e.type, getComputedStyle(e).fontSize, ...box(e)]) };
})()
```

| ID | Do this | Expected |
| --- | --- | --- |
| W1 | Desktop width, Race Rules. Look, then snippet 1 | As the sketch in section 3 of the UX: the line is grey and small, above the settings and below the Form button. Refuelling Allowed is a list like Qualifying Standing, with its label and hint above it, beside the tick box of Refuelling Time Fixed. No field overlaps or sticks out. `sideways` is 0 |
| W2 | Open the list of Refuelling Allowed. Show its hint by hover, then by focus | On, Off, (not set), in this order, "(not set)" chosen. The hint is that of the setting and can be read |
| W3 | Race Rules, Network, Server and Entry List at 760 and 320px, each after a reload. Snippet 1 | Two columns at 760px and one at 320px; Entry List has one field above the cars. The lists are as wide as the other fields in the columns and their text is as large. The line wraps. `sideways` is 0. In the Entry List the line is above Force Entry List, and that above "No entries yet" |
| W4 | Race Rules, keyboard only: Tab from Advanced JSON through the settings | The order is that on screen: each hint, then its field, and the list where its tick box would be. The focus can be seen on the list as on the other lists |
| W5 | On the list: type "Of", then "On", then use the arrow keys | Off, On, and one step per key, as in Qualifying Standing. "(not set)" can be reached |
| W7 | Choose Off, save, reload the page | An empty tick box. The line is still there for the other lists |
| W8 | Read the accessibility tree of Race Rules (`read_page`), and the list in the browser's accessibility panel if there is one | The list has the name "Refuelling Allowed", without the hint, the value "(not set)" and the line as its description. Qualifying Standing has no description |
| W9 | Network: delete nothing, open Advanced JSON | The text has no `registerToLobby`, and the line is not to be seen there |
| W10 | Presets: Apply on Source Preset with Race Rules opened and unchanged. Then with On chosen and not saved | The question names no tab the first time, and Race Rules the second time |
| W11 | Read the console messages | No errors |

Then the browser steps of the older plans that this change touches, most relevant first. Group M of each plan runs them: `python3 docs/qa_run.py checks docs/<name>-test-plan.md M`.

| Plan | Why |
| --- | --- |
| `track-car-lists` | Save unchanged in the browser, a form built from the text, widths |
| `config-validation` | Save each form unchanged, the question about removed settings, the form after a repair |
| `stale-save` | What counts as the user's change, the tab after the dialog, labels of the Entry List |
| `entry-list-settings` | The Entry List form is collected in the changed function |
| `value-ranges` | Saving a form, the warning on a phone. **By hand:** W6, a hint on the Server tab |
| `apply-dialog` | Unsaved changes in a tab |
| `failed-load` | The form after Try Again |

## 5. What this plan cannot cover

- What the game server does with a missing setting. It needs a real server.
- A real phone, a real screen reader, and browsers other than the one used.
- The README text (UX-15): read it. A save leaves out settings that are not in the file, and "(not set)" is explained.

## 6. Report

Report in your reply: the commit tested, PASS / FAIL / NOT RUN per ID, steps and evidence for each failure, and a verdict. Put longer notes in `.claude/run/qa.md`, because `clean` deletes `.qa/`. Do not record results in this plan. Blockers are: a save that writes a setting which the user has not set, a missing setting shown as on or off, a setting of the file lost without the user removing it, and a Race Rules setting saved as 1 or 0.
