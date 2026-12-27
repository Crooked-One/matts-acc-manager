# When the app does not know: user experience

Status: approved by the user on 2026-12-26, with the recommended answer to all four questions. Written against commit `7d54d59` on 2026-12-26. Covers [#40](https://github.com/Crooked-One/matts-acc-manager/issues/40) and [#41](https://github.com/Crooked-One/matts-acc-manager/issues/41).

**In short:** if the preset list cannot be loaded, the Presets tab says so and offers Try Again, instead of "No presets yet". If the reply to a change cannot be read, the app says that the result is not known and how to find out, instead of "Saved ✓". What the user typed stays.

**Sections 1 to 4 are for the decision.** The rest is reference for the technical design and the tests. This document does not choose how it is built, and it is written with the recommended answers in section 4, which the user accepted.

## 1. The problem

In two places the app states something it does not know.

**The preset list (#40).** Any failure to load it looks like an empty list: "No presets yet — save your first one above." Someone could think that all presets are gone.

**A change (#41).** The server's reply says "OK", but its content is not the app's answer. The app takes this as success. Seen on the test copy, with a web page as the reply:

| Action | What the app says today | What can really be the case |
| --- | --- | --- |
| Save a config tab | "Saved ✓" | Nothing was saved. **Pressing Save again makes it worse:** the app says that the settings "were changed somewhere else" and that "You have no unsaved changes", and its main button discards the edit |
| Save a preset | "Preset “new-one” saved", and the fields are emptied | It is not in the list |
| Apply a preset | "Applied" | Nothing was applied. "Yes, Apply and Restart" **goes on to restart the server**, with the old settings |
| Delete a preset | "Preset deleted" | It is still in the list |
| Change the password | "Password Updated ✓", and the fields are emptied | The old password still counts. The user finds out at the next sign-in |
| Start, Stop, Restart | "⚠ undefined" | Either |

**When it happens.** Rarely. The likely causes are a proxy in front of the app that answers with a page of its own, for example its sign-in page, and a reply that is cut off. With the first the change never reached the server; with the second it was made. The app cannot tell which.

**Two corrections to the issues:**

- **#40: a preset is not replaced without notice.** The hint under Preset Name is missing, but the server refuses, and the app asks before it replaces anything. This was tried for a save and for an import.
- **#41: an import no longer shows "undefined".** It already stops, applies nothing and says that the preset may have been saved. Only its first words, "Import failed", are wrong.

**The promise:**

- The app says "No presets yet" only when the server said that there are none.
- The app says that a change was made only when the server confirmed it. Otherwise it says neither "saved" nor "failed".
- After an unknown result nothing the user typed is thrown away, and no further step, such as a restart, follows by itself. The exception is an apply, whose question has already said that unsaved changes in the tabs will be lost.

## 2. Today and in future

| Situation | Today | In future |
| --- | --- | --- |
| The preset list cannot be loaded | "No presets yet" | "Could not load the presets", the reason, and Try Again. Saving and importing still work and still ask before replacing |
| Then Try Again works | There is no such button | The list appears. A name already typed is still there |
| A config save with an unknown result | "Saved ✓" | A dialog, "Save not confirmed". The edits stay. Save again settles it: if the first save had worked, there is no question and no harm |
| A preset save or delete with an unknown result | Reported as done | A dialog says to look in the list, which has been loaded again |
| "Yes, Apply and Restart", and the apply is unknown | The server restarts | No restart. The dialog says how to check: Preview on the preset shows no changes if it was applied |
| Password change with an unknown result | "Password Updated ✓" | A dialog says how to find out which password counts. The fields keep their text |
| Everything works, or the server says no | As it is | The same |

## 3. What the user sees

A mock-up shows every state at desktop width and at 375 px. All parts exist in the app already: the yellow box and Try Again of a config tab that cannot load, and the dialog of a save that the disk refused.

### 3.1 The preset list could not be loaded

```
+------------------------------------------------------------+
| SAVE A PRESET                                              |
| Preset Name           Display Label                        |
| [league-night      ]  [                 ]  [ Save Curre… ] |
| Saved as presets/league-night.json                         |
| ⚠ List not loaded — saving asks if it exists               |
+------------------------------------------------------------+
+------------------------------------------------------------+
| SAVED PRESETS                            [ Import Preset ] |
| +--------------------------------------------------------+ |
| | Could not load the presets                             | |
| | The server's reply could not be read                   | |
| +--------------------------------------------------------+ |
| [ Try Again ]                                              |
+------------------------------------------------------------+
```

The second line is the reason, such as "Failed to fetch" or "HTTP 502".

### 3.2 A save whose result is not known

```
+----------------------------------------------------------+
| SAVE NOT CONFIRMED                                       |
|                                                          |
| The server's reply could not be read, so it is not known |
| whether event.json was saved.                            |
|                                                          |
| Your changes are still in the form. Select Save again to |
| be sure. If they were already saved, this does no harm.  |
|                                                          |
| If this message comes back, check the connection to the  |
| server, for example a proxy.                             |
|                                                [ Close ] |
+----------------------------------------------------------+
```

"⚠ Save Not Confirmed" stays beside Save. The other changes get the same dialog with their own words (5.2).

## 4. Questions

All four were answered with a) by the user on 2026-12-26.

**Q1. Which changes follow the new rule?**

- **a) All of them (recommended).** They share one cause, and the ones beyond saving can do the most harm: a restart with the old settings, or a password that is not what the user thinks.
- b) Only saving a config tab, saving a preset and importing, as the words "false saved messages" can be read. Then Delete, Apply, the password and Start, Stop, Restart keep the behaviour in the table of section 1.

