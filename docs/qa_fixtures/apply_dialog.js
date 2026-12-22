/* Helpers for docs/apply-dialog-test-plan.md. The checks put this file in front of their own
   code: cat docs/qa_fixtures/apply_dialog.js - <<'JS' | node docs/qa_page.js
   They run on the base test data (docs/qa_server.py reset ""). */
const YES = "Yes, Apply and Restart", NO = "No, Apply Only", ONLY = "Import Only";

/* What the dialogs must say (section 5.4 of the design). */
const SAYS = {
  restart: "⚠ Selecting Yes will restart the server. Anyone connected will be disconnected and the current session will end.",
  no: "Selecting No will apply the settings, but they won't take effect until the server is restarted.",
  only: "Selecting Import Only will save the preset to your list. Your current settings will not change.",
  list: "⚠ This preset has an entry list. It will replace your current one.",
  ticks: "⚠ Your current list has Server Admin ticks that this preset does not have. They will be lost. To restore them, tick your admins again in the Entry List tab and restart.",
  stopped: "⚠ Restarting is disabled because the server is currently not running.",
  noStopped: "Selecting No will apply the settings. They will take effect when the server is started.",
  ticksStopped: "⚠ Your current list has Server Admin ticks that this preset does not have. They will be lost. To restore them, tick your admins again in the Entry List tab before you start the server.",
};

/* ---- the page ---- */
const body = (tab) => document.querySelector("#body-" + tab);
const box = () => document.querySelector("dialog");
const title = () => box()?.querySelector("h2")?.textContent ?? "no dialog";
/* The paragraphs of the dialog that say something. */
const says = () => (box()?.querySelectorAll("p") ?? []).map((p) => p.textContent).filter(Boolean);
const choices = () => (box()?.querySelectorAll("button") ?? []).map((b) => b.textContent);
const choice = (label) => box()?.querySelectorAll("button").find((b) => b.textContent === label);
const off = (label) => (choice(label) ? Boolean(choice(label).disabled) : "no such button");
const toastText = () => document.querySelector("#toast").textContent;
const pause = (ms) => new Promise((r) => setTimeout(r, ms));
const done = async () => { await settle(); await pause(30); await settle(); };
/* Press a button of the dialog and wait until everything that follows is done. */
async function choose(label) {
  if (!choice(label)) return t(`press "${label}"`, "a button", `${title()}: ${choices().join(", ")}`);
  choice(label).click();
  await done();
}
/* Close whatever is open, so that one failed check does not spoil the next. */
async function tidy() { fetch = realFetch; offline = false; while (box()) { const d = box(); d._busy = false; d.close(); d.remove(); } await settle(); }
const go = async (tab) => { showTab(tab); await done(); }; // a click in the menu: no page reload
const card = (label) => body("presets").querySelectorAll(".preset-card").find((c) => c.querySelector("strong").textContent === label);
/* Press Apply on a card, coming from another tab. */
async function apply(label) { await go("presets"); button(card(label), "Apply").click(); await done(); }

/* ---- importing ---- */
const WEEKEND = { track: "suzuka", sessions: [{ sessionType: "Q" }, { sessionType: "R" }] };
const portable = (configs) => JSON.stringify({ format: "acc-manager-preset", formatVersion: 1, preset: { name: "x", label: "x" }, configs });
/* Fill in the import form. The label is the name with a capital: "imp" gives "Imp". */
async function fillImport(name, content = portable({ event: WEEKEND })) {
  await go("presets");
  button(body("presets"), "Import Preset").click();
  const file = new Blob([content]);
  file.name = "x.accpreset.json";
  box().querySelector(".drop-zone").dispatchEvent({ type: "drop", dataTransfer: { files: [file] } });
  await done();
  edit(box().querySelector("#import-name"), name);
  edit(box().querySelector("#import-label"), name[0].toUpperCase() + name.slice(1));
}
async function importFile(name, content) { await fillImport(name, content); await choose("Import"); }
const stored = async (slug) => (await (await realFetch("/api/presets")).json()).presets.find((p) => p.file === slug);
const store = (name, configs) => realFetch("/api/presets", { method: "POST", headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ name, label: name[0].toUpperCase() + name.slice(1), configs, overwrite: true }) });

/* ---- what is on disk ---- */
const disk = (path) => { try { return readFile(path); } catch { return ""; } };
const SECTIONS = ["configuration", "settings", "event", "eventRules", "assistRules", "entrylist", "bop"];
const restarts = () => disk(".qa/docker.log").split("\n").filter((l) => l.endsWith("/restart")).length;
async function state() {
  return { presets: JSON.stringify((await (await realFetch("/api/presets")).json()).presets), cfg: SECTIONS.map((n) => disk(`.qa/data/cfg/${n}.json`)).join(),
    docker: disk(".qa/docker.log"), log: disk(".qa/data/log/manager.log") };
}
/* Which of presets, cfg, docker (requests to it) and log (the manager log) differ from `was`. */
const changed = async (was) => { const now = await state(); return Object.keys(was).filter((k) => was[k] !== now[k]); };

const LIVE = { track: "monza", ambientTemp: 24, cloudLevel: 0.3, rain: 0.1, weatherRandomness: 2, configVersion: 1,
  sessions: [{ sessionType: "Q", dayOfWeekend: 2, hourOfDay: 10, sessionDurationMinutes: 15, timeMultiplier: 1 }] };
const field = (key) => body("event").querySelectorAll("input").find((i) => i.dataset.key === key);
const temp = () => field("ambientTemp");
/* Open Race Weekend with the live values and type 33 as the temperature, without saving. */
async function type33() { await tidy(); setCfg("event", LIVE); await open("event"); edit(temp(), "33"); }
const typed = async () => { await go("event"); return String(temp()?.value); };
const drivers = (...list) => list.map(([playerID, isServerAdmin]) => ({ drivers: [{ playerID }], isServerAdmin }));

/* ---- imitated answers ---- */
const realFetch = fetch;
const reply = (status, value) => () => ({ status, ok: status < 300, json: async () => value });
const unreadable = () => ({ status: 200, ok: true, json: async () => JSON.parse("<") });
const lost = () => { throw new TypeError("Failed to fetch"); };
/* The server carries out a POST to `path`, but the page gets the answer that `how` gives. */
const answerLost = (path, how) => { fetch = async (to, opts = {}) => { const r = await realFetch(to, opts); return to === path && opts.method === "POST" ? how(r) : r; }; };
/* The page gets this answer when it asks for the state of the game server. */
const statusIs = (how) => { fetch = async (to, opts = {}) => (to === "/api/docker/status" ? how() : realFetch(to, opts)); };
/* Start or stop the fake game server past the page. */
const server = (action) => realFetch("/api/docker", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action }) });
