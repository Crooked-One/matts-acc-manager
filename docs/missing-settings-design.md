# Settings missing from a file: technical design

Status: approved by the user on 2026-12-23. Written against commit `334b2bb` on 2026-12-23. Covers [#73](https://github.com/Crooked-One/matts-acc-manager/issues/73).

Specification: [missing-settings-ux.md](missing-settings-ux.md), approved. UX-1 to UX-15 and R1 to R18 below are its numbers. The test plan is written with the build, as `missing-settings-test-plan.md`.

## 1. Summary

A setting that is missing from a config file stays missing until the user gives it a value. Three things in `app/static/app.js` change:

1. **Showing.** An on/off setting that the file does not have is a list with On, Off and "(not set)" instead of an empty tick box. One new function, `toggleField()`, makes both.
2. **Explaining.** `buildForm()` puts the line about "(not set)" above the form when a list outside rows says it.
3. **Saving.** `collectForm()` leaves a setting out when its list says "(not set)", its text field is empty, or its table has no rows, unless the file has the setting.

**The server does not change** (section 4). The other changes are one line of CSS and one entry in the README.

**Out of scope:** what the game server uses for a missing setting, the app's starting values for missing files, rows in lists, and issues 72, 38, 29, 46 and 60.

## 2. Decisions

| Topic | Decision | Alternative, and why not | Decided by |
| --- | --- | --- | --- |
| Look, texts, scope | As in the specification | | User |
| Where the change is made | In the page only | A server that drops settings missing from `base`: it cannot tell an Off that the user chose from one that the form filled in | Design |
| One function for the list and the tick box | `toggleField()`, also for Force Entry List, which has a copy of that code today | A branch in both places: label and hint could differ (UX-12) | Design |
| How `collectForm()` knows what is missing | From the data that the form was built from, plus `base`, the file as last loaded or saved. `renderEditor()` already keeps both | A list of missing settings kept beside them: a third record to update after every save and switch | Design |
| `dflt` in `FIELDS` | Removed. It is the assumed value that must no longer be shown or written | Keep it unused | Design |
| An empty text or list that was typed in Advanced JSON, such as `"password": ""` | Kept, because the user wrote it | Leave it out, as for a field emptied in the form: the switch to the form would drop what the user typed | Design |
| Sessions deleted in Advanced JSON | As today: the form offers one practice session, and the question says "resets". Only this list can still lead to that word | Say "removes": untrue, because a session is written | Design, from section 8 of the specification ("left alone") |

## 3. How a setting is treated

"Has" means that the value is there and not `null`.

| Setting outside rows | The form was built from data that has it | From data that does not have it |
| --- | --- | --- |
| On/off | Tick box, always written | List. On or Off is written, "(not set)" is left out |
| Text, field not empty | Written | Written |
| Text, field empty | Written as empty if the file has the setting, or if the data itself holds `""`. Otherwise left out | Left out |
| `entries` of the entry list and Balance of Performance, no rows | Written as `[]` by the same rule, with `[]` for `""` | Left out |
| Number, other lists | No change: empty or "(not set)" is left out | The same |
| `sessions` | No change | No change: one practice session is offered and written |

The data and the file differ only after a switch from Advanced JSON to the form. Example: the file has no password. The user types one in the form, changes something in Advanced JSON, returns and empties the field. The form's data has the password, the file does not, so it is left out.

**After a save from the form** the form is not built again. So the list stays a list and the line stays. The setting is in the file now, and "(not set)" removes it with the next save. Emptying a text field after that save writes an empty text, because the file has the setting.

**Why untouched settings are never "changes":** the check for unsaved changes and `editsIn()` compare what `collectForm()` gives with what it gave before anyone touched the form. A missing setting is in neither.

**Why "Save anyway?" now tells the truth:** a setting deleted in Advanced JSON is no longer filled in by the form, so it is in the group "removes" by the existing code. This holds also when the setting was off: today there is no question then, because the form writes the same value back.

## 4. Backend

No change. `ConfigStore.save()` writes the settings that it is sent, and `compare()` and `combine()` already treat a missing setting as a value of its own: they report it as added or removed, and take it out when the user removed it. `true_false()` changes only settings that are there. `check_file()` requires no on/off setting. For a missing Server Name it answers "is missing" instead of "must not be empty".

The page still sends `changed`, because the form can still differ from the file without the user: a first session, and numbers that were stored as text.

## 5. Frontend

Apply with `python3 docs/qa_run.py apply docs/missing-settings-design.md`.

```js file=app/static/app.js
<<<<<<<
    { key: "allowAutoDQ", label: "Auto Disqualify", type: "toggle", dflt: 1, hint: "1 = rule-breakers are disqualified automatically; 0 = they get a 30s Stop&Go penalty with three laps to use /dq or /clear" },
=======
    { key: "allowAutoDQ", label: "Auto Disqualify", type: "toggle", hint: "1 = rule-breakers are disqualified automatically; 0 = they get a 30s Stop&Go penalty with three laps to use /dq or /clear" },
>>>>>>>
<<<<<<<
    { key: "randomizeTrackWhenEmpty", label: "Randomize Track When Empty", type: "toggle", dflt: 0, hint: "Switch to a random track when the last driver leaves (resets to the first session)" },
=======
    { key: "randomizeTrackWhenEmpty", label: "Randomize Track When Empty", type: "toggle", hint: "Switch to a random track when the last driver leaves (resets to the first session)" },
>>>>>>>
<<<<<<<
    { key: "ignorePrematureDisconnects", label: "Ignore Premature Disconnects", type: "toggle", dflt: 1, hint: "Keep on — stops drivers losing connections at random (Kunos recommends leaving this on)" },
=======
    { key: "ignorePrematureDisconnects", label: "Ignore Premature Disconnects", type: "toggle", hint: "Keep on — stops drivers losing connections at random (Kunos recommends leaving this on)" },
>>>>>>>
<<<<<<<
  const buildForm = () => {
    formWrap.innerHTML = "";
    if (name === "entrylist") renderEntryListEditor(formWrap, data);
    else if (name === "bop") renderBoPEditor(formWrap, data);
    else renderFormEditor(formWrap, name, data);
  };
=======
  const buildForm = () => {
    const note = el("p", { class: "muted not-set-note", id: "not-set-" + name }, NOT_SET_NOTE);
    formWrap.replaceChildren(note);
    if (name === "entrylist") renderEntryListEditor(formWrap, data);
    else if (name === "bop") renderBoPEditor(formWrap, data);
    else renderFormEditor(formWrap, name, data);
    // Lists in rows have no data-key. The note stays as it is until the form is built again.
    const notSet = Array.from(formWrap.querySelectorAll("select[data-key]")).filter((sel) => pickedValue(sel) === undefined);
    for (const sel of notSet) sel.setAttribute("aria-describedby", note.id);
    if (!notSet.length) note.remove();
  };
>>>>>>>
<<<<<<<
  // the form gives when nobody has touched it. It fills in settings that the file does not have and
  // turns some text into numbers, and none of that is the user's change.
=======
  // the form gives when nobody has touched it. It fills in a first session when there is none and
  // turns some text into numbers, and none of that is the user's change.
>>>>>>>
<<<<<<<
  const formValues = () => JSON.stringify(collectForm(name, data));
=======
  const formValues = () => JSON.stringify(collectForm(name, data, base));
>>>>>>>
<<<<<<<
    const out = inJson ? readText() : collectForm(name, data);
=======
    const out = inJson ? readText() : collectForm(name, data, base);
>>>>>>>
<<<<<<<
  // is: collectForm() adds defaults the user did not type.
=======
  // is: collectForm() can add or correct values that the user did not type.
>>>>>>>
<<<<<<<
      const now = collectForm(name, data);
=======
      const now = collectForm(name, data, base);
>>>>>>>
<<<<<<<
function renderFormEditor(wrap, name, data) {
=======
const NOT_SET_NOTE = "“(not set)” means that this file does not have the setting, so the game server decides what it uses. "
  + "Saving leaves it out until you choose a value.";

/* An on/off setting outside rows: a tick box, or a list with "(not set)" when the setting is missing,
   because an empty tick box would say that it is off. Read either with toggleValue(). */
function toggleField(f, value) {
  const missing = value == null;
  const input = missing ? pickList([[1, "On"], [0, "Off"]], undefined, { "data-key": f.key, "aria-label": f.label })
    : el("input", { type: "checkbox", "data-key": f.key });
  if (!missing) input.checked = value === 1 || value === true;
  rememberStored(input, value);
  const label = el("label", {}, f.label, f.hint ? tipIcon(f.hint) : null);
  return missing ? el("div", { class: "field" }, label, input) : el("div", { class: "toggle-row" }, input, label);
}

/* On or off as the file needs it; undefined leaves the setting out. The game server needs true and
   false in eventRules.json, and reads 1 as off. The other files use 1 and 0. */
function toggleValue(name, input) {
  const on = input.localName === "select" ? pickedValue(input) : Number(input.checked);
  return name === "eventRules" && on !== undefined ? Boolean(on) : on;
}

function renderFormEditor(wrap, name, data) {
>>>>>>>
<<<<<<<
    // dflt = value used when the key is missing from the stored config,
    // so toggles render at their ACC handbook default instead of 0/off.
    const val = data[f.key] !== undefined ? data[f.key] : f.dflt;
=======
    if (f.type === "toggle") { grid.appendChild(toggleField(f, data[f.key])); continue; }
    const val = data[f.key];
>>>>>>>
<<<<<<<
    } else if (f.type === "toggle") {
      const row = el("div", { class: "toggle-row" });
      const cb = el("input", { type: "checkbox", "data-key": f.key });
      cb.checked = val === 1 || val === true;
      rememberStored(cb, data[f.key]);
      const tlabel = el("label", {});
      tlabel.appendChild(document.createTextNode(f.label));
      if (f.hint) tlabel.appendChild(tipIcon(f.hint));
      row.append(cb, tlabel);
      grid.appendChild(row);
      continue;
    } else {
=======
    } else {
>>>>>>>
<<<<<<<
  const forceRow = el("div", { class: "toggle-row", style: "max-width:460px;margin-bottom:14px" });
  const cb = el("input", { type: "checkbox", id: "forceEntryList" });
  cb.checked = data.forceEntryList === 1 || data.forceEntryList === true;
  rememberStored(cb, data.forceEntryList);
  const forceLabel = el("label", {});
  forceLabel.appendChild(document.createTextNode(FORCE_ENTRY_LIST.label));
  forceLabel.appendChild(tipIcon(FORCE_ENTRY_LIST.hint));
  forceRow.append(cb, forceLabel);
  wrap.appendChild(forceRow);
=======
  const forceField = toggleField(FORCE_ENTRY_LIST, data.forceEntryList);
  forceField.setAttribute("style", "max-width:460px;margin-bottom:14px");
  forceField.querySelector("[data-key]").id = "forceEntryList";
  wrap.appendChild(forceField);
>>>>>>>
<<<<<<<
/* ---------- collect form values into the data object ---------- */
function collectForm(name, data) {
  const out = { ...data }; // keep unknown keys
  const body = $("#body-" + tabIdForFile(name));
  if (name === "entrylist") {
    const force = $("#forceEntryList");
    if (!keepsStored(force)) out.forceEntryList = force.checked ? 1 : 0;
    out.entries = Array.from($("#entrylist-entries").children).map((card) => {
=======
/* ---------- collect form values into the data object ---------- */
/* `data` is what the form was built from, `base` what the file held when the tab last loaded or saved
   it. They differ after a switch from Advanced JSON. A missing setting stays missing until the user
   gives it a value. */
function collectForm(name, data, base) {
  const out = { ...data }; // keep unknown keys
  const body = $("#body-" + tabIdForFile(name));
  // An empty field or list is saved if it empties what the file has, or if Advanced JSON has it empty.
  // Otherwise the setting is still missing.
  const savesEmpty = (key, empty) => data[key] != null && (base?.[key] != null || sameJson(data[key], empty));
  const setRows = (rows) => { if (rows.length || savesEmpty("entries", [])) out.entries = rows; else delete out.entries; };
  for (const f of fieldsOf(name)) {
    const node = f.fields ? null : body.querySelector(`[data-key="${f.key}"]`);
    if (!node || keepsStored(node)) continue;
    if (f.type === "toggle") out[f.key] = toggleValue(name, node);
    else if (f.type === "number") out[f.key] = node.value === "" ? null : Number(node.value);
    else if (f.type === "select") out[f.key] = pickedValue(node);
    else out[f.key] = node.value !== "" || savesEmpty(f.key, "") ? node.value : null;
    if (out[f.key] == null) delete out[f.key];
  }
  if (name === "entrylist") {
    setRows(Array.from($("#entrylist-entries").children).map((card) => {
>>>>>>>
<<<<<<<
      return { ...(isRow(entry) ? entry : {}), drivers };
    });
    return out;
  }
  if (name === "bop") {
    out.entries = $$("#bop-table tbody tr").map((tr) => collectRow(tr));
    return out;
  }
  for (const f of FIELDS[name] || []) {
    const node = body.querySelector(`[data-key="${f.key}"]`);
    if (!node || keepsStored(node)) continue;
    // The game server needs true and false in eventRules.json, and reads 1 as off. The other files use 1 and 0.
    if (f.type === "toggle") out[f.key] = name === "eventRules" ? node.checked : Number(node.checked);
    else if (f.type === "number") out[f.key] = node.value === "" ? null : Number(node.value);
    else if (f.type === "select") out[f.key] = pickedValue(node);
    else out[f.key] = node.value;
    if (out[f.key] == null) delete out[f.key];
  }
=======
      return { ...(isRow(entry) ? entry : {}), drivers };
    }));
    return out;
  }
  if (name === "bop") {
    setRows($$("#bop-table tbody tr").map((tr) => collectRow(tr)));
    return out;
  }
>>>>>>>
```

```css file=app/static/styles.css
<<<<<<<
.toggle-row .hint { display: block; }
=======
.toggle-row .hint { display: block; }
.not-set-note { font-size: .82rem; line-height: 1.45; max-width: 760px; margin: 0 0 14px; }
>>>>>>>
```

**The list** is an ordinary `pickList()`: "(not set)" comes last because the missing value is in none of its options. It has the class `field`, so size, focus and the phone layout are those of the other lists. Its name for a screen reader is `aria-label`, without the text of the hint.

**The line** is tied with `aria-describedby` to each list that says "(not set)" when the form is built. That happens on loading, on a return from Advanced JSON with changes, and after a save from Advanced JSON, while the form is hidden.

**Traps**

- `toggleValue()` must return `undefined` for "(not set)" before anything turns it into a number or a boolean: `Number(undefined)` is written as `null`, and `Boolean(undefined)` is the bug again.
- `base` must be updated before `formValues()` runs after a save. `savedAs()` does so already.
- A list inside a row has `data-role`, not `data-key`. This is how the line ignores rows, so do not give row fields a `data-key`.
- A wrong value such as `2` or `"yes"` is not missing. It keeps its tick box, so that the save check names it.
- Force Entry List keeps the id `forceEntryList`.

### README (UX-15)

```md file=README.md
<<<<<<<
  - A save **never silently undoes a newer change**. If the settings were changed after the
=======
  - A save **leaves out settings that are not in the file**. The form shows them as "(not set)"
    or as an empty field, and the game server decides what it uses for them. They are written
    once you give them a value.
  - A save **never silently undoes a newer change**. If the settings were changed after the
>>>>>>>
```

### Release notes

For whoever publishes the next version. This change does not bump it.

> **Settings that are missing from a config file are no longer written as off.** The form shows them as "(not set)", and a save leaves them out until you choose a value. Earlier versions wrote them when the tab was saved, most of them as off, and the app cannot tell those from the ones you chose. After updating, check Register to Lobby and LAN Discovery (Network), Refuelling Allowed (Race Rules), and Dump Leaderboards, Short Formation Lap and Broadcast Driver Swaps (Server).

## 6. Tests

No new Python tests: the server does not change, and its tests cannot reach the form. Everything below belongs in the test plan. Unless marked "browser", `node docs/qa_page.js` can check it.

### For the test plan

"Smallest file" means a file with only what a save requires: Server Name; the two ports and Max Connections; Track and one session; and `{}` for the other four.

1. **The main check.** For each of the seven tabs with its smallest file: open, save, save again, save from Advanced JSON, return and save. The file holds the same text each time, and the tab never counts as having unsaved changes.
2. **One change at a time.** For every setting that the smallest file lacks: give it a value and save. Only that setting is added, as true or false in Race Rules and as 1 or 0 elsewhere.
3. **And back.** For every on/off setting: On, save, "(not set)", save, without a question. The file is as before. On and then "(not set)" without a save is no unsaved change.
4. **What is shown.** The options and their order, "(not set)" chosen, the label as name, no tick box for a missing setting. The line with its exact text, once, in every tab with such a list; none in Balance of Performance, in a complete file and in a missing file.
5. **Text and rows.** Typed and emptied: left out. Emptied when the file has it: `""`. A row added and removed: `entries` stays missing. The example in section 3. `""` and `[]` typed in Advanced JSON are kept.
6. **Views.** On appears in the text and "(not set)" does not. A setting added in the text is a tick box, a deleted one a list with the line. Saving then asks "Saving removes 1 setting from this file: registerToLobby. Save anyway?", also if it was off. No writes nothing. Sessions and Meta Data deleted together: one is reset, one removed.
7. **Newer changes.** Someone adds the setting while the tab says "(not set)": "On new" under Changed Elsewhere, and Save Unconflicted Changes keeps it beside the user's own change. The user removes or deletes a setting while another changes elsewhere: "On → — removed", and the merge leaves it out. Both choose different values: a conflict.
8. **Special values.** `null` is "(not set)" and a save drops it, also for `forceEntryList` and `entries`. `2`, `"yes"` and `[]` give a tick box and a refused save. A missing Server Name is refused with "is missing". Only `isPrePhaseLocked` in the file: Lock Preparation Phase says "(not set)" and neither name is written.
9. **Browser:** the list beside tick boxes on a desktop; 320px and 760px width; tab order, arrow keys and first letters; the focus after a save; the name and description in the accessibility tree.

### Older checks this contradicts

| Plan | Check | What to expect instead |
| --- | --- | --- |
| `qa_fixtures/stale_save.js` | `tick()` sets `checked`, which does nothing on a list. Causes the failures of C17, C18 and C61 in the stale-save plan | `tick()` picks On or Off when the control is a list. These three then hold unchanged. C61 can also pick "(not set)" |
| stale-save | C19 `allowAutoDQ`, "undone after a visit to the text": undone by ticking the box, the old assumed value. Passes for the wrong reason until `tick()` is corrected | Undone by picking "(not set)" |
| stale-save | C27 Central Entry List Path deleted in the text: written as `""` | The setting is gone from the file |
| stale-save | C56 `entries` deleted in the text: compared row by row, and written as `[]` | One line, `entries: [{…` → "— removed", and `entries` is gone from the file. This is what a save from the text shows today |
| stale-save | C20 and C29 (defaults carried into the text, one deleted again), and the comment above `FILE` that the form fills in the rest | They pass, but their titles describe what no longer happens. Reword them: nothing is carried beside the edit |
| track-car-lists | B5 adds `forceEntryList: 0` to what it expects | The file as it was |
| track-car-lists | C5 lets a form fill in missing switches, with the pattern `filledIn`. Passes, but would hide this bug | No difference at all; remove the pattern |
| track-car-lists | H3 leaves out every setting that a save adds as 0. Passes, but would hide this bug, like C5 | No difference at all; remove the filter |
| track-car-lists | F16 `null` for LAN Discovery is saved as 0 | Left out. `true` is still saved as 1 |
| track-car-lists | F18 Force Entry List "set again in the form", by ticking | Pick On. The rest holds |
| track-car-lists | F18 "yes saves" expects `entries: []` | `entries` is gone from the file |
| track-car-lists | F18 a deleted setting that was off: "nothing to ask" | The question that it is removed. After No the file still has it |

Lines 120 and 122 of the stale-save plan stay as they are: the file in that example has a Meta Data text, and emptying it still writes `""` (R5).

### Requirements

| # | Delivered by | Tested by |
| --- | --- | --- |
| UX-1 | Section 3, `collectForm()` | 1, 8 |
| UX-2 | Section 3, `collectForm()` | 2 |
| UX-3 | `data` and `base`, both kept by `renderEditor()` and updated by `savedAs()`, `showConfig()` and the switch between views | 3, 5, 6, 7 |
| UX-4 | `toggleField()` | 4 |
| UX-5 | `toggleValue()` | 2, 3 |
| UX-6 | `toggleField()`: a list only for a missing value | 4, 8 |
| UX-7 | `NOT_SET_NOTE`, `buildForm()` | 4, 6 |
| UX-8 | `savesEmpty()` in `collectForm()` | 5 |
| UX-9 | `setRows()` in `collectForm()` | 5, 8 |
| UX-10 | Nothing is filled in, so the existing question says "removes" | 6 |
| UX-11 | Section 3, "Why untouched settings are never changes" | 1, 3, 7 |
| UX-12 | `toggleField()` reads label and hint once, for both | 4 |
| UX-13 | An ordinary list in `.field`; `aria-label`; `aria-describedby` | 4, 9 |
| UX-14 | The next table | Older plans, and the checks named there |
| UX-15 | README and release notes in section 5 | Reading |

### What must not change

| # | At risk? | Why it still holds |
| --- | --- | --- |
| R1 | Yes | Every value that is there gives the same tick box, and the line needs a list with "(not set)". C5 of the track-car plan, made strict, checks it |
| R2 | Yes, the code moved | `toggleValue()` is the only place that decides it, for both controls |
| R3 | Little | `pickList()` and `pickedValue()` are unchanged |
| R4 | Little | The line for numbers in `collectForm()` is unchanged |
| R5 | Yes | `savesEmpty()` is true when the file has the setting |
| R6 | Yes | `rememberStored()` and `keepsStored()` are used as before, and a wrong value is not missing |
| R7 | Little | `collectForm()` still starts from all the data and removes only settings that the form shows |
| R8 | No | `collectRow()` and the row editors are unchanged |
| R9 | Yes | The starting values have every on/off setting, so there is no list. Settings that they lack, such as Meta Data, are no longer added as empty when the file is created |
| R10 | No | The server drops the old name before the page sees it. The new name then says "(not set)" |
| R11 | Yes | `savedAs()` updates `data` and `base` together, and brings the other view up to date as before |
| R12 | Yes | An unchanged view still leaves the other alone, and an empty value from the text is kept |
| R13 | Yes | The question is unchanged. More settings reach it as removed |
| R14 | Little | The server compares as before. The form adds less that is not the user's |
| R15 | Yes | Section 3, unsaved changes |
| R16 | No | Preview, Apply, export and import do not use the form |
| R17 | Little | The warning and repair mode are above and beside the form. The form is built after a repair as on loading |
| R18 | No | Every save is still sent and written, also without a change |

## 7. Existing issues nearby

Not part of this change.

- A missing Track is a list that says "(not set)", so the line appears, as specified. But the server needs a track, and a save without one is refused. The yellow warning above the form says so.
- After a switch between the views that carried a change over, the tab counts as having unsaved changes even if the user then undoes the change. This is so for every field today.
- An `entries` list that is removed as a whole is named `entries` in the dialog about newer settings, because it has no label.

## 8. Definition of done

- The code of section 5 is applied, the test plan is written and passes, and the older checks are corrected as listed.
- Every requirement and R1 to R18 hold. The browser checks were run, or are reported as not run.
- The README is updated. The version is not changed, and the release note is handed to whoever publishes.
- App code and comments name no file in `docs/`, no test file and no issue number.
