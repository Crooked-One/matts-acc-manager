# Saved settings that are not live: QA test plan

For an AI agent checking an implementation of [settings-not-live-design.md](settings-not-live-design.md) (issues [#36](https://github.com/Crooked-One/matts-acc-manager/issues/36) and [#52](https://github.com/Crooked-One/matts-acc-manager/issues/52)). "§" refers to its sections, "UX" to [settings-not-live-ux.md](settings-not-live-ux.md). B1 to B35 and P1 to P15 are the behaviours of §6.1.

The feature in two sentences: the game server reads its settings only when it starts, so the app keeps those of the last start and shows on every tab how many saved settings are not live yet. One dialog lists them and offers a restart, or a restore of the running settings.

## 1. Start and stop the test copy

```bash
python3 docs/qa_server.py start    # http://127.0.0.1:8390, sign in with admin / admin
python3 docs/qa_server.py stop
```

`restart` loads backend changes. `reset ""` restores the test data. `docker ok|fail|missing|slow|slow-ok|none|hang` chooses how the fake Docker answers. Set `QA_PORT` if 8390 is in use. `clean` stops it and deletes `.qa/`.

- Use `127.0.0.1`, not `localhost`, which shares its login cookie with the dev server.
- Report problems; do not fix them. Do not edit app code or `./data`.
- One agent per checkout at a time. Run `clean` when finished.
- **At first the app cannot tell what the server started with**, because the fake container runs before the app. `python3 docs/qa_server.py known` restarts the server and waits, about fifteen seconds, until the app knows it. `game restart` restarts it without the app, and `game begin` starts the game again inside its container.

**Test data:** the base data. Every password in it begins with `LIVE-` or `SECRET-` and must be in no answer, message or log that this feature adds.

## 2. Check first

- **"Saved Settings Are Live" when they are not** (`test_running.py`, the classes `WhatIsLive` and `OnANetworkShare`). A wrong "live" is worse than any "Can't Compare Settings".
- **A password in the list or a log** (`test_running.py`, class `Passwords`, and F8).
- **A restart that no click asked for, or on a list that is no longer true** (C, E4, E5, and `RestoreAndRestart`).
- **Edits lost by a restore** (E9 to E11).

## 3. Command-line tests

```bash
python3 docs/qa_run.py checks docs/settings-not-live-test-plan.md
```

Then the tests of the other impacted areas. Python: `test_config_save.py`, `test_safe_config_writes.py`, `test_online.py`, `test_live.py`, `test_preset_transfer.py`, `test_auth.py`. Plans: `stale-save`, `safe-config-writes`, `connected-drivers`, `apply-dialog`, `untrue-replies`, `tab-switch-typing` and `preset-origin`, all groups; and of `config-validation`, `entry-list-settings`, `failed-load`, `missing-settings`, `nested-removals`, `track-car-lists` and `value-ranges` the groups that save a config tab.

What the app knows about a start, what counts as a difference, what the requests accept, refuse and write, the record and all of B1 to B35 are covered by `test_running.py`. In groups A to E the page gets answers made by [settings_not_live.js](qa_fixtures/settings_not_live.js), so every state can be shown. Group F uses the app itself.

### A. The status block and the dots (P1, P12 to P15, UX 6.1)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/stale_save.js docs/qa_fixtures/settings_not_live.js - <<'JS' | node docs/qa_page.js
const UP = ["ok", "Server Running"], DOWN = ["bad", "Server Stopped"], CANT = ["idle", "Can't Compare Settings"];
const STATES = [
  // state, answer, block, text under Game container
  ["everything matches", isLive(), ["div", ...UP, "ok", "Saved Settings Are Live"], "game: Running"],
  ["1 change", changes(1), ["button", ...UP, "warn", "1 Change Not Live"], "game: Running"],
  ["3 changes", changes(3), ["button", ...UP, "warn", "3 Changes Not Live"], "game: Running"],
  ["128 changes", changes(128), ["button", ...UP, "warn", "128 Changes Not Live"], "game: Running"],
  ["changes, and one section that cannot be compared", waiting(SLOTS, cannotTell("bop")), ["button", ...UP, "warn", "1 Change Not Live"], "game: Running"],
  ["starting values not known", cannotCompare("bop"), ["button", ...UP, ...CANT], "game: Running"],
  ["exited", isStopped(), ["div", ...DOWN, "idle", "Saved Settings Load on Start"], "game: Exited"],
  ["created", isStopped("created"), ["div", ...DOWN, "idle", "Saved Settings Load on Start"], "game: Created"],
  ["paused", isPaused(), ["button", ...DOWN, ...CANT], "game: Paused"],
  ["restarting", isPaused("restarting"), ["button", ...DOWN, ...CANT], "game: Restarting"],
  ["Docker not reachable", noDocker(), ["button", "warn", "Status Unknown", ...CANT], NO_DOCKER.error],
  ["signed out", 401, ["button", "warn", "Status Unknown", ...CANT], "Status Unknown"],
  ["no answer from the app", FAILED, ["button", "warn", "Status Unavailable", ...CANT], "⚠ Failed to fetch"],
];
for (const tab of ["dashboard", "event", "account"]) {
  await begin(tab, isLive());
  for (const [what, given, want, box] of STATES) {
    await longAgo(given);
    t(`A1 ${tab}, ${what}: both lines`, want, block());
    t(`A1 ${tab}, ${what}: its name as a button`, want[0] === "button" ? `${want[2]}, ${want[4]}` : null, $("#status-block")?.getAttribute("aria-label") ?? null);
    if (tab === "dashboard") t(`A1 ${what}: Game container`, box, $("#docker-status").textContent);
  }
}

// A2: before the first answer, on opening the page and on coming back. Never the old line.
const CHECKING = ["div", "idle", "Checking…", "idle", "Checking Settings…"];
for (const tab of ["dashboard", "event"]) {
  await begin(tab, changes(3));
  hide(true); await later(20); world = never; hide(false); await settle();
  t(`A2 ${tab}: back after 20 seconds`, CHECKING, block());
  t(`A2 ${tab}: no dot either`, [], dots());
  await later(16);
  t(`A2 ${tab}: still no answer after 16 more`, "Can't Compare Settings", secondLine());
}
t("A2 the page as it is sent says the same", true, ["Checking…", "Checking Settings…"].every((x) => readFile("app/static/index.html").includes(`>${x}<`)));

// A3: the dots.
await begin("event", waiting(SLOTS, TRACK, section("bop", [change("entries", [], [{}])]), cannotTell("assistRules")));
t("A3 a dot on each tab with changes, and on no other", ["Server", "Race Weekend", "Balance of Performance"], dots());
const dot = $("#nav .tab-dot");
t("A3 its words", ["Changes Not Live", "Changes Not Live"], [dot?.getAttribute("title"), dot?.getAttribute("aria-label")]);
for (const [what, w] of [["stopped", isStopped()], ["not known", noDocker()], ["live", isLive()]]) { await longAgo(w); t(`A3 ${what}: none`, [], dots()); }
await now(changes(1));
type("event", "ambientTemp", "31"); await later(6);
t("A3 an unsaved edit gives no dot", ["Server"], dots());

// A4: how old an answer may get (§6.2), also one that was not new when it came.
for (const [age, shown, away] of [[0, 14, 16], [10, 4, 6]]) {
  await begin("event", isLive());
  world = { ...changes(1), age };
  await afterAsking(5); // it arrives at this very moment
  const from = askedAt;
  world = FAILED;
  const at = async (s) => { await afterAsking(s, from); return secondLine(); };
  t(`A4 an answer of age ${age}, ${shown} s later`, "1 Change Not Live", await at(shown));
  t(`A4 an answer of age ${age}, ${away} s later`, "Can't Compare Settings", await at(away));
}

// A5: the session ends while a tab is open.
await begin("event", isLive());
type("event", "ambientTemp", "31");
await longAgo(401);
t("A5 signed out: the block", ["button", "warn", "Status Unknown", ...CANT], block());
t("A5 the edit is still there, and the page has not left", ["31", false], [field("event", "ambientTemp").value, window.location.href.includes("/login")]);
await now(isLive());
t("A5 signed in again: the page carries on", "Saved Settings Are Live", secondLine());

// A6: an answer without `settings`, as from an app that is older than the page.
await begin("event", { ...isLive(), settings: undefined });
t("A6 the server status is shown, the settings are not guessed", ["button", ...UP, ...CANT], block());

// A7: what is asked for, and how often.
for (const [tab, path] of [["dashboard", "/api/live/drivers"], ["event", "/api/live/status"], ["presets", "/api/live/status"]]) {
  await begin(tab, isLive());
  const from = requests.length, asked = () => requests.slice(from).filter((r) => r.startsWith("GET /api/live/s") || r.startsWith("GET /api/live/d") || r.startsWith("GET /api/running"));
  await later(20);
  t(`A7 ${tab}: one question every 5 seconds`, Array(4).fill(`GET ${path}`), asked());
  hide(true); await later(60);
  t(`A7 ${tab}: none while the page is hidden`, 4, asked().length);
  hide(false); await settle();
}

// A8: a change by someone else, on every tab, within 15 seconds.
for (const { id } of [{ id: "dashboard" }, ...CONFIG_TABS]) {
  await begin(id, isLive());
  world = waiting(TRACK); await later(15);
  t(`A8 ${id}: line and dot`, ["1 Change Not Live", ["Race Weekend"]], [secondLine(), dots()]);
}
JS
```

### B. Beside Save (P2 to P4, P15, UX 6.2)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/stale_save.js docs/qa_fixtures/settings_not_live.js - <<'JS' | node docs/qa_page.js
const mine = () => section("settings", [change("maxCarSlots", 24, 30)]);
const SAVES = [
  ["this tab differs", waiting(mine()), GOES_LIVE, true], ["this tab cannot be compared", cannotCompare("settings"), GOES_LIVE, true],
  ["it cannot be compared, and another tab differs", waiting(TRACK, cannotTell("settings")), GOES_LIVE, true],
  ["everything is live", isLive(), "Saved ✓", false], ["only another tab differs", waiting(TRACK), "Saved ✓", false],
  ["only another tab cannot be compared", cannotCompare("bop"), "Saved ✓", false],
  ["the server is stopped", isStopped(), LOADS, false],
  ["paused", isPaused(), TAKES_EFFECT, false], ["restarting", isPaused("restarting"), TAKES_EFFECT, false],
  ["Docker not reachable", noDocker(), TAKES_EFFECT, false], ["an answer without `live`", null, TAKES_EFFECT, false]];
for (const how of ["Form", "Advanced JSON"]) for (const [what, w, text, button] of SAVES) {
  await begin("settings", isLive());
  view("settings", how);
  inSave = w; if (w) world = w;
  await pressSave("settings");
  t(`B1 ${how}, ${what}`, [[text, button], "settings saved", "no dialog"], [note("settings"), toastText(), title()]);
}

// B2: Save Unconflicted Changes, with and without a conflict. The tab is drawn again.
const EV = () => waiting(TRACK);
for (const [what, w, conflict, text, button] of [
  ["the tab differs", EV(), true, PARTLY, true], ["everything is live", isLive(), true, "⚠ Partly Saved", false],
  ["the server is stopped", isStopped(), true, "⚠ Partly Saved", false], ["Docker not reachable", noDocker(), true, "⚠ Partly Saved", false],
  ["the tab differs, no conflict", EV(), false, GOES_LIVE, true], ["everything is live, no conflict", isLive(), false, "Saved ✓", false]]) {
  await fresh("event", EVENT);
  serve(w);
  type("event", "ambientTemp", "30");
  setCfg("event", conflict ? { ...EVENT, ambientTemp: 18, rain: 0.4 } : { ...EVENT, track: "spa" });
  if (conflict) type("event", "metaData", "");
  await pressSave("event"); await choose(UNCONFLICTED);
  t(`B2 ${what}`, [text, button], note("event"));
  if (!conflict) t(`B2 ${what}: the toast stays`, "Your changes were added to the newer settings", toastText());
}

// B3: after a save that did not work the texts are those of today, and the button is gone.
const refuse = (how) => { const f = fetch; fetch = async (to, o = {}) => (o.method === "PUT" ? how() : f(to, o)); };
for (const [what, how, text] of [
  ["refused values", () => json(422, { detail: { message: "Nothing was saved.", problems: [{ section: "settings", setting: "maxCarSlots", message: "no" }], count: 1 } }), "⚠ Not Saved"],
  ["a full disk", () => json(422, { detail: { message: "The disk is full, so settings.json could not be written.", disk: { unchanged: true, existed: true, advice: "Free some space on the server" } } }), "⚠ Not Saved"],
  ["a reply that cannot be read", () => garbled(), "⚠ Save Not Confirmed"], ["no answer", () => { throw FAILED; }, "⚠ Failed to fetch"]]) {
  await begin("settings", waiting(mine()));
  await pressSave("settings");
  t(`B3 ${what}: before`, [GOES_LIVE, true], note("settings"));
  refuse(how);
  await pressSave("settings");
  t(`B3 ${what}`, [text, false], note("settings"));
  if (asked()) await choose("Close");
  type("settings", "maxCarSlots", "20");
  t(`B3 ${what}: an edit leaves it`, text, beside("settings"));
}

// B4: when each lasting text goes (§5.3).
const edits = { "an edit in the form": () => type("settings", "maxCarSlots", "20"), "an edit in the text": () => { view("settings", "Advanced JSON"); rewrite("settings", (v) => { v.maxCarSlots = 21; }); } };
const LASTING = { "goes live": [() => waiting(mine()), GOES_LIVE, true], loads: [isStopped, LOADS, false], "takes effect": [noDocker, TAKES_EFFECT, false] };
for (const [which, what, happens, stays] of [
  ...["goes live", "loads", "takes effect"].flatMap((w) => Object.entries(edits).map(([name, how]) => [w, name, how, false])),
  ["goes live", "the tab is live: a restart, a restore or a change back", () => longAgo(isLive()), false],
  ["goes live", "only another tab is not live", () => longAgo(waiting(TRACK)), false],
  ["goes live", "a stop", () => longAgo(isStopped()), false],
  ["goes live", "nothing new", () => longAgo(waiting(mine())), true],
  ["goes live", "Docker cannot be reached", () => longAgo(noDocker()), true],
  ["goes live", "no answer", () => longAgo(FAILED), true],
  ["loads", "the server runs with it", () => longAgo(isLive()), false], ["loads", "the server runs without it", () => longAgo(waiting(mine())), false],
  ["loads", "still stopped", () => longAgo(isStopped()), true], ["loads", "Docker cannot be reached", () => longAgo(noDocker()), true],
  ["takes effect", "the server runs with it", () => longAgo(isLive()), false], ["takes effect", "the server runs without it", () => longAgo(waiting(mine())), true],
  ["takes effect", "a stop", () => longAgo(isStopped()), true]]) {
  const [w, text, button] = LASTING[which];
  await begin("settings", w());
  await pressSave("settings");
  t(`B4 "${text}": there first`, [text, button], note("settings"));
  await happens();
  t(`B4 "${text}" after ${what}`, stays ? [text, button] : ["", false], note("settings"));
}
// The same for a partly saved tab.
for (const [what, happens] of [["an edit", () => type("event", "rain", "0.7")], ["a restart elsewhere", () => longAgo(isLive())]]) {
  await fresh("event", EVENT); serve(EV()); type("event", "ambientTemp", "30"); type("event", "metaData", "");
  setCfg("event", { ...EVENT, ambientTemp: 18 }); await pressSave("event"); await choose(UNCONFLICTED);
  t(`B5 partly saved, before ${what}`, [PARTLY, true], note("event"));
  await happens();
  t(`B5 partly saved, after ${what}`, ["", false], note("event"));
}
// Another tab keeps its text.
await begin("settings", waiting(mine(), TRACK));
await pressSave("settings"); showTab("event"); await settle(); await pressSave("event");
type("event", "rain", "0.7");
t("B6 an edit takes only the text of its own tab away", [[GOES_LIVE, true], ["", false]], [note("settings"), note("event")]);

// B7: an answer from before the save arrives after it.
await begin("settings", isLive());
let give; world = new Promise((r) => { give = r; });
await later(6); // this question waits
world = waiting(mine());
await pressSave("settings");
t("B7 the save is on the block at once", "1 Change Not Live", secondLine());
give(isLive()); await settle();
t("B7 and stays, though an older answer says otherwise", ["1 Change Not Live", ["Server"], [GOES_LIVE, true]], [secondLine(), dots(), note("settings")]);
JS
```

### C. Restart Server, Restart, Start and Stop (P5, P6, UX-9, UX-10, UX-21)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/stale_save.js docs/qa_fixtures/settings_not_live.js - <<'JS' | node docs/qa_page.js
const BUTTONS = { "Restart Server": () => $(".sidebar .restart-btn"), Restart: () => document.querySelectorAll("#tab-dashboard button").find((b) => b.textContent === "Restart") };
const broken = section("event", [], { kind: "same", count: 0, broken: true, restore: false });
for (const [name, find] of Object.entries(BUTTONS)) {
  for (const [what, w] of [["changes wait", waiting(SLOTS, TRACK)], ["only a file that is not valid JSON", isLive(broken)]]) {
    await begin("dashboard", w);
    await press(find());
    t(`C1 ${name}, ${what}: the dialog, and nothing is sent`, [LIST, 0], [title(), restartsSent()]);
  }
  for (const [what, w] of [["nothing waits", isLive()], ["starting values not known", cannotCompare("event")], ["paused", isPaused()],
    ["Docker not reachable", noDocker()], ["stopped", isStopped()]]) {
    await begin("dashboard", w);
    await press(find());
    t(`C2 ${name}, ${what}: at once, as before`, ["no dialog", 1, "restart sent to game container"], [title(), restartsSent(), toastText()]);
  }
}
// C3: no answer. After 2 seconds it restarts; until then the answer counts.
await begin("event", waiting(SLOTS));
world = never;
await press(BUTTONS["Restart Server"]()); await wait(1700);
t("C3 1.7 seconds without an answer: nothing yet", 0, restartsSent());
await wait(600); await settle();
t("C3 2.3 seconds: it restarts", ["no dialog", 1], [title(), restartsSent()]);
await begin("event", waiting(SLOTS));
let give; world = new Promise((r) => { give = r; });
await press(BUTTONS["Restart Server"]()); await wait(1500); give(waiting(SLOTS)); await settle(); await wait(900); await settle();
t("C3 an answer after 1.5 seconds: the dialog, and no restart later", [LIST, 0], [title(), restartsSent()]);

// C4: two quick clicks.
for (const [what, w, want] of [["changes wait", waiting(SLOTS), [1, 0]], ["nothing waits", isLive(), [0, 1]]]) {
  await begin("event", w);
  const b = BUTTONS["Restart Server"](); b.click(); b.click(); await settle();
  t(`C4 two clicks, ${what}: dialogs, restarts`, want, [document.querySelectorAll("dialog").length, restartsSent()]);
}
// C5: without a session: the sign-in page, as today.
await begin("event", waiting(SLOTS));
world = 401; outcome["/api/docker"] = () => json(401, { detail: "Not authenticated" });
await press(BUTTONS["Restart Server"]());
t("C5 signed out", ["/login", "no dialog"], [window.location.href, title()]);
window.location.href = "/";

// C6: Start and Stop never ask, and need no answer about the settings first.
for (const action of ["Start", "Stop"]) {
  await begin("dashboard", waiting(SLOTS));
  world = never;
  await press(document.querySelectorAll("#tab-dashboard button").find((b) => b.textContent === action));
  t(`C6 ${action}: sent at once`, ["no dialog", [["/api/docker", { action: action.toLowerCase() }]]], [title(), posted]);
  t(`C6 ${action}: what was known is dropped`, ["Checking Settings…", []], [secondLine(), dots()]);
}

// C7: all ways to the dialog.
for (const [what, open] of [["the block", pressBlock], ["Review and Restart", async () => { await pressSave("settings"); await press(review("settings")); }],
  ["Restart Server", () => press(BUTTONS["Restart Server"]())]]) {
  await begin("settings", waiting(SLOTS));
  await open();
  t(`C7 ${what}`, [LIST, 0], [title(), restartsSent()]);
  await choose("Close");
  t(`C7 ${what}: Close closes it`, "no dialog", title());
}
JS
```

### D. The list (P7, P8, UX 6.3)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/stale_save.js docs/qa_fixtures/settings_not_live.js - <<'JS' | node docs/qa_page.js
const cars = (n, nationality) => Array.from({ length: n }, (_, i) => ({ raceNumber: i + 1, drivers: [{ lastName: "Doe", nationality: i === 1 ? nationality : 2 }] }));
await begin("results", waiting(
  // in the order of the files, not in that of the tabs
  section("configuration", [change("udpPort", 9500, 9600)]),
  section("settings", [change("maxCarSlots", 24, 30), hidden("password"), change("isRaceLocked", 1, 0), change("carGroup", null, "GT3"), change("customKey", "a", "b")]),
  section("event", [change("track", "monza", "spa"), change("sessions", [{ dayOfWeekend: 2, hourOfDay: 10 }], [{ dayOfWeekend: 3, hourOfDay: 10 }, { sessionType: "R" }])]),
  section("eventRules", [change("isRefuellingAllowedInRace", 1, true)]),
  section("entrylist", [change("entries", cars(3, 2), cars(3, 14))])));
await pressBlock();
const shownRows = table();
t("D1 heading and first text", [LIST, INTRO], said().slice(0, 2));
t("D1 columns", HEAD, shownRows[0]);
t("D1 Server: labels, On and Off, a password, a setting that was missing, one without a label",
  [["Server [Restore Section]"], ["Max Car Slots", "24", "30"], ["Join Password", "Changed (not shown)"], ["Lock Race Settings", "On", "Off"], ["Car Group", "—", "GT3"], ["customKey", "A", "B"]], shownRows.slice(1, 7));
t("D1 then Network, in the order of the tabs", [["Network [Restore Section]"], ["UDP Port", "9500", "9600"]], shownRows.slice(7, 9));
t("D1 Race Weekend: texts of the lists, and rows", [["Race Weekend [Restore Section]"], ["Track", "Monza", "Spa"], ["Session 1 › Day", "Saturday", "Sunday"]], shownRows.slice(9, 12));
t("D1 a session that was added", ["Session 2", "—"], shownRows[12]?.slice(0, 2));
t("D1 Race Rules: 1 and true are not the same", [["Race Rules [Restore Section]"], ["Refuelling Allowed", "1", "true"]], shownRows.slice(13, 15));
t("D1 Entry List", [["Entry List [Restore Section]"], ["Entry 2 › Driver 1 › Nationality", "Germany", "Argentina"]], shownRows.slice(15));
t("D1 buttons", [...Array(5).fill("Restore Section"), "Restart and Apply", "Restore Running Settings", "Close"], names());
t("D1 each Restore Section is read with its tab", ["Server", "Network", "Race Weekend", "Race Rules", "Entry List"].map((x) => `Restore Section: ${x}`),
  (asked()?.querySelectorAll("table button") ?? []).map((b) => b.getAttribute("aria-label")));
t("D1 real column headings", ["col", "col", "col"], (asked()?.querySelectorAll("thead th") ?? []).map((h) => h.getAttribute("scope")));

// D2: the notes. `kind` and the rest as the app answers them (design 4.2).
const one = (name, more) => section(name, [], { count: 1, ...more });
const NOTES = [
  ["edited outside, old values unknown", one("event", { restore: false, values: false, by_app: false }), "Edited outside the app. Previous values unknown, so this section can't be restored.", false],
  ["changed in the app, old values unknown", one("event", { restore: false, values: false }), "Previous values unknown, so this section can't be restored.", false],
  ["cannot be compared", cannotTell("event"), "The app cannot tell whether this section changed.", false],
  ["new", one("event", { kind: "new", restore: false }), "This file did not exist when the server started, so there is nothing to restore.", false],
  ["deleted", one("event", { kind: "deleted" }), "event.json was deleted since the server started.", true],
  ["not valid JSON", one("event", { broken: true }), "⚠ event.json is not valid JSON. The server may replace it with defaults when it starts. Repair it in Race Weekend, or restore this section.", true],
  ["not valid JSON since the start", section("event", [], { kind: "same", broken: true, restore: false }), "⚠ event.json is not valid JSON. The server may replace it with defaults when it starts. Repair it in Race Weekend.", false],
];
for (const [what, x, text, restore] of NOTES) {
  await begin("results", waiting(SLOTS, x));
  await pressBlock();
  t(`D2 ${what}`, [[`Race Weekend${restore ? " [Restore Section]" : ""}`], [text]], table().slice(3));
}
await begin("results", waiting(one("event", { kind: "new", restore: false })));
await pressBlock();
t("D2 nothing can be restored: no button for it", ["Restart and Apply", "Close"], names());

// D3: 50 rows for each section.
for (const [n, more] of [[50, []], [51, [["…and 1 more"]]], [62, [["…and 12 more"]]]]) {
  await begin("results", changes(n)); await pressBlock();
  t(`D3 ${n} rows`, [50, more], [table().filter((r) => r.length === 3).length - 1, table().slice(52)]);
}

// D4: the drivers, and a driver who joins while the dialog is open.
for (const clients of [0, 1, 2, null]) {
  await begin("event", withClients(waiting(SLOTS), clients)); await pressBlock();
  t(`D4 drivers: ${clients ?? "not known"}`, [DRIVERS[clients ?? "unknown"]], said().slice(2));
}
await begin("event", withClients(waiting(SLOTS), 0)); await pressBlock();
await now(withClients(waiting(SLOTS), 1));
t("D5 a driver joins", DRIVERS[1], said()[2]);
await now(withClients(waiting(SLOTS), 2));
t("D5 and another one", DRIVERS[2], said()[2]);
await longAgo(FAILED);
t("D5 a number older than 15 seconds is not used", DRIVERS.unknown, said()[2]);
t("D5 meanwhile the list has not changed", ["Max Car Slots", "24", "30"], table()[2]);

// D6: unsaved edits.
await begin("event", waiting(SLOTS));
type("event", "ambientTemp", "31"); await pressBlock();
t("D6 one tab", "⚠ Unsaved changes in Race Weekend are not included. Save them first if they should go live.", said()[3]);
await choose("Close"); showTab("assistRules"); await settle(); type("assistRules", "stabilityControlLevelMax", "44"); await pressBlock();
t("D6 two tabs", "⚠ Unsaved changes in Race Weekend, Assists are not included. Save them first if they should go live.", said()[3]);

// D7: why there is no list.
const REACH = "ACC Manager cannot reach the game container, so it does not know which settings the server is using. The reason is on the Dashboard under Game container.";
const isWord = (word) => `The game container is ${word}, so the app cannot tell which settings the server is using.`;
const NOBODY = "ACC Manager does not answer, or you are signed out, so the settings cannot be compared.";
for (const [what, w, texts, buttons] of [
  ["Docker", noDocker(), [REACH, NEXT_TIME], ["Close"]], ["paused", isPaused(), [isWord("paused"), NEXT_TIME], ["Close"]],
  ["restarting", isPaused("restarting"), [isWord("restarting"), NEXT_TIME], ["Close"]], ["signed out", 401, [NOBODY], ["Close"]], ["no answer", FAILED, [NOBODY], ["Close"]],
  ["starting values", withClients(cannotCompare("event"), 2),
    ["The app cannot tell which settings the server started with, so it cannot list what changed. A restart makes all saved settings live.", DRIVERS[2]], ["Restart and Apply", "Close"]]]) {
  await begin("event", isLive()); await longAgo(w);
  await pressBlock();
  t(`D7 ${what}`, [[CANNOT, ...texts], buttons], [said(), names()]);
  if (what === "starting values") { await choose("Restart and Apply"); t("D7 Restart and Apply is sent from here too", 1, restartsSent()); }
}

// D8: text from files is shown as text.
await begin("event", waiting(section("settings", [change("<img src=x>", "<b>old</b>", "<script>new</script>")])));
await pressBlock();
t("D8 no elements from settings", [0, ["<img src=x>", "<B>Old</B>", "<Script>New</Script>"]], [asked()?.querySelectorAll("img").length ?? "no dialog", table()[2]]);
JS
```

### E. Restart and restore, with every result (P9 to P11, UX 6.3)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/stale_save.js docs/qa_fixtures/settings_not_live.js - <<'JS' | node docs/qa_page.js
const RESTART = "/api/running/restart", RESTORE = "/api/running/restore";
const CHECK = "Your settings are saved. Check the server status on the Dashboard before you try again.";
const outdated = (reason) => () => json(409, { detail: { message: "QA", outdated: reason } });
const openList = async (w, tab = "event") => { await begin(tab, w); await pressBlock(); };
const both = () => waiting(SLOTS, TRACK);

// E1: what a restart sends, and what the page shows when it worked.
let w = both(); await openList(w);
outcome[RESTART] = () => { world = never; return json(200, { ok: true, action: "restart" }); };
await choose("Restart and Apply");
t("E1 the request names the list", [[RESTART, { seen: w.settings.seen }]], posted);
t("E1 closed, with a green message", ["no dialog", "The server is restarting with the saved settings.", true], [title(), toastText(), $("#toast").classList.contains("ok")]);
t("E1 the old line is gone at once", ["Checking Settings…", []], [secondLine(), dots()]);
await longAgo(isLive());
t("E1 then what is true", "Saved Settings Are Live", secondLine());

// E2: a restart that was not confirmed.
for (const [what, how, reason, more] of [
  ["Docker refuses", () => json(200, { ok: false, error: "container “game” not found" }), "container “game” not found", ""],
  ["no answer", () => { throw FAILED; }, "Failed to fetch", ""], ["a reply that cannot be read", () => garbled(), REASON, " Another restart disconnects anyone connected."]]) {
  await openList(both()); outcome[RESTART] = how; toast("");
  await choose("Restart and Apply");
  t(`E2 ${what}`, [["Restart not confirmed", `The restart was not confirmed: ${reason}.`, CHECK + more], ["Close"], ""], [said(), names(), toastText()]);
  t(`E2 ${what}: the cause is an alert`, 1, asked()?.querySelectorAll('[role="alert"]').length ?? "no dialog");
}

// E3: while it runs.
for (const [button, path, doing] of [["Restart and Apply", RESTART, "Restarting…"], ["Restore", RESTORE, "Restoring…"]]) {
  await openList(both());
  if (path === RESTORE) await choose("Restore Running Settings");
  let end; const until = new Promise((r) => { end = r; });
  outcome[path] = async () => { await until; return json(500, { detail: "QA" }); };
  await choose(button);
  t(`E3 ${doing} all buttons off`, [true, true], [said().includes(doing), (asked()?.querySelectorAll("button") ?? []).every((b) => b.disabled)]);
  const before = title();
  for (let i = 0; i < 3; i++) await escape();
  t(`E3 ${doing} Escape does nothing`, [before, 1], [title(), document.querySelectorAll("dialog").length]);
  await choose(button);
  t(`E3 ${doing} nothing is sent twice`, 1, posted.length);
  end(); await settle();
}

// E4, E5: the list is no longer true. For a restart and a restore.
for (const [path, act] of [[RESTART, async () => choose("Restart and Apply")], [RESTORE, async () => { await choose("Restore Running Settings"); await choose("Restore"); }]]) {
  await openList(both()); outcome[path] = () => { world = waiting(TRACK); return outdated("changed")(); };
  await act();
  t(`E4 ${path}, changed: the new list, with a first line`, [[LIST, AGAIN, INTRO], ["Race Weekend [Restore Section]"], 3], [said().slice(0, 3), table()[1], table().length]);
  await openList(both()); outcome[path] = outdated("stopped");
  await act();
  t(`E5 ${path}, stopped`, [["Server not running", "The server stopped while this list was open. Nothing was restarted. Your saved settings load when it starts."], ["Close"]], [said(), names()]);
  await openList(both()); outcome[path] = () => { world = isLive(); return outdated("changed")(); }; toast("");
  await act();
  t(`E4 ${path}, meanwhile everything is live`, ["no dialog", "The settings changed while this list was open. Nothing was restarted or restored."], [title(), toastText()]);
}

// E6: the question before a restore.
const GO_BACK = "These saved settings go back to what the server is running with. The server is not restarted.";
await openList(both());
await press(asked()?.querySelectorAll("table button")[0]);
t("E6 one section", [["Restore Server?", GO_BACK, "A copy of the saved file is kept in cfg-backups."], ["Restore", "Cancel"]], [said(), names()]);
t("E6 its table is the other way round", [["Setting", "Saved", "Back To"], ["Server"], ["Max Car Slots", "30", "24"]], table());
await choose("Cancel");
t("E6 Cancel goes back to the list", LIST, title());
await choose("Restore Running Settings");
t("E6 all", ["Restore Running Settings?", GO_BACK, "Copies of the saved files are kept in cfg-backups."], said());
await escape();
t("E6 Escape goes back to the list", LIST, title());
await escape();
t("E6 Escape in the list closes it, and nothing was sent", ["no dialog", []], [title(), posted]);
await openList(waiting(section("settings", [hidden("adminPassword")]))); await choose("Restore Running Settings");
t("E6 a password", ["Admin Password", "Changed (not shown)"], table()[2]);
await openList(waiting(SLOTS, section("event", [], { count: 1, restore: false, values: false, by_app: false }), cannotTell("bop"), section("assistRules", [], { kind: "new", count: 1, restore: false })));
await choose("Restore Running Settings");
t("E6 sections that stay", ["Not restored: Race Weekend, Balance of Performance. Their previous values are unknown.", "Not restored: Assists. These files did not exist when the server started."], said().filter((x) => x.startsWith("Not")));
await openList(waiting(section("event", [], { kind: "deleted", count: 1 }))); await choose("Restore Running Settings");
t("E6 a deleted file leaves no copy", [false], [said().some((x) => x.includes("cfg-backups"))]);

// E7, E8: a restore that worked.
w = both(); await openList(w, "settings");
outcome[RESTORE] = () => { world = waiting(TRACK); return json(200, { restored: ["settings"], live: statusOf(world) }); };
let from = requests.length;
await press(asked()?.querySelectorAll("table button")[0]); await choose("Restore");
t("E7 the request names the list and the section", [[RESTORE, { seen: w.settings.seen, sections: ["settings"] }]], posted);
t("E7 others still wait: the list without it, and what was done", [LIST, ["Race Weekend [Restore Section]"], "Running settings restored: Server"], [title(), table()[1], said().at(-1)]);
t("E7 the tab loads again", true, requests.slice(from).includes("GET /api/config/settings"));
t("E7 the server is not touched", 0, restartsSent());
await openList(both()); outcome[RESTORE] = () => { world = isLive(); return json(200, { restored: ["settings", "event"], live: statusOf(world) }); };
await choose("Restore Running Settings"); await choose("Restore");
t("E8 nothing waits any more: closed, with a message in the order of the tabs", ["no dialog", "Running settings restored: Server, Race Weekend", "Saved Settings Are Live"], [title(), toastText(), secondLine()]);

// E9: edits in the restored tab and in another one.
await begin("event", both()); type("event", "ambientTemp", "31"); showTab("assistRules"); await settle(); type("assistRules", "stabilityControlLevelMax", "44");
await pressBlock();
await press(asked()?.querySelectorAll("table button")[1]);
t("E9 only the edits that will be lost are named", ["⚠ Unsaved changes in Race Weekend will be lost."], warned());
outcome[RESTORE] = () => { world = waiting(SLOTS); return json(200, { restored: ["event"], live: statusOf(world) }); };
await choose("Restore"); await choose("Close");
t("E9 the other tab keeps its edit, the restored one does not", ["44", ["Assists"]], [field("assistRules", "stabilityControlLevelMax").value, unsavedTabs()]);
showTab("event"); await settle();
t("E9 the restored tab shows the file", String(cfg("event").ambientTemp), field("event", "ambientTemp").value);

// E10, E11: a restore that failed. Below 500 nothing has changed, so all edits stay.
const FULL = "The disk is full, so event.json could not be written", ADVICE = "Free some space on the server";
const disk = (more) => ({ existed: true, advice: ADVICE, ...more });
const RESULTS = [
  ["the disk refuses, nothing changed", () => json(422, { detail: { message: `${FULL}.`, disk: disk({ unchanged: true }) } }), false,
    ["Not restored", `${FULL}. No changes were made.`, `${ADVICE}, then restore again.`]],
  ["a reply that cannot be read", () => garbled(), true,
    ["Restore not confirmed", `${REASON}, so it is not known whether the running settings were restored.`, "Open the list again to check. If a change is still there, it was not restored."]],
  ["no answer", () => { throw FAILED; }, true,
    ["Restore not confirmed", "Failed to fetch. It is not known whether the running settings were restored.", "Open the list again to check. If a change is still there, it was not restored."]]];
for (const [what, how, reloads, texts] of RESULTS) {
  await begin("event", both()); type("event", "ambientTemp", "31"); await pressBlock(); outcome[RESTORE] = how; toast("");
  await choose("Restore Running Settings"); await choose("Restore");
  t(`E10 ${what}`, [texts, ["Close"], ""], [said(), names(), toastText()]);
  t(`E10 ${what}: the edit ${reloads ? "goes, because the tab loads again" : "stays"}`, reloads ? [] : ["Race Weekend"], unsavedTabs());
}
await begin("event", both()); await pressBlock();
outcome[RESTORE] = () => json(500, { detail: { message: `${FULL}, and not all old files could be put back.`, disk: disk({ unchanged: false, sections: { settings: "changed", event: "unchanged", bop: "unknown" } }) } });
from = requests.length;
await choose("Restore Running Settings"); await choose("Restore");
const lines = (asked()?.querySelectorAll("li") ?? []).map((x) => x.textContent), texts = said().filter((x) => !lines.includes(x));
t("E11 partly", ["Only partly restored", `${FULL}, and not all old files could be put back.`, "⚠ Do not restart the server yet. It would start with a mix of old and new settings.",
  `${ADVICE}, then restore again. The old files are in cfg-backups.`], texts);
t("E11 one line for each section, each with its own state", [["Server", "Race Weekend", "Balance of Performance"], 3], [lines.map((x) => x.split(":")[0]), new Set(lines.map((x) => x.split(":")[1])).size]);
t("E11 the tab loads again", true, requests.slice(from).includes("GET /api/config/event"));
JS
```

### F. With the app itself, from the save to the restore

It takes about two minutes, because the app needs up to fifteen seconds after each start of the game server.

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/stale_save.js docs/qa_fixtures/settings_not_live.js - <<'JS' | node docs/qa_page.js
const answers = [];
const listen = () => { fetch = async (to, o = {}) => { const r = await realFetch(to, o); if (/live\/|running/.test(to)) answers.push(await r.clone().text()); return r; }; };
const raw = (name) => readFile(`.qa/data/cfg/${name}.json`);
/* What the block says, as soon as it is this or after so many seconds. The app itself looks every 5 seconds. */
async function follows(want, seconds = 14) {
  for (let i = 0; i < seconds * 2 && secondLine() !== want; i++) { await wait(500); await later(5); }
  return secondLine();
}
const again = async (tab) => { await fresh(tab); listen(); };
const dockerLog = () => { try { return readFile(".qa/docker.log").split("\n").filter((l) => l.includes("POST")).length; } catch { return 0; } };

await again("settings"); await later(6);
t("F1 a server that ran before the app: it does not guess", "Can't Compare Settings", secondLine());
await pressSave("settings");
t("F1 so a save says that it goes live with a restart", [GOES_LIVE, true], note("settings"));
t("F2 after a restart that the app has seen, it knows", "live", knownStart());
t("F2 and the page says so", "Saved Settings Are Live", await follows("Saved Settings Are Live"));

const before = raw("settings"), slots = cfg("settings").maxCarSlots, track = cfg("event").track;
await again("settings");
type("settings", "maxCarSlots", "9"); type("settings", "adminPassword", "SECRET-new-admin"); await pressSave("settings");
t("F3 a save, and block and dot at once", [[GOES_LIVE, true], "2 Changes Not Live", ["Server"]], [note("settings"), secondLine(), dots()]);
await press(review("settings"));
t("F3 the list", [HEAD, ["Server [Restore Section]"], ["Admin Password", "Changed (not shown)"], ["Max Car Slots", String(slots), "9"]], [...table().slice(0, 2), ...table().slice(2).sort()]);
let sent = dockerLog();
await choose("Restore Running Settings"); await choose("Restore");
t("F4 restored byte for byte", true, raw("settings") === before);
t("F4 the replaced file is in cfg-backups", 9, JSON.parse(backupsOf("settings").at(-1)).maxCarSlots);
t("F4 closed, live, and the tab shows it", ["no dialog", "Saved Settings Are Live", String(slots), ["", false]], [title(), secondLine(), field("settings", "maxCarSlots")?.value, note("settings")]);
t("F4 Docker was not asked for anything", 0, dockerLog() - sent);
type("settings", "maxCarSlots", "9"); await pressSave("settings");
type("settings", "maxCarSlots", String(slots)); await pressSave("settings");
t("F5 changed back by hand: Saved ✓", [["Saved ✓", false], "Saved Settings Are Live"], [note("settings"), secondLine()]);

setCfg("event", { ...cfg("event"), track: "zolder" });
t("F6 an edit outside the app", ["1 Change Not Live", ["Race Weekend"]], [await follows("1 Change Not Live"), dots()]);
await pressBlock();
t("F6 with its old value", ["Track", prettyName(track), "Zolder"], table()[2]);
await choose("Restart and Apply");
t("F6 Restart and Apply sends one restart", [1, "The server is restarting with the saved settings."], [dockerLog() - sent, toastText()]);
t("F6 and the settings are live", "Saved Settings Are Live", await follows("Saved Settings Are Live"));

t("F7 ready", "live", knownStart());
await again("event"); setCfg("event", "{ broken LIVE-text");
t("F7 a file that is not valid JSON", ["1 Change Not Live", ["Race Weekend"]], [await follows("1 Change Not Live"), dots()]);
await press($(".sidebar .restart-btn"));
t("F7 Restart Server warns", "⚠ event.json is not valid JSON. The server may replace it with defaults when it starts. Repair it in Race Weekend, or restore this section.", table()[2]?.[0]);
await press(asked()?.querySelectorAll("table button")[0]); await choose("Restore");
t("F7 Restore Section repairs it", "zolder", (() => { try { return cfg("event").track; } catch { return "still broken"; } })());

await again("settings"); type("settings", "maxCarSlots", "9"); await pressSave("settings");
game("restart");
t("F9 a restart outside the app", "Saved Settings Are Live", await follows("Saved Settings Are Live"));
t("F9 the text beside Save goes with it", ["", false], note("settings"));
t("F9 ready", "live", knownStart());
await again("settings"); type("settings", "maxCarSlots", "8"); await pressSave("settings");
game("begin");
t("F10 the game starts again inside its container: the app no longer knows", "Can't Compare Settings", await follows("Can't Compare Settings"));
game("status", "exited");
t("F11 the server stops", "Saved Settings Load on Start", await follows("Saved Settings Load on Start"));
await pressSave("settings");
t("F11 a save says so", [LOADS, false], note("settings"));
t("F8 the answers were seen, and none has a password", [true, []], [answers.length > 10, answers.filter((x) => /SECRET-|LIVE-(join|admin|spec)-pw|LIVE-text/.test(x)).map((x) => x.slice(0, 80))]);
JS
t "F8 nor has a log" "" "$(cat .qa/data/log/manager.log .qa/app-output.log | grep -oE 'SECRET-[a-z-]*|LIVE-(join|admin|spec)-pw|LIVE-text' | head -1)"
t "F8 the manager log has a line for each restore" "restored running settings — settings, restored running settings — event" \
  "$(grep -o 'restored running settings.*' .qa/data/log/manager.log | paste -sd, - | sed 's/,/, /g')"
t "F12 only the app's user may read the record" "-rw-------" "$(ls -l .qa/data/running-settings.json 2>/dev/null | cut -c1-10)"
```

### G. When something fails: what else still works (§6.3)

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
works() {  # ID: every page still has its data, and a save works
  for path in live live/status live/drivers running presets config/bop; do t "$1 GET /api/$path" 200 "$(code $U/api/$path)"; done
  cat docs/qa_fixtures/stale_save.js docs/qa_fixtures/settings_not_live.js - <<JS | node docs/qa_page.js
await fresh("bop"); await pressSave("bop");
t("$1 a save", [true, 0], [beside("bop").startsWith("Saved"), document.querySelectorAll("dialog").length]);
JS
}
state() { q $U/api/running | python3 -c 'import json, sys; s = json.load(sys.stdin).get("settings", {}); print(s.get("state"), s.get("why"))'; }
for mode in none missing; do
  python3 docs/qa_server.py docker $mode > /dev/null
  t "G1 Docker $mode" "unknown docker" "$(state)"
  works "G1 Docker $mode:"
done
python3 docs/qa_server.py docker hang > /dev/null
works "G1 Docker hang:"
python3 docs/qa_server.py docker ok > /dev/null
python3 docs/qa_server.py known > /dev/null
rm -f .qa/data/running-settings.json
t "G2 the record is deleted while the app runs" "live None" "$(state)"
works "G2 without the record:"
python3 docs/qa_server.py stop > /dev/null; printf '{"format": 1, "seen": LIVE-cut' > .qa/data/running-settings.json
python3 docs/qa_server.py start > /dev/null; . .qa/env.sh
t "G3 the app starts with a damaged record, and does not guess" "unknown start" "$(state)"
works "G3 with a damaged record:"
t "G3 its content is not in the container log" 0 "$(grep -c 'LIVE-cut' .qa/app-output.log)"
python3 docs/qa_server.py known > /dev/null
# A restart that takes 20 seconds, and one that takes longer than the app waits
restart() {
  seen=$(q $U/api/running | python3 -c 'import json, sys; print(json.load(sys.stdin).get("settings", {}).get("seen", ""))')
  q -X POST -H 'Content-Type: application/json' -d "{\"seen\": \"$seen\"}" $U/api/running/restart | python3 -c 'import json, sys; r = json.load(sys.stdin); print(r.get("ok"), bool(r.get("error")))'
}
python3 docs/qa_server.py docker slow-ok > /dev/null
t "G5 a restart that takes 20 seconds" "True False" "$(restart)"
python3 docs/qa_server.py docker slow > /dev/null
t "G5 a restart that takes longer than 45 seconds is not reported as done" "False True" "$(restart)"
python3 docs/qa_server.py docker ok > /dev/null
works "G5 after a slow restart:"
rm -r .qa/data/cfg
sleep 6
t "G4 without the folder cfg it says something, but not live" "" "$(state | grep -E '^(live|None)')"
works "G4 without the folder cfg:"
```

## 4. Browser tests

Only what the command line cannot show. A script does the steps, in [settings_not_live.py](qa_steps/settings_not_live.py); do not repeat them by hand. After a failure, run that step alone (`python3 docs/qa_browser.py settings_not_live W3`) and look at `.qa/shots/FAIL-W3.png`.

| Step | What it measures |
| --- | --- |
| W1 | The block in every state at 1280, 760, 375 and 320 px: both lights and both texts start at the same place, 54 px high, nothing cut or sideways (UX-26 to UX-29) |
| W2 | The phone header: three rows, Restart Server in the first |
| W3 | The dialog at 1280, 760, 375 and 320 px, with 51 rows: the list scrolls in its frame. On desktop, warning and buttons stay in view; on a phone the end can be reached |
| W4 | Focus and Tab order in the list and in the question; Escape; Enter on the first focus changes nothing |
| W5 | Where the focus goes afterwards: block, Restart Server, Save |
| W6 | After a restore opened from the save message, the focus is on the Save button of the reloaded tab. The same after a restart |
| W7 | The block changes while it has the focus |
| W8 | A real double click on Restart Server, Restart and Apply, and Restore |
| W9 | A save with the keyboard: focus on Save, Tab leads to Review and Restart, which nothing pushes out of view at 320 px |

### M. In a real browser

```sh
python3 docs/qa_server.py reset "" && python3 docs/qa_browser.py settings_not_live
```

Look at these pictures in `.qa/shots/`, and at no others unless a check failed:

| Picture | Expected |
| --- | --- |
| `W1-1280-waiting.png` | UX 3.1: the block at the bottom of the sidebar, as wide as Restart Server below it, with an amber border, text and arrow. Amber dots at the right of Server and Race Weekend |
| `W2-375.png` | UX 3.1: title and Restart Server, then the block at full width, then the tabs |
| `W3-1280.png`, `W3-320.png` | UX 3.2: the saved value stands out, the running one is not crossed out. On the phone the name is above "Running 24" and "Saved 30", and the buttons are stacked |
| `W9-320.png` | The text beside Save wraps, and Review and Restart is easy to tap |

By hand, because a script does not hear it: read the page with a screen reader, if there is one. The block is read as one, "Server Running, 3 Changes Not Live", and nothing is read when it changes by itself. A save reads its text. Without a screen reader: NOT RUN.

## 5. What must not change (UX 8), and which check proves what

| UX | Checks | UX | Checks |
| --- | --- | --- | --- |
| UX-1 to UX-4 | `test_running.py`: `WhatIsLive`, `Differences`; F1, F2 | UX-17 | `test_running.py`: `RestoreAndRestart`; E10, E11 |
| UX-5, UX-6 | A1, A2, A8, B7, E1, F3 to F9 | UX-18 | E7, E9, E10 |
| UX-7, UX-8 | B1 to B6 | UX-19 | `test_running.py`; D2, E6 |
| UX-9, UX-10, UX-21 | C1 to C4, C7, F7 | UX-20 | E2, E10 |
| UX-11 | D1 to D3, F3 | UX-22 | E3, W3 to W9 |
| UX-12 | `test_running.py`: `Passwords`; D1, E6, F8 | UX-23 | A7, `test_running.py`: `TheLoop`, `TheRecord` |
| UX-13 | D4, D5 | UX-24 | The table below |
| UX-14, UX-15 | `test_running.py`: `RestoreAndRestart`; E4, E5 | UX-25 | A1; `connected-drivers` A, B |
| UX-16 | `test_running.py`; F4 | UX-26 to UX-29 | W1, W2 |

Older behaviour that the design calls "at risk" (§6.4):

| Must not change | Checks |
| --- | --- |
| R1, R2, R7, R8 | B1, B3; `stale-save` K, L; `safe-config-writes` A and W1; `untrue-replies` B |
| R11, R13 | C2, C6; `connected-drivers` W13 |
| R15, R16 | A5, A7; `connected-drivers` B, C, D |
| R17, R18 | E9; `tab-switch-typing`; `apply-dialog` |
| R19, R20 | `test_safe_config_writes.py`; `test_running.py`: `RestoreAndRestart` |
| R22, R24, R25, R26 | `test_running.py`: `Passwords`, `TheRecord`; D8; E3, W4, W8 |
| R14, R27, changed on purpose | A1, W2 |

## 6. What this plan cannot cover

- What the real game server does: whether it changes files in `cfg/` at its start, when it writes `cfg/current/`, and whether it writes `configuration.txt` or `settings.txt` there again while it runs (§6.6).
- A real Docker, another computer's Docker, and a real network share. The Python tests only imitate their clocks.
- A computer that sleeps. The tests only move the clock of the app or the page.
- Other browsers than Chrome, a real phone, and what a screen reader says.

## 7. Report

Report in your reply: the commit tested, PASS / FAIL / NOT RUN per ID, steps and evidence for each failure, and a verdict. Put longer notes in `.claude/run/qa.md`, because `clean` deletes `.qa/`. Do not record results in this plan. Blockers are: "Saved Settings Are Live" while they are not, a password in an answer, message or log, a restart that no click asked for, a restore that writes something else than the server started with, and an edit lost without a warning.
