/* Helpers for docs/missing-settings-test-plan.md, used after those of stale_save.js:
   cat docs/qa_fixtures/{stale_save,missing_settings}.js - <<'JS' | node docs/qa_page.js
   On an app that shows a missing setting as a tick box the checks fail one by one and go on. */
const NOT_SET = "(not set)";
/* The line above the form, and the options of the list (section 3 of the UX). */
const NOTE = "“(not set)” means that this file does not have the setting, so the game server decides what it uses. Saving leaves it out until you choose a value.";
const CHOICES = ["On", "Off", NOT_SET];

/* The smallest file of each tab: only what a save requires. */
const SMALLEST = {
  settings: { serverName: "x" },
  configuration: { udpPort: 9500, tcpPort: 9501, maxConnections: 40 },
  event: { track: "monza", sessions: [{ hourOfDay: 10, dayOfWeekend: 2, timeMultiplier: 1, sessionType: "Q", sessionDurationMinutes: 15 }] },
  eventRules: {}, assistRules: {}, entrylist: {}, bop: {},
};
const TABS = Object.keys(SMALLEST);
/* The settings of a tab that are not in rows, in the order of the form. */
const outsideRows = (tab) => fieldsOf(tab).filter((f) => !f.fields);
const toggles = (tab) => outsideRows(tab).filter((f) => f.type === "toggle");
const WITH_TOGGLES = TABS.filter((tab) => toggles(tab).length);
/* On or Off as each file needs it. */
const stored = (tab, on) => (tab === "eventRules" ? on : Number(on));

/* The control of a setting. Force Entry List is also found where it has no data-key. */
const control = (tab, key) => field(tab, key) ?? body(tab).querySelector("#" + key);
const kind = (tab, key) => { const c = control(tab, key); return !c ? "none" : c.localName === "select" ? "list" : c.getAttribute("type") === "checkbox" ? "tick box" : "field"; };
/* What a control shows: the label of a list, true or false for a tick box, or the text. */
const see = (tab, key) => ({ list: () => shown(control(tab, key)), "tick box": () => control(tab, key).checked, field: () => control(tab, key).value, none: () => null })[kind(tab, key)]();
/* Choose from a list. A tick box fails the check. */
const choice = (tab, key, label) => {
  const c = control(tab, key);
  if (kind(tab, key) !== "list") return t(`choose ${label} for ${tab}.${key}`, "a list", kind(tab, key));
  pick(c, label);
  c.dispatchEvent({ type: "input", bubbles: true });
};
const write = (tab, key, value) => edit(control(tab, key), value);

/* The file as text, to compare every character. */
const raw = (name) => { try { return readFile(`.qa/data/cfg/${name}.json`); } catch { return "no file"; } };
/* The lines above the settings that explain "(not set)". */
const notes = (tab) => body(tab).querySelectorAll("p").map((p) => p.textContent).filter((s) => s.includes(NOT_SET));
/* Everything that was asked since start(): by a dialog after saveNow(), or by the browser's own pop-up, which no save uses. */
const questions = [];
const askedSince = () => [...confirms, ...questions];
const saveNow = async (tab) => { await pressSave(tab); if (asked()) questions.push(title()); return beside(tab); };
const sent = () => requests.filter((r) => r.startsWith("PUT")).length;
/* Show a tab with this file, with no questions asked yet. */
async function start(tab, value) { await fresh(tab, value); confirms.length = questions.length = 0; }
