# Typed text survives a tab switch: technical design

Status: approved by the user on 2026-12-28. Written against commit `7673351` on 2026-12-28; the code also applies to `883fbd9`, development after #22. Covers [#50](https://github.com/Crooked-One/matts-acc-manager/issues/50) and [#42](https://github.com/Crooked-One/matts-acc-manager/issues/42).

Test plan: [tab-switch-typing-test-plan.md](tab-switch-typing-test-plan.md).

## 1. Summary

- Text typed while repairing an invalid config file is still there after a visit to another tab, as in a normal config tab.
- A load that finishes or fails late never replaces a form or a repair text that was drawn meanwhile.
- An answer that was asked for before a preset was applied is never shown or cached afterwards.

There are no new texts, buttons or messages. One existing message becomes complete: the question before an apply also names a repair tab with typed text.

**Out of scope:** #124, a warning on leaving the page (there is none today for any tab), and the double request in section 7.

## 2. Decisions

| Topic | Decision | Alternative, and why not |
| --- | --- | --- |
| Two loads of one tab at once | The first good answer fills the tab, and the others are dropped. An error is shown only while nothing has been drawn, and a good answer that comes later still replaces it | **Only the newest load counts:** throws away a good answer, so the user waits longer, or sees an error although the file was read. **No second load while one runs:** a request that hangs could no longer be retried by reopening the tab |
| Repair tab, text not changed | Opening it reads the file again, as today. A file that was fixed outside the app then opens as the normal form | Keep it: the user would go on seeing an error that is gone |
| Repair tab, text changed | It stays, also when the file was fixed outside meanwhile. Text put back to what it was counts as not changed | Compare with the file on opening: a normal tab does not either, and the save does it |
| Then Save, with the file fixed outside | Nothing new. The save sends the version of the broken file and `base: null`. The server writes without a question if the file now holds the same settings, and otherwise the dialog about newer settings opens. Cancel keeps the text | |
| A preset was applied or imported and applied | All config tabs load again, a repair tab with typing too, as for a normal tab with typing. The question names the tab first | Keep only repair tabs: they would then offer to replace the preset's file |
| Unsaved changes | A repair tab with typing counts. The earlier reason against it was that Cancel could not keep the text (`apply-dialog-design.md` 5.1), and now it can. Without it, an apply would discard the text without a word | |
| Repair tab, save refused or not confirmed after an apply | The tab is put back with its text, as a normal tab is | |

All were decided by Design.

## 5. Frontend

### 5.1 Why the text is lost today

`showTab()` loads each file that is not in `loadedData`, and a file in repair is never put there. `loadConfig()` does not look at whether anything happened while it waited. Two loads are the rule, not the exception: `showTab()` sets `location.hash`, and the `hashchange` listener calls `showTab()` again, so in a browser the first click on a config tab already starts two.

### 5.2 State

| Variable | Meaning |
| --- | --- |
| `loadedData[name]` | As today. New: `null` for a tab in repair mode. Without an entry, opening the tab loads it, whatever it still shows |
| `unsavedIn[name]` | As today. New: set in repair mode too |
| `awaited[name]` (new) | An object shared by all loads that may still fill the tab. Drawing a form, a reload after a preset and the reload after a save take it away, and the loads that hold it are then dropped, whether they succeed or fail |

Emptying `loadedData` stays the one way to make every tab load again.

