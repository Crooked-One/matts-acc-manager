/* The saved settings that the game server is not using yet: the text beside Save, Restart Server, and
   the dialog that lists the changes. See app/running.py. The status block and the dots are in app.js. */

/* ---------- the text beside Save ---------- */
const savedNotes = {}; // file name -> the text of a save that stays only as long as it is true

/* Whether the server is known to run, and whether the settings of a tab are, or can be, not live. */
const serverRuns = (s) => ["live", "waiting"].includes(s?.state) || s?.why === "start";
const notLive = (name, s) => s.changed.includes(name) || s.unclear.includes(name);

/* What a save says: { text, review: with the button, stays: until what is untrue }. `s`: the settings
   as the answer to the save has them. `partly`: Save Unconflicted Changes left some out. */
function savedText(name, s, partly) {
  if (serverRuns(s) && notLive(name, s)) {
    return { review: true, stays: "restart",
      text: `${partly ? "⚠ Partly Saved. What was saved goes" : "Saved. Goes"} live when the server restarts.` };
  }
  if (partly) return { text: "⚠ Partly Saved" };
  if (serverRuns(s)) return { text: "Saved ✓" };
  if (s?.state === "stopped") return { text: "Saved. Loads when the server starts.", stays: "start" };
  return { text: "Saved. Takes effect the next time the server starts.", stays: "next start" };
}

/* Take away what is no longer true, whoever restarted, stopped or restored. As long as the state is not
   known, the texts stay. */
function dropUntrueNotes({ settings: s }) {
  for (const [name, { stays, clear }] of Object.entries(savedNotes)) {
    const live = serverRuns(s) && !notLive(name, s);
    if (live || (stays === "restart" && s?.state === "stopped") || (stays === "start" && serverRuns(s))) clear();
  }
}

/* ---------- Restart Server and Restart ---------- */
/* Restart at once, unless that would make changes live or a saved file is not valid JSON. Then the list
   of changes opens. Without an answer in 2 seconds it restarts. */
let findingOut = false;
async function restartServer(button, click) {
  if (findingOut) return; // the second click of a double click
  findingOut = true;
  const late = new Promise((done) => setTimeout(() => done(null), 2000));
  const answer = await Promise.race([readChanges().catch(() => null), late]);
  findingOut = false;
  if (answer?.settings.count || answer?.settings.broken.length) openChanges(click, answer, button);
  else runDocker("restart", button);
}

/* The state now, with the list of changes. Without a session it only fails: the caller goes on. */
async function readChanges() {
  const answer = await api("/api/running", { stay: true });
  if (!Array.isArray(answer?.settings?.broken)) throw new Error(UNREADABLE);
  takeWho(answer);
  return answer;
}

/* ---------- the dialog ---------- */
const NOTHING_DONE = "The settings changed while this list was open. Nothing was restarted or restored.";
const NEXT_START = "Your saved settings are used the next time the server starts.";
const tabNames = (files) => CONFIG_TABS.filter((t) => files.includes(t.file)).map((t) => t.label).join(", ");
const warning = (text) => el("p", { class: "dialog-warning" }, `⚠ ${text}`);

/* What a restart does to the drivers, from the number under Clients Online. */
function driversText() {
  const now = whoNow();
  const [who, bad] = now.state !== "online" ? ["Anyone connected", true]
    : [`The ${now.clients} connected driver${now.clients === 1 ? "" : "s"}`, now.clients > 0];
  return bad ? el("p", { class: "dialog-warning" }, `⚠ Selecting Restart and Apply will restart the server. ${who} will be disconnected and the current session will end.`)
    : el("p", {}, "Nobody is connected. Selecting Restart and Apply will restart the server and end the current session.");
}

/* Open the list of changes. `answer`: of readChanges(), if there is one. `button`: what gets the focus
   afterwards, if it is not the status block. `fromSave`: the tab of Review and Restart. */
