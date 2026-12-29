/* Helpers for docs/stale-save-test-plan.md. The checks put this file in front of their own code:
   cat docs/qa_fixtures/stale_save.js - <<'JS' | node docs/qa_page.js
   Nothing here stops the script when the app has no such dialog: the checks then fail one by one. */
const UNCONFLICTED = "Save Unconflicted Changes", LOAD = "Load Newer Settings", ANYWAY = "Save Anyway", CANCEL = "Cancel";

/* What the dialog must say (sections 3.1, 3.2 and 3.4 of the UX, 5.5 of the design). */
const BACKUP = " A copy of the replaced file is kept in cfg-backups.";
const SAYS = {
  intro: "These settings were changed somewhere else after this tab loaded them. Nothing has been saved yet.",
  again: "⚠ The settings changed again while this question was open. Nothing was saved.",
  unconflicted: "Save Unconflicted Changes adds your changes to the newer settings. Check that they fit together.",
  conflicts: "Save Unconflicted Changes adds your changes to the newer settings. Check that they fit together. Conflicts keep the newer value, and yours is discarded.",
  only: "All your changes conflict with newer ones.",
  load: "⚠ Load Newer Settings discards your changes and shows the newer settings.",
  loadDefaults: "⚠ Load Newer Settings discards your changes and shows the default settings.",
  loadRepair: "⚠ Load Newer Settings discards your changes and opens the file's text for repair.",
  loadOnly: "Load Newer Settings shows the newer settings in this tab.",
  loadOnlyDefaults: "Load Newer Settings shows the default settings in this tab.",
  loadOnlyRepair: "Load Newer Settings opens the file's text for repair.",
  anyway: "⚠ Save Anyway saves this tab as it is and undoes the newer changes shown here." + BACKUP,
  replace: "⚠ Save Anyway replaces the whole file with what this tab shows." + BACKUP,
  create: "⚠ Save Anyway creates the file again from what this tab shows.",
  discard: "⚠ Load Newer Settings discards your text. To keep it, select Cancel and copy it first.",
};
const CONFLICTS = "Conflicts: Changed in Both Places", THEIRS = "Changed Elsewhere", YOURS = "Your Changes", NONE = "You have no unsaved changes.";

/* ---- the page ---- */
const realFetch = fetch;
const body = (tab) => document.querySelector("#body-" + tab);
const asked = () => document.querySelector("dialog");
const title = () => asked()?.querySelector("h2")?.textContent ?? "no dialog";
const beside = (tab) => body(tab).querySelector(".save-bar .muted")?.textContent ?? "no Save";
const toastText = () => document.querySelector("#toast").textContent;
const field = (tab, key) => body(tab).querySelector(`[data-key="${key}"]`);
const area = (tab) => body(tab).querySelector("textarea.editor");
const type = (tab, key, value) => { if (!edit(field(tab, key), value)) t(`type ${key}`, "a field that can be edited", "locked or hidden"); };
/* Turn an on/off setting on or off. One that the file does not have is a list, where null picks "(not set)". */
const tick = (tab, key, on) => {
  const input = field(tab, key);
  if (input.localName === "select") pick(input, on === null ? "(not set)" : on ? "On" : "Off"); else input.checked = on;
  input.dispatchEvent({ type: "input", bubbles: true });
};
const view = (tab, label) => button(body(tab), label).click();
/* Change the settings in Advanced JSON as someone who edits the text. */
const rewrite = (tab, change) => { const v = JSON.parse(area(tab).value); change(v); edit(area(tab), JSON.stringify(v, null, 2)); };
const pressSave = async (tab) => { button(body(tab), "Save").click(); await settle(); };

/* What a save asks first when something goes (nested-removals-ux.md 5.1). dialogTexts() gives the heading,
   then each of these with its lines. agree() presses Save, and Save in that question. */
const GOES = "⚠ Saving removes from this file:", RESETS = "⚠ Saving resets what you deleted in Advanced JSON:";
const agree = async (tab) => { await pressSave(tab); await choose("Save"); };

/* A comparison as lines: "Track: Monza → Spa". Both sides of a conflict are on one line, with " / ". */
const line = (row) => !row.classList.contains("diff-row") ? row.textContent
  : `${row.querySelector(".diff-key").textContent}: ${row.querySelectorAll(".diff-vals")
    .map((v) => v.children.filter((c) => !c.classList.contains("sr-only")).map((c) => c.textContent).join(" ")).join(" / ")}`;
