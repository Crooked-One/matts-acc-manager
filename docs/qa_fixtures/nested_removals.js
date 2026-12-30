/* Helpers for docs/nested-removals-test-plan.md, used after those of stale_save.js and untrue_replies.js:
   cat docs/qa_fixtures/{stale_save,untrue_replies,nested_removals}.js - <<'JS' | node docs/qa_page.js
   The expected words are those of section 5.1 of nested-removals-ux.md. On an app without the question the
   checks fail one by one and go on. */
const HEADING = { settings: "Save Server?", configuration: "Save Network?", event: "Save Race Weekend?", eventRules: "Save Race Rules?",
  assistRules: "Save Assists?", entrylist: "Save Entry List?", bop: "Save Balance of Performance?" };
const TEXT = "Advanced JSON", FORM = "Form";

/* ---- the files ---- */
const copyOf = (value) => JSON.parse(JSON.stringify(value));
/* Three sessions. The practice is not the one that the form starts with. */
const THREE = { ...copyOf(EVENT), sessions: [{ hourOfDay: 9, dayOfWeekend: 1, timeMultiplier: 1, sessionType: "P", sessionDurationMinutes: 45 }, ...copyOf(EVENT.sessions)] };
const ONE = { ...copyOf(EVENT), sessions: copyOf(EVENT.sessions.slice(0, 1)) };
/* Three cars with four drivers. */
const CREWS = { forceEntryList: 0, entries: [{ drivers: [{ playerID: "S1" }, { playerID: "S2" }], raceNumber: 1 }, { drivers: [{ playerID: "S3" }], raceNumber: 2 }, { drivers: [{ playerID: "S4" }], raceNumber: 3 }] };
const WEIGHTS = { entries: [{ track: "spa", carModel: 3, ballastKg: 5, restrictor: 0 }, { track: "monza", carModel: 32, ballastKg: 6, restrictor: 1 }] };
/* The session that the form puts in place of none (UX section 1). */
const STARTING = [["P", 30]];
const types = () => fileOf("event").sessions?.map((s) => [s.sessionType, s.sessionDurationMinutes]);
/* How many cars and drivers the file has. */
const crews = () => [cfg("entrylist").entries.length, cfg("entrylist").entries.reduce((n, e) => n + (e.drivers?.length ?? 0), 0)];
const fileText = (tab) => { try { return readFile(`.qa/data/cfg/${tab}.json`); } catch { return "no file"; } };

/* ---- the tab ---- */
/* Change the settings in Advanced JSON, starting from either view, and stay there. */
const inText = (tab, change) => { view(tab, TEXT); rewrite(tab, change); };
const sessionRows = () => document.querySelectorAll("#sessions-table tbody tr");
const carCards = () => document.querySelector("#entrylist-entries").children;
/* Remove a session with its ✕. */
const cross = (i) => button(sessionRows()[i], "✕").click();
const inRow = (row, role) => row.querySelector(`[data-role="${role}"]`);

/* ---- the question ---- */
const puts = () => requests.filter((r) => r.startsWith("PUT")).length;
const question = (tab, removes, resets = []) => [HEADING[tab], ...(removes.length ? [GOES, ...removes] : []), ...(resets.length ? [RESETS, ...resets] : [])];
/* Press Save. It must ask with exactly these lines, and nothing may be sent or written before the answer. */
async function asks(id, tab, removes, resets) {
  const before = fileText(tab), n = puts();
  await pressSave(tab);
  t(`${id}: the question`, question(tab, removes, resets), dialogTexts());
  t(`${id}: one dialog, nothing sent or written yet`, [1, 0, true], [dialogs().length, puts() - n, fileText(tab) === before]);
}
/* Press Save. It must save at once: no dialog of any kind, no pop-up of the browser. */
async function savesAtOnce(id, tab) {
  const n = puts(); confirms.length = 0;
  await pressSave(tab);
  t(`${id}: no question, saved`, [[], [], 1, GOES_LIVE], [dialogTexts(), [...confirms], puts() - n, beside(tab)]);
}
/* Answer with Save. It must close, send one request, and show nothing else. */
async function agreed(id, tab) {
  const n = puts();
  await choose("Save");
  t(`${id}: Save sends it once and is done`, [[], 1, GOES_LIVE], [dialogTexts(), puts() - n, beside(tab)]);
}
/* Escape, and the back gesture of a phone: the browser closes the dialog, and no button is pressed. */
const escape = async () => { dialog(); await settle(); };
