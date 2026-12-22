# Saving over newer settings: user experience

Status: proposal, not approved. Written against commit `f6f814a` on 2026-12-22. Covers [#49](https://github.com/Crooked-One/matts-acc-manager/issues/49).

**In short:** if a save would undo a newer change, nothing is saved. A dialog shows what changed elsewhere and what you changed. You load the newer settings, save anyway, or cancel. All other saves work as today.

**To decide, read sections 1, 2, 3.1, 3.2 and 8** (about seven minutes). The rest is reference for the technical design and the test plan. This document does not choose how it is built. Places marked **(Q1)** to **(Q4)** depend on an open question in section 8 and are written as if the recommendation were accepted.

## 1. The problem

A config tab shows the settings as they were when it was loaded. Save writes the whole file, not only what the user changed. If the file changed in between, Save puts all the old values back. It says "saved ✓", and nobody is told.

**Example, seen in two browser windows on the test copy.** Both show Race Weekend with Monza and 24 °C. Window A saves Spa. Window B changes only the temperature to 30 and saves. The server now has Monza and 30 °C. The race runs on the wrong track.

When it happens, most important first:

1. **A tab left open.** A phone or a second computer still shows yesterday's settings. This is the most likely case, and one person is enough.
2. **A preset applied elsewhere.** It changes several files at once, so every old tab is a risk. This is the case in the issue.
3. **Two admins at the same time**, for example on race night.
4. **A file edited outside the app.** Rare, but the person has no reason to expect a loss.

**The promise:** Save never undoes a newer change unless the user has seen that change and chosen to undo it. The user's own edits are not lost without a word either.

## 2. Today and in future

| Situation | Today | In future |
| --- | --- | --- |
| Someone changed the track. You change the temperature and save | The track goes back. "saved ✓" | Nothing is saved. A dialog shows the new track and your temperature, and you choose |
| A preset was applied elsewhere. You select Save without having changed anything | The preset's values are undone | The same dialog. It says that you have no unsaved changes |
| Someone made exactly the change you are saving | Saved | Saved, no question. Nothing is undone |
| Nobody else changed anything | Saved | Saved, no question. Nothing looks different |

The best way out of the example, step by step:

1. You select Save. The dialog opens. The server still has Spa and 24.
2. You select **Load Newer Settings**. The tab now shows Spa and 24. A box above it lists your change: `ambientTemp 24 → 30`.
3. You enter 30 and select Save. The server has Spa and 30.

## 3. What changes on screen

A new dialog, and a new box above the settings. There is no new page and no new button outside them.

### 3.1 The dialog

It opens after Save, instead of saving. It uses the look of the Apply dialog.

```
+--------------------------------------------------------------+
| NOT SAVED: RACE WEEKEND HAS CHANGED                          |
|                                                              |
| These settings were changed somewhere else after this tab    |
| loaded them. Nothing was saved, and your changes are still   |
| in the tab.                                                  |
|                                                              |
| +----------------------------------------------------------+ |
| | CHANGED ELSEWHERE                                        | |
| | track                  Monza → Spa                       | |
| | YOUR CHANGES                                             | |
| | ambientTemp            24 → 30                           | |
| +----------------------------------------------------------+ |
|                                                              |
| Selecting Load Newer Settings will show the newer settings   |
| in this tab. Your changes will be listed above them, so that |
| you can enter them again.                                    |
|                                                              |
| ⚠ Selecting Save Anyway will save this tab as it is. The     |
| settings under Changed Elsewhere will go back to what this   |
| tab shows. A copy of the replaced file is kept in            |
| cfg-backups.                                                 |
|                                                              |
|       [Load Newer Settings]  [Save Anyway]  [Cancel]         |
+--------------------------------------------------------------+
```

| Button | The file | Your edits | Afterwards |
| --- | --- | --- | --- |
| **Load Newer Settings** (red, main) | Not changed | Taken out of the tab and listed in the box (3.2) **(Q1)** | The tab shows the newest settings |
| **Save Anyway** **(Q4)** | Replaced with what the tab shows | Saved | "saved ✓" as after any save |
| **Cancel** (has the focus) | Not changed | Stay in the tab | "⚠ not saved" next to Save. The next Save asks again |

Cancel is the safe one: it changes nothing at all. Escape does the same. Load Newer Settings is safe for the server and is what most users want.

**The comparison (Q2).** Names and values look as they do in a preset's Preview: `track`, `Session 2 › sessionDurationMinutes`, old → new.

- "Changed Elsewhere" lists only what Save Anyway would undo. The old value is the one this tab loaded.
- "Your Changes" lists only what the user changed, never values that the form fills in by itself. If there are none, it says "You have no unsaved changes."
- A setting in both groups has the tag "you changed this too" under Changed Elsewhere.
- A setting that was added shows its value with the tag "new", as in Preview. One that was taken out shows `24 → —` and the tag "removed".
- Each group shows at most 50 rows, then "…and 12 more".
- A long comparison scrolls in its own frame, so that the texts and buttons stay close.

**Other texts in the same dialog:**

| Case | Text |
| --- | --- |
| No unsaved changes | First text: "These settings were changed somewhere else after this tab loaded them. Nothing was saved." Load: "Selecting Load Newer Settings will show the newer settings in this tab." |
| The settings changed again while the dialog was open | An extra line at the top: "⚠ The settings changed again while this question was open. Nothing was saved." The comparison is new |
| The file was deleted | Title "Not saved: Race Weekend was deleted". "event.json was deleted after this tab loaded it. Nothing was saved, and your changes are still in the tab." Load: "Selecting Load Newer Settings will show the default settings in this tab. Your changes will be listed above them, so that you can enter them again." Save Anyway: "⚠ Selecting Save Anyway will create the file again from what this tab shows." Only Your Changes is listed |
| The file is no longer valid JSON | "event.json was changed somewhere else and can no longer be read, so the changes cannot be shown. Nothing was saved, and your changes are still in the tab." Load: "Selecting Load Newer Settings will open the file's text for repair. Your changes will be listed above it, so that you can enter them again." Save Anyway: "⚠ Selecting Save Anyway will replace the whole file with what this tab shows. A copy of the replaced file is kept in cfg-backups." Only Your Changes is listed |
| The tab is in repair mode | "event.json was changed somewhere else after this tab opened it for repair. Nothing was saved, and your text is still in the editor." No comparison. Load: "⚠ Selecting Load Newer Settings will discard your text. To keep it, select Cancel and copy it first." Save Anyway as in the row above |
| Loading the newer settings fails | The dialog stays open: "Could not load the newer settings: *reason*. Your changes are still in the tab." |

### 3.2 The box after Load Newer Settings (Q1)

It sits at the top of the tab, in the same yellow frame as the app's other warnings. It appears only if there were unsaved changes.

```
Race Weekend
+--------------------------------------------------------------+
| Newer settings loaded. Your changes were not saved. Enter    |
| them again if you still need them:                           |
|   ambientTemp            24 → 30                             |
| [Dismiss]                                                    |
+--------------------------------------------------------------+
[Form] [Advanced JSON]
Track [Spa]     Ambient Temperature (°C) [24]
```

- It stays while the user types and saves. It goes when the user selects Dismiss, or when the tab is loaded again.
- With rows of a list it adds: "Row numbers are those of your list before the newer settings were loaded." Someone may have added or removed a row.
- Without unsaved changes there is no box, and a toast says "Newer settings loaded".
- The user stays in the view they were in, Form or Advanced JSON.

### 3.3 Focus, keyboard, screen reader and phone

- The dialog opens at its top with the focus on Cancel, so an accidental Enter changes nothing. The second click of a double click on Save presses nothing in it.
- Tab goes through the comparison (so that it can be scrolled with the arrow keys), Load Newer Settings, Save Anyway, Cancel. That is also the order on screen.
- A screen reader hears the title and the first text when the dialog opens. Tags are text, not only colour. The arrow and the crossed-out old value also need words, such as "from Monza to Spa".
- While an answer is being carried out, the buttons are disabled, the dialog says "Saving…" or "Loading…", and Escape does nothing.
- After Cancel and Save Anyway the focus is on Save. After Load Newer Settings it is on the box, or on the selected view button if there is no box.
- At 760px and below the buttons are stacked, full width and at least 44px high, in the same order. Names stand above their values, as in Preview. Nothing scrolls sideways at 320px.

### 3.4 What stays the same

Save itself, its place, "saving…", "saved ✓", the toasts, the "Not saved" problem list, the "Save anyway?" question about removed settings, repair mode, the Apply and Import dialogs, and the Presets tab.

## 4. Every place where it can come up

| Place | Behaviour |
| --- | --- |
| Form and Advanced JSON | The same dialog and choices. What counts is the settings, not spaces or the order of names in the text |
| All seven config tabs | The same. Entry List, Balance of Performance and sessions are lists, see the next row |
| Lists | A list counts as one setting when deciding whether to ask: if it changed elsewhere and yours is different, the app asks. The comparison goes row by row, by position, as in Preview. A row added at the top therefore shows as many changes |
| Repair mode | The dialog without a comparison (3.1) |
| File did not exist when loaded | The tab shows defaults, as today. If the file exists by now with other values, the app asks. The old values are those defaults |
| File deleted since | The app asks. Deleting an entry list is a change too |
| Tab without unsaved edits | Opening it or coming back to it shows what it showed before **(Q3)**. Save asks if it would undo something |
| A second change while the user decides | Save Anyway undoes only what the dialog has shown. If more has changed, nothing is saved and the dialog comes back up to date. Load Newer Settings always loads the newest |
| A save that changes nothing, or that already contains every newer change | Saved without a question. So a user can also select Cancel, enter the newer values and save |
| File rewritten with the same settings | No question, also if only the layout or the date changed |
| Saving again after your own save | No question. Also when the first save arrived but its answer was lost |
| Invalid values in the tab | The browser's own checks come first, as today. Then this dialog. After Save Anyway, the server may still show the "Not saved" problem list |
| Applying a preset in the same page | No change. The open tabs reload, so they are up to date |
| Applying a preset over newer settings | No new question. The user has just chosen to put these values in place, and settings the preset does not hold are kept as they are on the server |
| Applying a preset that was replaced elsewhere | Left alone. The server applies its newest version, though Preview may show an older one. No live setting is undone by an old page |
| Save Current Race Settings as Preset | Left alone. It takes the settings from the server, not from the open tabs |
| Saving or importing over an existing preset | Left alone. The app already asks before it replaces one, and that means the whole preset, whatever it holds by then |
| Deleting a preset changed elsewhere | Left alone. The app already asks |

## 5. What must not change

| # | Behaviour | Source |
| --- | --- | --- |
| R1 | A normal save asks nothing new and shows "saving…", "saved ✓" and the toast | `saveBtn.onclick` in `renderEditor()`, `app.js` |
| R2 | Several saves in a row from one tab work, in both views, also with new rows | `entry-list-settings-design.md`, "Second save" |
| R3 | After a save in one view, the other view shows the same settings | `track-car-lists-design.md` 5.3 |
| R4 | Switching views carries edits over and is not a save | `jsonBtn` and `formBtn` in `renderEditor()` (#43) |
| R5 | The tab is locked while a save runs. Afterwards the focus is back on Save | `track-car-lists-design.md` 5.3 |
| R6 | Refused values: nothing is written, and the edits stay. "Not saved" lists every problem | `config-validation-design.md` 5.2 |
| R7 | "Save anyway?" still comes before settings are removed or reset. Agreeing once is enough | `config-validation-design.md` 5.2, and #43 |
| R8 | Settings the form does not know are kept. An untouched row is written back as it was | `entry-list-settings-design.md` 3.3 |
| R9 | Repair mode shows the text and the bad line. A good save there opens the normal form | `config-validation-design.md` 5.3 |
| R10 | A tab that could not be loaded has Try Again and no Save | `loadConfig()`, `failed-load-test-plan.md` |
| R11 | A backup is made before every write, and none when nothing is written | `ConfigStore.write()`, `config-validation-design.md` 3 |
| R12 | After an apply that may have written something, open tabs reload. After a refused one they keep their edits | `apply-dialog-design.md` 5.5 |
| R13 | The apply question names the tabs with unsaved edits: also after Cancel here, and not after Load Newer Settings | `apply-dialog-design.md` 5.1 |
| R14 | An apply checks everything before its first write, and keeps settings the preset does not hold | `presets_apply()` in `main.py` |
| R15 | In dialogs, Cancel is last and has the focus, and a double click presses nothing | `apply-dialog-design.md` 2 and 5.6 |
| R16 | An expired login goes to the login page | `api()` in `app.js` |
| R17 | Files stay UTF-16LE with a BOM. Files in UTF-8 are still read | `ConfigStore` |
| R18 | The activity log gets one "saved config" line for each real save, and none for a refused one | `put_config()` in `main.py` |

## 6. Passwords

The Server tab holds the join, admin and spectator passwords. Neither the dialog nor the box shows an old or new password, its length, or whether it is empty. The row says `adminPassword  changed (not shown)`. The rule covers every setting with "password" in its name, at any depth and in any case.

The cost: after Load Newer Settings the user must remember the password they had typed. Error messages and the log must not contain these values either. Steam IDs and driver names are shown, as Preview does today.

## 7. Options considered

| Option | What it is like | What it costs the user |
| --- | --- | --- |
| **A. Refuse, show both sides, let the user choose (recommended)** | One dialog, only when something would be lost | Entering their own change again after loading the newer settings |
| B. Merge changes that do not overlap | The example ends with Spa and 30 and no question | Combinations that nobody chose, such as a new track with session times meant for the old one. Lists have no reliable row identity, so an edit can land on the wrong car. Overlaps still need the dialog |
| C. Warn before saving | A banner in the tab: "Changed elsewhere" | Easy to miss, and it can come too late, so Save still needs a stop. More messages for people who only look |

A wins because it is the only one that keeps the promise by itself, and it asks only when there is a reason. B can be added later on top of the same dialog. C is a useful extra, not a replacement (Q3).

## 8. Open questions

**Q1. What happens to your unsaved edits when you load the newer settings?**
- **Listed above the tab, and you enter them again (recommended).** Nothing is forgotten, and you decide on each value. More work with many edits.
- Put back into the tab for you, not yet saved. Fastest. An edit in a list can land on the wrong row, and it is much more work to build and test.
- Gone. Simplest. A long edit of the entry list would be lost.

**Q2. How much of the difference is shown?**
- **Every setting with its old and new value, named as in Preview (recommended).** You can decide without looking elsewhere. The names are those in the file, such as `ambientTemp`.
- The same, but with the form's labels, such as "Ambient Temperature (°C)". Easier to read, but different from Preview and the problem lists unless those change too.
- Only the names of the settings. Short, but you cannot tell which value is right.

**Q3. When are you told?**
- **Only when you select Save (recommended).** Covers every loss, with the smallest change. A tab left open can still show old values until then.
- Also when you come back to the tab or window. You find out before you type. This adds a second message and more cases to test. It can follow as its own issue.

**Q4. Can you overwrite the newer settings from the dialog?**
- **Yes, with Save Anyway (recommended).** The dialog shows what is undone, and a backup is kept.
- No, you must load the newer settings first. Safer, but everything must be entered again even when you know that yours is right.

## 9. Requirements for the technical design

| # | Requirement |
| --- | --- |
| UX-1 | The app must be able to tell, at the moment of saving, whether the live file still holds the settings this tab loaded or last saved. This covers other windows, applied presets, edits outside the app, new files and deleted files |
| UX-2 | A save that would undo a newer change writes nothing, makes no backup and adds no log line |
| UX-3 | There is no question if nothing newer would be undone: same settings with another layout, the same change made twice, a repeated save, or newer values the user has already entered. `1` and `true` count as the same, and so do `null` and a missing setting |
| UX-4 | Of two saves at the same moment, one succeeds and the other is asked. No save or apply can slip in between the check and the write |
| UX-5 | Save Anyway goes through only if the file is still the one the dialog described. Otherwise the dialog comes back with a new comparison |
| UX-6 | "Changed Elsewhere" is exactly what Save Anyway would undo. "Your Changes" holds only what the user changed, also after switching views |
| UX-7 | Cancel and Escape leave the file, both views and the unsaved edits exactly as they were |
| UX-8 | Load Newer Settings removes nothing from the tab before the newer settings have arrived. If they do not arrive, the edits stay |
| UX-9 | The box lists the edits that were taken out, and stays until Dismiss or the next load of the tab |
| UX-10 | No password value reaches the dialog, the box, an error message or the log (section 6) |
| UX-11 | The file that Save Anyway replaces is in `cfg-backups` afterwards. Backup names are precise to one second today, so two saves within one second can leave only one backup. The design must make sure this promise holds |
| UX-12 | Texts, order, focus, keyboard, screen reader and phone behaviour are as in section 3. File and user text is shown as text, never as HTML |
| UX-13 | The dialog also covers a missing file, an unreadable file and repair mode, as in 3.1 |
| UX-14 | If the app cannot tell whether the file changed, the save fails with a message and the edits stay. It is never treated as saved |
| UX-15 | Everything in section 5 still holds |

**For the design to cover as well:** the README describes what a save does and needs a line about this. A page that was open before the app was updated, or a script, does not know about this check. This proposal accepts that its save works as it does today, until the page is reloaded.

**Out of scope**, with the places where the experience touches them:

- #36: after a save or Load Newer Settings, nothing says whether the game server already uses the settings.
- #42, #50: typing lost when switching tabs. Edits kept by Cancel are as safe as other unsaved edits, no more.
- #9: a login that expires before Save still loses the edits.
- #22: nested items removed in Advanced JSON get no question of their own. If the dialog opens, Your Changes shows them.
- #23: a preset applied only in part counts as a newer change like any other.
- #41: unreadable replies in general. UX-14 covers only the check.
- Showing who made the newer change or when, restoring backups in the app, and live updates between windows.
