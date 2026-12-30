"use strict";

/* ============================================================
   Presets
   ============================================================ */
/* Mirrors PresetStore.slugify on the server so the hints show the real file name. */
function presetSlug(name) {
  return name.replace(/[^a-zA-Z0-9_-]+/g, "-").replace(/^-+|-+$/g, "").toLowerCase() || "preset";
}

/* A saved preset's buttons act on its real file, p.file from GET /api/presets.
   Its slug may differ: a file may have no name, or a stem that is not a slug. */
function presetUrl(p) {
  return `/api/presets/${encodeURIComponent(p.file)}`;
}

/* What a card and its messages call a preset: label, name, else the file name. */
function presetTitle(p) {
  return [p.label, p.name].find((v) => typeof v === "string" && v.trim()) || p.file;
}

/* "Dec 18, 1:38 PM" from an ISO timestamp; "" when absent or unparseable. */
function fmtStamp(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  if (isNaN(d.getTime())) return "";
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric" })
    + ", " + d.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
}

/* Friendly section name (from the tab list) for a config file key. */
function sectionLabel(file) {
  if (file === "settings") return "Race Options"; // presets leave out the server values of that tab
  return configLabel(file);
}

/* The saved presets as { list }. When the server did not send a list, `error` says why. */
async function readPresets() {
  try {
    const list = (await api("/api/presets"))?.presets;
    if (!Array.isArray(list) || !list.every(isRow)) throw new Error(UNREADABLE);
    return { list };
  } catch (e) { return { list: [], error: e.message }; }
}

let presetsTab = null; // { reload, heading } once the tab is drawn
let presetLoads = 0; // only the newest load may draw: an older answer can lack the last change

/* Load the list again and leave the rest of the tab, with what is typed in it, as it is. */
const reloadPresetList = () => (presetsTab ? presetsTab.reload() : loadPresets());