**Q2. After an unknown config save, what is the user told to do?** #41 says: check before trying again.

- **a) Select Save again (recommended).** For a config tab this is the check. If the first save worked, nothing is changed; if not, it is saved now; if someone else changed the file, the app asks, as always.
- b) Check first. The only way is to reload the page, which discards the edits, or to open the app a second time.

For all other changes the advice is to check first, because there is an easy place to look, or because trying again has a cost.

**Q3. How is an unknown result shown?**

- **a) A dialog that stays until closed (recommended)**, as for a save that the disk refused.
- b) The toast and the text beside the button. Less in the way, but the toast is gone after 3.5 seconds, and there is no room for what to do next.

**Q4. Can presets be saved and imported while the list is not loaded?**

- **a) Yes (recommended).** Nothing can be replaced without a question, and someone who only wants to save is not held up.
- b) No, both buttons wait for the list. It looks safer, but protects nothing.

---

# Reference

## 5. Texts and states

### 5.1 Presets tab

| State | Saved presets | Under Preset Name |
| --- | --- | --- |
| Loading, on opening the tab | "loading…" in place of the whole tab, as today | |
| Loading, after Try Again | "loading…" in place of the box and the button. The panel above stays usable | As before |
| Loaded, with presets | The list, as today | "⚠ Preset “*name*” exists — saving asks first" if it does, as today |
| Loaded, none there | "No presets yet — save your first one above.", as today | |
| Not loaded | Yellow box: "Could not load the presets" / *reason*. Main button Try Again. Import Preset stays | With a name typed: "Saved as presets/*name*.json" and "⚠ List not loaded — saving asks if it exists" |

- Cards from an earlier load are not kept. They could be out of date, and Apply and Delete act on them.
- After Try Again the hint under a typed name follows the new list at once.
- The list is also loaded again after a save, a delete and an import. If that fails, the message about the change itself stays as it is, and the panel shows the box.

### 5.2 Changes with an unknown result

Every dialog has one button, Close. Its first sentence is "The server's reply could not be read, so it is not known whether …". *Name* is what the app calls the preset today.

