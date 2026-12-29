# Entry list settings the form drops: technical design

Status: approved by the user. Written against commit `5c64444` on 2026-12-22. Solves [issue #16](https://github.com/Crooked-One/matts-acc-manager/issues/16), with the scope added in its comment, and [issue #27](https://github.com/Crooked-One/matts-acc-manager/issues/27). The user added import/export.

Test plan: [entry-list-settings-test-plan.md](entry-list-settings-test-plan.md), written with the build.

Reviewed: 2026-12-26, trimmed. Sections keep their numbers. The code, the tests and the other sections are in git: `git show 77eeed4:docs/entry-list-settings-design.md`.

## 1. Summary

- Saving Entry List, Balance of Performance or Race Weekend changes only the fields the user changed. Everything else in a row stays: unknown keys, settings without a field, and names of a driver without a first name.
- Each car gets **Override Driver Info** and **Override Custom Car Model**. Each driver gets **Nationality**.
- A driver without a Steam ID is kept, with a yellow warning triangle at the left of the row.
- `overrideCarModelForCustomCar: -1` is accepted wherever config is checked (#27).
- Presets already carry all of this through save, export, import and apply. The preset preview now says which setting of which row changes.

**Worth knowing: whether the real game accepts -1 is not confirmed.** The handbook names only 0 and 1. The user knows this and approved accepting -1, because entry lists in use hold it (section 3.1). Without that, this change would make a list with -1 impossible to save in the form: today the form deletes the -1 without a word, and from now on it keeps it.

**Out of scope:** #8, #17, #18, #20, #22, #29, #35 and #36. Section 7 says how #22 and #29 touch this; #8, #17, #18, #20 and #22 are fixed since.

## 2. Decisions

| Topic | Decision | Decided by |
| --- | --- | --- |
| Hidden settings | Kept as they are, and the three known ones get fields | User |
| Nationality | A list per driver with codes 0 to 84, and a tip that the Kunos handbook does not have the setting. Any other code is kept as a custom value | User |
| Driver without a Steam ID | Kept. A yellow triangle with an exclamation point at the left of the row, with a tooltip. It never blocks a save | User |
| -1 for `overrideCarModelForCustomCar` | Accepted. Only for this setting; the other on/off settings stay 0, 1, `true` or `false` | User (#27) |
| Import and export | Must carry the new fields | User |

**Proposed by the design, approved by the user:**

| Topic | Decision |
| --- | --- |
| Override Driver Info | A tick box, off for new cars. While it is off, a line above the drivers says that names and category are not used. It is never ticked automatically. Existing lists keep what they hold; earlier form saves wrote 0, and nobody can tell who wanted that |
| Override Custom Car Model | A list with On, Off and Default (On). A tick box could not show -1 or a missing value |
| What a save writes | Only fields the user changed. Two exceptions: `null` in a field the form shows, and a number stored as text or the reverse, are corrected as today (section 3.3) |
| Clearing a name | Removes the setting. Today it writes `""` |
| New driver with some names empty | The empty names are left out. Today they are written as `""` |
| Existing driver with all fields cleared | Kept, with the triangle. Only ✕ removes an existing driver. Today clearing the Steam ID removes it |
| Missing session hour, duration or multiplier | The field is empty and says "not set", like the lists. Today it shows 17, 20 or 1 and writes that |
| `true` in Server Admin and Force Entry List | Shown as ticked. Today it is shown as off |
| Preview of lists | One line per changed setting, at most 50 per section |
| Nationality in exports | Included. Exports already hold names and Steam IDs, and already hold a nationality if the file has one. The Export tooltip and the README now say so |

## 3. Data

### 3.1 The three settings

| Setting | Meaning | When missing | Source |
| --- | --- | --- | --- |
| `overrideDriverInfo` (car) | 1: the entry list's names and category replace the player's. 0: the player's own are used | The handbook gives no default. accd uses 0 | Handbook VI; accd |
| `overrideCarModelForCustomCar` (car) | Only with `customCar`. 1: the car model of the custom car file is used. 0: only team name and appearance are, and the driver picks the car | **1**, stated as the default | Handbook VI |
| `nationality` (driver) | Country code. Effect in the game not confirmed | accd uses 0 | **Not in the handbook**, which says that undocumented fields "aren't supported or implemented yet". accweb offers it; public files hold it |

- **Handbook:** Kunos *ACC Server Admin Handbook* 1.10.2, a hosting company's [copy](https://cdn.g-portal.com/ServerAdminHandbook_v8.pdf).
- **accd:** [a third-party rewrite of the server](https://github.com/renaudallard/assettocorsa_competizione_server), `accd/entrylist.c` at `260e43a`. Second-hand. Its comments say that the game stores "0 < value" for `overrideCarModelForCustomCar`, so that -1 would act as 0. Not tested, so the form does not say it.
- **accweb:** [another server manager](https://github.com/assetto-corsa-web/accweb) at `c4e4f37`.
- **Public files:** seven entry lists on GitHub, some of them copies of each other. Six hold country codes; in two from what looks like an Argentine league, 25 of 38 drivers have 14, Argentina. The seventh holds -1 for every driver. Three hold -1 for `overrideCarModelForCustomCar`.

Nothing was tried on a real ACC server.

### 3.2 Nationality codes

The codes are `NationalityEnum` in Kunos's broadcasting SDK, read in public copies because the SDK itself comes with the game:

| Source | Codes |
| --- | --- |
| [Race-Element](https://github.com/RiddleTime/Race-Element) `Race_Element.Broadcast/BroadcastingEnums.cs` at `1d1408e` | 0-84 |
| [Simulator-Controller](https://github.com/SeriousOldMan/Simulator-Controller) `ksBroadcastingNetwork/BroadcastingEnums.cs` at `cd16073` | 0-84 |
| [pyACCSharedMemory](https://github.com/TinyPedal/pyACCSharedMemory) `acc_enum.py` at `07704ea` | 0-84 |
| [ACC_broadcasting](https://github.com/nicholasxuu/ACC_broadcasting) at `667db17`, [ACCBroadcastingTool-Modified](https://github.com/framf0rt/ACCBroadcastingTool-Modified) at `94d23ef` | 0-77, older |
| accweb `public/src/data/nationalities.js` | 0-84, plus 85, 86 and 88 |

No two of them give a code to different countries. They probably share one origin, so agreement is not independent proof. accweb alone has 85 Malta, 86 England and 88 Morocco; these are left out and show as custom values. Names differ only in form: accweb has "-- Other --" for 0, "Macao" for 61.

The complete list, 85 codes, is `NATIONALITIES` in section 5.3. "Any" is first, the rest is in alphabetical order. `Chinese Taipei` (81) and `Taiwan` (74) are both in the SDK.

### 3.3 What a form save writes

An *existing* row came from the file when the form was built. A *new* row was added in the form.

| Field of an existing row | Shown | Written when untouched | Written when changed |
| --- | --- | --- | --- |
| Valid value | The value | The same, with its type: `true` stays `true`, 0 kg stays 0 | What the field shows |
| Missing | `(not set)` in lists, "not set" or blank in number fields, 0 for ballast and restrictor, off for tick boxes, **Default (On)** for Override Custom Car Model | Nothing; it stays missing | What the field shows |
| `null` | As missing | Treated as missing, as decided for #4, since the save check refuses `null`. The key is removed | What the field shows |
| Number stored as text, or text stored as a number | The value | The right type, as today: `"5"` becomes 5. A `"0"` for ballast or restrictor of a car is removed, which means the same | What the field shows |
| Any other wrong value, such as `"abc"` or a flag of 2 | Lists: the value with "(Custom Value)". Number field: empty. Tick box: off | The same value. The save check refuses it and names the setting | What the field shows, so changing it and back repairs it |
| No field for it | Not shown | The same value | |

A field that was **changed and changed back** by the user is written as shown. This can differ from the original only in form: a tick box that was missing becomes 0. A list set back to `(not set)` or Default (On) removes the key.

**Cleared fields** write what they write today, except for names: race number -1; grid position, ballast, restrictor and custom car are removed; BoP numbers 0; session numbers are refused by the save check, also when the file lacked the setting and the user typed and then emptied it; Steam ID `""`; names are removed.

**-1 for `overrideCarModelForCustomCar`** is a valid value: the list shows `-1 (Custom Value)` and an untouched save writes -1. It cannot be chosen where it was not in the file.

**New rows** write every field, as today, but leave out empty names and settings at `(not set)` or Default (On). They hold nothing else, so nothing passes over from a deleted row.

**Blank driver rows.** A row is blank, and left out, only if it is new **and** every field shows what it showed when it was added: four empty text fields, category Bronze, nationality `(not set)`. Spaces alone count as empty. A new row with only a nationality or only another category is kept. An existing row is never blank, so hidden or unknown settings are never lost this way.

**Drivers of a car.** With no drivers left, the car gets `[{"playerID": ""}]`, as today. A car whose saved entry had no drivers (missing, `[]` or not a list) keeps that until a driver is added. `null` counts as missing here too: the key is removed, and the save check accepts a car without it. Any other value that is not a list, such as `"abc"`, is kept and refused by name.

**A row that is not an object**, such as `null`, shows as an empty row. Today `null` stops the form from being built. Untouched, it is kept and the save check names it ("Entry 1: must be an object"). Once edited, it becomes an object.

### 3.4 Presets, export and import

| Step | The three settings and unknown row keys | Change needed |
| --- | --- | --- |
| Save a preset | `race_configs()` copies `entrylist`, `bop` and `event` whole. `check_all()` lets unknown keys pass | None |
| Export | `portable_configs()` copies them whole; its allowlist is only for `settings`. It sets `isServerAdmin` to 0 on every entry | None in code. The Export tooltip and the README now name nationalities |
| Import | The same function and checks. Any number passes as nationality; `overrideDriverInfo` must be 0, 1, `true` or `false`; `overrideCarModelForCustomCar` may also be -1 | Section 5.1 |
| Preview | Compares each top-level key. `entries` is one line, cut at 60 characters, so a changed nationality is not visible | **Yes**, section 5.5 |
| Apply | Replaces `entries` and `sessions` whole | None |

- **Missing values** stay missing on every step. **Custom values** such as nationality 86 or -1 are carried.
- **A driver without a Steam ID** is carried. `playerID` must be text if present, and `""` is.
- **Personal data.** An export holds driver names and Steam IDs today; the README, the tooltip and the preset design say so. A nationality in the file is exported today too, and so is any unknown key. The new field makes that more common, so the texts now mention it.
- **-1 for `overrideCarModelForCustomCar`** passes a tab save, preset save, export, import and apply unchanged, because all of them use the same check. A preset holding it no longer shows "needs fixing". Any other value, such as 2, is refused on all five with "Entry List — Entry 1 › overrideCarModelForCustomCar: must be -1, 0 or 1 (or true or false)", and nothing is written.
- **Preset files need no new format version.** Older versions of the app import these settings, but their form drops them on the next save. They refuse a file that holds -1.

## 4. Backend

Only the rule for -1, in section 5.1. `app/config_rules.py` already knows the three settings, and nothing in the preset code changes.

## 5. The changes, commit by commit

### 5.1 Commit 1: accept -1 for `overrideCarModelForCustomCar`

A new kind of value beside `FLAG`, used by this one key.

### 5.3 Commit 3: the new fields

| Element | Behaviour |
| --- | --- |
| Override Custom Car Model | After Custom Car. On, Off, Default (On). A missing value shows Default (On), because the handbook gives 1 as the default. `true` shows On and `false` Off. -1 shows `-1 (Custom Value)` |
| Override Driver Info | Tick box before Server Admin |
| Line above the drivers | "Override Driver Info is off, so the server uses each player's own name and category, not the ones below." Shown only while the box is off; follows the box at once |
| Nationality | Last column of the drivers. The tip is on the column header |
| Narrow window or phone | Each column of the driver table has a minimum width, in units that follow the font size, so a full Steam ID (S and 17 digits) and ordinary names can be read at every width, also with the larger font up to 760px. The table scrolls sideways in its own box inside the card when there is no room; the page never does |
| Hints inside that box | A box that scrolls sideways also cuts off what sticks out above it. So while a tooltip in it is open, the box reaches 80px higher over the lines above, by a padding and an equal negative margin: nothing moves, and clicks still reach those lines. The Nationality hint opens to the left, because the table ends there |

The test plan reads the list of nationalities from here.

```js
const NATIONALITIES = [
  [0, "Any"], [49, "Andorra"], [14, "Argentina"], [28, "Armenia"], [41, "Australia"],
  [9, "Austria"], [50, "Azerbaijan"], [79, "Bahrain"], [7, "Belgium"], [17, "Brazil"],
  [51, "Bulgaria"], [34, "Canada"], [82, "Chile"], [35, "China"], [81, "Chinese Taipei"],
  [47, "Colombia"], [33, "Croatia"], [52, "Cuba"], [53, "Czech Republic"], [32, "Denmark"],
  [54, "Estonia"], [31, "Finland"], [3, "France"], [55, "Georgia"], [2, "Germany"],
  [5, "Great Britain"], [22, "Greece"], [46, "Hong Kong"], [6, "Hungary"], [56, "India"],
  [38, "Indonesia"], [78, "Iran"], [16, "Ireland"], [57, "Israel"], [1, "Italy"], [58, "Jamaica"],
  [48, "Japan"], [45, "Kuwait"], [59, "Latvia"], [27, "Lebanon"], [60, "Lithuania"],
  [44, "Luxembourg"], [61, "Macau"], [84, "Madagascar"], [62, "Malaysia"], [29, "Mexico"],
  [15, "Monaco"], [63, "Nepal"], [12, "Netherlands"], [64, "New Caledonia"], [40, "New Zealand"],
  [65, "Nigeria"], [66, "Northern Ireland"], [24, "Norway"], [21, "Oman"],
  [67, "Papua New Guinea"], [68, "Philippines"], [13, "Poland"], [36, "Portugal"],
  [19, "Puerto Rico"], [69, "Qatar"], [70, "Romania"], [10, "Russia"], [42, "San Marino"],
  [23, "Saudi Arabia"], [71, "Scotland"], [72, "Serbia"], [37, "Singapore"], [20, "Slovakia"],
  [73, "Slovenia"], [18, "South Africa"], [26, "South Korea"], [4, "Spain"], [30, "Sweden"],
  [8, "Switzerland"], [74, "Taiwan"], [11, "Thailand"], [25, "Turkey"], [75, "Ukraine"],
  [43, "United Arab Emirates"], [83, "Uruguay"], [39, "USA"], [76, "Venezuela"], [77, "Wales"],
  [80, "Zimbabwe"],
];
```

### 5.4 Commit 4: rows keep what the form does not show

**The remembered original.** Each row element holds `_saved`, the row as it was when the form was built, and what each control showed then. Neither is ever updated. A save starts from `_saved` and writes the changed fields over it, so it always gives the full result, however many saves came before:

- **Second save:** a field changed before the first save still differs from its start, so it is written again.
- **Row added, then saved:** it is still a new row. Saving again writes all its fields again. If the user empties it, it is blank and left out.
- **Refused save:** nothing to undo.
- **Save in Advanced JSON, a preset applied, or a switch to Form after the text was changed (issue #43):** the form is built again, with new originals.

Rows are found by their own element, not by position, so deleting one cannot shift settings to another.

**The missing Steam ID.** `warnIcon()` draws a yellow triangle with an exclamation point, in CSS.

| Point | Behaviour |
| --- | --- |
| Place | A narrow first column, left of Steam64 ID. It is always there and always 18px plus padding, so fields do not shift when the icon comes and goes |
| When | On every row without a Steam ID that is not blank (section 3.3). It goes as soon as an ID is typed and returns when it is cleared. Spaces do not count as an ID |
| Tooltip | "No Steam ID: the server cannot recognize this driver." On hover, keyboard focus and a tap, like `tipIcon()` |
| Position | It starts at the icon and opens to the right. The other hints are centred on their icon and would be cut off here. They stay as they are; that is #29. In the first row it covers the table header while it is open |
| Screen readers | The icon is an image named with the same text. The header cell is named "Warnings" |
| Hidden | `display: none`, so it cannot be focused and is not read |
| Saving | Never blocked by it |

**Traps:**

- Do not update `_saved` after a save. A field changed back to its first value would then be written from the wrong original.
- `touched` is needed beside the comparison. Without it, a tick box that shows off for a flag of 2 could not be repaired by ticking and unticking it.
- `.warn-wrap.hidden` needs its own rule. `.tip-wrap` sets `display` later in the file than `.hidden` and would keep the icon visible. `qa_page.js` has no styles and cannot show this, so check it in a browser.
- `null` and `undefined` differ for `_saved`: `undefined` is a new row, `null` is a damaged one from the file.
- `[undefined, "Default (On)"]` must not be first in its list. `pickList()` takes the first option to decide whether the list holds numbers.

### 5.5 Commit 5: the preview names what changes in a list

Lists are compared by position, because Apply replaces them whole. An entry removed at the top therefore shows changes in all the following ones. Since #49 the preview shows the labels and option texts of the form: `Entry 1 › Driver 2 › Nationality`, Germany → Argentina. Text in a row that has no list of options is shown as stored, in quotes, because the preview otherwise writes "max" as "Max". A row that only one side has is one line. Old values wrap like new ones: a removed row is a long line, and on a phone it ran out of the box.

## 7. Existing issues nearby

- **#29:** the other hints can still be cut off at phone width, including the new ones on the car fields. In the driver table, a column hint at the edge of the scrolling box is cut off at the side until the table is scrolled, at any width where it scrolls.
- **#22, done since:** Advanced JSON asks before a save removes sessions, cars, drivers or BoP entries ([nested-removals-ux.md](nested-removals-ux.md)).
