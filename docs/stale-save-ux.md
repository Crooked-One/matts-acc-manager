# Saving over newer settings: user experience

Status: proposal, not approved as a whole. Section 8 lists what the user has decided. Written against commit `f6f814a` on 2026-12-22. Covers [#49](https://github.com/Crooked-One/matts-acc-manager/issues/49).

**In short:** if a save would undo a newer change, nothing is saved. A dialog shows what changed elsewhere, what you changed, and where the two conflict. One button saves everything that does not conflict. All other saves work as today.

**To decide, read sections 1, 2, 3.1, 3.2 and 8.** The rest is reference for the technical design and the test plan. This document does not choose how it is built.

## 1. The problem

A config tab shows the settings as they were when it was loaded. Save writes the whole file, not only what the user changed. If the file changed in between, Save puts all the old values back. It says "saved ✓", and nobody is told.

**Seen in two browser windows on the test copy.** Both show Race Weekend with Monza and 24 °C. Window A saves Spa. Window B changes only the temperature to 30 and saves. The server now has Monza and 30 °C. The race runs on the wrong track.

When it happens, most important first:

1. **A tab left open** on a phone or a second computer. The most likely case, and one person is enough.
2. **A preset applied elsewhere.** It changes several files at once. This is the case in the issue.
3. **Two admins at the same time**, for example on race night.
4. **A file edited outside the app.** Rare.

**The promise:** Save never undoes a newer change unless the user has seen that change and chosen to undo it. The user's own edits are not lost without a word either.

## 2. Today and in future

| Situation | Today | In future |
| --- | --- | --- |
| Someone changed the track. You change the temperature and save | The track goes back. "saved ✓" | The dialog opens. **Save Unconflicted Changes** gives Spa and 30 in one click |
| Someone set the temperature to 18. You set it to 30 and save | 30. Nobody learns about the 18 | The dialog shows a conflict, and you choose |
| A preset was applied elsewhere. You select Save without having changed anything | The preset's values are undone | The dialog opens and says that you have no unsaved changes |
| Nobody else changed anything, or someone made the same change as you | Saved | Saved, no question |

## 3. What changes on screen

A new dialog, a new box above the settings, and friendly names in a preset's Preview.

### 3.1 The dialog

It opens after Save, instead of saving. It looks like the Apply dialog.

```
+----------------------------------------------------------------+
| NOT SAVED: RACE WEEKEND HAS CHANGED                            |
|                                                                |
| These settings were changed somewhere else after this tab      |
| loaded them. Nothing has been saved yet.                       |
|                                                                |
| +------------------------------------------------------------+ |
| | CONFLICTS: CHANGED IN BOTH PLACES                          | |
| | Ambient Temperature (°C)    24 → 18  [elsewhere]           | |
| |                             24 → 30  [yours]               | |
| | CHANGED ELSEWHERE                                          | |
| | Track                       Monza → Spa                    | |
| | Post-Race (s)               60  [new]                      | |
| | YOUR CHANGES                                               | |
| | Meta Data                   League → —  [removed]          | |
| +------------------------------------------------------------+ |
|                                                                |
| Save Unconflicted Changes adds your changes to the newer       |
| settings. Check that they fit together. Conflicts keep the     |
| newer value, and yours is listed above the settings.           |
|                                                                |
| Load Newer Settings saves nothing. It shows the newer          |
| settings and lists your changes above them.                    |
|                                                                |
| ⚠ Save Anyway saves this tab as it is and undoes the newer     |
| changes shown here. A copy of the replaced file is kept in     |
| cfg-backups.                                                   |
|                                                                |
| [Save Unconflicted Changes] [Load Newer Settings]              |
| [Save Anyway] [Cancel]                                         |
+----------------------------------------------------------------+
```

On a desktop screen the four buttons fit in one row. What each button gives in this example:

| Button | Track | Post-Race | Meta Data | Temperature | Your edits |
| --- | --- | --- | --- | --- | --- |
| **Save Unconflicted Changes** (red, main) | Spa | 60 | removed | 18 | 30 is listed in the box as not saved |
| **Load Newer Settings** | Spa | 60 | League | 18 | Both are listed in the box. Nothing is saved |
| **Save Anyway** | Monza | not set | removed | 30 | All saved |
| **Cancel** (has the focus) | Spa | 60 | League | 18 | Stay in the tab. The next Save asks again |

- **The three groups predict the result.** A setting is in exactly one of them. It is a conflict only if both sides changed it, to different values. Conflicts come first, because they need a decision. An empty group is left out.
- **Without conflicts** the text about this button is shorter: "Save Unconflicted Changes adds your changes to the newer settings. Check that they fit together."
- **With only conflicts** Save Unconflicted Changes is not there, because it would save nothing. Its text is replaced by: "All your changes conflict with newer ones." Load Newer Settings is then the red button.
- **Without unsaved changes** it is not there either. "Your Changes" says "You have no unsaved changes.", and the Load text is: "Load Newer Settings shows the newer settings in this tab."
- **A list counts as one setting**: the sessions, the cars of the entry list, or the rows of Balance of Performance. If both sides changed it, the whole list is a conflict. An edit can then never land on the wrong car.
- **Names and values are those of the form**: "Ambient Temperature (°C)", "Entry 2 › Driver 1 › Nationality". Section 3.3 has the details.

### 3.2 Afterwards

The tab always shows what is now in the file, except after Cancel.

| After | Next to Save | Toast | Box |
| --- | --- | --- | --- |
| Save Unconflicted Changes, no conflicts | saved ✓ | "Your changes were added to the newer settings" | No |
| Save Unconflicted Changes, with conflicts | ⚠ partly saved | "Some of your changes were not saved" (red) | Yes |
| Load Newer Settings, with edits | Empty | None | Yes |
| Load Newer Settings, without edits | Empty | "Newer settings loaded" | No |
| Save Anyway | saved ✓ | As today | No |
| Cancel | ⚠ not saved | None | No |

The box sits at the top of the tab, in the app's yellow warning frame. After a partly saved change:

```
Race Weekend
+----------------------------------------------------------------+
| Partly saved. These changes were not saved, because the        |
| settings were also changed somewhere else. The newer values    |
| were kept. Enter yours again if you still need them:           |
|   Ambient Temperature (°C)    24 → 30                          |
| [Dismiss]                                                      |
+----------------------------------------------------------------+
[Form] [Advanced JSON]
Track [Spa]          Ambient Temperature (°C) [18]
```

After Load Newer Settings it says: "Newer settings loaded. Your changes were not saved. Enter them again if you still need them:"

- Each line shows the value you started from and yours, as in the dialog.
- The box lists every edit in full. Nothing is cut or counted as "more", because this is the only place that still holds it. A car that you added is listed setting by setting.
- With list rows it adds: "Row numbers are those of your list before the newer settings were loaded."
- It stays while the user types and saves. It goes with Dismiss, or when the tab is loaded again.
- To finish the example, enter 30 and select Save. There is no question.

### 3.3 Names and values

The dialog, the box and Preview use the same names and values.

| In the file | Preview today | In future |
| --- | --- | --- |
| `ambientTemp` | ambientTemp: 24 → 18 | Ambient Temperature (°C): 24 → 18 |
| `sessionDurationMinutes` | Session 2 › sessionDurationMinutes: 60 → 45 | Session 2 › Duration (min): 60 → 45 |
| `nationality` | Entry 2 › Driver 1 › nationality: 2 → 14 | Entry 2 › Driver 1 › Nationality: Germany → Argentina |
| `forcedCarModel` | Entry 2 › forcedCarModel: 32 → 30 | Entry 2 › Car: Ferrari 296 GT3 → BMW M4 GT3 |
| `allowAutoDQ` | allowAutoDQ: 1 → 0 | Auto Disqualify: On → Off |
| `cloudLevel` | cloudLevel: 0.3 → 1 | Cloud Level: Light Clouds → Overcast |
| `configVersion` | configVersion: 1 → 2 | The same. The form has no label for it |

- Names are the exact labels of the form, also in lists. A setting without one keeps its file name.
- Values change only where the form has a list to pick from or a tick box. They then show the text of the list, or On and Off. All others stay as in Preview today. **(Open question, section 8)**
- The names are the same when the user is in Advanced JSON, where the text has the file names. Switching to Form shows the labels.
- The problem list ("Not saved"), the yellow warning in a tab and the question "Save anyway?" still use file names, such as `ambientTemp`. A user can therefore see both. Changing them is a separate matter.

### 3.4 Special cases of the dialog

"Not offered" means that Save Unconflicted Changes is not there and Load Newer Settings is red.

| Case | What the user sees |
| --- | --- |
| The settings changed again while the dialog was open | Save Unconflicted Changes and Save Anyway save nothing. The dialog comes back with a new comparison and an extra line at the top: "⚠ The settings changed again while this question was open. Nothing was saved." |
| The combined values are refused by the server | Nothing is saved. The usual "Not saved" problem list opens, and the edits stay in the tab. The next Save asks again. The problem can be in a newer setting that the tab does not show yet, and Load Newer Settings shows it |
| Any other failed save | As today: "⚠ *reason*" next to Save and a red toast. The edits stay in the tab |
| Loading the newer settings fails | The dialog stays: "Could not load the newer settings: *reason*. Your changes are still in the tab." |
| A password conflicts | Both lines say "changed (not shown)", with the tags "elsewhere" and "yours". The box says that yours was not saved, without the value |
| A list changed on both sides | All its changed rows are under Conflicts, yours first, because the other side can have many. Your rows are listed in the box |
| The file was deleted | Not offered: there is nothing newer to add to. Title "Not saved: Race Weekend was deleted". Text "event.json was deleted after this tab loaded it. Nothing has been saved yet." Only Your Changes is shown. "Load Newer Settings saves nothing. It shows the default settings and lists your changes above them." "⚠ Save Anyway creates the file again from what this tab shows." |
| The file is no longer valid JSON | Not offered. "event.json was changed somewhere else and can no longer be read, so the newer changes cannot be shown. Nothing has been saved yet." Only Your Changes is shown. "Load Newer Settings saves nothing. It opens the file's text for repair and lists your changes above it." "⚠ Save Anyway replaces the whole file with what this tab shows. A copy of the replaced file is kept in cfg-backups." |
| The tab is in repair mode | Not offered. "event.json was changed somewhere else after this tab opened it for repair. Nothing has been saved yet." No comparison. "⚠ Load Newer Settings discards your text. To keep it, select Cancel and copy it first." Save Anyway as in the row above |

**Long comparisons.** In the dialog each group shows at most 50 rows, then "…and 12 more". The comparison scrolls in its own frame, so that the texts and buttons stay close. The box has no such limit, but scrolls in the same way.

### 3.5 Focus, keyboard, screen reader and phone

- The dialog opens at its top with the focus on Cancel, so an accidental Enter changes nothing. Escape is the same as Cancel. The second click of a double click on Save presses nothing in it.
- Tab goes through the comparison (so that the arrow keys can scroll it), then the buttons in the order Save Unconflicted Changes, Load Newer Settings, Save Anyway, Cancel. That is also the order on screen.
- While an answer is being carried out, the buttons are disabled, the dialog says "Saving…" or "Loading…", and Escape does nothing.
- Afterwards the focus is on the box if there is one, so that a screen reader reads it at once. Otherwise it is on Save, or after Load Newer Settings on the selected view button. The user stays in the view they were in, Form or Advanced JSON.
- A screen reader hears the title and the first text when the dialog opens. Tags are text, not only colour. The arrow and the crossed-out value also need words, such as "from Monza to Spa".
- At 760px and below the buttons are stacked, full width and at least 44px high, in the same order. Names stand above their values, closer to their own value than to the next name. Nothing scrolls sideways at 320px. The dialog itself may scroll.

### 3.6 What stays the same

Save itself, its place, "saving…", "saved ✓" and the toasts of a normal save, the "Not saved" problem list, the "Save anyway?" question about removed settings, repair mode, the Apply and Import dialogs, and everything in Preview but its names and values.

## 4. Every place where it can come up

| Place | Behaviour |
| --- | --- |
| Form and Advanced JSON | The same dialog and choices. What counts is the settings, not spaces or the order of names in the text. A group of settings nested under one name counts as one setting |
| All seven config tabs | The same |
| Lists | One setting, both for asking and for conflicts. If only you changed it, yours is saved. If only the other side did, theirs is kept. The rows are compared by position, as in Preview, so a row added at the top shows as many changes |
| Repair mode, deleted file, unreadable file | Section 3.4 |
| File did not exist when loaded | The tab shows defaults, as today. If the file exists by now with other values, the app asks. The old values are those defaults, and everything else works as usual |
| Tab without unsaved edits | Coming back to it shows what it showed before. Save asks if it would undo something |
| A second change while the user decides | Section 3.4. Load Newer Settings always loads the newest |
| A save that changes nothing, or that already contains every newer change | Saved without a question |
| File rewritten with the same settings | No question, also if only the layout or the date changed |
| Saving again after your own save, also a partly saved one | No question. Also when the first save arrived but its answer was lost, unless it was a Save Unconflicted Changes: then the dialog can come again, and choosing again does no harm |
| Values that the form fills in by itself | Not the user's changes. Save Unconflicted Changes does not write them |
| Invalid values in the tab | The browser's own checks come first, as today, and so does "Save anyway?" about removed settings. Then this dialog |
| Applying a preset in the same page | No change. The open tabs reload, and the box goes |
| Applying a preset over newer settings | No new question. The user has just chosen to put these values in place, and settings the preset does not hold are kept |
| Preview of a preset | Names and values as in 3.3 |
| Applying a preset that was replaced elsewhere | Left alone. The server applies its newest version, though Preview may show an older one |
| Save Current Race Settings as Preset | Left alone. It takes the settings from the server, not from the open tabs |
| Saving or importing over an existing preset, deleting a preset | Left alone. The app already asks, and the question means the whole preset, whatever it holds by then |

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
| R13 | The apply question names the tabs with unsaved edits: also after Cancel here, and not for edits that are only listed in the box | `apply-dialog-design.md` 5.1 |
| R14 | An apply checks everything before its first write, and keeps settings the preset does not hold | `presets_apply()` in `main.py` |
| R15 | In dialogs, Cancel is last and has the focus, and a double click presses nothing | `apply-dialog-design.md` 2 and 5.6 |
| R16 | An expired login goes to the login page | `api()` in `app.js` |
| R17 | Files stay UTF-16LE with a BOM. Files in UTF-8 are still read | `ConfigStore` |
| R18 | The activity log gets one "saved config" line for each real save, and none for a refused one | `put_config()` in `main.py` |
| R19 | Preview compares the preset with the live settings, section by section and row by row, by position. The order of the rows, "new", "N changes", "No changes" and at most 50 rows per section stay | `togglePreview()` and `changesIn()`, `entry-list-settings-design.md` 5.5 |
| R20 | Preview says that a live file cannot be read instead of comparing it, and shows text from files as text, never as HTML | `config-validation-design.md` 5.4, `entry-list-settings-test-plan.md` I5 |
| R21 | In Preview, driver names and other typed text in lists stay in quotes, as they are stored | `fmtVal()` in `app.js` |

Checks I2, I5 and W10 in `entry-list-settings-test-plan.md` expect file names in Preview, such as `nationality`, and numbers as values. They have to be updated with this change.

## 6. Passwords

The Server tab holds the join, admin and spectator passwords. Neither the dialog nor the box shows an old or new password, its length, or whether it is empty. The line says "Admin Password: changed (not shown)". The rule covers every setting with "password" in its file name, at any depth and in any case.

The cost: if a password was not saved, the user must remember what they typed. Error messages and the log must not contain these values either. Presets never hold passwords, so Preview has none. Steam IDs and driver names are shown, as today.

## 7. Options considered

| Option | What it is like | Verdict |
| --- | --- | --- |
| **A. Refuse, show both sides, let the user choose** | One dialog, only when something would be undone | Chosen, with B as one of its buttons |
| B. Combine the changes without asking | Spa and 30, and no question | Not on its own. Nobody would see that two people's settings were mixed, and conflicts need a dialog anyway |
| C. Warn before saving | A banner in the tab: "Changed elsewhere" | Not now. It is easy to miss and can come too late, so Save needs a stop anyway |

The first version of this document rejected B because it makes combinations that nobody chose. Save Unconflicted Changes makes the same combinations. The difference is that the user sees both sides first and chooses it.

**The risk that remains:** no conflict does not mean that the settings fit together. Someone picks a new track, and you had changed the session times for the old one. Both are saved, and the app cannot know that they do not belong together. The dialog shows both and says "Check that they fit together", no more. The server's checks only find values that are not allowed.

## 8. Decisions

| Topic | Decision | Decided by |
| --- | --- | --- |
| A button that saves only what does not conflict | Yes, Save Unconflicted Changes | User |
| How it works, a list as one setting, hidden when it would save nothing | As in 3.1 | User, as described by the lead |
| It is the main button, and Cancel has the focus | Yes | Lead |
| Edits when loading the newer settings | Listed in the box, to be entered again | User |
| Detail of the comparison | Old and new values with the form's labels, also in Preview | User |
| When the user is told | Only on Save | User |
| Save Anyway | Yes | User |
| A restart question after a save | Not here. It is [#52](https://github.com/Crooked-One/matts-acc-manager/issues/52) | User |
| Conflicts are a group of their own, with the tags "elsewhere" and "yours" | Replaces the tag "you changed this too", which did not say what would happen | UX |
| "⚠ partly saved" and the box when something was not saved | "saved ✓" would mislead | UX |
| Not offered for a deleted or unreadable file and in repair mode | There are no newer settings to add to | UX |
| The box is never cut | It holds the only copy of the edits | UX |

**One open question: may values also read as in the form?** The decision on labels covered names, and for Preview only names.

- **Yes, in the dialog, the box and Preview (recommended).** "Car: Ferrari 296 GT3 → BMW M4 GT3" and "Auto Disqualify: On → Off". This document is written this way.
- Only in the dialog and the box. Preview says "Car: 32 → 30". The smallest change to Preview, but the same change then looks different in two places.
- No. "Car: 32 → 30" everywhere. The least work, but a friendly name with a number that nobody knows.

## 9. Requirements for the technical design

| # | Requirement |
| --- | --- |
| UX-1 | The app must be able to tell, at the moment of saving, whether the live file still holds the settings this tab loaded or last saved. This covers other windows, applied presets, edits outside the app, new files and deleted files |
| UX-2 | A save that would undo a newer change writes nothing, makes no backup and adds no log line |
| UX-3 | There is no question if nothing newer would be undone: same settings with another layout, the same change made twice, a repeated save, or newer values the user has already entered. `1` and `true` count as the same, and so do `null` and a missing setting |
| UX-4 | Of two saves at the same moment, one succeeds and the other is asked. No save or apply can slip in between the check and the write |
| UX-5 | Save Unconflicted Changes and Save Anyway go through only if the file is still the one the dialog described. Otherwise nothing is written, and the dialog comes back with a new comparison |
| UX-6 | "Changed Elsewhere" and "Conflicts" together are exactly what Save Anyway would undo. "Your Changes" and "Conflicts" hold only what the user changed, also after switching views. No setting is in two groups |
| UX-7 | Cancel and Escape leave the file, both views and the unsaved edits exactly as they were |
| UX-8 | Load Newer Settings and Save Unconflicted Changes take nothing out of the tab before they have succeeded. If they fail, the edits stay |
| UX-9 | The box lists every edit that was taken out and not saved, in full, and stays until Dismiss or the next load of the tab |
| UX-10 | No password value reaches the dialog, the box, an error message or the log (section 6) |
| UX-11 | The file that a save from the dialog replaces is in `cfg-backups` afterwards. Backup names are precise to one second today, so two saves within one second can leave only one backup. The design must make sure this promise holds |
| UX-12 | Texts, order, focus, keyboard, screen reader and phone behaviour are as in section 3. File and user text is shown as text, never as HTML |
| UX-13 | The dialog also covers a missing file, an unreadable file and repair mode, as in 3.4 |
| UX-14 | If the app cannot tell whether the file changed, the save fails with a message and the edits stay. It is never treated as saved |
| UX-15 | After Save Unconflicted Changes, the file holds the newest settings plus the user's changes that do not conflict, and nothing else. A list is taken whole from one side. The combination passes the same checks as any save. It makes one backup and one log line |
| UX-16 | After Save Unconflicted Changes, the tab shows what the file holds, in both views, and the next save counts from there |
| UX-17 | If a change was not saved, the app never says "saved ✓" for that save |
| UX-18 | Save Unconflicted Changes is offered only if it would save something, and never in the cases marked "Not offered" in 3.4 |
| UX-19 | The dialog, the box and Preview show the same name and value for the same change, taken from the form's own labels and lists, so that they cannot drift apart |
| UX-20 | Everything in section 5 still holds |

**For the design to cover as well:** the README describes what a save does and needs a line about this. A page that was open before the app was updated, or a script, does not know about this check. This proposal accepts that its save works as it does today, until the page is reloaded.

**Out of scope**, with the places where the experience touches them:

- #52: a restart question after a save.
- #36: nothing says whether the game server already uses the settings.
- #42, #50: typing lost when switching tabs. Edits kept by Cancel are as safe as other unsaved edits, no more.
- #9: a login that expires before Save still loses the edits.
- #22: nested items removed in Advanced JSON get no question of their own. If the dialog opens, Your Changes shows them.
- #23: a preset applied only in part counts as a newer change like any other.
- #41: unreadable replies in general. UX-14 covers only the check.
- Friendly names in the problem lists and in "Save anyway?" (3.3).
- Showing who made the newer change or when, restoring backups in the app, and live updates between windows.