| Change | Title | "… whether" | Then |
| --- | --- | --- | --- |
| Config tab, in the form | Save not confirmed | *file*.json was saved. | As in 3.2 |
| Config tab, Advanced JSON or repair | Save not confirmed | *file*.json was saved. | "Your text is still in the editor. Select Save again to be sure. If it was already saved, this does no harm." and the last sentence of 3.2 |
| Save Current Race Settings as Preset | Preset save not confirmed | the preset “*name*” was saved. | Look for it under Saved presets, and at the time it was updated, before you save again. What you typed is still there. (The last sentence only if it is true: not if the Presets tab was opened again meanwhile, or another tab is open.) |
| Delete | Delete not confirmed | the preset “*name*” was deleted. | Look for it under Saved presets before you delete it again. |
| Change Password | Password change not confirmed | your password was changed. | Select Change Password again. If it then says “Current password is incorrect”, the new password is probably already in place. / Do not sign out before you know which password works. You can test it by signing in in a private window. |
| Start | Start not confirmed | the game server was started. | Check the server status on the Dashboard before you try again. |
| Stop | Stop not confirmed | the game server was stopped. | The same |
| Restart, also Restart Server in the sidebar | Restart not confirmed | the game server was restarted. | The same, and: Another restart disconnects anyone connected. |

Two changes already happen in a dialog, and the message appears there:

| Change | Title | Text |
| --- | --- | --- |
| Apply | Apply not confirmed | Box: "The server's reply could not be read, so it is not known whether “*name*” was applied. The server was not restarted." / "To check, select Preview on the preset. If it shows no changes, the preset was applied." / "Check before you apply it again or restart the server." |
| Apply after an import | Apply not confirmed | The box starts with "The preset was imported." The rest is the same |
| The restart after an apply | Restart not confirmed, as today | As today, with the reason "The server's reply could not be read." instead of "no response from Docker" |
| Saving an import | The import form, as today | "Import not confirmed: The server's reply could not be read. The preset may have been saved. Nothing was applied and the server was not restarted. Select Cancel and look for it in the list before you import again." |

Beside the button: "⚠ Save Not Confirmed" in a config tab, "⚠ Change Not Confirmed" for the password. It stays until the next attempt. There is no toast, and a success toast that is still there from an earlier change disappears.

**What stays and what is loaded again:**

| Change | Typed text | Loaded again |
| --- | --- | --- |
| Config tab | All edits, the view, and the mark as unsaved, so a preset's question names the tab | Nothing |
| Preset save | Name and label, unless the Presets tab is opened again (section 11) | The list |
| Delete | A name typed above | The list |
| Import | File, name and label | The list, behind the dialog |
| Apply | Unsaved changes in the tabs are lost, as the question said | All config tabs, as after any apply that may have changed something. Open previews are closed, so that Preview compares afresh |
| Password | All three fields | Nothing |
| Start, Stop, Restart | | The status, shortly after, as today |

### 5.3 Focus, keyboard, screen reader and phone

- The focus is on Close. Enter, Space and Escape close the dialog. The second click of a double click does not.
- After closing, the focus is on the button that started the change. After Delete, whose card has been drawn again, it is on the heading Saved presets, and so it is after a preset save if the tab was opened again meanwhile.
- After Try Again the focus is on the heading Saved presets if the list came, and on Try Again if it did not. If the user has moved to Preset Name meanwhile, it stays there.
- A screen reader hears the title and the first sentence of the dialog. The yellow box is announced, also when it appears again after Try Again.
- At 760px and below Close is full width and at least 44px high. Nothing scrolls sideways at 320px, also with long names. The hint under Preset Name must not cover a field.

## 6. Every place where it can come up

