# Items removed in Advanced JSON: user experience

Status: proposal, 2026-12-28. Written against commit `6e79b28`. Covers [#22](https://github.com/Crooked-One/matts-acc-manager/issues/22).

**In short:** if you delete a session, a car entry, a driver or a BoP entry in Advanced JSON, Save asks first and says how many go: "Saving removes 1 session from this file. Save anyway?" It is the question that a deleted setting already gets. The form's own ✕ and Remove This Car still ask nothing when you save from the form.

**Sections 1 to 4 are for the decision.** The rest is reference for the design and the tests. Everything is written as if the recommended answers in section 4 were accepted.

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

| Situation | Today | In future |
| --- | --- | --- |
| Delete a session in the text, Save | Saved | "Saving removes 1 session from this file. Save anyway?" OK saves, Cancel changes nothing |
| Delete it in the text, go to Form, Save | Saved | The same question |
| Delete a setting and a session, Save | Only the setting is named | "Saving removes 1 setting from this file: rain. Saving also removes 1 session. Save anyway?" |
| Remove a session with ✕ in the form, Save | Saved | Unchanged, no question |
| Change, reorder or add items in the text, Save | Saved | Unchanged, no question |

```
+------------------------------------------------------+
| (address of the app) says                            |
|                                                      |
| Saving removes 2 car entries and 3 drivers from this |
| file. Save anyway?                                   |
|                                    [ Cancel ] [ OK ] |
+------------------------------------------------------+
```

This is the browser's own dialog, as today. The mock-up shows every state at desktop and phone width.

**What the app can and cannot tell.** It counts the items before and after. So:

- What it says is always true: the file has that many fewer.
- Editing, reordering, or moving a driver to another car is never reported as a removal.
- **One item deleted and another added in the same save is not noticed.** In the file this looks the same as one item edited.
- It does not say which item went, only how many.

## 3. Approaches

| Approach | What it costs the user | Verdict |
| --- | --- | --- |
| **A. Ask, with the number of items** | One more click for each save that removes items in the text, also when it was meant | **Recommended.** Same question, same place and same rule as for a deleted setting. Never wrong, and always short |
| B. Ask, and say which items | As A, with more to read. If other items were edited in the same save, the app would have to guess which one went, or fall back to the number | More helpful for a single deletion, but two kinds of text, and long lists need cutting |
| C. Do not ask. Say it after the save: "event saved, 1 session removed" | No extra click. But the item is already gone, the message disappears by itself, and the app has no undo | Least annoying, but it does not prevent the loss, and it treats a session as less important than `rain` |

The worry in the issue, a question every time, is smaller than it sounds. It comes only for deletions in the text and once per save, not once per item, and Enter answers it in most browsers.

## 4. Questions

**Q1. Ask before the save, or only tell afterwards?**

- **a) Ask (recommended).** Approach A or B. One click more, nothing lost by accident.
- b) Tell afterwards. Approach C.
- c) Ask only when a list becomes empty. Fewer questions, but the case in the issue, one deleted session, stays silent.

**Q2. If it asks: how many, or also which?**

- **a) How many (recommended).** "1 session". Always true and short.
- b) Also which, where that is certain: "1 session from this file: Session 2 (Race, Sunday, 60 min)". Otherwise only the number.

**Q3. A single setting deleted inside an item that stays, such as `timeMultiplier` of a session or `ballastKg` of a car?**

- **a) No question, as today (recommended).** Deleting such a line is the normal way to unset it in the text, and emptying some of these fields in the form asks nothing either. The cost: a deletion by accident is not noticed, although the same slip outside a list is.
- b) Count these too: "Saving also removes 1 setting inside a session". It covers everything, but asks more often, and when items were also deleted or moved the app cannot say reliably where the setting was.

---

*Reference from here on.*

## 5. The question in detail

### 5.1 Words

| Tab | One | Several |
| --- | --- | --- |
| Race Weekend | 1 session | 2 sessions |
| Entry List | 1 car entry | 2 car entries |
| Entry List, drivers in any car | 1 driver | 2 drivers |
| Balance of Performance | 1 BoP entry | 2 BoP entries |

