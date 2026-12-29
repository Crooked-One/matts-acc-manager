# Items removed in Advanced JSON: user experience

Status: approved by the user on 2026-12-28 (second version, with a dialog in the app's own style). Written against commit `6e79b28`. Covers [#22](https://github.com/Crooked-One/matts-acc-manager/issues/22).

**In short:** if you delete a session, a car entry, a driver or a BoP entry in Advanced JSON, Save asks first and says how many go. The question is a dialog of the app, like those of the preset import. Deleted settings, which the browser's own pop-up asks about today, move into the same dialog. The form's own ✕ and Remove This Car still ask nothing when you save from the form.

Reviewed: 2026-12-28, trimmed. Sections keep their numbers. "Today" means the app before this change. The table and the mock-up of section 2, the list of older documents in section 7 and the requirements UX-1 to UX-16 (section 9) that the test plan names are in git: `git show 883fbd9:docs/nested-removals-ux.md`.

## 1. The problem

Advanced JSON asks before a save removes a setting such as `rain`. It does not ask when the save removes an item from a list. Tried on the test copy:

| Deleted in the text | What Save does today |
| --- | --- |
| One of two sessions | Saves without a question |
| All cars of the entry list, with the list left empty | Saves without a question |
| `rain` and one session | Asks "Saving removes 1 setting from this file: rain. Save anyway?" **It does not mention the session**, so the question reads as complete and is not |
| All sessions, then Form, then Save | Saves without a question. The form has put in its starting session, a 30-minute practice, in place of yours |

**When it happens.** Only to people who edit the text, and mostly on purpose. By accident it takes a selection that was one block too long, or a list cut out to be pasted back later. The text must still be valid JSON, which stops many slips but not these.

**What it costs.** The old file is in `cfg-backups`, but the app cannot restore it. Without access to the server's files, a lost entry list has to be typed again.

**The promise:** a save never makes a list shorter because of a deletion in Advanced JSON without saying so first.

## 2. Today and in future

It has the look of the import dialog: dark panel, grey heading, yellow warning, red main button, and on a phone full-width buttons below each other.

**One thing works differently from the pop-up:** Cancel has the focus, as in the app's other questions. So Enter now cancels, where in the pop-up it usually saved.

**What the app can and cannot tell.** It counts the items before and after. So:

- What it says is always true: the file has that many fewer.
- Editing, reordering, or moving a driver to another car is never reported as a removal.
- **One item deleted and another added in the same save is not noticed.** In the file this looks the same as one item edited.
- It does not say which item went, only how many.

## 3. Approaches

| Approach | What it costs the user | Verdict |
| --- | --- | --- |
| **A. Ask, with the number of items** | One more click for each save that removes items in the text, also when it was meant | **Chosen.** Same question and same rule as for a deleted setting. Never wrong, and always short |
| B. Ask, and say which items | More to read. If other items were edited in the same save, the app would have to guess which one went, or fall back to the number | Rejected |
| C. Do not ask. Say it after the save | No extra click, but the item is already gone, and the app has no undo | Rejected |

## 4. Questions

All answered with a) by the user on 2026-12-28. No new ones.

- **Q1. Ask before the save, or only tell afterwards?** a) Ask. Rejected: b) tell afterwards; c) ask only when a list becomes empty.
- **Q2. How many, or also which?** a) How many. Rejected: b) also which, where that is certain.
- **Q3. A single setting deleted inside an item that stays,** such as `timeMultiplier` of a session? a) No question, as today. The cost: a deletion by accident is not noticed. Rejected: b) count these too.

## 5. The dialog in detail

### 5.1 Words

- **Heading:** "Save *tab*?", for example "Save Race Weekend?", with the name of the tab as in the menu. (Headings are shown in capitals, as in all dialogs.)
- **Removed:** "⚠ Saving removes from this file:" and a list with a line for each kind, in the order of the table.
- **Reset:** "⚠ Saving resets what you deleted in Advanced JSON:" and one line with the settings. It means that the form has filled them in again with its own values.
- **Buttons:** "Save" (red, main) and "Cancel".

A group with nothing in it is left out. If both are there, Removed comes first.

| Line | One | Several |
| --- | --- | --- |
| Settings, removed or reset | 1 setting: rain | 2 settings: metaData, rain |
| Race Weekend | 1 session | 2 sessions |
| Entry List | 1 car entry | 2 car entries |
| Entry List, drivers in any car | 1 driver | 2 drivers |
| Balance of Performance | 1 BoP entry | 2 BoP entries |

Settings have their names from the file, at most 10, then "and 4 more", as today. Items have the names of the form's buttons: + Add Session, + Add Car Entry, + Add Driver, + Add BoP Entry.

**Why "Save" and not "Save Anyway":** the dialog about newer settings has a Save Anyway, which undoes the changes of others. It can come right after this one, and the same words must not mean two things.

