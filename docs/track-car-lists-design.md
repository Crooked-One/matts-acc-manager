# Track and car lists: technical design

Status: implemented on 2026-12-21, released in v0.3.0. Written against commit `8362c4b`. Solves [issue #4](https://github.com/Crooked-One/matts-acc-manager/issues/4).

Test plan: [track-car-lists-test-plan.md](track-car-lists-test-plan.md).

**Changed since by [issue #5](https://github.com/Crooked-One/matts-acc-manager/issues/5)** ([value-ranges-design.md](value-ranges-design.md)). The label was "(not in list)" and is now "(Custom Value)", and cloud level, weather randomness and day are refused outside their limits. Later changes are named where they apply.

Reviewed: 2026-12-26, trimmed. Sections keep their numbers. The code, the tests and the other sections are in git: `git show a06dde8:docs/track-car-lists-design.md`.

## 1. Summary

The track list and the car list match the current game: 25 tracks and 54 cars, in GT3, GT4, GT2, GTC and TCX.

A form never replaces a value just because its list does not have it. The list shows the value as it is, for example `some_new_track (Custom Value)`, and saving keeps it. A setting that the file does not have shows `(not set)` and stays absent. Both hold for every list in the forms, not only for tracks and cars. The one list with its own name for a missing value shows that instead, `Default (On)` (#16).

**Out of scope:** value ranges ([issue #5](https://github.com/Crooked-One/matts-acc-manager/issues/5)); limiting track, car model or car group in the save check; the driver category numbers, which were wrong then (section 7); keys that the row editors dropped (section 7).

## 2. Decisions

| Topic | Decision | Decided by |
| --- | --- | --- |
| Value not in a list | Shown as it is with "(Custom Value)", kept on save. | User (issue #4) |
| Save check | Unchanged. Track, car model and car group are not limited to the lists. A value outside them warns and never fails (decided for #3); the "(Custom Value)" label is that warning. | User (#3); the label as warning is Design |
| Which lists | All nine in the forms then (section 5.2), and those added since (#16, #73). One helper builds them, so they behave alike. | Design |
| Nearest cloud level | Removed. Today 0.37 is shown as 0.4 and saved as 0.4. It is now shown as `0.37 (Custom Value)` and kept. The handbook itself recommends in-between values such as 0.25-0.35. | Design |
| Missing setting | `(not set)`, and the save leaves it out. Today the first option is written. `null` counts as missing, as it already does for top-level settings. | Design |
| Number written as text | Read as that number, listed or not: `"3"` shows Audi R8 LMS and saves `3`. The save check refuses the text form, so keeping it would block the save. The number fields already convert in the same way. | Design |
| Any other wrong type | Shown as JSON and kept, for example `true (Custom Value)`. The save check refuses it and names the setting. The user then picks a value. | Design |
| Place of the extra option | Last, so the sorted list and "Any (driver chooses)" at the top do not move. It is selected, so the user sees it without opening the list. | Design |
| Extra option after another choice | Stays until the form is built again, so the user can go back. | Design |
| Extra option in other rows | Not offered. Each list only adds its own value. | Design |
| Car names | Exactly as in the handbook, like the 18 names already in the app. | Design |
| Car group in the list | Not shown and not stored. Most names include it, and nothing in the app uses it. | Design |
| Track names | Still made from the ID by `prettyName()`, as on the dashboard and in results. | Design |
| Form after a save in Advanced JSON | Rebuilt from what was saved, and the JSON text after a form save. Without this, the form replaces a value just typed in Advanced JSON (section 5.3). | Design |
| Connected drivers | A car that is not in the list shows `Car model 99` (#51). Before, the chip was left out. | Design |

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

No behaviour changes and no copy of the lists exists there.

## 5. Frontend

All in `app/static/app.js`. No CSS or HTML changes.

### 5.1 The lists

Keep both lists sorted by the shown name, ignoring case and accents, with "Any (driver chooses)" first.

### 5.2 One helper for every list

`pickList(options, value)` builds the `<select>`. `pickedValue(select)` returns the JSON value itself, not the text in the DOM. That is what keeps a value's type: today a car group of `"123"` is saved as the number 123.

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
| Not in the list | `<value> (Custom Value)` | Unchanged |
| Missing or `null` | `(not set)` | Left out. For the track, the save check then answers "track is missing …" |
| Number as text, in a list of numbers | As that number | As that number |
| Any other type | JSON and `(Custom Value)` | Unchanged, so the save check refuses it and names the setting |

Rows and cards: only a **new** row gets starting values, so an existing row that lacks a setting is not given one.

### 5.3 Changing, saving and building again

- **Another value picked:** the save writes it with its own type. The old value stays in the list, so the user can return to it, also after saving the form, which does not rebuild it.
- **Form built again** (page reload, a preset applied, a save in Advanced JSON, a save that clears a warning, or one that the server wrote differently from what was sent (#49)): built from the file (since issue #43 also from the text, on switching to Form after changing it), so an extra option that is no longer the value is gone.
- **Rows added or removed:** the other rows and their choices are not touched. "+ Add" uses the starting values in the table above.
- **Refused save:** the form keeps all choices, as today.

**Traps:**

- `null` and `""` turn into 0 with `Number()`, and 0 is a real car. Compare values, never `Number(x)`.
- Read a list only with `pickedValue()`. `select.value` is always text, so `99` and `"99"` look the same, and "(not set)" looks like `""`.
- A new row is built from `undefined`: `addDriverRow(table, undefined)` gets the starting values; `{}` would show "(not set)" on it.

**Form and Advanced JSON after a save.** Advanced JSON is the only place to type a value that is not in a list. Today the form is not rebuilt after such a save: with `monza` live, saving `new_track` as JSON and then switching to Form shows Monza, and saving the form writes `monza` back. The other direction has the same problem. After a save, both views must show what was saved.

Since [issue #43](https://github.com/Crooked-One/matts-acc-manager/issues/43), switching views carries unsaved changes to the other view, so a save writes what the user sees. Text that is not a JSON object cannot be carried over: the user stays in Advanced JSON and is told why. A view the user did not change leaves the other as it is.

**While a save is running, the tab is locked.** That update must not meet anything the user did after pressing Save. Without a lock, text typed in the other view during a slow save is replaced, with "Saved ✓" beside it, and a second save from the other view leaves the form showing something else than the file. The path that reloads the tab, after a file problem was fixed, would also replace the view on screen.

- `inert` on the tab's body blocks clicks, typing and focus for the view buttons, both views and Save together. Disabling only the buttons would leave the view on screen open to typing, and "Form" is already disabled for an unreadable file, so its state would have to be kept and restored.
- The lock covers the request. The check for invalid JSON comes before it. Since #22 the question about what the save removes has a lock of its own, because the browser's Back button could otherwise load the tab again behind the dialog. It ends with any answer. `finally` ends the lock of the request after a success, a refusal and a network error alike, before the views are updated or the "Not saved" dialog opens.
- The browser takes the focus away from Save when the tab is locked, so it is given back. Keyboard users can go on from there, also after closing the dialog.
- A preset that is applied during the save takes the tab out of `loadedData`, so opening it again would build an unlocked copy. `showTab()` leaves a locked tab as it is. Other tabs can be used normally.
- A preset can be applied in another tab during the save. That clears `loadedData`, so the saved tab is then read from the file again instead of showing what this save sent.
- Nothing is dimmed: most saves take a moment only, and "Saving…" is shown beside the button.

### 5.4 Other places that show these values

| Place | Change |
| --- | --- |
| Dashboard, Connected drivers: car | A car that is not in the list is shown, as `Car model 99` (#51) |
| Dashboard, Track and Server cards | None. They show any track ID and the car group as it is |
| Results: track | None. Shows any track ID. Cars appear only as `carId`, which is not a model number |
| Preset preview | Shows the list's name where the list has the value |
| Presets: save, apply, export, import | None. They copy file values and never go through a form |

File text only reaches the page through `el()`, which makes text nodes, and through the option's `value` attribute.

## 6. Tests

In table cells the label `99 (Custom Value)` is cut off, as long car names already are.

The other differences after a save that were expected then, settings that a save added or left out by itself, are gone since #16 and #73. A known setting that is `null` still counts as missing and is left out (section 5.2).

## 7. Existing issues nearby

The issues listed here are fixed: the driver category numbers (#7), settings and keys that the Entry List, Balance of Performance and session rows dropped (#16), a row written for an empty list (#17), and writing over the live file after a load error (a load error now shows no form and no Save).