The names are those of the form's buttons: + Add Session, + Add Car Entry, + Add Driver, + Add BoP Entry.

The sentences, in this order. Only those that apply are shown, and "Save anyway?" always ends the question:

1. "Saving removes *N* settings from this file: *names*." As today.
2. "Saving resets *N* settings that you deleted in Advanced JSON: *names*." As today, and now also for sessions (5.3).
3. "Saving removes *items* from this file." If sentence 1 or 2 comes before it: "Saving also removes *items*."

*Items* is one count, or "*N* car entries and *N* drivers".

### 5.2 Counting

- **Before** is what the tab loaded or last saved, as for settings today. **After** is what this save writes.
- Drivers are counted over all cars. Deleting a car with two drivers says "1 car entry and 2 drivers". Moving a driver to another car says nothing.
- Each kind is counted by itself. If there are fewer cars but not fewer drivers, only the cars are named.
- A list that sentence 1 or 2 already names is not counted again, and neither are the drivers in it.

### 5.3 Saving from the form

- The question comes only if the text removed items and did not put as many back, and the save still leaves fewer than before. It then names everything that is missing, including items removed with a button in the same edit, so that the number is true for the file.
- **All sessions deleted.** The form shows its starting session. If the user leaves it as it is, the question is "Saving resets 1 setting that you deleted in Advanced JSON: sessions. Save anyway?" This is today's question for a deleted `sessions`; an emptied list now gets it too. It also comes if the file had only one session, where the number does not change. Once the user changes the starting session or adds others, sessions are counted like all items.

### 5.4 Focus, keyboard, screen reader and phone

The browser provides all of this, as for today's question: it sets the focus, Escape is Cancel, a screen reader reads the text, and the buttons fit a phone. After Cancel the text, the view and the edits are as they were, and nothing new appears beside Save. The text has no line breaks or symbols of its own. At 375 px the longest text in the mock-up takes two lines.

## 6. Every place where it can come up

Three of the seven config files have lists of items: Race Weekend (sessions), Entry List (cars, and drivers in them) and Balance of Performance (entries). Server, Network, Race Rules and Assists have none, so nothing changes there.

| Place | Behaviour |
| --- | --- |
| One item, or several of different kinds | One question with one count for each kind (5.1) |
| A setting removed inside an item that stays | No question (Q3) |
| An item replaced, edited or reordered | No question. A replacement cannot be told from an edit |
| A list emptied | Counted: "24 car entries and 30 drivers". For sessions, OK is followed by "Not saved: needs at least one session" from Advanced JSON, as after deleting `sessions` today. From the form, see 5.3 |
| A whole list deleted, for example `entries` | Left as it is: "Saving removes 1 setting from this file: entries. Save anyway?" |
| A list set to `null` | From Advanced JSON the server refuses it, as today. From the form the list goes, so its items are counted like those of an emptied list. The rest of #80 stays open |
| Drivers of a car deleted, as an emptied or a missing list | Counted as drivers |
| Settings and items in one save | One question (5.1) |
| Deleted in the text, saved from the form | Asks (5.3) |
| Removed with ✕ or Remove This Car, saved from the form | No question |
| Removed with ✕, then switched to Advanced JSON and saved there | Asks. A save from Advanced JSON names all that goes, as it does today for a field that was emptied in the form |
| Deleted and put back before saving | No question |
| Long lists | Only numbers, so the question never grows |
| Repair mode | No question, as today. There is nothing readable to compare with |
| File does not exist yet | Compared with the starting values that the tab shows, as today for settings |
| Save again after a save that was not confirmed | Not asked again for the same save. If anything was changed in between, it is a new save and asks |
| Cancel, or a save that was refused or failed, then Save | Asks again, as today |
| The dialog about newer settings | First this question, then the dialog, as for settings today. No answer in the dialog brings this question back. Cancel there and a new Save asks both again. The number compares with what the tab loaded; the dialog shows what others changed since |
| A save after a successful one | Compared with what was just saved, so nothing is asked twice |
| Lists or groups that the app does not know, added by hand | Left alone. There is no name for what is in them. Deleting the whole setting is asked about, as today |
| Presets: apply, save, import | Left alone. Preview shows the rows that go |