| Place | Behaviour |
| --- | --- |
| Save in all seven config tabs, both views and repair | 5.2 |
| Save Anyway in the dialog about newer settings | That dialog closes, then 5.2. If it had worked, Save again asks nothing. If not, that dialog comes again |
| Save Unconflicted Changes | The same. If it had worked, that dialog can come again without the change that is already saved, and choosing again does no harm |
| Load Newer Settings | Left alone. It only reads, and already says when it cannot |
| Save a preset, and the save after agreeing to replace one | 5.2. Trying again asks before replacing |
| Reading the current settings before a preset is saved | Left alone. "Save failed" is true there: nothing was sent |
| Finding the old preset's name for the question about replacing | Left alone. Without the list the question shows the file name |
| The check of an import file | Left alone. "Import failed: The server's reply could not be read" is true: the check saves nothing |
| Saving an import | 5.2 |
| The Replace box in the import form | Left alone. Without the list it appears after Import, when the server has refused. Nothing is saved before |
| Apply, and apply after an import | 5.2. No restart |
| Restart after an apply | 5.2, only the reason changes |
| Delete, Change Password, Start, Stop, Restart | 5.2 |
| The first sign-in page | Left alone. It opens the app, which leads back to the page if the password was not changed |
| Sign-in and sign-out | Left alone. They open a page and report nothing |
| Everything that only reads: config tabs, Dashboard, results | Left alone. An unreadable reply is already an error there |
| No reply at all, or an error status | Left alone, see section 11 |

## 7. What must not change

| # | Behaviour | Source |
| --- | --- | --- |
| R1 | A confirmed change shows the same texts and toasts, asks nothing new, and empties or keeps the same fields | `renderEditor()`, `loadAccount()` in `app.js`; `presets.js`; `stale-save-ux.md` R1 |
| R2 | Saving several times in a row works without a question | `stale-save-ux.md` R2 |
| R3 | Saving again, unedited, after a save that worked but whose answer was lost asks nothing | `stale-save-ux.md` 4 |
| R4 | The dialog about newer settings opens if a save would undo something, also after an unknown save | `ConfigStore.save()`; `stale-save-ux.md` |
| R5 | Refused values and disk errors keep their dialogs, and "nothing was saved" is said only when it is certain | `safe-config-writes-ux.md` 5 |
| R6 | A failed Docker action, which the server reports in a normal reply, shows its own reason, not "not confirmed" | `docker_action()` in `main.py`; `CLAUDE.md` |
| R7 | An apply that was refused leaves the tabs and their edits alone. After one that may have changed something, all config tabs load again | `usePreset()`; `apply-dialog-design.md` 5.5; `failed-load-test-plan.md` A13, A14 |
| R8 | No restart after an apply that was not confirmed | `safe-config-writes-ux.md` R6 |
| R9 | An import whose reply cannot be read is never applied. An older preset could have the same name | `openImportDialog()`; `apply-dialog-test-plan.md` F3 |
| R10 | A preset is replaced only after the user agreed, on this page and on the server | `_save_preset()`, `_import_preset()` in `main.py` |
| R11 | Deleting a preset that is already gone says so and loads the list again | `deletePreset()` |
| R12 | A config tab that cannot load shows "Could not load this file" and Try Again, with no form | `showLoadError()`; `failed-load-test-plan.md` |
| R13 | An expired login leads to the sign-in page | `api()` |
| R14 | While a save runs the tab is locked. Afterwards the focus is on Save | `lock` in `renderEditor()` |
| R15 | Password errors are shown as today, without technical details | `loadAccount()`; `first-sign-in-ux.md` |
| R16 | Damaged presets and presets that need fixing are listed with their marks | `loadPresets()`; `config-validation-design.md` 5.4 |
| R17 | Text from users and files is shown as text, never as HTML. No password appears in a message | `el()`; `stale-save-ux.md` 6 |

**Older checks that expect today's behaviour** and have to change with it: A11, A12 and A13 of `failed-load-test-plan.md` with its introduction, F3 and "F7 an unreadable good answer" of `stale-save-test-plan.md`, and F3 "save, unreadable" of `apply-dialog-test-plan.md`. They were written on purpose: the earlier designs kept "a good reply counts as done" and left the question to #41.

