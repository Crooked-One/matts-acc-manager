/* Helpers for docs/settings-not-live-test-plan.md. The checks put this file behind that of the stale
   save and in front of their own code:
   cat docs/qa_fixtures/stale_save.js docs/qa_fixtures/settings_not_live.js - <<'JS' | node docs/qa_page.js
   They run on the base test data (docs/qa_server.py reset "").
   Nothing here stops the script when the app has no status block or dialog: the checks then fail one by one. */

/* ---- what the page must say (section 6 of the UX) ---- */
const LIST = "Changes Not Live Yet", CANNOT = "Settings can't be compared";
const INTRO = "The server is still using the settings it started with. Restart it to use the saved ones, or put the running settings back.";
const WILL = "Selecting Restart and Apply will restart the server";
const gone = (who) => `⚠ ${WILL}. ${who} will be disconnected and the current session will end.`;
const DRIVERS = { 0: `Nobody is connected. ${WILL} and end the current session.`, 1: gone("The 1 connected driver"), 2: gone("The 2 connected drivers"),
  unknown: gone("Anyone connected") };
const AGAIN = "⚠ The settings changed while this list was open. Nothing was restarted or restored. Check the list again.";
const NEXT_TIME = "Your saved settings are used the next time the server starts.";
const LOADS = "Saved. Loads when the server starts.", TAKES_EFFECT = "Saved. Takes effect the next time the server starts.";
const REASON = "The server's reply could not be read";

/* ---- answers of the app about the server and its settings ---- */
const FAILED = new TypeError("Failed to fetch");
const never = new Promise(() => {});
const NO_DOCKER = { ok: false, error: "no response from Docker within 8 seconds" };
const container = (status) => ({ ok: true, container: "game", status, running: ["running", "paused", "restarting"].includes(status) });
const change = (key, before, now) => ({ key, before, now });
const hidden = (key) => change(key, "(not shown)", "changed (not shown)"); // how the app answers for a password
/* A section of the list. Entry List and Balance of Performance count as one change. */
const section = (name, rows, more) => ({ section: name, kind: "changed", count: ["entrylist", "bop"].includes(name) ? 1 : rows.length,
  broken: false, restore: true, values: true, by_app: true, rows, ...more });
const cannotTell = (name) => section(name, [], { kind: "unclear", count: 0, restore: false, values: false });
let listNumber = 0;
/* What the app answers, with `clients` connected. null: it cannot tell how many. */
const answer = (docker, state, list = [], why = null, clients = 0) => ({
  docker,
  settings: { state, why, count: list.reduce((n, s) => n + s.count, 0), changed: list.filter((s) => s.count).map((s) => s.section),
    unclear: list.filter((s) => s.kind === "unclear").map((s) => s.section), broken: list.filter((s) => s.broken).map((s) => s.section), list, seen: `list-${++listNumber}` },
  who: docker.ok && docker.status !== "running" ? { state: "stopped" } : !docker.ok ? { state: "unreachable" } : clients === null ? { state: "unreadable" }
    : { state: "online", clients, drivers: Array.from({ length: clients }, (_, i) => ({ name: `Driver ${i + 1}`, raceNumber: i + 1, carModel: 36 })) },
});
const RUNS = container("running");
const isLive = (...list) => answer(RUNS, "live", list);
const waiting = (...list) => answer(RUNS, "waiting", list);
const cannotCompare = (...files) => answer(RUNS, "unknown", files.map(cannotTell), "start");
const isStopped = (word = "exited") => answer(container(word), "stopped");
const isPaused = (word = "paused") => answer(container(word), "unknown", [], word);
const noDocker = () => answer(NO_DOCKER, "unknown", [], "docker");
const withClients = (world, clients) => ({ ...world, who: answer(RUNS, "live", [], null, clients).who });
/* `n` settings of Server have changed. */
const changes = (n) => waiting(section("settings", Array.from({ length: n }, (_, i) => change(`key${i + 1}`, i, i + 1))));
const SLOTS = section("settings", [change("maxCarSlots", 24, 30)]), TRACK = section("event", [change("track", "monza", "spa")]);