/* Draw the whole tab. This empties the fields. */
async function loadPresets() {
  const body = $("#body-presets");
  body.innerHTML = '<p class="muted">loading…</p>';
  presetsTab = null;
  const load = ++presetLoads;
  const first = await readPresets();
  if (load !== presetLoads) return;

  let existingSlugs, listLoaded; // the files that saving may replace, and whether they are known
  body.innerHTML = "";

  /* ---- save panel ---- */
  const savePanel = el("div", { class: "panel" });
  savePanel.appendChild(el("h2", {}, "Save a preset"));
  savePanel.appendChild(el("p", { class: "hint muted", style: "margin:0 0 14px" },
    "Saves the current race settings: race weekend, rules, assists, entry list, balance of performance and race options. Server name, passwords, car slots and network settings stay with the server."));

  const mkField = (label, tip, input) => {
    const f = el("div", { class: "field" });
    const lab = el("label", {});
    lab.appendChild(document.createTextNode(label));
    lab.appendChild(tipIcon(tip));
    f.append(lab, input);
    return f;
  };

  const nameInput = el("input", { type: "text", maxlength: "64", placeholder: "preset name, e.g. league-night" });
  const labelInput = el("input", { type: "text", maxlength: "100", placeholder: "display label, e.g. League Night" });
  const nameHint = el("p", { class: "preset-hint" });
  const overwriteHint = el("p", { class: "preset-hint warn hidden" });

  const nameField = mkField("Preset Name", "Short identifier used in the preset file name, e.g. league-night", nameInput);
  const hintBox = el("div", { class: "preset-hints" });
  hintBox.append(nameHint, overwriteHint);
  nameField.append(hintBox);
  const labelField = mkField("Display Label", "Friendly name shown in the preset list — defaults to the preset name if left blank", labelInput);
  const saveBtn = el("button", { class: "primary" }, "Save Current Race Settings as Preset");

  const refreshHints = () => {
    const raw = nameInput.value.trim();
    const slug = presetSlug(raw);
    nameHint.textContent = raw ? `Saved as presets/${slug}.json` : "";
    const warning = !raw ? "" : !listLoaded ? "⚠ List not loaded — saving asks if it exists"
      : existingSlugs.has(slug) ? `⚠ Preset “${slug}” exists — saving asks first` : "";
    overwriteHint.textContent = warning;
    overwriteHint.classList.toggle("hidden", !warning);
  };
  nameInput.addEventListener("input", refreshHints);

  saveBtn.onclick = async () => {
    const name = nameInput.value.trim();
    if (!name) { toast("Give the preset a name", "err"); nameInput.focus(); return; }
    saveBtn.disabled = true;
    try {
      const all = await api("/api/config");
      const preset = { name, label: labelInput.value.trim() || titleCase(name), configs: all };
      const send = (overwrite) => api("/api/presets", { method: "POST", body: JSON.stringify({ ...preset, overwrite }),
        confirmed: (r) => typeof r.saved === "string" });
      let res;
      try {
        res = await send(false);
      } catch (e) {
        if (e.status !== 409) throw e;
        // The list on this page may be out of date, so ask the server what would be lost.
        const slug = presetSlug(name);
        let old;
        try { old = (await api("/api/presets")).presets.find((p) => p.file === slug); } catch (e) { /* the question then shows the file name */ }
        if (!confirm(`Saving “${name}” will replace the preset “${old ? presetTitle(old) : slug}” (presets/${slug}.json). This cannot be undone.`)) return;
        res = await send(true);
      }
      toast(res.replaced ? `Preset “${name}” replaced` : `Preset “${name}” saved`, "ok");
      nameInput.value = "";
      labelInput.value = "";
      refreshHints();
      loadPresets();
    } catch (e) {
      if (e.unconfirmed) {
        // Opening the tab draws the fields again, empty. If another tab is open, that is still to come.
        const kept = presetsTab?.heading === heading && $("#tab-presets").classList.contains("active");
        reloadPresetList();
        showMessage("Preset save not confirmed", [notKnown(`the preset “${name}” was saved`),
          `Look for it under Saved presets, and at the time it was updated, before you save again.${kept ? " What you typed is still there." : ""}`],
          kept ? saveBtn : () => presetsTab?.heading);
      } else if (e.problems) showProblems("Preset not saved", e, "Open the tabs named to fix them.");
      else if (e.disk?.unchanged) {
        showMessage("Preset not saved", [
          `${e.message} Nothing was saved${e.disk.existed ? ", and the old preset is unchanged" : ""}.`,
          `${e.disk.advice}, then save again.`], saveBtn);
      }
      else toast("Save failed: " + e.message, "err");
    } finally {
      saveBtn.disabled = false;
    }
  };
  for (const input of [nameInput, labelInput]) {
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); saveBtn.click(); } });
  }

  savePanel.appendChild(el("div", { class: "preset-save-row" }, nameField, labelField, saveBtn));
  body.appendChild(savePanel);

  /* ---- saved presets ---- */
  const heading = el("h2", { tabindex: "-1" }, "Saved presets");
  const listBox = el("div");
  body.appendChild(el("div", { class: "panel" },
    el("div", { class: "panel-head" }, heading,
      el("button", { onclick: () => openImportDialog(existingSlugs) }, "Import Preset")),
    listBox));

  const reload = async (tryAgain = false) => {
    const load = ++presetLoads;
    const waiting = el("p", { class: "muted", tabindex: "-1" }, "loading…");
    listBox.replaceChildren(waiting);
    if (tryAgain) waiting.focus({ preventScroll: true }); // the button that had the focus is gone
    const answer = await readPresets();
    if (load !== presetLoads) return;
    const stayed = document.activeElement === waiting; // the user has not moved on meanwhile
    showList(answer);
    if (stayed) (listLoaded ? heading : listBox.querySelector("button")).focus({ preventScroll: true });
  };

  const showList = ({ list, error }) => {
    existingSlugs = new Set(list.map((p) => p.file));
    listLoaded = error === undefined;
    refreshHints();
    if (!listLoaded) {
      listBox.replaceChildren(
        el("div", { class: "repair-warning", role: "alert" },
          el("p", {}, "Could not load the presets"), el("p", {}, error)),
        el("button", { class: "primary", onclick: () => reload(true) }, "Try Again"));
    } else if (!list.length) {
      listBox.replaceChildren(el("p", { class: "muted" }, "No presets yet — save your first one above."));
    } else listBox.replaceChildren(...list.map(presetCard));
  };
  showList(first);
  presetsTab = { reload, heading };
}

/* One saved preset with its buttons. */
function presetCard(p) {
  const card = el("div", { class: "preset-card" });
  const info = el("div");
  info.appendChild(el("strong", {}, presetTitle(p)));
  const sections = p.configs ? Object.keys(p.configs) : [];
  const bits = [];
  if (sections.length) bits.push(`${sections.length} section${sections.length === 1 ? "" : "s"}`);
  else if (!p._error) bits.push("no race settings");
  const stamp = fmtStamp(p.updated_at || p.created_at);
  if (stamp) bits.push(`updated ${stamp}`);
  if (bits.length || p.problems || p._error) {
    const meta = el("div", { class: "preset-meta" }, bits.join(" · "));
    if (p._error) {
      if (bits.length) meta.appendChild(document.createTextNode(" · "));
      meta.appendChild(el("span", {
        class: "needs-fixing",
        title: "Delete the preset, or save it again under the same name.",
      }, "⚠ this preset file is damaged"));
    }
    if (p.problems) {
      // Counted by the server with the same check Apply and Export use.
      if (bits.length) meta.appendChild(document.createTextNode(" · "));
      meta.appendChild(el("span", {
        class: "needs-fixing",
        title: "Apply and Export will list the problems. Delete the preset, or save it again from corrected settings.",
      }, `⚠ needs fixing (${p.problems} problem${p.problems === 1 ? "" : "s"})`));
    }
    info.appendChild(meta);
  }
  if (sections.length) {
    info.appendChild(el("div", { class: "chips" }, ...sections.map((s) => el("span", { class: "chip" }, sectionLabel(s)))));
  }
  const actions = el("div", { class: "preset-actions" });
  actions.appendChild(el("button", { class: "small", onclick: (ev) => togglePreview(p, card, ev.target) }, "Preview"));
  if (sections.length && !p._error) {
    actions.appendChild(el("button", {
      class: "small",
      title: "Downloads race settings only. Includes driver names, nationalities and Steam IDs from the entry list.",
      onclick: () => exportPreset(p),
    }, "Export"));
  }
  actions.appendChild(el("button", { class: "small primary", onclick: (ev) => applyPreset(p, ev.target) }, "Apply"));
  actions.appendChild(el("button", { class: "small danger", onclick: () => deletePreset(p) }, "Delete"));
  card.append(info, actions);
  return card;
}

