# One dialog for Apply and Import: QA test plan

For an AI agent checking an implementation of [apply-dialog-design.md](apply-dialog-design.md) (issues [#10](https://github.com/Crooked-One/matts-acc-manager/issues/10), [#20](https://github.com/Crooked-One/matts-acc-manager/issues/20) and [#39](https://github.com/Crooked-One/matts-acc-manager/issues/39)). "§" refers to its sections.

## 1. Start and stop the test copy

```bash
python3 docs/qa_server.py start ""    # http://127.0.0.1:8390, sign in with admin / admin
python3 docs/qa_server.py stop
```

`restart` loads backend changes. `reset ""` restores the test data. `docker ok|fail|missing|slow|none` chooses how the fake Docker answers. `clean` stops it and deletes `.qa/`.

- Use `127.0.0.1`, not `localhost`, which shares its login cookie with the dev server.
- Report problems; do not fix them. Do not edit app code or `./data`. Do not run `test_auth_flow.py`.
- One agent per checkout at a time, because `.qa/` is shared. Run `clean` when finished.
- Groups B to F need Node 22 or newer and no packages. They run the real `app.js` with [qa_page.js](qa_page.js). Without Node, mark them NOT RUN.

**Test data:** the base data. The live config is Monza, with one Server Admin. The preset `Source Preset` is Spa, with an entry list and another Server Admin. The checks add their own presets.

**To stop the fake game server**, run this in the page. `action: "start"` or a `reset` brings it back:

```js
await api("/api/docker", { method: "POST", body: JSON.stringify({ action: "stop" }) })
```

## 2. Check first

- **Each button does what its row in §1 says, and nothing is written before the answer (B).** The reason for the change. Cancel on an import leaves the presets, `cfg/`, the Docker log and the manager log as they were.
- **A stopped server is never started from the dialog (C).** Yes is disabled, and pressing it sends nothing.
- **After an apply whose answer was lost, saving the open tab keeps the preset's values (D).** This is #39, where the old values came back without a word.

## 3. Command-line tests

```bash
python3 docs/qa_run.py checks docs/apply-dialog-test-plan.md
```

Then every other plan in `docs/`, one after the other. A2 in [track-car-lists-test-plan.md](track-car-lists-test-plan.md) is history and is not run.

[apply_dialog.js](qa_fixtures/apply_dialog.js) holds the helpers and the texts of §5.4. `changed()` compares the presets, `cfg/`, `.qa/docker.log` and `manager.log` with an earlier state.

### A. Scope and automated tests

What the check route accepts, refuses and leaves alone is covered by the Python tests.

```sh
. .qa/env.sh
PY=.venv/bin/python   # in a git worktree, borrow the main checkout's copy
[ -x "$PY" ] || PY="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/.venv/bin/python"
"$PY" test_preset_transfer.py > .qa/unit.log 2>&1; t "A1 automated tests pass" 0 $?
t "A2 the check route is there" 422 "$(code -X POST $U/api/presets/import/check)"
t "A3 nothing is left of the removed code" 0 "$(grep -cE 'showImportResult|activatePreset|#notices|[^a-z]notice\(|\.notice' app/static/app.js app/static/styles.css | awk -F: '{ n += $2 } END { print n }')"
t "A4 the app does not refer to docs/" 0 "$(grep -rlE 'docs/|qa_(page|server|run)' app --include='*.py' --include='*.js' --include='*.css' --include='*.html' | wc -l | tr -d ' ')"
```

### B. What each button does

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
# As older versions saved it: no race settings.
python3 -c "open('.qa/data/presets/network.json','wb').write('\ufeff{\"name\":\"network\",\"label\":\"Network\",\"configs\":{\"configuration\":{\"udpPort\":9500}}}'.encode('utf-16-le'))"
cat docs/qa_fixtures/apply_dialog.js - <<'JS' | node docs/qa_page.js
const posts = (from) => requests.slice(from).filter((r) => r.startsWith("POST")).map((r) => r.slice(5));
await store("one", { event: { track: "spa", sessions: LIVE.sessions } });

// Apply on a card.
for (const [label, want, sent, said] of [
  ["Cancel", [], [], ""],
  [NO, ["cfg", "log"], ["/api/presets/one/apply"], "Applied “One” — updated: event. Restart the server to use the new settings."],
  [YES, ["cfg", "docker", "log"], ["/api/presets/one/apply", "/api/docker"], "“One” is now active. The server is restarting."],
]) {
  await tidy(); setCfg("event", LIVE); await open("presets"); toast("");
  const was = await state(), from = requests.length, before = restarts();
  await apply("One");
  t(`B1 ${label}: the question`, ["Apply “One”?", [SAYS.restart, SAYS.no], [YES, NO, "Cancel"]], [title(), says(), choices()]);
  t(`B1 ${label}: nothing is written before the answer`, [[], []], [await changed(was), posts(from)]);
  await choose(label);
  t(`B2 Apply, ${label}: what changed`, want, await changed(was));
  t(`B2 Apply, ${label}: requests, in this order`, sent, posts(from));
  t(`B2 Apply, ${label}: restarts, track, dialog and message`, [label === YES ? 1 : 0, label === "Cancel" ? "monza" : "spa", "no dialog", said],
    [restarts() - before, cfg("event").track, title(), toastText()]);
}

// Import.
let n = 0;
for (const [label, want, more, said] of [
  ["Cancel", [], [], ""],
  [ONLY, ["presets", "log"], ["import"], "Preset “NAME” imported"],
  [NO, ["presets", "cfg", "log"], ["import", "apply"], "Imported and applied “NAME” — updated: event. Restart the server to use the new settings."],
  [YES, ["presets", "cfg", "docker", "log"], ["import", "apply", "docker"], "“NAME” is now active. The server is restarting."],
]) {
  await tidy(); setCfg("event", LIVE); await open("presets"); toast("");
  const name = "imp" + ++n, was = await state(), from = requests.length, before = restarts();
  const paths = { import: "/api/presets/import", apply: `/api/presets/${name}/apply`, docker: "/api/docker" };
  await importFile(name);
  t(`B3 ${label}: the question`, [`Import “Imp${n}”?`, [SAYS.restart, SAYS.no, SAYS.only], [YES, NO, ONLY, "Cancel"]], [title(), says(), choices()]);
  t(`B3 ${label}: checked, and nothing is written before the answer`, [[], ["/api/presets/import/check"]], [await changed(was), posts(from)]);
  await choose(label);
  t(`B4 Import, ${label}: what changed`, want, await changed(was));
  t(`B4 Import, ${label}: requests, in this order`, ["/api/presets/import/check", ...more.map((k) => paths[k])], posts(from));
  t(`B4 Import, ${label}: saved, restarts, track, dialog and message`,
    [label !== "Cancel", label === YES ? 1 : 0, [NO, YES].includes(label) ? "suzuka" : "monza", "no dialog", said.replace("NAME", `Imp${n}`)],
    [Boolean(await stored(name)), restarts() - before, cfg("event").track, title(), toastText()]);
  t(`B4 Import, ${label}: on the Presets page without a reload`, label !== "Cancel", Boolean(card(`Imp${n}`)));
}

// A preset without race settings, and one that is damaged.
await tidy(); setCfg("event", LIVE); await open("presets");
await apply("Network");
t("B5 no race settings: the dialog says so", "This preset has no race settings, so applying it changes nothing.", says()[0]);
let was = await state(); await choose(NO);
t("B5 no race settings: settings unchanged, and no advice to restart", [false, "Applied “Network” — updated: nothing."], [(await changed(was)).includes("cfg"), toastText()]);
await tidy();
applyPreset({ file: "one", name: "one", label: "One", _error: "Invalid JSON" }); await done();
t("B6 a damaged preset gets the question, without a claim about its contents", ["Apply “One”?", false], [title(), says().some((s) => s.includes("no race settings"))]);
JS
```

### C. The game server is not running, or its state is not known

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/apply_dialog.js - <<'JS' | node docs/qa_page.js
const ADMIN = { forceEntryList: 0, entries: drivers(["S1", 1]) };
await store("full", { event: { ...WEEKEND, track: "spa" }, entrylist: { entries: drivers(["S1", 0]) } });
let n = 0;
/* Both dialogs, each with an entry list that loses a tick and with typing in Race Weekend. */
const FLOWS = {
  Apply: async () => { await type33(); setCfg("entrylist", ADMIN); await apply("Full"); return "Full"; },
  Import: async () => { await type33(); setCfg("entrylist", ADMIN); await importFile("s" + ++n, portable({ event: WEEKEND, entrylist: { entries: drivers(["S1", 0]) } })); return "S" + n; },
};
/* As FLOWS, but with an imitated state of the server, which type33() would undo. */
async function startWith(flow, how) {
  await tidy(); await open("presets"); statusIs(how);
  if (flow === "Apply") await apply("Full"); else await importFile("s" + ++n);
}
const keeps = { Apply: "Cancel keeps them.", Import: "Import Only and Cancel keep them." };

for (const [flow, start] of Object.entries(FLOWS)) {
  const isImport = flow === "Import", onlyLine = isImport ? [SAYS.only] : [];
  // Running: the same dialog with everything it can say.
  await server("start");
  await start();
  t(`C1 ${flow}, running: the texts`, [SAYS.restart, SAYS.no, ...onlyLine, SAYS.list, SAYS.ticks,
    `⚠ Unsaved changes in Race Weekend will be lost if you select Yes or No. ${keeps[flow]}`], says());
  t(`C1 ${flow}, running: Yes is red and can be pressed`, [false, "primary", null], [off(YES), choice(YES)?.className, choice(YES)?.getAttribute("aria-describedby") ?? null]);

  // Stopped.
  await tidy(); await server("stop");
  await start();
  t(`C2 ${flow}, stopped: the texts`, [SAYS.stopped, SAYS.noStopped, ...onlyLine, SAYS.list, SAYS.ticksStopped,
    `⚠ Unsaved changes in Race Weekend will be lost if you select No. ${keeps[flow]}`], says());
  t(`C2 ${flow}, stopped: only Yes is disabled`, [YES], choices().filter(off));
  t(`C2 ${flow}, stopped: Yes has its own look, and the warning describes it`, ["unavailable", "dialog-warning", SAYS.stopped],
    [choice(YES)?.className, box()?.querySelector("#restart-unavailable")?.className, box()?.querySelector("#" + (choice(YES)?.getAttribute("aria-describedby") || "none"))?.textContent]);
  let was = await state(), from = requests.length;
  await choose(YES);
  t(`C3 ${flow}, stopped: pressing Yes sends no request and changes nothing`, [[], [], true], [requests.slice(from), await changed(was), Boolean(box())]);
  await choose("Cancel");
  t(`C4 ${flow}, stopped: Cancel changes nothing and keeps the typing`, [[], "33"], [await changed(was), await typed()]);
  let label = await start(); was = await state();
  await choose(NO);
  t(`C4 ${flow}, stopped: No applies and starts nothing`, [isImport ? ["presets", "cfg", "log"] : ["cfg", "log"], isImport ? "suzuka" : "spa"], [await changed(was), cfg("event").track]);
  t(`C4 ${flow}, stopped: the message after No`, `${isImport ? "Imported and applied" : "Applied"} “${label}” — updated: event, entrylist. The new settings take effect when the server is started.`, toastText());
  if (isImport) {
    label = await start(); was = await state();
    await choose(ONLY);
    t("C4 Import, stopped: Import Only saves the preset only", [["presets", "log"], `Preset “${label}” imported`], [await changed(was), toastText()]);
  }

  // It stops between the question and Yes.
  await tidy(); await server("start"); await start();
  t(`C5 ${flow}: running when asked`, false, off(YES));
  await server("stop"); was = await state();
  await choose(YES);
  t(`C5 ${flow}, stopped before Yes: nothing is saved, applied or started`, [], await changed(was));
  t(`C5 ${flow}, stopped before Yes: the question again, with Yes disabled`, [true, SAYS.stopped, true], [title().endsWith("”?"), says()[0], off(YES)]);
  await choose(NO);
  t(`C5 ${flow}, stopped before Yes: No still works`, [isImport ? "suzuka" : "spa", "no dialog"], [cfg("event").track, title()]);
  await tidy(); await server("start");

  // The state is not known: Yes stays, and nothing is claimed about the server.
  for (const [id, how] of [["Docker error", reply(200, { ok: false, error: "docker socket not found" })], ["Docker does not say", reply(200, { ok: true, status: "unknown", running: false })],
    ["HTTP 500", reply(500, {})], ["no network", lost], ["unreadable answer", unreadable]]) {
    await startWith(flow, how);
    t(`C6 ${flow}, ${id}: Yes is enabled, no word about a stopped server`, [false, SAYS.restart, false], [off(YES), says()[0], says().some((s) => s.includes("not running"))]);
    const before = restarts();
    await choose(YES);
    t(`C6 ${flow}, ${id}: Yes restarts`, 1, restarts() - before);
  }
  // What Docker says decides, not the word for it.
  for (const [status, running] of [["created", false], ["exited", false], ["dead", false], ["removing", false], ["paused", true], ["restarting", true], ["running", true]]) {
    await startWith(flow, reply(200, { ok: true, container: "x", status, running }));
    t(`C7 ${flow}, ${status}: Yes ${running ? "enabled" : "disabled"}`, !running, off(YES));
  }
}

// No answer about the state.
await tidy(); await open("presets"); statusIs(() => new Promise(() => {}));
const at = Date.now();
button(card("Full"), "Apply").click(); await settle();
t("C8 waiting: open at once, only Cancel", [["Checking the server…"], ["Cancel"]], [says(), choices()]);
while (choices().length < 2 && Date.now() - at < 5000) await pause(20);
const waited = Date.now() - at;
t("C8 ready after 2 seconds, Yes enabled", [true, false], [waited >= 1900 && waited < 2600, off(YES)]);
await tidy(); await open("presets"); statusIs(() => new Promise(() => {}));
const was = await state();
button(card("Full"), "Apply").click(); await settle();
await choose("Cancel"); await pause(2300);
t("C9 cancelled while waiting: no dialog comes later, nothing changed", ["no dialog", []], [title(), await changed(was)]);
JS
```

The restart fails. The fake Docker gives these answers itself:

```sh
for mode in fail missing none; do
python3 docs/qa_server.py reset "" >/dev/null; . .qa/env.sh; python3 docs/qa_server.py docker $mode >/dev/null
cat docs/qa_fixtures/apply_dialog.js - <<'JS' | node docs/qa_page.js
const mode = disk(".qa/docker-mode").trim();
const reason = { fail: "Docker reported an error (HTTP 500): QA: simulated Docker failure.", missing: "container “qa-fake-acc-server” not found.", none: "docker socket not found at " }[mode];
await store("one", { event: { track: "spa", sessions: LIVE.sessions } });
for (const [flow, start, how] of [["Apply", () => apply("One"), ""], ["Import", () => importFile("imp"), "imported and "]]) {
  await tidy(); setCfg("event", LIVE); await open("presets"); await start();
  t(`C10 ${flow}, docker ${mode}: Yes is enabled`, false, off(YES));
  await choose(YES);
  const text = says()[0] ?? "";
  t(`C10 ${flow}, docker ${mode}: the dialog says what happened and stays`, ["Restart not confirmed", ["Close"], true, true],
    [title(), choices(), text.startsWith(`The preset was ${how}applied, but the restart was not confirmed: ${reason}`), text.endsWith(" Check the server status on the Dashboard.")]);
  t(`C10 ${flow}, docker ${mode}: the settings were applied`, flow === "Import" ? "suzuka" : "spa", cfg("event").track);
}
JS
done
python3 docs/qa_server.py docker ok >/dev/null
```

### D. An apply that failed

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/apply_dialog.js - <<'JS' | node docs/qa_page.js
const spa = { event: { track: "spa", sessions: LIVE.sessions } };
await store("one", spa);
let n = 0;
const FLOWS = { Apply: ["Applying the preset failed", () => apply("One"), () => "one"],
  Import: ["The preset was imported, but applying it failed", () => importFile("imp" + ++n, portable(spa)), () => "imp" + n] };

// #39: the files were written, but the page does not hear of it.
for (const [flow, [start39, start, slug]] of Object.entries(FLOWS)) {
  for (const [id, how, reason] of [["answer lost", lost, "Failed to fetch."], ["HTTP 500", reply(500, { detail: "Disk error" }), "Disk error."], ["HTTP 502 page", () => ({ status: 502, ok: false, json: async () => JSON.parse("<") }), "HTTP 502."]]) {
    for (const answer of [NO, YES]) {
      const name = `${flow}, ${id}, ${answer.split(",")[0]}`;
      await type33();
      if (flow === "Import") n++;
      const path = `/api/presets/${slug()}/apply`;
      if (flow === "Import") n--;
      answerLost(path, how);
      const before = restarts();
      await start(); await choose(answer);
      t(`D1 ${name}: the server wrote the preset`, "spa", cfg("event").track);
      t(`D1 ${name}: the dialog says so and stays`, ["Apply failed", [`${start39}: ${reason} Some settings may already have changed. Check them in their tabs. The server was not restarted.`], ["Close"]], [title(), says(), choices()]);
      t(`D1 ${name}: no restart`, 0, restarts() - before);
      await tidy(); await go("event");
      t(`D2 ${name}: Save in the open tab keeps the preset's values`, ["saved ✓", "spa"], [await save("event"), cfg("event").track]);
    }
  }
}

// Offline when the tab is opened again: no form to save, then the file's values.
await type33(); await apply("One"); offline = true; await choose(YES); const from = title(); dialog();
await go("event");
t("D3 offline: no form and no Save", ["Apply failed", true, 0], [from, body("event").textContent.includes("Could not load this file"), body("event").querySelectorAll(".save-bar").length]);
offline = false; await go("presets");
t("D3 back online: the file's value", "24", await typed());

// Refused: nothing was written, so the typing stays.
const NOT = { Apply: "", Import: "The preset was imported, but it was not applied. " };
for (const flow of ["Apply", "Import"]) {
  for (const answer of [NO, YES]) {
    const name = `${flow}, ${answer.split(",")[0]}`;
    await type33();
    if (flow === "Apply") { await go("presets"); applyPreset({ file: "gone", name: "gone", configs: { event: {} } }); await done(); }
    else { const slug = "gone" + ++n; await importFile(slug);
      fetch = async (to, opts = {}) => { if (to === `/api/presets/${slug}/apply`) await realFetch(`/api/presets/${slug}`, { method: "DELETE" }); return realFetch(to, opts); }; }
    let before = restarts();
    await choose(answer);
    t(`D4 ${name}, the preset is gone: the dialog`, ["Preset not applied", [`${NOT[flow]}The preset no longer exists. No changes were made. The server was not restarted.`], 0], [title(), says(), restarts() - before]);
    await tidy();
    t(`D4 ${name}, the preset is gone: the typing is kept`, "33", await typed());

    await type33(); await store("rules", { event: { track: "spa" }, bop: { entries: [] } });
    const bop = cfg("bop"); setCfg("bop", "{ broken"); await open("event"); edit(temp(), "33");
    if (flow === "Apply") await apply("Rules"); else await importFile("rules" + ++n, portable({ event: WEEKEND, bop: { entries: [] } }));
    before = restarts(); const live = disk(".qa/data/cfg/event.json");
    await choose(answer);
    const text = says().join(" ");
    t(`D5 ${name}, a live file is broken: refused with the list`, ["Preset not applied", true, true, true, true],
      [title(), text.startsWith(NOT[flow] + "No changes were made. "), text.includes(" The server was not restarted."), text.split("No changes were made").length === 2, Boolean(box()?.textContent.includes("bop.json is not valid JSON"))]);
    t(`D5 ${name}, a live file is broken: nothing written, no restart`, [true, 0], [live === disk(".qa/data/cfg/event.json"), restarts() - before]);
    await tidy();
    t(`D5 ${name}, a live file is broken: the typing is kept`, "33", await typed());
    setCfg("bop", bop);
  }
}

// The login expired.
await tidy(); await open("presets"); await apply("One"); location.href = "";
fetch = async () => ({ status: 401, ok: false, json: async () => ({}) });
const track = cfg("event").track; await choose(NO);
t("D6 login expired: to the login page, nothing written", ["/login", track], [location.href, cfg("event").track]);
JS
```

### E. The warnings

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/apply_dialog.js - <<'JS' | node docs/qa_page.js
await store("one", { event: { track: "spa", sessions: LIVE.sessions } });
const view = (tab, name) => button(body(tab), name).click();
const area = (tab) => body(tab).querySelector("textarea.editor");
/* The tabs that the dialog names after `change` was made in `tab`. */
async function named(tab, change) {
  await tidy(); setCfg("event", LIVE); await open(tab); await change();
  await apply("One");
  const line = says().find((s) => s.includes("Unsaved changes in ")) ?? "";
  const asked = title() === "Apply “One”?";
  await tidy();
  return asked ? /Unsaved changes in (.*) will be lost/.exec(line)?.[1] ?? "" : "no question";
}
const E = "Race Weekend";
for (const tab of ["event", "settings", "configuration", "eventRules", "assistRules", "entrylist", "bop"]) t(`E1 ${tab}, only opened`, "", await named(tab, () => {}));
for (const [id, want, tab, change] of [
  ["a field", E, "event", () => edit(temp(), "30")],
  ["a field changed and changed back", "", "event", () => { edit(temp(), "30"); edit(temp(), "24"); }],
  ["a number that cannot be read, in an empty field", E, "event", () => edit(field("postRaceSeconds"), "1e")],
  ["a session removed", E, "event", () => button(body("event").querySelector("#sessions-table"), "✕").click()],
  ["text that is not valid JSON", E, "event", () => { view("event", "Advanced JSON"); edit(area("event"), "{bad"); }],
  ["both views looked at", "", "event", () => { view("event", "Advanced JSON"); view("event", "Form"); }],
  ["form changed, then Advanced JSON", E, "event", () => { edit(temp(), "30"); view("event", "Advanced JSON"); }],
  ["text changed, then Form", E, "event", () => { view("event", "Advanced JSON"); edit(area("event"), JSON.stringify({ ...LIVE, ambientTemp: 11 })); view("event", "Form"); }],
  ["changed, switched and saved", "", "event", async () => { edit(temp(), "30"); view("event", "Advanced JSON"); await save("event"); }],
  ["a refused save", E, "event", async () => { edit(field("rain"), "5"); await save("event"); dialog(); }],
  ["a car added", "Entry List", "entrylist", () => button(body("entrylist"), "+ Add Car Entry").click()],
  ["a car removed", "Entry List", "entrylist", () => button(body("entrylist"), "Remove This Car").click()],
  ["an empty driver row", "", "entrylist", () => button(body("entrylist"), "+ Add Driver").click()],
  ["a BoP row added", "Balance of Performance", "bop", () => button(body("bop"), "+ Add BoP Entry").click()],
  ["two tabs", "Race Weekend, Balance of Performance", "event", async () => { edit(temp(), "30"); await go("bop"); button(body("bop"), "+ Add BoP Entry").click(); }],
]) t(`E2 ${id}`, want, await named(tab, change));

let release;
t("E3 while it is being saved", E, await named("event", async () => { edit(temp(), "30"); release = hold(); body("event").querySelector(".save-bar button").click(); await settle(); }));
release(); await done();
await apply("One"); t("E3 and not after that save", false, says().some((s) => s.includes("Unsaved"))); await tidy();
const bop = cfg("bop"); setCfg("bop", "{bad");
t("E4 repair mode does not count", "", await named("bop", () => edit(area("bop"), '{"entries": []}')));
setCfg("bop", bop);
await tidy(); await open("event"); offline = true; await open("event"); offline = false;
await apply("One"); t("E4 a tab that could not be loaded does not count", ["Apply “One”?", false], [title(), says().some((s) => s.includes("Unsaved"))]);

// The answers that keep the typing, and one that does not.
await type33(); await apply("One"); await choose("Cancel"); t("E5 Cancel keeps the typing", "33", await typed());
await type33(); await importFile("keep"); await choose(ONLY); t("E5 Import Only keeps the typing", [true, "33"], [Boolean(await stored("keep")), await typed()]);
await type33(); await apply("One"); await choose(NO); await go("event"); t("E5 No shows the preset's values", ["24", "spa"], [String(temp().value), JSON.parse(area("event").value).track]);

// Entry list and Server Admin ticks. An import never brings ticks.
const TICKS = [SAYS.list, SAYS.ticks], MAYBE = [SAYS.list, SAYS.ticks.replace("Your current list has Server Admin ticks that this preset does not have. They will be lost.", "Server Admin ticks in your current list may be lost.")];
const live = (entries) => setCfg("entrylist", { forceEntryList: 0, entries });
const lineup = drivers(["S1", 1], ["S2", 0]);
for (const [id, now, theirs, want] of [
  ["no entry list", lineup, undefined, []],
  ["all ticks kept", lineup, drivers(["S1", 1], ["S3", 1]), [SAYS.list]],
  ["a tick lost", lineup, drivers(["S1", 0], ["S2", 1]), TICKS],
  ["an empty list", lineup, [], TICKS],
  ["no ticks in the live list", drivers(["S2", 0]), [], [SAYS.list]],
  ["a tick saved as true", [{ drivers: [{ playerID: "S1" }], isServerAdmin: true }], [], TICKS],
  ["the live file cannot be read", null, [], MAYBE],
  ["odd entries", ["x", null, { isServerAdmin: 1 }, { isServerAdmin: 1, drivers: [null] }], [null, 3], TICKS],
]) {
  await tidy(); if (now) live(now); else setCfg("entrylist", "{bad"); await open("presets");
  applyPreset({ file: "one", name: "one", label: "One", configs: { event: {}, entrylist: theirs ? { entries: theirs } : { forceEntryList: 1 } } }); await done();
  t(`E6 ${id}`, ["Apply “One”?", want], [title(), says().slice(2)]);
}
await tidy(); live(lineup);
for (const [id, entrylist, want] of [["with an entry list", { entries: drivers(["S1", 1]) }, TICKS], ["with an empty list", { entries: [] }, TICKS], ["with forceEntryList only", { forceEntryList: 1 }, []]]) {
  await tidy(); await open("presets"); await importFile("list", portable({ event: WEEKEND, entrylist }));
  t(`E7 import ${id}`, ["Import “List”?", want], [title(), says().slice(3)]);
}
JS
```

### F. Importing, and closing or pressing twice

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/apply_dialog.js - <<'JS' | node docs/qa_page.js
const CHECK = "/api/presets/import/check", IMPORT = "/api/presets/import";
const error = () => box()?.querySelector(".dialog-error")?.textContent ?? "no message";
await store("one", { event: { track: "spa", sessions: LIVE.sessions } });
setCfg("event", LIVE); await open("presets");

// A bad file is reported in the form, before any question.
let was = await state();
await importFile("bad", portable({ event: { track: 7, metaData: 5 } }));
t("F1 a bad file: in the form, with the list, nothing written", ["Import preset", true, true, [], [CHECK]],
  [title(), error().startsWith("Import failed: "), Boolean(box()?.textContent.includes("track: must be text")), await changed(was), requests.filter((r) => r.startsWith("POST /api/presets/import")).map((r) => r.slice(5))]);
await tidy();

// Someone else saves a preset with this name between the check and the answer.
for (const answer of [ONLY, NO, YES]) {
  const name = "race" + answer.length;
  await tidy(); await open("presets"); await importFile(name);
  await store(name, { event: { track: "imola", sessions: LIVE.sessions } });
  was = await state(); await choose(answer);
  t(`F2 ${answer}: name taken meanwhile, nothing is overwritten or applied`, [[], "imola"], [await changed(was), (await stored(name)).configs.event.track]);
  t(`F2 ${answer}: the form is back and asks about replacing`, ["Import preset", `Import failed: A preset named “${name}” already exists. Nothing was saved or applied.`, name, true],
    [title(), error(), box()?.querySelector("#import-name")?.value, off("Import")]);
  const tick = box()?.querySelector("#import-replace");
  if (tick) { tick.checked = true; tick.dispatchEvent({ type: "change", bubbles: true }); }
  await choose("Import"); await choose(ONLY);
  t(`F2 ${answer}: replaced once the box is ticked`, "suzuka", (await stored(name)).configs.event.track);
}

// An answer that cannot be read stops the import. An older preset with this name is not applied.
let n = 0;
for (const [id, path, how, want, end] of [
  ["check, unreadable", CHECK, unreadable, [], "The server's reply could not be read"],
  ["check, lost", CHECK, lost, [], "Failed to fetch"],
  ["save, unreadable", IMPORT, unreadable, ["presets", "log"], "The server's reply could not be read. The preset may have been saved. Nothing was applied and the server was not restarted."],
  ["save, lost", IMPORT, lost, ["presets", "log"], "Failed to fetch. The preset may have been saved. Nothing was applied and the server was not restarted."],
]) {
  await tidy(); await open("presets"); was = await state();
  await fillImport("u" + ++n); answerLost(path, how); await choose("Import");
  if (path === IMPORT) await choose(YES);
  t(`F3 ${id}: back in the form`, ["Import preset", "Import failed: " + end], [title(), error()]);
  t(`F3 ${id}: not applied, no restart`, want, await changed(was));
}

// Closing during the check.
await tidy(); await open("presets"); await fillImport("closing"); toast(""); was = await state();
let release = hold(); choice("Import").click(); await done();
t("F4 while checking: the button says so", ["Checking…", true], [choices().at(-1), off("Checking…")]);
box().close(); release(); await done();
t("F4 closed during the check: nothing saved, no dialog, no message", [[], "no dialog", ""], [await changed(was), title(), toastText()]);

// While the work runs, the dialog cannot be left, and Yes counts once.
for (const [flow, start] of [["Apply", () => apply("One")], ["Import", () => importFile("work")]]) {
  await tidy(); setCfg("event", LIVE); await open("presets"); await start();
  const escape = () => { let refused = false; box()?.dispatchEvent({ type: "cancel", preventDefault() { refused = true; } }); return refused; };
  t(`F5 ${flow}: Escape is allowed at the question`, false, escape());
  const from = requests.length, before = restarts(), yes = choice(YES);
  release = hold(); yes?.click(); yes?.click(); await done();
  t(`F5 ${flow}: while it works, everything is disabled and a line says so`, [choices(), true], [choices().filter(off), says().includes("Applying and restarting…")]);
  t(`F5 ${flow}: Escape is refused`, true, escape());
  box()?.close();
  t(`F5 ${flow}: closed all the same, it opens again`, true, Boolean(box()?.open));
  release(); await done();
  t(`F5 ${flow}: Yes twice applies and restarts once`, [1, 1, "no dialog"], [requests.slice(from).filter((r) => r.endsWith("/apply")).length, restarts() - before, title()]);
}

// The dialog covers the card at once, so that a second click cannot open another one (W7 looks at it).
await tidy(); await open("presets");
button(card("One"), "Apply").click();
t("F6 Apply: the dialog is open before any answer is in", true, Boolean(box()?.open));
await done();

// The second click of a double click presses no button of a dialog that has just appeared.
await tidy(); await open("presets"); await importFile("twice");
was = await state();
const second = (label) => { choice(label)?.dispatchEvent({ type: "click", bubbles: true, detail: 2 }); return done(); };
for (const label of [YES, NO, ONLY, "Cancel"]) { await second(label); t(`F7 second click on ${label}: nothing happens`, ["Import “Twice”?", []], [title(), await changed(was)]); }
await tidy(); await open("presets"); await apply("One"); fetch = async (to, opts = {}) => (to.endsWith("/apply") ? reply(500, { detail: "Disk error" })() : realFetch(to, opts));
await choose(NO); await second("Close");
t("F7 second click on Close: the failure stays", "Apply failed", title());

// Text from outside is shown as text.
await tidy(); await open("presets"); const html = "<img src=x onerror=boom()>";
await importFile(html);
t("F8 HTML in a name is text", [`Import “${html}”?`, 0], [title(), box()?.querySelectorAll("img").length]);
JS
```

## 4. Browser tests

Only what the command line cannot show. Run `reset ""` first and keep the Browser pane visible, because a hidden one delays the `close` event of dialogs. To choose a file, copy the first `js` block from section 4 of [preset-import-export-test-plan.md](preset-import-export-test-plan.md). `await qaClose()` between dialogs.

| ID | Do this | Expected |
| --- | --- | --- |
| W1 | 320 px and 375 px wide, and 812×375 (`resize_window`, then reload): Import with an entry list, up to the question. Run snippet 1 | At 320 and 375 px the buttons are stacked, full width and at least 44 px high. The order is Yes, No, Import Only, Cancel at every size. `sideways` is 0. The dialog opens at its top (`top` is 0) although Cancel has the focus, and every line and button can be reached by scrolling |
| W2 | As W1 at 375 px, with a label of 100 characters without spaces | The title wraps. No sideways scrolling, in the dialog or the page |
| W3 | Normal width: Apply on Source Preset, then Import | The three and the four buttons fit in one row, or wrap without sticking out. Warnings are yellow with a triangle. Yes is red |
| W4 | Stop the fake game server (section 1). Apply on Source Preset, then Import. Hover Yes, and click it | Yes is grey, clearly not red, and looks disabled next to No. Its color does not change on hover, its text can be read, and a click does nothing. The yellow warning is "⚠ Restarting is disabled because the server is currently not running." |
| W5 | Still stopped, keyboard only: Tab through the whole dialog. Then start the server and repeat | Cancel has the focus at first. Stopped: Tab skips Yes. Running: the Tab order is the order on screen |
| W6 | Press Enter right after the question opens. Open it again, press Escape. Once for Apply, once for Import | Both close the dialog. `.qa/docker.log` has no new line, Race Weekend is unchanged, no new card |
| W7 | Double click **Apply** on a card. Then a real double click on **Import** in the file step | One dialog each, and the question stays open. No button of it was pressed |
| W8 | `docker slow`. Apply, Yes, then press Escape five times in the 15 seconds. `docker ok` afterwards | The dialog stays, or comes straight back, with "Applying and restarting…". Then "Restart not confirmed" with "no response from Docker within 15 seconds", and Close has the focus |
| W9 | Type a temperature in Race Weekend without saving. Apply Source Preset, and choose No | The dialog names Race Weekend. Afterwards the tab shows the preset's values without a page reload |
| W10 | Import a file up to the question. In another tab of the browser save a preset with the same name. Choose No, Apply Only | The form is back with the message, the name and the file, the Replace box unticked and Import disabled. After ticking it, the question comes again |
| W11 | 375 px wide: any other dialog, such as "Preset not exported" or "Not saved" | Its button is full width and at least 44 px high, and nothing else about it changed |
| W12 | Read the console messages | No errors apart from expected 4xx and 5xx answers |

Snippet 1, with the question open:

```js
(() => {
  const d = document.querySelector("dialog[open]"), page = document.documentElement;
  return { top: d.scrollTop, focus: document.activeElement.textContent, width: d.clientWidth,
    sideways: Math.max(d.scrollWidth - d.clientWidth, page.scrollWidth - page.clientWidth),
    buttons: [...d.querySelectorAll("button")].map((b) => { const r = b.getBoundingClientRect(); return [b.textContent, Math.round(r.top), Math.round(r.width), Math.round(r.height)]; }) };
})()
```

## 5. What this plan cannot cover

- A real Docker and a real ACC server, with people connected. The fake Docker knows only running and exited: C7 imitates the other states in the page.
- A connection that really drops halfway, or a proxy that gives up: D1 and F3 imitate the answers.
- Two gaps that remain (§5.5): another browser window with old values, and answers slower than the apply.
- Screen readers, a real phone with its back gesture, and browsers other than the one used.

## 6. Report

Report in your reply: the commit tested, PASS / FAIL / NOT RUN per ID, steps and evidence for each failure, and a verdict. Put longer notes in `.claude/run/qa.md`, because `clean` deletes `.qa/`. Do not record results in this plan. Blockers are anything written before the answer, a restart or start without a Yes, a button that does something other than its row in §1, and old values that can be saved over an applied preset in the same page.
