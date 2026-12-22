# Track and car lists: technical design

Status: implemented on 2026-12-21, not yet merged. Written against commit `8362c4b`. Solves [issue #4](https://github.com/Crooked-One/matts-acc-manager/issues/4).

Test plan: [track-car-lists-test-plan.md](track-car-lists-test-plan.md).

**Changed since by [issue #5](https://github.com/Crooked-One/matts-acc-manager/issues/5)** ([value-ranges-design.md](value-ranges-design.md)). This document describes issue #4 as it was built. Two things in it are no longer true: the label "(not in list)" is now "(Custom Value)", and cloud level, weather randomness and day are refused outside their limits.

## 1. Summary

The track list and the car list match the current game: 25 tracks and 54 cars, in GT3, GT4, GT2, GTC and TCX.

A form never replaces a value just because its list does not have it. The list shows the value as it is, for example `some_new_track (not in list)`, and saving keeps it. A setting that the file does not have shows `(not set)` and stays absent. Both hold for every list in the forms, not only for tracks and cars.

**Out of scope:** value ranges ([issue #5](https://github.com/Crooked-One/matts-acc-manager/issues/5)); limiting track, car model or car group in the save check; the driver category numbers, which are wrong today (section 7); keys that the row editors drop (section 7).

## 2. Decisions

| Topic | Decision | Decided by |
| --- | --- | --- |
| Value not in a list | Shown as it is with "(not in list)", kept on save. | User (issue #4) |
| Save check | Unchanged. Track, car model and car group are not limited to the lists. A value outside them warns and never fails (decided for #3); the "(not in list)" label is that warning. | User (#3); the label as warning is Design |
| Which lists | All nine in the forms (section 5.2). One helper builds them, so they behave alike. | Design |
| Nearest cloud level | Removed. Today 0.37 is shown as 0.4 and saved as 0.4. It is now shown as `0.37 (not in list)` and kept. The handbook itself recommends in-between values such as 0.25-0.35. | Design |
| Missing setting | `(not set)`, and the save leaves it out. Today the first option is written. `null` counts as missing, as it already does for top-level settings. | Design |
| Number written as text | Read as that number, listed or not: `"3"` shows Audi R8 LMS and saves `3`. The save check refuses the text form, so keeping it would block the save. The number fields already convert in the same way. | Design |
| Any other wrong type | Shown as JSON and kept, for example `true (not in list)`. The save check refuses it and names the setting. The user then picks a value. | Design |
| Place of the extra option | Last, so the sorted list and "Any (driver chooses)" at the top do not move. It is selected, so the user sees it without opening the list. | Design |
| Extra option after another choice | Stays until the form is built again, so the user can go back. | Design |
| Extra option in other rows | Not offered. Each list only adds its own value. | Design |
| Car names | Exactly as in the handbook, like the 18 names already in the app. | Design |
| Car group in the list | Not shown and not stored. Most names include it, and nothing in the app uses it. | Design |
| Track names | Still made from the ID by `prettyName()`, as on the dashboard and in results. | Design |
| Form after a save in Advanced JSON | Rebuilt from what was saved, and the JSON text after a form save. Without this, the form replaces a value just typed in Advanced JSON (section 5.3). | Design |
| Connected drivers | A car that is not in the list shows `Car 99 (not in list)`. Today the chip is left out. | Design |

## 3. Data

### 3.1 Sources

| Short name | Source | Used for |
| --- | --- | --- |
| Handbook | Kunos *ACC Server Admin Handbook* 1.10.2, appendix IX.1, IX.3 and IX.4: [PDF hosted by G-Portal](https://cdn.g-portal.com/ServerAdminHandbook_v8.pdf) | Track IDs, car numbers and names |
| accweb | [accweb](https://github.com/assetto-corsa-web/accweb) `public/src/data/cars.js` and `tracks.js` at `c4e4f37`, another ACC server manager | Second source |
| pit-wall | [pit-wall](https://github.com/simdex-org/pit-wall) `packages/bridge/src/broadcast/models.ts` at `2baf4bd` | Car groups |
| United Corsa | [Car model IDs](https://unitedcorsa.com/en/learn/assetto-corsa-competizione/server-configuration/car-model-ids) and [track keys](https://unitedcorsa.com/en/learn/assetto-corsa-competizione/server-configuration/track-keys) | Third source |
| accdata | [broawp accdata](https://pkg.go.dev/github.com/geniusdex/broawp/accdata), a 2023 snapshot | Car groups up to number 35 and 50-61 |
| FELIXDICIT | [ACC content overview](https://felixdicit.com/acc-content-overview/) | Groups of the DLC cars; which tracks exist |

These lists may partly copy each other, so agreement is not proof that each was checked in the game. Nothing here was tested on a real ACC server.

### 3.2 Tracks

All 24 tracks in the app are correct. One is missing: `red_bull_ring`.

| ID | Shown as | | ID | Shown as |
| --- | --- | --- | --- | --- |
| `barcelona` | Barcelona | | `nurburgring_24h` | Nurburgring 24H |
| `brands_hatch` | Brands Hatch | | `oulton_park` | Oulton Park |
| `cota` | Cota | | `paul_ricard` | Paul Ricard |
| `donington` | Donington | | `red_bull_ring` | Red Bull Ring |
| `hungaroring` | Hungaroring | | `silverstone` | Silverstone |
| `imola` | Imola | | `snetterton` | Snetterton |
| `indianapolis` | Indianapolis | | `spa` | Spa |
| `kyalami` | Kyalami | | `suzuka` | Suzuka |
| `laguna_seca` | Laguna Seca | | `valencia` | Valencia |
| `misano` | Misano | | `watkins_glen` | Watkins Glen |
| `monza` | Monza | | `zandvoort` | Zandvoort |
| `mount_panorama` | Mount Panorama | | `zolder` | Zolder |
| `nurburgring` | Nurburgring | | | |

**`red_bull_ring` is not in the handbook.** Its track table omits it, although the track came with the GT2 pack in January 2024 ([announcement](https://simracingsetup.com/assetto-corsa/acc-gt2-pack-launched-with-red-bull-ring-track/)). The ID is confirmed by accweb ([GT2 pack update](https://github.com/assetto-corsa-web/accweb/pull/269)) and United Corsa. To check it on a real server: set a wrong track, and the server prints its track IDs in the log (handbook, `track`).

IDs with a year, such as `monza_2020`, were removed in handbook 1.8.0. They are not added; an old file that has one shows it as not in the list.

### 3.3 Cars

The handbook, accweb, pit-wall and United Corsa have the same 54 numbers. Accweb's names are the handbook's, apart from brackets around the year of 35. The handbook lists no group per car; groups come from pit-wall, and accdata agrees on every car it has. `-1` means any car and is not a model number.

| Number | Name (handbook) | Group |
| --- | --- | --- |
| 0 | Porsche 991 GT3 R | GT3 |
| 1 | Mercedes-AMG GT3 | GT3 |
| 2 | Ferrari 488 GT3 | GT3 |
| 3 | Audi R8 LMS | GT3 |
| 4 | Lamborghini Huracan GT3 | GT3 |
| 5 | McLaren 650S GT3 | GT3 |
| 6 | Nissan GT-R Nismo GT3 2018 | GT3 |
| 7 | BMW M6 GT3 | GT3 |
| 8 | Bentley Continental GT3 2018 | GT3 |
| 9 | Porsche 991II GT3 Cup | GTC |
| 10 | Nissan GT-R Nismo GT3 2017 | GT3 |
| 11 | Bentley Continental GT3 2016 | GT3 |
| 12 | Aston Martin V12 Vantage GT3 | GT3 |
| 13 | Lamborghini Gallardo R-EX | GT3 |
| 14 | Jaguar G3 | GT3 |
| 15 | Lexus RC F GT3 | GT3 |
| 16 | Lamborghini Huracan Evo (2019) | GT3 |
| 17 | Honda NSX GT3 | GT3 |
| 18 | Lamborghini Huracan SuperTrofeo | GTC |
| 19 | Audi R8 LMS Evo (2019) | GT3 |
| 20 | AMR V8 Vantage (2019) | GT3 |
| 21 | Honda NSX Evo (2019) | GT3 |
| 22 | McLaren 720S GT3 (2019) | GT3 |
| 23 | Porsche 911II GT3 R (2019) | GT3 |
| 24 | Ferrari 488 GT3 Evo 2020 | GT3 |
| 25 | Mercedes-AMG GT3 2020 | GT3 |
| 26 | Ferrari 488 Challenge Evo | GTC |
| 27 | BMW M2 CS Racing | TCX |
| 28 | Porsche 911 GT3 Cup (Type 992) | GTC |
| 29 | Lamborghini Huracán Super Trofeo EVO2 | GTC |
| 30 | BMW M4 GT3 | GT3 |
| 31 | Audi R8 LMS GT3 evo II | GT3 |
| 32 | Ferrari 296 GT3 | GT3 |
| 33 | Lamborghini Huracan Evo2 | GT3 |
| 34 | Porsche 992 GT3 R | GT3 |
| 35 | McLaren 720S GT3 Evo 2023 | GT3 |
| 36 | Ford Mustang GT3 | GT3 |
| 50 | Alpine A110 GT4 | GT4 |
| 51 | AMR V8 Vantage GT4 | GT4 |
| 52 | Audi R8 LMS GT4 | GT4 |
| 53 | BMW M4 GT4 | GT4 |
| 55 | Chevrolet Camaro GT4 | GT4 |
| 56 | Ginetta G55 GT4 | GT4 |
| 57 | KTM X-Bow GT4 | GT4 |
| 58 | Maserati MC GT4 | GT4 |
| 59 | McLaren 570S GT4 | GT4 |
| 60 | Mercedes-AMG GT4 | GT4 |
| 61 | Porsche 718 Cayman GT4 | GT4 |
| 80 | Audi R8 LMS GT2 | GT2 |
| 82 | KTM XBOW GT2 | GT2 |
| 83 | Maserati MC20 GT2 | GT2 |
| 84 | Mercedes AMG GT2 | GT2 |
| 85 | Porsche 911 GT2 RS CS Evo | GT2 |
| 86 | Porsche 935 | GT2 |

Disagreements and doubts:

- **26, 27, 28 and 30:** [bangbot](https://github.com/DxBang/bangbot) gives these four numbers to different cars. The handbook and the other sources agree with each other, so the handbook's numbers are used.
- **Groups of 36, 80 and 82 to 86:** from pit-wall and, for the six GT2 cars, FELIXDICIT and the GT2 pack announcement. The group of the Ford Mustang GT3 (36) rests on pit-wall and its name. The app does not use groups, so an error here changes nothing.
- **Names** differ in spelling between sources (13 is also "Reiter Engineering R-EX GT3", 14 "Emil Frey Jaguar G3"). Only the number is written to the file.
- **Unused numbers:** 37-49, 54, 62-79 and 81 are in no source.
- **Later content:** the game is at 1.10.4 (December 2025), newer than the handbook. The reports found describe only liveries after the Mustang, but the 1.10.4 release notes were not read.

## 4. Backend

No behaviour changes and no copy of the lists exists there. Only a comment is out of date:

```python file=app/config_rules.py
<<<<<<<
must have; presets hold parts of sections, so they use check() alone. Track,
car model and car group are not limited to the app's lists, because those lists
are incomplete (issue #4).
=======
must have; presets hold parts of sections, so they use check() alone. Track,
car model and car group are not limited to the lists in app.js: the game can
add some at any time, and the forms show a value that is not in a list.
>>>>>>>
```

## 5. Frontend

All in `app/static/app.js`. No CSS or HTML changes.

### 5.1 The lists

```js file=app/static/app.js
<<<<<<<
  "paul_ricard", "silverstone", "snetterton", "spa", "suzuka", "valencia",
  "watkins_glen", "zandvoort", "zolder",
];
=======
  "paul_ricard", "red_bull_ring", "silverstone", "snetterton", "spa",
  "suzuka", "valencia", "watkins_glen", "zandvoort", "zolder",
];
>>>>>>>
<<<<<<<
const CARS = [
  [-1, "Any (driver chooses)"], [12, "Aston Martin V12 Vantage GT3"],
  [3, "Audi R8 LMS"], [11, "Bentley Continental GT3 2016"],
  [8, "Bentley Continental GT3 2018"], [7, "BMW M6 GT3"], [2, "Ferrari 488 GT3"],
  [17, "Honda NSX GT3"], [14, "Jaguar G3"], [13, "Lamborghini Gallardo R-EX"],
  [16, "Lamborghini Huracan Evo (2019)"], [4, "Lamborghini Huracan GT3"],
  [15, "Lexus RC F GT3"], [5, "McLaren 650S GT3"], [1, "Mercedes-AMG GT3"],
  [10, "Nissan GT-R Nismo GT3 2017"], [6, "Nissan GT-R Nismo GT3 2018"],
  [0, "Porsche 991 GT3 R"], [9, "Porsche 991II GT3 Cup"],
];
=======
const CARS = [
  [-1, "Any (driver chooses)"], [50, "Alpine A110 GT4"], [20, "AMR V8 Vantage (2019)"],
  [51, "AMR V8 Vantage GT4"], [12, "Aston Martin V12 Vantage GT3"], [3, "Audi R8 LMS"],
  [19, "Audi R8 LMS Evo (2019)"], [80, "Audi R8 LMS GT2"], [31, "Audi R8 LMS GT3 evo II"],
  [52, "Audi R8 LMS GT4"], [11, "Bentley Continental GT3 2016"],
  [8, "Bentley Continental GT3 2018"], [27, "BMW M2 CS Racing"], [30, "BMW M4 GT3"],
  [53, "BMW M4 GT4"], [7, "BMW M6 GT3"], [55, "Chevrolet Camaro GT4"], [32, "Ferrari 296 GT3"],
  [26, "Ferrari 488 Challenge Evo"], [2, "Ferrari 488 GT3"], [24, "Ferrari 488 GT3 Evo 2020"],
  [36, "Ford Mustang GT3"], [56, "Ginetta G55 GT4"], [21, "Honda NSX Evo (2019)"],
  [17, "Honda NSX GT3"], [14, "Jaguar G3"], [57, "KTM X-Bow GT4"], [82, "KTM XBOW GT2"],
  [13, "Lamborghini Gallardo R-EX"], [16, "Lamborghini Huracan Evo (2019)"],
  [33, "Lamborghini Huracan Evo2"], [4, "Lamborghini Huracan GT3"],
  [29, "Lamborghini Huracán Super Trofeo EVO2"], [18, "Lamborghini Huracan SuperTrofeo"],
  [15, "Lexus RC F GT3"], [58, "Maserati MC GT4"], [83, "Maserati MC20 GT2"],
  [59, "McLaren 570S GT4"], [5, "McLaren 650S GT3"], [22, "McLaren 720S GT3 (2019)"],
  [35, "McLaren 720S GT3 Evo 2023"], [84, "Mercedes AMG GT2"], [1, "Mercedes-AMG GT3"],
  [25, "Mercedes-AMG GT3 2020"], [60, "Mercedes-AMG GT4"], [10, "Nissan GT-R Nismo GT3 2017"],
  [6, "Nissan GT-R Nismo GT3 2018"], [61, "Porsche 718 Cayman GT4"],
  [85, "Porsche 911 GT2 RS CS Evo"], [28, "Porsche 911 GT3 Cup (Type 992)"],
  [23, "Porsche 911II GT3 R (2019)"], [86, "Porsche 935"], [0, "Porsche 991 GT3 R"],
  [9, "Porsche 991II GT3 Cup"], [34, "Porsche 992 GT3 R"],
];
>>>>>>>
```

Keep both lists sorted by the shown name, ignoring case and accents, with "Any (driver chooses)" first.

### 5.2 One helper for every list

`pickList(options, value)` builds the `<select>`. `pickedValue(select)` returns the JSON value itself, not the text in the DOM. That is what keeps a value's type: today a car group of `"123"` is saved as the number 123.

```js file=app/static/app.js
<<<<<<<
/* Small "i" icon with a hover/focus tooltip. */
=======
/* `value` as a list with these options reads it. In a list of numbers, a number written as
   text is that number; null counts as missing. Everything else stays as it is. */
function listValue(options, value) {
  if (value === null) return undefined;
  const numeric = typeof options[0][0] === "number";
  return numeric && typeof value === "string" && /^\s*-?\d+(\.\d+)?\s*$/.test(value) ? Number(value) : value;
}

/* Label of a value that no option has, e.g. "red_bull_ring (not in list)". Text that would be
   unclear on its own ("", " spa") and other types are shown as JSON. */
function notInList(value, numeric) {
  const plain = !numeric && typeof value === "string" && value !== "" && value === value.trim();
  const text = plain ? value : JSON.stringify(value);
  return `${text.length > 40 ? text.slice(0, 39) + "…" : text} (not in list)`;
}

/* A <select> for [[value, label], …] that never changes the value it was given: a value that is
   not in the list, or is missing, gets its own option at the end. Read it with pickedValue(). */
function pickList(options, value, attrs = {}) {
  const sel = el("select", attrs);
  const current = listValue(options, value);
  const add = (v, label) => {
    const o = el("option", { value: v === undefined ? "" : String(v) }, label);
    o._value = v;
    sel.appendChild(o);
    if (v === current) o.selected = true;
  };
  for (const [v, label] of options) add(v, label);
  if (!options.some(([v]) => v === current)) {
    add(current, current === undefined ? "(not set)" : notInList(current, typeof options[0][0] === "number"));
  }
  return sel;
}

/* The chosen value with its own type. undefined means "(not set)": leave the key out. */
function pickedValue(sel) {
  return sel.selectedOptions[0]?._value;
}

/* Small "i" icon with a hover/focus tooltip. */
>>>>>>>
```

| List | Today, when the value is not in the list | New rows and cards start with |
| --- | --- | --- |
| Server: Car Group | First option (FreeForAll) | |
| Race Weekend: Track | First option (Barcelona) | |
| Race Weekend: Cloud Level, Weather Randomness | Nearest number; Clear or 0 when missing | |
| Race Weekend, sessions: Type, Day | First option. A missing or 0 day also becomes Friday | Practice, Friday |
| Race Rules: Qualifying Standing | Nearest number; 1 when missing | |
| Entry List: Car | Any. `null` and `""` become 0, the Porsche 991 GT3 R | Any |
| Entry List, drivers: Category | First option (1). The game's Bronze, 0, also becomes 1 | First option |
| Balance of Performance: Track, Car | First option. Car -1 also becomes the first car | First track, first car |

After this change every one of them follows the same rules:

| Value in the file | Shown | Saved |
| --- | --- | --- |
| In the list | Its name | Unchanged |
| Not in the list | `<value> (not in list)` | Unchanged |
| Missing or `null` | `(not set)` | Left out. For the track, the save check then answers "track is missing …" |
| Number as text, in a list of numbers | As that number | As that number |
| Any other type | JSON and `(not in list)` | Unchanged, so the save check refuses it and names the setting |

The Server, Race Weekend and Race Rules forms:

```js file=app/static/app.js
<<<<<<<
      input = el("select", { "data-key": f.key });
      const opts = f.options.map((opt) => (Array.isArray(opt) ? opt : [opt, prettyName(opt)]));
      const num = val == null || val === "" ? NaN : Number(val);
      let exact = false;
      let best = null;
      for (const [v, label] of opts) {
        const o = el("option", { value: v }, label);
        if (String(val) === String(v)) { o.selected = true; exact = true; }
        else if (!Number.isNaN(num) && typeof v === "number") {
          if (best == null || Math.abs(v - num) < Math.abs(best[0] - num)) best = [v, o];
        }
        input.appendChild(o);
      }
      // Stored value that matches no option (e.g. 0.37): fall back to the nearest numeric level
      if (!exact && best) best[1].selected = true;
=======
      const opts = f.options.map((opt) => (Array.isArray(opt) ? opt : [opt, prettyName(opt)]));
      input = pickList(opts, val, { "data-key": f.key });
>>>>>>>
<<<<<<<
    else if (node.tagName === "SELECT" && node.value !== "" && !Number.isNaN(Number(node.value))) out[f.key] = Number(node.value);
    else out[f.key] = node.value;
    if (out[f.key] === null) delete out[f.key];
=======
    else if (f.type === "select") out[f.key] = pickedValue(node);
    else out[f.key] = node.value;
    if (out[f.key] == null) delete out[f.key];
>>>>>>>
```

Rows and cards. A default parameter now holds the starting values of a **new** row, so an existing row that lacks a setting is not given one:

```js file=app/static/app.js
<<<<<<<
function addSessionRow(tbody, s = {}) {
  const tr = el("tr");
  const mk = (opts, val) => {
    const sel = el("select", { class: "sess-field" });
    for (const [v, label] of opts) {
      const o = el("option", { value: v }, label);
      if (String(val) === String(v)) o.selected = true;
      sel.appendChild(o);
    }
    return sel;
  };
  const tdType = el("td"); tdType.appendChild(mk(SESSION_TYPES, s.sessionType || "P")); tdType.firstChild.dataset.role = "type";
  const tdDay = el("td"); tdDay.appendChild(mk(SESSION_DAYS, s.dayOfWeekend || 1)); tdDay.firstChild.dataset.role = "day";
=======
function addSessionRow(tbody, s = { sessionType: "P", dayOfWeekend: 1 }) {
  const tr = el("tr");
  const tdType = el("td", {}, pickList(SESSION_TYPES, s.sessionType, { class: "sess-field", "data-role": "type" }));
  const tdDay = el("td", {}, pickList(SESSION_DAYS, s.dayOfWeekend, { class: "sess-field", "data-role": "day" }));
>>>>>>>
<<<<<<<
      sessionType: get("type").value,
      dayOfWeekend: Number(get("day").value),
=======
      sessionType: pickedValue(get("type")), // undefined is left out of the JSON
      dayOfWeekend: pickedValue(get("day")),
>>>>>>>
<<<<<<<
  const entries = Array.isArray(data.entries) && data.entries.length ? data.entries : [{}];
=======
  const entries = Array.isArray(data.entries) && data.entries.length ? data.entries : [undefined]; // one new card
>>>>>>>
<<<<<<<
function addEntryCard(container, e = {}) {
=======
function addEntryCard(container, e = { forcedCarModel: -1 }) {
>>>>>>>
<<<<<<<
  const car = el("select"); car.dataset.role = "car";
  for (const [v, label] of CARS) {
    const o = el("option", { value: v }, label);
    if (Number(e.forcedCarModel) === v) o.selected = true;
    car.appendChild(o);
  }
=======
  const car = pickList(CARS, e.forcedCarModel, { "data-role": "car" });
>>>>>>>
<<<<<<<
  const drivers = Array.isArray(e.drivers) && e.drivers.length ? e.drivers : [{}];
=======
  const drivers = Array.isArray(e.drivers) && e.drivers.length ? e.drivers : [undefined]; // one new row
>>>>>>>
<<<<<<<
function addDriverRow(table, d = {}) {
=======
function addDriverRow(table, d = { driverCategory: DRIVER_CATEGORIES[0][0] }) {
>>>>>>>
<<<<<<<
  const cat = el("select");
  cat.dataset.role = "category";
  for (const [v, label] of DRIVER_CATEGORIES) {
    const o = el("option", { value: v }, label);
    if (Number(d.driverCategory) === v) o.selected = true;
    cat.appendChild(o);
  }
=======
  const cat = pickList(DRIVER_CATEGORIES, d.driverCategory, { "data-role": "category" });
>>>>>>>
<<<<<<<
function addBoPRow(tbody, e = {}) {
  const tr = el("tr");
  const track = el("select");
  for (const t of TRACKS) {
    const o = el("option", { value: t }, prettyName(t));
    if (e.track === t) o.selected = true;
    track.appendChild(o);
  }
  track.dataset.role = "track";
  const car = el("select"); car.dataset.role = "car";
  for (const [v, label] of CARS.filter(([v]) => v >= 0)) {
    const o = el("option", { value: v }, label);
    if (Number(e.carModel) === v) o.selected = true;
    car.appendChild(o);
  }
=======
function addBoPRow(tbody, e = { track: TRACKS[0], carModel: BOP_CARS[0][0] }) {
  const tr = el("tr");
  const track = pickList(TRACKS.map((t) => [t, prettyName(t)]), e.track, { "data-role": "track" });
  const car = pickList(BOP_CARS, e.carModel, { "data-role": "car" });
>>>>>>>
<<<<<<<
const SESSION_DAYS = [[1, "Friday"], [2, "Saturday"], [3, "Sunday"]];
=======
const BOP_CARS = CARS.filter(([v]) => v >= 0); // a BoP row needs one car, not "Any"
const SESSION_DAYS = [[1, "Friday"], [2, "Saturday"], [3, "Sunday"]];
>>>>>>>
<<<<<<<
            drv.driverCategory = Number(g("category").value);
=======
            drv.driverCategory = pickedValue(g("category"));
>>>>>>>
<<<<<<<
        forcedCarModel: Number(q("car").value),
=======
        forcedCarModel: pickedValue(q("car")),
>>>>>>>
<<<<<<<
      return { track: get("track").value, carModel: Number(get("car").value), ballastKg: Number(get("ballast").value), restrictor: Number(get("restrictor").value) };
=======
      return { track: pickedValue(get("track")), carModel: pickedValue(get("car")), ballastKg: Number(get("ballast").value), restrictor: Number(get("restrictor").value) };
>>>>>>>
```

### 5.3 Changing, saving and building again

- **Another value picked:** the save writes it with its own type. The old value stays in the list, so the user can return to it, also after saving the form, which does not rebuild it.
- **Form built again** (page reload, a preset applied, a save in Advanced JSON, or a save that clears a warning): built from the file (since issue #43 also from the text, on switching to Form after changing it), so an extra option that is no longer the value is gone.
- **Rows added or removed:** the other rows and their choices are not touched. "+ Add" uses the starting values in the table above.
- **Refused save:** the form keeps all choices, as today.

**Traps:**

- `null` and `""` turn into 0 with `Number()`, and 0 is a real car. Compare values, never `Number(x)`.
- Read a list only with `pickedValue()`. `select.value` is always text, so `99` and `"99"` look the same, and "(not set)" looks like `""`.
- `for (const e of [undefined]) addEntryCard(c, e)` uses the default parameter; `[{}]` would show "(not set)" on a new card.

**Form and Advanced JSON after a save.** Advanced JSON is the only place to type a value that is not in a list. Today the form is not rebuilt after such a save: with `monza` live, saving `new_track` as JSON and then switching to Form shows Monza, and saving the form writes `monza` back. The other direction has the same problem. After a save, both views must show what was saved:

```js file=app/static/app.js
<<<<<<<
  if (unreadable) formWrap.classList.add("hidden"); // no form until the text is fixed and saved
  else if (name === "entrylist") renderEntryListEditor(formWrap, data);
  else if (name === "bop") renderBoPEditor(formWrap, data);
  else renderFormEditor(formWrap, name, data);
=======
  const buildForm = () => {
    formWrap.innerHTML = "";
    if (name === "entrylist") renderEntryListEditor(formWrap, data);
    else if (name === "bop") renderBoPEditor(formWrap, data);
    else renderFormEditor(formWrap, name, data);
  };
  if (unreadable) formWrap.classList.add("hidden"); // no form until the text is fixed and saved
  else buildForm();
>>>>>>>
<<<<<<<
      if (unreadable || problems) loadConfig(name, tabId); // drop the warning, show the normal form
=======
      if (outdated || problems) loadConfig(name, tabId); // drop the warning, show the normal form
      else {
        // Bring the other view up to date, so that saving it does not undo this save.
        data = out;
        if (inJson) buildForm();
        else ta.value = JSON.stringify(out, null, 2);
      }
>>>>>>>
```

Since [issue #43](https://github.com/Crooked-One/matts-acc-manager/issues/43), switching views carries unsaved changes to the other view, so a save writes what the user sees. Text that is not a JSON object cannot be carried over: the user stays in Advanced JSON and is told why. A view the user did not change leaves the other as it is.

**While a save is running, the tab is locked.** That update must not meet anything the user did after pressing Save. Without a lock, text typed in the other view during a slow save is replaced, with "saved ✓" beside it, and a second save from the other view leaves the form showing something else than the file. The path that reloads the tab, after a file problem was fixed, would also replace the view on screen.

```js file=app/static/app.js
<<<<<<<
  if (tab.file && !(tab.file in loadedData)) loadConfig(tab.file, tab.id);
=======
  // While a tab is saving it stays as it is: renderEditor() updates it afterwards.
  if (tab.file && !(tab.file in loadedData) && !$("#body-" + id).inert) loadConfig(tab.file, tab.id);
>>>>>>>
<<<<<<<
    state.textContent = "saving…";
    try {
      await api("/api/config/" + name, { method: "PUT", body: JSON.stringify({ data: out }) });
      loadedData[name] = out;
=======
    state.textContent = "saving…";
    // Lock the whole tab until the answer is in. The code below replaces the other view, or
    // the whole tab, and must not overwrite anything typed or saved in the meantime.
    body.inert = true;
    const unlock = () => {
      body.inert = false;
      if (document.activeElement === document.body) saveBtn.focus({ preventScroll: true }); // the lock took it away
    };
    try {
      await api("/api/config/" + name, { method: "PUT", body: JSON.stringify({ data: out }) }).finally(unlock);
      const outdated = !(name in loadedData); // unreadable file, or a preset was applied meanwhile
      loadedData[name] = out;
>>>>>>>
```

- `inert` on the tab's body blocks clicks, typing and focus for the view buttons, both views and Save together. Disabling only the buttons would leave the view on screen open to typing, and "Form" is already disabled for an unreadable file, so its state would have to be kept and restored.
- The lock covers only the request. The "Save anyway?" question and the check for invalid JSON come before it. `finally` ends it after a success, a refusal and a network error alike, before the views are updated or the "Not saved" dialog opens.
- The browser takes the focus away from Save when the tab is locked, so it is given back. Keyboard users can go on from there, also after closing the dialog.
- An unreadable file is not in `loadedData`, so opening its tab again would build an unlocked copy during the save. `showTab()` leaves a locked tab as it is. Other tabs can be used normally.
- A preset can be applied in another tab during the save. That clears `loadedData`, so the saved tab is then read from the file again instead of showing what this save sent.
- Nothing is dimmed: most saves take a moment only, and "saving…" is shown beside the button.

### 5.4 Other places that show these values

| Place | Change |
| --- | --- |
| Dashboard, Connected drivers: car | A car that is not in the list is shown (code below). One stored as text keeps its quotes: `"99"` shows `Car "99" (not in list)`, while the forms read it as a number and show `99 (not in list)`. The game writes numbers |
| Dashboard, Track and Server cards | None. They show any track ID and the car group as it is |
| Results: track | None. Shows any track ID. Cars appear only as `carId`, which is not a model number |
| Preset preview | None. Shows values without the lists |
| Presets: save, apply, export, import | None. They copy file values and never go through a form |

```js file=app/static/app.js
<<<<<<<
  const carName = (n) => (CARS.find(([v]) => Number(v) === Number(n)) || [])[1];
=======
  const carName = (n) => (CARS.find(([v]) => v === listValue(CARS, n)) || [])[1] || `Car ${notInList(n, true)}`;
>>>>>>>
<<<<<<<
    if (entry.forcedCarModel != null && Number(entry.forcedCarModel) >= 0 && carName(entry.forcedCarModel)) {
=======
    if (entry.forcedCarModel != null && Number(entry.forcedCarModel) >= 0) {
>>>>>>>
```

File text only reaches the page through `el()`, which makes text nodes, and through the option's `value` attribute.

## 6. Tests

No automated test can reach the forms: the repo has only Python tests and no JavaScript test setup. The checks belong in the test plan, in the browser. The central one: put values outside the lists in the live files, open each of the five forms with lists, press Save without a change, and compare the files with the originals.

Some differences after a save do not come from the lists. They are expected on both the old and the new app:

- Absent on/off settings are written as 0 (or their default), and an absent Meta Data as `""`.
- Absent numbers in a session or a Balance of Performance row are filled in: hour 17, 20 minutes, multiplier 1, ballast and restrictor 0.
- Top-level settings that are `null` are left out, also ones the app does not know.
- The row differences in section 7.

**Verified so far (2026-12-21):** all code in this document was applied to a throwaway copy with `qa_run.py proto` and used in the built-in browser (Chromium) on the disposable QA server.

| Check | Result |
| --- | --- |
| Open and save unchanged, all five forms, with 22 values outside the lists or absent, HTML in the track, and values the save check accepts | Every value and type unchanged. No script ran |
| The same on the app at `8362c4b` | All 22 replaced or filled in, and so were `red_bull_ring` and the cars this design adds, for example `red_bull_ring` by `barcelona`, car 36 by -1, cloud level 0.37 by 0.4 |
| `"3"`, `"99"`, `null` as cars; `"0.3"` as cloud level; `"2"` as day | Read as section 5.2 says; numbers written as numbers |
| `""`, `true`, `[3]`, `{"a":1}`, `"red"` as cars | Shown; save refused with each entry named; file unchanged |
| Another value picked, saved, then the old value picked and saved | Both written correctly |
| Row removed, row added, new card, new session | Other rows unchanged; starting values as before |
| Save in Advanced JSON, switch to Form, save; and the other way round | Nothing undone |
| Track missing | `(not set)`; save refused with "is missing" |
| Preset applied | Forms rebuilt from the file, no extra options left |
| Both lists | 25 tracks and 54 cars plus "Any", no duplicates, sorted, "Any" first |
| 375 px wide | No sideways page scrolling. In table cells the label is cut off ("99 (not i"), as long car names already are |
| `test_config_rules.py`, `test_preset_transfer.py` | 22 and 30 pass |

**Not verified:** Safari, Firefox and phones; the list opened on screen; a real ACC server.

## 7. Existing issues nearby

Already in the code. Do not fix them as part of this change.

- **Driver categories have the wrong numbers.** The handbook (IX.4) has 0 Bronze, 1 Silver, 2 Gold, 3 Platinum. The app has 1 Bronze to 4 Platinum, so picking Silver makes the driver Gold, and Platinum writes 4, which the game does not define. The dashboard has the same error. After this change a real Bronze is kept but shown as `0 (not in list)`. Correcting `DRIVER_CATEGORIES`, and the dashboard's `driver.driverCategory ?`, which hides 0, is a small change of its own. It changes what existing files show, because files written by the app hold the shifted numbers.
- **The Entry List form drops settings it does not show**, on every save: `overrideDriverInfo` is set to 0; `overrideCarModelForCustomCar`, `nationality` and unknown keys are removed. A driver without a first name loses the last name, short name and category too. Balance of Performance rows and sessions also lose unknown keys.
- **Saving an empty list writes a row.** An empty Balance of Performance gets a row for the first track and car with 0 ballast; an empty Entry List gets a blank card.
- **After a load error other than an unreadable file**, the forms start empty and saving writes over the live file (also in the #3 design). The lists now show `(not set)`, so Race Weekend is refused for its missing track. The other tabs are not protected.

## 8. Definition of done

- The code in sections 4 and 5 is applied: `python3 docs/qa_run.py apply docs/track-car-lists-design.md`.
- The test plan and both Python test files pass.
- Listed values, new rows and unknown top-level keys save as before.
- No new dependencies. No version bump. The README does not mention the lists and needs no change.
