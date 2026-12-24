# When the disk refuses a save: user experience

Status: approved by the user on 2026-12-24, with the recommended answer to all four questions. Written against commit `c10aeb6`. Covers [#23](https://github.com/Crooked-One/matts-acc-manager/issues/23), widened by the user from applying a preset to every save of a config tab.

Changed after the approval: [#111](https://github.com/Crooked-One/matts-acc-manager/issues/111) put the texts beside Save in title case ("Saving…", "Saved ✓", "⚠ Not Saved"). This document quotes them that way.

**In short:** a save or an apply that the disk interrupts leaves the settings as they were. The app says so, names the file and the cause, and keeps what the user typed. In the rare case that an apply cannot be taken back, the app names the sections that changed.

**Sections 1 to 4 are for the decision.** The rest is reference for the technical design and the tests. This document does not choose how it is built, and it is written with the recommended answers in section 4, which the user accepted.

## 1. The problem

The app overwrites the settings files one after the other, each in place. If the disk refuses in the middle, the user is left with something nobody chose, and with "HTTP 500" as the explanation.

**Seen on the test copy, and with the app's own writing code on a small disk filled to the brim:**

| What was done | What was left |
| --- | --- |
| Apply a preset with three sections, the last file not writable | Track and pit stops from the preset, Balance of Performance from before. The dialog does not say which changed |
| Save a longer entry list, disk almost full | `entrylist.json` is **empty** (0 bytes). The backup made just before is good, but the app does not mention it |
| Press Save again after that | The app says that the file "was changed somewhere else". That is not true. (Seen with a file emptied by hand) |
| Save over an existing preset, disk full | The preset is **empty and lost**. Presets have no backup |

**When it happens.** Rarely, but then without warning:

1. **Full disk.** The most likely case on a home server, where logs, results and other programs share the disk. If the disk is completely full, a tab save fails at the backup and does no harm. The damage comes when there is room for the backup but not for the file.
2. **No permission**, for example after files were copied in by another program. The official image runs with full rights, so there this is rare.
3. **A folder connected as read-only**, or a disk fault.

**The promise:**

- A save or an apply that fails never leaves a settings file empty, cut off or unreadable.
- An apply changes all its sections or none. The one exception: the disk also refuses to put the old files back. Then the app says which sections changed.
- The app says "nothing was saved" or "no changes were made" only when it knows that.

**What it cannot promise:** if the power fails or the app is stopped in the middle of an apply, some sections can be new and others old, and nobody is told. Each file is still whole.

## 2. Today and in future

| Situation | Today | In future |
| --- | --- | --- |
| **A save fails** | "⚠ HTTP 500" beside Save and a red toast for 3.5 seconds. The file may be damaged. The edits stay | The file is as before. A dialog says "Not saved", why, and what to do. The edits stay, and Save works again once the cause is gone |
| **An apply fails** | "Apply failed … HTTP 500. Some settings may already have changed. Check them in their tabs." Unsaved edits in all tabs are lost | Nothing changed, and the dialog says so. Unsaved edits stay, although the question had warned that they would go |
| **An import with apply fails at the apply** | The same, with "The preset was imported, but applying it failed" | The preset is in the list, no live setting changed, unsaved edits stay |
| **"Yes, Apply and Restart" fails at the apply** | The settings may be a mix. The server is not restarted, but the next restart uses the mix | Nothing changed, and the server is not restarted. A later restart is safe |
| **An apply fails and cannot be taken back** | As any failed apply | A dialog lists what changed and warns against a restart |
| **The answer is lost**, for example the network fails | "Some settings may already have changed" | As today, because the page cannot know |

## 3. What the user sees

### 3.1 A save fails

The app's "Not saved" dialog, which today lists refused values. "⚠ Not Saved" stays beside Save. No toast.

```
+----------------------------------------------------------+
| NOT SAVED                                                |
|                                                          |
| The disk is full, so event.json could not be written.    |
| Nothing was saved, and the old file is unchanged.        |
|                                                          |
| Your changes are still in the form. Free some space on   |
| the server, then save again.                             |
|                                                [ Close ] |
+----------------------------------------------------------+
```

### 3.2 An apply fails, nothing changed

This replaces the question in the same dialog, as failures do today.

```
+----------------------------------------------------------+
| PRESET NOT APPLIED                                       |
|                                                          |
| +------------------------------------------------------+ |
| | The disk is full, so bop.json could not be written.  | |
| | No changes were made. The server was not restarted.  | |
| +------------------------------------------------------+ |
|                                                          |
| Free some space on the server, then apply the preset     |
| again. Your unsaved changes in Race Weekend are still    |
| there.                                                   |
|                                                [ Close ] |
+----------------------------------------------------------+
```

After an import the box starts with "The preset was imported, but it was not applied." The text below starts with "The preset is in your list."

### 3.3 An apply fails and cannot be taken back

```
+----------------------------------------------------------+
| PRESET ONLY PARTLY APPLIED                               |
|                                                          |
| +------------------------------------------------------+ |
| | The disk is full, so bop.json could not be written,  | |
| | and not all old files could be put back. The server  | |
| | was not restarted.                                   | |
| +------------------------------------------------------+ |
|                                                          |
|  • Race Weekend: has the preset's settings               |
|  • Race Rules: not changed                               |
|  • Balance of Performance: not changed                   |
|                                                          |
| ⚠ Do not restart the server yet. It would start with a   |
| mix of old and new settings.                             |
|                                                          |
| Free some space on the server, then apply the preset     |
| again. The old files are in cfg-backups.                 |
|                                                [ Close ] |
+----------------------------------------------------------+
```

The Restart Server button stays usable. The app warns and does not lock.

## 4. Questions, all answered with a)

**Q1. Does the message name the file and the cause?**

- **a) Yes, in plain words (recommended).** "The disk is full" is something the user can act on at once. The page already says "event.json could not be checked, so nothing was saved: *reason*" when reading fails during a save.
- b) Generic, as for the password: "Something went wrong. Please try again, or check the container log." Consistent, but trying again does not help, and the log is a detour through Unraid. The password page also serves people who have only just arrived with the default login; this message goes only to someone who can already see and change every setting.