/* Forget cached config tabs after the live config changed, and refresh the open one. `files`: only
   these; the other tabs keep their edits. `after`: see renderEditor(). */
function reloadConfigTabs(files = CONFIG_TABS.map((t) => t.file).filter(Boolean), after = undefined) {
  for (const file of files) {
    delete loadedData[file];
    delete awaited[file]; // answers on their way can be older than the change
  }
  const tab = CONFIG_TABS.find((t) => files.includes(t.file) && $("#tab-" + t.id).classList.contains("active"));
  if (tab) loadConfig(tab.file, tab.id, after);
  askWho(true); // the settings that are not live are others now
}

/* Apply on a preset's card. `button` gets the focus afterwards: not every browser gives it to a
   button that is clicked, and then the dialog cannot return it. */
function applyPreset(p, button) {
  const dialog = el("dialog", { class: "import-dialog", "aria-labelledby": "import-title" });
  guardDialog(dialog, () => { dialog.remove(); button?.focus({ preventScroll: true }); });
  document.body.appendChild(dialog);
  return openApplyQuestion(dialog, {
    label: presetTitle(p),
    url: presetUrl(p),
    entries: p.configs?.entrylist?.entries,
    empty: !p._error && !Object.keys(p.configs || {}).length,
  });
}

/* Keep the dialog open while dialog._busy is set. A browser can close it all the same, for example
   on a second Escape or the back gesture of a phone; then it is opened again. */
function guardDialog(dialog, onClosed) {
  dialog.addEventListener("cancel", (e) => { if (dialog._busy) e.preventDefault(); });
  dialog.addEventListener("close", () => {
    if (dialog.open) return; // opened again before this event arrived
    if (dialog._busy) dialog.showModal();
    else onClosed();
  });
}

/* `text` with a full stop, unless it already ends like a sentence. */
const sentence = (text) => /[.!?]$/.test(text) ? text : text + ".";

/* True only if Docker says that the game server is not running. Asked afresh, because the sidebar
   may be out of date. False when the state is not known: no Docker, no container, an error, or no
   answer in time. A paused or restarting container counts as running, as in Docker. */
async function serverStopped() {
  const answer = api("/api/docker/status").catch(() => null);
  const late = new Promise((done) => setTimeout(() => done(null), 2000));
  const s = await Promise.race([answer, late]);
  return Boolean(s?.ok) && s.running === false && s.status !== "unknown"; // "unknown": Docker did not say
}

/* What applying `entries`, the entry list of a preset, takes away from the live one. */
async function entryListWarnings(entries, stopped) {
  if (!Array.isArray(entries)) return []; // forceEntryList alone does not replace the list
  const warnings = ["This preset has an entry list. It will replace your current one."];
  const again = "To restore them, tick your admins again in the Entry List tab " + (stopped ? "before you start the server." : "and restart.");
  // Steam IDs of the drivers in entries with the Server Admin tick.
  const admins = (list) => (Array.isArray(list) ? list : [])
    .filter((e) => isRow(e) && (e.isServerAdmin === 1 || e.isServerAdmin === true))
    .flatMap((e) => (Array.isArray(e.drivers) ? e.drivers : [])).map((d) => d?.playerID);
  try {
    const live = await api("/api/config/entrylist"); // the cached copy may be out of date
    const kept = admins(entries);
    if (admins(live?.entries).some((id) => !kept.includes(id))) {
      warnings.push(`Your current list has Server Admin ticks that this preset does not have. They will be lost. ${again}`);
    }
  } catch (e) {
    warnings.push(`Server Admin ticks in your current list may be lost. ${again}`);
  }
  return warnings;
}

/* Ask what to do with a preset, before anything is written. Apply and import share this.
   job: label, url, entries (undefined without an entry list), empty (no race settings);
   an import also has save(), which stores the preset, and back(err), for when that failed. */
