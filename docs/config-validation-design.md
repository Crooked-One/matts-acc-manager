# Config value checks and unreadable live files: technical design

Status: reviewed with the user on 2026-12-21; every open question is answered (section 8). Written against commit `07ac3bc` (branch `preset-import-export`). Fixes [issue #3](https://github.com/Crooked-One/matts-acc-manager/issues/3).

Test plan: [config-validation-test-plan.md](config-validation-test-plan.md).

Reviewed: 2026-12-26, trimmed. Sections keep their numbers. The code, the other sections, and section 6, whose cases `test_config_rules.py` follows, are in git: `git show bb22f79:docs/config-validation-design.md`.

## 1. Summary

The server checks every config before writing or storing it. Saving a config tab, saving a preset, applying a preset, importing a preset and exporting a preset all use one set of rules, in the new `app/config_rules.py`. If anything is wrong, nothing is written. The answer lists every problem (section, setting, what is expected), and the page shows the list in one dialog. The user's text and form input stay where they were.

A live file that is not valid JSON no longer disappears without a word:

- Its config tab says so, names the line and column, and opens Advanced JSON with the file's actual text and the bad line selected, so the user can repair it.
- Saving a preset, or applying a preset that touches that section, is refused with the same kind of list, and nothing is written. Preview says that the current file cannot be read, instead of showing a misleading comparison.

A live file that reads but holds invalid values (a hand edit) is listed in a warning when its tab opens. The form still works, so the user can fix it.

Saving a whole file also requires the few settings the server cannot start without (section 2). Advanced JSON asks before a save removes settings that are in the current file. If the user agrees and what remains lacks a required setting, the server still refuses with the problem list.

Presets stored before this fix that fail the check are marked "needs fixing" in the list. Apply and Export refuse them with the list.

UTF-8 files without a BOM, as most text editors save them, are read correctly. Today about half of them look corrupt (section 4.2).

**What checking cannot do.** The app never writes a file that is not valid JSON, so a corrupt file always comes from outside the app: a hand edit, another tool, a disk problem. These checks cannot prevent that. What this design guarantees is that the app tells the user, never builds on such a file, and never writes an invalid value itself.

**Out of scope:** limiting track, car model or car group to the app's lists, which are incomplete ([issue #4](https://github.com/Crooked-One/matts-acc-manager/issues/4), fixed separately afterwards; values outside the lists will then warn, never fail). Ranges such as hour 0 to 23 ([issue #5](https://github.com/Crooked-One/matts-acc-manager/issues/5), added later: [value-ranges-design.md](value-ranges-design.md)). Required settings in presets, which hold parts of sections by design.

## 2. Decisions

| Topic | Decision | Decided by |
| --- | --- | --- |
| How strict | The type of every known setting, lists of objects where the game expects them, no `null`, plus rules that always hold: session type is `P`, `Q` or `R`; ports are whole numbers from 1 to 65535; on/off settings are 0, 1, true or false; a race weekend has a practice or qualifying session; server name not empty. Unknown keys pass. Track, car model and car group are not limited to the app's lists. | User |
| Unreadable live file in a config tab | A warning that stays visible names the file, the line and the column. Advanced JSON opens with the file's text and the bad line selected. The form is unavailable until the text is fixed and saved. | User |
| Line highlight | A textarea cannot colour one line, so the line is selected and scrolled into view. The warning keeps the line number, because the selection disappears on the first click. The same selection is used when the user's own text in Advanced JSON fails to parse, where the browser gives a position. | User asked; method is Design |
| Unreadable or invalid live file when saving or applying a preset | All or nothing. Nothing is saved or written. The dialog says "No changes were made" and lists every problem. Apply reads and checks every section before it writes any of them. | User |
| Apply and export | Same check as everywhere else. Presets stored before this fix that hold invalid values, including race-only weekends, are refused by Apply and Export with the list. They can still be previewed and deleted. | User |
| Where the rules live | One table per kind of row in `app/config_rules.py`. `check_types()`, `TEXT_KEYS` and `NUMBER_KEYS` leave `preset_transfer.py`. `ConfigStore.validate()` calls the new check. | Design |
| On/off settings | `FLAG` accepts 0, 1, `true` and `false`, as the forms and the app's defaults write them. Number settings no longer accept `true`. `overrideCarModelForCustomCar` also takes -1. The five `is…` settings of `eventRules` are written as `true` or `false`, because the server reads 1 as off. | Design |
| Answer format | HTTP 422 with `detail = {"message", "problems": [{"section", "setting", "message"}], "count"}`. At most 50 problems are sent; `count` is the total. Errors that are not about values, such as "not a preset file", keep a plain text `detail`. A disk refusal (#23) and a save over newer settings (#49) have objects of their own. | Design |
| A preset whose live section cannot be read | Saving a preset refuses only for sections a preset can hold. A corrupt `configuration.json` does not block saving a preset. | Design |
| Values the game cannot read | NaN, Infinity and text that cannot be encoded as UTF-16 are refused anywhere in a section, including unknown keys. | Design |
| Nesting | A section may be nested as deeply as an imported file allows (31 levels counting the section), so that every saved value can be exported and imported again. | Design |
| Files without a BOM | Read as UTF-16LE when the second byte is 0, otherwise as UTF-8. Applies to live files, `cfg/current/` and presets, which all use `_decode()`. | User (review) |
| Removing settings in Advanced JSON | The page lists the top-level settings that the save would remove from the current file and asks before it saves. The server then checks the whole file, required settings included, so agreeing cannot produce a file the server cannot start with. | User (review) |
| Required settings | Only for a whole file (`ConfigStore.validate()`, so tab saves and Apply's merged result). Network: `udpPort`, `tcpPort`, `maxConnections`. Server: `serverName`. Race Weekend: `track`, and `sessions` with at least one session. The other files have none. Presets never need them. | User (review) |
| Old presets that fail the check | Marked "⚠ needs fixing" with the number of problems on their card. Apply and Export stay and refuse with the list; Preview and Delete work. | User (review) |
| Race-only weekends | Refused. No official Kunos text was found; forum users and hosting providers report that the server does not start without a practice or qualifying session, and the app's help text already says so. The message explains why and how to fix it (section 5.2). | User (review) |
| Invalid values in a live file that reads | Its tab lists them in a warning when it opens, from `GET /api/config/{name}/problems`. The form stays usable. | User (review) |
| Ranges | Later, in [issue #5](https://github.com/Crooked-One/matts-acc-manager/issues/5), now done. They are new kinds in `ROWS`; no caller changes. | User (review) |
| Issue #4 | Separate, after this fix. Once the lists are complete, a value outside them warns and never fails. | User (review) |
| Preview with an unreadable live section | That section says that the current file cannot be read ("Current <tab label>: <the error>"), instead of listing every value as new. | Design (review) |
| Import, then "Yes, Apply and Restart" | A refused apply shows the problem list in the dialog and says that no changes were made and the server was not restarted. | Design (review) |

## 3. Data

Nothing new is stored. Files are written only after every check has passed, as before with a backup in `cfg-backups/`.

`GET /api/config/{name}` for an unreadable file now returns the file's decoded text, so that the page can show it for repair. The same request already returns the file's values, passwords included, when it can be read, so no new data leaves the server. Text over 1 MB is not sent.

## 4. Backend

### 4.2 `app/config_store.py`

`read()` raises `ConfigUnreadable` for a file that is not valid JSON, instead of a bare `JSONDecodeError` that became a 500. `write()` raises `ConfigProblems`. `write_many()` checks every section before it writes the first, and since #23 writes all files or none. `validate()` uses `check_file()`, so required settings count for every whole-file write.

`_decode()` no longer guesses UTF-16 for every file without a BOM. Today a UTF-8 file of even length that does not start with `{"` (for example `{` and a newline, as editors write it) decodes as UTF-16 into garbled text. Every config starts with an ASCII character, so in UTF-16LE its second byte is 0, and in UTF-8 it never is. Invalid bytes still become U+FFFD, as before.

### 4.3 `app/preset_transfer.py`

The type tables and the nesting limit move to `config_rules.py`. Import and export use `check_all()`, so a file that exports always imports. Before this, a live value nested 33 to 900 levels deep could be saved, stored in a preset and exported, and the file was then refused on import.

### 4.4 `app/preset_store.py`

`save()` refuses a section that the page could not read (the `_error` marker from `read_all_present()`) instead of leaving it out, and checks what it keeps. Only sections a preset can hold count, so a corrupt `configuration.json` does not block saving a preset.

`list()` counts the problems of each stored preset, so the page can mark the ones that Apply and Export will refuse. Like `file`, `problems` is added only by `list()` and is never written or exported.

### 4.6 API contract

| Request | Result | Status |
| --- | --- | --- |
| `PUT /api/config/{name}/save` (the page, #49) or `PUT /api/config/{name}`, invalid values or a required setting missing | Nothing written, problem list | 422 |
| `GET /api/config/{name}/problems` (new) | `{problems, count}` for the live file as it is; an unreadable file is one problem. Also lists `eventRules` settings that hold 1, which the server reads as off | 200 |
| `GET /api/presets` | A stored preset that fails the check has `problems`, its number of problems | 200 |
| `GET /api/config/{name}`, file is not valid JSON | `detail = {message, unreadable: {line, column, text, version}}`; `text` is `null` over 1 MB | 422 (was 500) |
| `POST /api/presets`, a preset section unreadable or invalid | Nothing saved, problem list | 422 (was 200 without the section) |
| `POST /api/presets/{name}/apply`, preset invalid | Nothing written, problem list | 422 (was 200) |
| same, a live section unreadable, not an object, or invalid after the merge | Nothing written, problem list | 422 (was 500 after earlier sections were written) |
| `GET /api/presets/{name}/export`, preset invalid | Problem list | 422 (was 200) |
| `POST /api/presets/import`, invalid values | Nothing saved, problem list | 422, detail was one line of text |
| Any of these, valid | As today | 200 |

A problem is `{"section": "event", "setting": "Session 2 › sessionType", "message": "must be P, Q or R"}`. `setting` is `""` when the problem is the whole section, for example "bop.json is not valid JSON: Expecting value (line 1, column 1)".

**Traps:**

- `bool` is a subclass of `int` in Python, and `True in (0, 1)` is true. `_ok()` relies on the second fact for flags and rules out the first for numbers and ports.
- `ConfigProblems` and `ConfigUnreadable` are subclasses of `ValueError`, so each handler must catch them before its `except ValueError`. Otherwise the answer is a single line of text and the list is lost.
- `json.JSONDecodeError` also counts lines in text that `_decode()` has already stripped of its BOM. The page receives that same text, so the line numbers match.
- The check dumps with the same settings as the writers (`indent=2`, UTF-16), so that a value the check passes can always be written. The depth check runs first, so the dump never recurses far.
- Apply checks the preset alone first, so that a bad preset is reported as the preset's fault and not as a problem with the live files.
- Required settings belong to `check_file()`, never to `check()`. Presets hold parts of sections (`track-only` holds only `event.track`), so putting them in `check()` would refuse almost every preset. Apply checks them on the merged result, through `store.validate()`.
- `_decode()` is shared by live files, `cfg/current/` and presets. A UTF-16LE file without a BOM still reads, because its second byte is 0.

## 5. Frontend

All in `app/static/app.js` and, for the Presets tab, `app/static/presets.js`, plus a few lines in `styles.css`. All text from the server or from files is shown with `el()` or `textContent`.

### 5.1 `api()` and export errors

When `detail` is an object, the error's message is `detail.message`, and the error also carries `problems`, `count`, `unreadable`, `changed` (#49) and `disk` (#23). When `detail` is a list (FastAPI's own validation errors), the message is "The request was not valid". `exportPreset()` reads errors with its own `fetch`, so both use one helper, `apiError()`.

### 5.2 The problems dialog

`showProblems(title, err, footer)` opens a modal `<dialog class="import-dialog problems-dialog">`:

- heading `title`; then `err.message`;
- a list with one line per problem: the section's tab label in bold (`sectionLabel()`, or `configLabel()` on a config tab), then `— <setting>: <message>`, or `: <message>` when `setting` is empty;
- "…and N more" when `count` is larger than the list;
- `footer` in muted text, if given;
- one **Close** button, which has focus. Escape also closes. The dialog removes itself when closed.

`problemList(problems, count)` builds the list on its own, so the import dialog can show it in its error area. The list scrolls past about 50 vh.

| Where | Title | Footer |
| --- | --- | --- |
| Config tab, Save (form) | Not saved | Your changes are still in the form. |
| Config tab, Save (Advanced JSON) | Not saved | Your text is still in the editor. |
| Presets, Save | Preset not saved | Open the tabs named to fix them. |
| Presets, Apply (inside the Apply dialog) | Preset not applied | (none; the message says no changes were made) |
| Presets, Export | Preset not exported | (none) |
| Import dialog | the list goes under the existing error line | (none) |

An error without `problems` is shown as today: toast or error line. A disk refusal (#23) and newer settings (#49) have dialogs of their own.

On the config tab, the state text next to Save becomes "⚠ Not Saved" and nothing else changes: `loadedData` keeps the last saved values, the editor and the form keep the user's input.

The problem messages come from the server and are written to stand alone. The race-only one reads: "Race Weekend — sessions: has only race sessions. The ACC server does not start a race weekend without a practice or qualifying session. Add one; it can be 1 minute long". A missing required setting reads "Network — maxConnections: is missing. The server needs this setting, so it cannot be removed".

**Removing settings from Advanced JSON.** In the Save handler, after `JSON.parse()` succeeds: take the current values, `loadedData[name] || saved`, and list the top-level keys they have and the new object lacks. If there are any, a dialog asks, since [issue #22](https://github.com/Crooked-One/matts-acc-manager/issues/22) one of the app and not the browser's `confirm()`. It also names sessions, cars, drivers and BoP entries that go ([nested-removals-ux.md](nested-removals-ux.md) 5.1):

> **Save Network?** ⚠ Saving removes from this file: 3 settings: maxConnections, registerToLobby, lanDiscovery

Cancel leaves the editor as it is and sends nothing. Save sends the save, and the server still checks the whole file, so removing a required setting ends in the "Not saved" dialog. Show at most 10 names, then "and N more". Skip the question when the new value is not an object (the server refuses it anyway), and in repair mode, where there are no current values. A form save asks only about settings that were removed in the text and then carried over by switching to Form ([issue #43](https://github.com/Crooked-One/matts-acc-manager/issues/43)). It does not ask about a setting emptied in the form. The same dialog names settings that were deleted in the text and that the form filled in again with another value than the file has ("Saving resets what you deleted in Advanced JSON").

```js
/* Top-level keys of `before` that `after` no longer has. */
function removedKeys(before, after) {
  if (!before || typeof before !== "object" || !after || typeof after !== "object" || Array.isArray(after)) return [];
  return Object.keys(before).filter((k) => !(k in after));
}
```

**Invalid values in a file that reads.** `readConfig()`, which `loadConfig()` uses, also requests `GET /api/config/{name}/problems`, at the same time as the values (`Promise.all`); a failure of that second request is ignored. When `count` is above 0, `renderEditor()` puts a warning box (`role="alert"`, class `repair-warning`) above the mode buttons: "This file has settings the server may not accept. Fix them and save:" followed by `problemList()`. The form works as usual. The box stays until the tab is reloaded; a successful save reloads the tab with `loadConfig()` so that the box goes away.

### 5.3 A config tab whose file cannot be read

`readConfig()` catches an error with `unreadable`, and `renderEditor()` then opens in repair mode:

- A warning box (`role="alert"`, class `repair-warning`) sits above the editor and stays until the tab is reloaded: "<message>. Fix the text below and save. Saving keeps a copy of the current file in cfg-backups." When `text` is `null`: "<message>. The file is too large to show here. Saving replaces it; a copy is kept in cfg-backups."
- Advanced JSON is shown with `text`. The Form button is disabled, with the title "Fix the JSON first".
- After the editor is in the page and visible, `selectLine(ta, line)` selects the bad line and scrolls it into view.
- `loadedData[name]` is `null`. Opening the tab again reads the file again, unless the text was changed: then it stays (since #50, [tab-switch-typing-design.md](tab-switch-typing-design.md)).
- After a successful save, the tab reloads with `loadConfig()`, which shows the normal form.

On Save in Advanced JSON, or on switching to Form (issue #43), when the user's own text does not parse, the toast stays as it is, and if the browser's message contains `line N column M` (Chrome, Firefox) or `position N`, `selectLine()` selects that line. Safari gives no position, so only the toast shows.

```js
/* Select one line (from 1) of a textarea and scroll to it. The textarea must be visible. */
function selectLine(ta, line) {
  const lines = ta.value.split("\n");
  const n = Math.min(Math.max(line, 1), lines.length);
  const start = lines.slice(0, n - 1).reduce((sum, l) => sum + l.length + 1, 0);
  ta.focus();
  ta.setSelectionRange(start, start + lines[n - 1].length);
  const lh = parseFloat(getComputedStyle(ta).lineHeight) || 18;
  ta.scrollTop = Math.max(0, (n - 1) * lh - ta.clientHeight / 3);
}

/* The line a JSON.parse error points at, or null when the browser does not say. */
function jsonErrorLine(text, message) {
  let m = /line (\d+) column \d+/.exec(message);
  if (m) return Number(m[1]);
  m = /position (\d+)/.exec(message);
  return m ? text.slice(0, Number(m[1])).split("\n").length : null;
}
```

### 5.4 Presets tab

- **Save:** a 422 with `problems` opens the dialog. The name and label fields keep their text.
- **Apply:** the same, inside the Apply dialog. `reloadConfigTabs()` runs on success, and after an answer of 500 or more or none at all, when files may have changed (#23). Otherwise nothing changed.
- **Export:** the same, through `apiError()`.
- **Import:** `showError()` and the error line show `problemList()` under the message when there are problems. The dialog stays open, so the user can pick another file.
- **Import, then "Yes, Apply and Restart":** `usePreset()` returns the error, not only a sentence. The dialog says "The preset was imported, but it was not applied.", then the server's message and "The server was not restarted.", with `problemList()` under it when the error has `problems`. Only an answer of 500 or more, or none at all, says "Some settings may already have changed" (or lists what changed), because a disk error can still leave some files new (#23).
- **Cards of presets that fail the check:** when `p.problems` is set, the card's meta line ends with "⚠ needs fixing (N problems)" in the warning colour, with the title "Apply and Export will list the problems. Delete the preset, or save it again from corrected settings." Apply and Export stay, so a click shows the list. Preview and Delete work as before.
- **Preview:** for a section whose current value has `_error`, the preview shows "Current <tab label>: <the error>. Applying this preset will be refused until the file is fixed." instead of the comparison for that section, and does not count it as changes.

**Traps:**

- `renderEditor()` starts with `body.innerHTML = ""`, so the repair warning must be added inside `renderEditor()`.
- `setSelectionRange()` and `focus()` do nothing on a hidden textarea. Call `selectLine()` after `jsonWrap` is shown and in the page.
- The textarea turns `\r\n` into `\n`, which keeps line numbers. A file with only `\r` line endings would select the wrong line; the warning still gives the right numbers.
- `count` can be larger than the list. Do not count the list items.
- `renderEditor(name, tabId, { data, version, unreadable, problems }, after)`: both warning boxes are built inside it, after `body.innerHTML = ""`. Only one of the two can be set, because a file that cannot be read has no values to check.
- `removedKeys()` must compare with the values the tab last loaded or saved (`loadedData[name]`), not with the form's `data` alone: after a switch from Advanced JSON to Form, `data` holds the unsaved text.
- An apply writes all files or none, so `usePreset()` calls `reloadConfigTabs()` only after success or after an answer that leaves open what changed (#23).

### 5.5 Styles

`.repair-warning` uses the warning colour from `.dialog-warning` with a border and padding. `.problem-list` has `max-height: 50vh; overflow: auto`, and `overflow-wrap: anywhere` for long values. `.needs-fixing` on a preset card's meta text uses the same warning colour. In repair mode the disabled Form button is dimmed (`.repair-warning ~ .row button:disabled`).

## 7. Existing issues nearby

Already in the code. Do not fix them as part of this change.

- **Names without letters or digits** (see section 10 of the preset import/export design).
- **Removing a nested item in Advanced JSON**, done since (#22): a save asks before sessions, cars, drivers or BoP entries go (section 5.2). A setting deleted inside an item that stays is still not asked about.

Two issues that were listed here are now part of this design: files without a BOM (section 4.2) and Advanced JSON dropping settings (sections 2 and 5.2).

## 8. Review answers (2026-12-21)

Every question from the first draft was answered by the user; the decisions table (section 2) has the result.

1. **BOM-less UTF-8:** included (section 4.2).
2. **Advanced JSON dropping settings:** the page asks before removing settings, and the server requires the few settings the game needs on every whole-file save. Agreeing to remove one of those still ends in the problem list, because the value check alone would not notice a missing setting.
3. **Invalid old presets:** marked "needs fixing" in the list; Apply and Export still refuse them.
4. **Race-only weekends:** refused, with a message that explains why and how to fix it. No official Kunos text was found; community reports and hosting providers agree.
5. **Ranges:** later, in [issue #5](https://github.com/Crooked-One/matts-acc-manager/issues/5).
6. **Issue #4:** separate, after this fix. Values outside the completed lists will warn, never fail.

The review also found three paths the first draft missed, now covered: a config tab whose file reads but holds invalid values (section 5.2), Preview with an unreadable live section, and the import dialog's "Yes, Apply and Restart" (section 5.4).
