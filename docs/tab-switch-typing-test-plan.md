# Typed text survives a tab switch: QA test plan

For an AI agent checking an implementation of [tab-switch-typing-design.md](tab-switch-typing-design.md) ([issue #50](https://github.com/Crooked-One/matts-acc-manager/issues/50) and [issue #42](https://github.com/Crooked-One/matts-acc-manager/issues/42)). "§" refers to its sections, and §B1 to §B15 to the behaviours in its section 6. The checks have numbers of their own.

The change in three sentences: text typed while repairing an invalid config file is still there after a visit to another tab. An answer that comes late never replaces a tab that was filled meanwhile, and one from before a preset was applied is never shown. The question before an apply also names a repair tab with typed text.

## 1. Start and stop the test copy

```bash
python3 docs/qa_server.py start ""    # http://127.0.0.1:8390, sign in with admin / admin
python3 docs/qa_server.py stop
```

`restart` loads backend changes. `reset ""` restores the test data. `clean` stops it and deletes `.qa/`. If port 8390 is in use, set `QA_PORT=8392` for every command.

- Use `127.0.0.1`, not `localhost`, which shares its login cookie with the dev server.
- Report problems; do not fix them. Do not edit app code or `./data`.
- One agent per checkout at a time. Run `clean` when finished.

**Test data:** each check writes the file it needs. The live file is mostly Race Weekend with the track Monza and rain 0.1. Broken files hold `{ broken`.

## 2. Check first

- **Two loads of one tab (A).** What is typed after the first answer survives the second, whatever that is and whichever of the two requests it belongs to.
- **Text for repair survives a tab switch (A3, B).**
- **A save from a repair tab never overwrites a file that was fixed elsewhere without asking (D)**, also after a tab switch and after an apply.
- **An answer from before an apply is neither shown nor kept (E6, E7).** The next save would otherwise compare with the wrong settings.
- **Not every file that looks empty is broken (G):** `0`, `false`, `""` and `null` are valid JSON.

## 3. Command-line tests

```bash
python3 docs/qa_run.py checks docs/tab-switch-typing-test-plan.md
```

Then the tests of the other impacted areas. No Python test file: the server does not change.

| Plan | Groups |
| --- | --- |
| `failed-load` | A M |
| `stale-save` | A D E F M |
| `untrue-replies` | A C |
| `apply-dialog` | D E M |
| `config-validation` | C M |
| `missing-settings` | F |
| `safe-config-writes` | B C M |
| `track-car-lists` | F H I M |
| `nested-removals` | D E F G M |
| `preset-import-export` | M |

The helpers come from [stale_save.js](qa_fixtures/stale_save.js), [untrue_replies.js](qa_fixtures/untrue_replies.js) and [tab_switch_typing.js](qa_fixtures/tab_switch_typing.js). `shows()` says in one line what a tab shows. `holdBack()` holds the answers to the requests for a file and gives them to the page one by one: each has what the file held when it was asked for. The page of these checks has no `hashchange` event, so one click is one request. W1 looks at the real two.

### A. The central check (§B11, §B1)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/{stale_save,untrue_replies,tab_switch_typing}.js - <<'JS' | node docs/qa_page.js
const FIRST = [["a form", EVENT, MONZA], ["a text for repair", BROKEN, REPAIR(BROKEN)]];
// What the other request finds in the file (null: the same as the first), or what its answer is instead.
const LATE = [["succeeds", NEWER], ["finds a broken file", OTHER], ["fails", null, DISK_ERROR], ["is lost", null, dropped]];
const ORDER = [["in the order of the requests", 0, 1], ["the last request first", 1, 0]];

for (const [what, file, want] of FIRST) for (const [late, other, how] of LATE) for (const [order, first, second] of ORDER) {
  const id = `A1 ${what}, then an answer that ${late}, ${order}`;
  const files = []; files[first] = file; files[second] = other ?? file;
  const held = await twoLoads(files);
  await held.answer(first);
  t(`${id}: the first answer fills the tab`, [want, 2], [shows(E), held.count()]);
  const mine = typeSomething();
  await held.answer(second, how);
  t(`${id}: the typing stays and is unsaved`, [mine, [WEEKEND]], [shows(E), unsavedTabs()]);
  await away(E);
  t(`${id}: also after another tab, without a new request`, [mine, [WEEKEND], 2], [shows(E), unsavedTabs(), held.count()]);
  // The save still belongs to the answer that is shown. If the file holds something else by now, it asks.
  honest(); toast(""); const before = fileText(E);
  await press(E, "Save");
  if (files[1] === file) t(`${id}: Save writes the typing`, ["no dialog", "event saved", 0.7], [title(), toastText(), fileOf(E).rain]);
  else t(`${id}: Save asks first and writes nothing`, ["Not saved: Race Weekend changed elsewhere", true], [title(), fileText(E) === before]);
}

// The later good answer is dropped as well when nothing was typed (§2), and a save still notices the newer file.
for (const [order, first, second] of ORDER) {
  const files = []; files[first] = EVENT; files[second] = NEWER;
  const held = await twoLoads(files);
  await held.answer(first); await held.answer(second);
  t(`A2 nothing typed, ${order}: the first good answer stays`, [MONZA, []], [shows(E), unsavedTabs()]);
}

// Repair mode and a visit to another tab, without any late answer.
await fresh(E, BROKEN); edit(area(E), TYPED);
await away(E);
t("A3 text for repair, after another tab", [REPAIR(TYPED), [WEEKEND]], [shows(E), unsavedTabs()]);
await press(E, "Save");
t("A3 and it can be saved", ["no dialog", ZOLDER, []], [title(), shows(E), diff(FIXED, fileOf(E))]);
JS
```

### B. A repair tab, and other tabs (§B1 to §B3, §B9)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/{stale_save,untrue_replies,tab_switch_typing}.js - <<'JS' | node docs/qa_page.js
// Every config tab, with text that is not JSON yet and with text that is.
for (const { file: tab, label } of CONFIG_TABS.filter((x) => x.file)) {
  await fresh(tab, BROKEN);
  for (const text of ['{ "half": ', '{"entries": []}']) {
    edit(area(tab), text);
    const from = requests.length;
    await away(tab);
    t(`B1 ${label}, ${text}: the text stays, the file is not asked for`, [REPAIR(text), 0, [label]], [shows(tab), loads(tab, from), unsavedTabs()]);
    await away(tab, undefined, "presets");
    t(`B1 ${label}, ${text}: also after a second visit`, [REPAIR(text), 0, [label]], [shows(tab), loads(tab, from), unsavedTabs()]);
  }
  setCfg(tab, {});
}

// Nothing typed, or put back as it was: the file is read again, because it may have been fixed.
const UNCHANGED = [
  ["B2 nothing typed", () => {}],
  ["B3 typed and put back", () => { edit(area(E), TYPED); edit(area(E), BROKEN); }],
  ["B3 typed, another tab, then put back", async () => { edit(area(E), TYPED); await away(E); edit(area(E), BROKEN); }]];
for (const [id, act] of UNCHANGED) for (const [what, meanwhile, want] of [
  ["fixed elsewhere", () => setCfg(E, NEWER), SPA],
  ["still broken", () => {}, REPAIR(BROKEN)],
  ["broken in another way", () => setCfg(E, OTHER), REPAIR(OTHER)]]) {
  await fresh(E, BROKEN); await act();
  t(`${id}: not unsaved`, [], unsavedTabs());
  const from = requests.length;
  await away(E, meanwhile);
  t(`${id}, ${what}: read again`, [want, 1, []], [shows(E), loads(E, from), unsavedTabs()]);
}
await fresh(E, BROKEN); await away(E, () => removeCfg(E));
t("B4 deleted elsewhere: the form with the default settings", true, shows(E).startsWith("form"));
// It is a normal tab from then on.
await fresh(E, BROKEN); await away(E, () => setCfg(E, NEWER)); let from = requests.length;
const mine = typeSomething(); await away(E);
t("B5 fixed elsewhere: the form then keeps what is typed", [mine, 0], [shows(E), loads(E, from)]);

// The second reading fails, or takes its time and the user comes and goes.
await fresh(E, BROKEN); answerWith("GET", CONFIG(E), DISK_ERROR); await away(E);
t("B6 the second reading fails", ["could not load: Disk error", []], [shows(E), unsavedTabs()]);
honest(); await away(E);
t("B6 opened once more", REPAIR(BROKEN), shows(E));
const held = holdBack(E);
await away(E); await away(E);
t("B7 while it is read again nothing is unsaved", ["loading…", []], [shows(E), unsavedTabs()]);
await held.answer(0); edit(area(E), TYPED); await held.answer(1);
t("B7 the first answer counts, and the typing stays", [REPAIR(TYPED), [WEEKEND]], [shows(E), unsavedTabs()]);

// A file above the size limit: the editor is empty.
const HUGE = "{" + " ".repeat(1048577);
await fresh(B, HUGE);
t("B8 too large: an empty editor", [REPAIR(""), []], [shows(B), unsavedTabs()]);
from = requests.length; await away(B);
t("B8 too large, nothing typed: read again", [REPAIR(""), 1], [shows(B), loads(B, from)]);
edit(area(B), '{"entries": []}'); from = requests.length; await away(B);
t("B8 too large, typed: the text stays", [REPAIR('{"entries": []}'), 0, [BOP]], [shows(B), loads(B, from), unsavedTabs()]);
edit(area(B), ""); await away(B, () => setCfg(B, { entries: [] }));
t("B8 too large, emptied again: read again", "form", shows(B));

// A save that was refused changes nothing about this. The text beside Save stays too.
const WRONG = JSON.stringify({ ...EVENT, track: 7 });
for (const [what, text, before, note] of [
  ["not JSON", '{ "half": ', () => {}, ""],
  ["a wrong value", WRONG, () => {}, "⚠ Not Saved"],
  ["no connection", TYPED, () => { offline = true; }, "⚠ Failed to fetch"],
  ["no right to write", TYPED, () => chmod("cfg/event.json", 0o444), "⚠ Not Saved"]]) {
  await fresh(E, BROKEN); edit(area(E), text);
  before(); await press(E, "Save"); offline = false; chmod("cfg/event.json", 0o644);
  await shut(); await away(E);
  t(`B9 save refused, ${what}: the text stays`, [REPAIR(text), note, [WEEKEND]], [shows(E), beside(E), unsavedTabs()]);
}
JS
```

### C. Loads that fail (§B12, §B13)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/{stale_save,untrue_replies,tab_switch_typing}.js - <<'JS' | node docs/qa_page.js
const NOT_LOADED = "could not load: Disk error";
for (const [order, first, second] of [["in the order of the requests", 0, 1], ["the last request first", 1, 0]]) {
  let held = await twoLoads([EVENT, EVENT]);
  await held.answer(first, DISK_ERROR);
  t(`C1 ${order}: the first answer is a failure`, [NOT_LOADED, false], [shows(E), E in loadedData]);
  await held.answer(second);
  t(`C1 ${order}: the second succeeds`, [MONZA, []], [shows(E), unsavedTabs()]);

  held = await twoLoads([EVENT, EVENT]);
  await held.answer(first, DISK_ERROR); await held.answer(second, DISK_ERROR);
  t(`C2 ${order}: both fail`, [NOT_LOADED, ["Try Again"], false], [shows(E), body(E).querySelectorAll("button").map((b) => b.textContent), E in loadedData]);
  honest(); await press(E, "Try Again");
  t(`C2 ${order}: Try Again`, MONZA, shows(E));
}

// Try Again while an older request is still under way. Whichever answers well first fills the tab.
for (const [late, how] of [["succeeds", undefined], ["fails", DISK_ERROR], ["finds a broken file", BROKEN_OLD]]) {
  for (const [who, first, second] of [["the older request", 1, 2], ["Try Again", 2, 1]]) {
    const held = await twoLoads([EVENT, EVENT]);
    await held.answer(0, DISK_ERROR); await press(E, "Try Again");
    t(`C3 ${who} first, the other ${late}: Try Again asks once more`, ["loading…", 3], [shows(E), held.count()]);
    await held.answer(first);
    t(`C3 ${who} answers first: its answer fills the tab`, MONZA, shows(E));
    const mine = typeSomething(); await held.answer(second, how);
    t(`C3 ${who} answers first, the other ${late}: the typing stays`, [mine, [WEEKEND]], [shows(E), unsavedTabs()]);
  }
}
JS
```

### D. Saving from a repair tab (§B4, §B7, §B8)

No file that was fixed elsewhere may be overwritten without a question. The server decides that from the version of the broken file, which the tab must therefore keep.

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/{stale_save,untrue_replies,tab_switch_typing}.js - <<'JS' | node docs/qa_page.js
const CHANGED = "Not saved: Race Weekend changed elsewhere", INTRO = "event.json was changed somewhere else after this tab opened it for repair. Nothing has been saved yet.";
await store("weekend", { event: { track: "spa", sessions: EVENT.sessions } });
await store("rules", { eventRules: { tyreSetCount: 7 } });
/* What happens between typing and Save. `fix` changes the file elsewhere. */
const WAYS = [
  ["at once", async (fix) => fix()],
  ["after another tab", async (fix) => away(E, fix)],
  ["after two other tabs", async (fix) => { await away(E, fix); await away(E, undefined, B); }],
  ["after an apply that was cancelled", async (fix) => away(E, async () => { await askApply("weekend"); await choose(CANCEL); await fix(); })],
  ["after an apply that was refused", async (fix) => away(E, async () => { await askApply("weekend"); await choose(NO); await shut(); await fix(); })],
  ["after a save that was not confirmed", async (fix) => { spoil("PUT", SAVE, false); await press(E, "Save"); honest(); await shut(); await away(E, fix); }]];
for (const [when, act] of WAYS) {
  await fresh(E, BROKEN); const version = await versionOfBroken(E); edit(area(E), TYPED);
  await act(() => {}); let sent = watchSaves();
  await press(E, "Save");
  t(`D1 ${when}: Save sends the version of the broken file and no settings to compare`, [[version, null, []]], sent.map((s) => [s.version, s.base, s.changed]));
  t(`D1 ${when}: the file was left alone, so it is saved`, ["no dialog", ZOLDER, []], [title(), shows(E), diff(FIXED, fileOf(E))]);

  await fresh(E, BROKEN); edit(area(E), TYPED);
  await act(() => setCfg(E, NEWER)); const done = watch(E);
  t(`D2 ${when}, fixed elsewhere with other settings: the text is there`, REPAIR(TYPED), shows(E));
  await press(E, "Save");
  t(`D2 ${when}: Save asks`, [CHANGED, INTRO, [LOAD + "*", ANYWAY, CANCEL]], [title(), says()[0], choices()]);
  await shut(); await away(E);
  t(`D2 ${when}: Cancel and another tab: the text is still there, nothing was written`, [REPAIR(TYPED), "⚠ Not Saved", [], [0, 0]], [shows(E), beside(E), diff(NEWER, fileOf(E)), done()]);
  await press(E, "Save");
  t(`D2 ${when}: the next Save asks again`, [CHANGED, []], [title(), diff(NEWER, fileOf(E))]);
  await choose(ANYWAY);
  t(`D2 ${when}: Save Anyway`, ["no dialog", ZOLDER, []], [title(), shows(E), diff(FIXED, fileOf(E))]);

  await fresh(E, BROKEN); edit(area(E), TYPED);
  await act(() => setCfg(E, FIXED)); await press(E, "Save");
  t(`D3 ${when}, fixed elsewhere in the same way: no question`, ["no dialog", ZOLDER, []], [title(), shows(E), unsavedTabs()]);
}

// A save that is not confirmed, and a preset that is applied while it is under way.
for (const [how, written] of HOW) for (const preset of [false, true]) {
  const id = `D4 not confirmed, ${how}${preset ? ", a preset applied meanwhile" : ""}`;
  await fresh(E, BROKEN); edit(area(E), TYPED);
  const { until, open: release } = gate();
  spoil("PUT", SAVE, written, { until }); await press(E, "Save");
  if (preset) {
    showTab("presets"); await settle(); await askApply("rules"); await choose(NO);
    t(`${id}: it was applied`, ["no dialog", 7], [title(), fileOf("eventRules").tyreSetCount]);
    setCfg("eventRules", { tyreSetCount: 4 });
  }
  release(); await settle(); honest();
  t(`${id}: the message`, "Save not confirmed", message()[0]);
  await shut(); const from = requests.length; await away(E);
  t(`${id}: the text and the note stay after another tab`, [REPAIR(TYPED), "⚠ Save Not Confirmed", [WEEKEND], 0], [shows(E), beside(E), unsavedTabs(), loads(E, from)]);
  await press(E, "Save");
  t(`${id}: Save again settles it`, ["no dialog", ZOLDER, [], []], [title(), shows(E), diff(FIXED, fileOf(E)), unsavedTabs()]);
}

// The same, but the file is fixed elsewhere and the preset changes it.
await fresh(E, BROKEN); edit(area(E), TYPED);
const { until, open: release } = gate();
spoil("PUT", SAVE, false, { until }); await press(E, "Save");
setCfg(E, EVENT); showTab("presets"); await settle(); await askApply("weekend"); await choose(NO);
t("D5 the preset is applied to the fixed file", "spa", fileOf(E).track);
release(); await settle(); honest(); await shut(); await away(E);
t("D5 the text stays", REPAIR(TYPED), shows(E));
await press(E, "Save");
t("D5 Save asks, and the preset's settings are still there", [CHANGED, "spa"], [title(), fileOf(E).track]);

// The user leaves and comes back during the save.
await fresh(E, BROKEN); edit(area(E), TYPED);
const answer = hold(), from = requests.length;
await press(E, "Save"); await away(E);
t("D6 during the save: the text, locked, and not loaded again", [REPAIR(TYPED), false, 0], [shows(E), edit(area(E), "x"), loads(E, from)]);
answer(); await settle();
t("D6 after the answer: the normal form", [ZOLDER, "event saved", []], [shows(E), toastText(), unsavedTabs()]);
JS
```

### E. Applying a preset (§B5, §B6, §B14)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/{stale_save,untrue_replies,tab_switch_typing}.js - <<'JS' | node docs/qa_page.js
await store("weekend", { event: { track: "spa", sessions: EVENT.sessions } });
await store("balance", { bop: { entries: [] } });
const MINE = '{"entries": []}';
/* Balance of Performance in repair, with this typed (null: nothing), then the question before an apply. */
async function typedThenApply(text, preset = "weekend") {
  await fresh("dashboard"); setCfg(E, EVENT); await fresh(B, BROKEN);
  if (text !== null) edit(area(B), text);
  showTab("presets"); await settle(); await askApply(preset);
}

await typedThenApply(MINE);
t("E1 the question names the repair tab, once and as for other tabs", [`⚠ Unsaved changes in ${BOP} will be lost if you select Yes or No. Cancel keeps them.`], warned().filter((s) => s.includes("Unsaved")));
await choose(CANCEL); await away(B);
t("E1 Cancel keeps the text", [REPAIR(MINE), [BOP]], [shows(B), unsavedTabs()]);
await fresh(E, EVENT); setCfg(B, BROKEN); showTab(B); await settle(); edit(area(B), MINE); showTab(E); type(E, "rain", "0.7");
showTab("presets"); await settle(); await askApply("weekend");
t("E1 together with a normal tab", `${WEEKEND}, ${BOP}`, named());

// Nothing typed, or put back.
for (const [what, text] of [["nothing typed", null], ["typed and put back", BROKEN]]) {
  await typedThenApply(text);
  t(`E2 ${what}: the question names no tab`, "", named());
}

// An apply that is refused changes no file. Its message about a disk error names the tabs that keep their changes.
await typedThenApply(MINE, "balance"); await choose(NO);
t("E3 refused, because of the broken file", ["Preset not applied", true], [title(), asked()?.textContent.includes("bop.json is not valid JSON") ?? false]);
await shut(); await away(B);
t("E3 refused: the text stays", [REPAIR(MINE), [BOP]], [shows(B), unsavedTabs()]);
await typedThenApply(MINE); chmod("cfg/event.json", 0o444); await choose(NO); chmod("cfg/event.json", 0o644);
t("E3 refused by the disk: the message names the tab", ["Preset not applied", true], [title(), says().some((s) => s.endsWith(`Your unsaved changes in ${BOP} are still there.`))]);
await shut(); await away(B);
t("E3 refused by the disk: that is true", REPAIR(MINE), shows(B));

// One that went through, or may have.
for (const [what, before, heading] of [
  ["applied", () => {}, "no dialog"],
  ["a server error", () => answerWith("POST", "/api/presets/weekend/apply", DISK_ERROR), "Apply failed"],
  ["not confirmed", () => spoil("POST", "/api/presets/weekend/apply", true), "Apply not confirmed"]]) {
  await typedThenApply(MINE); before(); await choose(NO); honest();
  t(`E4 ${what}`, heading, title());
  await shut(); await askApply("weekend");
  t(`E4 ${what}: the text is given up, so the next question does not name it`, "", named());
  await choose(CANCEL); const from = requests.length;
  showTab(B); await settle();
  t(`E4 ${what}: the tab shows the file`, [REPAIR(BROKEN), 1, []], [shows(B), loads(B, from), unsavedTabs()]);
}
await fresh(B, { entries: [] });

// An answer from before the apply, which comes before or after the new one. The real apply, with the tab
// open (reached with the browser's Back button) or closed.
for (const open of [false, true]) for (const [old, how] of [["good", undefined], ["failed", DISK_ERROR], ["broken file", BROKEN_OLD]]) for (const oldFirst of [true, false]) {
  const id = `${open ? "E7 tab open" : "E6 tab closed"}, old answer ${old}, ${oldFirst ? "before" : "after"} the new one`;
  await unopened(E, EVENT); const held = holdBack(E);
  showTab(E); await settle();
  if (!open) { showTab("presets"); await settle(); }
  await askApply("weekend"); await choose(NO);
  t(`${id}: applied`, ["no dialog", "spa", open ? 2 : 1], [title(), fileOf(E).track, held.count()]);
  if (oldFirst) {
    await held.answer(0, how);
    t(`${id}: the old answer is not shown and not kept`, ["loading…", false], [shows(E), E in loadedData]);
  }
  if (!open) { showTab(E); await settle(); }
  await held.answer(1);
  t(`${id}: the preset's values`, [SPA, "spa"], [shows(E), loadedData[E]?.track]);
  const mine = typeSomething();
  if (!oldFirst) await held.answer(0, how);
  t(`${id}: what is typed then stays`, [mine, [WEEKEND], "spa"], [shows(E), unsavedTabs(), loadedData[E]?.track]);
  honest(); await press(E, "Save");
  t(`${id}: Save keeps the preset and adds the typing`, ["no dialog", "spa", 0.7], [title(), fileOf(E).track, fileOf(E).rain]);
}
JS
```

### F. Other ways to load a tab (§5.3)

Each of them starts while an older request of the tab is still under way, which must not get in the way.

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/{stale_save,untrue_replies,tab_switch_typing}.js - <<'JS' | node docs/qa_page.js
const OLD = [["succeeds", undefined], ["fails", DISK_ERROR], ["finds a broken file", BROKEN_OLD]];
const RELOAD_ERROR = reply(500, { detail: "Reload failed" });
/* Two requests, the first one answered. The third is that of the reload. */
const started = async (file) => { const held = await twoLoads([file, file]); await held.answer(0); return held; };

// The reload after a save: in repair mode, and of a file with values that the server may not accept.
for (const [what, file, change] of [
  ["repaired", BROKEN, () => edit(area(E), TYPED)],
  ["wrong value corrected", { ...FIXED, rain: 5 }, () => type(E, "rain", "0.7")]]) for (const [old, how] of OLD) {
  const id = `${what}, the old answer ${old}`;
  let held = await started(file); change(); await press(E, "Save");
  t(`F1 ${id}: saved, and loading again`, ["loading…", 3, 0.7], [shows(E), held.count(), fileOf(E).rain]);
  await held.answer(1, how);
  t(`F1 ${id}: the old answer is not shown`, "loading…", shows(E));
  await held.answer(2);
  t(`F1 ${id}: the saved settings, and no warning`, [ZOLDER, [], []], [shows(E), above(E), unsavedTabs()]);

  held = await started(file); change(); await press(E, "Save"); await held.answer(2);
  if (E in loadedData) type(E, "rain", "0.2");
  await held.answer(1, how);
  t(`F2 ${id}, after the reload: what is typed stays`, ["form: zolder, rain 0.2", [WEEKEND]], [shows(E), unsavedTabs()]);

  held = await started(file); change(); await press(E, "Save"); await held.answer(2, RELOAD_ERROR);
  t(`F3 ${id}: the reload fails`, ["could not load: Reload failed", false], [shows(E), E in loadedData]);
  await held.answer(1, how);
  t(`F3 ${id}: the old answer is not shown`, ["could not load: Reload failed", false], [shows(E), E in loadedData]);
  honest(); await away(E);
  t(`F3 ${id}: opening the tab again shows what was saved`, ZOLDER, shows(E));
}

// The two answers to the dialog about newer settings that read the file by themselves.
for (const [label, want] of [[LOAD, SPA], [UNCONFLICTED, "form: spa, rain 0.7"]]) for (const [old, how] of OLD) {
  const id = `${label}, the old answer ${old}`;
  const start = async () => { const held = await started(EVENT); typeSomething(); elsewhere(E, (v) => { v.track = "spa"; }); await press(E, "Save"); await choose(label); return held; };
  let held = await start(); await held.answer(2);
  t(`F4 ${id}: the newer settings`, ["no dialog", want], [title(), shows(E)]);
  if (E in loadedData) type(E, "rain", "0.2");
  await held.answer(1, how);
  t(`F4 ${id}: what is typed then stays`, ["form: spa, rain 0.2", [WEEKEND]], [shows(E), unsavedTabs()]);

  held = await start(); await held.answer(2, RELOAD_ERROR);
  const failed = label === LOAD ? ["form: monza, rain 0.7", [WEEKEND]] : ["could not load: Reload failed", []];
  t(`F5 ${id}: the reading fails`, [label === LOAD ? "Not saved: Race Weekend changed elsewhere" : "no dialog", ...failed], [title(), shows(E), unsavedTabs()]);
  if (label === LOAD) await choose(CANCEL);
  await held.answer(1, how);
  t(`F5 ${id}: the old answer changes nothing`, failed, [shows(E), unsavedTabs()]);
  honest(); if (label === LOAD) continue;
  await press(E, "Try Again");
  t(`F5 ${id}: Try Again shows the file`, want, shows(E));
}

// Load Newer Settings in repair mode, with a file that is broken in another way: the new text can be typed in and stays.
await fresh(E, BROKEN); edit(area(E), JSON.stringify(EVENT)); setCfg(E, OTHER); await press(E, "Save"); await choose(LOAD);
t("F6 the newer text, not unsaved", [REPAIR(OTHER), []], [shows(E), unsavedTabs()]);
edit(area(E), TYPED); await away(E);
t("F6 typed in it, after another tab", [REPAIR(TYPED), [WEEKEND]], [shows(E), unsavedTabs()]);
await press(E, "Save");
t("F6 saved without a question", ["no dialog", ZOLDER], [title(), shows(E)]);
JS
```

### G. Valid JSON that is no object (§5.3, traps)

Such a file opens as a form with a warning, not for repair. It must not be read again on each visit, as a repair tab without typing is.

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/{stale_save,untrue_replies,tab_switch_typing}.js - <<'JS' | node docs/qa_page.js
for (const raw of ["null", "0", "false", '""', "[]", "{}"]) {
  await fresh(E, raw);
  t(`G1 ${raw}: a form with a warning, not unsaved`, [true, 1, []], [shows(E).startsWith("form"), above(E).length, unsavedTabs()]);
  const from = requests.length; await away(E);
  t(`G1 ${raw}: not read again`, 0, loads(E, from));
  type(E, "rain", "0.7"); await away(E);
  t(`G1 ${raw}: what is typed stays`, ["0.7", [WEEKEND], 0], [field(E, "rain")?.value, unsavedTabs(), loads(E, from)]);
  await askApply("source");
  t(`G1 ${raw}: and is named before an apply`, WEEKEND, named());
  await choose(CANCEL);
  if (!lists(E, "track").length) continue;
  pick(lists(E, "track")[0], "Zolder"); await press(E, "Save");
  t(`G1 ${raw}: saved, and the warning is gone`, ["no dialog", ZOLDER, []], [title(), shows(E), above(E)]);
  const later = requests.length; await away(E);
  t(`G1 ${raw}: a normal tab from then on`, [ZOLDER, 0], [shows(E), loads(E, later)]);
}

// The same values as text to save. The server takes only objects, so no save leaves one of them behind.
for (const [what, file] of [["a form", EVENT], ["repair", BROKEN]]) for (const text of ["null", "0", "false", '""', "[]"]) {
  await fresh(E, file); const before = fileText(E);
  if (file === EVENT) view(E, "Advanced JSON");
  edit(area(E), text); await press(E, "Save");
  t(`G2 ${text} saved from ${what}: refused`, ["⚠ The request was not valid", true], [beside(E), fileText(E) === before]);
  const from = requests.length; await away(E);
  t(`G2 ${text} saved from ${what}: the text stays`, [text, [WEEKEND], 0], [area(E)?.value, unsavedTabs(), loads(E, from)]);
}
JS
```

## 4. Browser tests

Only what the command line cannot show. A script does the steps, in [tab_switch_typing.py](qa_steps/tab_switch_typing.py); do not repeat them by hand. After a failure, run that step alone (`python3 docs/qa_browser.py tab_switch_typing W3`) and look at `.qa/shots/FAIL-W3.png`.

| Step | What | §6 |
| --- | --- | --- |
| W1 | A real click on a tab whose file loads slowly. The browser asks for the file twice, and the second answer comes after the typing | §B15 |
| W2 | The same with a broken file | §B11, §B15 |
| W3 | A broken file with the line ends of Windows, which a text field changes. Untouched, it is not unsaved and is read again; typed in, it stays | §B10 |
| W4 | Typing for repair with the keyboard, then the menu and the browser's Back and Forward buttons, an apply that is cancelled, and Save | §B1, §B5 |

### M. In a real browser

```sh
python3 docs/qa_server.py reset "" && python3 docs/qa_browser.py tab_switch_typing
```

No pictures to look at, and nothing by hand: the change adds nothing that can be seen. Then explore freely: that finds what no script looks for.

## 5. What this plan cannot cover

- Browsers other than Chrome. That a text field turns `\r\n` into `\n` is the same in all of them.
- A server that is really slow or a proxy that drops answers: the checks imitate both in the page.
- An answer that never comes. The tab says "loading…" until it is opened again, as before.
- Known, and not to be reported (§1, §7): a warning before the page itself is left, and typed text that is lost when a preset is applied during a save that then fails without an answer ([#124](https://github.com/Crooked-One/matts-acc-manager/issues/124)). The first click on a tab asks for its file twice.

## 6. Report

Report in your reply: the commit tested, PASS / FAIL / NOT RUN per ID, steps and evidence for each failure, and a verdict. Put longer notes in `.claude/run/qa.md`, because `clean` deletes `.qa/`. Do not record results in this plan. Blockers are any failure in A, D or E6 and E7, typed text that is gone without a question, a file fixed elsewhere that is overwritten without a question, and an error in the page.
