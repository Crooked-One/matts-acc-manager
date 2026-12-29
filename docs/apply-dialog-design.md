# One dialog for Apply and Import: technical design

Status: approved on 2026-12-22. Written against commit `f691135` on 2026-12-22. Covers [#10](https://github.com/Crooked-One/matts-acc-manager/issues/10), [#20](https://github.com/Crooked-One/matts-acc-manager/issues/20) and [#39](https://github.com/Crooked-One/matts-acc-manager/issues/39).

Test plan: [apply-dialog-test-plan.md](apply-dialog-test-plan.md).

Reviewed: 2026-12-26, trimmed. Sections keep their numbers. The code, the tests and the other sections are in git: `git show e825b8d:docs/apply-dialog-design.md`.

## 1. Summary

Apply on a preset's card and Import ask the same question before anything is written:

| Button | Saves the preset (import) | Writes the live config | Restarts the server |
| --- | --- | --- | --- |
| Yes, Apply and Restart | Yes | Yes | Yes |
| No, Apply Only | Yes | Yes | No |
| Import Only (import only) | Yes | No | No |
| Cancel (has the focus) | No | No | No |

While the game server is not running, "Yes, Apply and Restart" is disabled and grey, and a warning says why. The other buttons work as in the table. The new settings then take effect when the server is started.

The dialog warns, only when it is true, that the entry list is replaced, that Server Admin ticks are lost, and that config tabs hold unsaved changes. An import is first checked by the server without being saved, so a bad file is reported before the question.

What never happens:

- Cancel, Escape or closing the dialog at the question writes nothing: no preset, no config, no log line, no restart.
- The server is not restarted after an import or an apply that failed.
- Yes does not start a server that is known to be stopped.
- After an apply that may have written something, an open config tab cannot save its old values over the preset's (#39). Section 5.5 lists two rare gaps that this change left; #49 has since stopped them from undoing an apply.

**Out of scope:** making an apply all or nothing (#23, since done), the restart timeout (#24, since done), showing that saved settings are not live (#36), unreadable replies in general (#41), and other button texts. Section 7 says where they touch this.

## 2. Decisions

| Topic | Decision | Alternative, and why not | Decided by |
| --- | --- | --- | --- |
| Buttons, what they do, focus on Cancel | The table above | | User |
| Check before the import question | A new route, `POST /api/presets/import/check`, that shares its code with the import | A `check` field on the import route. A server that does not know the field would ignore it and save the preset; a missing route fails safely | User (that it is checked), Design (how) |
| Name taken between the check and the save | The save checks again. The import form comes back with "already exists" and the Replace box. Nothing is saved or applied | Trust the check. It would overwrite a preset nobody agreed to replace | Design |
| What is saved | A copy of the file, made for the check and sent again for the save | Send the file from disk twice. It could have changed in between | Design |
| When an apply may have written something (#39) | Any failure except an answer below HTTP 500. The open tabs then reload | Compare each file with what the tab loaded, and reload only if it changed. It keeps edits in more cases, but cannot tell anything while the network is down, and the user has already agreed to lose them | User (reload), Design (rule) |
| Unsaved edits | Each tab can say whether it holds any. The warning names the tabs | Compare each form with the file. `collectForm()` can add or correct values, so untouched tabs would be named too (until #73 it also filled in defaults) | User (warning), Design (how) |
| Which tabs lose their edits | All of them, as today, also those the preset does not touch | Reload only the sections the preset has. Better, but a change of its own | Design |
| Admin ticks | Warn when a driver ticked in the live list is not ticked in the preset's list | Say it for every preset with an entry list. That is wrong for presets saved on this server, which keep their ticks | User (only when it applies), Design (rule) |
| Closing while work is running | Not possible: Escape does nothing until the result is in. A restart that Docker does not answer takes 45 seconds. If the server never answers at all, reloading the page is the way out | Let it close, as today. The user could then type in a tab that is about to reload, which is what breaks #39 | Design |
| Second click of a double click | Presses no button of the dialog, not even Cancel or Close | Guard only the buttons that write. A double click on Import could then cancel it, and one on Yes could close a failure message unread | Design |
| Failures after the question | Stay in the dialog until closed | A toast, as Apply uses today. It disappears after 3.5 seconds | Design |
| Server not running | Yes is disabled, in a different colour, with a warning that says why | Let Yes start it, because Docker's restart does that | User |
| Which states count as not running | Docker answers and says `Running: false`: created, exited, dead, removing. Paused and restarting containers count as running, as in Docker | Go by the status text. A new or unknown word would then need a guess | Design |
| State not known | Yes stays enabled and nothing is said about the server. If the restart then fails, the dialog says so | Disable Yes. A slow or failed status answer does not mean that the server is stopped, and would block a restart that may well work | Design |
| Waiting for the state | 2 seconds at most, then it counts as not known | Wait for the app's own Docker limit for a status request, 15 seconds. Too long for a dialog to open | Design |
| Server stops while the dialog is open | Yes asks for the state again before it writes anything. If the server is not running, nothing is saved, applied or started, and the question comes back with Yes disabled | Apply and skip the restart. That is not what the user chose | Design |
| Preset with no race settings | The dialog says that applying it changes nothing. The buttons still do what they say | Hide Yes. A special case for a rare card | Design |

## 3. How a request flows

**Apply:** click, read the server's state, read the live entry list if the preset has one, question, apply, reload the tabs, restart.

**Import:** choose the file and name, check, read the server's state and the entry list as for Apply, question, save, apply, reload the tabs, restart.

After Yes, the server's state is read once more before the first write.

Each step runs only if the one before it worked. The presets, the config and the activity log are not changed before the question is answered.

## 4. Backend

Both import routes use one function, so the import accepts what the check accepted.

| Request | Result | Status |
| --- | --- | --- |
| Check a good file with a free name | The import's answer; nothing written or logged | 200 |
| Check a name that is taken, without `overwrite` | "A preset named … already exists" | 409 |
| Check a name that is taken, with `overwrite` | `replaced: true`, meaning that it would be replaced; the old preset is unchanged | 200 |
| Check a bad file | The import's message and problem list | 422 |
| Not signed in | | 401 |

The import and apply routes answered as before; #23 added the answers for a file that the disk refuses ([safe-config-writes-design.md](safe-config-writes-design.md) 4.3).

**Trap:** the page treats every answer to an apply below 500 as "nothing was written". `presets_apply` refuses before `store.write_many()`, its first write. After that call, answer below 500 only if it is certain that no file changed ([safe-config-writes-design.md](safe-config-writes-design.md) 4.3).

## 5. Frontend

`unsavedTabs()` is in `app/static/app.js`; the dialog and its steps are in `app/static/presets.js`, where they were moved later. `openApplyQuestion()` and `usePreset()` replace `showImportResult()` and `activatePreset()`.

### 5.1 Knowing which tabs hold unsaved edits

`renderEditor()` already keeps what both views held when they were last in line, but switching views moves that point. So `carried` remembers that a switch carried unsaved changes over. Each editor puts a function in `unsavedIn` that the dialog can ask.

| Tab | Counts as unsaved |
| --- | --- |
| Changed in the form or in Advanced JSON, also when the text is not valid JSON or a number cannot be read | Yes |
| Changed, then switched to the other view | Yes, until it is saved. Also if the user changed it back after switching |
| Only an empty driver row added | No. Saving leaves it out |
| Being saved when the dialog opens | Yes. The save could still fail |
| A save was refused | Yes |
| In repair mode (the file is not valid JSON) | Yes, if the text was changed (since #50, [tab-switch-typing-design.md](tab-switch-typing-design.md)) |
| Never opened, or could not be loaded | No |

### 5.4 What the user is told

The three messages about Yes, No and Import Only are the wording of #10. These change while the server is not running:

| Message | Server running, or state not known | Server not running |
| --- | --- | --- |
| About Yes | ⚠ Selecting Yes will restart the server. Anyone connected will be disconnected and the current session will end. | ⚠ Restarting is disabled because the server is currently not running. |
| About No | Selecting No will apply the settings, but they won't take effect until the server is restarted. | Selecting No will apply the settings. They will take effect when the server is started. |
| Unsaved changes | ⚠ Unsaved changes in *tabs* will be lost if you select Yes or No. Cancel keeps them. | ⚠ Unsaved changes in *tabs* will be lost if you select No. Cancel keeps them. |
| Lost admin ticks, last sentence | To restore them, tick your admins again in the Entry List tab and restart. | To restore them, tick your admins again in the Entry List tab before you start the server. |
| Toast after No | Applied “X” — updated: event, bop. Restart the server to use the new settings. | Applied “X” — updated: event, bop. The new settings take effect when the server is started. |

For an import, the unsaved changes line ends with "Import Only and Cancel keep them." The Import Only message, the entry list warning and all failure messages are the same in both states.

If the server is started elsewhere while the dialog is open, Yes stays disabled and the texts stay as they are. Cancel and open the dialog again to restart, or use the sidebar.

What happens after the answer:

| What happened | Where | Message |
| --- | --- | --- |
| Import Only worked | Toast | Preset “X” imported |
| Applied, no restart | Toast | As in the table above. (Import: "Imported and applied “X”…") |
| Yes, but the server has stopped since the dialog opened | The question again | Nothing was saved, applied or started. Yes is now disabled, with the warning |
| Applied and restarted | Toast | “X” is now active. The server is restarting. |
| The check refused the file | Import form | Import failed: *reason*, with the problem list |
| The save was refused, for example because the name is taken now | Import form | Import failed: *reason*. Nothing was saved or applied. (Refused by the disk, #23: "… Nothing was saved or applied, and the server was not restarted. *Advice*, then import again.") |
| The save got no usable answer | Import form | Import failed: *reason*. The preset may have been saved. Nothing was applied and the server was not restarted. |
| The apply was refused | Dialog "Preset not applied", with the problem list | *The server's explanation, or the reason and "No changes were made."* The server was not restarted. (Import: starts with "The preset was imported, but it was not applied.") After a refusal by the disk (#23), a line below says what to do, and names unsaved changes that are still there |
| The disk refused a file and not all old files could be put back (#23) | Dialog "Preset only partly applied" | *The server's message.* The server was not restarted. (Import: starts with "The preset was imported, but only partly applied.") Below it: each section's state, a warning not to restart yet, and what to do |
| The apply failed and may have written something | Dialog "Apply failed" | Applying the preset failed: *reason*. Some settings may already have changed. Check them in their tabs. The server was not restarted. (Import: "The preset was imported, but applying it failed: …") |
| Applied, but the restart failed or got no answer | Dialog "Restart not confirmed" | The preset was applied, but the restart was not confirmed: *reason*. Check the server status on the Dashboard. (Import: "imported and applied") |
| The login has expired | Login page | The step that met it did nothing. A preset saved a moment earlier stays saved |

Closing the import dialog during the check cancels the import without a message, because nothing was saved.

A damaged preset, or one marked "needs fixing", gets the question too, and then "Preset not applied".

### 5.5 Does the warning cover every edit that a reload drops? (#39)

An earlier attempt in #18 reloaded the tabs after a failed apply and was taken out, because it dropped unsaved typing without a word. Now the dialog has named those tabs and the user has chosen Yes or No.

| Case | Result |
| --- | --- |
| Edits made after the dialog opened | Cannot happen in the same page. The dialog is modal, and cannot be left while the work runs |
| Refused, nothing written (any answer below 500) | No reload. The edits stay, which is better than the warning said |
| Server error, or the connection lost after the files were written | Reload. This is the case #39 is about |
| The request never reached the server, or it failed before writing | Reload, although nothing was written. **The edits are lost for nothing.** The page cannot tell this from the case above. The user was warned, so this is accepted |
| Still offline when a tab is opened again | "Could not load this file" with Try Again, and no Save, so nothing can be overwritten |

So the reasoning holds, with that one cost. Two gaps remained, both older than this change and neither solved by a warning. #49 closed the harm they did: a save now compares what the tab loaded with the file, and asks before it undoes a newer change.

- **Another browser window** keeps its old values after any apply, also a successful one, and could save them over the preset's.
- **Very slow answers.** If a proxy gives up while the server is still writing, or a tab's own load is answered only after the apply, a tab can show values from before the write. A save started just before the apply could also reach the file after it.

### 5.6 Styles

A disabled Yes keeps its place and its size. It is skipped by the Tab key, so the warning is also plain text in the dialog, and `aria-describedby` ties it to the button for screen readers.

The buttons are in the page in the order Yes, No, Import Only, Cancel, so the order on screen and the keyboard order are the same at every width. Do not reorder them with CSS. The 44px height applies to every dialog at phone width.

## 7. Existing issues nearby

Already in the code. Do not fix them as part of this feature.

- **#36:** after "No, Apply Only", nothing but the message says that the settings are not live.
- **#41, done since:** an unreadable answer to the *apply* no longer counts as done. The dialog says "Apply not confirmed", and nothing restarts ([untrue-replies-ux.md](untrue-replies-ux.md) 5.2).
- **#50, done since:** text typed in repair mode was lost as soon as the user left the tab and came back. Now only an apply discards it, after the question has named the tab.
- An expired login sends the page to the login form at the next request that a click asked for, and all unsaved edits are lost.
- The card's preset data is as old as the page. If another window replaced the preset since, the entry list warning can be wrong. Preview has the same limit.
- Docker's restart also starts a container that is stopped ([source](https://github.com/moby/moby/blob/master/daemon/restart.go)). The sidebar's Restart button therefore still starts a stopped server, and so does Yes when the state is not known.