Only the file name is shown, never the full path or a setting's value. The full reason goes to the container log.

**Q2. How is a failed save shown?**

- **a) The "Not saved" dialog (recommended).** It stays until it is read, and has room for the cause and the next step.
- b) The toast and the text beside Save, as today. Less in the way, but the toast is gone after 3.5 seconds, and a long sentence beside Save is hard to read on a phone.

**Q3. Is the failure noted in the manager log on the Dashboard?**

- **a) Yes, one line (recommended)**, so that another admin sees why last night's preset is not active. On a full disk the line itself may be missing.
- b) No, as for refused values today. Then only the container log knows.

**Q4. Are preset files protected as well?** Saving a preset overwrites its file in the same way.

- **a) Yes, in this change (recommended).** It is the same fault with a worse result: an overwritten preset is gone for good. Import with apply also writes the preset first, so on a full disk it fails there. It adds the two messages in 5.3.
- b) No, as an issue of its own. This change is smaller. Until then a full disk can still destroy a preset, and "HTTP 500" stays in those two places.

---

# Reference

## 5. Texts and states

### 5.1 Cause and next step

The first sentence and the advice depend on the cause. *file* is the name, such as `event.json`.

| Cause | First sentence | Advice, before ", then save again." or ", then apply the preset again." |
| --- | --- | --- |
| Disk full, or a quota used up | The disk is full, so *file* could not be written. | Free some space on the server |
| No permission | The app has no permission to write *file*. | Check the permissions of the file and its folder (for a backup: of cfg-backups) |
| Read-only | The folder with *file* is read-only. | Make the folder writable |
| Anything else | *file* could not be written. The container log has the reason. | Fix the cause |

If the backup is what failed, the first sentence is one of these, and the advice is the same ("the folder" is then `cfg-backups`):

- No backup of event.json could be made, because the disk is full.
- No backup of event.json could be made, because the app has no permission to write in cfg-backups.
- No backup of event.json could be made, because the folder cfg-backups is read-only.
- No backup of event.json could be made. The container log has the reason.

