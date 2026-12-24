# One dialog for Apply and Import: technical design

Status: approved on 2026-12-22. Written against commit `f691135` on 2026-12-22. Covers [#10](https://github.com/Crooked-One/matts-acc-manager/issues/10), [#20](https://github.com/Crooked-One/matts-acc-manager/issues/20) and [#39](https://github.com/Crooked-One/matts-acc-manager/issues/39).

Test plan: [apply-dialog-test-plan.md](apply-dialog-test-plan.md).

## 1. Summary

Apply on a preset's card and Import ask the same question before anything is written:

| Button | Saves the preset (import) | Writes the live config | Restarts the server |
| --- | --- | --- | --- |
| Yes, Apply and Restart | Yes | Yes | Yes |
| No, Apply Only | Yes | Yes | No |
| Import Only (import only) | Yes | No | No |
| Cancel (has the focus) | No | No | No |

While the game server is not running, "Yes, Apply and Restart" is disabled and grey, and a warning says why. The other buttons work as in the table. The new settings then take effect when the server is started.

The dialog warns, only when it is true, that the entry list is replaced, that Server Admin ticks are lost, and that config tabs hold unsaved changes. An import is first checked by the server without being saved, so a bad file is reported before the question.

What never happens:

- Cancel, Escape or closing the dialog at the question writes nothing: no preset, no config, no log line, no restart.
- The server is not restarted after an import or an apply that failed.
- Yes does not start a server that is known to be stopped.
- After an apply that may have written something, an open config tab cannot save its old values over the preset's (#39). Section 5.5 lists two rare gaps that remain.

**Out of scope:** making an apply all or nothing (#23), the restart timeout (#24), showing that saved settings are not live (#36), unreadable replies in general (#41), and other button texts. Section 7 says where they touch this.

## 2. Decisions

| Topic | Decision | Alternative, and why not | Decided by |
| --- | --- | --- | --- |
| Buttons, what they do, focus on Cancel | The table above | | User |
| Check before the import question | A new route, `POST /api/presets/import/check`, that shares its code with the import | A `check` field on the import route. A server that does not know the field would ignore it and save the preset; a missing route fails safely | User (that it is checked), Design (how) |
| Name taken between the check and the save | The save checks again. The import form comes back with "already exists" and the Replace box. Nothing is saved or applied | Trust the check. It would overwrite a preset nobody agreed to replace | Design |
| What is saved | A copy of the file, made for the check and sent again for the save | Send the file from disk twice. It could have changed in between | Design |
| When an apply may have written something (#39) | Any failure except an answer below HTTP 500. The open tabs then reload | Compare each file with what the tab loaded, and reload only if it changed. It keeps edits in more cases, but cannot tell anything while the network is down, and the user has already agreed to lose them | User (reload), Design (rule) |
| Unsaved edits | Each tab can say whether it holds any. The warning names the tabs | Compare each form with the file. Forms add defaults, so untouched tabs would be named too | User (warning), Design (how) |
| Which tabs lose their edits | All of them, as today, also those the preset does not touch | Reload only the sections the preset has. Better, but a change of its own | Design |
| Admin ticks | Warn when a driver ticked in the live list is not ticked in the preset's list | Say it for every preset with an entry list. That is wrong for presets saved on this server, which keep their ticks | User (only when it applies), Design (rule) |
| Closing while work is running | Not possible: Escape does nothing until the result is in. A restart that Docker does not answer takes 45 seconds. If the server never answers at all, reloading the page is the way out | Let it close, as today. The user could then type in a tab that is about to reload, which is what breaks #39 | Design |
| Second click of a double click | Presses no button of the dialog, not even Cancel or Close | Guard only the buttons that write. A double click on Import could then cancel it, and one on Yes could close a failure message unread | Design |
| Failures after the question | Stay in the dialog until closed | A toast, as Apply uses today. It disappears after 3.5 seconds | Design |
| Server not running | Yes is disabled, in a different colour, with a warning that says why | Let Yes start it, because Docker's restart does that | User |
| Which states count as not running | Docker answers and says `Running: false`: created, exited, dead, removing. Paused and restarting containers count as running, as in Docker | Go by the status text. A new or unknown word would then need a guess | Design |
| State not known | Yes stays enabled and nothing is said about the server. If the restart then fails, the dialog says so | Disable Yes. A slow or failed status answer does not mean that the server is stopped, and would block a restart that may well work | Design |
| Waiting for the state | 2 seconds at most, then it counts as not known | Wait for the app's own Docker limit for a status request, 15 seconds. Too long for a dialog to open | Design |
| Server stops while the dialog is open | Yes asks for the state again before it writes anything. If the server is not running, nothing is saved, applied or started, and the question comes back with Yes disabled | Apply and skip the restart. That is not what the user chose | Design |
| Preset with no race settings | The dialog says that applying it changes nothing. The buttons still do what they say | Hide Yes. A special case for a rare card | Design |

## 3. How a request flows

**Apply:** click, read the server's state, read the live entry list if the preset has one, question, apply, reload the tabs, restart.

**Import:** choose the file and name, check, read the server's state and the entry list as for Apply, question, save, apply, reload the tabs, restart.

After Yes, the server's state is read once more before the first write.

Each step runs only if the one before it worked. The presets, the config and the activity log are not changed before the question is answered.

## 4. Backend

The code in sections 4 to 6 is applied with `python3 docs/qa_run.py apply docs/apply-dialog-design.md`.

Both import routes use one function, so the import accepts what the check accepted.

```python file=app/main.py
<<<<<<<
@app.post("/api/presets/import")
def presets_import(
    request: Request,
    file: UploadFile = File(...),
    name: str = Form(""),
    label: str = Form(""),
    overwrite: bool = Form(False),
):
    """Save an uploaded portable file as a preset. Never touches the live config."""
    try:
=======
def _import_preset(file: UploadFile, name: str, label: str, overwrite: bool, *, save: bool) -> dict:
    """Check an uploaded portable file and its name, and store it as a preset if `save` is set.
    One function for both, so that the import accepts whatever the check accepted."""
    try:
>>>>>>>
<<<<<<<
            raise HTTPException(409, f"A preset named “{slugify(name)}” already exists")
        presets.save({"name": name, "label": label, "configs": configs})
    except ConfigProblems as e:
        raise _refused(e, "The preset was not imported. Some settings in the file are not valid.") from e
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    activity.record("imported preset", detail=name, user=_user(request))
    # Only an entries list replaces the live one; forceEntryList alone does not.
    return {"name": name, "slug": slugify(name), "label": label,
            "sections": list(configs), "replaced": replacing,
            "has_entries": "entries" in configs.get("entrylist", {})}
=======
            raise HTTPException(409, f"A preset named “{slugify(name)}” already exists")
        if save:
            presets.save({"name": name, "label": label, "configs": configs})
    except ConfigProblems as e:
        raise _refused(e, "The preset was not imported. Some settings in the file are not valid.") from e
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    # Only an entries list replaces the live one; forceEntryList alone does not.
    return {"name": name, "slug": slugify(name), "label": label,
            "sections": list(configs), "replaced": replacing,
            "has_entries": "entries" in configs.get("entrylist", {})}


@app.post("/api/presets/import/check")
def presets_import_check(
    file: UploadFile = File(...),
    name: str = Form(""),
    label: str = Form(""),
    overwrite: bool = Form(False),
):
    """The answer an import would get, without saving anything."""
    return _import_preset(file, name, label, overwrite, save=False)


@app.post("/api/presets/import")
def presets_import(
    request: Request,
    file: UploadFile = File(...),
    name: str = Form(""),
    label: str = Form(""),
    overwrite: bool = Form(False),
):
    """Save an uploaded portable file as a preset. Never touches the live config."""
    result = _import_preset(file, name, label, overwrite, save=True)
    activity.record("imported preset", detail=result["name"], user=_user(request))
    return result
>>>>>>>
```

| Request | Result | Status |
| --- | --- | --- |
| Check a good file with a free name | The import's answer; nothing written or logged | 200 |
| Check a name that is taken, without `overwrite` | "A preset named … already exists" | 409 |
| Check a name that is taken, with `overwrite` | `replaced: true`, meaning that it would be replaced; the old preset is unchanged | 200 |
| Check a bad file | The import's message and problem list | 422 |
| Not signed in | | 401 |

The import and apply routes answer as before.

**Trap:** the page treats every answer to an apply below 500 as "nothing was written". `presets_apply` refuses before `store.write_many()`, its first write. After that call, answer below 500 only if it is certain that no file changed ([safe-config-writes-design.md](safe-config-writes-design.md) 4.3).

## 5. Frontend

All in `app/static/app.js`. `openApplyQuestion()` and `usePreset()` replace `showImportResult()` and `activatePreset()`.

### 5.1 Knowing which tabs hold unsaved edits

`renderEditor()` already keeps what both views held when they were last in line, but switching views moves that point. So `carried` remembers that a switch carried unsaved changes over. Each editor puts a function in `unsavedIn` that the dialog can ask.

```js file=app/static/app.js
<<<<<<<
const loadedData = {}; // file name -> last loaded JSON
=======
const loadedData = {}; // file name -> last loaded JSON
const unsavedIn = {}; // file name -> function: does its tab hold changes that were not saved?
>>>>>>>
<<<<<<<
  const body = $("#body-" + tabId);
  body.innerHTML = '<p class="muted">loading…</p>';
  let data;
=======
  const body = $("#body-" + tabId);
  delete unsavedIn[name]; // it reads the controls that are removed here
  body.innerHTML = '<p class="muted">loading…</p>';
  let data;
>>>>>>>
<<<<<<<
  let text, values, saved = data;
=======
  // `carried`: a switch between the views carried changes over that are still not saved.
  let text, values, carried = false, saved = data;
>>>>>>>
<<<<<<<
        data = saved = out;
        deleted.clear();
=======
        data = saved = out;
        carried = false;
        deleted.clear();
>>>>>>>
<<<<<<<
      ta.value = JSON.stringify(now, null, 2);
      inLine();
=======
      ta.value = JSON.stringify(now, null, 2);
      inLine();
      carried = true;
>>>>>>>
<<<<<<<
      buildForm();
      inLine();
      const filledIn = JSON.parse(values);
=======
      buildForm();
      inLine();
      carried = true;
      const filledIn = JSON.parse(values);
>>>>>>>
<<<<<<<
  } else inLine(); // collectForm() finds the controls only once they are in the page
}
=======
  } else {
    inLine(); // collectForm() finds the controls only once they are in the page
    // A number field that holds "1e" reads as empty, so it is looked at separately.
    unsavedIn[name] = () => carried || (jsonShown() ? ta.value !== text
      : formValues() !== values || unreadableNumbers(name, formWrap).length > 0);
  }
}

/* Labels of the config tabs with unsaved changes. A tab that is not in loadedData is loaded again
   when it is opened, so whatever it still holds is already lost. */
function unsavedTabs() {
  return CONFIG_TABS.filter((t) => t.file in loadedData && unsavedIn[t.file]?.()).map((t) => t.label);
}
>>>>>>>
```

| Tab | Counts as unsaved |
| --- | --- |
| Changed in the form or in Advanced JSON, also when the text is not valid JSON or a number cannot be read | Yes |
| Changed, then switched to the other view | Yes, until it is saved. Also if the user changed it back after switching |
| Only an empty driver row added | No. Saving leaves it out |
| Being saved when the dialog opens | Yes. The save could still fail |
| A save was refused | Yes |
| In repair mode (the file is not valid JSON) | No. That text is lost anyway as soon as the tab is opened again (section 7), so Cancel could not keep it |
| Never opened, or could not be loaded | No |

### 5.2 The dialog and the steps

```js file=app/static/app.js
<<<<<<<
  if (r.status === 401) { window.location.href = "/login"; throw new Error("Not authenticated"); }
=======
  if (r.status === 401) { window.location.href = "/login"; throw Object.assign(new Error("Not authenticated"), { status: 401 }); }
>>>>>>>
<<<<<<<
async function applyPreset(p) {
  try {
    const res = await api(`${presetUrl(p)}/apply`, { method: "POST" });
    toast(`Applied “${presetTitle(p)}” — updated: ${(res.applied || []).join(", ") || "nothing"}`, "ok");
    reloadConfigTabs();
  } catch (e) {
    // A refusal with problems wrote nothing, so the tabs need no reload.
    if (e.problems) showProblems("Preset not applied", e);
    else toast("Apply failed: " + e.message, "err");
  }
}

=======
/* Apply on a preset's card. */
function applyPreset(p) {
  const dialog = el("dialog", { class: "import-dialog", "aria-labelledby": "import-title" });
  guardDialog(dialog, () => dialog.remove());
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
   { done: message }, { notSaved: error }, or { title, text, err } to show in the dialog. */
async function usePreset(job, apply, restart, stopped) {
  if (job.save) {
    try { await job.save(); } catch (e) { return { notSaved: e }; }
    loadPresets();
    if (!apply) return { done: `Preset “${job.label}” imported` };
  }

  let res;
  try {
    res = await api(`${job.url}/apply`, { method: "POST" });
  } catch (e) {
    const reason = e.status === 404 ? "The preset no longer exists" : e.message;
    // Every answer below 500 is given before the first file is written, so the tabs keep their edits.
    if (e.status < 500) {
      return { title: "Preset not applied", err: e,
        text: `${job.save ? "The preset was imported, but it was not applied. " : ""}${sentence(reason)}${e.problems ? "" : " No changes were made."} The server was not restarted.` };
    }
    // Anything else, such as a disk error or a lost connection, can come after some or all of the
    // files were written. An open tab must not save its old values over them.
    reloadConfigTabs();
    return { title: "Apply failed",
      text: `${job.save ? "The preset was imported, but applying it failed" : "Applying the preset failed"}: ${sentence(reason)} Some settings may already have changed. Check them in their tabs. The server was not restarted.` };
  }
  reloadConfigTabs();
  if (!restart) {
    const updated = res.applied ? ` — updated: ${res.applied.join(", ") || "nothing"}` : "";
    const next = res.applied?.length === 0 ? ""
      : stopped ? " The new settings take effect when the server is started." : " Restart the server to use the new settings.";
    return { done: `${job.save ? "Imported and applied" : "Applied"} “${job.label}”${updated}.${next}` };
  }

  let problem = "";
  try {
    const r = await api("/api/docker", { method: "POST", body: JSON.stringify({ action: "restart" }) });
    if (!r.ok) problem = r.error || "no response from Docker";
  } catch (e) { problem = e.message; }
  setTimeout(loadDockerStatus, 1500);
  if (!problem) return { done: `“${job.label}” is now active. The server is restarting.` };
  return { title: "Restart not confirmed",
    text: `The preset was ${job.save ? "imported and " : ""}applied, but the restart was not confirmed: ${sentence(problem)} Check the server status on the Dashboard.` };
}

>>>>>>>
```

The old `notice()` box existed for results that arrived after its dialog was closed. That can no longer happen, so it goes:

```js file=app/static/app.js
<<<<<<<
/* A failure the user must not miss: unlike a toast, it stays until dismissed. */
function notice(msg) {
  let box = $("#notices");
  if (!box) { box = el("div", { id: "notices" }); document.body.appendChild(box); }
  const n = el("div", { class: "notice", role: "alert" }, el("span", {}, msg),
    el("button", { type: "button", class: "small", onclick: () => n.remove() }, "Dismiss"));
  box.appendChild(n);
}

=======
>>>>>>>
```

```css file=app/static/styles.css
<<<<<<<
#notices {
  position: fixed; top: 14px; left: 50%; transform: translateX(-50%); z-index: 11;
  width: min(560px, calc(100vw - 28px)); display: flex; flex-direction: column; gap: 8px;
}
.notice {
  display: flex; gap: 12px; align-items: center; justify-content: space-between;
  background: var(--panel2); border: 1px solid var(--err); border-radius: 8px; padding: 10px 14px; font-size: .9rem;
}
.notice span { overflow-wrap: anywhere; min-width: 0; }
.notice button { flex: none; }
=======
>>>>>>>
```

### 5.3 The import form

```js file=app/static/app.js
<<<<<<<
/* Step 1: choose a file and name it. A 409 adds the slug to existingSlugs. */
=======
/* Choose a file and name it. The server checks it, then openApplyQuestion() asks what to
   do with it. A 409 adds the slug to existingSlugs. */
>>>>>>>
<<<<<<<
  dialog.addEventListener("close", () => {
    window.removeEventListener("dragover", blockDrop);
=======
  guardDialog(dialog, () => {
    window.removeEventListener("dragover", blockDrop);
>>>>>>>
<<<<<<<
    importBtn.textContent = uploading ? "Importing…" : "Import";
=======
    importBtn.textContent = uploading ? "Checking…" : "Import";
>>>>>>>
<<<<<<<
  importBtn.onclick = async () => {
    const name = nameInput.value.trim();
    const fd = new FormData();
    fd.append("file", file);
    fd.append("name", name);
    fd.append("label", labelInput.value.trim() || titleCase(name));
    fd.append("overwrite", String(replaceBox.checked));
    uploading = true;
    showError("");
    refresh();
    try {
      // Empty headers: the browser must set the multipart boundary itself.
      const res = await api("/api/presets/import", { method: "POST", body: fd, headers: {} });
      loadPresets();
      if (dialog.open) showImportResult(dialog, res);
      else toast(`Preset “${res.label}” imported`, "ok");
    } catch (e) {
      uploading = false;
      if (e.status === 409) { existingSlugs.add(presetSlug(name)); replaceBox.checked = false; }
      refresh();
      showError("Import failed: " + e.message, e);
      if (!dialog.open) { loadPresets(); notice("Import failed: " + e.message); }
    }
  };

  dialog.append(
    el("h2", { id: "import-title" }, "Import preset"),
    el("p", { class: "hint muted" }, "Saves the file as a new preset. Your live configuration does not change."),
    fields, errorLine, problemsBox,
    el("div", { class: "dialog-actions" }, cancelBtn, importBtn));
  refresh();
  document.body.appendChild(dialog);
  dialog.showModal();
}

/* Step 2: the preset is saved; offer to make it active. */
function showImportResult(dialog, res) {
  const title = el("h2", { id: "import-title" }, "Preset imported");
  const status = el("p", { class: "muted", role: "status" });
  const noBtn = el("button", { type: "button", onclick: () => dialog.close() }, "No");
  const yesBtn = el("button", { type: "button", class: "primary" }, "Yes, Apply and Restart");

  yesBtn.onclick = async () => {
    noBtn.disabled = yesBtn.disabled = true;
    status.textContent = "Applying and restarting…";
    const problem = await activatePreset(res.slug);
    // Closing the dialog did not cancel the work, so always report the outcome.
    if (!problem || !dialog.open) {
      dialog.close();
      if (problem) notice(problem.text);
      else toast(`“${res.label}” is now active. The server is restarting.`, "ok");
      return;
    }
    const closeBtn = el("button", { type: "button", onclick: () => dialog.close() }, "Close");
    const list = problem.err ? [problemList(problem.err.problems, problem.err.count)] : [];
    dialog.replaceChildren(title, el("p", { class: "dialog-error", role: "alert" }, problem.text), ...list,
      el("div", { class: "dialog-actions" }, closeBtn));
    closeBtn.focus();
  };

  dialog.replaceChildren(
    title,
    el("p", {}, `“${res.label}” ${res.replaced ? "replaced the existing preset" : "was saved to your presets"}.`),
    el("p", {}, "Would you like to make it the active configuration?"),
    el("p", { class: "dialog-warning" },
      "⚠ Selecting Yes will restart the server. Anyone connected will be disconnected and the current session will end."),
    // Only an entries list replaces the live one, so forceEntryList alone gets no warning.
    ...(res.has_entries ? [el("p", { class: "dialog-warning" },
      "⚠ This preset has an entry list. It will replace your current one, and all Server Admin ticks will be cleared. To restore them, tick your admins again in the Entry List tab and restart.")] : []),
    status, el("div", { class: "dialog-actions" }, noBtn, yesBtn));
  noBtn.focus(); // so that pressing Enter by accident does not restart the server
}

/* Step 3: apply, then restart. Returns "" on success, otherwise what went wrong. */
async function activatePreset(slug) {
  try {
    await api(`/api/presets/${slug}/apply`, { method: "POST" });
  } catch (e) {
    // A refusal with problems wrote nothing. Any other failure, such as a disk
    // error, can stop between two writes.
    if (e.problems) {
      return { text: "The preset was imported, but it was not applied. No changes were made and the server was not restarted.", err: e };
    }
    reloadConfigTabs();
    return { text: `The preset was imported, but applying it failed: ${e.message}. Some settings may already have changed. The server was not restarted.` };
  }
  reloadConfigTabs();
  let reason = "";
  try {
    const res = await api("/api/docker", { method: "POST", body: JSON.stringify({ action: "restart" }) });
    if (!res.ok) reason = res.error || "no response from Docker"; // a timeout has an empty error
  } catch (e) { reason = e.message; }
  setTimeout(loadDockerStatus, 1500);
  return reason ? { text: `The preset is now the active configuration, but the restart was not confirmed: ${reason}. Check the server status on the Dashboard.` } : null;
}

=======
  const failed = (e, more = "") => {
    uploading = false;
    if (e.status === 409) { existingSlugs.add(presetSlug(nameInput.value.trim())); replaceBox.checked = false; }
    refresh();
    showError(`Import failed: ${more ? sentence(e.message) + more : e.message}`, e);
  };

  importBtn.onclick = async () => {
    const name = nameInput.value.trim();
    const label = labelInput.value.trim() || titleCase(name);
    const fd = new FormData(); // sent twice, so that what is saved is what was checked
    // Empty headers: the browser must set the multipart boundary itself. A reply without a slug
    // must stop the import: applying could then use an older preset with this name.
    const send = async (path) => {
      const res = await api(path, { method: "POST", body: fd, headers: {} });
      if (!res.slug) throw new Error("The server's reply could not be read");
      return res;
    };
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
          const refused = e.status < 500;
          failed(e, refused ? " Nothing was saved or applied."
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

>>>>>>>
```

### 5.4 What the user is told

The three messages about Yes, No and Import Only are the wording of #10. These change while the server is not running:

| Message | Server running, or state not known | Server not running |
| --- | --- | --- |
| About Yes | ⚠ Selecting Yes will restart the server. Anyone connected will be disconnected and the current session will end. | ⚠ Restarting is disabled because the server is currently not running. |
| About No | Selecting No will apply the settings, but they won't take effect until the server is restarted. | Selecting No will apply the settings. They will take effect when the server is started. |
| Unsaved changes | ⚠ Unsaved changes in *tabs* will be lost if you select Yes or No. Cancel keeps them. | ⚠ Unsaved changes in *tabs* will be lost if you select No. Cancel keeps them. |
| Lost admin ticks, last sentence | To restore them, tick your admins again in the Entry List tab and restart. | To restore them, tick your admins again in the Entry List tab before you start the server. |
| Toast after No | Applied “X” — updated: event, bop. Restart the server to use the new settings. | Applied “X” — updated: event, bop. The new settings take effect when the server is started. |

For an import, the unsaved changes line ends with "Import Only and Cancel keep them." The Import Only message, the entry list warning and all failure messages are the same in both states.

If the server is started elsewhere while the dialog is open, Yes stays disabled and the texts stay as they are. Cancel and open the dialog again to restart, or use the sidebar.

What happens after the answer:

| What happened | Where | Message |
| --- | --- | --- |
| Import Only worked | Toast | Preset “X” imported |
| Applied, no restart | Toast | As in the table above. (Import: "Imported and applied “X”…") |
| Yes, but the server has stopped since the dialog opened | The question again | Nothing was saved, applied or started. Yes is now disabled, with the warning |
| Applied and restarted | Toast | “X” is now active. The server is restarting. |
| The check refused the file | Import form | Import failed: *reason*, with the problem list |
| The save was refused, for example because the name is taken now | Import form | Import failed: *reason*. Nothing was saved or applied. |
| The save got no usable answer | Import form | Import failed: *reason*. The preset may have been saved. Nothing was applied and the server was not restarted. |
| The apply was refused | Dialog "Preset not applied", with the problem list | *The server's explanation, or the reason and "No changes were made."* The server was not restarted. (Import: starts with "The preset was imported, but it was not applied.") |
| The apply failed and may have written something | Dialog "Apply failed" | Applying the preset failed: *reason*. Some settings may already have changed. Check them in their tabs. The server was not restarted. (Import: "The preset was imported, but applying it failed: …") |
| Applied, but the restart failed or got no answer | Dialog "Restart not confirmed" | The preset was applied, but the restart was not confirmed: *reason*. Check the server status on the Dashboard. (Import: "imported and applied") |
| The login has expired | Login page | The step that met it did nothing. A preset saved a moment earlier stays saved |

Closing the import dialog during the check cancels the import without a message, because nothing was saved.

A damaged preset, or one marked "needs fixing", gets the question too, and then "Preset not applied".

### 5.5 Does the warning cover every edit that a reload drops? (#39)

An earlier attempt in #18 reloaded the tabs after a failed apply and was taken out, because it dropped unsaved typing without a word. Now the dialog has named those tabs and the user has chosen Yes or No.

| Case | Result |
| --- | --- |
| Edits made after the dialog opened | Cannot happen in the same page. The dialog is modal, and cannot be left while the work runs |
| Refused, nothing written (any answer below 500) | No reload. The edits stay, which is better than the warning said |
| Server error, or the connection lost after the files were written | Reload. This is the case #39 is about |
| The request never reached the server, or it failed before writing | Reload, although nothing was written. **The edits are lost for nothing.** The page cannot tell this from the case above. The user was warned, so this is accepted |
| Still offline when a tab is opened again | "Could not load this file" with Try Again, and no Save, so nothing can be overwritten |

So the reasoning holds, with that one cost. Two gaps remain, both older than this change and neither solved by a warning:

- **Another browser window** keeps its old values after any apply, also a successful one, and can save them over the preset's.
- **Very slow answers.** If a proxy gives up while the server is still writing, or a tab's own load is answered only after the apply, a tab can show values from before the write. A save started just before the apply can also reach the file after it.

### 5.6 Styles

```css file=app/static/styles.css
<<<<<<<
  width: min(520px, calc(100vw - 28px)); max-height: calc(100vh - 28px); overflow-y: auto;
=======
  width: min(520px, calc(100vw - 28px)); overflow-y: auto;
  max-height: calc(100vh - 28px);
  max-height: calc(100dvh - 28px); /* on a phone, 100vh reaches behind the browser's bars */
>>>>>>>
<<<<<<<
.import-dialog p { overflow-wrap: anywhere; }
=======
.apply-dialog { width: min(600px, calc(100vw - 28px)); } /* room for four buttons in one row */
.import-dialog p, .import-dialog h2 { overflow-wrap: anywhere; }
>>>>>>>
<<<<<<<
.import-dialog button:disabled { opacity: .5; cursor: not-allowed; }
=======
.import-dialog button:disabled { opacity: .5; cursor: not-allowed; }
/* "Yes" while the server is not running: grey and sunken, not a faded red.
   After the rule above, which it overrides. */
.apply-dialog button.unavailable, .apply-dialog button.unavailable:hover {
  background: var(--bg); border-color: var(--border); color: var(--muted); opacity: 1;
}
>>>>>>>
<<<<<<<
.dialog-actions { display: flex; gap: 10px; justify-content: flex-end; margin-top: 16px; }
=======
.dialog-actions { display: flex; flex-wrap: wrap; gap: 10px; justify-content: flex-end; margin-top: 16px; }
>>>>>>>
<<<<<<<
  .dialog-actions { flex-direction: column; }
=======
  .dialog-actions { flex-direction: column; flex-wrap: nowrap; }
  .dialog-actions button { width: 100%; min-height: 44px; }
>>>>>>>
```

A disabled Yes keeps its place and its size. It is skipped by the Tab key, so the warning is also plain text in the dialog, and `aria-describedby` ties it to the button for screen readers.

The buttons are in the page in the order Yes, No, Import Only, Cancel, so the order on screen and the keyboard order are the same at every width. Do not reorder them with CSS. The 44px height applies to every dialog at phone width.

### 5.7 README

```md file=README.md
<<<<<<<
  can be **exported** to a file and **imported** on another server. Exported
=======
  can be **exported** to a file and **imported** on another server. Applying or
  importing first asks whether to restart the server, because the game reads its
  settings only when it starts. Exported
>>>>>>>
```

## 6. Tests

```python file=test_preset_transfer.py
<<<<<<<
    def test_export_leaves_private_values_out(self):
=======
    # ---------- import check ----------
    def test_check_answers_like_the_import_and_writes_nothing(self):
        content = self.export().content

        def everything():
            return {str(p): p.read_bytes() for p in DATA.rglob("*") if p.is_file()}

        def send(path, **data):
            return self.client.post("/api/presets/import" + path, data=data,
                                    files={"file": ("x.json", content, "application/json")})

        before = everything()
        for data, status in (({"name": "new", "label": "New One"}, 200), ({"name": "source"}, 409),
                             ({"name": "source", "overwrite": "true"}, 200), ({"name": ""}, 422),
                             ({"name": "x" * 65}, 422)):
            with self.subTest(data=data):
                checked = send("/check", **data)
                self.assertEqual(checked.status_code, status, checked.text)
                self.assertEqual(everything(), before)
        content = json.dumps({**json.loads(content), "configs": {"event": {"track": 7}}}).encode()
        refused = send("/check", name="new")
        self.assertEqual(refused.status_code, 422)
        self.assertEqual(refused.json()["detail"]["problems"][0]["setting"], "track")
        self.assertEqual(everything(), before)
        content = self.export().content
        for data in ({"name": "new", "label": "New One"}, {"name": "source", "overwrite": "true"}):
            self.assertEqual(send("/check", **data).json(), send("", **data).json())

    def test_check_does_not_reserve_the_name(self):
        """A preset made by someone else after the check is not overwritten."""
        content = self.export().content
        files = {"file": ("x.json", content, "application/json")}
        self.assertEqual(self.client.post("/api/presets/import/check", data={"name": "race"}, files=files).status_code, 200)
        theirs = self.old_preset("race", EVENT)
        was = theirs.read_bytes()
        self.assertEqual(self.client.post("/api/presets/import", data={"name": "race"}, files=files).status_code, 409)
        self.assertEqual(theirs.read_bytes(), was)

    def test_check_needs_a_login(self):
        self.client.cookies.clear()
        self.assertEqual(self.client.post("/api/presets/import/check", data={"name": "x"},
                                          files={"file": ("x.json", b"{}", "application/json")}).status_code, 401)

    def test_export_leaves_private_values_out(self):
>>>>>>>
```

**For the test plan**, on the command line with `docs/qa_page.js`, comparing the presets, `cfg/`, `.qa/docker.log` and `manager.log` before and after:

- Each button of both dialogs does exactly what its row in section 1 says. Nothing changes before the answer. Cancel changes nothing.
- `unsavedTabs()` for each row of the table in 5.1, and for all seven tabs untouched. Cancel, Import Only and a refused apply keep the typing.
- #39: an apply that was written but whose answer is lost, or replaced by a 500. Save in the open tab then keeps the preset's values. The server is not restarted.
- Each message in 5.4.
- A preset with the same name appears between the check and the answer: nothing is overwritten, and the form comes back.
- An unreadable answer to the check or to the save stops the import.
- Yes pressed twice restarts once. `cancel` is refused while work runs, and a dialog that is closed all the same opens again.
- Closing during the check saves nothing.
- Server not running, in both dialogs: Yes is disabled and pressing it sends no request at all, the texts are those of 5.4, and the other buttons do what their row says. To stop the fake server: `api("/api/docker", { method: "POST", body: JSON.stringify({ action: "stop" }) })`. This adds a line to `.qa/docker.log`, so count from there. `start` or `reset` brings it back.
- State not known (`docker none`, `docker missing`, a failed request, `status: "unknown"`): Yes is enabled and nothing says that the server is stopped. Paused and restarting (`running: true`) count as running, created and dead as not running. The fake Docker only knows running and exited, so replace the answer of `/api/docker/status` in the page for the others.
- No answer to the status request: the dialog is ready after 2 seconds, with Yes enabled. The mode `slow` delays only actions, so imitate this in the page too.
- The server stops between the question and Yes: nothing is written or started, and the question comes back with Yes disabled.
- Entry list warnings: no list, admins kept, admins lost, no live ticks, live file unreadable, entries of the wrong type.

In a browser, because the command line has no layout, focus or keyboard:

- 320px, 375px and landscape: buttons stacked, full width, at least 44px high, order Yes, No, Import Only, Cancel, no sideways scroll, all reachable by scrolling. The dialog opens at its top although Cancel has the focus. A 100-character label without spaces wraps.
- Desktop: the four buttons fit in one row, or wrap.
- Server not running: Yes is clearly not red and looks disabled next to No, its text is readable, the warning is yellow, and Tab skips Yes. Cancel has the focus.
- Tab order equals the order on screen. Enter right after opening cancels. Escape cancels the question. Pressing Escape several times while a slow restart runs does not lose the dialog.
- A double click on Import in the file step does not press a button of the question.

`docs/qa_server.py` needs no change for any of this.

**Older checks this contradicts.** They all run with the fake server running, or with its state not known, so the disabled Yes changes none of them. "Choose No" means pressing "No, Apply Only" after Apply.

| Plan | Check | What it should do or expect instead |
| --- | --- | --- |
| [config-validation](config-validation-test-plan.md) | F6, F7 | Choose No after Apply. The same dialog then appears |
| | F16 | Holds. The text now also says how to fix it |
| [entry-list-settings](entry-list-settings-test-plan.md) | H3, H7 (`importFile`) | After Import, the dialog asks "Import “Trip Back”?". Press Import Only to save it. A bad file still shows its problems in the form |
| | H4, H5, H6, I4 | Choose No after Apply |
| | W11 | Holds |
| | Section 2, "Known" | #20 is fixed. Take it off the list |
| [failed-load](failed-load-test-plan.md) | A13 | Choose No after `applyPreset()` |
| | A14 | Choose No. The failure is in a dialog, not a toast. "Preset is gone": title "Preset not applied", typing kept. "Server error" and "no network": title "Apply failed", and the tab shows the file's value (24), not the typing |
| | Introduction, section 5 | "A failed preset apply leaves the open tabs alone" is true only for a refusal. The connection lost after a write is now handled |
| [preset-import-export](preset-import-export-test-plan.md) | F9 | The good file leads to the question, not straight to an import |
| | F10 | The question comes before the save. **Cancel** has the focus. Enter closes the dialog and there is no new card |
| | F11, F14, F18, F19 | Hold, with the messages of 5.4 |
| | F12 | "The preset was imported, but it was not applied. No changes were made. Fix these current settings in their tabs, then apply the preset again. The server was not restarted." The question warns that ticks *may* be lost, because the live list cannot be read |
| | F13 | Escape does nothing while it works. The message appears in the dialog and stays until Close. There is no box with Dismiss |
| | F15 | The 409 comes from the check. After ticking, the question follows |
| | F16, F27 | Closing during the check cancels: nothing is saved, and there is no toast or message. The button says "Checking…" |
| | F21 | Also check the heights and the order in the list above |
| | F22, F26, F29 | Choose No after Apply |
| | F25, F30 | The entry list warning also depends on `entries`. The one about ticks appears only if the live list has ticks. **Cancel** has the focus |
| | R5, Q3, Q6 in the lists of fixed problems | Describe the old behaviour |
| [track-car-lists](track-car-lists-test-plan.md) | F7, F8 (`apply`) | Choose No after Apply |
| [value-ranges](value-ranges-test-plan.md) | G16, W8 (Apply) | Choose No after Apply. Export is unchanged |

## 7. Existing issues nearby

Already in the code. Do not fix them as part of this feature.

- **#23:** an apply can stop between two files. The dialog says that some settings may have changed, and the tabs show what is there.
- **#24** (since fixed): a slow restart that succeeds was reported as "not confirmed" after 15 seconds. The app now waits 45 seconds for a start, stop or restart.
- **#36:** after "No, Apply Only", nothing but the message says that the settings are not live.
- **#41:** a good status with an unreadable answer to the *apply* still counts as done, so Yes goes on to restart. For the check and the save of an import it is now an error, because an older preset with the same name could be applied otherwise.
- Text typed in repair mode is lost as soon as the user leaves the tab and comes back, with or without a preset.
- An expired login sends the page to the login form at the next request, and all unsaved edits are lost.
- The card's preset data is as old as the page. If another window replaced the preset since, the entry list warning can be wrong. Preview has the same limit.
- Docker's restart also starts a container that is stopped ([source](https://github.com/moby/moby/blob/master/daemon/restart.go)). The sidebar's Restart button therefore still starts a stopped server, and so does Yes when the state is not known.

## 8. Definition of done

- Every row of the table in section 1 is true, and the messages match 5.4.
- The new Python tests, the new test plan and all corrected older plans pass.
- README updated. No new dependencies, no version change, and no mention of `docs/` in the app's code.