async function openApplyQuestion(dialog, job) {
  const title = el("h2", { id: "import-title" }, `${job.save ? "Import" : "Apply"} “${job.label}”?`);
  // detail > 1: the second click of a double click, perhaps meant for the button that was here before.
  const closer = (label) => el("button", { type: "button", onclick: (ev) => { if (!(ev.detail > 1)) dialog.close(); } }, label);
  const cancelBtn = closer("Cancel");
  dialog.classList.add("apply-dialog");
  dialog.replaceChildren(title, el("p", { class: "muted" }, "Checking the server…"),
    el("div", { class: "dialog-actions" }, cancelBtn));
  // Open before waiting, so that a second click on Apply cannot open a second dialog.
  if (!dialog.open) dialog.showModal();
  cancelBtn.focus();

  const stopped = await serverStopped();
  const warnings = await entryListWarnings(job.entries, stopped);
  if (!dialog.open) return; // cancelled meanwhile
  // From here on nobody can type in a tab: the dialog is modal and stays open during the work.
  const unsaved = unsavedTabs();
  if (unsaved.length) {
    warnings.push(`Unsaved changes in ${unsaved.join(", ")} will be lost if you select ${stopped ? "No" : "Yes or No"}. ${job.save ? "Import Only and Cancel keep" : "Cancel keeps"} them.`);
  }

  const status = el("p", { class: "muted", role: "status" });
  const choice = (label, doing, apply, restart, attrs = {}) => el("button", { type: "button", ...attrs, onclick: async (ev) => {
    if (dialog._busy || ev.detail > 1) return;
    dialog._busy = true;
    for (const b of buttons) b.disabled = true;
    status.textContent = doing;
    let result;
    try {
      // The server may have stopped since the question was asked. Then write nothing and ask again.
      result = restart && await serverStopped() ? { askAgain: true } : await usePreset(job, apply, restart, stopped);
    } finally { dialog._busy = false; }
    if (result.done) { dialog.close(); toast(result.done, "ok"); return; }
    if (!dialog.open) dialog.showModal();
    if (result.askAgain) return openApplyQuestion(dialog, job);
    if (result.notSaved) { job.back(result.notSaved); return; }
    const closeBtn = closer("Close");
    title.textContent = result.title;
    dialog.replaceChildren(title, el("p", { class: "dialog-error", role: "alert" }, result.text),
      ...(result.err?.problems ? [problemList(result.err.problems, result.err.count)] : []),
      ...(result.more || []),
      el("div", { class: "dialog-actions" }, closeBtn));
    closeBtn.focus();
  } }, label);
  const yesBtn = choice("Yes, Apply and Restart", "Applying and restarting…", true, true,
    stopped ? { class: "unavailable", "aria-describedby": "restart-unavailable" } : { class: "primary" });
  yesBtn.disabled = stopped;
  const buttons = [
    yesBtn,
    choice("No, Apply Only", "Applying…", true, false),
    ...(job.save ? [choice("Import Only", "Importing…", false, false)] : []),
    cancelBtn, // last, and with the focus, so that pressing Enter by accident changes nothing
  ];

  dialog.replaceChildren(
    title,
    ...(job.empty ? [el("p", {}, "This preset has no race settings, so applying it changes nothing.")] : []),
    stopped ? el("p", { class: "dialog-warning", id: "restart-unavailable" },
      "⚠ Restarting is disabled because the server is currently not running.")
      : el("p", { class: "dialog-warning" },
        "⚠ Selecting Yes will restart the server. Anyone connected will be disconnected and the current session will end."),
    el("p", {}, stopped ? "Selecting No will apply the settings. They will take effect when the server is started."
      : "Selecting No will apply the settings, but they won't take effect until the server is restarted."),
    ...(job.save ? [el("p", {}, "Selecting Import Only will save the preset to your list. Your current settings will not change.")] : []),
    ...warnings.map((w) => el("p", { class: "dialog-warning" }, `⚠ ${w}`)),
    status, el("div", { class: "dialog-actions" }, ...buttons));
  cancelBtn.focus({ preventScroll: true }); // on a small screen the text must be read first
  dialog.scrollTop = 0;
}

/* Save (import only), apply, restart: each step only after the one before it worked. `stopped`:
   the server was not running when the question was asked. Returns
   { done: message }, { notSaved: error }, or { title, text, err, more } to show in the dialog, where
   `more` are elements below the text. */