If several files fail, the first is named.

### 5.2 Config tabs

| State | Title | Text | Beside Save |
| --- | --- | --- | --- |
| Save fails | Not saved | *First sentence.* Nothing was saved, and the old file is unchanged. / Your changes are still in the form. *Advice*, then save again. | ⚠ Not Saved |
| The same in Advanced JSON or repair | Not saved | "Your text is still in the editor." instead of "Your changes are still in the form." | ⚠ Not Saved |
| The file did not exist before | Not saved | "Nothing was saved." without the second half | ⚠ Not Saved |
| The old file could not be kept. Only if the design cannot rule this out, see UX-1 | Save failed | *First sentence.* The old file could not be put back and may be damaged. / Your changes are still in the form. Keep this tab open. *Advice*, then save again. A copy of the old file is in cfg-backups. | ⚠ Not Saved |
| No answer, or an unexpected error | None | As today: "⚠ *reason*" and the red toast "Save failed: *reason*" | ⚠ *reason* |

**Edits.** The tab that was being saved keeps its edits, its view and its mark as unsaved. Other tabs are not touched. A second Save sends the same edits, and does not ask about "newer settings" unless someone else really changed the file.

### 5.3 Presets

| State | Title | Text |
| --- | --- | --- |
| Apply fails, nothing changed | Preset not applied | Box: *First sentence.* No changes were made. The server was not restarted. / *Advice*, then apply the preset again. |
| The same, with unsaved edits | | Also: "Your unsaved changes in Race Weekend, Assists are still there." |
| The same, after an import | Preset not applied | Box: The preset was imported, but it was not applied. *First sentence.* No changes were made. The server was not restarted. / The preset is in your list. *Advice*, then apply it there. |
| Not taken back | Preset only partly applied | As in 3.3. After an import the box starts with "The preset was imported, but only partly applied." |
| No answer, or an unexpected error | Apply failed | As today, with "Some settings may already have changed" |
| **Q4:** Save Current Race Settings as Preset fails | Preset not saved | *First sentence.* Nothing was saved. / *Advice*, then save again. When it would have replaced one: "Nothing was saved, and the old preset is unchanged." |
| **Q4:** an import fails at saving the preset | The import form, as today | Import failed: *First sentence.* Nothing was saved or applied, and the server was not restarted. *Advice*, then import again. |

In the list of 3.3 every section of the preset has one line, in the order of the tabs: "has the preset's settings", "not changed", or "not known. Check it in its tab."

**Edits after an apply.** Nothing changed: no tab reloads, and all edits stay. Partly applied or no answer: all config tabs reload, as today, so that none can save old values over new ones. The question before the apply has said that the edits would be lost. Preset Name and Display Label keep their text after a failed save, and the import form keeps its file.

### 5.4 Focus, keyboard, screen reader and phone

- The focus is on Close, the only button. Enter, Space and Escape close the dialog. The second click of a double click on Save or Yes does not close it.
- After closing, the focus is on the button that started it: Save, Save Current Race Settings as Preset, or Apply. If a save came through the dialog about newer settings, it is on Save.
- A screen reader hears the title, the cause and "nothing was saved" without searching. The red box is announced, as today. The list in 3.3 says the state in words, not by colour.
- At 760px and below Close is full width and at least 44px high. Nothing scrolls sideways at 320px, also with long preset names. A long dialog scrolls itself.

### 5.5 Logs

| Event | Manager log, after time and user |
| --- | --- |
| Save fails | could not save config — event (disk full) |
| Apply fails | could not apply preset — Spa Race Night (disk full, nothing changed) |
| Not taken back | partly applied preset — Spa Race Night (disk full, changed: event) |
| Q4: preset not saved, also at an import | could not save preset — spa-race-night (disk full) |

The other causes are "no permission", "read-only" and "disk error". The container log gets the full path and the system's own reason, never the content of a file. A failure to write either log never changes the answer to the user.

## 6. Every place where a live settings file is written