function openChanges(click, answer = null, button = null, fromSave = null) {
  if ($(".live-dialog")) return;
  const dialog = el("dialog", { class: "import-dialog live-dialog", "aria-labelledby": "live-title" });
  dialog._tab = fromSave;
  guardDialog(dialog, () => {
    dialog.remove();
    const save = fromSave && $(`#body-${fromSave} .save-bar .primary`);
    const usable = (b) => b?.isConnected && b.localName === "button" && !b.classList.contains("hidden");
    [dialog._done ? save : button, save, button, button ? null : $("#status-block"), $(".sidebar .restart-btn")].find(usable)?.focus({ preventScroll: true });
  });
  dialog.addEventListener("cancel", (ev) => { // Escape in the question before a restore goes back to the list
    if (dialog._cancel && !dialog._busy) { ev.preventDefault(); dialog._cancel(); }
  });
  document.body.appendChild(dialog);
  if (answer) showChanges(dialog, answer);
  else {
    fillDialog(dialog, "Changes Not Live Yet", [el("p", { class: "muted" }, "Checking the server…")]);
    readChanges().then((found) => found, (e) => e).then((found) => { if (dialog.open) showChanges(dialog, found); });
  }
  ignoreDoubleClick(click);
}

/* Title, contents, buttons. The last button closes or cancels, and has the focus. */
function fillDialog(dialog, title, contents, buttons = [], last = null) {
  const lastBtn = last || el("button", { type: "button", onclick: (ev) => { if (!(ev.detail > 1)) dialog.close(); } }, "Close");
  dialog._buttons = [...buttons, lastBtn];
  dialog._drivers = dialog._cancel = null;
  dialog._status = el("p", { class: "muted", role: "status" });
  dialog.replaceChildren(el("h2", { id: "live-title" }, title), ...contents, dialog._status,
    el("div", { class: "dialog-actions" }, ...dialog._buttons));
  if (!dialog.open) dialog.showModal();
  lastBtn.focus({ preventScroll: true }); // on a small screen the text must be read first
  dialog.scrollTop = 0;
}

/* Do `work` with all buttons off and the dialog kept open. Its error is returned as { failed }. */
async function busyIn(dialog, doing, work) {
  dialog._busy = true;
  for (const b of dialog.querySelectorAll("button")) b.disabled = true;
  dialog._status.textContent = doing;
  let result;
  try { result = await work(); } catch (e) { result = { failed: e }; } finally { dialog._busy = false; }
  if (!dialog.open) dialog.showModal();
  return result;
}

const result = (dialog, title, box, ...more) =>
  fillDialog(dialog, title, [el("p", { class: "dialog-error", role: "alert" }, box), ...more.map((m) => (typeof m === "string" ? el("p", {}, m) : m))]);

/* The list, or why there is none. `found`: an answer of readChanges() or its error. `first`: a line above
   the list; `done`: one above the buttons. */
function showChanges(dialog, found, { first = null, done = "" } = {}) {
  const s = found.settings, list = s?.list || [];
  if (!s) return cannotCompare(dialog, "ACC Manager does not answer, or you are signed out, so the settings cannot be compared.");
  if (s.state === "stopped") return fillDialog(dialog, "Server not running", [el("p", {}, "The server is not running. Your saved settings load when it starts.")]);
  if (s.why === "docker" || s.state === "checking") {
    return cannotCompare(dialog, "ACC Manager cannot reach the game container, so it does not know which settings the server is using. The reason is on the Dashboard under Game container.", NEXT_START);
  }
  if (s.why === "paused" || s.why === "restarting") {
    return cannotCompare(dialog, `The game container is ${s.why}, so the app cannot tell which settings the server is using.`, NEXT_START);
  }
  const waits = s.count || s.broken.length;
  if (!waits && s.state === "live") { // nothing to list any more
    dialog.close();
    toast(first ? NOTHING_DONE : "Saved Settings Are Live", first ? "err" : "ok");
    return;
  }
  const restartBtn = el("button", { type: "button", class: "primary", onclick: (ev) => { if (!(ev.detail > 1)) restartAndApply(dialog, s.seen); } }, "Restart and Apply");
  const drivers = el("div", {}, driversText());
  const top = first ? [warning(first)] : [];
  if (!waits) {
    cannotCompare(dialog, "The app cannot tell which settings the server started with, so it cannot list what changed. A restart makes all saved settings live.", drivers, [restartBtn], top);
  } else {
    const back = list.filter((x) => x.restore);
    const ask = (which, all) => (ev) => { if (!(ev.detail > 1)) askRestore(dialog, found, which, all); };
    const unsaved = unsavedTabs();
    fillDialog(dialog, "Changes Not Live Yet", [
      ...top,
      el("p", {}, "The server is still using the settings it started with. Restart it to use the saved ones, or put the running settings back."),
      changesTable(list, ["Setting", "Running", "Saved"], (x) => (x.restore ? el("button", { type: "button", "aria-label": `Restore Section: ${configLabel(x.section)}`, onclick: ask([x]) }, "Restore Section") : null)),
      drivers,
      ...(unsaved.length ? [warning(`Unsaved changes in ${unsaved.join(", ")} are not included. Save them first if they should go live.`)] : []),
      ...(done ? [el("p", { role: "status" }, done)] : []),
    ], [restartBtn, ...(back.length ? [el("button", { type: "button", onclick: ask(back, true) }, "Restore Running Settings")] : [])]);
  }
  dialog._drivers = () => drivers.replaceChildren(driversText()); // drawWho() calls it
}