async function usePreset(job, apply, restart, stopped) {
  if (job.save) {
    try { await job.save(); } catch (e) { return { notSaved: e }; }
    loadPresets();
    if (!apply) return { done: `Preset “${job.label}” imported` };
  }

  let res;
  try {
    res = await api(`${job.url}/apply`, { method: "POST", confirmed: (r) => Array.isArray(r.applied) });
  } catch (e) {
    if (e.unconfirmed) { // applied or not, so the tabs load their files again
      reloadConfigTabs();
      $$(".preset-card").forEach(closePreview); // the user is told to check with Preview, so it must compare again
      return { title: "Apply not confirmed",
        text: `${job.save ? "The preset was imported. " : ""}${notKnown(`“${job.label}” was applied`)} The server was not restarted.`,
        more: [el("p", {}, "To check, select Preview on the preset. If it shows no changes, the preset was applied."),
          el("p", {}, "Check before you apply it again or restart the server.")] };
    }
    const reason = e.status === 404 ? "The preset no longer exists" : e.message;
    // Every answer below 500 means that no file changed, so the tabs keep their edits.
    if (e.status < 500) {
      const unsaved = unsavedTabs();
      return { title: "Preset not applied", err: e,
        more: e.disk ? [el("p", {}, `${job.save ? "The preset is in your list. " : ""}${e.disk.advice}, then apply ${job.save ? "it there" : "the preset again"}.`
          + (unsaved.length ? ` Your unsaved changes in ${unsaved.join(", ")} are still there.` : ""))] : [],
        text: `${job.save ? "The preset was imported, but it was not applied. " : ""}${sentence(reason)}${e.problems ? "" : " No changes were made."} The server was not restarted.` };
    }
    // After anything else, such as a lost connection, some or all of the files can be new. An open
    // tab must not save its old values over them.
    reloadConfigTabs();
    const found = e.disk?.sections;
    if (found) {
      const says = { changed: "has the preset's settings", unchanged: "not changed" };
      return { title: "Preset only partly applied",
        text: `${job.save ? "The preset was imported, but only partly applied. " : ""}${e.message} The server was not restarted.`,
        more: [
          el("ul", { class: "problem-list" }, ...CONFIG_TABS.filter((t) => t.file in found).map((t) =>
            el("li", {}, `${sectionLabel(t.file)}: ${says[found[t.file]] || "not known. Check it in its tab."}`))),
          el("p", { class: "dialog-warning" }, "⚠ Do not restart the server yet. It would start with a mix of old and new settings."),
          el("p", {}, `${e.disk.advice}, then apply the preset again. The old files are in cfg-backups.`)] };
    }
    return { title: "Apply failed",
      text: `${job.save ? "The preset was imported, but applying it failed" : "Applying the preset failed"}: ${sentence(reason)} Some settings may already have changed. Check them in their tabs. The server was not restarted.` };
  }
  reloadConfigTabs();
  if (!restart) {
    const updated = ` — updated: ${res.applied.join(", ") || "nothing"}`;
    const next = !res.applied.length ? ""
      : stopped ? " The new settings take effect when the server is started." : " Restart the server to use the new settings.";
    return { done: `${job.save ? "Imported and applied" : "Applied"} “${job.label}”${updated}.${next}` };
  }

  let problem = "";
  try {
    const r = await dockerAction("restart");
    if (!r.ok) problem = r.error || "no response from Docker";
  } catch (e) { problem = e.message; }
  askAgain();
  if (!problem) return { done: `“${job.label}” is now active. The server is restarting.` };
  return { title: "Restart not confirmed",
    text: `The preset was ${job.save ? "imported and " : ""}applied, but the restart was not confirmed: ${sentence(problem)} Check the server status on the Dashboard.` };
}

/* Download a preset as a portable file. Uses fetch rather than a plain link so
   errors become a message and an expired session goes to the login page. */
async function exportPreset(p) {
  try {
    const r = await fetch(`${presetUrl(p)}/export`);
    if (r.status === 401) { window.location.href = "/login"; return; }
    if (!r.ok) {
      const body = await r.json().catch(() => ({}));
      throw apiError(r.status, body);
    }
    const url = URL.createObjectURL(await r.blob());
    const a = el("a", { href: url, download: `${presetSlug(p.file)}.accpreset.json` });
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
    toast(`Exported “${presetTitle(p)}”`, "ok");
  } catch (e) {
    if (e.problems) showProblems("Preset not exported", e);
    else toast("Export failed: " + e.message, "err");
  }
}

/* ---- import dialog ---- */
const MAX_IMPORT_BYTES = 1024 * 1024; // same limit as preset_transfer.py

/* Choose a file and name it. The server checks it, then openApplyQuestion() asks what to
   do with it. A 409 adds the slug to existingSlugs. */