| Place | Behaviour |
| --- | --- |
| Save in all seven config tabs, Form and Advanced JSON | 5.2 |
| Save that repairs an unreadable file | 5.2. The damaged file stays as it was, with the user's text in the editor. It is never made worse |
| Save that creates a missing file | 5.2. After a failure the file is still missing |
| Save Anyway in the dialog about newer settings | That dialog closes, then 5.2. All edits stay. The next Save asks again, because the newer settings are still there |
| Save Unconflicted Changes | The same. Nothing was combined or discarded |
| Load Newer Settings, Cancel | They write nothing |
| Apply on a preset's card | 5.3 |
| Import with "Yes, Apply and Restart" or "No, Apply Only" | 5.3. Import Only writes no live file |
| Saving through the older address that scripts and old pages use | The same protection. The answer names the cause. An old open page shows it as "Save failed: *text*" |
| Sign-in and password files | Left alone. They are already replaced as a whole ([first-sign-in-design.md](first-sign-in-design.md)) |
| The game server's own files in `cfg/current`, results and logs | Left alone. The app only reads them |

## 7. What must not change

| # | Behaviour | Source |
| --- | --- | --- |
| R1 | A save that works looks as today: "Saving…", "Saved ✓", the toast, no new question, no delay that can be noticed | `renderEditor()` in `app.js`; `stale-save-ux.md` R1 |
| R2 | An apply and an import that work show the same messages and reload the tabs | `usePreset()` in `presets.js`; `apply-dialog-design.md` |
| R3 | Refused values: nothing is written, the problem list opens, the edits stay | `config-validation-design.md` 5.2 |
| R4 | An apply checks every section before it writes the first, and keeps settings the preset does not hold | `presets_apply()` in `main.py`; `config-validation-design.md` 2 |
| R5 | A refused apply keeps the edits in open tabs. After one with an unknown result the tabs reload. The page tells them apart by the answer's status, below 500 or not, so a new failure must not end up on the wrong side | `usePreset()`; `apply-dialog-design.md` 5.5 and its "Trap" |
| R6 | No restart after a failed apply | `usePreset()`; `apply-dialog-design.md` |
| R7 | The dialog about newer settings opens only when a save would undo something. No save gets in between the check and the write, or into the middle of an apply | `ConfigStore.save()`, `lock`; `stale-save-design.md` 4.2 |
| R8 | Nobody reading through the app sees a half-written file | `read_with_version()` in `config_store.py` |
| R9 | Every write that works leaves one backup of the file before it in `cfg-backups`, with the same name pattern and the old file's date | `_backup()` in `config_store.py`; `stale-save-design.md` 4.2; #36 plans to use the date |
| R10 | Files are UTF-16LE with a BOM and keep their names and layout. UTF-8 files are still read | `write()`, `_decode()` in `config_store.py`; `README.md` |
| R11 | **The game server and other programs can still read and change the files after a save.** Owner, group and permissions stay as they were. A new file is as accessible as today | Today's overwriting in `write()` keeps them. The files are shared with the game's container and, on Unraid, with the network share |
| R12 | **What can be saved today can be saved in future**, also where `cfg`, or one file in it, is a link or is connected into the container on its own | The same |
| R13 | A file the app may not write today is still refused, not replaced by a detour. Someone may have protected it on purpose | The same; seen with a read-only `bop.json` |
| R14 | Repair mode, starting values for a missing file, and Try Again | `config-validation-design.md` 5.3; `missing-settings-ux.md` R9, R17 |
| R15 | A missing setting is not filled in by a save, and Race Rules keep `true` and `false` | `missing-settings-ux.md`; `true_false()` in `config_rules.py` |
| R16 | One "saved config" or "applied preset" line for each success, and none for refused values | `_write_config()`, `presets_apply()`; `stale-save-ux.md` R18 |
| R17 | An import writes no live file unless the user chose to apply. The check before it saves nothing | `preset-import-export-design.md` 5; `_import_preset()` in `main.py` |
| R18 | An overwritten preset keeps its date of creation | `PresetStore.save()` in `preset_store.py` |

## 8. Options considered

