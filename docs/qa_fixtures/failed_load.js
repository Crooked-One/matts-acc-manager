/* Checks for docs/failed-load-test-plan.md (issue #18). Run on freshly seeded data:
   node docs/qa_page.js < docs/qa_fixtures/failed_load.js

   A failure is imitated in the page: fetch() gives its own answer for one request. */
const realFetch = fetch;
const body = (tab) => document.querySelector("#body-" + tab);
/* Answer GET (or another method) of `path` with this status and body, without the server. */
function answer(path, status, sent, method = "GET") {
  fetch = async (to, opts = {}) => (to === path && (opts.method || "GET") === method
    ? { status, ok: status < 300, json: async () => JSON.parse(sent) } : realFetch(to, opts));
}
const recover = () => { fetch = realFetch; offline = false; };
const get = (name) => "/api/config/" + name;

const buttons = (tab) => body(tab).querySelectorAll("button").map((b) => b.textContent);
const fields = (tab) => ["input", "select", "textarea"].reduce((n, f) => n + body(tab).querySelectorAll(f).length, 0);
/* The tab shows the message, the reason and "Try Again", and nothing else. Nothing is cached. */
function failedView(id, tab, reason) {
  t(`${id} message and reason`, `Could not load this file${reason}Try Again`, body(tab).textContent);
  t(`${id} only Try Again, no fields`, [["Try Again"], 0], [buttons(tab), fields(tab)]);
  t(`${id} nothing cached`, false, tab in loadedData);
}
/* The tab shows the form with its Save button. */
const formView = (id, tab) => t(`${id} form with Save`, [true, true, false],
  [buttons(tab).includes("💾 Save"), fields(tab) > 0, body(tab).textContent.includes("Could not load")]);
/* Press Save if the tab has one, then compare the file. */
async function fileKept(id, tab, was) {
  body(tab).querySelector(".save-bar button")?.click();
  await settle();
  dialog();
  t(`${id} live file unchanged`, [], diff(was, cfg(tab)));
  setCfg(tab, was);
}
async function tryAgain(id, tab) {
  const b = body(tab).querySelectorAll("button").find((x) => x.textContent === "Try Again");
  if (!b) return t(`${id} Try Again`, "a button", "no such button");
  b.click();
  await settle();
}
/* Leave the tab and come back, without reloading the page. The file must be asked for again. */
async function reopen(id, tab) {
  const loads = () => requests.filter((r) => r === "GET " + get(tab)).length;
  const before = loads();
  showTab("dashboard");
  showTab(tab);
  await settle();
  t(`${id} loaded again`, 1, loads() - before);
  formView(id, tab);
}

const TABS = ["eventRules", "entrylist", "bop"];
let was;

// A1: a server error. A2: then Try Again, and saving works.
for (const tab of TABS) {
  was = cfg(tab);
  answer(get(tab), 500, '{"detail":"Disk error"}');
  await open(tab);
  failedView(`A1 ${tab}:`, tab, "Disk error");
  recover();
  await tryAgain(`A2 ${tab}:`, tab);
  formView(`A2 ${tab}:`, tab);
  // The form may add settings the file lacks; none of its own may change.
  t(`A2 ${tab}: saved with the real values`, ["saved ✓", []],
    [body(tab).querySelector(".save-bar") ? await save(tab) : "no Save", diff(was, cfg(tab)).filter((d) => !d.includes(": undefined -> "))]);
  setCfg(tab, was);

  answer(get(tab), 500, '{"detail":"Disk error"}');
  await open(tab);
  await fileKept(`A1 ${tab}:`, tab, was);
  recover();
}

// A3: opening the tab again loads the file again.
for (const tab of TABS) {
  answer(get(tab), 500, '{"detail":"Disk error"}');
  await open(tab);
  recover();
  await reopen(`A3 ${tab}: reopened,`, tab);
}

// A4: no network. A5: a good status with a body that is not JSON. A6: an error status with one.
for (const [id, tab, reason, fail] of [
  ["A4 network failure:", "bop", "Failed to fetch", () => { offline = true; }],
  ["A5 OK with a web page:", "eventRules", "The server's reply could not be read", () => answer(get("eventRules"), 200, "<html>Proxy</html>")],
  ["A5 OK with a cut-off reply:", "entrylist", "The server's reply could not be read", () => answer(get("entrylist"), 200, '{"entries": [')],
  ["A5 OK with nothing:", "settings", "The server's reply could not be read", () => answer(get("settings"), 200, "")],
  ["A6 error with a web page:", "bop", "HTTP 502", () => answer(get("bop"), 502, "<html>Bad Gateway</html>")],
]) {
  was = cfg(tab);
  fail();
  await open(tab);
  failedView(id, tab, reason);
  await fileKept(id, tab, was);
  recover();
}