/* ---- the page gets these answers instead of the app's ---- */
const json = (status, value) => ({ status, ok: status < 300, headers: { get: () => null }, json: async () => value, text: async () => JSON.stringify(value) });
let world = null;      // one of the above, an HTTP status, an Error, or a promise of one: what every question finds
let inSave;            // the same for `live` in the answer to a save; undefined: as `world`; null: without it
let outcome = {};      // path -> what a POST gets: () => an answer. Default: it worked
let askedAt = 0;       // when the page last asked for the status, on its own clock
const posted = [];     // [path, body] of every POST below
const statusOf = (w) => { const { list, seen, ...short } = w.settings ?? {}; return { docker: w.docker, ...(w.settings ? { settings: short } : {}), age: w.age ?? 0 }; };
const QUESTIONS = { "/api/live/status": statusOf, "/api/live/drivers": (w) => ({ ...w.who, ...statusOf(w) }), "/api/running": (w) => ({ ...w.who, docker: w.docker, settings: w.settings }) };
function serve(first) {
  world = first; inSave = undefined; outcome = {};
  fetch = async (to, opts = {}) => {
    const path = String(to).split("?")[0], method = opts.method || "GET";
    if (method === "GET" && QUESTIONS[path]) {
      requests.push(`GET ${path}`);
      if (path !== "/api/running") askedAt = Date.now();
      const w = await world;
      if (w instanceof Error) throw w;
      return typeof w === "number" ? json(w, { detail: "QA: refused" }) : json(200, QUESTIONS[path](w));
    }
    if (method === "POST" && (path === "/api/docker" || path.startsWith("/api/running/"))) {
      requests.push(`POST ${path}`);
      const sent = JSON.parse(opts.body);
      posted.push([path, sent]);
      if (outcome[path]) return outcome[path]();
      return json(200, path.endsWith("restore") ? { restored: sent.sections, live: statusOf(world) } : { ok: true, action: sent.action ?? "restart" });
    }
    if (world === 401) return json(401, { detail: "Not authenticated" }); // the session has ended
    const r = await realFetch(to, opts);
    if (method !== "PUT" || !path.endsWith("/save") || !r.ok) return r;
    const { live, ...rest } = await r.json(), w = inSave === undefined ? world : inSave;
    return json(200, { ...rest, ...(w ? { live: statusOf(w) } : {}) });
  };
}
/* The page has asked again and has had this answer. After longAgo() an older good one no longer counts. */
const now = async (w) => { world = w; await later(6); };
const longAgo = async (w) => { world = w; await later(21); };
/* Let the clock run until so many seconds after the page last asked for the status. */
const afterAsking = (seconds, from = askedAt) => later(Math.max(0, from + seconds * 1000 - Date.now()) / 1000);
const wait = (ms) => new Promise((r) => setTimeout(r, ms)); // in real time

/* ---- what the page shows ---- */
const light = (e) => ["ok", "bad", "warn", "idle"].find((k) => e?.classList.contains(k)) ?? "no light";
/* The status block: element, then light and text of both lines. */
function block() {
  const b = $("#status-block");
  return b ? [b.localName, ...b.querySelectorAll(".status-row").flatMap((r) => [light(r.querySelector(".dot")), r.textContent])] : ["no status block"];
}
const secondLine = () => $("#sidebar-settings-status")?.textContent ?? "no line";
const press = async (e) => { if (e) e.click(); else t("press", "something to press", "nothing there"); await settle(); };
const pressBlock = () => press($("#status-block"));
/* The tabs with a dot. */
const dots = () => document.querySelectorAll("#nav button").filter((b) => b.querySelector(".tab-dot")).map((b) => b.childNodes.map((n) => n.textContent).join("").trim());
const review = (tab) => body(tab).querySelectorAll(".save-bar button").find((b) => b.textContent === "Review and Restart" && !b.classList.contains("hidden"));
/* The text beside Save, and whether Review and Restart stands there. */
const note = (tab) => [beside(tab), Boolean(review(tab))];
const said = () => dialogTexts().filter(Boolean);
const names = () => choices().map((c) => c.replace("*", ""));
/* The table of the dialog, a list of texts for each line. A button in it is in brackets. */
const table = () => (asked()?.querySelectorAll("tr") ?? []).map((tr) => tr.children.map((c) => {
  const b = c.querySelector("button");
  return b ? `${c.textContent.slice(0, -b.textContent.length)} [${b.textContent}]` : c.textContent;
}));
const HEAD = ["Setting", "Running", "Saved"];
/* The Escape key: a browser reports it with "cancel", and then closes the dialog unless that is prevented. */
async function escape() {
  const d = asked();
  let goOn = true;
  d?.dispatchEvent({ type: "cancel", preventDefault() { goOn = false; } });
  if (goOn && d?.open) d.close();
  await settle();
}
const restartsSent = () => posted.filter(([path, sent]) => path === "/api/running/restart" || sent.action === "restart").length;
/* Close what is open, forget all typing, and start again on this tab with this answer. */
async function begin(tab, w) {
  await fresh(CONFIG_TABS.find((x) => x.id === tab)?.file ? tab : "event");
  toast("");
  posted.length = 0;
  serve(w);
  showTab(tab);
  await later(21);
}