const compared = () => asked()?.querySelector(".newer-changes")?.children.map(line) ?? null;
/* The paragraphs of the dialog, and its buttons from first to last; the red one has a star. */
const says = () => (asked()?.querySelectorAll("p") ?? []).map((p) => p.textContent).filter(Boolean);
const choices = () => (asked()?.querySelectorAll("button") ?? []).map((b) => b.textContent + (b.classList.contains("primary") ? "*" : ""));
/* The paragraphs in the yellow warning style. */
const warned = () => (asked()?.querySelectorAll("p.dialog-warning") ?? []).map((p) => p.textContent);
/* The texts of everything above the Form button. Only a file with problems or in repair has any. */
const above = (tab) => { const all = body(tab).children, at = all.findIndex((n) => n.querySelectorAll("button").some((b) => b.textContent === "Form")); return all.slice(0, at < 0 ? all.length : at).map((n) => n.textContent); };
/* The text of what the page gave the focus to last. What a browser does with the focus by itself is not seen here. */
let focusedOn = "nothing";
Object.getPrototypeOf(document.body).focus = function () { focusedOn = this.textContent.slice(0, 60); };

/* Press a button of the dialog and wait for what follows. */
async function choose(label) {
  const b = asked()?.querySelectorAll("button").find((x) => x.textContent === label);
  if (!b) return t(`press "${label}"`, "a button", `${title()}: ${choices().join(", ")}`);
  b.click();
  await settle();
}
/* Close every dialog, let requests through again, and forget all tabs, as after a page reload. */
async function fresh(tab, value) {
  fetch = realFetch; offline = false;
  while (asked()) { const d = asked(); d._busy = false; d.close(); d.remove(); }
  if (value !== undefined) setCfg(tab, value);
  reloadConfigTabs();
  await settle();
  return open(tab);
}

/* ---- what is on disk ---- */
/* Change a live file as another window would, without a backup or a log line. */
const elsewhere = (name, change) => { const v = cfg(name); change(v); setCfg(name, v); };
const logged = () => { try { return readFile(".qa/data/log/manager.log").split("\n").filter((l) => l.includes("saved config")).length; } catch { return 0; } };
/* The backups of a file, oldest first, as settings. */
const backups = (name) => backupsOf(name).map((text) => { try { return JSON.parse(text); } catch { return text; } });
/* Note the file, its backups and the log; done(…) then gives [backups made, log lines added]. */
function watch(name) {
  const [b, l] = [backups(name).length, logged()];
  return () => [backups(name).length - b, logged() - l];
}
/* The file holds exactly these settings, in any order. */
const holds = (id, name, want) => t(id, [], diff(want, cfg(name)));

/* ---- imitated failures ---- */
/* `how` gives the answer to requests of this method and path; the server does not see them. */
const answerWith = (method, path, how) => { fetch = async (to, opts = {}) => (to === path && (opts.method || "GET") === method ? how() : realFetch(to, opts)); };
/* The server carries the request out, and the page gets what `how` makes of the answer. */
const loseAnswer = (method, path, how) => { fetch = async (to, opts = {}) => { const r = await realFetch(to, opts); return to === path && opts.method === method ? how(r) : r; }; };
const reply = (status, value) => () => ({ status, ok: status < 300, json: async () => value });
const dropped = () => { throw new TypeError("Connection lost"); };
const garbled = () => ({ status: 200, ok: true, json: async () => JSON.parse("<") });

/* The example of the UX: what the tab loads, and what someone else makes of it meanwhile. */
const EVENT = { track: "monza", ambientTemp: 24, cloudLevel: 0.3, rain: 0.1, weatherRandomness: 2, metaData: "League", configVersion: 1,
  sessions: [{ hourOfDay: 10, dayOfWeekend: 2, timeMultiplier: 1, sessionType: "Q", sessionDurationMinutes: 15 },
    { hourOfDay: 14, dayOfWeekend: 3, timeMultiplier: 1, sessionType: "R", sessionDurationMinutes: 60 }] };
const NEWER = { ...EVENT, track: "spa", postRaceSeconds: 60, ambientTemp: 18 };
const without = (value, ...keys) => Object.fromEntries(Object.entries(value).filter(([k]) => !keys.includes(k)));
/* The dialog of the example is open: 30 degrees typed and Meta Data emptied, against NEWER. */
async function example() {
  await fresh("event", EVENT);
  type("event", "ambientTemp", "30");
  type("event", "metaData", "");
  setCfg("event", NEWER);
  await pressSave("event");
}
