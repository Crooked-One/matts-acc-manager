# When the app does not know: QA test plan

For an AI agent checking an implementation of [untrue-replies-design.md](untrue-replies-design.md) (issues [#40](https://github.com/Crooked-One/matts-acc-manager/issues/40) and [#41](https://github.com/Crooked-One/matts-acc-manager/issues/41)). "§" refers to its sections, "UX" to [untrue-replies-ux.md](untrue-replies-ux.md), which has the texts, the requirements UX-1 to UX-13 and the list R1 to R17 of what must not change. B1 to B28 are the behaviours of §6.1.

## 1. Start and stop the test copy

```bash
python3 docs/qa_server.py start ""    # http://127.0.0.1:8390, sign in with admin / admin
python3 docs/qa_server.py stop
```

`restart` loads backend changes. `reset ""` restores the test data. `docker ok|fail|missing|slow|slow-ok|none` chooses how the fake Docker answers. `clean` stops it and deletes `.qa/`.

- If port 8390 is in use, leave that program alone and put `QA_PORT=8420`, or another free port, in front of every command.
- Use `127.0.0.1`, not `localhost`, which shares its login cookie with the dev server.
- Report problems; do not fix them. Do not edit app code or `./data`. Do not run `test_auth_flow.py`.
- One agent per checkout at a time, because `.qa/` is shared. Run `clean` when finished.
- All groups need Node 22 or newer and no packages. They run the real `app.js` and `presets.js` with [qa_page.js](qa_page.js). Without Node, mark them NOT RUN.

**Test data:** the base data. The checks write their own live files and presets. Passwords that the checks type start with `SECRET-` and must never be in a message.

**Two words.** "Written": the server carries the request out, and only its reply is replaced. "Not written": the server never sees the request. The page gets the same reply in both cases, so what is true is read from the files on disk.

## 2. Check first

- **Save again after an unconfirmed save (A).** It must settle the matter without a question, must not discard an edit, and must still ask if somebody else changed the file.
- **No restart after an apply that is not confirmed (B8 to B10, C1).** The server would start with settings that the user does not expect.
- **No reply that is not the app's own is taken for one (B).** Also readable JSON with the right name and the wrong kind of value.
- **"No presets yet" only for an empty list that the server sent (E1, E2).**

## 3. Command-line tests

```bash
python3 docs/qa_run.py checks docs/untrue-replies-test-plan.md
```

Then the tests of the other impacted areas:

| Plan | Groups |
| --- | --- |
| `failed-load`, `stale-save`, `safe-config-writes`, `apply-dialog`, `preset-import-export` | All |
| `preset-origin` | C D |
| `first-sign-in` | D E F |
| `config-validation` | C |
| `value-ranges` | G |
| `missing-settings` | A to H |
| `entry-list-settings` | B to I |
| `track-car-lists` | C E F H I |
| `connected-drivers` | D E |

No Python test file: the server does not change.

[untrue_replies.js](qa_fixtures/untrue_replies.js) holds the texts of UX 3 and 5.2 and the helpers. `spoil()` replaces the reply to one kind of request.

### A. Save again after an unconfirmed save (B9 to B15)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat > .qa/a.js <<'JS'
/* Press Save, and replace the answer. */
async function unconfirmed(tab, written, how) { toast(""); confirms.length = 0; spoil("PUT", `/api/config/${tab}/save`, written, how); await pressSave(tab); honest(); }
/* Close the message and press Save again, this time with an honest answer. */
async function saveAgain(tab) { await closeMessage(); toast(""); await pressSave(tab); }
/* What differs from `was` on disk, without settings that the form fills in. */
const onDisk = (was, tab) => diff(was, cfg(tab)).filter((d) => !d.includes(": undefined -> "));
JS
page() { cat docs/qa_fixtures/stale_save.js docs/qa_fixtures/untrue_replies.js .qa/a.js - | node docs/qa_page.js; }
page <<'JS'
// Every config tab, from both views. The change is a number: where it is, old, new.
const row = (tab, role) => () => body(tab).querySelector(`[data-role="${role}"]`);
for (const [tab, at, old, now, input, change] of [
  ["settings", "maxCarSlots", 17, 18, null, (v) => { v.maxCarSlots = 18; }],
  ["configuration", "maxConnections", 40, 41, null, (v) => { v.maxConnections = 41; }],
  ["event", "ambientTemp", 24, 30, null, (v) => { v.ambientTemp = 30; }],
  ["eventRules", "tyreSetCount", 4, 5, null, (v) => { v.tyreSetCount = 5; }],
  ["assistRules", "stabilityControlLevelMax", 0, 20, null, (v) => { v.stabilityControlLevelMax = 20; }],
  ["entrylist", "entries[0].raceNumber", 17, 18, row("entrylist", "raceNumber"), (v) => { v.entries[0].raceNumber = 18; }],
  ["bop", "entries[0].ballastKg", 10, 12, row("bop", "ballast"), (v) => { v.entries[0].ballastKg = 12; }],
]) {
  const was = cfg(tab), edited = [`${at}: ${old} -> ${now}`];
  for (const label of ["Form", "Advanced JSON"]) for (const [how, written] of HOW) {
    const id = `${tab}, ${label}, ${how}`, inText = label !== "Form";
    await fresh(tab, was);
    if (inText) { view(tab, label); rewrite(tab, change); } else edit((input ?? (() => field(tab, at)))(), String(now));
    await unconfirmed(tab, written);
    t(`A1 ${id}: not confirmed, and the file is as it says`, [MESSAGE.save(tab, inText), ["Close"], "⚠ Save Not Confirmed", "", 1, written ? edited : []],
      [message(), messageButtons(), beside(tab), toastText(), spoiled, onDisk(was, tab)]);
    await saveAgain(tab);
    t(`A2 ${id}: Save again settles it`, ["no dialog", 0, GOES_LIVE, `${tab} saved`, edited], [title(), confirms.length, beside(tab), toastText(), onDisk(was, tab)]);
  }
  await fresh(tab, was);
}
JS
page <<'JS'
// Repair mode: the text is not JSON when the tab opens.
const FIXED = { ...EVENT, ambientTemp: 31 }, text = JSON.stringify(FIXED);
for (const [how, written] of HOW) {
  await fresh("event", "{ broken"); edit(area("event"), text);
  await unconfirmed("event", written);
  t(`A3 repair, ${how}: not confirmed, the text stays`, [MESSAGE.save("event", true), "⚠ Save Not Confirmed", "", text, written ? 31 : undefined],
    [message(), beside("event"), toastText(), area("event").value, fileOf("event").ambientTemp]);
  await saveAgain("event");
  t(`A3 repair, ${how}: Save again settles it`, ["no dialog", 0, "event saved", []], [title(), confirms.length, toastText(), diff(FIXED, fileOf("event"))]);
}

// Nothing edited, a file that does not exist, and the old name of a setting, which the server drops.
const settings = cfg("settings"), OLD = { ...without(settings, "isPrepPhaseLocked"), isPrePhaseLocked: 1 };
for (const [how, written] of HOW) {
  await fresh("event", EVENT);
  await unconfirmed("event", written);
  const said = message()[0]; await saveAgain("event");
  t(`A4 nothing edited, ${how}`, ["Save not confirmed", "no dialog", 0, "event saved", []], [said, title(), confirms.length, toastText(), onDisk(EVENT, "event")]);

  removeCfg("event"); await fresh("event"); type("event", "ambientTemp", "30");
  await unconfirmed("event", written);
  const first = [message()[0], fileOf("event").ambientTemp ?? "no file"];
  await saveAgain("event");
  t(`A4 no file, ${how}`, ["Save not confirmed", written ? 30 : "no file", "no dialog", 0, "event saved", 30], [...first, title(), confirms.length, toastText(), fileOf("event").ambientTemp]);

  for (const label of ["Form", "Advanced JSON"]) {
    await fresh("settings", OLD);
    if (label === "Form") type("settings", "maxCarSlots", "18"); else { view("settings", label); rewrite("settings", (v) => { v.maxCarSlots = 18; v.isPrePhaseLocked = 1; }); }
    await unconfirmed("settings", written);
    const said = message()[0]; await saveAgain("settings");
    t(`A4 old name, ${label}, ${how}`, ["Save not confirmed", "no dialog", 0, "settings saved", 18, false], [said, title(), confirms.length, toastText(), cfg("settings").maxCarSlots, "isPrePhaseLocked" in cfg("settings")]);
  }
}

// It can happen several times in a row. Each time the message comes again.
await fresh("event", EVENT); type("event", "ambientTemp", "30");
for (const n of [1, 2, 3]) {
  await unconfirmed("event", n === 2);
  t(`A5 time ${n}: the message, once`, ["Save not confirmed", 1, "⚠ Save Not Confirmed"], [message()[0], dialogs().length, beside("event")]);
  await closeMessage();
}
await saveAgain("event");
t("A5 then it is saved", ["no dialog", 0, GOES_LIVE, 30], [title(), confirms.length, beside("event"), cfg("event").ambientTemp]);
JS
```

Somebody else changes the file after the unconfirmed save. The dialog about newer settings must come, and count as the user's only what is not in the file yet:

```sh
page <<'JS'
const CHANGED = "Not saved: Race Weekend changed elsewhere", TRACK = "Track: Monza → Spa", TEMP = "Ambient Temperature (°C): 24 → 30";
for (const label of ["Form", "Advanced JSON"]) for (const [how, written] of HOW) {
  const id = `${label}, ${how}`;
  const start = async () => {
    await fresh("event", EVENT);
    if (label === "Form") type("event", "ambientTemp", "30"); else { view("event", label); rewrite("event", (v) => { v.ambientTemp = 30; }); }
    await unconfirmed("event", written);
  };
  await start(); elsewhere("event", (v) => { v.track = "spa"; }); await saveAgain("event");
  t(`A6 ${id}: another setting changed elsewhere: asked, nothing saved`, [CHANGED, [THEIRS, TRACK, YOURS, written ? NONE : TEMP], "", ["track: \"monza\" -> \"spa\"", ...(written ? ["ambientTemp: 24 -> 30"] : [])]],
    [title(), compared(), toastText(), onDisk(EVENT, "event")]);
  await choose(written ? LOAD : UNCONFLICTED);
  holds(`A6 ${id}: afterwards both changes are in the file`, "event", { ...EVENT, track: "spa", ambientTemp: 30 });
  await start(); elsewhere("event", (v) => { v.ambientTemp = 18; }); await saveAgain("event");
  t(`A7 ${id}: the same setting changed elsewhere: a conflict, nothing saved`, [CHANGED, [CONFLICTS, "Ambient Temperature (°C): 24 → 18 elsewhere / 24 → 30 yours"], 18], [title(), compared(), cfg("event").ambientTemp]);
}
for (const [how, written] of HOW) {
  await fresh("event", "{ broken"); edit(area("event"), JSON.stringify({ ...EVENT, ambientTemp: 31 }));
  await unconfirmed("event", written); setCfg("event", NEWER); await saveAgain("event");
  t(`A8 repair, ${how}: changed elsewhere: asked, nothing saved`, [CHANGED, "event.json was changed somewhere else after this tab opened it for repair. Nothing has been saved yet.", []], [title(), says()[0], diff(NEWER, cfg("event"))]);
}

// Save Anyway is not confirmed. The example: 30 degrees and an empty Meta Data here, Spa, 18 degrees and Post-Race elsewhere.
const answered = async (label, written) => { toast(""); spoil("PUT", "/api/config/event/save", written); await choose(label); honest(); };
const edits = () => [field("event", "ambientTemp")?.value, field("event", "metaData")?.value];
const TAB = { ...EVENT, ambientTemp: 30, metaData: "" };
for (const [how, written] of HOW) {
  await example(); await answered(ANYWAY, written);
  t(`A9 Save Anyway, ${how}: that dialog has closed, the message is open, the edits are kept`, [MESSAGE.save("event"), 1, "⚠ Save Not Confirmed", "", ["30", ""], []],
    [message(), dialogs().length, beside("event"), toastText(), edits(), diff(written ? TAB : NEWER, cfg("event"))]);
  await saveAgain("event");
  if (written) t("A9 Save Anyway, written: Save again asks nothing", ["no dialog", GOES_LIVE], [title(), beside("event")]);
  else {
    t("A9 Save Anyway, not written: Save again asks again", [CHANGED, 7, []], [title(), compared()?.length, diff(NEWER, cfg("event"))]);
    await choose(ANYWAY);
  }
  holds(`A9 Save Anyway, ${how}: in the end the file holds the tab`, "event", TAB);
}

// Save Unconflicted Changes is not confirmed, with the conflict of the example and without one.
const CONFLICT = "Ambient Temperature (°C): 24 → 18 elsewhere / 24 → 30 yours", META = "Meta Data: League → — removed";
const alone = async () => { await fresh("event", EVENT); type("event", "ambientTemp", "30"); elsewhere("event", (v) => { v.track = "spa"; }); await pressSave("event"); };
for (const [what, act, typed, before, after, lines] of [
  ["a conflict", example, ["30", ""], NEWER, { ...NEWER, metaData: "" }, (written) => [CONFLICTS, CONFLICT, THEIRS, TRACK, "Post-Race (s): 60 new", ...(written ? [] : [YOURS, META])]],
  ["no conflict", alone, ["30", "League"], { ...EVENT, track: "spa" }, { ...EVENT, track: "spa", ambientTemp: 30 }, (written) => [THEIRS, TRACK, YOURS, written ? NONE : TEMP]],
]) for (const [how, written] of HOW) {
  const id = `Save Unconflicted Changes, ${what}, ${how}`;
  await act(); await answered(UNCONFLICTED, written);
  t(`A10 ${id}: the message, the edits are kept`, [MESSAGE.save("event"), 1, "⚠ Save Not Confirmed", "", typed, []],
    [message(), dialogs().length, beside("event"), toastText(), edits(), diff(written ? after : before, cfg("event"))]);
  await saveAgain("event");
  t(`A10 ${id}: Save again asks, without what is saved already`, [CHANGED, lines(written)], [title(), compared()]);
  await choose(written ? LOAD : UNCONFLICTED);
  t(`A10 ${id}: choosing again does no harm, and the tab shows the file`, [[], [String(after.ambientTemp), after.metaData]], [diff(after, cfg("event")), edits()]);
}
JS
```

What stays in the tab, and the question about removed settings:

```sh
page <<'JS'
const away = async (tab) => { showTab("bop"); await settle(); showTab(tab); await settle(); };
for (const [how, written] of HOW) for (const label of ["Form", "Advanced JSON"]) {
  await fresh("event", EVENT);
  if (label === "Form") type("event", "ambientTemp", "30"); else { view("event", label); rewrite("event", (v) => { v.ambientTemp = 30; }); }
  const inText = () => !area("event").parentNode.classList.contains("hidden");
  const temp = () => (inText() ? JSON.parse(area("event").value).ambientTemp : Number(field("event", "ambientTemp").value));
  const from = requests.length;
  await unconfirmed("event", written); await closeMessage();
  const state = () => [temp(), inText(), beside("event"), unsavedTabs()], want = [30, label !== "Form", "⚠ Save Not Confirmed", ["Race Weekend"]];
  t(`A11 ${label}, ${how}: edit, view, text beside Save and mark stay, and the file is not loaded again`, [want, ["PUT /api/config/event/save"]], [state(), requests.slice(from)]);
  await away("event");
  t(`A11 ${label}, ${how}: also after a visit to another tab`, want, state());
  if (label === "Form") type("event", "rain", "0.5"); else rewrite("event", (v) => { v.rain = 0.5; });
  t(`A11 ${label}, ${how}: typing more does not remove the text beside Save`, "⚠ Save Not Confirmed", beside("event"));
  view("event", label === "Form" ? "Advanced JSON" : "Form"); await saveAgain("event");
  t(`A11 ${label}, ${how}: saved from the other view, with both edits`, ["no dialog", 0, GOES_LIVE, 30, 0.5, []], [title(), confirms.length, beside("event"), cfg("event").ambientTemp, cfg("event").rain, unsavedTabs()]);
}

// The question about removed settings is asked once for the same content.
const removed = () => ["rain", "cloudLevel"].filter((k) => !(k in cfg("event")));
for (const [how, written] of HOW) {
  const start = async () => { await fresh("event", EVENT); view("event", "Advanced JSON"); rewrite("event", (v) => { delete v.rain; });
    await pressSave("event");
    t(`A12 a setting removed, ${how}: asked, nothing saved yet`, [["Save Race Weekend?", GOES, "1 setting: rain"], []], [dialogTexts(), removed()]);
    spoil("PUT", "/api/config/event/save", written); await choose("Save"); honest();
    t(`A12 ${how}: then not confirmed`, ["Save not confirmed", 1, 1, written ? ["rain"] : []], [message()[0], dialogs().length, spoiled, removed()]);
  };
  await start();
  await saveAgain("event");
  t(`A12 ${how}: Save again does not repeat the question`, ["no dialog", GOES_LIVE, ["rain"]], [title(), beside("event"), removed()]);
  await start(); await closeMessage(); rewrite("event", (v) => { delete v.cloudLevel; });
  await pressSave("event");
  t(`A12 ${how}: another setting removed as well: asked again`, ["Save Race Weekend?", GOES, "2 settings: cloudLevel, rain"], dialogTexts());
  await choose(CANCEL);
  t(`A12 ${how}: Cancel saves nothing`, ["no dialog", written ? ["rain"] : []], [title(), removed()]);
  await agree("event");
  t(`A12 ${how}: Save saves both`, ["no dialog", ["rain", "cloudLevel"]], [title(), removed()]);
}

// A preset is applied in this page while the save is under way.
for (const [how, written] of HOW) {
  await fresh("event", EVENT); type("event", "ambientTemp", "30");
  const { until, open: release } = gate();
  await unconfirmed("event", written, { until });
  showTab("presets"); await settle();
  setCfg("event", { ...EVENT, track: "spa" }); reloadConfigTabs(); await settle(); // what an apply does
  release(); await settle();
  t(`A13 preset applied meanwhile, ${how}: the message`, "Save not confirmed", message()[0]);
  await closeMessage(); showTab("event"); await settle();
  t(`A13 preset applied meanwhile, ${how}: the edit is there when the tab is opened`, ["30", "⚠ Save Not Confirmed", ["Race Weekend"]], [field("event", "ambientTemp")?.value, beside("event"), unsavedTabs()]);
  await saveAgain("event");
  t(`A13 preset applied meanwhile, ${how}: Save asks and keeps the preset until then`, ["Not saved: Race Weekend changed elsewhere", "spa"], [title(), cfg("event").track]);
}
JS
```

### B. Every change with every reply that is not the app's own (B8, UX-4, UX-5)

Each line is one kind of change, written or not, with eight replies that fit no request and some that almost fit this one. A failed line names the replies that went wrong.

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
page() { cat docs/qa_fixtures/apply_dialog.js docs/qa_fixtures/untrue_replies.js - | node docs/qa_page.js; }
page <<'JS'
let n = 0;
await everyReply("B1 save a config tab", { method: "PUT", path: "/api/config/event/save", want: MESSAGE.save("event"), beside: () => note("event"), besideWant: "⚠ Save Not Confirmed",
  almost: [{ version: 5 }, { version: null }, { written: "event.json", bytes: 12 }],
  prepare: async () => { await type33(); return { act: async () => button(body("event"), "Save").click(), done: () => cfg("event").ambientTemp === 33 }; } });
await everyReply("B2 save a preset", { path: "/api/presets", almost: [{ saved: true }, { saved: null }, { replaced: false }],
  prepare: async () => { const name = "new-" + ++n; await open("presets"); typeName(name);
    return { act: async () => button(body("presets"), SAVE_PRESET).click(), done: async () => Boolean(await stored(name)), want: MESSAGE.preset(name) }; } });
await everyReply("B3 delete a preset", { method: "DELETE", almost: [{ deleted: true }, { deleted: null }],
  prepare: async () => { const name = "gone-" + ++n; await store(name, { event: { track: "spa", sessions: LIVE.sessions } }); await open("presets"); confirmAnswer = true;
    return { path: "/api/presets/" + name, act: async () => button(card("Gone-" + n), "Delete").click(), done: async () => !(await stored(name)), want: MESSAGE.remove("Gone-" + n) }; } });
let password = "admin";
await everyReply("B4 change the password", { path: "/api/auth/password", want: MESSAGE.password, beside: () => note("account"), besideWant: "⚠ Change Not Confirmed",
  almost: [{ ok: true, user: 5 }, { ok: "yes", user: "admin" }, { user: "admin" }],
  prepare: async () => { const next = "SECRET-" + ++n; await open("account"); typePasswords(password, next);
    return { act: async () => button(body("account"), "Change Password").click(), done: async () => { const is = await passwordIs(next); if (is) password = next; return is; } }; } });
for (const [i, action, other] of [[5, "start", "stop"], [6, "stop", "restart"], [7, "restart", "start"]]) {
  await everyReply(`B${i} ${action}`, { path: "/api/docker", want: MESSAGE[action], restarts: 1, almost: [{ ok: true, action: other }, { ok: false }, { ok: false, error: 5 }, { ok: "yes", action }, { action }],
    prepare: async () => { await go("dashboard"); const before = dockerDid(action);
      return { act: async () => document.querySelector(`#main [data-docker="${action}"]`).click(), done: () => dockerDid(action) - before === 1 }; } });
}
await server("start");
JS
page <<'JS'
let n = 0;
const ONE = { event: { track: "spa", sessions: LIVE.sessions } };
await store("one", ONE);
const toApply = (answer) => async () => { await tidy(); setCfg("event", LIVE); await open("presets"); await apply("One"); return { act: () => choose(answer), done: () => cfg("event").track === "spa" }; };
const APPLIED = [{ applied: true }, { applied: "event" }, { preset: "one" }];
await everyReply("B8 apply, No", { path: "/api/presets/one/apply", want: MESSAGE.apply("One"), almost: APPLIED, prepare: toApply(NO) });
await everyReply("B9 apply, Yes: no restart", { path: "/api/presets/one/apply", want: MESSAGE.apply("One"), almost: APPLIED, prepare: toApply(YES) });
await everyReply("B10 apply after an import, Yes: no restart", { almost: APPLIED,
  prepare: async () => { const name = "imp-" + ++n; setCfg("event", LIVE); await open("presets"); await importFile(name, portable(ONE));
    return { path: `/api/presets/${name}/apply`, act: () => choose(YES), done: () => cfg("event").track === "spa", want: MESSAGE.apply("Imp-" + n, true) }; } });
await everyReply("B11 the restart after an apply", { path: "/api/docker", want: MESSAGE.restartAfter(), restarts: 1, almost: [{ ok: true, action: "stop" }, { ok: false }, { ok: false, error: 5 }],
  prepare: async () => { const before = restarts(), job = await toApply(YES)(); return { ...job, done: () => restarts() - before === 1 }; } });

// The import form: its message is a line in the form, not a dialog of its own.
const line = () => box()?.querySelector(".dialog-error")?.textContent ?? "no message";
const SLUGS = [{ slug: 5, label: "x" }, { slug: "x", label: 5 }, { slug: "", label: "" }, { slug: "x" }, { label: "x" }];
for (const [id, path, answer, want] of [["B12 saving an import, Yes", "/api/presets/import", YES, IMPORT_UNKNOWN],
  ["B13 the check of an import, which saves nothing", "/api/presets/import/check", null, `Import failed: ${REASON}`]]) {
  for (const [how, written] of HOW) {
    const wrong = [];
    for (const [reply, text] of [...UNUSABLE, ...SLUGS.map((v) => [JSON.stringify(v), JSON.stringify(v)])]) {
      const name = "file-" + ++n;
      await tidy(); setCfg("event", LIVE); await open("presets"); await fillImport(name); toast("");
      if (answer) await choose("Import");
      const from = requests.length;
      spoil("POST", path, written, { text }); await choose(answer ?? "Import"); honest();
      const later = requests.slice(from).filter((r) => r === "POST /api/docker" || r.endsWith("/apply"));
      const got = [title(), line(), toastText(), strays(), spoiled, later, cfg("event").track, Boolean(await stored(name))];
      if (JSON.stringify(got) !== JSON.stringify(["Import preset", want, "", false, 1, [], "monza", Boolean(answer) && written])) wrong.push(`${reply}: ${JSON.stringify(got)}`);
    }
    t(`${id}, ${how}: back in the form, nothing applied, no restart`, [], wrong);
  }
}
JS
```

### C. After an apply or an import that is not confirmed (B18 to B21, B26, UX-9)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/apply_dialog.js docs/qa_fixtures/untrue_replies.js - <<'JS' | node docs/qa_page.js
let n = 0;
const ONE = { event: { track: "spa", sessions: LIVE.sessions } };
await store("one", ONE);
const preview = async (label) => { await go("presets"); if (!card(label)) return "no card"; button(card(label), "Preview").click(); await done(); return card(label).querySelector(".preview").textContent; };
for (const flow of ["Apply", "Import"]) for (const answer of [NO, YES]) for (const [how, written] of HOW) {
  const id = `${flow}, ${answer.split(",")[0]}, ${how}`, name = flow === "Apply" ? "one" : "imp" + ++n, label = name[0].toUpperCase() + name.slice(1);
  await type33(); toast("");
  if (flow === "Apply") await apply("One"); else await importFile(name, portable(ONE));
  const before = restarts();
  spoil("POST", `/api/presets/${name}/apply`, written);
  let from = requests.length;
  await choose(answer); honest();
  t(`C1 ${id}: the message, and no restart`, [MESSAGE.apply(label, flow === "Import"), ["Close"], "", 0, []],
    [message(), choices(), toastText(), restarts() - before, requests.slice(from).filter((r) => r === "POST /api/docker")]);
  t(`C1 ${id}: the message is a red box that is read out`, ["alert", true], [box()?.querySelector(".dialog-error")?.getAttribute("role"), Boolean(box()?.querySelector(".dialog-error")?.textContent.includes(REASON))]);
  await choose("Close");
  from = requests.length;
  await go("event");
  const track = written ? "spa" : "monza";
  t(`C2 ${id}: the open tab has loaded the file, and nothing counts as unsaved`, [track, track, "24", 1, []],
    [cfg("event").track, field("track")?.value ?? body("event").querySelector('[data-key="track"]')?.value, String(temp()?.value), requests.slice(from).filter((r) => r === "GET /api/config/event").length, unsavedTabs()]);
  t(`C2 ${id}: Save in that tab brings nothing old back`, [GOES_LIVE, track, 24], [await save("event"), cfg("event").track, cfg("event").ambientTemp]);
  const said = await preview(label);
  t(`C3 ${id}: Preview tells which it is, as the message says`, [written, !written], [said.startsWith("No changes"), / changes? — everything else stays as it is\.$/.test(said)]);
}

// Saving an import, with each of the three buttons.
const line = () => box()?.querySelector(".dialog-error")?.textContent ?? "no message";
for (const answer of [YES, NO, ONLY]) for (const [how, written] of HOW) {
  const id = `${answer}, ${how}`, name = "save" + ++n, label = "Save" + n;
  await tidy(); await open("presets"); await type33(); await fillImport(name); await choose("Import");
  const was = await state(), from = requests.length; toast("");
  spoil("POST", "/api/presets/import", written); await choose(answer); honest();
  const sent = requests.slice(from);
  t(`C4 ${id}: the form with its message`, ["Import preset", IMPORT_UNKNOWN, ["Cancel", "Import"], ""], [title(), line(), choices().slice(-2), toastText()]);
  t(`C4 ${id}: the file and what was typed are still there`, ["x.accpreset.json", name, label, false], [box()?.querySelector(".import-file")?.textContent, box()?.querySelector("#import-name")?.value, box()?.querySelector("#import-label")?.value, off("Import")]);
  t(`C4 ${id}: not applied, no restart, and the list is loaded again`, [written ? ["presets", "log"] : [], [], 1], [await changed(was), sent.filter((r) => r.endsWith("/apply") || r === "POST /api/docker"), sent.filter((r) => r === "GET /api/presets").length]);
  if (answer === ONLY) { // the same file once more, without looking first
    await choose("Import");
    if (written) t("C5 written, Import again: refused, and Replace is offered", ["Import preset", true, false, true],
      [title(), line().startsWith(`Import failed: A preset named “${name}” already exists`), Boolean(box()?.querySelector(".replace-warning")?.classList.contains("hidden")), off("Import")]);
    else t("C5 not written, Import again: the question comes", `Import “${label}”?`, title());
  }
  await choose("Cancel");
  t(`C6 ${id}: the list shows whether it was saved, and the edit in the tab is kept`, [written, "33"], [Boolean(card(label)), await typed()]);
}

// The restart after an apply.
for (const [flow, start] of [["Apply", () => apply("One")], ["Import", () => importFile("last" + ++n, portable(ONE))]]) {
  await tidy(); setCfg("event", LIVE); await open("presets"); await start();
  spoil("POST", "/api/docker", true); const from = requests.length; await choose(YES); honest();
  t(`C7 ${flow}: applied, and the restart is not known`, [MESSAGE.restartAfter(flow === "Import"), ["Close"], "spa"], [message(), choices(), cfg("event").track]);
  await pause(1700);
  t(`C7 ${flow}: the status is asked for again`, true, askedAfterwards(from));
}

// Previews that were open before the apply: on its card and on another one, compared or still loading.
await store("two", { event: { track: "zolder", sessions: LIVE.sessions } });
const previews = () => body("presets").querySelectorAll(".preview").length;
const previewButton = (label) => card(label).querySelector(".preset-actions button"); // "Preview" or "Hide"
for (const loading of [false, true]) for (const [how, written] of HOW) {
  const id = `previews ${loading ? "still loading" : "open"}, ${how}`, compared = gate();
  await tidy(); setCfg("event", LIVE); await open("presets");
  // While `loading`, the answer with the settings from before the apply arrives after the message.
  if (loading) fetch = async (to, opts = {}) => { const r = await realFetch(to, opts); if (to === "/api/config") await compared.until; return r; };
  for (const label of ["One", "Two"]) previewButton(label).click();
  await done();
  t(`C8 ${id}: both are there before`, 2, previews());
  button(card("One"), "Apply").click(); await done(); spoil("POST", "/api/presets/one/apply", written); await choose(NO); honest();
  compared.open(); await done();
  t(`C8 ${id}: the message, and no old comparison behind it`, [MESSAGE.apply("One"), 0, "Preview", "Preview"], [message(), previews(), previewButton("One").textContent, previewButton("Two").textContent]);
  await choose("Close"); previewButton("One").click(); await done();
  const now = card("One").querySelector(".preview")?.textContent ?? "no preview";
  t(`C8 ${id}: one click on Preview tells which it is`, [written, "Hide"], [now.startsWith("No changes"), previewButton("One").textContent]);
}
await tidy();
JS
```

### D. Presets, the server buttons and the password (B16, B17, B22, B23, B27)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
page() { cat docs/qa_fixtures/apply_dialog.js docs/qa_fixtures/untrue_replies.js - | node docs/qa_page.js; }
page <<'JS'
const ONE = { event: { track: "spa", sessions: LIVE.sessions } };
const press = async () => { toast(""); button(body("presets"), SAVE_PRESET).click(); await done(); };
const pressable = () => !button(body("presets"), SAVE_PRESET).disabled;
for (const [how, written] of HOW) {
  // A new name.
  const name = written ? "fresh-one" : "fresh-two", label = written ? "Label One" : "Label Two";
  await tidy(); await open("presets"); typeName(name, label); confirms.length = 0; confirmAnswer = false;
  let from = requests.length;
  spoil("POST", "/api/presets", written); await press(); honest();
  t(`D1 a new preset, ${how}: the message, no question`, [MESSAGE.preset(name), ["Close"], "", 0], [message(), messageButtons(), toastText(), confirms.length]);
  t(`D1 a new preset, ${how}: name and label stay, the button works, the list is loaded again`, [[name, label], true, 1, written],
    [fieldTexts(), pressable(), listLoads(from), cards().includes(label)]);
  t(`D1 a new preset, ${how}: the hints follow the new list`, [`Saved as presets/${name}.json`, ...(written ? [`⚠ Preset “${name}” exists — saving asks first`] : [])], hints());
  await closeMessage(); await press();
  if (written) {
    t("D2 written, save again: asks before replacing, and no changes nothing", [[`Saving “${name}” will replace the preset “${label}” (presets/${name}.json). This cannot be undone.`], "", [name, label]], [[...confirms], toastText(), fieldTexts()]);
    confirmAnswer = true; await press();
  }
  t(`D2 ${how}, save again: saved, and the fields are emptied`, [`Preset “${name}” ${written ? "replaced" : "saved"}`, ["", ""], true], [toastText(), fieldTexts(), cards().includes(label)]);

  // A name that exists: the user has agreed to replace it, and the second request is not confirmed.
  await store("old", ONE); await open("presets"); typeName("old", "New Label"); confirms.length = 0; confirmAnswer = true;
  from = requests.length;
  spoil("POST", "/api/presets", written, { when: (sent) => JSON.parse(sent).overwrite === true }); await press(); honest();
  t(`D3 replacing, ${how}: asked once, then the message`, [1, MESSAGE.preset("old"), "", 1], [confirms.length, message(), toastText(), spoiled]);
  t(`D3 replacing, ${how}: the fields stay, and the list shows which it is`, [["old", "New Label"], written, !written], [fieldTexts(), cards().includes("New Label"), cards().includes("Old")]);
  await closeMessage(); confirmAnswer = false; await press();
  t(`D3 replacing, ${how}: save again asks again, and no changes nothing`, [2, written ? "New Label" : "Old"], [confirms.length, (await stored("old")).label]);

  // Delete, with a name typed above.
  await store("goner", ONE); await open("presets"); typeName("typed-above", "And a label"); confirmAnswer = true; confirms.length = 0; toast("");
  from = requests.length;
  spoil("DELETE", "/api/presets/goner", written); button(card("Goner"), "Delete").click(); await done(); honest();
  t(`D4 delete, ${how}: asked once, the message, no toast`, [1, MESSAGE.remove("Goner"), ["Close"], ""], [confirms.length, message(), messageButtons(), toastText()]);
  t(`D4 delete, ${how}: what was typed stays, and the list is loaded again`, [["typed-above", "And a label"], 1, !written], [fieldTexts(), listLoads(from), Boolean(card("Goner"))]);
  await closeMessage();
  if (card("Goner")) { button(card("Goner"), "Delete").click(); await done(); }
  t(`D4 delete, ${how}: in the end it is gone`, [undefined, false], [await stored("goner"), Boolean(card("Goner"))]);
}
JS
page <<'JS'
// The three buttons of the Dashboard, and Restart Server in the sidebar, pressed from another tab.
const all = document.querySelectorAll("[data-docker]");
t("D5 the buttons", ["Restart Server", "Start", "Restart", "Stop"], all.map((b) => b.textContent));
for (const b of all) for (const [how, written] of HOW) {
  const action = b.dataset.docker, id = `${b.textContent}, ${how}`;
  await tidy(); setCfg("event", LIVE); await open(b.textContent === "Restart Server" ? "event" : "dashboard"); await done(); toast("");
  const before = dockerDid(action);
  spoil("POST", "/api/docker", written); const from = requests.length; b.click(); await done(); honest();
  t(`D5 ${id}: the message, no toast`, [MESSAGE[action], ["Close"], "", written ? 1 : 0], [message(), messageButtons(), toastText(), dockerDid(action) - before]);
  await pause(1700);
  t(`D5 ${id}: the status is asked for again`, true, askedAfterwards(from));
  await closeMessage();
}
// The app's own answers are shown as before (R1, R6).
for (const b of all) {
  const action = b.dataset.docker;
  toast(""); b.click(); await done();
  t(`D6 ${b.textContent}, confirmed`, [`${action} sent to game container`, "no dialog"], [toastText(), title()]);
  toast(""); spoil("POST", "/api/docker", false, { text: '{"ok":false,"error":"QA: Docker said no"}' }); b.click(); await done(); honest();
  t(`D6 ${b.textContent}, refused by Docker: its reason, not "not confirmed"`, ["⚠ QA: Docker said no", "no dialog"], [toastText(), title()]);
}
JS
page <<'JS'
// The password: first not written, then written.
const press = async () => { toast(""); button(body("account"), "Change Password").click(); await done(); };
const texts = () => passwordFields().map((f) => f.value);
await open("account"); typePasswords("admin", "SECRET-one");
spoil("POST", "/api/auth/password", false); await press(); honest();
t("D7 not written: the message, beside the button, no toast, all three fields stay", [MESSAGE.password, "⚠ Change Not Confirmed", "", ["admin", "SECRET-one", "SECRET-one"]], [message(), note("account"), toastText(), texts()]);
await closeMessage();
t("D7 the text beside the button stays after closing", "⚠ Change Not Confirmed", note("account"));
await press();
t("D7 not written, the button again: changed", ["no dialog", "Password Updated ✓", "Password changed", ["", "", ""], true], [title(), note("account"), toastText(), texts(), await passwordIs("SECRET-one")]);
typePasswords("SECRET-one", "SECRET-two");
spoil("POST", "/api/auth/password", true); await press(); honest();
t("D8 written: the same message", [MESSAGE.password, "⚠ Change Not Confirmed", "", ["SECRET-one", "SECRET-two", "SECRET-two"], true], [message(), note("account"), toastText(), texts(), await passwordIs("SECRET-two")]);
await closeMessage(); await press();
t("D8 written, the button again: as the message said", ["no dialog", "⚠ Current password is incorrect"], [title(), note("account")]);
t("D8 the session goes on", [200, false], [(await realFetch("/api/auth/me")).status, location.href.includes("/login")]);
JS
page <<'JS'
// The message says that the typed text is still there only if it is. Opening the tab again empties the fields (UX 11).
for (const [when, meanwhile] of [
  ["after the tab was opened again", async () => { await go("event"); await go("presets"); }],
  ["while the tab is loading again", async (list) => { const now = fetch; fetch = async (to, opts = {}) => { if (to === "/api/presets" && !opts.method) await list.until; return now(to, opts); }; await go("event"); await go("presets"); }],
  ["while another tab is open", () => go("event")],
]) for (const [how, written] of HOW) {
  const id = `the reply comes ${when}, ${how}`, name = `d9-${requests.length}`, answer = gate(), list = gate();
  await tidy(); await open("presets"); typeName(name, "A label"); toast("");
  spoil("POST", "/api/presets", written, { until: answer.until }); button(body("presets"), SAVE_PRESET).click(); await done();
  await meanwhile(list); answer.open(); await done();
  t(`D9 ${id}: the message does not promise the text`, [MESSAGE.preset(name, false), ""], [message(), toastText()]);
  list.open(); await done(); honest();
  document.activeElement = document.body; await closeMessage();
  const there = document.querySelector("#tab-presets").classList.contains("active");
  if (there) t(`D9 ${id}: closed, and the focus is on the heading`, "Saved presets", focusOn());
  await go("presets");
  t(`D9 ${id}: the fields are empty, and the list shows whether it was saved`, [["", ""], written], [fieldTexts(), cards().includes("A label")]);
  if (written) await realFetch(`/api/presets/${name}`, { method: "DELETE" });
}
JS
```

### E. The preset list (B1 to B7, UX-1 to UX-3)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
page() { cat docs/qa_fixtures/apply_dialog.js docs/qa_fixtures/untrue_replies.js - | node docs/qa_page.js; }
page <<'JS'
const bad = (status, text) => () => answerOf(status, text);
for (const [what, how, reason] of [
  ["no network", lost, "Failed to fetch"], ["502 with a web page", bad(502, WEB_PAGE), "HTTP 502"], ["500 with a reason", bad(500, '{"detail":"Disk error"}'), "Disk error"],
  ...[["a web page", WEB_PAGE], ["a cut-off reply", '{"presets": [{"file": "sou'], ["an empty reply", ""], ["{}", "{}"], ["null", "null"], ["[]", "[]"], ["a text", '"none"'],
    ["presets: null", '{"presets":null}'], ["presets: an object", '{"presets":{}}'], ["presets: a text", '{"presets":"none"}'],
    ["a list with null in it", '{"presets":[null]}'], ["a list with a number in it", '{"presets":[{"file":"a","name":"a","configs":{}},5]}']].map(([what, text]) => [what, bad(200, text), REASON])]) {
  listIs(how); toast(""); await open("presets"); await done(); honest();
  const warning = body("presets").querySelector(".repair-warning"), again = body("presets").querySelectorAll("button").at(-1);
  t(`E1 ${what}: could not load, the reason and Try Again`, [FAILED(reason), "alert", ["Could not load the presets", reason], true, []],
    [listText(), warning?.getAttribute("role"), (warning?.querySelectorAll("p") ?? []).map((p) => p.textContent), again?.textContent === "Try Again" && again.classList.contains("primary"), cards()]);
  t(`E1 ${what}: saving stays possible, no hint without a name, no toast`, [2, true, [], ""], [inputs().length, body("presets").textContent.includes(SAVE_PRESET), hints(), toastText()]);
}
// An empty list that the server sent: imitated, and a real one.
listIs(bad(200, '{"presets":[]}')); await open("presets"); honest();
t("E2 an empty list", [EMPTY, null], [listText(), body("presets").querySelector(".repair-warning")]);
await realFetch("/api/presets/source", { method: "DELETE" }); await open("presets");
t("E2 no preset on the server", [EMPTY, null], [listText(), body("presets").querySelector(".repair-warning")]);
JS
python3 docs/qa_server.py reset ""
page <<'JS'
// Saving and importing while the list is not known. The list fails throughout, also when the question is prepared.
const broken = () => listIs(() => answerOf(502, WEB_PAGE)), UNKNOWN_HINT = "⚠ List not loaded — saving asks if it exists";
const press = async () => { toast(""); confirms.length = 0; button(body("presets"), SAVE_PRESET).click(); await done(); };
const label = async () => (await stored("source"))?.label;
broken(); await open("presets"); typeName("Source", "Mine");
t("E3 both hints", ["Saved as presets/source.json", UNKNOWN_HINT], hints());
typeName("", ""); t("E3 no name, no hint", [], hints());
typeName("source", "Mine"); confirmAnswer = false; await press();
t("E4 a name that exists: asked, and no writes nothing", [["Saving “source” will replace the preset “source” (presets/source.json). This cannot be undone."], "", "Source Preset", ["source", "Mine"]], [[...confirms], toastText(), await label(), fieldTexts()]);
confirmAnswer = true; await press();
t("E4 yes replaces it, and the panel still says that the list is not loaded", ["Preset “source” replaced", "Mine", ["", ""], FAILED("HTTP 502")], [toastText(), await label(), fieldTexts(), listText()]);
typeName("quite-new", "Quite New"); await press();
t("E4 a new name: saved without a question", [0, "Preset “quite-new” saved", "Quite New"], [confirms.length, toastText(), (await stored("quite-new"))?.label]);

const line = () => box()?.querySelector(".dialog-error")?.textContent ?? "no message";
await importFile("source");
t("E5 importing under a name that exists: refused, and Replace is offered", ["Import preset", true, false, true, "Mine"],
  [title(), line().startsWith("Import failed: A preset named “source” already exists"), Boolean(box()?.querySelector(".replace-warning")?.classList.contains("hidden")), off("Import"), await label()]);
const tick = box()?.querySelector("#import-replace");
if (tick) { tick.checked = true; tick.dispatchEvent({ type: "change", bubbles: true }); }
await choose("Import"); await choose(ONLY);
t("E5 agreed: replaced, and the panel still says that the list is not loaded", ["Preset “Source” imported", "Source", FAILED("HTTP 502")], [toastText(), await label(), listText()]);
await tidy();
JS
python3 docs/qa_server.py reset ""
page <<'JS'
// Try Again: what is typed, what is shown meanwhile, and where the focus goes.
const UNKNOWN_HINT = "⚠ List not loaded — saving asks if it exists", bad = answerOf(502, WEB_PAGE);
const broken = () => listIs(() => bad);
const TYPED = ["source", "My text"], HINTS = ["Saved as presets/source.json", UNKNOWN_HINT];
/* Press Try Again. The answer waits until the returned function is called; `works` says what it will be. */
function pressed(id, works) {
  const { until, open: release } = gate();
  listIs(async () => { const r = works ? await realFetch("/api/presets") : bad; await until; return r; });
  tryAgain(id);
  return async () => { release(); await done(); };
}
broken(); await open("presets"); typeName(...TYPED);
let release = pressed("E6", false); await settle();
t("E6 while it loads: loading in place of box and button, the rest as before", [WAITING, TYPED, HINTS, true], [listText(), fieldTexts(), hints(), edit(inputs()[0], "source")]);
await release();
t("E6 it fails again: the box again, the text stays, the focus is on Try Again", [FAILED("HTTP 502"), TYPED, HINTS, "Try Again"], [listText(), fieldTexts(), hints(), focusOn()]);
release = pressed("E7", true); await release();
t("E7 it works: the list, the text stays, the hint follows", [["Source Preset"], TYPED, ["Saved as presets/source.json", "⚠ Preset “source” exists — saving asks first"]], [cards(), fieldTexts(), hints()]);
t("E7 the focus is on the heading, which can take it", ["H2", "Saved presets", "-1"], [document.activeElement?.tagName, focusOn(), document.activeElement?.getAttribute?.("tabindex")]);
for (const works of [false, true]) {
  broken(); await open("presets"); typeName(...TYPED);
  release = pressed("E8", works); await settle(); inputs()[0].focus(); edit(inputs()[0], "typed-meanwhile"); await release();
  t(`E8 the user has moved to Preset Name, it ${works ? "works" : "fails"}: focus and text stay there`, [true, ["typed-meanwhile", "My text"], works ? "Source Preset" : "none"], [document.activeElement === inputs()[0], fieldTexts(), cards()[0] ?? "none"]);
}
honest();

// Loads that overlap. Each asks the server at once, and its answer waits in `queue`.
const queue = [];
const queued = (also) => { queue.length = 0; fetch = async (to, opts = {}) => {
  if (also && to === "/api/presets" && opts.method === "POST") { await also; return answerOf(200, WEB_PAGE); }
  const r = await realFetch(to, opts);
  if (to === "/api/presets" && !opts.method) await new Promise((next) => queue.push(next));
  return r;
}; };
const answered = async (i) => { queue[i]?.(); await done(); };
const store2 = (name) => store(name, { event: { track: "spa", sessions: LIVE.sessions } });
await open("presets"); queued(); showTab("presets"); await done(); await store2("later"); showTab("presets"); await done();
await answered(1); await answered(0);
t("E9 the tab opened twice, the older answer comes last: the newer list stays", [2, true, 2], [queue.length, cards().includes("Later"), body("presets").querySelectorAll(".panel").length]);
for (const order of [[0, 1], [1, 0]]) {
  honest(); await tidy(); await open("presets"); broken(); await open("presets"); queued();
  tryAgain("E10"); await done(); const name = "later" + order[0]; await store2(name); showTab("presets"); await done();
  for (const i of order) await answered(i);
  t(`E10 Try Again, then the tab opened again, answers ${order}: the newer list`, [2, true, false, 2], [queue.length, cards().includes("Later" + order[0]), body("presets").textContent.includes("loading…"), body("presets").querySelectorAll(".panel").length]);
  // A save that is not confirmed asks for the list while the tab is being drawn.
  honest(); await open("presets"); typeName("overlap"); const save = gate(); queued(save.until);
  button(body("presets"), SAVE_PRESET).click(); await done(); showTab("presets"); await done(); save.open(); await done();
  for (const i of order) await answered(i);
  t(`E11 an unconfirmed save while the tab loads, answers ${order}: the message, and the tab is drawn`, ["Preset save not confirmed", true, false, 2],
    [message()[0], cards().includes("Source Preset"), body("presets").textContent.includes("loading…"), body("presets").querySelectorAll(".panel").length]);
}
honest(); await tidy();
JS
python3 docs/qa_server.py reset ""
page <<'JS'
// The change is confirmed, or not, and the list cannot be loaded afterwards.
const SPA = { event: { track: "spa", sessions: LIVE.sessions } };
const noList = (method, path, spoilIt) => { fetch = async (to, opts = {}) => {
  if (to === "/api/presets" && !opts.method) return answerOf(502, WEB_PAGE);
  const r = await realFetch(to, opts);
  return spoilIt && to === path && opts.method === method ? answerOf(200, WEB_PAGE) : r;
}; };
confirmAnswer = true;
for (const [what, method, path, start, said, unconfirmed] of [
  ["save", "POST", "/api/presets", async () => { typeName("kept", "Kept"); return async () => { button(body("presets"), SAVE_PRESET).click(); await done(); }; }, "Preset “kept” saved", MESSAGE.preset("kept")],
  ["delete", "DELETE", "/api/presets/goner", async () => async () => { button(card("Goner"), "Delete").click(); await done(); }, "Preset deleted", MESSAGE.remove("Goner")],
  ["import", "POST", "/api/presets/import", async () => { await importFile("brought"); return () => choose(ONLY); }, "Preset “Brought” imported", null],
]) {
  for (const spoilIt of [false, true]) {
    await tidy(); for (const name of ["kept", "brought"]) await realFetch("/api/presets/" + name, { method: "DELETE" });
    await store("goner", SPA); await open("presets");
    const act = await start(); toast(""); noList(method, path, spoilIt); await act();
    if (spoilIt) t(`E12 ${what} not confirmed, and no list: the message stays as it is, and the panel says it`, [unconfirmed ?? ["Import preset", IMPORT_UNKNOWN], "", FAILED("HTTP 502")],
      [unconfirmed ? message() : [title(), box()?.querySelector(".dialog-error")?.textContent], toastText(), listText()]);
    else t(`E12 ${what} confirmed, and no list: the usual toast, and the panel says it`, [said, "no dialog", FAILED("HTTP 502"), ["", ""]], [toastText(), title(), listText(), fieldTexts()]);
  }
}
await tidy();
JS
```

### F. Focus, names, double clicks and text from outside (B24, B25, B28, UX 5.3)

Here only where `focus()` puts the focus is seen. The keyboard and what the browser does by itself are W1 to W4.

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/apply_dialog.js docs/qa_fixtures/untrue_replies.js - <<'JS' | node docs/qa_page.js
const SPA = { event: { track: "spa", sessions: LIVE.sessions } }, NOTED = "Password change not confirmed";
await store("one", SPA); await store("goner", SPA); confirmAnswer = true;
const passwords = () => body("account").querySelectorAll('input[type="password"]').forEach((f, i) => edit(f, i ? "SECRET-x" : "SECRET-wrong"));
const inTab = (tab, label) => () => button(body(tab), label).click();
for (const [what, titled, prepare, act, method, path, back] of [
  ["Save", "Save not confirmed", type33, inTab("event", "Save"), "PUT", "/api/config/event/save", "Save"],
  ["save a preset", "Preset save not confirmed", async () => { await open("presets"); typeName("x"); }, inTab("presets", SAVE_PRESET), "POST", "/api/presets", SAVE_PRESET],
  ["Delete", "Delete not confirmed", () => open("presets"), () => button(card("Goner"), "Delete").click(), "DELETE", "/api/presets/goner", "Saved presets"],
  ["Change Password", NOTED, async () => { await open("account"); passwords(); }, inTab("account", "Change Password"), "POST", "/api/auth/password", "Change Password"],
  ["Restart Server in the sidebar", "Restart not confirmed", () => go("event"), () => document.querySelector(".restart-btn").click(), "POST", "/api/docker", "Restart Server"],
  ["Apply", "Apply not confirmed", async () => { await open("presets"); await apply("One"); }, () => choose(NO), "POST", "/api/presets/one/apply", "Apply"],
]) {
  await tidy(); await prepare(); document.activeElement = document.body;
  spoil(method, path, false); await act(); await done(); honest();
  t(`F1 ${what}: the focus is on Close`, [titled, "Close"], [title(), focusOn()]);
  const named = (attribute) => box()?.querySelector("#" + (box()?.getAttribute(attribute) || "none"))?.textContent;
  t(`F2 ${what}: the title is the name of the dialog, and the first sentence is read out`, [titled, true],
    [named("aria-labelledby"), (what === "Apply" ? box()?.querySelector('[role="alert"]')?.textContent : named("aria-describedby"))?.startsWith(REASON) ?? false]);
  choice("Close")?.dispatchEvent({ type: "click", bubbles: true, detail: 2 }); await done();
  t(`F3 ${what}: the second click of a double click does not close it`, titled, title());
  document.activeElement = document.body; choice("Close")?.click(); await done();
  t(`F4 ${what}: closed, and the focus is back`, ["no dialog", back, false, false], [title(), focusOn(), Boolean(document.activeElement.disabled), document.activeElement._inert]);
}
t("F4 the Delete that was not carried out has left the card", true, Boolean((await go("presets"), card("Goner"))));

// Pressed twice, and both results are not known. The second answer comes with the first, or when the message is open.
for (const late of [false, true]) for (const [what, titled, prepare, press, path] of [
  ["Restart Server", "Restart not confirmed", () => go("event"), () => document.querySelector(".restart-btn").click(), "/api/docker"],
  ["Change Password", NOTED, async () => { await open("account"); passwords(); }, inTab("account", "Change Password"), "/api/auth/password"],
]) {
  const id = `${what} twice, ${late ? "the second answer later" : "both answers at once"}`;
  await tidy(); await prepare(); let n = 0; const second = gate();
  fetch = async (to, opts = {}) => { if (to !== path) return realFetch(to, opts); if (++n === 2 && late) await second.until; return answerOf(200, WEB_PAGE); };
  press(); press(); await done(); second.open(); await done();
  t(`F5 ${id}: one dialog`, [titled, 1], [title(), dialogs().length]);
  await closeMessage();
  t(`F5 ${id}: closing it once is enough`, 0, dialogs().length);
  press(); await done();
  t(`F5 ${id}: a later press shows it again`, [titled, 1], [title(), dialogs().length]);
  honest();
}

// Text from users is text.
const html = "<img src=x onerror=boom()>";
await tidy(); await open("presets"); typeName(html); spoil("POST", "/api/presets", true); inTab("presets", SAVE_PRESET)(); await done(); honest();
t("F6 HTML in the name of a preset", [MESSAGE.preset(html), 0], [message(), box()?.querySelectorAll("img").length]);
await tidy(); listIs(() => answerOf(500, JSON.stringify({ detail: html }))); await open("presets"); honest();
t("F6 HTML in the reason", [FAILED(html), 0], [listText(), body("presets").querySelectorAll("img").length]);

const press = async () => { inTab("event", "Save")(); await done(); };
// A success shown just before must not stand beside "not confirmed". An error may.
await type33(); await press();
t("F7 saved: the toast", "event saved", toastSeen());
edit(temp(), "34"); spoil("PUT", "/api/config/event/save", false); await press(); honest();
t("F7 Save again, not confirmed: the message without the old toast", ["Save not confirmed", ""], [title(), toastSeen()]);
await closeMessage(); await press();
t("F7 Save once more, confirmed: the toast is back", ["no dialog", "event saved"], [title(), toastSeen()]);
await open("presets"); await apply("One"); await choose(NO);
t("F7 applied: the toast", true, toastSeen().startsWith("Applied “One”"));
await apply("One"); spoil("POST", "/api/presets/one/apply", false); await choose(NO); honest();
t("F7 Apply again, not confirmed: the message without the old toast", ["Apply not confirmed", ""], [title(), toastSeen()]);
await tidy(); await type33(); toast("QA: something failed", "err"); spoil("PUT", "/api/config/event/save", false); await press(); honest();
t("F7 an error shown before stays", ["Save not confirmed", "QA: something failed"], [title(), toastSeen()]);
await tidy();
JS
```

## 4. What must not change (UX 7)

"At risk" as in §7. The other items are not touched by the design; their older checks run all the same if their plan is in the table of section 3.

| # | At risk | Checked by |
| --- | --- | --- |
| R1 | Yes | Config tab: `stale-save` K1. Preset saved and replaced, fields emptied: `preset-import-export` H1, H4. Deleted: `preset-import-export` I8. Applied, imported: `apply-dialog` B2, B4. Password: `first-sign-in` F5. **New:** D6 for all four server buttons, E12 for both fields being emptied |
| R2 | Slightly | `stale-save` K1 |
| R3 | No | `stale-save` F2 |
| R4 | Yes | `stale-save` B, C, F6, F7. **New:** A6 to A10 |
| R5 | Slightly | `safe-config-writes` B, C5, C6 |
| R6 | Yes | After an apply: `apply-dialog` C10. **New:** D6 for the buttons |
| R7 | Yes | `apply-dialog` D1, D2, D4, D5; `failed-load` A13, A14 |
| R8 | No | **New:** B8 to B10, C1 |
| R9 | Yes | `apply-dialog` F3. **New:** B12, B13 with replies that almost fit |
| R10 | Slightly | `preset-import-export` H2 to H11; `apply-dialog` F2. **New:** E4, E5 without the list |
| R11 | No | `preset-import-export` I5, I6 |
| R12 | No | `failed-load` A1 to A6 |
| R13 | No | `failed-load` A11; `first-sign-in` F1; `apply-dialog` D6 |
| R14 | No | `stale-save` K5. **New:** F4 for the focus |
| R15 | Slightly | `first-sign-in` F2 to F4 |
| R16 | Slightly | `preset-import-export` I1 to I4; `value-ranges` G15 |
| R17 | No | **New:** F6. No password in a message: D7, D8 compare the whole text |

## 5. Browser tests

Only what the command line cannot show.

### M. In a real browser

A script does W4: a real double click on Restart Server whose result is not known. It is in [untrue_replies.py](qa_steps/untrue_replies.py); [qa_browser.py](qa_browser.py) says what it needs. Do not repeat it by hand. After a failure look at `.qa/shots/FAIL-W4.png`.

```sh
python3 docs/qa_server.py reset "" && python3 docs/qa_browser.py untrue_replies
```

### By hand

Run `reset ""` first, and keep the Browser pane visible, because a hidden one delays the `close` event of dialogs. For the widths use `resize_window`, then reload.

**Snippet 1** makes the replies unreadable. Run it again after each reload. `honest()` ends it:

```js
window.realFetch ??= window.fetch;
window.honest = () => { window.fetch = window.realFetch; };
// spoil("PUT", "/save", true): the server carries it out, only the reply is replaced. false: the server never sees it
window.spoil = (method, end, written) => { window.fetch = async (to, o = {}) => {
  if ((o.method || "GET") !== method || !String(to).endsWith(end)) return window.realFetch(to, o);
  if (written) await window.realFetch(to, o);
  return new Response("<!DOCTYPE html><title>Sign in</title>", { status: 200, headers: { "Content-Type": "text/html" } });
}; };
"ready"
```

**Snippet 2**, with a dialog open, for the layout and the focus:

```js
(() => {
  const d = document.querySelector("dialog[open]"), page = document.documentElement;
  return { open: document.querySelectorAll("dialog[open]").length, focus: document.activeElement.textContent, width: d.clientWidth,
    sideways: [d, page].map((e) => e.scrollWidth - e.clientWidth), inside: d.querySelector(".dialog-actions").clientWidth,
    buttons: [...d.querySelectorAll("button")].map((b) => { const r = b.getBoundingClientRect(); return [b.textContent, Math.round(r.width), Math.round(r.height)]; }) };
})()
```

| ID | Do this | Expected |
| --- | --- | --- |
| W1 | Race Weekend, type 33 as the temperature, `spoil("PUT", "/save", false)`, click Save. Close the message with Enter. Save again and close it with Space, then with Escape, then with a click | The dialog looks like UX 3.2. The focus is on Close each time it opens, and `document.activeElement` is Save each time it is closed. No toast. "⚠ Save Not Confirmed" stays beside Save and 33 in the field. Then `honest()` and Save: "Saved ✓" without a question |
| W2 | The second click of a double click, on Close. As W1 with `spoil` on. Open the message once and note the centre of Close: `r = document.querySelector("dialog[open] .primary").getBoundingClientRect(); [r.x + r.width / 2, r.y + r.height / 2]`. Close it. Put Save there: `Object.assign(document.querySelector("#body-event .save-bar .primary").style, { position: "fixed", left: r.x + "px", top: r.y + "px", width: r.width + "px", height: r.height + "px", zIndex: 9 })`. Take a screenshot, then `double_click` on that point | The first click opens the message, the second falls on Close, and **the message stays open**. A single click on Close then closes it. Reload to put Save back |
| W3 | Presets tab. One after the other: save a preset (`spoil("POST", "/api/presets", false)`), Delete on Source Preset (`spoil("DELETE", "/source", false)`, accept the question), Apply on it with No (`spoil("POST", "/apply", false)`). Account: Change Password with any texts (`spoil("POST", "/password", false)`). Dashboard: Stop, and Restart Server in the sidebar (`spoil("POST", "/api/docker", false)`). Close each with Escape | The focus is on Close, then on the button that was pressed. After Delete it is on the heading Saved presets: `document.activeElement.tagName` is H2, and **Tab goes on to Import Preset**, not to the top of the page. `.qa/docker.log` has no new line |
| W5 | `spoil("GET", "/api/presets", false)`, then Dashboard and Presets in the menu. Look at the tab at 1400, 760, 375 and 320 px. Type `league-night` as the name. Run Snippet 1 and the `spoil` again after each reload | As in UX 3.1: yellow box with both lines, a red Try Again below it, Import Preset in the panel's head. No sideways scrolling: `document.documentElement.scrollWidth <= clientWidth` |
| W6 | The list has failed, a name and a label are typed. Reach Try Again with Tab and press Enter. Then `honest()`, press Enter again. Repeat with a slow list: `window.fetch = async (to, o) => { if (to === "/api/presets") await new Promise((r) => setTimeout(r, 4000)); return realFetch(to, o); }`, and within the 4 seconds click into Preset Name and type | After the failure the focus is on the new Try Again, after the success on the heading Saved presets. Both texts stay. With the slow list "loading…" takes the place of the box and the button, Preset Name keeps the focus and the cursor, and no letter is lost |
| W7 | Announcements. No screen reader is needed. Run `window.alerts = []; new MutationObserver((all) => all.forEach((m) => m.addedNodes.forEach((n) => { for (const e of n.nodeType === 1 ? [n, ...n.querySelectorAll("*")] : []) if (e.getAttribute("role") === "alert" && e.isConnected) alerts.push(e.textContent); }))).observe(document.body, { childList: true, subtree: true })`. With the failing list of W5 open the Presets tab from the menu, then press Try Again. Read `alerts` and the page structure (`read_page`) | `alerts` has the box twice, each "Could not load the presets" and the reason: once on opening, once more after Try Again. In the structure it is an alert |
| W8 | The dialogs of W1 and W3 in the page structure (`read_page`), and `(d => [d.getAttribute("aria-labelledby"), d.getAttribute("aria-describedby")].map((id) => id && document.getElementById(id)?.textContent))(document.querySelector("dialog[open]"))` | The title is the name of the dialog. The first sentence is its description. For Apply it is in the red box, which is an alert |
| W9 | At 760, 375 and 320 px, Snippet 2 with each of these open: the message of a config save, of a preset save with a name of 64 letters without a space, of a delete and of an apply of a preset with such a label, and of the password | Close is as wide as `inside` and at least 44 px high. `sideways` is 0 for both, and the long name wraps. A dialog that is taller than the screen scrolls, and Close can be reached. At 761 px and wider Close is as wide as its text |
| W10 | Import a file (`qaPick` in section 4 of `preset-import-export-test-plan.md`) with `spoil("POST", "/import", true)`, choose Import Only. Look at it at desktop width and at 375 px. Cancel | The form is back with file, name and label, and the text of UX 5.2 in red. After Cancel the preset is in the list, without a reload |
| W11 | Hints under Preset Name: see below | See below |
| W12 | Read the console messages | No errors apart from the failed requests that were made on purpose |

### W11: the hints under Preset Name

The new layout was only calculated from the styles. Compare it with the app before the change, commit `7d54d59`.

1. Put the old app beside the checkout, as a copy without git, and start it on a port of its own. `OLD` is a new folder outside the checkout. Sign in there first and finish step 3 for it before opening the new app, because both use the same login cookie:

   ```bash
   mkdir -p "$OLD" && git archive 7d54d59 | tar -x -C "$OLD"
   python="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/.venv/bin/python"
   (cd "$OLD" && QA_PORT=8431 QA_PYTHON="$python" python3 docs/qa_server.py start "")   # later: clean, in the same way, and delete the folder
   ```

2. In the page, once for each of the two apps, save the presets whose names are to exist:

   ```js
   const S = "league-night", W = "a-league-night-with-a-rather-long-name-in-parts", L = "x".repeat(63);
   for (const name of [S, W, L + "a"]) await fetch("/api/presets", { method: "POST", headers: { "Content-Type": "application/json", "X-ACC-Manager": "1" },
     body: JSON.stringify({ name, label: name, overwrite: true, configs: { event: { track: "spa", sessions: [{ sessionType: "Q" }, { sessionType: "R" }] } } }) });
   ```

3. At 320, 375, 760, 780, 800, 1000 and 1400 px (height 900; reload after each change): open Presets and run Snippet 3. In the new app then make the list fail (Snippet 1, `spoil("GET", "/api/presets", false)`, another tab, Presets) and run Snippet 3 again. Take one screenshot for each width with the failed list and the long name.

**Snippet 3** types six names, three that exist and three that do not, and measures from the top of the row:

```js
(() => {
  const [name, label] = document.querySelectorAll("#body-presets input"), row = name.closest(".preset-save-row"), button = row.querySelector("button.primary");
  const { left, top } = row.getBoundingClientRect(), page = document.documentElement;
  const at = (r) => [r.left - left, r.top - top, r.right - left, r.bottom - top].map(Math.round);
  const overlap = (a, b) => a[0] < b[2] - 1 && b[0] < a[2] - 1 && a[1] < b[3] - 1 && b[1] < a[3] - 1;
  return ["league-night", "league-nighu", "a-league-night-with-a-rather-long-name-in-parts", "a-league-night-with-a-rather-long-name-in-partz", "x".repeat(63) + "a", "x".repeat(63) + "b"].map((text) => {
    name.value = text; name.dispatchEvent(new Event("input", { bubbles: true }));
    const lines = [...row.querySelectorAll(".preset-hint")].flatMap((p) => { const range = document.createRange(); range.selectNodeContents(p); return [...range.getClientRects()].map(at); });
    const others = [name, label, button, ...row.querySelectorAll("label")].map((e) => at(e.getBoundingClientRect()));
    return { name: `${text.slice(0, 12)} (${text.length}, ends in ${text.at(-1)})`, lines: lines.length, covers: lines.some((l) => others.some((o) => overlap(l, o))),
      outside: lines.some((l) => l[2] > row.clientWidth + 1 || l[3] > row.clientHeight + 1), sideways: page.scrollWidth - page.clientWidth,
      name_label_button: others.slice(0, 3), row: [row.clientWidth, row.clientHeight] };
  });
})()
```

| Look at | Expected in the new app |
| --- | --- |
| Every name, width and list | `covers` and `outside` are false and `sideways` is 0. The old app may have `covers: true` for wrapped names: that is what the change repairs |
| Short names, list loaded | `name_label_button` and `row` equal those of the old app at the same width, within 1 px, wherever the old app has at most two `lines`. The screenshots look alike |
| 800 px and wider, failed list, short name | Two `lines`: "⚠ List not loaded — saving asks if it exists" is on one line |
| 800 px and wider, all names | Both fields have the same top. If a long name wraps, the button may be lower by that line |
| 760, 780 and 800 px | No jump that looks broken where the layout changes: the panel, the fields and the button are inside the row |
| 760 px and narrower | The button is as wide as the row, below the fields and their hints |

Then the browser steps of older plans that this change touches:

| Plan | IDs | Why |
| --- | --- | --- |
| `safe-config-writes-test-plan.md` | W1, W4, W6 | The dialog of a disk error is the same one, renamed |
| `apply-dialog-test-plan.md` | W7, W8 | The dialog of an apply and of its restart |
| `first-sign-in-test-plan.md` | W13 | Change Password |
| `connected-drivers-test-plan.md` | W13 | The server buttons |
| `preset-import-export-test-plan.md` | F1, F4, F8 | The list and the import form |

## 6. Which check proves what

| §6.1 | Checks | §6.1 | Checks |
| --- | --- | --- | --- |
| B1 | E1 | B14 | A12 |
| B2 | E2 | B15 | A13 |
| B3 | E3 to E5 | B16 | D1 to D3 |
| B4 | E6, E7 | B17 | D4 |
| B5 | E6 to E8, W6 | B18 | B8, B9, C1 to C3 |
| B6 | E9 to E11 | B19 | B10, C1 to C3 |
| B7 | E4, E5, E12 | B20 | B12, C4 to C6 |
| B8 | B1 to B13 | B21 | B11, C7 |
| B9 | A1, A3, A11 | B22 | D5, D6 |
| B10 | A1 to A5 | B23 | D7, D8 |
| B11 | A6 to A8 | B24 | F1, F4, W1, W3 |
| B12 | A9 | B25 | F5, W4 |
| B13 | A10 | B26 | C8 |
| B27 | D9 | B28 | F7 |

## 7. What this plan cannot cover

- A real proxy. Its page, and a reply that is cut off, are imitated in the page. So is a redirect to a sign-in page, which the browser follows by itself.
- A real Docker and a real game server.
- Known, and not to be reported (UX 11, §8): Export saves a proxy's page as the preset file. A lost connection or an error status is still reported as "failed". A double click on Restart, Stop or Change Password sends the request twice. A preset applied during a save that then fails *without an answer* discards the edit. An error status with the JSON value `null` shows a technical text.
- A real screen reader, a real phone, and browsers other than the one used.

## 8. Report

Report in your reply: the commit tested, PASS / FAIL / NOT RUN per ID, steps and evidence for each failure, and a verdict. Put longer notes in `.claude/run/qa.md`, because `clean` deletes `.qa/`. Do not record results in this plan. Blockers are: a change reported as made or as failed when the app cannot know, a restart after an apply that is not confirmed, an edit lost or somebody else's change undone after an unconfirmed save, "No presets yet" when the server did not say so, a preset replaced without a question, and a password in a message.