// A7: the reload after a save fails. Repair mode reloads after every save.
was = cfg("bop");
setCfg("bop", "{ broken");
await open("bop");
body("bop").querySelector("textarea").value = JSON.stringify(was);
answer(get("bop"), 500, '{"detail":"Disk error"}');
body("bop").querySelector(".save-bar button").click(); // the Save button goes with the failed reload
await settle();
failedView("A7 reload after a save:", "bop", "Disk error");
t("A7 the save itself was written", [], diff(was, cfg("bop")));
recover();
await reopen("A7 reopened,", "bop");

// A8: the reload after a preset was applied fails. The old form must go.
await open("eventRules");
answer(get("eventRules"), 500, '{"detail":"Disk error"}');
reloadConfigTabs();
await settle();
failedView("A8 reload after a preset:", "eventRules", "Disk error");
recover();

// A9: a missing file still gives the form with defaults. The plan removes these three files
// before this script, and A10 onwards do not need them.
for (const tab of ["assistRules", "event", "configuration"]) {
  await open(tab);
  formView(`A9 ${tab} is missing:`, tab);
}

// A10: a file that is not valid JSON still opens in repair mode.
for (const tab of TABS) {
  was = cfg(tab);
  setCfg(tab, "{ broken");
  await open(tab);
  t(`A10 ${tab}: repair mode`, [true, "{ broken", true],
    [!!body(tab).querySelector(".repair-warning"), body(tab).querySelector("textarea")?.value, buttons(tab).includes("💾 Save")]);
  setCfg(tab, was);
}

// A11: api() itself, for every caller.
const said = (path, opts) => api(path, opts).then((v) => `returned ${JSON.stringify(v)}`, (e) => e.message);
answer("/api/x", 200, "<html></html>", "POST");
t("A11 OK reply that is not JSON", "The server's reply could not be read", await said("/api/x", { method: "POST" }));
answer("/api/x", 500, "Internal Server Error");
t("A11 error reply that is not JSON", "HTTP 500", await said("/api/x"));
answer("/api/x", 401, "<html></html>");
t("A11 401", ["Not authenticated", "/login"], [await said("/api/x"), location.href]);
recover();

// A12: a save whose reply cannot be read is not reported as saved.
await open("eventRules");
answer(get("eventRules"), 200, "<html></html>", "PUT");
t("A12 unreadable reply to a save", "⚠ The server's reply could not be read", await save("eventRules"));
recover();

// A13: an apply whose answer is lost, although the server has written the files. A tab that was
// already loaded must show the preset's values, and its Save must not bring the old ones back.
// The preset "source" has the track spa, the live file monza.
for (const [id, lose] of [
  ["A13 unreadable reply to an apply:", () => ({ status: 200, ok: true, json: async () => JSON.parse("") })],
  ["A13 connection lost after an apply:", () => { throw new TypeError("Failed to fetch"); }],
]) {
  setCfg("event", { track: "monza", ambientTemp: 24, cloudLevel: 0.3, rain: 0.1, weatherRandomness: 2, configVersion: 1,
    sessions: [{ sessionType: "Q", dayOfWeekend: 2, hourOfDay: 10, sessionDurationMinutes: 15, timeMultiplier: 1 }] });
  await open("event");
  showTab("presets"); // where Apply is pressed
  await settle();
  fetch = async (to, opts = {}) => {
    const r = await realFetch(to, opts);
    return to.endsWith("/apply") ? lose() : r;
  };
  await applyPreset({ file: "source", name: "source" });
  await settle();
  recover();
  t(`${id} the server wrote the files`, "spa", cfg("event").track);
  showTab("event");
  await settle();
  t(`${id} the tab shows the preset`, "spa", JSON.parse(body("event").querySelector("textarea").value).track);
  t(`${id} Save keeps the preset`, ["saved ✓", "spa"], [await save("event"), cfg("event").track]);
}
