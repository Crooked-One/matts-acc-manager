# Items removed in Advanced JSON: technical design

Status: approved by the user on 2026-12-28. Written against commit `6e79b28` on 2026-12-28. Covers [#22](https://github.com/Crooked-One/matts-acc-manager/issues/22).

Specification: [nested-removals-ux.md](nested-removals-ux.md), approved. UX and R numbers below are its numbers. Test plan: [nested-removals-test-plan.md](nested-removals-test-plan.md).

Reviewed: 2026-12-28, trimmed. Sections keep their numbers. "Today" means the app before this change. The code, the behaviours B1 to B23 (6.1) that the test plan names and the other sections are in git: `git show 883fbd9:docs/nested-removals-design.md`.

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

### 4.1 Counting

| File | Kind | Counted |
| --- | --- | --- |
| `event` | session | Length of `sessions` |
| `entrylist` | car entry, driver | Length of `entries`; the lengths of `drivers` in all of them together |
| `bop` | BoP entry | Length of `entries` |

Anything that is not a list counts as 0, and an entry that is not an object has no drivers. So damaged lists cannot throw (UX-10).

### 4.2 What the text removed

`itemsGone` has a number for each kind: how many items the text took away that it has not put back. It lives beside `deleted`, which does the same for settings, and is emptied with it after a save.

| At a switch from Advanced JSON to the form with a changed text | `itemsGone` |
| --- | --- |
| The list is the same as in the file | 0 |
| Otherwise | What it was, plus what the text has fewer now, but never below 0 |

A switch to Advanced JSON does not change it, and neither does a switch without an edit. The form's changes never count, because `text` already holds them when the text is edited.

The limit at 0 matters: two sessions added in the text and removed again with ✕ must not hide a session that the text deletes later. The first row lets ✕ stay without a question after everything was put back.

**The starting session.** `deleted` already treats a deleted `sessions` as reset. An emptied list now goes the same way, if the text removed a session. That is asked of `itemsGone` after its update, not of the text alone: with an emptied list the text can be edited again elsewhere, and the form then fills in the starting session a second time, although the text had none left to remove.

### 4.4 The dialog

`askFirst()` builds the dialog from the parts that the import dialog uses: the class `import-dialog`, a heading, `dialog-warning` and `dialog-actions`. Its name is the heading, its description everything between heading and buttons, lists included.

The button that goes on resolves the promise before the dialog closes. The `close` event then answers false, which counts only if no button did: Escape and the back gesture.

`ignoreDoubleClick(first)` listens on the window, before anything else sees an event. It stops a press and a click if the browser counts it as the second or later of a series, or if it comes within half a second and 20 pixels of the first. Any other press, click or key ends it. A click made with the keyboard has no such successor, so it does nothing then.

## 5. Traps

- `lock()` must end before Save in the tab gets the focus: an element in a locked tab cannot have it. `send()` then locks again.
- Update `itemsGone` before `inLine()`, which replaces the old text.
- The count is for the question only. Never use `itemsGone` as the number on screen: the number is always the file before and after (UX-3).
- Text that is valid JSON but no object, such as `null` or `[]`, asks nothing and is refused by the server, as today.
- `ask-about` is one element around all paragraphs and lists. With the description on the first paragraph alone, a screen reader would not say what goes.
- The limits of 500 ms and 20 px are only for browsers that report every tap as a first one. Where taps are counted, a slower double click is caught too.

## 6. What the tests must prove

### 6.7 What the tests cannot prove

Real phones, their back gesture and screen readers; browsers other than Chrome. The back gesture closes a dialog the way Escape does.

## 7. Existing issues nearby

Not part of this change.

- Removing all sessions with ✕, then editing the text and returning to the form, brings up the starting session, and saving writes it without a question. The specification lets ✕ go without one.
- The other known issues are in the "Out of scope" list of the specification.