function cannotCompare(dialog, text, next = null, buttons = [], top = []) {
  fillDialog(dialog, "Settings can't be compared", [...top, el("p", {}, text), ...(typeof next === "string" ? [el("p", {}, next)] : next ? [next] : [])], buttons);
}

/* One table for the list and for the question before a restore, whose columns are the other way round. */
function changesTable(list, columns, buttonOf = () => null) {
  const turned = columns[1] === "Saved";
  const body = CONFIG_TABS.flatMap(({ file, label }) => {
    const x = list.find((s) => s.section === file);
    if (!x) return [];
    const rows = x.rows.flatMap((r) => changesIn(fieldsOf(file), r.key, r.before, r.now, file === "eventRules" ? () => false : sameSetting));
    const wide = (text, cls) => el("tr", {}, el("td", { colspan: "3", class: cls }, text));
    const cells = (c) => {
      const name = el("th", { scope: "row" }, c.name);
      if (c.secret) return el("tr", {}, name, el("td", { colspan: "2" }, "Changed (not shown)"));
      const texts = rowTexts([c])[0];
      return el("tr", {}, name, ...(turned ? [...texts].reverse() : texts).map((t, i) =>
        el("td", { "data-c": columns[i + 1], ...(columns[i + 1] === "Saved" ? { class: "saved" } : {}) }, t)));
    };
    return [
      el("tr", { class: "sec" }, el("th", { colspan: "3", scope: "rowgroup" }, el("div", { class: "sec-row" }, el("strong", {}, label), buttonOf(x)))),
      ...rows.slice(0, MAX_PREVIEW_ROWS).map(cells),
      ...(rows.length > MAX_PREVIEW_ROWS ? [wide(`…and ${rows.length - MAX_PREVIEW_ROWS} more`, "note")] : []),
      ...sectionNotes(x, label, turned).map((t) => wide(t, t.startsWith("⚠") ? "note warn" : "note")),
    ];
  });
  return el("div", { class: "preset-diff live-list", tabindex: "0", role: "group", "aria-label": "Changes" },
    el("table", {}, el("thead", {}, el("tr", {}, ...columns.map((c) => el("th", { scope: "col" }, c)))), el("tbody", {}, ...body)));
}

/* The lines below the rows of a section. `asking`: in the question before a restore. */
function sectionNotes(x, label, asking) {
  const file = `${x.section}.json`, notes = [];
  if (x.broken) notes.push(`⚠ ${file} is not valid JSON.` + (asking ? "" : ` The server may replace it with defaults when it starts. Repair it in ${label}${x.restore ? ", or restore this section" : ""}.`));
  if (x.kind === "unclear") notes.push("The app cannot tell whether this section changed.");
  if (x.kind === "new") notes.push("This file did not exist when the server started, so there is nothing to restore.");
  if (x.kind === "deleted") notes.push(`${file} was deleted since the server started.`);
  if (x.kind === "changed" && !x.values) notes.push(`${x.by_app ? "" : "Edited outside the app. "}Previous values unknown, so this section can't be restored.`);
  return notes;
}

/* Nothing was done, because the list is no longer true. */
async function changedMeanwhile(dialog, e) {
  if (e.outdated === "stopped") {
    askWho(true);
    fillDialog(dialog, "Server not running", [el("p", {}, "The server stopped while this list was open. Nothing was restarted. Your saved settings load when it starts.")]);
    return;
  }
  const found = await busyIn(dialog, "Checking the server…", readChanges);
  showChanges(dialog, found.failed || found, { first: `${NOTHING_DONE} Check the list again.` });
}