function openImportDialog(existingSlugs) {
  const dialog = el("dialog", { class: "import-dialog", "aria-labelledby": "import-title" });

  // Without this, a file dropped outside the drop zone replaces the whole app.
  const blockDrop = (e) => e.preventDefault();
  window.addEventListener("dragover", blockDrop);
  window.addEventListener("drop", blockDrop);
  guardDialog(dialog, () => {
    window.removeEventListener("dragover", blockDrop);
    window.removeEventListener("drop", blockDrop);
    dialog.remove();
  });

  let file = null;
  let uploading = false;

  const fileInput = el("input", { type: "file", accept: ".json,application/json", class: "hidden" });
  const chooseBtn = el("button", { type: "button", onclick: () => fileInput.click() }, "Choose File");
  const fileName = el("p", { class: "import-file muted" }, "No file chosen");
  const dropZone = el("div", { class: "drop-zone" },
    el("p", {}, "Drag a preset file here, or choose a file"), chooseBtn, fileInput, fileName);

  const nameInput = el("input", { type: "text", id: "import-name", maxlength: "64", placeholder: "preset name, e.g. league-night" });
  const nameHint = el("p", { class: "preset-hint" });
  const labelInput = el("input", { type: "text", id: "import-label", maxlength: "100", placeholder: "display label, e.g. League Night" });

  const replaceText = el("p", { class: "preset-hint warn" });
  const replaceBox = el("input", { type: "checkbox", id: "import-replace" });
  const replaceWarning = el("div", { class: "replace-warning hidden" }, replaceText,
    el("div", { class: "toggle-row" }, replaceBox, el("label", { for: "import-replace" }, "Replace existing preset")));

  const errorLine = el("p", { class: "dialog-error hidden", role: "alert" });
  const problemsBox = el("div");
  const importBtn = el("button", { type: "button", class: "primary" }, "Import");
  const cancelBtn = el("button", { type: "button", onclick: () => dialog.close() }, "Cancel");
  const fields = el("fieldset", {}, dropZone,
    el("div", { class: "field" }, el("label", { for: "import-name" }, "Preset Name"), nameInput, nameHint),
    el("div", { class: "field" }, el("label", { for: "import-label" }, "Display Label (optional)"), labelInput),
    replaceWarning);

  /* `err` with a problem list adds the list under the message. */
  const showError = (msg, err = null) => {
    errorLine.textContent = msg;
    errorLine.classList.toggle("hidden", !msg);
    problemsBox.replaceChildren(...(msg && err?.problems ? [problemList(err.problems, err.count)] : []));
  };
  const refresh = () => {
    const name = nameInput.value.trim();
    const slug = presetSlug(name);
    const clash = Boolean(name) && existingSlugs.has(slug);
    nameHint.textContent = name ? `Saved as presets/${slug}.json` : "";
    replaceText.textContent = clash ? `⚠ A preset named “${slug}” already exists` : "";
    replaceWarning.classList.toggle("hidden", !clash);
    fileName.textContent = file ? file.name : "No file chosen";
    fields.disabled = uploading;
    importBtn.disabled = uploading || !file || !name || (clash && !replaceBox.checked);
    importBtn.textContent = uploading ? "Checking…" : "Import";
  };
  const nameChanged = () => { replaceBox.checked = false; refresh(); };

  const typed = new Set(); // fields the user filled in; choosing a file never changes these
  const prefill = (info) => {
    for (const [input, value] of [[nameInput, info?.name], [labelInput, info?.label]]) {
      if (!typed.has(input)) input.value = typeof value === "string" ? value.trim().slice(0, input.maxLength) : "";
    }
  };

  const selectFile = async (picked) => {
    let problem = "";
    if (!picked.name.toLowerCase().endsWith(".json")) problem = "Choose a preset file with a name ending in .json";
    else if (picked.size > MAX_IMPORT_BYTES) problem = "The file is too large (limit 1 MB)";
    file = problem ? null : picked;
    replaceBox.checked = false; // the user agreed to it for the previous file
    if (!problem) prefill(null); // forget what the previous file filled in
    showError(problem);
    refresh();
    if (problem) return;

    let text;
    try {
      text = await picked.text();
    } catch (e) { // e.g. a folder, or a file deleted since it was chosen
      if (file !== picked) return;
      file = null;
      showError("The file could not be read");
      refresh();
      return;
    }
    if (file !== picked) return; // another file was chosen meanwhile
    let info;
    try { info = JSON.parse(text)?.preset; } catch (e) { /* the server gives the final answer */ }
    prefill(info);
    refresh();
  };

  fileInput.addEventListener("change", () => {
    const picked = fileInput.files[0];
    if (picked) selectFile(picked);
    fileInput.value = ""; // so that choosing the same file again fires "change"
  });
  dropZone.addEventListener("dragover", () => dropZone.classList.toggle("dragging", !uploading));
  dropZone.addEventListener("dragleave", (e) => {
    if (!dropZone.contains(e.relatedTarget)) dropZone.classList.remove("dragging");
  });
  dropZone.addEventListener("drop", (e) => {
    dropZone.classList.remove("dragging");
    const dropped = e.dataTransfer.files;
    if (uploading || !dropped.length) return;
    if (dropped.length > 1) showError("Choose one file at a time");
    else selectFile(dropped[0]);
  });
  nameInput.addEventListener("input", nameChanged);
  replaceBox.addEventListener("change", refresh);
  for (const input of [nameInput, labelInput]) {
    input.addEventListener("input", () => { if (input.value.trim()) typed.add(input); else typed.delete(input); });
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); importBtn.click(); } });
  }

  const failed = (e, more = "", what = "Import failed") => {
    uploading = false;
    if (e.status === 409) { existingSlugs.add(presetSlug(nameInput.value.trim())); replaceBox.checked = false; }
    refresh();
    showError(`${what}: ${more ? sentence(e.message) + more : e.message}`, e);
  };

  importBtn.onclick = async () => {
    const name = nameInput.value.trim();
    const label = labelInput.value.trim() || titleCase(name);
    const fd = new FormData(); // sent twice, so that what is saved is what was checked
    // Empty headers: the browser must set the multipart boundary itself. A reply without a slug
    // must stop the import: applying could then use an older preset with this name.
    const send = (path) => api(path, { method: "POST", body: fd, headers: {},
      confirmed: (r) => [r.slug, r.label].every((v) => v && typeof v === "string") });
    uploading = true;
    showError("");
    refresh();
    try {
      fd.append("file", new Blob([await file.arrayBuffer()]), file.name);
      fd.append("name", name);
      fd.append("label", label);
      fd.append("overwrite", String(replaceBox.checked));
      const found = await send("/api/presets/import/check");
      if (!dialog.open) return; // cancelled; nothing was saved
      openApplyQuestion(dialog, {
        label: found.label,
        url: `/api/presets/${found.slug}`,
        entries: found.has_entries ? [] : undefined, // an import never brings Server Admin ticks
        save: () => send("/api/presets/import"),
        back: (e) => {
          dialog.classList.remove("apply-dialog");
          dialog.replaceChildren(...form);
          if (e.unconfirmed) {
            failed(e, " The preset may have been saved. Nothing was applied and the server was not restarted."
              + " Select Cancel and look for it in the list before you import again.", "Import not confirmed");
            reloadPresetList();
            return;
          }
          const refused = e.status < 500;
          failed(e, refused && e.disk ? ` Nothing was saved or applied, and the server was not restarted. ${e.disk.advice}, then import again.`
            : refused ? " Nothing was saved or applied."
            : " The preset may have been saved. Nothing was applied and the server was not restarted.");
          if (!refused) loadPresets();
        },
      });
    } catch (e) { failed(e); }
  };

  const form = [
    el("h2", { id: "import-title" }, "Import preset"),
    el("p", { class: "hint muted" }, "Checks the file, then asks what to do with it. Nothing is saved before you choose."),
    fields, errorLine, problemsBox,
    el("div", { class: "dialog-actions" }, cancelBtn, importBtn)];
  dialog.append(...form);
  refresh();
  document.body.appendChild(dialog);
  dialog.showModal();
}