```js file=app/static/app.js
<<<<<<<
const loadedData = {}; // file name -> last loaded JSON
const unsavedIn = {}; // file name -> function: does its tab hold changes that were not saved?
=======
const loadedData = {}; // file name -> last loaded JSON; null: its tab shows a file that cannot be read, for repair
const unsavedIn = {}; // file name -> function: does its tab hold changes that were not saved?
const awaited = {}; // file name -> shared by the loads that may still fill its tab. The first good answer does
>>>>>>>
<<<<<<<
  // While a tab is saving it stays as it is: renderEditor() updates it afterwards.
  if (tab.file && !(tab.file in loadedData) && !$("#body-" + id).inert) loadConfig(tab.file, tab.id);
=======
  // While a tab is saving it stays as it is: renderEditor() updates it afterwards.
  if (tab.file && mustLoad(tab.file) && !$("#body-" + id).inert) loadConfig(tab.file, tab.id);
>>>>>>>
<<<<<<<
async function loadConfig(name, tabId) {
  delete unsavedIn[name]; // it reads the controls that are removed here
  $("#body-" + tabId).innerHTML = '<p class="muted">loading…</p>';
  let read;
  try { read = await readConfig(name); } catch (e) { showLoadError(name, tabId, e); return; }
  showConfig(name, tabId, read);
}
=======
/* Does opening the tab read its file? A file for repair is read again until its text is changed: it
   may have been fixed elsewhere. */
function mustLoad(name) {
  return !(name in loadedData) || (loadedData[name] === null && !unsavedIn[name]?.());
}

async function loadConfig(name, tabId) {
  delete unsavedIn[name]; // it reads the controls that are removed here
  $("#body-" + tabId).innerHTML = '<p class="muted">loading…</p>';
  const mine = awaited[name] ??= {};
  let read, error;
  try { read = await readConfig(name); } catch (e) { error = e; }
  if (awaited[name] !== mine) return; // another load has filled the tab, or the file has changed since
  if (error) showLoadError(name, tabId, error);
  else showConfig(name, tabId, read);
}
>>>>>>>
<<<<<<<
  // An unreadable file is not cached, so opening the tab again reads the file again.
  if (read.unreadable) delete loadedData[name];
  else loadedData[name] = read.data;
  delete unsavedIn[name];
=======
  loadedData[name] = read.unreadable ? null : read.data;
  delete awaited[name]; // a later answer must not replace what is typed from here on
  delete unsavedIn[name];
>>>>>>>
<<<<<<<
  let text, values, carried = false, saved = data;
=======
  let text, values, carried = false, saved = unreadable ? null : data;
>>>>>>>
<<<<<<<
      if (!unreadable) loadedData[name] ??= saved;
      askAboutNewer(question(out, inJson, changed, e.changed));
=======
      loadedData[name] ??= saved;
      askAboutNewer(question(out, inJson, changed, e.changed));
>>>>>>>
<<<<<<<
    const outdated = !(name in loadedData); // unreadable file, or a preset was applied meanwhile
=======
    const outdated = unreadable || !(name in loadedData); // not there: a preset was applied meanwhile
    delete awaited[name]; // a load from before this save has the old settings
>>>>>>>
<<<<<<<
      if (!unreadable) loadedData[name] ??= saved; // a preset applied meanwhile took it out: keep the edits
=======
      loadedData[name] ??= saved; // a preset applied meanwhile took it out: keep the edits
>>>>>>>
<<<<<<<
    show(true);
    if (unreadable.text != null) selectLine(ta, unreadable.line); // after the editor is shown and in the page
=======
    show(true);
    if (unreadable.text != null) selectLine(ta, unreadable.line); // after the editor is shown and in the page
    text = ta.value; // not unreadable.text: the editor changes line ends
    unsavedIn[name] = () => ta.value !== text;
>>>>>>>
```

```js file=app/static/presets.js
<<<<<<<
  for (const k of Object.keys(loadedData)) delete loadedData[k];
=======
  for (const k of Object.keys(loadedData)) delete loadedData[k];
  for (const k of Object.keys(awaited)) delete awaited[k]; // answers on their way can be older than the change
>>>>>>>
```

### 5.3 The other paths

| Path | Behaviour |
| --- | --- |
| Try Again | Loads as before. If an earlier load that is still running answers well first, its answer fills the tab |
| Load Newer Settings, Save Unconflicted Changes | They read by themselves and then call `showConfig()`, which drops any load still running |
| Save in repair mode | On success the tab loads again and shows the normal form, as today |
| Save under way | The tab is `inert`, and `showTab()` leaves it alone, as today |
| Preset applied while another tab loads | Its answer is dropped. The tab keeps "loading…" unseen, and opening it loads the file |
| Apply refused (below 500) | Tabs are not reloaded. The message about unsaved changes that are still there can now name a repair tab, and that is true |

**#124:** unchanged. The branches of `saveFailed()` that lose a normal tab's edits after an apply lose a repair text in the same way.

**Traps:**