### 5.2 Counting

- **Before** is what the tab loaded or last saved, as for settings today. **After** is what this save writes.
- Drivers are counted over all cars. Deleting a car with two drivers says "1 car entry" and "2 drivers". Moving a driver to another car says nothing.
- Each kind is counted by itself. If there are fewer cars but not fewer drivers, only the cars are named.
- A list that is already named as a removed or reset setting is not counted again, and neither are the drivers in it.

### 5.3 Saving from the form

- The question comes only if the text removed items and did not put as many back, and the save still leaves fewer than before. It then names everything that is missing, including items removed with a button in the same edit, so that the number is true for the file.
- **All sessions deleted.** The form shows its starting session. If the user leaves it as it is, `sessions` is listed as reset. A deleted `sessions` is asked about this way today; an emptied list now is too. It also comes if the file had only one session, where the number does not change. Once the user changes the starting session or adds others, sessions are counted like all items.

### 5.4 Behaviour

| Topic | Behaviour | Follows |
| --- | --- | --- |
| Look | Panel, heading, warning colour, spacing and width of the import dialog. The lists look like the problem list in "Not saved" | Import, "Not saved" |
| Order of the buttons | The main button, then Cancel, on screen and with Tab | The question that Import asks after its form, Apply, newer settings. (The import form itself has Cancel first) |
| Focus on opening | Cancel, with the dialog at its top | Apply, newer settings |
| Enter, Space | Press the button that has the focus, so at first Cancel | Apply |
| Escape, and the back gesture of a phone | The same as Cancel | All |
| Click outside | Nothing. There is no ✕ either | All |
| Save | The dialog closes at once. Then all is as after any Save: "Saving…" beside Save, the tab locked, then "Saved ✓" or a message | The pop-up today |
| Cancel | Nothing is sent. The text, the view, the edits and the text beside Save stay as they were | The pop-up today |
| Focus afterwards | On Save in the tab, after Cancel and after a save | Newer settings |
| Double click on Save in the tab | Opens the dialog. The second click presses nothing in it | Apply, newer settings |
| Double click on Save or Cancel in the dialog | Counts as one. Exactly one save, or none. The second click must not reach the page behind either, where a ✕ could be | Stricter than the others, where it does reach the page |
| The page behind | Dark, and cannot be used or edited. What is saved is exactly what the question was about | All |
| Screen reader | A dialog with the heading as its name. Its description is the warning with its list, or both, so what goes is read out on opening, before "Cancel" | Newer settings, but there only the first text is the description |
| 760 px and below | The buttons are stacked, full width and at least 44 px high, Save first. Nothing scrolls sideways at 320 px | All |
| Long lists | Items are only numbers. Setting names wrap, also in the middle of a very long name. If the window is too low, the dialog scrolls | "Not saved" |

Names from the file are shown as text, never as HTML.

### 5.5 When several dialogs follow each other

The order of a save stays as it is. Only one dialog is open at a time; each opens after the one before it has closed.

1. The checks of the number fields and of the text. If one fails, this question does not come.
2. **This question.** Cancel ends the save.
3. The save. If it did not simply work, one of these comes: the dialog about newer settings, "Not saved" with the problem list, "Save not confirmed", or "Not saved" because of the disk.

- **Newer settings:** no answer there brings this question back. "Your Changes" lists the removal again, because there it is compared with the changes of others. After Cancel there, a new Save starts at 1 and asks again.
- **"Not saved":** the next Save asks again if it still removes something.
- **"Save not confirmed":** the same Save again does not ask. If anything was changed in between, it is a new save and asks.

## 6. Every place where it can come up

Three of the seven config files have lists of items: Race Weekend (sessions), Entry List (cars, and drivers in them) and Balance of Performance (entries). Server, Network, Race Rules and Assists have none. There the dialog names only settings.

