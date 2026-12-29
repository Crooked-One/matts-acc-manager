# When the app does not know: technical design

Status: approved by the user on 2026-12-26. Written against commit `f823314` on 2026-12-26; its app code is that of `7d54d59`. Covers [#40](https://github.com/Crooked-One/matts-acc-manager/issues/40) and [#41](https://github.com/Crooked-One/matts-acc-manager/issues/41).

Specification: [untrue-replies-ux.md](untrue-replies-ux.md), approved. "UX 5.2" means its section 5.2; UX-1 to UX-13 and R1 to R17 are its requirements and its list of what must not change. Test plan: `untrue-replies-test-plan.md`, written after approval.

## 1. Summary

- **#40:** the Presets tab says "No presets yet" only when the server sent an empty list. Otherwise it says that the list could not be loaded, why, and offers Try Again.
- **#41:** a change is reported as made only when the server's own answer says so. With a good status and any other answer the app says that the result is not known and how to find out. It never calls that "failed" either.

**In short:** `api()` gets one new rule. Each request that changes something says how to recognise the app's own answer. If a good reply does not match, `api()` throws an error marked `unconfirmed`, and each caller handles that mark before anything else. After an unconfirmed config save **the tab changes nothing in its memory**. The server already compares what a tab loaded with what the file holds, so the next Save finds out by itself whether the first one worked.

**The server does not change.** Only `app.js`, `presets.js` and `styles.css` do, and one line of `CLAUDE.md`.

**Out of scope:** UX section 11.

## 2. Decisions

All by design. The user's decisions are in the UX document.

| Topic | Decision | Alternatives, and why not |
| --- | --- | --- |
| Where a confirmation is recognised | In `api()`, with a test that each caller passes as `confirmed` | **Only "is it JSON?" in `api()`:** misses `{}` or another program's JSON (UX-4). **A check in each caller:** ten places to forget it |
| A caller that forgets `confirmed` | Every good reply counts as not confirmed | Taking it as done would bring #41 back unnoticed |
| The error | `unconfirmed: true` and no `status` | With `status: 200` the test `e.status < 500` would be true, and an apply would say "No changes were made" |
| The tab after an unconfirmed save | `version`, `base`, the edits and `loadedData` stay | **Take the save as done:** today's bug. **Set the version to "unknown":** not needed, and it would skip the quick check that nothing changed |
| The question about what a save removes (since #22 a dialog of the app) | Not asked again if the same content is saved again after an unconfirmed save | Asking again contradicts UX-7, "without a question". Any other content is asked about |
| The dialog | `showDiskError()`, renamed `showMessage()` | It already has the focus, double click, Escape and screen reader behaviour of UX 5.3 |
| The same dialog twice, after a double click on Restart for example | Shown once | Two on top of each other would have to be closed one by one |
| Loading the list | `loadPresets()` draws the whole tab, as today. `reloadPresetList()` replaces only the list | Always redrawing, and putting the typed text back: loses the focus and the cursor |
| Overlapping loads | Only the newest may draw | Today the last answer to arrive wins, and it can be the older one |
| A list with an entry that is not an object | Not the server's list, so "could not load" | The page would stop with an error while drawing |

## 3. How it fits in

### 3.1 What the server answers

Read in `main.py` and the modules it calls. None of these routes has another good answer.

| Request | The app's own answer | Recognised by |
| --- | --- | --- |
| `PUT /api/config/{name}/save` | `written`, `bytes`, `backup`, `version`, `corrected` | `version` is text |
| `POST /api/presets` | `saved`, `replaced` | `saved` is text |
| `DELETE /api/presets/{name}` | `deleted` | `deleted` is text |
| `POST /api/presets/{name}/apply` | `applied`, `preset` | `applied` is a list |
| `POST /api/presets/import/check`, `/import` | `name`, `slug`, `label`, `sections`, `replaced`, `has_entries` | `slug` and `label` are text and not empty |
| `POST /api/auth/password` | `ok`, `user` | `ok` is true and `user` is text |
| `POST /api/docker` | `ok: true, action`, or `ok: false, error` | The action that was asked for, or an `error` text, which can be empty |

### 3.2 Why Save again settles it

`ConfigStore.save()` decides from `version`, `base` (what the tab loaded) and `changed` (the user's settings). After an unconfirmed save the tab sends the same three again.

| The first save | Somebody else | What the server finds | Result |
| --- | --- | --- | --- |
| Not made | No | The version is the one the tab loaded | Saved |
| Made | No | Another version, but every setting equals what is sent | Saved, no question |
| Not made | Changed another setting | That setting is "elsewhere", the user's are "yours" | The dialog, with the user's changes listed |
| Made | Changed another setting | That setting is "elsewhere". The user's are in the file already | The dialog. It says "You have no unsaved changes", which is true here |

In repair mode there is no `base`, and the server compares the whole content instead. That gives the same four results, without the comparison in the dialog. After **Save Anyway** the same table holds. After **Save Unconflicted Changes** that did work, the newer settings are still "elsewhere", so the dialog comes again without what was saved. UX section 6 accepts that.

### 3.3 Earlier work this meets

| Document | What must fit |
| --- | --- |
| [stale-save-design.md](stale-save-design.md) 5.4 | It decided "counts as saved, as today" and left the question to #41. That line is now history. Its comparison is what 3.2 relies on |
| [safe-config-writes-design.md](safe-config-writes-design.md) | Its dialog is reused and renamed. A disk error has a status, so it is never `unconfirmed` |
| [apply-dialog-design.md](apply-dialog-design.md) 5.5 | "Below 500 means nothing changed" stays. The new case comes before that test |
| [preset-import-export-design.md](preset-import-export-design.md) | An import whose answer has no slug is never applied. That check moves into `confirmed` |
| [first-sign-in-design.md](first-sign-in-design.md) | The first sign-in page has its own request and stays as it is |
| [failed-load-test-plan.md](failed-load-test-plan.md) | The yellow box and Try Again are copied. Reading data works as before |

## 4. Code

Apply with `python3 docs/qa_run.py apply docs/untrue-replies-design.md`.

### 4.1 What counts as confirmed

```js file=app/static/app.js
<<<<<<<
  t._h = setTimeout(() => (t.className = "toast hidden"), 3500);
}
=======
  t._h = setTimeout(() => (t.className = "toast hidden"), 3500);
}
/* Hide a success toast that is still there. An error stays. */
function hideSuccess() {
  const t = $("#toast");
  if (t.classList.contains("ok")) t.className = "toast hidden";
}
>>>>>>>
<<<<<<<
/* `withVersion`: answer { body, version }, for a config file.
=======
/* What the app says about an answer that is not its own. */
const UNREADABLE = "The server's reply could not be read";
const notKnown = (what) => `${UNREADABLE}, so it is not known whether ${what}.`;

/* `withVersion`: answer { body, version }, for a config file.
   `opts.confirmed`: needed for every request that changes something. Given the answer, it returns
   true if that is the app's own. With a good status and any other answer, such as the page of a proxy,
   the change may have been made or not: api() then throws an error with `unconfirmed` and no status.
>>>>>>>
<<<<<<<
  const body = await r.json().catch(() => {
    // Data that was asked for must not be taken as empty: a form would show it as empty settings.
    // After a write there is nothing to show, and a good status is taken as done.
    if (r.ok && (opts.method || "GET") === "GET") throw new Error("The server's reply could not be read");
    return {};
  });
  if (!r.ok) throw apiError(r.status, body);
=======
  let readable = true;
  const body = await r.json().catch(() => { readable = false; return {}; });
  if (!r.ok) throw apiError(r.status, body);
  // Data that was asked for must not be taken as empty: a form would show it as empty settings.
  const reads = (opts.method || "GET") === "GET";
  if (reads && !readable) throw new Error(UNREADABLE);
  if (!reads && !(isRow(body) && opts.confirmed?.(body))) {
    hideSuccess(); // that of an earlier change would look like the result of this one
    throw Object.assign(new Error(UNREADABLE), { unconfirmed: true });
  }
>>>>>>>
<<<<<<<
/* Label of a config file's tab, e.g. "configuration" -> "Network". */
=======
/* Start, stop or restart the game server. A refusal by Docker is an answer too: { ok: false, error }. */
const dockerAction = (action) => api("/api/docker", { method: "POST", body: JSON.stringify({ action }),
  confirmed: (r) => (r.ok === true ? r.action === action : r.ok === false && typeof r.error === "string") });

/* Label of a config file's tab, e.g. "configuration" -> "Network". */
>>>>>>>
```

### 4.2 The dialog

```js file=app/static/app.js
<<<<<<<
/* Modal dialog after a save that the disk refused, one paragraph per text. `back` is the button that
   started it: it was disabled or locked meanwhile, so the browser cannot return the focus by itself. */
function showDiskError(title, texts, back) {
  // detail > 1: the second click of a double click on that button.
=======
/* Modal dialog after a change that the disk refused or that was not confirmed, one paragraph per text.
   `back` gets the focus afterwards. It is mostly the button that started the change: that was disabled,
   locked or removed meanwhile, so the browser cannot return the focus by itself. It can be a function
   that finds the element on closing, for one that may be drawn again while the dialog is open. */
function showMessage(title, texts, back) {
  if ($("#message-text")?.textContent === texts[0]) return; // a button pressed twice, with the same result
  // detail > 1: the second click of a double click on that button.
>>>>>>>
<<<<<<<
"aria-labelledby": "disk-error-title", "aria-describedby": "disk-error-text" },
    el("h2", { id: "disk-error-title" }, title),
    ...texts.map((text, i) => el("p", i ? {} : { id: "disk-error-text" }, text)),
=======
"aria-labelledby": "message-title", "aria-describedby": "message-text" },
    el("h2", { id: "message-title" }, title),
    ...texts.map((text, i) => el("p", i ? {} : { id: "message-text" }, text)),
>>>>>>>
<<<<<<<
  dialog.addEventListener("close", () => { dialog.remove(); back.focus({ preventScroll: true }); });
=======
  dialog.addEventListener("close", () => { dialog.remove(); (typeof back === "function" ? back() : back)?.focus({ preventScroll: true }); });
>>>>>>>
```

### 4.3 Config tabs

```js file=app/static/app.js
<<<<<<<
  const saveBtn = el("button", { class: "primary" }, "Save");
  const state = el("span", { class: "muted" });
  saveBtn.onclick = async () => {
=======
  const saveBtn = el("button", { class: "primary" }, "Save");
  const state = el("span", { class: "muted" });
  // The question about removed settings, with what was to be saved, that the user said yes to: `asked`
  // for the save under way, `agreed` after one that was not confirmed. The same save asks it only once.
  let asked = null, agreed = null;
  saveBtn.onclick = async () => {
>>>>>>>
<<<<<<<
    if (gone.length || reset.length) {
=======
    asked = null;
    if (gone.length || reset.length) {
>>>>>>>
<<<<<<<
      if (!confirm(`${parts.join(" ")} Save anyway?`)) return;
    }
=======
      const question = `${parts.join(" ")} Save anyway?`;
      asked = JSON.stringify([question, out]);
      if (asked !== agreed && !confirm(question)) return;
    }
    agreed = null;
>>>>>>>
<<<<<<<
    body: JSON.stringify({ data: out, version, base, changed, ...answer }) });
=======
    body: JSON.stringify({ data: out, version, base, changed, ...answer }), confirmed: (r) => typeof r.version === "string" });
>>>>>>>
<<<<<<<
    version = reply.version || "unknown"; // the reply to a save that worked can be unreadable
=======
    version = reply.version;
>>>>>>>
<<<<<<<
    const kept = inJson ? "Your text is still in the editor." : "Your changes are still in the form.";
    if (e.disk) {
=======
    const kept = inJson ? "Your text is still in the editor." : "Your changes are still in the form.";
    if (e.unconfirmed) {
      // Saved or not. Nothing here changes, so the next save sends the same `version`, `base` and
      // changes again. The server compares them with the file and asks only about changes of others.
      if (!unreadable) loadedData[name] ??= saved; // a preset applied meanwhile took it out: keep the edits
      agreed = asked;
      buttonNote(state, "⚠ Save Not Confirmed");
      showMessage("Save not confirmed", [notKnown(`${name}.json was saved`),
        `${kept} Select Save again to be sure. If ${inJson ? "it was" : "they were"} already saved, this does no harm.`,
        "If this message comes back, check the connection to the server, for example a proxy."], saveBtn);
    } else if (e.disk) {
>>>>>>>
<<<<<<<
      showDiskError(...(e.disk.unchanged
=======
      showMessage(...(e.disk.unchanged
>>>>>>>
```

### 4.4 Password and Docker buttons

```js file=app/static/app.js
<<<<<<<
        body: JSON.stringify({ current_password: cur.value, new_password: np.value, confirm_password: cp.value }),
      });
=======
        body: JSON.stringify({ current_password: cur.value, new_password: np.value, confirm_password: cp.value }),
        confirmed: (r) => r.ok === true && typeof r.user === "string",
      });
>>>>>>>
<<<<<<<
    } catch (e) {
      // Without an answer, or with one that a proxy made up, there is no message for the user.
=======
    } catch (e) {
      if (e.unconfirmed) {
        buttonNote(state, "⚠ Change Not Confirmed");
        showMessage("Password change not confirmed", [notKnown("your password was changed"),
          "Select Change Password again. If it then says “Current password is incorrect”, the new password is probably already in place.",
          "Do not sign out before you know which password works. You can test it by signing in in a private window."], saveBtn);
        return;
      }
      // Without an answer, or with one that a proxy made up, there is no message for the user.
>>>>>>>
<<<<<<<
document.addEventListener("click", async (ev) => {
  const t = ev.target;
  if (t.dataset.docker) {
    try {
      const res = await api("/api/docker", { method: "POST", body: JSON.stringify({ action: t.dataset.docker }) });
      toast(res.ok ? `${t.dataset.docker} sent to game container` : `⚠ ${res.error}`, res.ok ? "ok" : "err");
      setTimeout(loadDockerStatus, 1500);
    } catch (e) { toast("Docker action failed: " + e.message, "err"); }
  }
=======
const DOCKER_DONE = { start: ["Start", "started"], stop: ["Stop", "stopped"], restart: ["Restart", "restarted"] };
document.addEventListener("click", async (ev) => {
  const t = ev.target, action = t.dataset.docker;
  if (action) {
    try {
      const res = await dockerAction(action);
      toast(res.ok ? `${action} sent to game container` : `⚠ ${res.error}`, res.ok ? "ok" : "err");
      setTimeout(loadDockerStatus, 1500);
    } catch (e) {
      if (e.unconfirmed) {
        const [label, done] = DOCKER_DONE[action];
        showMessage(`${label} not confirmed`, [notKnown(`the game server was ${done}`),
          "Check the server status on the Dashboard before you try again."
          + (action === "restart" ? " Another restart disconnects anyone connected." : "")], t);
        setTimeout(loadDockerStatus, 1500);
      } else toast("Docker action failed: " + e.message, "err");
    }
  }
>>>>>>>
```

### 4.5 Presets tab: loading the list

```js file=app/static/presets.js
<<<<<<<
async function loadPresets() {
  const body = $("#body-presets");
  body.innerHTML = '<p class="muted">loading…</p>';

  let existing = [];
  try { existing = (await api("/api/presets")).presets || []; } catch (e) { /* hints still work without the list */ }
  const existingSlugs = new Set(existing.map((p) => p.file)); // the files that saving may replace

  body.innerHTML = "";
=======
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
>>>>>>>
<<<<<<<
    const clash = Boolean(raw) && existingSlugs.has(slug);
    overwriteHint.textContent = clash ? `⚠ Preset “${slug}” exists — saving asks first` : "";
    overwriteHint.classList.toggle("hidden", !clash);
=======
    const warning = !raw ? "" : !listLoaded ? "⚠ List not loaded — saving asks if it exists"
      : existingSlugs.has(slug) ? `⚠ Preset “${slug}” exists — saving asks first` : "";
    overwriteHint.textContent = warning;
    overwriteHint.classList.toggle("hidden", !warning);
>>>>>>>
<<<<<<<
  const listPanel = el("div", { class: "panel" });
  listPanel.appendChild(el("div", { class: "panel-head" },
    el("h2", {}, "Saved presets"),
    el("button", { onclick: () => openImportDialog(existingSlugs) }, "Import Preset")));
  if (!existing.length) {
    listPanel.appendChild(el("p", { class: "muted" }, "No presets yet — save your first one above."));
  }
  for (const p of existing) {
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
    listPanel.appendChild(card);
  }
  body.appendChild(listPanel);
}
=======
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
>>>>>>>
```

### 4.6 Presets: saving, applying, importing, deleting

```js file=app/static/presets.js
<<<<<<<
      const send = (overwrite) => api("/api/presets", { method: "POST", body: JSON.stringify({ ...preset, overwrite }) });
=======
      const send = (overwrite) => api("/api/presets", { method: "POST", body: JSON.stringify({ ...preset, overwrite }),
        confirmed: (r) => typeof r.saved === "string" });
>>>>>>>
<<<<<<<
      if (e.problems) showProblems("Preset not saved", e, "Open the tabs named to fix them.");
      else if (e.disk?.unchanged) {
        showDiskError("Preset not saved", [
=======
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
>>>>>>>
<<<<<<<
    res = await api(`${job.url}/apply`, { method: "POST" });
  } catch (e) {
=======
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
>>>>>>>
<<<<<<<
    const updated = res.applied ? ` — updated: ${res.applied.join(", ") || "nothing"}` : "";
    const next = res.applied?.length === 0 ? ""
=======
    const updated = ` — updated: ${res.applied.join(", ") || "nothing"}`;
    const next = !res.applied.length ? ""
>>>>>>>
<<<<<<<
    const r = await api("/api/docker", { method: "POST", body: JSON.stringify({ action: "restart" }) });
=======
    const r = await dockerAction("restart");
>>>>>>>
<<<<<<<
  const failed = (e, more = "") => {
=======
  const failed = (e, more = "", what = "Import failed") => {
>>>>>>>
<<<<<<<
    showError(`Import failed: ${more ? sentence(e.message) + more : e.message}`, e);
=======
    showError(`${what}: ${more ? sentence(e.message) + more : e.message}`, e);
>>>>>>>
<<<<<<<
    // Empty headers: the browser must set the multipart boundary itself. A reply without a slug
    // must stop the import: applying could then use an older preset with this name.
    const send = async (path) => {
      const res = await api(path, { method: "POST", body: fd, headers: {} });
      if (!res.slug) throw new Error("The server's reply could not be read");
      return res;
    };
=======
    // Empty headers: the browser must set the multipart boundary itself. A reply without a slug
    // must stop the import: applying could then use an older preset with this name.
    const send = (path) => api(path, { method: "POST", body: fd, headers: {},
      confirmed: (r) => [r.slug, r.label].every((v) => v && typeof v === "string") });
>>>>>>>
<<<<<<<
          dialog.replaceChildren(...form);
          const refused = e.status < 500;
=======
          dialog.replaceChildren(...form);
          if (e.unconfirmed) {
            failed(e, " The preset may have been saved. Nothing was applied and the server was not restarted."
              + " Select Cancel and look for it in the list before you import again.", "Import not confirmed");
            reloadPresetList();
            return;
          }
          const refused = e.status < 500;
>>>>>>>
<<<<<<<
    await api(presetUrl(p), { method: "DELETE" });
=======
    await api(presetUrl(p), { method: "DELETE", confirmed: (r) => typeof r.deleted === "string" });
>>>>>>>
<<<<<<<
    if (e.status !== 404) { toast("Delete failed: " + e.message, "err"); return; }
=======
    if (e.unconfirmed) {
      reloadPresetList();
      showMessage("Delete not confirmed", [notKnown(`the preset “${presetTitle(p)}” was deleted`),
        "Look for it under Saved presets before you delete it again."], presetsTab?.heading);
      return;
    }
    if (e.status !== 404) { toast("Delete failed: " + e.message, "err"); return; }
>>>>>>>
<<<<<<<
async function togglePreview(p, card, btn) {
  let box = card.querySelector(".preview");
  if (box) { box.remove(); btn.textContent = "Preview"; return; }
  btn.textContent = "Hide";
  box = el("div", { class: "preview preset-diff" }, el("div", { class: "muted" }, "comparing with current config…"));
=======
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
>>>>>>>
```

### 4.7 The hint under Preset Name

```css file=app/static/styles.css
<<<<<<<
/* Save row: both fields keep room for hints underneath (absolutely positioned),
   so the inputs and the save button all sit on one line. */
.preset-save-row { display: flex; gap: 14px; align-items: flex-end; flex-wrap: wrap; }
.preset-save-row .field { flex: 1 1 220px; position: relative; padding-bottom: 40px; }
.preset-save-row > .primary { margin-bottom: 40px; }
.preset-hints { position: absolute; left: 0; right: 0; bottom: 0; }
=======
/* Save row: both fields keep 40px for hints underneath, so the inputs and the save button all sit on
   one line. The hints lie in that room: up to 40px high they change nothing, higher ones make the
   row grow downwards instead of covering a field. */
.preset-save-row { display: flex; gap: 14px; align-items: flex-start; flex-wrap: wrap; }
.preset-save-row .field { flex: 1 1 220px; min-width: 0; padding-bottom: 40px; }
.preset-save-row > .primary { align-self: flex-end; margin-bottom: 40px; }
.preset-hints {
  margin: -5px 0 -40px; min-height: 40px; /* -5px: the gap of .field */
  display: flex; flex-direction: column; justify-content: flex-end; overflow-wrap: anywhere;
}
/* The two fields are side by side and equally wide: the hints may use the room under both. */
@media (min-width: 800px) { .preset-hints { width: calc(200% + 14px); } }
>>>>>>>
```

### 4.8 The project's notes

```markdown file=CLAUDE.md
<<<<<<<
- Send requests from the page with `api()`. It adds `X-ACC-Manager`, without which a change to presets can get 403 behind a proxy.
=======
- Send requests from the page with `api()`. It adds `X-ACC-Manager`, without which a change to presets can get 403 behind a proxy. A request that changes something needs `confirmed`, which recognises the app's own answer; without it every good reply counts as "not confirmed".
>>>>>>>
```

## 5. Behaviour and traps

Texts are in UX 3 and 5. This section has only what the code does not show at a glance.

### 5.1 After an unconfirmed result

| Change | What the page does, in this order |
| --- | --- |
| Config tab | Keeps `version`, `base`, `loadedData`, `unsavedIn` and both views. Text beside Save, then the dialog. From Save Anyway and Save Unconflicted Changes, the dialog about newer settings closes first |
| Preset save | Starts loading the list, then the dialog. The save button works again before the dialog is closed. If the fields were drawn again since Save was pressed, or another tab is open, the dialog leaves out "What you typed is still there.", and the focus goes to the heading, if the tab is shown |
| Delete | The same. The focus goes to the heading afterwards, because the card is gone |
| Import | The form comes back with its message, and the list loads behind it |
| Apply | All config tabs load again, and every open preview is closed, also one that is still loading. Then the message in the open dialog. No restart |
| Password | Text beside the button, then the dialog |
| Docker buttons | The dialog, and the status after 1.5 seconds as today |
| Any of them | First, `api()` hides a success toast that is still there from an earlier change. That is in `api()` because an apply and an import do not use `showMessage()`. An error toast stays, and nothing changes beside a disk error |

### 5.2 The Presets tab

- The names that exist belong to the drawn tab. Each load makes a new set, and the hint follows it at once. The import form gets the set that is current when it opens. If that set is empty or old, the server refuses and the form then offers Replace, as today.
- The heading, Import Preset and the panel above are not drawn again by `reloadPresetList()`. If the tab is itself still loading, it loads the whole tab instead.
- **Try Again:** the focus moves to "loading…", because its button goes. When the answer is there, the focus moves on only if it is still there.
- After a *confirmed* save, delete or import the whole tab is drawn as today, which empties both fields (R1).

### 5.3 The hint under Preset Name

Today the hints lie over the 40px of free space under the field, fixed to its lower edge, so a third line grows up into the field. In future they are part of the layout. Up to 40px, which is two lines, everything is where it is today. Beyond that the row grows downwards.

From 800px of window width the hints may use the space under both fields, at least 454px, so "⚠ List not loaded — saving asks if it exists" stays on one line. If a long name still wraps there, the save button moves down by that line while the fields stay level. A name without spaces wraps anywhere, so nothing is wider than a 320px screen.

This was calculated from the styles and **not seen in a browser**.

### 5.4 Traps

- **`e.unconfirmed` is tested first** in every `catch`. Without a status, the error would otherwise land in "Save failed", "Apply failed" or "Something went wrong".
- The import **check** throws the same error. There "Import failed" is right, because it saves nothing, so its `catch` must not look at `unconfirmed`.
- `loadedData[name] ??= saved` is needed for a preset that is applied while the save is still under way. Without it, opening the tab again would discard the edits. Not in repair mode: such a file is never kept there.
- Redirects are followed by the browser. A proxy that redirects to its sign-in page on the same address arrives as a good reply with a page.
- In repair mode a confirmed save opens the normal form, so the text beside Save is empty afterwards and only the toast says "saved". This is so today.

## 6. What the tests must prove

"Written" means that the server carries the request out and only the reply is replaced. "Not written" means that the server never sees it. Unless a row says otherwise, both must be tried.

### 6.1 Behaviours

| # | Do | Expected |
| --- | --- | --- |
| B1 | Load the list with: no network, 502, a web page, `{}`, `null`, `presets` that is no list, a list with `null` in it | The box with the reason: "Failed to fetch", "HTTP 502", and otherwise "The server's reply could not be read". Never "No presets yet" |
| B2 | The server sends an empty list | "No presets yet", no box, no Try Again |
| B3 | List not loaded, type an existing name | Both hints of UX 5.1. Saving asks before it replaces, and "no" writes nothing. Importing under that name is refused and then offers Replace |
| B4 | Name and label typed, Try Again fails, then works | "loading…" in between. The text stays each time. Afterwards the list, and the hint "exists — saving asks first" |
| B5 | Focus for B4 | Try Again after the failure, the heading after the success. If Preset Name got the focus meanwhile, it stays there |
| B6 | Two loads overlap and the older answer comes last. Also: `reloadPresetList()` while the whole tab is loading | The newer list stays. The tab never stays at "loading…" |
| B7 | A confirmed save, delete and import, and the list then fails to load | The usual toast stays, and the panel shows the box |
| B8 | Each request of 3.1 that changes something, with each unusable answer: a web page, a cut-off reply, an empty one, `null`, `{}`, `[]`, a text, `{"ok": true}`, and the right field with the wrong type | Title and text of UX 5.2. No toast. "undefined" nowhere |
| B9 | Config save not confirmed, from the form, Advanced JSON and repair | Edits and view stay, and the text beside Save stays. After a visit to another tab too, and `unsavedTabs()` names the tab (not in repair) |
| B10 | Then Save again, nobody else changed the file | "event saved", no dialog and no question. The file holds the edits. In all seven tabs, from both views, also without an edit, with a missing file, and with the old name `isPrePhaseLocked` in `settings.json` |
| B11 | Then Save again, somebody else changed another setting | The dialog about newer settings. "Not written": the edits are listed under Your Changes. "Written": "You have no unsaved changes." |
| B12 | Save Anyway not confirmed, then Save | "Written": saved without a question. "Not written": the dialog comes again |
| B13 | Save Unconflicted Changes not confirmed, with and without a conflict, then Save | The dialog comes again. "Written": without the change that is saved. Choosing Load Newer Settings then shows it |
| B14 | A setting removed in Advanced JSON, the question answered with Save, not confirmed, Save again | Asked once in all. With another setting removed as well, it is asked again |
| B15 | A preset is applied while the save is under way, and the save is not confirmed | The edits are there when the tab is opened again |
| B16 | Preset save not confirmed, a new name and one that replaces | Name and label stay, the list is loaded again, and the button works. Saving again after "written" asks before replacing |
| B17 | Delete not confirmed | A name typed above stays. The list is loaded again |
| B18 | Apply not confirmed, with both buttons | No request for a restart. The open tabs show the file. Preview shows "No changes" after "written" and changes after "not written" |
| B19 | An import saved and its apply not confirmed | As B18. The text starts with "The preset was imported." |
| B20 | Saving an import not confirmed, with each of the three buttons | The form with its fields and the text of UX 5.2. No apply, no restart. The list is loaded again |
| B21 | Restart after an apply not confirmed | "Restart not confirmed", with the reason "The server's reply could not be read." |
| B22 | Start, Stop and Restart not confirmed. Then `ok: false` with an error | The three texts of UX 5.2, and the status is asked for again. Then "⚠ *error*" as today |
| B23 | Password not confirmed, then the button again | The fields stay. "Not written": "Password Updated ✓". "Written": "Current password is incorrect". The session goes on |
| B24 | Close the dialog | The focus is on the button that started it, or on the heading after a delete |
| B25 | A button pressed twice, both results unknown | One dialog |
| B26 | Apply not confirmed while previews are open, on its card and on another, compared or still loading | All are closed. One click on Preview compares afresh, as B18 says |
| B27 | Preset save not confirmed, and the reply comes after the Presets tab was opened again, while it loads again, or while another tab is open | The dialog without "What you typed is still there." Afterwards the focus is on the heading, if the tab is shown |
| B28 | A change confirmed, and the next one within 3.5 seconds not confirmed: a config save, an apply | The dialog, and no success toast beside it. An error toast stays |

### 6.2 Only in a browser

- Enter, Space and Escape close the dialog, and the second click of a double click does not. A screen reader gets the title and the first sentence.
- **The hint, because it was only calculated:** with a short, a wrapped and a 64-character name, with and without a warning, at 320, 375, 760, 780, 800, 1000 and 1400px. It covers no field, and nothing scrolls sideways. With a short name the row looks as it does today, compared with the app before the change.
- Close is full width and at least 44px high at 760px and below. The yellow box is announced on opening the tab and after Try Again.

### 6.3 Older checks this contradicts

Found by running them on the prototype. They change because the approved behaviour changed.

| Plan | Check | Should expect |
| --- | --- | --- |
| failed-load | A11, for POST, PUT and DELETE with a reply that is not JSON | "The server's reply could not be read", with `unconfirmed`. The checks for GET and for an error status stay |
| failed-load | A12 | "⚠ Save Not Confirmed", the dialog, no toast. The file has 31, and the form keeps 31. The script must close the dialog, or A13 cannot find its button |
| failed-load | A13, "not reported as failed" | "Apply not confirmed", which is neither "Applied" nor "failed". Its other checks stay |
| failed-load | The introduction and the text of group A | A good status alone no longer means that a write was carried out |
| stale-save | F3 "an unreadable good answer counts as saved" | "⚠ Save Not Confirmed" and 31 in the file. Close the dialog |
| stale-save | F3 "the next save asks nothing" | Save again *without* an edit first: "Saved ✓", no dialog. Then 32 also asks nothing. Without that step, 32 is asked about, which is the known cost in UX 9 |
| stale-save | F3 "unless something newer would be undone" | After 33 not confirmed and 34 typed, with the track changed elsewhere: a conflict, "33 elsewhere / 34 yours", and the track under Changed Elsewhere |
| stale-save | F7 "an unreadable good answer counts as carried out" | "⚠ Save Not Confirmed", with 30 and the empty Meta Data still in the form |
| apply-dialog | F3 "save, unreadable" | "Import not confirmed: " as the first words, and the last sentence of UX 5.2 added |

### 6.4 Tests of the impacted areas

- All groups of `failed-load`, `stale-save`, `safe-config-writes`, `apply-dialog` and `preset-import-export`.
- `preset-origin` C and D, `first-sign-in` D, E and F, `config-validation` C, `value-ranges` G, `missing-settings` A to H, `entry-list-settings` B to I.
- Added to that list: `track-car-lists` C, E, F, H and I, because they save on the page and I has a slow save, and `connected-drivers` D and E, because they use the Docker buttons and status.
- No Python test file: the server does not change.

## 7. Requirements

| # | Delivered in | Proven by |
| --- | --- | --- |
| UX-1 | 4.5 `readPresets()` | B1, B2 |
| UX-2 | 4.5, 5.2 | B1, B3 |
| UX-3 | 4.5 `reload()` | B4, B5 |
| UX-4 | 3.1, 4.1 | B8 |
| UX-5 | 4.1, 4.3, 4.4, 4.6 | B8, B20 to B22, B28 |
| UX-6 | 4.3, 5.1 | B9, B15 |
| UX-7 | 3.2, 4.3 | B10, B14 |
| UX-8 | 3.2 | B11 to B13 |
| UX-9 | 4.6 | B18, B19, B26 |
| UX-10 | 4.5, 4.6 | B16, B17, B20, B27 |
| UX-11 | 4.4 | B23 |
| UX-12 | 4.2, 4.5, 4.7, 5.3 | B5, B24, B25, 6.2 |
| UX-13 | The next table | 6.4 |

| # | At risk? | Why it still holds |
| --- | --- | --- |
| R1 | Yes: every change goes through the new test in `api()` | The server's own answers match 3.1. A confirmed change takes the same path as before, and `loadPresets()` still empties the fields |
| R2 | Slightly | A confirmed save always brings the new version |
| R3 | No | That branch is not changed |
| R4 | Yes | `version` and `base` stay what the tab loaded, see 3.2 |
| R5 | Slightly: the dialog is renamed | Same texts and conditions. These errors have a status |
| R6 | Yes | `ok: false` with an `error` counts as an answer |
| R7 | Yes: a new case in the same `catch` | It comes first and loads the tabs again. The test for "below 500" is as before |
| R8 | No | The new case returns before the restart |
| R9 | Yes: the check for a slug moves | `confirmed` asks for slug and label, for the check and for the save |
| R10 | Slightly: the list can be unknown | The server refuses to replace without `overwrite`, which only a yes sends |
| R11 | No | The 404 branch is not changed |
| R12 | No | Not touched |
| R13 | No | 401 is handled before the reply is read |
| R14 | No | The lock ends before the dialog opens. Closing it puts the focus on Save |
| R15 | Slightly | The new case is separate and shows no technical details |
| R16 | Slightly: the code of a card moves to `presetCard()` | Moved without a change |
| R17 | No | All texts go through `el()` or `textContent`. No message has a password |

## 8. Existing issues nearby

Not fixed here.

- UX section 11, and the open issues #9, #42, #47, #50, #59, #106, #112, #113, #114 and #119.
- A preset applied while a save is under way, and that save then **fails** without an answer: opening the tab again discards the edits. B15 is the same case with an unconfirmed save. Read in `saveFailed()`, not tried.
- A double click on Restart, Stop or Change Password sends the request twice.
- An error status whose reply is the JSON value `null` shows a JavaScript error text as the reason. Read in `apiError()`, not tried.

## 9. Definition of done

- The behaviours of 6.1 and 6.2 hold, the older checks of 6.3 are corrected, and the tests of 6.4 pass.
- No change in `app/*.py`, no new dependency, no new version number. The README says nothing about this and stays.
- App code and comments do not mention files of the fork.
