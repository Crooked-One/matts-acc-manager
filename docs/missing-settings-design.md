# Settings missing from a file: technical design

Status: approved by the user on 2026-12-23. Written against commit `334b2bb` on 2026-12-23. Covers [#73](https://github.com/Crooked-One/matts-acc-manager/issues/73).

Specification: [missing-settings-ux.md](missing-settings-ux.md), approved. UX-1 to UX-15 and R1 to R18 below are its numbers. The test plan is written with the build, as `missing-settings-test-plan.md`.

Reviewed: 2026-12-26, trimmed. Sections keep their numbers. The code, the tests and the other sections are in git: `git show 7a57c00:docs/missing-settings-design.md`.

## 1. Summary

A setting that is missing from a config file stays missing until the user gives it a value. Three things in `app/static/app.js` change:

1. **Showing.** An on/off setting that the file does not have is a list with On, Off and "(not set)" instead of an empty tick box. One new function, `toggleField()`, makes both.
2. **Explaining.** `buildForm()` puts the line about "(not set)" above the form when a list outside rows says it.
3. **Saving.** `collectForm()` leaves a setting out when its list says "(not set)", its text field is empty, or its table has no rows, unless the file has the setting.

**The server does not change** (section 4). The other changes are one line of CSS and one entry in the README.

**Out of scope:** what the game server uses for a missing setting, the app's starting values for missing files, rows in lists, and issues 72, 38, 29, 46 and 60.

## 2. Decisions

| Topic | Decision | Alternative, and why not | Decided by |
| --- | --- | --- | --- |
| Look, texts, scope | As in the specification | | User |
| Where the change is made | In the page only | A server that drops settings missing from `base`: it cannot tell an Off that the user chose from one that the form filled in | Design |
| One function for the list and the tick box | `toggleField()`, also for Force Entry List, which has a copy of that code today | A branch in both places: label and hint could differ (UX-12) | Design |
| How `collectForm()` knows what is missing | From the data that the form was built from, plus `base`, the file as last loaded or saved. `renderEditor()` already keeps both | A list of missing settings kept beside them: a third record to update after every save and switch | Design |
| `dflt` in `FIELDS` | Removed. It is the assumed value that must no longer be shown or written | Keep it unused | Design |
| An empty text or list that was typed in Advanced JSON, such as `"password": ""` | Kept, because the user wrote it | Leave it out, as for a field emptied in the form: the switch to the form would drop what the user typed | Design |
| Sessions deleted in Advanced JSON | As today: the form offers one practice session, and the question says "resets". Only this list can still lead to that word | Say "removes": untrue, because a session is written | Design, from section 8 of the specification ("left alone") |

## 3. How a setting is treated

"Has" means that the value is there and not `null`.

| Setting outside rows | The form was built from data that has it | From data that does not have it |
| --- | --- | --- |
| On/off | Tick box, always written | List. On or Off is written, "(not set)" is left out |
| Text, field not empty | Written | Written |
| Text, field empty | Written as empty if the file has the setting, or if the data itself holds `""`. Otherwise left out | Left out |
| `entries` of the entry list and Balance of Performance, no rows | Written as `[]` by the same rule, with `[]` for `""` | Left out |
| Number, other lists | No change: empty or "(not set)" is left out | The same |
| `sessions` | No change | No change: one practice session is offered and written |

The data and the file differ only after a switch from Advanced JSON to the form. Example: the file has no password. The user types one in the form, changes something in Advanced JSON, returns and empties the field. The form's data has the password, the file does not, so it is left out.

**After a save from the form** the form is not built again, unless the tab is loaded again (for example when it showed a warning, or the server corrected a value). So the list stays a list and the line stays. The setting is in the file now, and "(not set)" removes it with the next save. Emptying a text field after that save writes an empty text, because the file has the setting.

**A missing file** gets the starting values, which have every on/off setting outside rows, so there is no list. Settings that they lack, such as Meta Data, are not added as empty when the file is created.

**Why untouched settings are never "changes":** the check for unsaved changes and `editsIn()` compare what `collectForm()` gives with what it gave before anyone touched the form. A missing setting is in neither.

**Why the question before a save now tells the truth:** a setting deleted in Advanced JSON is no longer filled in by the form, so it is in the group "removes" by the existing code. This holds also when the setting was off: today there is no question then, because the form writes the same value back.

## 4. Backend

No change. `ConfigStore.save()` writes the settings that it is sent, and `compare()` and `combine()` already treat a missing setting as a value of its own: they report it as added or removed, and take it out when the user removed it. `true_false()` changes only settings that are there. `check_file()` requires no on/off setting. For a missing Server Name it answers "is missing" instead of "must not be empty".

The page still sends `changed`, because the form can still differ from the file without the user: a first session, and numbers that were stored as text.

## 5. Frontend

**The list** is an ordinary `pickList()`: "(not set)" comes last because the missing value is in none of its options. It has the class `field`, so size, focus and the phone layout are those of the other lists. Its name for a screen reader is `aria-label`, without the text of the hint.

**The line** is tied with `aria-describedby` to each list that says "(not set)" when the form is built. That happens on loading, on a return from Advanced JSON with changes, and after a save from Advanced JSON, while the form is hidden.

**Traps**

- `toggleValue()` must return `undefined` for "(not set)" before anything turns it into a number or a boolean: `Number(undefined)` is written as `null`, and `Boolean(undefined)` is the bug again.
- `base` must be updated before `formValues()` runs after a save. `savedAs()` does so already.
- A list inside a row has `data-role`, not `data-key`. This is how the line ignores rows, so do not give row fields a `data-key`.
- A wrong value such as `2` or `"yes"` is not missing. It keeps its tick box, so that the save check names it.
- Force Entry List keeps the id `forceEntryList`.

### Release notes

For whoever publishes the next version. This change does not bump it.

> **Settings that are missing from a config file are no longer written as off.** The form shows them as "(not set)", and a save leaves them out until you choose a value. Earlier versions wrote them when the tab was saved, most of them as off, and the app cannot tell those from the ones you chose. After updating, check Register to Lobby and LAN Discovery (Network), Refuelling Allowed (Race Rules), and Dump Leaderboards, Short Formation Lap and Broadcast Driver Swaps (Server).

## 7. Existing issues nearby

Not part of this change.

- A missing Track is a list that says "(not set)", so the line appears, as specified. But the server needs a track, and a save without one is refused. The yellow warning above the form says so.
- After a switch between the views that carried a change over, the tab counts as having unsaved changes even if the user then undoes the change. This is so for every field today.
- An `entries` list that is removed as a whole is named `entries` in the dialog about newer settings, because it has no label.
