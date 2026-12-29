# Items removed in Advanced JSON: technical design

Status: approved by the user on 2026-12-28. Written against commit `6e79b28` on 2026-12-28. Covers [#22](https://github.com/Crooked-One/matts-acc-manager/issues/22).

Specification: [nested-removals-ux.md](nested-removals-ux.md), approved. UX-1 to UX-16 and R1 to R12 below are its numbers. Test plan: [nested-removals-test-plan.md](nested-removals-test-plan.md).

## 1. Summary

Before a save, the page counts the sessions, car entries, drivers and BoP entries that the tab loaded or last saved, and those that the save writes. If there are fewer because of a deletion in Advanced JSON, a dialog of the app says how many. Removed and reset settings, which the browser's `confirm()` asks about today, are in the same dialog. Nothing is sent before Save is chosen in it.

The change is in `app/static/app.js`, with one rule in `styles.css`. **The server does not change**, and neither do the presets.

**Out of scope:** as in the specification.

## 2. Decisions

| Topic | Decision | Alternative, and why not | Decided by |
| --- | --- | --- | --- |
| Look, words, when it asks | As in the specification | | User |
| How items are compared | By number, for each kind | By content: an edited item cannot be told from a replaced one | User (Q2) |
| How the page knows that the *text* removed items | At each switch from Advanced JSON to the form it compares the text with what the text was when the views last agreed. The difference is the text's own, because the form's changes are already in both. It adds up in `itemsGone` (4.2) | Compare the form with the file on saving: it cannot see who removed an item, so ✕ would ask (R3) | Design |
| In doubt about who removed an item | Ask. The dialog is still true, because it says what the file loses | Say nothing: breaks the promise of UX section 1 | Design |
| Only settings were deleted in the text, and an item was removed with ✕, saved from the form | The dialog names the settings only | Name the item as well. UX 5.3 lets items in only if the text removed some, and a setting emptied in the form is not named either | User, 2026-12-28 |
| The dialog | One general function, `askFirst()`, that answers with true or false | One for this question only. The general one costs nothing more, and #128 can use it | Design |
| The tab while the question is open | Locked with the `lock()` that a save already uses | Rely on the modal dialog alone: the browser's Back button still switches tabs behind it, and `showTab()` could then load the tab again | Design |
| Second click of a double click | One function, `ignoreDoubleClick()`, that stops it before it reaches anything, both when the dialog opens and when it closes | `ev.detail > 1` on each button, as in the other dialogs: it cannot protect the page behind, and a phone may report 1 for every tap | Design |

## 3. How a save asks

1. Press Save. The number fields and the text are checked as today.
2. `removed` and `reset` settings are found as today.
3. Items: `fewerItems()` gives how many fewer of each kind the save writes. They are named if the save is from Advanced JSON, or if a kind that has fewer also has a count in `itemsGone`. Then every kind with fewer is named, except in a list that is itself named as removed or reset.
4. Nothing found: the save goes on, as today.
5. Otherwise the content of the question and of the save is compared with `agreed`, the save that was agreed to and then not confirmed. If it is the same, there is no question.
6. The tab is locked and the dialog opens, with the focus on Cancel. It closes with any answer, the tab is unlocked, and Save in the tab gets the focus.
7. Cancel, Escape or the back gesture: nothing else happens. Save: `send()` runs, as today, with the settings read in step 1.

## 4. Code

Apply with `python3 docs/qa_run.py apply docs/nested-removals-design.md`.

### 4.1 Counting

| File | Kind | Counted |
| --- | --- | --- |
| `event` | session | Length of `sessions` |
| `entrylist` | car entry, driver | Length of `entries`; the lengths of `drivers` in all of them together |
| `bop` | BoP entry | Length of `entries` |

Anything that is not a list counts as 0, and an entry that is not an object has no drivers. So damaged lists cannot throw (UX-10).

```js file=app/static/app.js
<<<<<<<
/* Pretty display name for list values: "mount_panorama" -> "Mount Panorama".
=======
/* The items in the lists of the config files: the setting that holds the list, the words for one and
   for several, and how many `data` has. Anything can be in a damaged file, and counts as none. */
const listLength = (list) => (Array.isArray(list) ? list.length : 0);
const ITEM_KINDS = {
  event: [{ key: "sessions", one: "session", many: "sessions", count: (data) => listLength(data.sessions) }],
  entrylist: [
    { key: "entries", one: "car entry", many: "car entries", count: (data) => listLength(data.entries) },
    { key: "entries", one: "driver", many: "drivers",
      count: (data) => (Array.isArray(data.entries) ? data.entries : []).reduce((sum, e) => sum + listLength(e?.drivers), 0) },
  ],
  bop: [{ key: "entries", one: "BoP entry", many: "BoP entries", count: (data) => listLength(data.entries) }],
};
const itemKinds = (name) => ITEM_KINDS[name] || [];

/* How many items fewer `after` has than `before`, for each of itemKinds(name). Below 0: more. */
const fewerItems = (name, before, after) => itemKinds(name).map((kind) => kind.count(before) - kind.count(after));

/* Pretty display name for list values: "mount_panorama" -> "Mount Panorama".
>>>>>>>
```

### 4.2 What the text removed

`itemsGone` has a number for each kind: how many items the text took away that it has not put back. It lives beside `deleted`, which does the same for settings, and is emptied with it after a save.

| At a switch from Advanced JSON to the form with a changed text | `itemsGone` |
| --- | --- |
| The list is the same as in the file | 0 |
| Otherwise | What it was, plus what the text has fewer now, but never below 0 |

A switch to Advanced JSON does not change it, and neither does a switch without an edit. The form's changes never count, because `text` already holds them when the text is edited.

The limit at 0 matters: two sessions added in the text and removed again with ✕ must not hide a session that the text deletes later. The first row lets ✕ stay without a question after everything was put back.

**The starting session.** `deleted` already treats a deleted `sessions` as reset. An emptied list now goes the same way, if the text removed a session. That is asked of `itemsGone` after its update, not of the text alone: with an emptied list the text can be edited again elsewhere, and the form then fills in the starting session a second time, although the text had none left to remove.

```js file=app/static/app.js
<<<<<<<
  const deleted = new Map();
=======
  const deleted = new Map();
  // Items removed in the text and not put back there, a number for each of itemKinds(). In doubt it is
  // too high, never too low: it only decides whether to ask, and the question counts for itself.
  let itemsGone = [];
>>>>>>>
<<<<<<<
      const removed = removedKeys(JSON.parse(text), next);
=======
      const before = JSON.parse(text);
      const removed = removedKeys(before, next);
      const fewer = fewerItems(name, before, next);
      itemsGone = itemKinds(name).map(({ key }, i) => (sameSetting(next[key], base[key]) ? 0
        : Math.max(0, (itemsGone[i] || 0) + fewer[i])));
      // The form puts its first session in place of an emptied list, as it does for a deleted one.
      if (name === "event" && "sessions" in next && !listLength(next.sessions) && itemsGone[0]) removed.push("sessions");
>>>>>>>
<<<<<<<
    deleted.clear();
=======
    deleted.clear();
    itemsGone = [];
>>>>>>>
```

### 4.3 The question

```js file=app/static/app.js
<<<<<<<
  // The question about removed settings, with what was to be saved, that the user said yes to: `asked`
=======
  // The question about what a save removes, with what was to be saved, that the user said yes to: `asked`
>>>>>>>
<<<<<<<
  let asked = null, agreed = null;
  saveBtn.onclick = async () => {
=======
  let asked = null, agreed = null;
  saveBtn.onclick = async (ev) => {
>>>>>>>
<<<<<<<
    // Advanced JSON replaces the whole file, so say what would disappear. A form save does so
    // only for settings removed in the text: one emptied in the form was meant to go.
=======
    // Advanced JSON replaces the whole file, so say what would disappear. A form save does so
    // only for what was removed in the text: what was emptied or removed in the form was meant to go.
>>>>>>>
<<<<<<<
    asked = null;
    if (gone.length || reset.length) {
      const count = (keys) => `${keys.length} setting${keys.length === 1 ? "" : "s"}`;
      const names = (keys) => keys.slice(0, 10).join(", ") + (keys.length > 10 ? ` and ${keys.length - 10} more` : "");
      const parts = [];
      if (gone.length) parts.push(`Saving removes ${count(gone)} from this file: ${names(gone)}.`);
      if (reset.length) parts.push(`Saving resets ${count(reset)} that you deleted in Advanced JSON: ${names(reset)}.`);
      const question = `${parts.join(" ")} Save anyway?`;
      asked = JSON.stringify([question, out]);
      if (asked !== agreed && !confirm(question)) return;
    }
=======
    // Text that is no object has no items to compare. The server refuses it.
    const fewer = isRow(out) ? fewerItems(name, before, out) : [];
    const byText = inJson || fewer.some((n, i) => n > 0 && itemsGone[i]);
    const items = itemKinds(name).flatMap(({ key, one, many }, i) => (
      byText && fewer[i] > 0 && !gone.includes(key) && !reset.includes(key) ? [`${fewer[i]} ${fewer[i] === 1 ? one : many}`] : []));
    asked = null;
    if (gone.length || reset.length || items.length) {
      const settings = (keys) => (keys.length ? [`${keys.length} setting${keys.length === 1 ? "" : "s"}: ${keys.slice(0, 10).join(", ")}`
        + (keys.length > 10 ? ` and ${keys.length - 10} more` : "")] : []);
      const removes = [...settings(gone), ...items];
      const resets = settings(reset);
      asked = JSON.stringify([removes, resets, out]);
      if (asked !== agreed) {
        const part = (text, lines) => (lines.length ? [el("p", { class: "dialog-warning" }, `⚠ ${text}`),
          el("ul", { class: "problem-list" }, ...lines.map((line) => el("li", {}, line)))] : []);
        const unlock = lock(); // the browser's Back button could otherwise load the tab again meanwhile
        const yes = await askFirst(`Save ${configLabel(name)}?`, [...part("Saving removes from this file:", removes),
          ...part("Saving resets what you deleted in Advanced JSON:", resets)], "Save", ev).finally(unlock);
        saveBtn.focus({ preventScroll: true });
        if (!yes) return;
      }
    }
>>>>>>>
```

### 4.4 The dialog

`askFirst()` builds the dialog from the parts that the import dialog uses: the class `import-dialog`, a heading, `dialog-warning` and `dialog-actions`. Its name is the heading, its description everything between heading and buttons, lists included.

The button that goes on resolves the promise before the dialog closes. The `close` event then answers false, which counts only if no button did: Escape and the back gesture.

`ignoreDoubleClick(first)` listens on the window, before anything else sees an event. It stops a press and a click if the browser counts it as the second or later of a series, or if it comes within half a second and 20 pixels of the first. Any other press, click or key ends it. A click made with the keyboard has no such successor, so it does nothing then.

```js file=app/static/app.js
<<<<<<<
/* Select one line (from 1) of a textarea and scroll to it. The textarea must be visible. */
=======
/* Keep the rest of a double click from pressing what is there now, after `first`, its first click,
   opened or closed a dialog. Not every phone counts taps, so time and place decide too. */
function ignoreDoubleClick(first) {
  if (!first?.detail) return; // pressed with a key
  const types = ["mousedown", "click", "keydown"];
  const next = (ev) => {
    const same = ev.timeStamp - first.timeStamp < 500 && Math.hypot(ev.clientX - first.clientX, ev.clientY - first.clientY) < 20;
    if (ev.detail > 1 || (ev.detail && same)) { ev.preventDefault(); ev.stopImmediatePropagation(); return; }
    for (const type of types) window.removeEventListener(type, next, true);
  };
  for (const type of types) window.addEventListener(type, next, true);
}

/* Ask before something is done, instead of confirm(). `about`: the elements below the heading. `yes`:
   the button that goes on. `click`: the event that led here. Resolves to true, or to false after
   Cancel, Escape or the back gesture of a phone. */
function askFirst(title, about, yes, click) {
  return new Promise((resolve) => {
    const answer = (value) => (ev) => { ignoreDoubleClick(ev); resolve(value); dialog.close(); dialog.remove(); };
    const cancelBtn = el("button", { type: "button", onclick: answer(false) }, "Cancel");
    const dialog = el("dialog", { class: "import-dialog ask-dialog", "aria-labelledby": "ask-title", "aria-describedby": "ask-about" },
      el("h2", { id: "ask-title" }, title),
      el("div", { id: "ask-about" }, ...about),
      el("div", { class: "dialog-actions" },
        el("button", { type: "button", class: "primary", onclick: answer(true) }, yes),
        cancelBtn)); // last, and with the focus, so that pressing Enter by accident changes nothing
    dialog.addEventListener("close", () => { dialog.remove(); resolve(false); }); // counts only if no button did
    document.body.appendChild(dialog);
    dialog.showModal();
    cancelBtn.focus({ preventScroll: true }); // on a small screen the text must be read first
    dialog.scrollTop = 0;
    ignoreDoubleClick(click);
  });
}

/* Select one line (from 1) of a textarea and scroll to it. The textarea must be visible. */
>>>>>>>
```

```css file=app/static/styles.css
<<<<<<<
.problem-list li { margin: 4px 0; }
=======
.problem-list li { margin: 4px 0; }
.ask-dialog .problem-list { max-height: none; overflow: visible; } /* the dialog scrolls, not a part of it */
>>>>>>>
```

## 5. Traps

- `lock()` must end before Save in the tab gets the focus: an element in a locked tab cannot have it. `send()` then locks again.
- Update `itemsGone` before `inLine()`, which replaces the old text.
- The count is for the question only. Never use `itemsGone` as the number on screen: the number is always the file before and after (UX-3).
- Text that is valid JSON but no object, such as `null` or `[]`, asks nothing and is refused by the server, as today.
- `ask-about` is one element around all paragraphs and lists. With the description on the first paragraph alone, a screen reader would not say what goes.
- The limits of 500 ms and 20 px are only for browsers that report every tap as a first one. Where taps are counted, a slower double click is caught too.

## 6. What the tests must prove

Expected words are in UX 5.1. Look for the **dialog**, its lines and the requests sent, never for the number of `confirm()` calls alone.

### 6.1 Behaviours

| # | Behaviour | Expected | Proves |
| --- | --- | --- | --- |
| B1 | From three sessions, delete one in the text and save there | Heading "Save Race Weekend?", "1 session". Nothing sent, file unchanged, until Save. Then exactly one request | UX-1, UX-5 |
| B2 | The same, but switch to Form, back, and to Form again, then save from the form | The same dialog | UX-2 |
| B3 | Remove one with ✕ and save from the form: at once, after two switches, and after another edit in the text | No dialog, saved | UX-2, R3 |
| B4 | Remove one with ✕, switch, save from Advanced JSON | "1 session" | UX 6 |
| B5 | Delete one in the text and another with ✕, save from the form | "2 sessions" | UX-3, UX 5.3 |
| B6 | Delete one in the text. Put it back in the text, or add one in the form | No dialog | UX-2, UX-3 |
| B7 | Add two in the text, remove both with ✕, delete one in the text, save from the form | "1 session" | UX-2, the limit at 0 |
| B8 | Empty the list in the text, edit another field in the form, put the list back in the text, then ✕ on one | No dialog | UX-2, the first row of 4.2 |
| B9 | Edit, reorder and replace items; delete `timeMultiplier` of a session | No dialog | UX-4, UX-11 |
| B10 | Entry list, from both views: a car with two drivers; one driver; all drivers of a car, as `[]`, missing or `null`; a driver moved; a car deleted and its drivers moved; all cars | "1 car entry" and "2 drivers"; "1 driver"; "2 drivers"; no dialog; "1 car entry"; all cars and all drivers | UX-1 to UX-4 |
| B11 | One BoP entry | "1 BoP entry" under "Save Balance of Performance?" | UX-1 |
| B12 | `entries` deleted; and then a car added in the form | "1 setting: entries" alone; then the cars and drivers that are missing | UX-6 |
| B13 | `sessions` emptied, and deleted, in a file with one session and in one with three; save from the form | "Saving resets …", "1 setting: sessions", nothing else. The same after further switches, after another edit in the text, and after another edit in the form | UX-7, R2 |
| B14 | As B13, then change the starting session | One session in the file: no dialog. Three: "2 sessions" | UX-7 |
| B15 | A setting and a session; a setting removed and `sessions` reset; only settings, also more than 10, in a tab without lists | One dialog, lines and groups in the order of UX 5.1, "and N more" | UX-5, R1 |
| B16 | A setting deleted in the text and an item removed with ✕, saved from the form | Only the setting | Section 2 |
| B17 | Cancel and Escape, from both views | Nothing sent; text, form, view, edits and the text beside Save as before. The next Save asks again | UX-8, R5 |
| B18 | Save in the dialog, then Save again | Second save without a dialog | UX-9 |
| B19 | The save is not confirmed, written and not written. Save again; or edit first | Not asked; asked | UX-9, R7 |
| B20 | The file changed elsewhere | This dialog first. After Save it is gone, and the one about newer settings is the only one open. None of its answers brings this one back. After its Cancel, Save asks again | UX-16, R6 |
| B21 | The save is refused: a value, the disk | This dialog, then "Not saved", one at a time. The next Save asks again | UX-16 |
| B22 | A number field holds "1e"; the text is not JSON | Only the message of today | UX-16 |
| B23 | While the dialog is open, go to another tab and back with the address, with the tab's file also taken out of `loadedData` | The tab is not loaded again. Save writes what the dialog was about | UX-15 |

### 6.2 Damaged input (UX-10)

In the text: `sessions` and `entries` as `null`, text, a number or an object; `entries` with `null`, a number, text, and an entry whose `drivers` is text. In the file already: the same. Then Save still works: no error in the page, a question where the file gets fewer items (all of them, when a list becomes something else), and after it the server's list of problems, with nothing written. The whole text as `null`, `[]`, `5`: no dialog, refused. From the form, `sessions` as `null` or text is named as reset, and `entries` as `null` counts like an emptied list. A setting named `<b>x</b>` is shown as text.

### 6.3 Only in a real browser

| # | What | Expected | Proves |
| --- | --- | --- | --- |
| W-a | Look at 1280, 760, 375 and 320 px, one line and 14 settings with names of 70 characters, also in a window 300 px high | As wide as the import dialog: 520 px, or in a narrower window what the browser leaves a dialog, 34 px less than the window; colours of the import dialog; Save, then Cancel; stacked, full width and at least 44 px high up to 760 px; nothing scrolls sideways; the dialog scrolls, not the list; it opens at its top | UX-13 |
| W-b | Keys | Cancel has the focus. Enter cancels. Escape cancels. Tab and Shift+Tab reach both buttons, and never anything on the page behind (after the last button Chrome gives the focus to the browser itself, and the page then reports none). After Cancel, Escape and a finished save, Save in the tab has the focus. A held Enter on Save in the tab sends nothing | UX-13 |
| W-c | A click outside | Nothing | UX-13 |
| W-d | The browser's accessibility tree | The heading is the name. The description has the warning and every line, in both groups | UX-13 |
| W-e | Double click on Save in the tab, on Save and on Cancel in the dialog. Do it with a counted double click, with two clicks that are each reported as the first, and with two taps on a touch screen. Put a button of the page exactly behind the one in the dialog | The dialog opens once and stays; one save; none. The button behind gets nothing. A new click on it 600 ms later works | UX-14 |

### 6.4 What must not change

| # | At risk? | Why it holds |
| --- | --- | --- |
| R1 | Yes, the code around it changes | `gone` and `reset` are found by the same lines. Only their words and the place where they are shown change |
| R2 | Yes | `deleted` treats a deleted `sessions` as before. Its line is in the same dialog |
| R3 | Yes | `itemsGone` counts only what changed between two texts. B3 |
| R4 | A little | `setAgain()` is unchanged. A deleted `entries` or `sessions` that is set again with fewer items is now counted (UX 5.3) |
| R5 | Yes | Cancel returns before anything is sent or stored. The lock ends in `finally` |
| R6 | Yes, the order is now asynchronous | `send()` is called only after the answer, and the dialog is out of the page by then |
| R7 | Yes | `asked` and `agreed` are set at the same points as before. They compare the lines and the whole content |
| R8 | No | In repair mode there is nothing to compare with, so every count is 0 or below |
| R9 | Yes | Nothing found: no lock, no dialog, the same path as before |
| R10 | A little | Switching only adds the count. It asks nothing and sends nothing |
| R11 | A little | `askFirst()` is new and used only here. Its CSS rule needs the class `ask-dialog`. No other dialog changes |
| R12 | No | `collectForm()` is unchanged. Blank rows are gone before the count |

### 6.5 Impacted areas

No Python file changes, so there is no Python test to run. Plans and groups, besides the new plan:

| Plan | Groups |
| --- | --- |
| `missing-settings` | A, C, E, F, G |
| `track-car-lists` | F, H, I, M |
| `stale-save` | C, D, F, K, M |
| `untrue-replies` | A, F |
| `config-validation` | M |
| `entry-list-settings` | C, D, I |
| `safe-config-writes` | B |

### 6.6 Older checks this contradicts

They stay as strict as they are, and expect the dialog: its heading, the lines, and Save or Cancel in it instead of `confirmAnswer` or `b.answers`. **Answer every dialog.** The tab is locked while one is open, so a check that leaves it open makes those after it fail.

| Checks | What to expect instead |
| --- | --- |
| `missing-settings` F3, F6, F7 | "1 setting: registerToLobby" and so on; F7: "1 setting: metaData" under removes and "1 setting: sessions" under resets |
| `missing-settings` F5, G4 | Save in the dialog first. **Not in the list of the UX document** |
| `track-car-lists` F3, F14, F18, H4, I5, and step W6 | The dialog, with the same names. F5, I6 and I7 follow from an unanswered dialog before them |
| `stale-save` F12 | Cancel: nothing sent. Save: this dialog once, then the one about newer settings |
| `stale-save` C24 to C27, C56, C61 | Save in the dialog first; C61 for each order of steps that ends in one. **Not in the list of the UX document** |
| `untrue-replies` A12 | Dialog once, not again for the same save, again after another deletion |
| `config-validation` step F12; steps F1 and F10 through `two_wrong_ports()` | The dialog. **F1 and F10 are not in the list of the UX document** |

These say "no question" by counting `confirm()`, still pass, and no longer prove it. They must look for the dialog:

- `missing-settings` A3, C3, E2, E3, F2, F3 "not asked again", F4
- `track-car-lists` F14 and F18, where they expect no question
- `untrue-replies` A2 to A5 and A11 also check that no dialog is open, so they still prove it. Only the count of `confirm()` in them is pointless

A test needs one `await settle()` after closing the dialog in `qa_page.js` before it opens the tab again: the lock ends a moment after the dialog.

**Older documents to correct:** the list in UX section 7 is right. The change of wording in `untrue-replies-design.md` is in its section 2 and behaviour B14; its code blocks are history.

### 6.7 What the tests cannot prove

Real phones, their back gesture and screen readers; browsers other than Chrome. The back gesture closes a dialog the way Escape does.

## 7. Existing issues nearby

Not part of this change.

- Removing all sessions with ✕, then editing the text and returning to the form, brings up the starting session, and saving writes it without a question. The specification lets ✕ go without one.
- The other known issues are in the "Out of scope" list of the specification.

## 8. Where each requirement is met

| # | Section | Proved by |
| --- | --- | --- |
| UX-1 | 3, 4.1, 4.3 | B1, B10, B11 |
| UX-2 | 4.2 | B2, B3, B6 to B8 |
| UX-3 | 4.1, 4.3 | B5, B6, B10 |
| UX-4 | 4.1 | B9, B10 |
| UX-5 | 4.3 | B1, B15 |
| UX-6 | 4.3 | B12, B13 |
| UX-7 | 4.2 | B13, B14 |
| UX-8 | 3, 4.3 | B17 |
| UX-9 | 3, 4.3 | B18, B19 |
| UX-10 | 4.1 | 6.2 |
| UX-11 | 4.1 | B9 |
| UX-12 | 6.4 | 6.4 to 6.6 |
| UX-13 | 4.4 | W-a to W-d |
| UX-14 | 4.4 | W-e |
| UX-15 | 3, 4.3 | B23 |
| UX-16 | 3, 4.4 | B20 to B22 |

## 9. Definition of done

- The behaviour of section 6 is in place, and the new plan and the older groups of 6.5 pass.
- The older checks and documents of 6.6 are corrected.
- No save uses `confirm()`. The two questions on the Presets tab still do ([#128](https://github.com/Crooked-One/matts-acc-manager/issues/128)).
- No change to the server, no new dependency, no change of the version. The README does not mention the pop-up, so it stays.