- Test for `null`, not for a false value: `0`, `false` and `""` are valid JSON, and `loadedData` can hold them.
- Compare the repair text with what the textarea gives back. A browser turns `\r\n` into `\n`, so an untouched file from Windows would otherwise count as changed.
- After an apply, `unsavedIn` still answers for tabs that are no longer in `loadedData`. Look at `loadedData` first, as `mustLoad()` and `unsavedTabs()` do.
- While a repair tab loads again, its `null` is still there and `unsavedIn` is not, hence `?.()`.

## 6. What the tests must prove

**Behaviours of #50** (start with a broken file):

| # | Do | Expected |
| --- | --- | --- |
| B1 | Change the text, open another tab, come back | The typed text, and no new request for the file. Also after two visits, and with text that is valid JSON |
| B2 | Change nothing, fix the file outside, come back | The file is read again, and the tab shows the normal form with the values of the file. If the file is still broken: repair mode with its present text |
| B3 | Change the text and put it back, come back | As B2 |
| B4 | Change the text, fix the file outside with other settings, come back, Save | The typed text; then the dialog about newer settings and nothing written. Cancel, another tab and back: the text is still there. With the same settings in the file: saved without a question, normal form |
| B5 | Change the text, start an apply | The question names the tab. Cancel keeps the text after a tab switch too. An apply that is refused keeps it. After an apply that went through, the tab shows the file |
| B6 | Open a repair tab and change nothing, start an apply | The question names no tab |
| B7 | Save not confirmed in repair, another tab and back | The text and "⚠ Save Not Confirmed" stay. The same if a preset was applied during the save. Save again settles it |
| B8 | Save during which the user opens another tab and returns | The tab stays locked with its text; after the answer the normal form |
| B9 | A file above the size limit (empty editor), text typed, tab switch | The text stays. Without typing the file is read again |
| B10 | A broken file with `\r\n`, not touched, in a real browser | Not named by an apply, and read again on opening |

**Behaviours of #42** (hold answers back and release them one by one):

| # | Do | Expected |
| --- | --- | --- |
| B11 | Open, leave, reopen before an answer. Release one, type, then release the other, which succeeds, fails, or finds a broken file | The typing stays, the tab counts as unsaved, and no error is shown. In both orders of release, and also when the first answer opens repair mode and the typing is there |
| B12 | The first answer fails, the second succeeds | "Could not load this file", then the form |
| B13 | Both fail | The error with Try Again, which works |
| B14 | A load is running, a preset is applied, then the old answer comes, good or failed | It is not shown and not in `loadedData`. With the tab open, the preset's values appear. With the tab closed, opening it loads them. Also if the old answer comes before the new one |
| B15 | A real click on a tab whose file loads slowly, in a real browser | Two requests today (section 7). Typing after the first answer stays after the second |

**What must still work:** Try Again after a failed load, a failed reload after a save, Load Newer Settings and Save Unconflicted Changes (also when their read fails), the reload after a file with invalid values was saved.

**Impacted areas:** no Python test file, because no Python changes. Plans: failed-load A and M; stale-save A, D, E, F and M; untrue-replies A and C; apply-dialog D, E and M; config-validation C and M; missing-settings F; safe-config-writes B; track-car-lists F, H, I and M; and, once development with #22 is merged into this branch, nested-removals D to G and M.

**Older checks this contradicts:** apply-dialog E4 "repair mode does not count". It should expect "Balance of Performance", under a name that says that typed repair text counts.

**Documents to correct with the build:** `apply-dialog-design.md` 5.1 (row "In repair mode") and section 7 (text typed in repair mode); `config-validation-design.md` 5.3 ("`loadedData[name]` is not set"); `track-car-lists-design.md` 5.3 ("An unreadable file is not in `loadedData`"); `untrue-replies-ux.md` UX-6 and section 11; `untrue-replies-design.md` 5.4 and B9 ("not in repair").

## 7. Existing issues nearby

- Each first click on a config tab sends its requests twice, because of the `hashchange` event (5.1). With this change that is harmless, only wasteful.
- An apply that ends while the user has gone, with the browser's Back button, to a tab that is still saving draws that tab again under the lock.
- If the dialog about newer settings opens over an apply that is still running, Load Newer Settings can show what the file held just before it. The next save then asks, so nothing is undone.

## 8. Definition of done

Behaviour in place, the new plan and the impacted areas passing, the older check and the documents of section 6 corrected. No new dependencies, and no change to the README.