async function restartAndApply(dialog, seen) {
  if (dialog._busy) return;
  const r = await busyIn(dialog, "Restarting…", () => api("/api/running/restart",
    { method: "POST", body: JSON.stringify({ seen }), confirmed: (a) => typeof a.ok === "boolean" }));
  const e = r.failed;
  if (e?.outdated) return changedMeanwhile(dialog, e);
  askAgain();
  if (r.ok) {
    dialog._done = true;
    dialog.close();
    toast("The server is restarting with the saved settings.", "ok");
    return;
  }
  result(dialog, "Restart not confirmed", `The restart was not confirmed: ${sentence(e ? e.message : r.error || "no response from Docker")}`,
    "Your settings are saved. Check the server status on the Dashboard before you try again."
    + (e?.unconfirmed ? " Another restart disconnects anyone connected." : ""));
}

/* `which`: the sections of the list to restore. `all`: asked for with Restore Running Settings. */
function askRestore(dialog, found, which, all) {
  const files = which.map((x) => x.section);
  const unsaved = unsavedTabs().filter((t) => which.some((x) => configLabel(x.section) === t));
  const stay = all ? found.settings.list.filter((x) => !x.restore && x.kind !== "same") : [];
  const unknown = stay.filter((x) => x.kind !== "new").map((x) => x.section), added = stay.filter((x) => x.kind === "new").map((x) => x.section);
  const copies = which.filter((x) => x.kind !== "deleted").length;
  fillDialog(dialog, all ? "Restore Running Settings?" : `Restore ${configLabel(files[0])}?`, [
    el("p", {}, "These saved settings go back to what the server is running with. The server is not restarted."),
    changesTable(which, ["Setting", "Saved", "Back To"]),
    ...(unsaved.length ? [warning(`Unsaved changes in ${unsaved.join(", ")} will be lost.`)] : []),
    ...(unknown.length ? [el("p", {}, `Not restored: ${tabNames(unknown)}. Their previous values are unknown.`)] : []),
    ...(added.length ? [el("p", {}, `Not restored: ${tabNames(added)}. These files did not exist when the server started.`)] : []),
    ...(copies ? [el("p", {}, `${copies === 1 ? "A copy of the saved file is" : "Copies of the saved files are"} kept in cfg-backups.`)] : []),
  ], [el("button", { type: "button", class: "primary", onclick: (ev) => { if (!(ev.detail > 1)) restore(dialog, files, found.settings.seen); } }, "Restore")],
  el("button", { type: "button", onclick: (ev) => { if (!(ev.detail > 1)) showChanges(dialog, found); } }, "Cancel"));
  dialog._cancel = () => showChanges(dialog, found);
}

async function restore(dialog, files, seen) {
  if (dialog._busy) return;
  const r = await busyIn(dialog, "Restoring…", () => api("/api/running/restore",
    { method: "POST", body: JSON.stringify({ seen, sections: files }), confirmed: (a) => Array.isArray(a.restored) }));
  const e = r.failed;
  if (!e) {
    if (r.live) takeWho(r.live);
    const text = `Running settings restored: ${tabNames(r.restored)}`;
    const s = r.live?.settings;
    const again = s && (s.count || s.broken.length) ? await busyIn(dialog, "", readChanges) : null;
    if (again && !again.failed) {
      reloadConfigTabs(files);
      showChanges(dialog, again, { done: text });
    } else {
      dialog._done = true;
      dialog.close();
      reloadConfigTabs(files, dialog._tab ? { focus: "save" } : undefined);
      toast(text, "ok");
    }
    return;
  }
  if (e.outdated) return changedMeanwhile(dialog, e);
  // Every answer below 500 means that no file changed, so the tabs keep their edits.
  if (e.status < 500) return result(dialog, "Not restored", `${sentence(e.message)} No changes were made.`, ...(e.disk ? [`${e.disk.advice}, then restore again.`] : []));
  reloadConfigTabs(files);
  const states = e.disk?.sections;
  if (states) {
    const says = { changed: "has the running settings", unchanged: "not changed" };
    return result(dialog, "Only partly restored", e.message,
      el("ul", { class: "problem-list" }, ...CONFIG_TABS.filter((t) => t.file in states).map((t) =>
        el("li", {}, `${t.label}: ${says[states[t.file]] || "not known. Check it in its tab."}`))),
      warning("Do not restart the server yet. It would start with a mix of old and new settings."),
      `${e.disk.advice}, then restore again. The old files are in cfg-backups.`);
  }
  result(dialog, "Restore not confirmed", e.unconfirmed ? notKnown("the running settings were restored")
    : `${sentence(e.message)} It is not known whether the running settings were restored.`,
  "Open the list again to check. If a change is still there, it was not restored.");
}