## 8. Options considered

| Option | What it is like | What it costs the user | Verdict |
| --- | --- | --- | --- |
| **A. Say that it is not known, and how to find out** | As described here | One more step, in a rare case | **Recommended** |
| B. The app looks for itself | After an unreadable reply it reads the file or list, and says "Saved" or "Not saved" | Nothing when it works. But a proxy that spoiled one reply usually spoils the next, so A is needed as well. A password or a restart cannot be looked up | Not now. A can be extended later |
| C. Treat it as a failure | "Save failed: The server's reply could not be read" | The smallest change, but untrue in the other direction, and it says nothing about what to do | No. #41 rules it out |

## 9. Decisions

| Topic | Decision | Decided by |
| --- | --- | --- |
| Both issues in one run, nothing else | Yes | User |
| Neither "saved" nor "failed", and what to do next | Yes | #41 |
| All changes follow the rule | Q1 a) | User |
| Save again as the check for a config tab | Q2 a) | User |
| A dialog | Q3 a) | User |
| Saving and importing without the list | Q4 a) | User |
| "Not confirmed" as the wording | The app says "Restart not confirmed" already | UX |
| Preview as the check after an apply | It compares with the live settings at that moment. Looking through the tabs would take much longer | UX |
| The Manager log is not named as a place to check | It would be the best proof, but it is not loaded again when the Dashboard is opened, so it could mislead | UX |
| Known cost: own change shown as "elsewhere" | After an unknown save that did work, a user who first changes *the same setting* again and then saves is asked about their own earlier value as if it came from elsewhere. Save Anyway is then right. It is the same today after a lost connection | UX |

## 10. Requirements for the technical design

| # | Requirement |
| --- | --- |
| UX-1 | The app must be able to tell a list that the server sent, also an empty one, from every other outcome. "No presets yet" appears only for an empty list that was sent |
| UX-2 | While the list is not known, the tab shows the state in 3.1, with the reason. Saving and importing work, and nothing is replaced without a question |
| UX-3 | Try Again keeps Preset Name and Display Label, and a success shows the list and the right hint |
| UX-4 | For every change in 5.2 the app must be able to tell the server's own confirmation from a good status with anything else: a web page, a cut-off or empty reply, or readable data that is not the app's answer |
| UX-5 | Without a confirmation no text says that the change was made, and none says that it failed. "undefined" never appears |
| UX-6 | After an unknown config save the tab keeps its edits, its view and its mark as unsaved, also when the user opens another tab and comes back. Exception: repair mode, see #50 |
| UX-7 | Pressing Save again after that, without another edit, ends in "Saved ✓" without a question, whether the first save was made or not, if nobody else changed the file. The file then holds the edits |
| UX-8 | If somebody else changed the file meanwhile, the dialog about newer settings opens and still counts the user's edits as theirs |
| UX-9 | An unknown apply is never followed by a restart, and all config tabs load their files again |
| UX-10 | After an unknown preset save, delete or import the list is loaded again, and typed text stays as in 5.2 |
| UX-11 | After an unknown password change the three fields keep their text, and pressing the button again gives the result described in 5.2 |
| UX-12 | Texts, focus, keyboard, screen reader and phone as in section 5 |
| UX-13 | Everything in section 7 still holds |

## 11. Out of scope

- **No reply at all, or an error status from a proxy.** The app says "Save failed: Failed to fetch" or "HTTP 502", although the change may have been made. This is untrue in the other direction, and older checks expect it.
- **Export.** If a proxy answers with a page, the app downloads that page as the preset file and says "Exported". An export changes nothing on the server, so it is not part of #41.
- **Opening the Presets tab again empties a typed name**, as today.
- **#42, #50:** text lost on switching tabs. In repair mode the text kept after an unknown save is still lost when the user opens another tab.
- **#9:** a login that has expired on Save. **#113:** the toast after a successful save.
- Looking up the result (option B), and finding out why a reply could not be read.