async function deletePreset(p) {
  if (!confirm(`Delete preset “${presetTitle(p)}”? This cannot be undone.`)) return;
  try {
    await api(presetUrl(p), { method: "DELETE", confirmed: (r) => typeof r.deleted === "string" });
    toast("Preset deleted", "ok");
    loadPresets();
  } catch (e) {
    if (e.unconfirmed) {
      reloadPresetList();
      showMessage("Delete not confirmed", [notKnown(`the preset “${presetTitle(p)}” was deleted`),
        "Look for it under Saved presets before you delete it again."], presetsTab?.heading);
      return;
    }
    if (e.status !== 404) { toast("Delete failed: " + e.message, "err"); return; }
    toast(`“${presetTitle(p)}” no longer exists. It was removed from the list.`, "err");
    loadPresets();
  }
}

/* A config value as the comparisons show it: as the form does for a tick box or a list to pick from,
   else as it is stored. `exact` shows text in quotes, for text in lists. */
function fmtVal(v, { field, exact = false } = {}) {
  if (v == null || (v === "" && !exact)) return "—";
  if (field?.type === "toggle" && [0, 1, true, false].includes(v)) return Number(v) ? "On" : "Off";
  if (field?.options) {
    const options = optionsOf(field), value = listValue(options, field.flag && typeof v === "boolean" ? Number(v) : v);
    const option = options.find(([o]) => o === value);
    if (option) return option[1];
  }
  return typeof v === "string" && !exact ? prettyName(v) : JSON.stringify(v);
}
const cutText = (s) => (s.length > 60 ? s.slice(0, 57) + "…" : s);

/* The texts [old, new] of each change of one row. They are chosen together, so that values which
   differ do not look alike: texts that differ only in spaces, line breaks and the like are quoted,
   and long values are not cut if that would hide where they differ. */
