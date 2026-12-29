# Saving over newer settings: technical design

Status: approved by the user on 2026-12-22. Written against commit `4b7ab18` on 2026-12-22. Covers [#49](https://github.com/Crooked-One/matts-acc-manager/issues/49).

It delivers [stale-save-ux.md](stale-save-ux.md), which is approved and which this document calls "the UX". Texts, buttons, groups and the requirements UX-1 to UX-20 and R1 to R21 are defined there and are not repeated here. Test plan: [stale-save-test-plan.md](stale-save-test-plan.md).

Reviewed: 2026-12-26, trimmed. Sections keep their numbers. The code, the tests and the other sections are in git: `git show 7f73556:docs/stale-save-design.md`.

## 1. Summary

A tab keeps the settings it loaded. A save sends them along with the new ones and the names of the settings that the user changed. The server holds a lock, reads the file and compares, setting by setting:

- Nothing in the file would be undone: it writes, as today.
- Something would be undone: it writes nothing and answers 409 with the settings in three groups. The page shows the dialog. Its answer names the state of the file that the dialog described, and the server carries it out only if the file is still in that state.

What never happens:

- A save from a tab replaces a newer value that the user has not seen.
- A save or an apply of this app gets in between the check and the write.
- A password is sent, shown or logged because of a conflict.
- A new page saves without the check, not even against an older server.

**Out of scope:** the restart question (#52), live or not live (#36), typing lost on a tab change (#42, #50, done since), an expired login (#9), removed nested items (#22, done since), a preset applied in part (#23), unreadable replies in general (#41), text conversion by the form (#46), file names in "Not saved" and in the question about removed settings, and the version number.

## 2. Decisions

| Topic | Decision | Alternative, and why not | Decided by |
| --- | --- | --- | --- |
| How a stale save is detected | The page sends the values it loaded and a version. Equal versions: write. Otherwise the server compares the values | A version alone, as the issue suggests. Any other change would then be a question, or the server would have to send the whole newer file, passwords included, so that the page can compare | Design |
| What the version is | A SHA-256 of the settings, not of the bytes: the order of names and the layout do not matter, `true` is `1`, `2.0` is `2`, `null` is a missing setting. An unreadable file has a hash of its bytes. A missing file has `no file` | Modified time. Copies and network shares keep or round it, and it changes when the settings do not | Design |
| Who decides the groups | The server. It is the only one with all three sides and the lock | The page. It would need the newer passwords | Design |
| Who decides what the user changed | The page. It alone knows what its form filled in (5.3) | The server compares old and new. Every default that the form adds would become "yours" | Design |
| Where the combination is made | On the server, under the lock, from the file it has just compared | The page builds it and saves it. It has no newer passwords, and a second check would be needed | Design |
| The route | A new one, `PUT /api/config/{name}/save`, in which all facts are required | More fields in the old request. A bug that leaves one out, or an older server that ignores them, would save without the check and say "saved ✓" | Design |
| Old pages and scripts | `PUT /api/config/{name}` with `data` works as before | Refuse it. The UX accepts that it saves unchecked | User (UX) |
| How the version reaches the page | A header, `X-Config-Version`, on `GET /api/config/{name}` | In the body. The body is the file, and scripts read it. A header called `ETag` is changed by proxies that compress | Design |
| Lock | One `threading.RLock` in `ConfigStore`. Uvicorn runs one process, and `def` routes run in threads | One lock per file. An apply writes several | Design |
| Two backups in one second | The second is called `event.20261222-131500_02.json` | Microseconds in every name. It changes all names, for a rare case | Design |
| Tab after Save Unconflicted Changes | Read again from the server | The answer holds the settings. That is a second way to fill a tab, and an answer about a conflict that holds passwords | Design |
| Edits that are not saved | Discarded. The dialog says so before. Decided on 2026-12-22, after QA. It costs that an entry list counts as one setting, so all edits to it go, and that the dialog shortens long texts and lists | List them above the settings until they are dismissed. The dialog has already shown both sides, and the user has chosen | User |
| Labels | Lists of fields for the rows of tables and cards, beside `FIELDS`. The forms take their labels from them | A second table of names for the dialog. It would drift apart from the forms | Design |

### Settled with this design

The UX left these open. The user approved them with this design.

| # | Question | Built as | Alternative |
| --- | --- | --- | --- |
| 1 | Text emptied in the form is stored as `""`, not removed. Preview shows it as nothing at all. The UX example shows "League → — [removed]" | "—" in both places, with the tag "removed" in the dialog | — |
| 2 | Preview still counts `1 → true` as a change (R19), and both are "On" | If both values have the same text in the form, both are shown as in the file: "Refuelling Allowed: 1 → true" | "On → On" |
| 3 | A car that was added | One line in the dialog, as in Preview | — |

## 3. Data

**Kept by the page, per tab:** `base` (the settings loaded or last saved), `version`, and `edits` (names of settings changed before the last switch of views). Nothing is stored in the browser.

**Request**, `PUT /api/config/{name}/save`. `data`, `version`, `base` and `changed` are required, although `base` may be `null`:

| Field | Holds |
| --- | --- |
| `data` | The settings to save |
| `version` | From the same read as `base`. The page sends `"unknown"` if it has none, and the server then goes by `base` |
| `base` | The settings loaded. The defaults if the file did not exist, `null` in repair mode |
| `changed` | Names of the settings that the user changed. It decides only the group, never whether the server asks |
| `choice` | Only as an answer: `"unconflicted"` or `"all"` |
| `seen` | Only as an answer: the version that the dialog described |

**Answers:**

| Status | When | Body |
| --- | --- | --- |
| 200 | Written. One backup, one log line | As before, and the new `version` |
| 409 | Asked. Nothing written, no backup, no log line | `detail.message` and `detail.changed`: `state` (`changed`, `deleted`, `unreadable`), `version`, `settings` |
| 422 | Values refused, or the file cannot be checked | As before |

`settings` is a list of `{key, group, now}`. The group is `conflict`, `elsewhere` or `yours`. `now` is the newer value. It is missing if the setting is gone, and always for `yours`. The old and the user's values are not sent, because the page has them.

**Passwords.** In `now`, every value whose name contains "password", at any depth and in any case, is replaced by "changed (not shown)" or "(not shown)". The page does the same with its own values before it draws them. FastAPI's own answer to a request that is not valid repeats the request, so a handler now cuts that out for all routes. The log has only the section name.

What this protects: the screen, screenshots, error reports and logs. What it does not: anyone who is signed in can read all passwords through `GET /api/config/settings`, which the Server tab needs. The version is a hash without a key. Whoever has it and knows every other setting could test guesses for a weak password, but it is sent only to people who are signed in, and it is never logged.

## 4. Backend

### 4.1 Comparing

A setting is one top-level key (UX section 4). For each key, with *old* = `base`, *new* = the file and *mine* = `data`:

| old and new | new and mine | In `changed` | Group |
| --- | --- | --- | --- |
| any | same | any | none: nothing to undo and nothing to add |
| same | differ | yes | `yours` |
| same | differ | no | none: the form filled it in |
| differ | differ | yes, and old and mine differ | `conflict` |
| differ | differ | otherwise | `elsewhere` |

The two groups in the last rows are by definition what writing `data` would undo (UX-6), whatever the page says in `changed`. A missing key is `None`. A file or a `base` that is no object, such as `[]`, counts as having no settings.

### 4.2 Checking, writing and backups

`save()` in one hold of the lock: read, compare, ask or combine, check the values, back up, write.

| The tab loaded | The file now | Result without `choice` |
| --- | --- | --- |
| Any | Same version | Written |
| Settings, or defaults of a missing file | Other settings | Asked if anything would be undone, else written |
| Settings | Missing | Asked, `deleted` |
| Defaults of a missing file | Still missing | Written, no backup |
| Settings | Unreadable | Asked, `unreadable` |
| Unreadable text (repair) | Other text, or missing | Asked |
| Unreadable text (repair) | Readable by now | Written if it holds the same settings as `data`, else asked |

With `choice`, the version of the file must equal `seen`. Otherwise it is asked again, also when the file went back to what the tab had loaded. A file that parses but cannot be sent or compared (`NaN`, a lone surrogate, extreme nesting) counts as unreadable. A file that cannot be opened gives a 422 with a reason (UX-14).

**Everything that writes a live file:** `write()`, used by the old route, `save()` and `write_many()`. Only `presets_apply()` calls `write_many()`; it holds the lock from its first read. An import writes only a preset. No other code writes to `cfg/`. Reads take the lock as well: where a file has to be overwritten in place ([safe-config-writes-design.md](safe-config-writes-design.md) 4.2), a tab that loads at that moment would open in repair mode.

**What the lock cannot do:** it does not stop programs outside the app. One that writes in the few milliseconds between the check and the write is overwritten without a question. Its version is still in the backup unless it wrote after the backup was made.

**Backups.** Names stay as they are, and a name that exists gets `_02`, `_03`. `_` sorts after `.`, so the order by name is still the order by time. Nothing in the app reads the names. #36 plans to find a backup by its modified time, which the copy keeps, and lists the overwritten backup as a weak spot. This removes it.

### 4.3 Routes

**Traps:**

- `base` and the other three must have no default in `ConfigSave`. With one, a page that forgets a field would save unchecked.
- `base: null` means repair mode. For a file that holds `null`, the page must send `{}`.
- Refuse `data` that is nested too deeply before comparing. The comparison is recursive.
- `choice` with a wrong `seen` must ask even if nothing would be undone (UX-5).
- Do not move the combination in front of the lock, and do not check the values before the comparison: the dialog comes first, then the problem list.

## 5. Frontend

### 5.1 Names and values

`SESSION_FIELDS`, `DRIVER_FIELDS`, `ENTRY_FIELDS` and `BOP_FIELDS` hold the label, the hint and the options of each column or field. Until now these existed only inside the code that draws the tables and cards. That code now reads them, so a label has one source. `fieldsOf(file)` gives all settings of a file, and a list in it carries the `fields` of its rows.

`changesIn()` still walks through the lists by position. It returns objects instead of arrays, with the label in the name. `fmtVal()` picks the value text:

| Value | Text |
| --- | --- |
| Missing, `null`, or empty text outside a list | — |
| Tick box, 0, 1, `true`, `false` | Off, On |
| A field with options | The label of the option. A value without one, as in Preview today |
| Text | Beautified, as today. In lists in quotes, with `\"` and `\\` as in JSON |
| Anything else | JSON |

A text of more than 60 characters is cut after 57. `rowTexts()` chooses the texts of a whole row, both sides of a conflict: texts that differ only in white space are quoted, and nothing is cut if two different values would then look alike.

Preview calls `changesIn()` without `same` and `diffRow()` without `words`, so its rows, their order and their tags stay as they are. The dialog compares with `sameSetting()`, for which `true` and `1` are the same.

### 5.2 Loading a tab

`loadConfig()` is split, so that Load Newer Settings can read first and touch the tab only when it has the answer (UX-8): `readConfig()` reads, `showConfig()` fills the tab, `showLoadError()` shows Try Again.

| Read | `data` | `version` | `base` |
| --- | --- | --- | --- |
| Normal, also UTF-8 | The file | Header | The same |
| Missing file | Defaults | `no file`, header | The defaults |
| Unreadable, also above the size limit for repair | `{}` | In the error, beside `text` | `null` |
| Top level not an object | The file | Header | `{}` |
| Failed | No form and no Save | — | — |
| After a save | — | In the answer | What was sent |
| After an apply | Read again | Header | The file |

The values and the version come in one answer, from one read. The request for the problems is a second read and only fills the warning.

### 5.3 What counts as the user's change

`collectForm()` offers a first session and converts values (`"7"` to `7`, and #46). Other missing settings stay missing since #73. So the difference between what was loaded and what is saved is not what the user did. `editsIn()` looks at what the user did instead:

1. Compare the visible view with what it held when both views last agreed. Only settings that differ were touched by the user.
2. If a touched setting is back at its own starting value, it is no change. In the form that is what the untouched form gives (`untouched`), in the text it is what the file has (`base`).
3. At a switch of views, keep the result in `edits` and go on from there.
4. When saving, drop what equals `base`.

| Case | Counts as |
| --- | --- |
| What the form adds or converts, also after a switch to Advanced JSON | Nothing. A normal save still writes them, as today. Save Unconflicted Changes does not |
| Tick box changed, view switched, and changed back | Nothing |
| `sessions` deleted in the text, then filled in again by the form | A change if the value differs from the file. The question about removed settings (R7) has asked about it before |
| Default typed into the text by the user | A change |
| One car of the list | The whole list, with conversions in other rows |

`deleted` and `carried` keep their meaning. `untouched` and `edits` start again whenever the tab agrees with the file: after a load and after a save.

### 5.4 Saving

Order of questions: the browser's checks of the number fields and the text, then the question about what the save removes ([nested-removals-ux.md](nested-removals-ux.md) 5.5), then the request, then the dialog, then the server's problem list. Only one is open at a time, and none brings back an earlier one.

| Answer to the dialog | Steps | If a step fails |
| --- | --- | --- |
| Save Unconflicted Changes | Save, read the file, close, toast, fill the tab | Save: close, message as for any save, the edits stay. Read: the changes are in the file, so the tab shows Try Again, and the toast is the same |
| Load Newer Settings | Read, close, toast, fill the tab | The dialog stays, with the reason |
| Save Anyway | Save, close, go on as after a normal save | Close, message, the edits stay |
| Any 409 | The dialog is filled again, with the extra line | |
| Cancel, Escape | Close | |

- **An edit that the other side had made as well** is in no group, so the dialog does not count it as the user's. If it is the only edit, and a third change replaces it before Load Newer Settings, it goes without a warning. The file had that value until then.
- **An apply in this page while a save is under way** takes the tab out of `loadedData`. If that save is then refused, the tab is put back, so that Cancel keeps the edits.
- **The answer to a good save cannot be read** (R1, #41): it counts as saved, as today. The version is then `unknown`, and the next save goes by `base`.
- **A server without the new route** answers 404. The save fails with a message.

### 5.5 The dialog

`askAboutNewer()` uses `guardDialog()` and the classes of the Apply dialog. `newerTexts()` has the texts of UX 3.1 and 3.4, those that start with ⚠ in the yellow warning style, `newerChanges()` the comparison. The UX does not name these combinations, which follow from its rows:

| Case | Text |
| --- | --- |
| Deleted, nothing edited | "Load Newer Settings shows the default settings in this tab." |
| Unreadable, nothing edited | "Load Newer Settings opens the file's text for repair." |
| Deleted while in repair mode | Title and texts of a deleted file, but the warning that the text is discarded |
| Unreadable because of `NaN` or similar | As unreadable. Load Newer Settings then reports that it failed, as opening the tab does today. Save Anyway works |
| The user's edits all equal the newer values | "You have no unsaved changes." |

In a conflict of one setting, the name stands once with both values. For lists, the user's rows come first. A password shows only its name and "changed (not shown)", without "new" or "removed", which would say whether it was empty.

**Traps:**

- Close the dialog before filling the tab and setting the focus. `close()` gives the focus back to where it was.
- The server's `settings` can lack a setting that is in the page's `changed`, because the newer value is the same. Take "Your Changes" from the server when the state is `changed`, and from the page only when it is `deleted` or `unreadable`.
- Every new text from a file goes through `el()`. `headCells()` writes HTML, which is safe only because the labels are constants.

## 8. Existing issues nearby

- **The browser's message for invalid JSON can quote the text.** Chrome's "Unexpected token …" holds a few characters around the mistake. In Advanced JSON of the Server tab that can be part of a password, in a toast for 3.5 seconds, above the same text in the editor. Not part of the conflict, and not changed.
- A file that holds `null` broke its tab. `readConfig()` now treats it as empty, because Load Newer Settings can lead there.
- A file with `NaN`, a lone surrogate or extreme nesting cannot be opened in a tab ("HTTP 500").
- JavaScript rounds whole numbers above 2^53. A tab that saves such a setting changes it, as today.
