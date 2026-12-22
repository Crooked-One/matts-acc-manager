# Entry list settings the form drops: technical design

Status: draft, waiting for approval. Written against commit `5c64444` on 2026-12-22. Solves [issue #16](https://github.com/Crooked-One/matts-acc-manager/issues/16), with the scope added in its comment and import/export added by the user.

Test plan: [entry-list-settings-test-plan.md](entry-list-settings-test-plan.md), written with the build.

## 1. Summary

- Saving Entry List, Balance of Performance or Race Weekend changes only the fields the user changed. Everything else in a row stays: unknown keys, settings without a field, and names of a driver without a first name.
- Each car gets **Override Driver Info** and **Override Custom Car Model**. Each driver gets **Nationality**.
- A driver without a Steam ID is kept, with a note on the row.
- Presets already carry all of this through save, export, import and apply. The preset preview now says which setting of which row changes.

**Worth knowing: a saved -1 in `overrideCarModelForCustomCar` now blocks the form save.** Today the form deletes it without a word, so the save works. The form will show `-1 (Custom Value)` and keep it, and the save check then refuses it by name, because it allows only 0 and 1. The user must pick another value. Public entry lists do hold -1 (section 3.1). Fixing [#27](https://github.com/Crooked-One/matts-acc-manager/issues/27) first, or in the same release, avoids this.

**Out of scope:** #8, #17, #18, #20, #22, #27, #35 and #36. Section 7 says how they touch this.

## 2. Decisions

| Topic | Decision | Decided by |
| --- | --- | --- |
| Hidden settings | Kept as they are, and the three known ones get fields | User |
| Nationality | A list per driver with codes 0 to 84, and a tip that the Kunos handbook does not have the setting. Any other code is kept as a custom value | User |
| Driver without a Steam ID | Kept, with a note on the row | User |
| Import and export | Must carry the new fields | User |

**Not yet approved by the user:**

| Topic | Decision |
| --- | --- |
| Override Driver Info | A tick box, off for new cars. While it is off, a line above the drivers says that names and category are not used. It is never ticked automatically. Existing lists keep what they hold; earlier form saves wrote 0, and nobody can tell who wanted that |
| Override Custom Car Model | A list with On, Off and Default (On). A tick box could not show -1 or a missing value |
| What a save writes | Only fields the user changed. Two exceptions: `null` in a field the form shows, and a number stored as text or the reverse, are corrected as today (section 3.3) |
| Clearing a name | Removes the setting. Today it writes `""` |
| New driver with some names empty | The empty names are left out. Today they are written as `""` |
| Existing driver with all fields cleared | Kept, with the note. Only ✕ removes an existing driver. Today clearing the Steam ID removes it |
| Missing session hour, duration or multiplier | The field is empty and says "not set", like the lists. Today it shows 17, 20 or 1 and writes that |
| `true` in Server Admin and Force Entry List | Shown as ticked. Today it is shown as off |
| Preview of lists | One line per changed setting, at most 50 per section |
| Nationality in exports | Included. Exports already hold names and Steam IDs, and already hold a nationality if the file has one. The Export tooltip and the README now say so |
| Commits | Four instead of two: a preparation without a change in behaviour, the fields, keeping settings, and the preview (section 5) |

## 3. Data

### 3.1 The three settings

| Setting | Meaning | When missing | Source |
| --- | --- | --- | --- |
| `overrideDriverInfo` (car) | 1: the entry list's names and category replace the player's. 0: the player's own are used | The handbook gives no default. accd uses 0 | Handbook VI; accd |
| `overrideCarModelForCustomCar` (car) | Only with `customCar`. 1: the car model of the custom car file is used. 0: only team name and appearance are, and the driver picks the car | **1**, stated as the default | Handbook VI |
| `nationality` (driver) | Country code. Effect in the game not confirmed | accd uses 0 | **Not in the handbook**, which says that undocumented fields "aren't supported or implemented yet". accweb offers it; public files hold it |

- **Handbook:** Kunos *ACC Server Admin Handbook* 1.10.2, a hosting company's [copy](https://cdn.g-portal.com/ServerAdminHandbook_v8.pdf).
- **accd:** [a third-party rewrite of the server](https://github.com/renaudallard/assettocorsa_competizione_server), `accd/entrylist.c` at `260e43a`. Second-hand. Its comments say that the game stores "0 < value" for `overrideCarModelForCustomCar`, so that -1 would act as 0. That is useful for #27, but not tested.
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

The complete list, 85 codes, is `NATIONALITIES` in section 5.2. "Any" is first, the rest is in alphabetical order. `Chinese Taipei` (81) and `Taiwan` (74) are both in the SDK.

### 3.3 What a form save writes

An *existing* row came from the file when the form was built. A *new* row was added in the form.

| Field of an existing row | Shown | Written when untouched | Written when changed |
| --- | --- | --- | --- |
| Valid value | The value | The same, with its type: `true` stays `true`, 0 kg stays 0 | What the field shows |
| Missing | `(not set)` in lists, "not set" or blank in number fields, 0 for ballast and restrictor, off for tick boxes, **Default (On)** for Override Custom Car Model | Nothing; it stays missing | What the field shows |
| `null` | As missing | Treated as missing, as decided for #4, since the save check refuses `null`. The key is removed | What the field shows |
| Number stored as text, or text stored as a number | The value | The right type, as today: `"5"` becomes 5 | What the field shows |
| Any other wrong value, such as `"abc"` or a flag of 2 | Lists: the value with "(Custom Value)". Number field: empty. Tick box: off | The same value. The save check refuses it and names the setting | What the field shows, so changing it and back repairs it |
| No field for it | Not shown | The same value | |

A field that was **changed and changed back** by the user is written as shown. This can differ from the original only in form: a tick box that was missing becomes 0. A list set back to `(not set)` or Default (On) removes the key.

**Cleared fields** write what they write today, except for names: race number -1; grid position, ballast, restrictor and custom car are removed; session and BoP numbers 0; Steam ID `""`; names are removed.

**New rows** write every field, as today, but leave out empty names and settings at `(not set)` or Default (On). They hold nothing else, so nothing passes over from a deleted row.

**Blank driver rows.** A row is blank, and left out, only if it is new **and** every field shows what it showed when it was added: four empty text fields, category Bronze, nationality `(not set)`. Spaces alone count as empty. A new row with only a nationality or only another category is kept. An existing row is never blank, so hidden or unknown settings are never lost this way.

**Drivers of a car.** With no drivers left, the car gets `[{"playerID": ""}]`, as today. A car whose saved entry had no drivers (missing, `[]` or not a list) keeps that until a driver is added.

**A row that is not an object**, such as `null`, shows as an empty row. Today `null` stops the form from being built. Untouched, it is kept and the save check names it ("Entry 1: must be an object"). Once edited, it becomes an object.

### 3.4 Presets, export and import

| Step | The three settings and unknown row keys | Change needed |
| --- | --- | --- |
| Save a preset | `race_configs()` copies `entrylist`, `bop` and `event` whole. `check_all()` lets unknown keys pass | None |
| Export | `portable_configs()` copies them whole; its allowlist is only for `settings`. It sets `isServerAdmin` to 0 on every entry | None in code. The Export tooltip and the README now name nationalities |
| Import | The same function and checks. Any number passes as nationality; the two override settings must be 0, 1, `true` or `false` | None |
| Preview | Compares each top-level key. `entries` is one line, cut at 60 characters, so a changed nationality is not visible | **Yes**, section 5.4 |
| Apply | Replaces `entries` and `sessions` whole | None |

- **Missing values** stay missing on every step. **Custom values** such as nationality 86 or -1 are carried.
- **A driver without a Steam ID** is carried. `playerID` must be text if present, and `""` is.
- **Personal data.** An export holds driver names and Steam IDs today; the README, the tooltip and the preset design say so. A nationality in the file is exported today too, and so is any unknown key. The new field makes that more common, so the texts now mention it.
- **-1 for `overrideCarModelForCustomCar`** is refused on import, export, save and apply, with the message "Entry List — Entry 1 › overrideCarModelForCustomCar: must be 0 or 1 (or true or false)". Nothing is saved or changed. This is unchanged and belongs to #27.
- **Preset files need no new format version.** Older versions of the app import these settings, but their form drops them on the next save.

## 4. Backend

No change. `app/config_rules.py` already knows the three settings.

## 5. Frontend

Four commits, in this order. Each is applied alone:

```bash
mkdir -p .qa
part() { awk -v s="### 5.$1 " '/^##+ /{on=index($0,s)==1} on' docs/entry-list-settings-design.md > .qa/part.md && python3 docs/qa_run.py apply .qa/part.md; }
part 1   # check and commit, then part 2, and so on
```

`qa_run.py apply` on the whole document applies all four at once.

**Order and undoing.** The fields come before keeping settings, as the user asked. Both need one shared way to describe a row, so a preparation commit comes first. Without it, the second of the two would rewrite the lines of the first. With it, commits 2, 3 and 4 can each be undone alone with `git revert`, without conflicts, and the form works in every one of these states. Commit 1 stays; it cannot be undone while 2 or 3 is in.

If commit 3 is undone, the new fields still save, but unknown keys are lost again. If commit 2 is undone, the three settings lose their fields but are still kept.

### 5.1 Commit 1: rows describe their own fields

No change in behaviour. `rowFields()` lists what each control of a row saves, and `collectRow()` reads the list.

```js file=app/static/app.js
<<<<<<<

function addSessionRow(tbody, s = { sessionType: "P", dayOfWeekend: 1 }) {
=======

/* Say what a row's controls save: [[key, control, read], …]. `read` turns the control into the
   value; undefined leaves the key out. */
function rowFields(node, fields) {
  node._fields = fields.map(([key, input, read]) => ({ key, input, read }));
}

/* The row object to save. `start` holds what a new row has besides its controls. */
function collectRow(node, start = {}) {
  const row = { ...start };
  for (const { key, input, read } of node._fields) {
    const value = read(input);
    if (value === undefined) delete row[key];
    else row[key] = value;
  }
  return row;
}

const asNumber = (input) => Number(input.value);

function addSessionRow(tbody, s = { sessionType: "P", dayOfWeekend: 1 }) {
>>>>>>>
<<<<<<<
  tr.append(tdType, tdDay, tdHour, tdDur, tdMul, tdDel);
=======
  tr.append(tdType, tdDay, tdHour, tdDur, tdMul, tdDel);
  rowFields(tr, [
    ["sessionType", tdType.firstChild, pickedValue],
    ["dayOfWeekend", tdDay.firstChild, pickedValue],
    ["hourOfDay", h, asNumber],
    ["sessionDurationMinutes", d, asNumber],
    ["timeMultiplier", m, asNumber],
  ]);
>>>>>>>
<<<<<<<
  return $$("#sessions-table tbody tr").map((tr) => {
    const get = (role) => tr.querySelector(`[data-role="${role}"]`);
    return {
      sessionType: pickedValue(get("type")), // undefined is left out of the JSON
      dayOfWeekend: pickedValue(get("day")),
      hourOfDay: Number(get("hour").value),
      sessionDurationMinutes: Number(get("dur").value),
      timeMultiplier: Number(get("mul").value),
    };
  });
=======
  return $$("#sessions-table tbody tr").map((tr) => collectRow(tr));
>>>>>>>
<<<<<<<

  const driversWrap = el("div", { style: "margin-top:12px" });
=======

  rowFields(card, [
    ["raceNumber", raceNumber, (i) => (i.value ? Number(i.value) : -1)],
    ["forcedCarModel", car, pickedValue],
    ["isServerAdmin", admin, (i) => (i.checked ? 1 : 0)],
    ["defaultGridPosition", gridPos, (i) => (i.value ? Number(i.value) : undefined)],
    ["ballastKg", ballast, (i) => Number(i.value) || undefined],
    ["restrictor", restrictor, (i) => Number(i.value) || undefined],
    ["customCar", customCar, (i) => i.value.trim() || undefined],
  ]);

  const driversWrap = el("div", { style: "margin-top:12px" });
>>>>>>>
<<<<<<<
    el("td", {}, pid), el("td", {}, first), el("td", {}, last), el("td", {}, short), el("td", {}, cat), del,
  );
=======
    el("td", {}, pid),
    el("td", {}, first), el("td", {}, last), el("td", {}, short),
    el("td", {}, cat),
    del,
  );
  rowFields(tr, [
    ["playerID", pid, (i) => i.value.trim()],
    ["firstName", first, (i) => i.value],
    ["lastName", last, (i) => i.value],
    ["shortName", short, (i) => i.value],
    ["driverCategory", cat, pickedValue],
  ]);
>>>>>>>
<<<<<<<
  tr.append(el("td", {}, track), el("td", {}, car), el("td", {}, ballast), el("td", {}, restrictor), tdDel);
=======
  tr.append(el("td", {}, track), el("td", {}, car), el("td", {}, ballast), el("td", {}, restrictor), tdDel);
  rowFields(tr, [
    ["track", track, pickedValue],
    ["carModel", car, pickedValue],
    ["ballastKg", ballast, asNumber],
    ["restrictor", restrictor, asNumber],
  ]);
>>>>>>>
<<<<<<<
      const q = (role) => card.querySelector(`[data-role="${role}"]`);
      const entry = {
        drivers: Array.from(card.querySelectorAll("table tbody tr")).map((tr) => {
          const g = (role) => tr.querySelector(`[data-role="${role}"]`);
          const drv = { playerID: g("playerID").value.trim() };
          if (g("firstName").value) {
            drv.firstName = g("firstName").value;
            drv.lastName = g("lastName").value;
            drv.shortName = g("shortName").value;
            drv.driverCategory = pickedValue(g("category"));
          }
          return drv;
        }).filter((drv) => drv.playerID),
        raceNumber: q("raceNumber").value ? Number(q("raceNumber").value) : -1,
        forcedCarModel: pickedValue(q("car")),
        overrideDriverInfo: 0,
        isServerAdmin: q("admin").checked ? 1 : 0,
      };
      if (!entry.drivers.length) entry.drivers = [{ playerID: "" }];
      if (q("gridPos").value) entry.defaultGridPosition = Number(q("gridPos").value);
      const b = Number(q("ballast").value); if (b) entry.ballastKg = b;
      const r = Number(q("restrictor").value); if (r) entry.restrictor = r;
      if (q("customCar").value.trim()) entry.customCar = q("customCar").value.trim();
      return entry;
=======
      const drivers = Array.from(card.querySelectorAll("table tbody tr")).map((tr) => {
        const drv = collectRow(tr);
        if (!drv.firstName) for (const k of ["firstName", "lastName", "shortName", "driverCategory"]) delete drv[k];
        return drv;
      }).filter((drv) => drv.playerID);
      if (!drivers.length) drivers.push({ playerID: "" });
      // Every key a new card writes, in file order; the controls fill them in.
      return collectRow(card, { drivers, raceNumber: -1, forcedCarModel: -1, overrideDriverInfo: 0, isServerAdmin: 0 });
>>>>>>>
<<<<<<<
    out.entries = $$("#bop-table tbody tr").map((tr) => {
      const get = (role) => tr.querySelector(`[data-role="${role}"]`);
      return { track: pickedValue(get("track")), carModel: pickedValue(get("car")), ballastKg: Number(get("ballast").value), restrictor: Number(get("restrictor").value) };
    });
=======
    out.entries = $$("#bop-table tbody tr").map((tr) => collectRow(tr));
>>>>>>>
```

### 5.2 Commit 2: the new fields

| Element | Behaviour |
| --- | --- |
| Override Custom Car Model | After Custom Car. On, Off, Default (On). A missing value shows Default (On), because the handbook gives 1 as the default. `true` shows On and `false` Off. -1 shows `-1 (Custom Value)` |
| Override Driver Info | Tick box before Server Admin |
| Line above the drivers | "Override Driver Info is off, so the server uses each player's own name and category, not the ones below." Shown only while the box is off; follows the box at once |
| Nationality | Last column of the drivers. The tip is on the column header |
| Phone | The driver table is at least 760px wide below 760px, and scrolls sideways inside the page as today, when the minimum was 520px |

```md file=README.md
<<<<<<<
  files contain the driver names and Steam IDs from the entry list.
=======
  files contain the driver names, nationalities and Steam IDs from the entry
  list.
>>>>>>>
```

```js file=app/static/app.js
<<<<<<<
const DRIVER_CATEGORIES = [[0, "Bronze"], [1, "Silver"], [2, "Gold"], [3, "Platinum"]];
=======
const DRIVER_CATEGORIES = [[0, "Bronze"], [1, "Silver"], [2, "Gold"], [3, "Platinum"]];
/* NationalityEnum of the Kunos broadcasting SDK. */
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
  [8, "Switzerland"], [74, "Taiwan"], [11, "Thailand"], [25, "Turkey"], [39, "USA"],
  [75, "Ukraine"], [43, "United Arab Emirates"], [83, "Uruguay"], [76, "Venezuela"], [77, "Wales"],
  [80, "Zimbabwe"],
];
>>>>>>>
<<<<<<<

  row.append(
=======

  const customModel = pickList([[1, "On"], [0, "Off"], [undefined, "Default (On)"]],
    typeof e.overrideCarModelForCustomCar === "boolean" ? Number(e.overrideCarModelForCustomCar) : e.overrideCarModelForCustomCar,
    { "data-role": "customModel" });
  const overrideWrap = el("div", { class: "toggle-row" });
  const override = el("input", { type: "checkbox", "data-role": "overrideInfo" });
  override.checked = e.overrideDriverInfo === 1 || e.overrideDriverInfo === true;
  overrideWrap.append(override, el("label", {}, "Override Driver Info",
    tipIcon("Use the names and category below instead of the player's own")));

  row.append(
>>>>>>>
<<<<<<<
    mkField("Custom Car", customCar, "livery file in cfg/cars/"),
=======
    mkField("Custom Car", customCar, "livery file in cfg/cars/"),
    mkField("Override Custom Car Model", customModel, "Only used with a Custom Car. On: everyone drives the car model in that file. Off: the driver picks the car, and only the team name and livery are applied."),
    overrideWrap,
>>>>>>>
<<<<<<<
    ["customCar", customCar, (i) => i.value.trim() || undefined],
=======
    ["customCar", customCar, (i) => i.value.trim() || undefined],
    ["overrideDriverInfo", override, (i) => (i.checked ? 1 : 0)],
    ["overrideCarModelForCustomCar", customModel, pickedValue],
>>>>>>>
<<<<<<<
  const dtable = el("table", { class: "editor" });
  dtable.innerHTML = `<thead><tr><th>Steam64 ID ${tipHtml("Player's Steam ID with an 'S' in front, e.g. S76561198000000000")}</th><th>First Name ${tipHtml("Used when overriding driver info")}</th><th>Last Name ${tipHtml("Used when overriding driver info")}</th><th>Short Name ${tipHtml("In-car HUD name, used when overriding driver info")}</th><th>Category ${tipHtml("Driver rating category (bronze to platinum)")}</th><th></th></tr></thead><tbody></tbody>`;
=======
  const unusedHint = el("p", { class: "hint muted", "data-role": "unusedHint" },
    "Override Driver Info is off, so the server uses each player's own name and category, not the ones below.");
  const refreshHint = () => unusedHint.classList.toggle("hidden", override.checked);
  override.addEventListener("input", refreshHint);
  refreshHint();
  driversWrap.appendChild(unusedHint);
  const dtable = el("table", { class: "editor drivers" });
  dtable.innerHTML = `<thead><tr><th>Steam64 ID ${tipHtml("Player's Steam ID with an 'S' in front, e.g. S76561198000000000")}</th><th>First Name ${tipHtml("Used when overriding driver info")}</th><th>Last Name ${tipHtml("Used when overriding driver info")}</th><th>Short Name ${tipHtml("In-car HUD name, used when overriding driver info")}</th><th>Category ${tipHtml("Driver rating category (bronze to platinum)")}</th><th>Nationality ${tipHtml("Not in the Kunos handbook, so the game may ignore it")}</th><th></th></tr></thead><tbody></tbody>`;
>>>>>>>
<<<<<<<
  const cat = pickList(DRIVER_CATEGORIES, d.driverCategory, { "data-role": "category" });
=======
  const cat = pickList(DRIVER_CATEGORIES, d.driverCategory, { "data-role": "category" });
  const nation = pickList(NATIONALITIES, d.nationality, { "data-role": "nationality" });
>>>>>>>
<<<<<<<
    el("td", {}, cat),
=======
    el("td", {}, cat),
    el("td", {}, nation),
>>>>>>>
<<<<<<<
    ["driverCategory", cat, pickedValue],
=======
    ["driverCategory", cat, pickedValue],
    ["nationality", nation, pickedValue],
>>>>>>>
<<<<<<<
        title: "Downloads race settings only. Includes driver names and Steam IDs from the entry list.",
=======
        title: "Downloads race settings only. Includes driver names, nationalities and Steam IDs from the entry list.",
>>>>>>>
```

```css file=app/static/styles.css
<<<<<<<
  table.editor { min-width: 520px; }
=======
  table.editor { min-width: 520px; }
  table.editor.drivers { min-width: 760px; }
>>>>>>>
```

### 5.3 Commit 3: rows keep what the form does not show

**The remembered original.** Each row element holds `_saved`, the row as it was when the form was built, and what each control showed then. Neither is ever updated. A save starts from `_saved` and writes the changed fields over it, so it always gives the full result, however many saves came before:

- **Second save:** a field changed before the first save still differs from its start, so it is written again.
- **Row added, then saved:** it is still a new row. Saving again writes all its fields again. If the user empties it, it is blank and left out.
- **Refused save:** nothing to undo.
- **Save in Advanced JSON, or a preset applied:** the form is built again, with new originals.

Rows are found by their own element, not by position, so deleting one cannot shift settings to another.

**The note.** "No Steam ID: the server cannot recognize this driver." under the Steam ID field, on every row without one that is not blank. It follows typing at once. It does not stop the save.

**Traps:**

- Do not update `_saved` after a save. A field changed back to its first value would then be written from the wrong original.
- `touched` is needed beside the comparison. Without it, a tick box that shows off for a flag of 2 could not be repaired by ticking and unticking it.
- `null` and `undefined` differ for `_saved`: `undefined` is a new row, `null` is a damaged one from the file.
- `[undefined, "Default (On)"]` must not be first in its list. `pickList()` takes the first option to decide whether the list holds numbers.

```js file=app/static/app.js
<<<<<<<
  node._fields = fields.map(([key, input, read]) => ({ key, input, read }));
}

/* The row object to save. `start` holds what a new row has besides its controls. */
function collectRow(node, start = {}) {
  const row = { ...start };
  for (const { key, input, read } of node._fields) {
    const value = read(input);
=======
  node._fields = fields.map(([key, input, read]) => {
    const field = { key, input, read, start: shownIn(input), touched: false };
    input.addEventListener("input", () => { field.touched = true; });
    return field;
  });
}

const isRow = (v) => v !== null && typeof v === "object" && !Array.isArray(v);

/* What a control shows, to tell whether the user changed it. */
function shownIn(input) {
  if (input.localName === "select") return pickedValue(input);
  return input.getAttribute("type") === "checkbox" ? input.checked : input.value.trim();
}

/* True if any control of a row shows something else than when the row was built. */
const rowChanged = (node) => node._fields.some((f) => shownIn(f.input) !== f.start);

/* A saved value that its control shows as a value of the right type: a number stored as text,
   or text stored as a number. Corrected on every save. */
function needsType(saved, input, value) {
  if (typeof saved === "number") return value === String(saved);
  if (typeof saved !== "string") return false;
  return input.localName === "select" ? typeof value === "number"
    : input.getAttribute("type") === "number" && input.value !== "";
}

/* The row object to save. A row from the file (node._saved) keeps everything except the fields
   the user changed. _saved and the controls' starting state stay as they were when the row was
   built, so every later save works out the same way. `start` holds what a new row has besides
   its controls. */
function collectRow(node, start = {}) {
  const saved = node._saved;
  const isNew = saved === undefined;
  const changed = (f) => f.touched || shownIn(f.input) !== f.start;
  if (!isNew && !isRow(saved) && !node._fields.some(changed)) return saved; // the save check names it
  const row = { ...(isRow(saved) ? saved : start) };
  for (const f of node._fields) {
    const { key, input, read } = f;
    const value = read(input);
    if (!isNew && !changed(f)) {
      if (row[key] === null) delete row[key]; // counts as missing; the save check refuses it
      if (!(key in row) || !needsType(row[key], input, value)) continue;
    }
>>>>>>>
<<<<<<<
function addSessionRow(tbody, s = { sessionType: "P", dayOfWeekend: 1 }) {
  const tr = el("tr");
  const tdType = el("td", {}, pickList(SESSION_TYPES, s.sessionType, { class: "sess-field", "data-role": "type" }));
  const tdDay = el("td", {}, pickList(SESSION_DAYS, s.dayOfWeekend, { class: "sess-field", "data-role": "day" }));
  const tdHour = el("td"); const h = el("input", { type: "number", min: 0, max: 23, value: s.hourOfDay != null ? s.hourOfDay : 17 }); h.dataset.role = "hour"; tdHour.appendChild(h);
  const tdDur = el("td"); const d = el("input", { type: "number", min: 1, value: s.sessionDurationMinutes != null ? s.sessionDurationMinutes : 20 }); d.dataset.role = "dur"; tdDur.appendChild(d);
  const tdMul = el("td"); const m = el("input", { type: "number", min: 0, max: 24, value: s.timeMultiplier != null ? s.timeMultiplier : 1 }); m.dataset.role = "mul"; tdMul.appendChild(m);
=======
function addSessionRow(tbody, saved) {
  const s = saved === undefined ? { sessionType: "P", dayOfWeekend: 1, hourOfDay: 17, sessionDurationMinutes: 20, timeMultiplier: 1 }
    : isRow(saved) ? saved : {};
  const tr = el("tr");
  tr._saved = saved;
  const tdType = el("td", {}, pickList(SESSION_TYPES, s.sessionType, { class: "sess-field", "data-role": "type" }));
  const tdDay = el("td", {}, pickList(SESSION_DAYS, s.dayOfWeekend, { class: "sess-field", "data-role": "day" }));
  const tdHour = el("td"); const h = el("input", { type: "number", min: 0, max: 23, value: s.hourOfDay ?? "", placeholder: "not set" }); h.dataset.role = "hour"; tdHour.appendChild(h);
  const tdDur = el("td"); const d = el("input", { type: "number", min: 1, value: s.sessionDurationMinutes ?? "", placeholder: "not set" }); d.dataset.role = "dur"; tdDur.appendChild(d);
  const tdMul = el("td"); const m = el("input", { type: "number", min: 0, max: 24, value: s.timeMultiplier ?? "", placeholder: "not set" }); m.dataset.role = "mul"; tdMul.appendChild(m);
>>>>>>>
<<<<<<<
  cb.checked = data.forceEntryList === 1;
=======
  cb.checked = data.forceEntryList === 1 || data.forceEntryList === true;
>>>>>>>
<<<<<<<
function addEntryCard(container, e = { forcedCarModel: -1 }) {
  const card = el("div", { class: "panel", style: "margin-bottom:12px" });
=======
function addEntryCard(container, saved) {
  const e = saved === undefined ? { forcedCarModel: -1 } : isRow(saved) ? saved : {};
  const card = el("div", { class: "panel", style: "margin-bottom:12px" });
  card._saved = saved;
>>>>>>>
<<<<<<<
  const gridPos = el("input", { type: "number", min: 1, value: e.defaultGridPosition != null && e.defaultGridPosition >= 1 ? e.defaultGridPosition : "", placeholder: "auto" });
=======
  const noFixedPosition = typeof e.defaultGridPosition === "number" && e.defaultGridPosition >= -1 && e.defaultGridPosition < 1;
  const gridPos = el("input", { type: "number", min: 1, value: noFixedPosition ? "" : e.defaultGridPosition ?? "", placeholder: "auto" });
>>>>>>>
<<<<<<<
  admin.checked = e.isServerAdmin === 1;
=======
  admin.checked = e.isServerAdmin === 1 || e.isServerAdmin === true;
>>>>>>>
<<<<<<<
function addDriverRow(table, d = { driverCategory: DRIVER_CATEGORIES[0][0] }) {
  const tbody = table.querySelector("tbody");
  const tr = el("tr");
  const pid = el("input", { type: "text", value: d.playerID || "", placeholder: "S765611…" });
  pid.dataset.role = "playerID";
=======
function addDriverRow(table, saved) {
  const d = saved === undefined ? { driverCategory: DRIVER_CATEGORIES[0][0] } : isRow(saved) ? saved : {};
  const tbody = table.querySelector("tbody");
  const tr = el("tr");
  tr._saved = saved;
  const pid = el("input", { type: "text", value: d.playerID || "", placeholder: "S765611…" });
  pid.dataset.role = "playerID";
  const noId = el("p", { class: "row-note hidden", "data-role": "noId" }, "No Steam ID: the server cannot recognize this driver.");
>>>>>>>
<<<<<<<
    el("td", {}, pid),
=======
    el("td", {}, pid, noId),
>>>>>>>
<<<<<<<
    ["firstName", first, (i) => i.value],
    ["lastName", last, (i) => i.value],
    ["shortName", short, (i) => i.value],
    ["driverCategory", cat, pickedValue],
    ["nationality", nation, pickedValue],
  ]);
  tbody.appendChild(tr);
}

=======
    ["firstName", first, (i) => i.value || undefined],
    ["lastName", last, (i) => i.value || undefined],
    ["shortName", short, (i) => i.value || undefined],
    ["driverCategory", cat, pickedValue],
    ["nationality", nation, pickedValue],
  ]);
  const refreshNote = () => noId.classList.toggle("hidden", Boolean(pid.value.trim()) || isBlankRow(tr));
  tr.addEventListener("input", refreshNote);
  refreshNote();
  tbody.appendChild(tr);
}

/* A driver row added in the form and not filled in. Saving leaves it out. */
const isBlankRow = (tr) => tr._saved === undefined && !rowChanged(tr);

>>>>>>>
<<<<<<<
function addBoPRow(tbody, e = { track: TRACKS[0], carModel: BOP_CARS[0][0] }) {
  const tr = el("tr");
=======
function addBoPRow(tbody, saved) {
  const e = saved === undefined ? { track: TRACKS[0], carModel: BOP_CARS[0][0] } : isRow(saved) ? saved : {};
  const tr = el("tr");
  tr._saved = saved;
>>>>>>>
<<<<<<<
      const drivers = Array.from(card.querySelectorAll("table tbody tr")).map((tr) => {
        const drv = collectRow(tr);
        if (!drv.firstName) for (const k of ["firstName", "lastName", "shortName", "driverCategory"]) delete drv[k];
        return drv;
      }).filter((drv) => drv.playerID);
      if (!drivers.length) drivers.push({ playerID: "" });
      // Every key a new card writes, in file order; the controls fill them in.
      return collectRow(card, { drivers, raceNumber: -1, forcedCarModel: -1, overrideDriverInfo: 0, isServerAdmin: 0 });
=======
      const drivers = Array.from(card.querySelectorAll("table tbody tr")).filter((tr) => !isBlankRow(tr)).map((tr) => collectRow(tr));
      // A card whose saved entry had no drivers keeps that as it was until one is added.
      const hadDrivers = Array.isArray(card._saved?.drivers) && card._saved.drivers.length > 0;
      const keepNone = card._saved !== undefined && !hadDrivers && !drivers.length;
      if (!drivers.length) drivers.push({ playerID: "" });
      // Every key a new card writes, in file order; the controls fill them in.
      const entry = collectRow(card, { drivers, raceNumber: -1, forcedCarModel: -1, overrideDriverInfo: 0, isServerAdmin: 0 });
      if (keepNone) return entry;
      return { ...(isRow(entry) ? entry : {}), drivers };
>>>>>>>
```

```css file=app/static/styles.css
<<<<<<<
}
table.editor input:focus, table.editor select:focus { outline: none; border-color: var(--accent); }
=======
}
.row-note { margin: 4px 0 0; font-size: .75rem; color: #d9a441; }
table.editor input:focus, table.editor select:focus { outline: none; border-color: var(--accent); }
>>>>>>>
```

### 5.4 Commit 4: the preview names what changes in a list

Lists are compared by position, because Apply replaces them whole. An entry removed at the top therefore shows changes in all the following ones. Names use the same form as the problem lists: `Entry 1 › Driver 2 › nationality`, 2 → 14. Setting names and codes stay raw, like `carModel` today; friendly names belong to #35. Text inside rows is shown as stored, in quotes, because the preview otherwise writes "max" as "Max". A row that only one side has is one line.

The test in this block guards the preset round trip. It passes on the app as it is, because the backend already works.

```js file=app/static/app.js
<<<<<<<
function fmtVal(v) {
  if (v == null) return "—";
  const s = typeof v === "string" ? prettyName(v) : JSON.stringify(v);
=======
function fmtVal(v, exact = false) {
  if (v == null) return "—";
  const s = typeof v === "string" && !exact ? prettyName(v) : JSON.stringify(v);
>>>>>>>
<<<<<<<
/* One change row: key, then old → new (or just new + a "new" tag). */
function diffRow(key, oldV, newV) {
=======
/* One change row: key, then old → new (or just new + a "new" tag). `exact` shows text in
   quotes as it is stored, for names and file names. */
function diffRow(key, oldV, newV, exact = false) {
>>>>>>>
<<<<<<<
    vals.appendChild(el("span", { class: "diff-new" }, fmtVal(newV)));
    vals.appendChild(el("span", { class: "diff-tag" }, "new"));
  } else {
    vals.appendChild(el("span", { class: "diff-old" }, fmtVal(oldV)));
    vals.appendChild(el("span", { class: "diff-arrow" }, "→"));
    vals.appendChild(el("span", { class: "diff-new" }, fmtVal(newV)));
  }
  row.appendChild(vals);
  return row;
}

async function togglePreview(p, card, btn) {
=======
    vals.appendChild(el("span", { class: "diff-new" }, fmtVal(newV, exact)));
    vals.appendChild(el("span", { class: "diff-tag" }, "new"));
  } else {
    vals.appendChild(el("span", { class: "diff-old" }, fmtVal(oldV, exact)));
    vals.appendChild(el("span", { class: "diff-arrow" }, "→"));
    vals.appendChild(el("span", { class: "diff-new" }, fmtVal(newV, exact)));
  }
  row.appendChild(vals);
  return row;
}

/* The changes between two values of a setting, as [name, old, new, exact]. Lists of rows are compared
   row by row, by position, because Apply replaces the whole list:
   ["Entry 2 › Driver 1 › nationality", 2, 14]. */
const ROW_NAMES = { entries: "Entry", sessions: "Session", drivers: "Driver" };
function changesIn(key, before, after, prefix = "") {
  const same = (a, b) => (a == null && b == null) || JSON.stringify(a) === JSON.stringify(b);
  const plain = (v) => v !== null && typeof v === "object" && !Array.isArray(v);
  if (same(before, after)) return [];
  if (!ROW_NAMES[key] || !Array.isArray(before) || !Array.isArray(after)) return [[prefix + key, before, after, prefix !== ""]];
  const out = [];
  for (let i = 0; i < Math.max(before.length, after.length); i++) {
    const [a, b, name] = [before[i], after[i], `${prefix}${ROW_NAMES[key]} ${i + 1}`];
    if (plain(a) && plain(b)) {
      for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) out.push(...changesIn(k, a[k], b[k], name + " › "));
    } else if (!same(a, b)) out.push([name, a, b, true]);
  }
  return out;
}
const MAX_PREVIEW_ROWS = 50; // per section

async function togglePreview(p, card, btn) {
>>>>>>>
<<<<<<<
        if (!(key in cur)) rows.push(diffRow(key, null, val));
        else if (JSON.stringify(cur[key]) !== JSON.stringify(val)) rows.push(diffRow(key, cur[key], val));
=======
        if (!(key in cur)) rows.push([key, null, val]);
        else rows.push(...changesIn(key, cur[key], val));
>>>>>>>
<<<<<<<
      for (const r of rows) box.appendChild(r);
=======
      for (const r of rows.slice(0, MAX_PREVIEW_ROWS)) box.appendChild(diffRow(...r));
      if (rows.length > MAX_PREVIEW_ROWS) box.appendChild(el("div", { class: "muted" }, `…and ${rows.length - MAX_PREVIEW_ROWS} more`));
>>>>>>>
```

```python file=test_preset_transfer.py
<<<<<<<

    # ---------- presets hold race settings only ----------
=======

    def test_entry_list_details_survive_the_round_trip(self):
        """Save, export, import and apply keep every entry setting but the admin tick (#16)."""
        entries = [
            {"drivers": [{"playerID": "S1", "firstName": "Zoë", "nationality": 14, "futureKey": [1, None]},
                         {"playerID": "", "firstName": "No", "lastName": "Id", "nationality": 86}],
             "overrideDriverInfo": 1, "overrideCarModelForCustomCar": 0, "customCar": "a.json",
             "isServerAdmin": 1, "futureKey": {"a": 1}},
            {"drivers": [{"playerID": "S2", "nationality": -1}], "overrideDriverInfo": 0,
             "overrideCarModelForCustomCar": 1, "isServerAdmin": 0},
            {"drivers": [{"playerID": "S3"}], "isServerAdmin": 0},  # all three settings missing
        ]
        body = {"name": "details", "configs": {
            "entrylist": {"entries": entries, "forceEntryList": 0},
            "bop": {"entries": [{"track": "spa", "carModel": 1, "futureKey": 1}]},
            "event": {"track": "spa", "sessions": [{"sessionType": "P", "futureKey": 1}]}}}
        self.assertEqual(self.client.post("/api/presets", json=body).status_code, 200)
        r = self.upload(self.export("details").content)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.client.post("/api/presets/imported/apply").status_code, 200)
        self.assertEqual(main.store.read("entrylist")["entries"], [{**e, "isServerAdmin": 0} for e in entries])
        for section, key in (("bop", "entries"), ("event", "sessions")):
            self.assertEqual(main.store.read(section)[key], body["configs"][section][key])

    # ---------- presets hold race settings only ----------
>>>>>>>
```

## 6. Tests

`test_preset_transfer.py` gets one case, in section 5.4.

**For the test plan**, through `qa_page.js`. Dispatch an `input` event after setting a tick box or a list by hand, as a browser does; the helper `pick()` does not.

| Area | Checks |
| --- | --- |
| Keeping | An entry list with every hidden setting, unknown keys on car and driver, a driver with an empty first name, a driver without a Steam ID, `true` flags and a car without drivers: the file is identical after an unedited save, and after a second one. The same for BoP rows and sessions with unknown and missing keys |
| Table 3.3 | One check per line, including `null`, `"5"`, `"abc"`, a flag of 2, and a repair by changing the field and back |
| Rows | Delete a row above one with hidden settings. Add a row, save, change it, save again. Empty it, save. A new row with only a nationality, or only a category, is kept |
| New fields | The shown value for 1, 0, `true`, `false`, -1, missing and `null`. All 85 codes against section 5.2. The line and the note appear and disappear |
| -1 | The form keeps it, the save is refused by name, the file is unchanged; picking Off saves |
| Both views | Edit a hidden setting in Advanced JSON, save, switch to Form, save: nothing undone |
| Import and export | Form save, save preset, export, import under a new name, apply over a different list: the entry list is equal apart from `isServerAdmin`, which is 0. Import with -1 is refused by name and saves nothing. A driver without a Steam ID, a nationality of 86 and missing settings survive |
| Preview | One line for one changed nationality, with row names; "No changes" after Apply; more than 50 changes end with "…and N more"; HTML in a name is shown as text |
| Browser | Driver table and note at 375px and at about 800px; the tip on Nationality; keyboard use of the new fields |

**Older checks this contradicts:**

| Plan | Check | Expect instead |
| --- | --- | --- |
| `track-car-lists-test-plan.md` | E6 "new card in the file" | The same without `"lastName": ""` and `"shortName": ""`, because empty names of a new driver are left out |

Browser steps of the older plans were not run on the prototype.

## 7. Existing issues nearby

- **#27:** see section 1. Once -1 is accepted, the form needs no change.
- **#17:** an empty list still saves a starting row.
- **#8:** solved for rows, where text in a number field is now kept and refused. Top-level fields still lose it.
- **#18:** a form that failed to load still saves an empty list over the file.
- **#20:** applying an imported preset still clears Server Admin ticks; the preview now shows each one.
- **#22:** Advanced JSON still does not ask before nested settings are removed.
- **Force Entry List** is still written as 0 when it is missing, like the other top-level tick boxes.

## 8. Definition of done

- Sections 3.3 and 3.4 hold, and the four commits are separate and in order.
- The Python tests and all test plans pass, with the older checks of section 6 corrected.
- No new dependency and no version bump. The parent project gets only the `app/` and README changes.