function rowTexts(changes) {
  const strings = new Set(changes.filter((c) => !c.secret).flatMap((c) => [c.before, c.after]).filter((v) => typeof v === "string"));
  const quoted = new Set([...strings].map((s) => s.replace(/\s/g, ""))).size < strings.size;
  // In quotes, a space is the only white space that stands for itself.
  const quote = (s) => JSON.stringify(s).replace(/[^\S ]/g, (c) => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"));
  const full = changes.map(({ field, before, after, inList, secret }) => {
    if (secret) return [];
    let texts = [before, after].map((v) => (quoted && typeof v === "string" ? quote(v) : fmtVal(v, { field, exact: inList })));
    // Different in the file but alike in the form, such as true and 1: say what the file has.
    if (texts[0] === texts[1]) texts = [before, after].map((v) => (v == null ? "—" : fmtVal(v, { exact: true })));
    return texts;
  });
  const all = new Set(full.flat());
  return new Set([...all].map(cutText)).size < all.size ? full : full.map((texts) => texts.map(cutText));
}

/* One change as a row: name, then old → new (or just new + a "new" tag). `change` comes from
   changesIn(). how: `tag` says whose change it is; `words` adds the words that a screen reader needs,
   and a tag for a setting that is gone. `second`: another change of the same setting, as [change, how]. */
function diffRow(change, how = {}, second = null) {
  const row = el("div", { class: "diff-row" }, el("span", { class: "diff-key" }, change.name));
  const sides = [[change, how], ...(second ? [second] : [])];
  const texts = rowTexts(sides.map(([c]) => c));
  const vals = sides.map(([c, h], i) => diffVals(c, texts[i], h));
  row.appendChild(second ? el("div", { class: "diff-sides" }, ...vals) : vals[0]);
  return row;
}

function diffVals({ before, secret }, texts, { tag, words } = {}) {
  const vals = el("span", { class: "diff-vals" });
  const add = (cls, text) => vals.append(el("span", { class: cls }, text));
  const say = (text) => { if (words) add("sr-only", text); };
  if (secret) add("diff-new", "changed (not shown)");
  else {
    if (before != null) {
      say("from ");
      add("diff-old", texts[0]);
      // With the words that are read instead, the arrow is for the eye only.
      vals.append(el("span", { class: "diff-arrow", ...(words ? { "aria-hidden": "true" } : {}) }, "→"));
      say(" to ");
    }
    add("diff-new", texts[1]);
    if (before == null) add("diff-tag", "new");
    if (words && texts[1] === "—") add("diff-tag gone", "removed");
  }
  if (tag) add("diff-tag " + tag, tag);
  return vals;
}

/* The changes between two values of the setting `key`, as [{ name, field, before, after, secret,
   inList }]. `fields` are the settings of its level, see fieldsOf(). Names are the labels of the form;
   a setting without one keeps its own name. Lists of rows are compared row by row, by position,
   because a save or an apply replaces the whole list: "Entry 2 › Driver 1 › Nationality", 2, 14.
   `same` compares two values. */
const ROW_NAMES = { entries: "Entry", sessions: "Session", drivers: "Driver" };
const sameJson = (a, b) => (a == null && b == null) || JSON.stringify(a) === JSON.stringify(b);
function changesIn(fields, key, before, after, same = sameJson, prefix = "") {
  const field = fields?.find((f) => f.key === key);
  const change = (name, a, b, more) => ({ name: prefix + name, before: a, after: b, inList: prefix !== "", ...more });
  if (same(before, after)) return [];
  if (!ROW_NAMES[key] || !Array.isArray(before) || !Array.isArray(after)) {
    return [change(field?.label || key, before, after, { field, secret: isPassword(key) })];
  }
  const out = [];
  for (let i = 0; i < Math.max(before.length, after.length); i++) {
    const [a, b, name] = [before[i], after[i], `${ROW_NAMES[key]} ${i + 1}`];
    if (same(a, b)) continue;
    if (isRow(a) && isRow(b)) {
      for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) out.push(...changesIn(field?.fields, k, a[k], b[k], same, `${prefix}${name} › `));
    } else out.push(change(name, a, b, { inList: true }));
  }
  return out;
}
const MAX_PREVIEW_ROWS = 50; // per section

/* Close the preview of a card. False if there is none. An answer that it still waits for is not shown. */
function closePreview(card) {
  const box = card.querySelector(".preview");
  if (!box) return false;
  box.remove();
  card.querySelector(".preset-actions button").textContent = "Preview"; // the first one, "Hide" until now
  return true;
}

async function togglePreview(p, card, btn) {
  if (closePreview(card)) return;
  btn.textContent = "Hide";
  const box = el("div", { class: "preview preset-diff" }, el("div", { class: "muted" }, "comparing with current config…"));
  card.appendChild(box);
  if (p._error) { // the server could not read the preset file, so there is nothing to compare
    box.replaceChildren(el("div", { class: "dialog-warning" },
      "This preset file is damaged, so it cannot be compared or applied. To remove it from the list, click Delete."));
    return;
  }
  try {
    const current = await api("/api/config");
    box.innerHTML = "";
    let changes = 0;
    let unreadable = 0;
    for (const [section, values] of Object.entries(p.configs || {})) {
      const cur = current[section] || {};
      if (cur && typeof cur === "object" && "_error" in cur) { // the live file is not valid JSON
        unreadable++;
        box.appendChild(el("div", { class: "diff-section" }, sectionLabel(section)));
        box.appendChild(el("div", { class: "dialog-warning" },
          `Current ${sectionLabel(section)}: ${cur._error}. Applying this preset will be refused until the file is fixed.`));
        continue;
      }
      const rows = [];
      for (const [key, val] of Object.entries(values || {})) {
        const fields = fieldsOf(section), field = fields.find((f) => f.key === key);
        if (!(key in cur)) rows.push({ name: field?.label || key, field, before: null, after: val });
        else rows.push(...changesIn(fields, key, cur[key], val));
      }
      if (!rows.length) continue;
      changes += rows.length;
      box.appendChild(el("div", { class: "diff-section" }, sectionLabel(section)));
      if (!(section in current)) { // the answer leaves out the files that do not exist
        box.appendChild(el("div", { class: "muted" }, `The file ${section}.json does not exist. Applying will create it.`));
      }
      for (const r of rows.slice(0, MAX_PREVIEW_ROWS)) box.appendChild(diffRow(r));
      if (rows.length > MAX_PREVIEW_ROWS) box.appendChild(el("div", { class: "muted" }, `…and ${rows.length - MAX_PREVIEW_ROWS} more`));
    }
    if (changes) {
      box.appendChild(el("div", { class: "diff-note muted" },
        `${changes} change${changes === 1 ? "" : "s"} — everything else stays as it is.`));
    } else if (!unreadable) {
      box.appendChild(el("div", { class: "muted" }, "No changes — the preset matches the current config."));
    }
  } catch (e) {
    box.innerHTML = "";
    box.appendChild(el("div", {}, "⚠ " + e.message));
  }
}