## 7. What must not change

| # | Behaviour | Source |
| --- | --- | --- |
| R1 | The question about deleted settings has the same words, at most 10 names and then "and N more" | Save in `renderEditor()`, `app.js`; `config-validation-design.md` 5.2 |
| R2 | Deleted `sessions`, saved from the form with the starting session, "resets". Together with a deleted setting, both sentences come in one question | `missing-settings-test-plan.md` F7 |
| R3 | Settings emptied in the form, and items removed with its buttons, are saved from the form without a question | `missing-settings-ux.md` 8; `renderEditor()` |
| R4 | A setting deleted in the text and set again in the form is saved without a question | `missing-settings-test-plan.md` F4 |
| R5 | Cancel sends nothing and leaves both views as they are | `missing-settings-test-plan.md` F3 |
| R6 | The question comes before the request, so before the dialog about newer settings and the "Not saved" list, and is not repeated by them | `stale-save-design.md`, order of questions; `stale-save-test-plan.md` F12 |
| R7 | The same save after "Save not confirmed" is not asked about twice | `renderEditor()`; #41 |
| R8 | Repair mode asks nothing about removals | `config-validation-design.md` 5.2 |
| R9 | A save without removals asks nothing | `stale-save-ux.md` R1 |
| R10 | Switching views carries changes over, asks nothing and is not a save | `stale-save-ux.md` R4 |
| R11 | Blank driver rows added in the form are left out, and a car without drivers keeps them as they were | `collectForm()`, `app.js` |

## 8. Decisions

| Topic | Decision | Decided by |
| --- | --- | --- |
| Q1 to Q3 | Open, see section 4 | User |
| The browser's dialog, not one of the app's own | It is the same question as for settings. Two looks for one question would be odd, and a new dialog for both is a change of its own | UX |
| "Car entry" and "BoP entry" | The words of the form's buttons. "Entry" alone could be either | UX |
| Drivers of a deleted car are counted too | They do go. Leaving them out would need the app to know which car went | UX |
| Items removed with a button are asked about when saving from Advanced JSON | Same rule as for settings emptied in the form | UX |
| Emptied sessions count as reset in the form | Otherwise a file with one session would lose it silently | UX |
| A deleted list is not counted as well | The question already stops the user and names it | UX |

## 9. Requirements for the technical design

| # | Requirement |
| --- | --- |
| UX-1 | A save from Advanced JSON that leaves fewer sessions, car entries, drivers or BoP entries than the tab loaded or last saved asks first, and writes nothing before OK |
| UX-2 | The same holds for a save from the form if the text removed items that were not put back. The app must be able to tell items removed in the text from items removed with a button, also after several switches between the views |
| UX-3 | The numbers are exactly how many fewer of each kind the saved file has. No question about items comes when no kind has fewer |
| UX-4 | Editing, reordering or replacing items, and moving a driver to another car, asks nothing |
| UX-5 | Words, order and singular or plural are as in 5.1. All removals of a save are in one question |
| UX-6 | A list that is already named as removed or reset is not counted again |
| UX-7 | Sessions emptied or deleted in the text, and replaced by the form's untouched starting session, are named as reset, also if the file had only one |
| UX-8 | Cancel leaves the file, both views and the unsaved edits as they were |
| UX-9 | The question comes at most once for each press of Save, and not again for the same save after "Save not confirmed" |
| UX-10 | Damaged lists, such as a list that is text or holds `null`, never stop Save from working. The server's check names them, as today |
| UX-11 | A setting deleted inside an item that stays asks nothing (Q3) |
| UX-12 | Everything in section 7 still holds |

**Out of scope:** #80 (settings set to `null`, other than the items above), #79 (a removed list is named "entries"), #106, #78, #60, #52, #36, #54; form labels instead of file names in the question; restoring a backup in the app; a question for the form's own buttons.