| Option | What it is like | What it costs the user | Verdict |
| --- | --- | --- | --- |
| A. Only say it better | Files are written as today. The dialog lists what changed and what is damaged | The user repairs the settings by hand from `cfg-backups`, perhaps on race night with a full disk | No. Honest, but the damage stays |
| **B. All or nothing, with an honest exception** | A failure changes nothing. Only if that is impossible does the app list what changed | A little more free space is needed while saving, so on an almost full disk a save can be refused that would have just fitted today | **Recommended** |
| C. Keep what worked, offer Undo | After a failure: "2 of 3 sections applied", with Undo and Try Again | A decision in a moment of trouble, and Undo has to write to the same full disk | No. Restoring backups in the app is a feature of its own |

## 9. Decisions

| Topic | Decision | Decided by |
| --- | --- | --- |
| Saves of one tab are covered as well as applies | Yes | User |
| Cause in the message, dialog, manager log, presets | Q1 to Q4: a) for each. This adds preset files to the change | User |
| All or nothing, with the exception in 3.3 | Option B | UX. Follows from the issue: "either every section is written or none is" |
| The promise leaves out a power failure during an apply | Said in section 1. Closing the gap needs a check at the app's start, for a gap of milliseconds | UX |
| Unsaved edits after a failed apply that changed nothing | They stay, and the dialog says so. The reason for reloading is gone | UX |
| Partly applied: warn, do not lock Restart Server | The user may need to restart anyway, and another admin's page would not know | UX |
| No Try Again button | The cause has to be removed first, and Save or Apply is one click away | UX |
| Complete backups made just before a failure may stay | They hold what the file still holds and do no harm. Cut-off ones must go | UX |
| Write protection is respected | R13 | UX |

## 10. Requirements for the technical design

| # | Requirement |
| --- | --- |
| UX-1 | After a save that fails at any point, the file has the same content as before, or is still missing. If the design finds a place where this is impossible (see R12), it names it and uses "Save failed" in 5.2 there |
| UX-2 | After an apply that fails at any section, first, middle or last, every live file has the same content as before, and files that were missing are missing. Exception: UX-3 |
| UX-3 | If old files cannot be put back, the app must be able to tell for each section whether it changed, did not change, or is not known. The page shows this as in 3.3 |
| UX-4 | A program that reads a settings file at any moment, also while the app is stopped by force, gets the whole old or the whole new content. Exception: a place named under UX-1 |
| UX-5 | "Nothing was saved" and "No changes were made" appear only if that is certain. Every other failure keeps today's texts |
| UX-6 | The app must be able to tell a full disk, missing permission, a read-only folder and other causes apart, and which file is concerned, backups included. Texts as in 5.1 to 5.3 |
| UX-7 | No answer or log line holds a setting's value or a password. No answer holds a full path |
| UX-8 | After a failed save the edits, the view and the mark as unsaved stay. When the cause is gone, Save works without reloading and without a question about newer settings, unless there are some |
| UX-9 | After a failed apply that changed nothing, edits in all tabs stay and can be saved. After any other failed apply the tabs reload |
| UX-10 | No failed apply is followed by a restart |
| UX-11 | A failure leaves no cut-off backup, and neither a success nor a failure leaves extra files in `cfg` or `presets`. If the app was stopped by force, a leftover is never taken for settings or shown as a preset |
| UX-12 | Owner, group and permissions of a file are the same before and after a save (R11). A test compares them |
| UX-13 | One line in the manager log and the full reason in the container log for each failure, as in 5.5. If a log cannot be written, the answer is the same |
| UX-14 | Q4: UX-1, UX-4 and UX-6 also hold for preset files. After a failed save over a preset, the old one can still be applied |
| UX-15 | Focus, keyboard, screen reader and phone as in 5.4 |

## 11. Out of scope

- **A reply that cannot be read is shown as a success ([#41](https://github.com/Crooked-One/matts-acc-manager/issues/41)).** There the server reports success, here it reports failure. The fix is elsewhere and does not depend on this one.
- **Restoring a backup in the app**, warning about low disk space before a save, and checking the files at the app's start.
- **A restart by someone else in the middle of an apply.** It takes milliseconds, and the server could read some new and some old files. As today.
- **Files that other programs damage.** Repair mode is there for them.