| Place | Behaviour |
| --- | --- |
| One item, or several of different kinds | One dialog with one line for each kind (5.1) |
| A setting removed inside an item that stays | No question (Q3) |
| An item replaced, edited or reordered | No question. A replacement cannot be told from an edit |
| A list emptied | Counted: "24 car entries", "30 drivers". For sessions, Save is followed by "Not saved: needs at least one session" from Advanced JSON, as after deleting `sessions` today. From the form, see 5.3 |
| A whole list deleted, for example `entries` | Named as a setting, as today: "1 setting: entries". Its items are not counted |
| A list set to `null` | From Advanced JSON the server refuses it, as today. From the form the list goes, so its items are counted like those of an emptied list. The rest of #80 stays open |
| Drivers of a car deleted, as an emptied or a missing list | Counted as drivers |
| Settings and items in one save | One dialog (5.1) |
| Only settings, in any of the seven tabs | The same dialog instead of the browser's pop-up |
| Deleted in the text, saved from the form | Asks (5.3) |
| Removed with ✕ or Remove This Car, saved from the form | No question |
| Removed with ✕, then switched to Advanced JSON and saved there | Asks. A save from Advanced JSON names all that goes, as it does today for a field that was emptied in the form |
| Deleted and put back before saving | No question |
| Long lists | Section 5.4 |
| Repair mode | No question, as today. There is nothing readable to compare with |
| File does not exist yet | Compared with the starting values that the tab shows, as today for settings |
| Save again after a save that was not confirmed | Not asked again for the same save (5.5) |
| Cancel, or a save that was refused or failed, then Save | Asks again, as today |
| The dialog about newer settings | Comes after this one (5.5). The number compares with what the tab loaded; the dialog shows what others changed since |
| A save after a successful one | Compared with what was just saved, so nothing is asked twice |
| Lists or groups that the app does not know, added by hand | Left alone. There is no name for what is in them. Deleting the whole setting is asked about, as today |
| Presets: apply, save, import | Left alone. Preview shows the rows that go |

## 7. What must not change

| # | Behaviour | Source |
| --- | --- | --- |
| R1 | A deleted setting is asked about in the same situations as today, by its name in the file, at most 10 names and then "and N more" | Save in `renderEditor()`, `app.js`; `config-validation-design.md` 5.2 |
| R2 | Deleted `sessions`, saved from the form with the starting session, counts as reset. Together with a deleted setting, both come in one question | `missing-settings-test-plan.md` F7 |
| R3 | Settings emptied in the form, and items removed with its buttons, are saved from the form without a question | `missing-settings-ux.md` 8; `renderEditor()` |
| R4 | A setting deleted in the text and set again in the form is saved without a question | `missing-settings-test-plan.md` F4 |
| R5 | Cancel sends nothing and leaves both views as they are | `missing-settings-test-plan.md` F3 |
| R6 | The question comes before the request, so before the dialog about newer settings and the "Not saved" list, and is not repeated by them | `stale-save-design.md`, order of questions; `stale-save-test-plan.md` F12 |
| R7 | The same save after "Save not confirmed" is not asked about twice | `renderEditor()`; #41 |
| R8 | Repair mode asks nothing about removals | `config-validation-design.md` 5.2 |
| R9 | A save without removals asks nothing | `stale-save-ux.md` R1 |
| R10 | Switching views carries changes over, asks nothing and is not a save | `stale-save-ux.md` R4 |
| R11 | The other dialogs look and work as before | `apply-dialog-design.md`, `stale-save-ux.md` 3 |
| R12 | Blank driver rows added in the form are left out, and a car without drivers keeps them as they were | `collectForm()`, `app.js` |

**Changed on purpose:** the browser's pop-up is gone from saves, and with it the sentences "Saving removes 1 setting from this file: …" and "Saving resets 1 setting that you deleted in Advanced JSON: …", the ending "Save anyway?", the button OK, and Enter as a yes.

## 8. Decisions

| Topic | Decision | Decided by |
| --- | --- | --- |
| Q1 to Q3 | a) each time, see section 4 | User, 2026-12-28 |
| The question is a dialog of the app, with the preset import as the style guide | Yes, approved as in sections 2 and 5. The first version kept the browser's pop-up; the user did not want that change of style | User, 2026-12-28 |
| One dialog for settings and items | Yes. Two kinds of question for one save would be confusing | Lead |
| Lists instead of sentences, and the heading "Save Race Weekend?" | Quicker to read, and the heading is built like "Apply “…”?" | UX |
| "Save" instead of "Save Anyway" | Section 5.1 | UX |
| Cancel has the focus, and comes last | As in the other questions. It costs a click or a Tab where Enter used to be enough | UX |
| The dialog closes before the save runs | Later messages then never lie on top of it, and the tab shows "Saving…" as always | UX |
| "Car entry" and "BoP entry" | The words of the form's buttons. "Entry" alone could be either | UX |
| Drivers of a deleted car are counted too | They do go. Leaving them out would need the app to know which car went | UX |
| Items removed with a button are asked about when saving from Advanced JSON | Same rule as for settings emptied in the form | UX |
| Emptied sessions count as reset in the form | Otherwise a file with one session would lose it silently | UX |
| A deleted list is not counted as well | The question already stops the user and names it | UX |

## 9. Requirements for the technical design

**Out of scope:** the two other questions in the browser's pop-up, both on the Presets tab: replacing a preset with Save Current Race Settings as Preset, and Delete (`presets.js`, [#128](https://github.com/Crooked-One/matts-acc-manager/issues/128)); #80 (settings set to `null`, other than the items above), #79 (a removed list is named "entries"), #106, #78, #60, #52, #36, #54; form labels instead of file names in the question; restoring a backup in the app; a question for the form's own buttons.
