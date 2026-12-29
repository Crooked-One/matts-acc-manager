# Saved settings that are not live: user experience

Status: **approved by the user on 2026-12-29**, with one change that is made here: a password reads "Changed (not shown)". Written against commit `7c6158b`. Covers [#36](https://github.com/Crooked-One/matts-acc-manager/issues/36) and [#52](https://github.com/Crooked-One/matts-acc-manager/issues/52).

Reviewed: 2026-12-29, against the code and the running test copy.

**In short:** a save never asks about a restart. It says "Saved. Goes live when the server restarts." with a button beside it. The server status and the number of changes that are not live stand together in one block, on every tab. Message and block lead to the same dialog, which lists the changes and offers two ways out: restart, or go back to the running settings.

Sections 1 to 5 are for the decision and take about five minutes. The rest is reference.

## 1. The problem

The game server reads its settings when it starts. The app changes the files, so from the first save until the next restart the files say one thing and the server does another. Nothing in the app shows it.

Tried on the test copy: Max Car Slots changed from 17 to 30 and saved, with the server running. The tab said "Saved ✓", a pop-up said "settings saved", and the sidebar still said only "server running". The one hint is the tooltip of Restart Server, which a phone does not show.

When it happens, most common first:

1. **After every save while the server runs.** This is the normal way to use the app.
2. **After "No, Apply Only"** for a preset. A pop-up says it for 3.5 seconds, then nothing does.
3. **Someone else saved**, or you did yesterday. Whoever opens the app now cannot see it, and their restart makes those changes live too.
4. **A file edited outside the app.** Rare.

**The promise:** the app says when saved and running settings differ, and which ones. It says that they match only when it knows. Nothing restarts the server without a click that says so.

## 2. Today and in future

| Situation | Today | In future |
| --- | --- | --- |
| You save one tab while the server runs | "Saved ✓" | "Saved. Goes live when the server restarts." and **Review and Restart** beside it. The status block says "1 Change Not Live" |
| You edit three tabs, then want them live | Three saves, then you must think of Restart Server | Three saves without a question, then one restart for all three |
| You save while the server is stopped | "Saved ✓" | "Saved. Loads when the server starts." |
| You change a value back to what the server runs with | "Saved ✓" | "Saved ✓", and the change leaves the count without a restart |
| You select Restart Server while changes wait | It restarts at once | The dialog shows what goes live and how many drivers are disconnected |
| You select Restart Server and nothing waits | It restarts at once | The same |
| You want to undo what you saved since the start | Remember the old values, or find files in `cfg-backups` | **Restore Running Settings**, for all sections or one. No restart |
| The app cannot reach Docker | "Saved ✓" | "Saved. Takes effect the next time the server starts." The status block says "Can't Compare Settings" |

## 3. What the user sees

The mock-up shows every state at desktop width and at 375 px, and the header also at 320 px.

### 3.1 The status block (changed in this version)

The server status and the settings line are one block with two lines, on desktop and phone. While changes wait, the whole block is the button that opens the list.

```
Desktop, at the bottom of the sidebar     Phone, at the top of the page
+--------------------------+              +--------------------------------------+
| o Server Running         |              | ACC  Matt's ACC     [Restart Server] |
| o 3 Changes Not Live   > |              |      Manager                         |
+--------------------------+              | +----------------------------------+ |
[      Restart Server      ]              | | o Server Running                 | |
                                          | | o 3 Changes Not Live           > | |
                                          | +----------------------------------+ |
                                          | Dashboard  Server *  Network  Race.. |
                                          +--------------------------------------+
```

| You asked for | What changed |
| --- | --- |
| Title case | All short status texts, also today's: "Server Running", "Server Stopped", "3 Changes Not Live" (6.1). Sentences stay sentences |
| The lines line up | Both lines are built alike, so their dots start at one place and their texts at another, in every state. The wide gap was not only in the mock-up: the app has it today, because two rules each add 7 px after the dot |
| One unit on the phone | The status no longer sits beside the title. Both lines are in one block of the full width, and nothing can wrap between them |

The other arrangement tried for the phone was both lines side by side in one row. It is 10 px lower, but it does not fit: at 375 px "Server Stopped" with "Saved Settings Load on Start" wraps, and at 320 px so does "Server Running" with "128 Changes Not Live". The layout would jump between states.

**What it costs:** the phone header is 187 px high instead of 141 px today. In return the title has room again, and at 320 px the status no longer lies over the app's name, as it does today. Restart Server stays where it is.

### 3.2 A save and the dialog

After a save, on the Server tab:

```
| Server            * |   Max Car Slots
| Race Weekend      * |   [30              ]
| ...                 |
|---------------------|   [Save]  Saved. Goes live when the    [Review and Restart]
|  (status block)     |           server restarts.
|  [Restart Server]   |
                          * = amber dot
```

The one dialog. The status block, Review and Restart, Restart Server and the Dashboard's Restart all open it while changes wait:

```
+--------------------------------------------------------------+
| CHANGES NOT LIVE YET                                         |
| The server is still using the settings it started with.      |
| Restart it to use the saved ones, or put the running         |
| settings back.                                               |
| +----------------------------------------------------------+ |
| | Setting            Running          Saved                | |
| | SERVER                                [Restore Section]  | |
| | Max Car Slots      24               30                   | |
| | Join Password      Changed (not shown)                   | |
| | RACE WEEKEND                          [Restore Section]  | |
| | Track              Monza            Spa                  | |
| +----------------------------------------------------------+ |
| ⚠ Selecting Restart and Apply will restart the server. The 2 |
| connected drivers will be disconnected and the current       |
| session will end.                                            |
|     [Restart and Apply]  [Restore Running Settings]  [Close] |
+--------------------------------------------------------------+
```

**One idea, not two.** The save message, the block and the dots only tell. The dialog is the one place where something is done. So a save leads through no more dialogs than today: "Not saved", the question about removed settings, "Save not confirmed" and the disk failures stay as they are, and nothing opens after them.

## 4. Approaches

| Approach | What it costs the user | Verdict |
| --- | --- | --- |
| **A. Tell after every save, offer the restart without blocking** | A restart after one edit takes three clicks: Save, Review and Restart, Restart and Apply. A user can still ignore the message, but the line stays | **Chosen by the user** |
| B. Ask at every save while the server runs, as #52 suggests: Yes, Save and Restart / No, Save Only / Cancel | One click less for a single edit. For three tabs, three dialogs, each with a button that disconnects everyone. After the question about removed settings or before "Not saved" it is a second dialog in a row | Rejected. It asks at the wrong moment: most saves are one step of several |
| C. A second button beside Save: Save and Restart | No question on a plain save. But a button that disconnects drivers sits beside Save on every tab, all the time, and it still needs a question of its own | Rejected. It can be added later if A proves too slow |

A preset still asks before it applies. That is a different moment: a preset is a complete set of settings and one deliberate step.

**A smaller first step** would be the save messages and a short restart question behind the button, without a list. It gives most of what #52 asks for and depends on none of #36's open checks. It leaves out the count, the dots, the list, changes made by others or outside the app, a reminder after a reload, and going back to the running settings. If the checks show that the app cannot compare, approach A falls back to just this (6.3, last dialog).

## 5. The four questions, answered by the user on 2026-12-29

| Question | Answer | Rejected |
| --- | --- | --- |
| Q1. What happens after a save? | A message and a button, no question | A question at every save while the server runs; a second button, Save and Restart |
| Q2. Does Restart and Apply ask once more? | No. The dialog already shows the changes, the number of drivers and what the restart ends, and Close has the focus | A second question after the list, as #36 had it |
| Q3. Is all of it built at once? | Yes, after #36's three checks on the test server. They decide how much the app can tell | The smaller first step of section 4 now, the rest later |
| Q4. May this change keep the server status fresh on every tab? | Yes, never more than 15 seconds old while the page is on screen. [#48](https://github.com/Crooked-One/matts-acc-manager/issues/48) can be closed with it | No. The line would soon have to say "Checking Settings…" away from the Dashboard |

The status block in 3.1 was approved after these answers.

**Departures from #36's agreed design.** Two follow from the answers: one dialog instead of a list and a second question (Q2), and a button beside the save message (Q1). The others, D3 to D10, are in section 9. Everything else in the agreed design is kept.

---

# Reference

## 6. Texts and states

### 6.1 The status block

First line, the server status:

| State | Light | Text | Today |
| --- | --- | --- | --- |
| Not known yet | Grey | Checking… | checking…, without a light |
| Running | Green | Server Running | server running |
| Any other state of the container | Red | Server Stopped | server stopped |
| Docker not reachable, no container, or signed out | Amber | Status Unknown | status unknown |
| No answer from the app | Amber | Status Unavailable | ⚠ status unavailable, without a light |

Second line, the settings. This document calls it "the line":

| State | Light | Text | The block is a button |
| --- | --- | --- | --- |
| Page opened, or just restarted, until the first answer | Grey | Checking Settings… | No |
| Running, everything matches | Green | Saved Settings Are Live | No |
| Running, changes waiting | Amber, and the text too | 1 Change Not Live / 3 Changes Not Live | Yes, opens the dialog |
| Stopped | Grey | Saved Settings Load on Start | No |
| Cannot compare | Grey | Can't Compare Settings | Yes, says why |

- **Look:** a dark box with a thin border, as wide as the tab names above it, and Restart Server equally wide below it. As a button it has an arrow at the right. With changes waiting the border is amber.
- **Alignment:** both lights start at the same place, and both texts too, in every state and whether or not the block is a button. That is why every state has a light. If a wider font makes a text wrap, its second line starts under the first, not under the light.
- **Size:** the text is a little smaller on desktop than today, 12 px instead of 12.5 px, so that the longest one fits on one line. The block is 54 px high in every state, so nothing jumps.

**Short status texts on the Dashboard** follow the same rule, because they say the same thing and are drawn from the same answer:

| Place | Texts |
| --- | --- |
| Game container | "*container*: **Running**", and Docker's other words in the same way, such as Exited or Paused. "Checking…", "Status Unknown". The container's name and error messages stay as they are |
| Under Clients Online | Live, Checking, Unknown, Server Not Running, "Setup Needed, See Connected Drivers" |

Left alone, because they are not a server status: "can be minutes behind", "auto-refresh", "healthy", "3 warnings", "loading…", the texts under the other cards, and sentences such as "The server is not running." They could be tidied separately.

- **"Cannot compare"** covers: Docker not reachable, no container, no answer from the app, signed out, a container that is paused or that Docker is restarting, or a running server whose starting values cannot be told.
- **Green needs all seven files.** If one cannot be compared and no other has changes, the line is grey. If others have changes, it is amber with their number, and the dialog names the one that cannot be compared.
- **What counts:** each setting is one change. Entry List, Balance of Performance and the sessions count as one each. So does a section whose previous values are unknown, and a file that is new, deleted or not valid JSON.
- **What is a difference:** values, not dates, layout or the order of names. A missing setting and an empty (`null`) one are the same. `1` and `true` are the same, **except in Race Rules**, where the server reads `1` as off.
- **Status and line come from the same answer.** The second line is never green or amber under "Server Stopped", "Status Unknown" or "Status Unavailable".

**Tab dots.** An amber dot at the right of a config tab's name, with the tooltip "Changes Not Live" and the same words for screen readers. Only while the server runs and that section has changes. The dot does not mean unsaved edits.

### 6.2 Beside Save

| After | Text | Button |
| --- | --- | --- |
| Saved, server running, this tab differs from the running settings or cannot be compared | Saved. Goes live when the server restarts. | Review and Restart |
| Saved, server running, nothing in this tab differs | Saved ✓ (fades, as today) | |
| Saved, server stopped | Saved. Loads when the server starts. | |
| Saved, state not known, paused or restarting | Saved. Takes effect the next time the server starts. | |
| Save Unconflicted Changes with conflicts, server running | ⚠ Partly Saved. What was saved goes live when the server restarts. | Review and Restart |
| The same, otherwise | ⚠ Partly Saved, as today | |
| Refused values, disk failure, newer settings | ⚠ Not Saved, as today | |
| Reply not readable | ⚠ Save Not Confirmed, as today | |
| No answer | ⚠ *reason*, as today | |

- The new texts do not fade. They go when the user edits the tab, and when they stop being true: after a restart, a stop or a restore, whoever did it.
- "Saving…" stays until the text can be right, 2 seconds longer at most. After that the text for "not known" is used. Meanwhile the tab is not locked.
- Save Anyway and Save Unconflicted Changes without conflicts count as a normal save. The toast "Your changes were added to the newer settings" stays.
- **The toast "settings saved" stays**, because dropping it is [#113](https://github.com/Crooked-One/matts-acc-manager/issues/113). The message beside Save says everything without it, so #113 can be done before or after. Until then, on a small phone, the toast can cover Review and Restart for 3.5 seconds.
- **A save that loads the tab again** (repair, a warning, a corrected value) shows no text beside Save today (#59, #106). Until those are fixed, only the line and the dot tell.

### 6.3 The dialog

Title "Changes Not Live Yet", the first text and the table as in section 3. Sections are in the order of the tabs.

| Case | Text |
| --- | --- |
| Drivers online | ⚠ Selecting Restart and Apply will restart the server. The 2 connected drivers will be disconnected and the current session will end. ("The 1 connected driver") |
| Nobody online | Nobody is connected. Selecting Restart and Apply will restart the server and end the current session. |
| Number not known | ⚠ Selecting Restart and Apply will restart the server. Anyone connected will be disconnected and the current session will end. |
| Unsaved edits | ⚠ Unsaved changes in *tabs* are not included. Save them first if they should go live. |
| Section edited outside, no previous values | Edited outside the app. Previous values unknown, so this section can't be restored. |
| Section that cannot be compared | The app cannot tell whether this section changed. |
| File is new since the start | This file did not exist when the server started, so there is nothing to restore. |
| File was deleted since | *file*.json was deleted since the server started. |
| File not valid JSON | ⚠ *file*.json is not valid JSON. The server may replace it with defaults when it starts. Repair it in *tab*, or restore this section. (Without the last half if it cannot be restored) |

- The number of drivers is the one under Clients Online. If it is older than 15 seconds, it counts as not known.
- **Names and values** follow `stale-save-ux.md` 3.3: the form's labels, On and Off, the texts of the lists, rows as "Entry 2 › Driver 1 › Nationality", at most 50 rows per section and then "…and 12 more". The list scrolls in its own frame, so the warning and the buttons stay in view.
- **A password** is one row: "Changed (not shown)", with a capital, in the list and in the question before a restore. No value, no length, not whether it is empty.
- **Running** means what the server read at its start. The server can use something else, for example 30 slots at most when public, a random track, or a central entry list.
- Restore Section is missing where a section cannot be restored. Restore Running Settings is missing when none can.

**Restart and Apply.** The app checks again that the server runs and that the list is still true. Then "Restarting…" with all buttons off, until Docker answers, 45 seconds at most.

| Result | What the user sees |
| --- | --- |
| Worked | The dialog closes. Toast: "The server is restarting with the saved settings." The line says "Checking Settings…", then what is true |
| Docker refused or did not answer | Title "Restart not confirmed". Box: "The restart was not confirmed: *reason*." Text: "Your settings are saved. Check the server status on the Dashboard before you try again." |
| Reply not readable | The same, with "The server's reply could not be read" as the reason, and: "Another restart disconnects anyone connected." |
| The settings changed since the list opened | The list comes back, with a first line: "⚠ The settings changed while this list was open. Nothing was restarted or restored. Check the list again." |
| The server stopped meanwhile | Title "Server not running". "The server stopped while this list was open. Nothing was restarted. Your saved settings load when it starts." |

**Restore.** Restore Section and Restore Running Settings ask first, in the same dialog:

- Title "Restore *tab*?" or "Restore Running Settings?". "These saved settings go back to what the server is running with. The server is not restarted."
- The table, with the columns Setting, Saved, Back To.
- With unsaved edits in a tab that is restored: "⚠ Unsaved changes in *tabs* will be lost."
- With sections that stay: "Not restored: *tabs*. Their previous values are unknown."
- "A copy of the saved file is kept in cfg-backups." ("Copies of the saved files are")
- Buttons Restore and Cancel. Cancel and Escape go back to the list.

| Result | What the user sees |
| --- | --- |
| Worked, other changes still wait | The list, without the restored sections, and "Running settings restored: Server" above the buttons |
| Worked, nothing waits any more | The dialog closes. Toast: "Running settings restored: Server, Race Weekend" |
| The disk refused, nothing changed | "Not restored". Box: "*First sentence.* No changes were made." Text: "*Advice*, then restore again." Sentences and advice as in `safe-config-writes-ux.md` 5.1 |
| The disk refused and not all could be put back | "Only partly restored", with the state of each section, "⚠ Do not restart the server yet. It would start with a mix of old and new settings." and "*Advice*, then restore again. The old files are in cfg-backups." |
| Reply not readable | "Restore not confirmed". "The server's reply could not be read, so it is not known whether the running settings were restored." "Open the list again to check. If a change is still there, it was not restored." |
| Changed or stopped meanwhile | As for Restart and Apply |

Only the restored tabs load again. All others keep their edits. After an unknown or partial result, all sections that were to be restored load again. The Manager log gets one line: "restored running settings — settings, event".

**Settings can't be compared**, opened by the grey line, or by Review and Restart in the last case:

| Reason | Text | Buttons |
| --- | --- | --- |
| Docker | ACC Manager cannot reach the game container, so it does not know which settings the server is using. The reason is on the Dashboard under Game container. / Your saved settings are used the next time the server starts. | Close |
| Paused, or being restarted by Docker | The game container is *paused*, so the app cannot tell which settings the server is using. / Your saved settings are used the next time the server starts. | Close |
| Signed out, or no answer from the app | ACC Manager does not answer, or you are signed out, so the settings cannot be compared. | Close |
| The server runs, starting values not known | The app cannot tell which settings the server started with, so it cannot list what changed. A restart makes all saved settings live. / the text about drivers | Restart and Apply, Close |

### 6.4 Focus, keyboard, screen reader and phone

- After a save the focus is on Save, as today. Tab leads to Review and Restart. The text beside Save is announced; today nothing is.
- The dialog opens at its top with the focus on Close, so an accidental Enter changes nothing. Tab order: the list, its Restore Section buttons, Restart and Apply, Restore Running Settings, Close. In the question before a restore the focus is on Cancel.
- Escape is Close, or Cancel in the question. It does nothing while work is running. The second click of a double click presses nothing.
- After closing, the focus is on what opened the dialog. If that is gone, it is on Restart Server; after a restart or restore from the save message, on Save.
- Restore Section is read with its tab, "Restore Section: Server". The table has real column headings. Light and dot always have words. The block is not announced when it changes by itself.
- The block is read as one, for example "Server Running, 3 Changes Not Live". If it changes while it has the focus, the focus stays on it. If it is then no longer a button, the focus goes to Restart Server.
- **At 760px and below** the header has three rows: title and Restart Server, the block at full width, the tabs. The two lines of the block are always below each other. The block is 54px high, so it is easy to tap as a whole. Nothing overlaps at 375 and 320px, also with the longest texts. The header scrolls away as today, and the save message stays with Save.
- The Tab key reaches the tabs, the block, then Restart Server. On a phone that differs from the order on screen, as it does today.
- In the dialog, names stand above "Running 24" and "Saved 30". Buttons at the bottom are stacked. All buttons are at least 44px high. The dialog and the header do not make the page scroll sideways at 320px.

## 7. Every place where it can come up

| Place | Behaviour |
| --- | --- |
| All seven config tabs, Form and Advanced JSON | The same messages, line and dots |
| Repair of a broken file | While broken it counts as one change, if it was fine at the start. A good save there counts like any other. Restore Section is a second way to repair it |
| File that was already broken when the server started | No running values. Counts only if it changed since. Restart still warns (D8) |
| Question about removed settings, dialog about newer settings, "Not saved" | Unchanged, and before the save. The new message comes only after a save that worked |
| Save not confirmed | Unchanged. The line reads the file, so it may show that the save worked |
| Apply and Import, "Yes" | Unchanged. It also makes other waiting changes live, as today. The line follows |
| Apply and Import, "No" or a failure | Dialogs and toasts unchanged. The line and dots show the result |
| Import Only, saving, exporting or deleting a preset, Preview | Left alone. They do not change the live files |
| Restore | 6.3 |
| Restart Server, Restart on the Dashboard | Changes wait, or a file is not valid JSON: the dialog. Otherwise at once, as today, also when the settings cannot be compared or the app needs more than 2 seconds to find out |
| Start | Left alone. The saved settings load, and nobody is connected |
| Stop | Left alone. Afterwards there are no running settings to go back to. #36 does not ask for a warning, and the files are in `cfg-backups` |
| Restart or stop outside the app, crash | Line, dots and messages follow within 15 seconds |
| Edit outside the app | The same. Previous values unknown, if the app cannot be sure |
| Several windows, several admins | Every window shows the same count within 15 seconds. The dialog lists all changes, whoever made them, but not who |
| Dashboard | The line is there too. Its cards can still show the previous run after a restart ([#68](https://github.com/Crooked-One/matts-acc-manager/issues/68)), and then contradict a green line. #68 is the best next step |
| Results, Account, sign-in pages | The first two only have the line. The others are left alone |

### What depends on #36's open checks

| Check on a real server | What depends on it | If the app cannot tell |
| --- | --- | --- |
| 1. Does ACC rewrite its files at the start? | Count, dots and list. Otherwise every restart could end in a false "not live" | "Can't Compare Settings" |
| 2. When does it write `cfg/current/`, and what? | Only a second source. Assists is never there, as seen on a real server | Nothing changes |
| 3. Do the file times agree with Docker's clock? | Changes made shortly before or after a start | Never green. Not live, or cannot compare |

These do not depend on the checks: the save message, Review and Restart, the number of drivers, and the restart itself.

## 8. What must not change

| # | Behaviour | Source |
| --- | --- | --- |
| R1 | A normal save asks nothing new, shows "Saving…", and keeps its toast | `savedAs()` in `app.js`; `stale-save-ux.md` R1. Its "Saved ✓" changes as in 6.2 |
| R2 | "Saved ✓" fades and goes after an edit. Warnings stay | `buttonNote()`, `editedSinceSave` |
| R3 | The tab is locked only while the save runs. Then the focus is on Save | `lock` in `renderEditor()`; `stale-save-ux.md` R5 |
| R4 | Several saves in a row work, in both views | `stale-save-ux.md` R2, R3 |
| R5 | A save that would undo newer changes opens its dialog, with all its choices and texts | `askAboutNewer()`; `stale-save-ux.md` 3 |
| R6 | The question before settings are removed comes once per save | `asked`, `agreed`; `stale-save-ux.md` R7 |
| R7 | A save that failed or is not confirmed never says "Saved" | `saveFailed()`; `untrue-replies-ux.md`; `stale-save-ux.md` UX-17 |
| R8 | Disk failures name the cause, and edits stay | `safe-config-writes-ux.md` 5.2 |
| R9 | Apply and Import: same buttons, texts, order and focus. Yes is off when the server is stopped | `openApplyQuestion()`; `apply-dialog-design.md` 2, 5.4 |
| R10 | No restart after a failed or unconfirmed apply | `usePreset()`; `untrue-replies-ux.md` R8 |
| R11 | With nothing waiting, Restart Server and Restart work at once. Start and Stop always do | Click handler in `app.js`; #36 |
| R12 | A failed Docker action shows Docker's reason. An unreadable reply says "not confirmed" | `dockerAction()`; `untrue-replies-ux.md` R6, 5.2 |
| R13 | Restart Server still starts a stopped server | `apply-dialog-design.md` 7 |
| R14 | Which status is shown when, with paused or restarting shown as stopped, and the reason for a Docker problem under Game container. **Changed on purpose:** title case, and a light in every state (6.1) | `drawDockerStatus()`; `WHO_TEXTS`; `connected-drivers-ux.md` 5.1, R4 |
| R15 | On the Dashboard, status, Connected drivers and Clients Online come from one answer, and none older than 15 seconds is shown | `askWho()`; `connected-drivers-ux.md` |
| R16 | A request that no click asked for never sends the page to the sign-in | `stay` in `api()`; `connected-drivers-ux.md` 5.1 |
| R17 | Typed text survives a tab switch, also in repair, and is not replaced by a late load | `awaited`; `tab-switch-typing-design.md` |
| R18 | Only what was announced is discarded. The questions name the tabs with unsaved edits | `unsavedTabs()`; `apply-dialog-design.md` 5.1 |
| R19 | Every write leaves one backup with the old file's date, and none is overwritten | `_backup()` in `config_store.py`; `safe-config-writes-ux.md` R9 |
| R20 | Writes are all or none, and other programs can still read the files | `safe_files.py`; `safe-config-writes-ux.md` R7, R8, R11 |
| R21 | A missing setting stays missing. Race Rules keep `true` and `false` | `missing-settings-ux.md`; `true_false()` |
| R22 | No password in a dialog, message or log | `withoutPasswords()`; `stale-save-ux.md` 6 |
| R23 | Preview and the newer-settings dialog show the same names, values and rows | `changesIn()`; `stale-save-ux.md` R19, 3.3 |
| R24 | File and user text is shown as text, never as HTML | `el()`; `CLAUDE.md` |
| R25 | The last button cancels or closes and has the focus. A double click presses nothing | `apply-dialog-design.md` 2, 5.6 |
| R26 | One Manager log line for each save, apply or restart, and none for a look at the list | `main.py`; `stale-save-ux.md` R18 |
| R27 | On a phone, Restart Server is at the top right beside the title and the tabs scroll sideways below. In a short window the tab names scroll and the sidebar's bottom stays in view. **Changed on purpose:** the status leaves the title row and gets one of its own | The phone layout and `#nav` in `styles.css` |

**Older documents and checks that quote the old status texts**, for the Tests stage:

| File | Where |
| --- | --- |
| `docs/connected-drivers-test-plan.md` | A7, A11, B2, B4, B7, B8, E9. Checks that go through `RUNNING`, `UNKNOWN`, `LIVE`, `CHECKING` and `NEEDS_SETUP` follow the fixture |
| `docs/qa_fixtures/connected_drivers.js` | Those constants, and `lines()`, which reads `#docker-status` and `#sidebar-docker-status` |
| `docs/connected-drivers-design.md` | The text about paused containers and the table of the two lines after it |
| `docs/connected-drivers-ux.md` | 3.2, 3.3, 5.1, R4 |

## 9. Decisions

| Topic | Decision | Decided by |
| --- | --- | --- |
| #36 and #52 together, restart question settled here | Yes | User |
| Line, dots, save messages, dialog with Restart and Restore, phone | As agreed in #36, except D1 to D10 | User, in #36 |
| What a save does | Q1 | User |
| Restart and Apply without a second question | Q2 | User |
| All at once, checks first | Q3 | User |
| Status kept fresh on every tab | Q4 | User |
| Title case for the server status and the settings line | Yes, also for today's texts | User |
| Both lines start at the same place on desktop | Yes | User |
| On a phone, status and changes stay together | Yes | User |
| One block with two lines, under the title | 3.1. Side by side does not fit in every state | UX |
| The whole block is the button | One tap target of 54 px. A second row of 44 px for the changes alone would make the header higher still | UX |
| A light in every state, "Status Unavailable" without ⚠ | Otherwise the texts could not line up | UX |
| Game container and Clients Online in title case too | They stand beside the block on the Dashboard and say the same | UX |
| D3 to D10 | As in the table below | UX, approved by the user |
| A password in the new dialogs | "Changed (not shown)", with a capital. Preview and the dialog about newer settings keep today's "changed (not shown)" | User, for the new dialogs |
| 15 seconds | The app's limit for who is online. One rule for all live facts | UX |
| Restart when it cannot compare | At once, as today. A question with nothing to show would be a new hurdle | UX |
| Paused or restarting container | "Cannot compare". The rare case is not worth a rule of its own, and [#119](https://github.com/Crooked-One/matts-acc-manager/issues/119) is open | UX |
| Table instead of the crossed-out "old → new" of Preview | As #36. The running value is still in use, so it must not look crossed out | UX |
| Restore puts back exactly what the server started with | Also values that a save would refuse. The server runs with them, and the tab shows its usual warning | UX |
| A file that is not valid JSON | Warn, do not block | #36, and `safe-config-writes-ux.md` 9 |

### Departures from #36's agreed design

| # | Agreed | Proposed | Why |
| --- | --- | --- | --- |
| D1 | Restart and Apply asks first. Restart Server and Restart show that confirmation | The dialog with the list is the confirmation, for all of them (Q2) | One dialog instead of two |
| D2 | The save message is only text | Review and Restart stands beside it | #52's offer, without a question |
| D3 | "Saved." if nothing differs | "Saved ✓", fading, as today | #111 settled that text since |
| D4 | Four states of the line | A fifth, "Checking Settings…" | On opening the page and after a restart the app does not know yet |
| D5 | Only the line with changes is a button | "Can't Compare Settings" is one too, and says why | It can stay for good without Docker, and a dead end explains nothing |
| D6 | Two save messages, for running and stopped | A third for "not known", and one for a partly saved tab | Neither of the two would be true |
| D7 | Entry List and Balance of Performance count as one change each | Also the sessions of Race Weekend | "A list counts as one setting" since #49 |
| D8 | Restart opens the dialog when changes wait | Also when a saved file is not valid JSON | #36 asks for a warning there, and this is the place for it |
| D9 | The line sits under the server status, and only the line is a button | Status and line are one block, and all of it is the button | They belong together (user), and one large button is easier to tap |
| D10 | Texts in lower case, such as "saved settings are live" | Title case | The user's rule |

Everything else in the agreed design is kept, including the table with Running and Saved, and the question before a restore.

## 10. Requirements for the technical design

| # | Requirement |
| --- | --- |
| UX-1 | For each of the seven files the app can tell one of: same as at the server's last start; different, with the old values; different, old values unknown; cannot tell. It never presents a guess as the first or second |
| UX-2 | "Saved Settings Are Live" appears only if the server runs, all seven are the same, and the answer is at most 15 seconds old |
| UX-3 | A change made so close to the start that it is unclear whether the server read it is never shown as live |
| UX-4 | Differences and the count follow 6.1, also `1` and `true` in Race Rules. A value changed back is no difference |
| UX-5 | Status, line and dots come from one answer and never contradict each other, on every tab |
| UX-6 | They are right at once after a save, apply, restore, start, stop or restart in this page, and within 15 seconds after any other change while the page is on screen. A page that comes back on screen shows no older answer |
| UX-7 | Each result of a save has the text and button of 6.2. A new text goes as soon as it is untrue |
| UX-8 | A save opens no dialog that it does not open today |
| UX-9 | While changes wait, all four ways open the same dialog. No request to restart is sent before Restart and Apply |
| UX-10 | With nothing waiting and all files valid, or when it cannot be told within 2 seconds, Restart Server and Restart send the request at once |
| UX-11 | The dialog lists every difference in all seven files, up to the row limit, with the names and values of `stale-save-ux.md` 3.3 |
| UX-12 | No password value leaves the server for the line, the list or a restore, also not in an error or a log. The page learns only that it changed |
| UX-13 | The number of drivers is at most 15 seconds old, or the text for "not known" is used |
| UX-14 | Restart and Restore act only on the state that the list showed. Otherwise nothing is done and the list comes back |
| UX-15 | Restart and Apply never starts a server that is known to be stopped |
| UX-16 | After a restore, the file holds exactly the settings that the server started with. The replaced file is in `cfg-backups`. The server is not touched |
| UX-17 | A restore of several sections changes all or none, with the exception and texts of `safe-config-writes-ux.md` |
| UX-18 | A restore reloads only the tabs it restored, and names their unsaved edits before |
| UX-19 | Unknown previous values are reported and cannot be restored, by the page or by a request |
| UX-20 | An unreadable reply to a restart or restore is reported as not confirmed |
| UX-21 | Restart warns about each saved file that is not valid JSON, also if nothing else waits |
| UX-22 | Focus, keyboard, screen reader and phone as in 6.4 |
| UX-23 | Looking changes nothing: no write, no backup, no log line. The regular checks do not slow down the Dashboard, and never lead to the sign-in page |
| UX-24 | Everything in section 8 still holds, except what R14 and R27 name as changed on purpose |
| UX-25 | The status texts are exactly those of 6.1, in title case, in the sidebar, under Game container and under Clients Online. No old lower-case text is left in any state |
| UX-26 | In every state of the block, the left edges of both lights are equal, and so are those of both texts, to within half a pixel. The same distances apply whether or not the block is a button |
| UX-27 | At 760px and below, both lines are in one block of the header's full width, the second directly below the first, with nothing between them |
| UX-28 | At 375 and 320px, with "Status Unavailable", "Saved Settings Load on Start" and "128 Changes Not Live", no text is cut, nothing overlaps the app's name or Restart Server, and the page does not scroll sideways |
| UX-29 | As a button, the block is at least 44px high. Restart Server stays in the first row of the phone header |

## 11. Out of scope

- Restoring single settings, applying changes without a restart, restoring older backups, and who made a change.
- A restart question before Restart Server or Stop when nothing waits, also with drivers online.
- Changes to the Apply and Import dialogs.
- A warning about unsaved edits when Restart Server is selected and nothing waits.

Neighbours, not fixed here:

| Issue | Where it touches this |
| --- | --- |
| #9 | A login that expires before Save still loses the edits |
| #24 | A restart may take 45 seconds, and the dialog waits that long. After that it says "not confirmed", and the line shows later whether it worked |
| #30, #68 | The Dashboard can show the old log and the previous run beside a correct line |
| #48 | Settled by UX-6 (Q4) |
| #59, #106 | No text beside Save after a save that loads the tab again (6.2). Worth doing first or together |
| #60 | Untouched. The dialog about newer settings stays as it is |
| #113 | The toast (6.2) |
| #119 | The Apply dialog still treats a paused container as running |
| #122 | A lost reply still says that the save failed, while the line can show the change |
| #123 | A double click on Restart Server sends one request if the dialog opens. With nothing waiting it is as today |
