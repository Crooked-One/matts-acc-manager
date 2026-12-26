# Value ranges in config files: technical design

Status: approved by the user and implemented on 2026-12-21. Written against commit `1d6ea99`. Fixes [issue #5](https://github.com/Crooked-One/matts-acc-manager/issues/5), the follow-up to [issue #3](https://github.com/Crooked-One/matts-acc-manager/issues/3) ([its design](config-validation-design.md)).

Test plan: [value-ranges-test-plan.md](value-ranges-test-plan.md).

Reviewed: 2026-12-26, trimmed. Sections keep their numbers. The code, the tests and the other sections are in git: `git show bb22f79:docs/value-ranges-design.md`.

## 1. Summary

A number outside its limits, such as `hourOfDay: 40` or `rain: 5`, is refused when a config tab is saved and when a preset is saved, applied, imported or exported. The answer is the problem list from #3, for example "Session 2 › hourOfDay: must be a whole number from 0 to 23". Nothing is written.

The limits come from the Kunos Server Admin Handbook. Where there is evidence that the game accepts more than the handbook says, the wider limit is used, so that working server configs are not refused. Section 3 lists every limit with its source.

The label "(not in list)" in the forms and on the dashboard becomes "(Custom Value)". Since #51 the dashboard shows an unknown car as "Car model 99" instead.

**Worth knowing:**

- **A rating requirement of 100 is refused.** The form allows it today, but the handbook stops at 99. A preset that holds 100 is marked "needs fixing".
- **A live file that is already out of range still opens**, with the #3 warning that lists the problems, and can be corrected in its form. Until then it blocks three things: saving that tab, applying a preset that touches that file (unless the preset replaces the bad value), and saving a preset from the current settings. Bad values that presets never hold, such as those in `configuration.json`, do not block saving a preset.
- **A preset that is out of range cannot be applied or exported.** It can be previewed and deleted. To repair it, set the values in the tabs and save the preset again under the same name, confirming that it replaces the old one.
- **A negative Session Over-Time is refused**, although one second-hand source says that the game reads it as "no over-time" (section 3.3).

**Out of scope:** limits for track, car model and car group; required settings in presets; checks that compare two settings, such as stint time with driving time.

## 2. Decisions

| Topic | Decision | Decided by |
| --- | --- | --- |
| Handbook stricter than the game seems to be | Use the wider limit for ballast, pre-race waiting, formation lap type and track medals | User |
| Limits that only the forms have | Enforce lower limits only. No limit on temperature and latency strategy, no maximum for connections. Max drivers also allows -1 | User |
| Whole numbers | Required where the handbook lists whole values: hour, day, time multiplier, weather randomness, ratings, medals, race number, and formation lap type. `10` and `10.0` pass, `10.5` does not. Cloud level and rain keep decimals | User; formation lap type is Design, by the same rule |
| Qualifying standing, driver category | Not limited. A value outside the list keeps its label, as decided for #4 | User |
| Label | "(Custom Value)" replaces "(not in list)" everywhere. "(not set)" stays | User |
| Cloud level, weather randomness, day | Now refused outside their limits. This replaces the #4 rule for these three. Cloud level `0.37` is still a custom value and saves | User (issue #5) |
| Ratings | -1 to 99, as in the handbook | Design |
| Race number | -1, or 1 to 998. 0 is refused | Design |
| Grid position | -1 or more. Public files often hold -1 and 0 | Design |
| Other settings without a whole-number rule | Decimals still pass, for example ballast 2.5. The handbook does not rule them out | Design |
| Form limits | Changed to match the server's (section 5.1) | Design |
| Files on disk | Never changed or corrected automatically | Design |

## 3. The limits

### 3.1 Sources

- **HB**: [Server Admin Handbook 1.10.2](https://cdn.g-portal.com/ServerAdminHandbook_v8.pdf), the newest version found. This is a hosting company's copy of the Kunos document; its settings chapters were read in full. Section numbers are the handbook's.
- **accd**: [a rewrite of the server](https://github.com/renaudallard/assettocorsa_competizione_server) (`accd/config.c`, `accd/entrylist.c`, README). Its author describes what the Kunos 1.10.2 program does. Second-hand.
- **accweb**: [a server manager](https://github.com/assetto-corsa-web/accweb); the ranges in its form labels.
- **SRA**: [changelog of the SimRacingAlliance server manager](https://accsm2.simracingalliance.com/changelog), version 1.2.14.
- **Files**: 174 config files in public GitHub repositories, found through code search. They show what people write, not that the game honours it.
- **Form**: the limit in this app's form at `1d6ea99`. The app's own, without a source.

Nothing was tried on a real ACC server.

### 3.2 Every enforced limit

| File | Setting | Accepted | Whole | Source |
| --- | --- | --- | --- | --- |
| configuration | `maxConnections` | 1 or more | | Form. HB III.2.1: "any high number", so the form's maximum of 200 goes |
| settings | `maxCarSlots` | 1 or more | | Form. HB III.2.2 names 30 for public servers only; files go to 60 |
| settings | `trackMedalsRequirement` | -1 to 3 | yes | HB III.2.2: 0, 1, 2, 3. accweb: -1 to 3 |
| settings | `safetyRatingRequirement` | -1 to 99 | yes | HB III.2.2 |
| settings | `racecraftRatingRequirement` | -1 to 99 | yes | HB III.2.2 |
| settings | `formationLapType` | 0 to 5 | yes | HB III.2.2: 0, 1, 3. accd: 4 and 5 also run, 2 is treated as 3. SRA offers two more types |
| event | `preRaceWaitingTimeSeconds` | 5 or more | | HB III.2.3: "Cannot be less than 30s". accd: the game raises lower values to 5 (private) or 80 (public) and runs |
| event | `sessionOverTimeSeconds` | 0 or more | | Form (see 3.3) |
| event | `postQualySeconds` | 0 or more | | Form. HB III.2.3 advises against 0 but does not forbid it |
| event | `postRaceSeconds` | 0 or more | | Form |
| event | `cloudLevel` | 0 to 1 | | HB III.2.3. It lists steps of 0.1 but its own examples (IV.3) use 0.25 and 0.45 |
| event | `rain` | 0 to 1 | | HB III.2.3; example 0.45 in IV.3 |
| event | `weatherRandomness` | 0 to 7 | yes | HB III.2.3 |
| event, session | `hourOfDay` | 0 to 23 | yes | HB III.2.3 |
| event, session | `dayOfWeekend` | 1 to 3 | yes | HB III.2.3 |
| event, session | `timeMultiplier` | 0 to 24 | yes | HB III.2.3 |
| event, session | `sessionDurationMinutes` | 1 or more | | Form |
| eventRules | `pitWindowLengthSec` | -1 or more | | Form. HB III.2.4: -1 turns it off |
| eventRules | `driverStintTimeSec` | -1 or more | | Form. HB III.2.4: -1 turns it off |
| eventRules | `maxTotalDrivingTime` | -1 or more | | Form. HB III.2.4: -1 turns it off |
| eventRules | `mandatoryPitstopCount` | 0 or more | | Form. HB III.2.4: 0 turns it off |
| eventRules | `maxDriversCount` | -1, or 1 or more | | Form for 1 or more. Files: five of one league use -1 |
| eventRules | `tyreSetCount` | 1 or more | | Form |
| assistRules | `stabilityControlLevelMax` | 0 to 100 | | HB III.2.5: a percentage, 0 removes it, default 100. Form |
| entrylist, entry | `raceNumber` | -1, or 1 to 998 | yes | HB VI |
| entrylist, entry | `defaultGridPosition` | -1 or more | | HB VI: 1 or more sets it; its example has -1. Files: -1 and 0 |
| entrylist, entry | `ballastKg` | -40 to 100 | | HB VI: 0 to 100. accd and SRA: -40 to 40 |
| entrylist, entry | `restrictor` | 0 to 20 | | HB VI |
| bop, entry | `ballastKg` | -40 to 100 | | No range in HB VI.3. Files: a [copy of the Low Fuel Motorsport list](https://github.com/light-speed-racing/discord-bot/blob/8bc6047bd8c3bc79e74ab417afb57344d7198c60/src/data/acc-lfm-bop.json) goes from -40 to 40, with 681 negative lines of 988 |
| bop, entry | `restrictor` | 0 to 20 | | No range in HB VI.3; the range of the entry list and of `/restrictor` (HB V) is used. accd: the same |

Ports (1 to 65535) and on/off settings keep their rules from #3, except that `overrideCarModelForCustomCar` may also be -1 (#27). Without limits: `ambientTemp` (HB gives none; accd says the game corrects it to 12-45, and a public file holds 5), `latencyStrategy` (not in HB), `qualifyStandingType`, `driverCategory`, `forcedCarModel`, `carModel`, `nationality` and `configVersion`. They must still be numbers, as in #3. Settings the app does not know may hold anything.

### 3.3 Where the evidence is weak

- **Ballast:** HB says 0 to 100, others say -40 to 40. The limit covers both. If accd is right, the game treats 41 to 100 as 40.
- **Formation lap type 4 and 5, and waiting times from 5 to 29:** each rests mainly on accd. The app accepts them and the form hints name the handbook's values.
- **Session Over-Time:** a comment in accd says that the game reads a negative value as "over-time off". The handbook does not mention this, the form does not allow it and none of the public files uses it. It is refused, as part of "lower limits only". Accepting it later is one changed number.
- **Decimals in whole-number settings:**
  - Hour, direct evidence: in a [forum thread of February 2022](https://www.overtake.gg/threads/accserver-hourofday-half-hour-increments.219474/) someone running accServer tried "commas, dots and quotation marks" and could not get a session to start at 20:15 or 20:30. This is one user's report, with no reply visible in the text that was read.
  - Hour, day and time multiplier, second-hand: accd reads them with `json_obj_get_int` (`accd/config.c`, lines 635 to 637), which cuts the decimals off, so 10.5 would be 10.
  - Other tools also store them as integers, for example accweb, CEKPET/ACCServerManager and avelinocneto/ACC-Dedicated-Server-GUI.
  - Weather randomness, ratings, medals, race number and formation lap type: only the handbook's lists of whole values.
- **Public files:** of the 174, the only ones that these limits newly refused (2026-12-21) were two entry lists with race number 999, both test data of accd.

## 4. Backend

In the backend only `app/config_rules.py` changes. All five paths already use `check()`, and so do the preset list and the tab warning, so no caller changes.

A limit is a new kind in `ROWS`: a `Limits` value in place of a word such as `"number"`. The message is made from the limits, so the two cannot disagree.

The messages, one per form:

| Limits | Message |
| --- | --- |
| both | `must be a whole number from 0 to 23`, `must be a number from 0 to 1` |
| lower only | `must be a number of 5 or more` |
| with an extra value | `must be -1 or a whole number from 1 to 998`, `must be -1 or a number of 1 or more` |

A wrong type gets the same message as a value out of range, so `"hot"` for `rain` now says "must be a number from 0 to 1" instead of "must be a number".

Requests, answers and status codes are those of #3 (422 with `message`, `problems`, `count`).

**Traps:**

- `-1` and `0` are often valid "off" values. Do not raise a lower limit to 1 because the form shows a blank field for them.
- Test a limit with the value on it and the value just outside, not only with a huge one.
- Python treats `True` as 1. `_ok()` rejects it before `allow()` is called; keep that order.

## 5. Frontend

### 5.1 Form limits

`min` and `max` in the forms are hints for the browser. Saving a form does not check them; the server does. They change so that the two agree:

| Field | Today | New |
| --- | --- | --- |
| Min Safety Rating, Min Racecraft Rating | -1 to 100 | -1 to 99 |
| Min Track Medals | 0 or more | -1 to 3 |
| Formation Lap Type | 0 to 3 | 0 to 5, and a hint that names the handbook's types |
| Latency Strategy | 0 or more | no limit |
| Max Connections | 1 to 200 | 1 or more |
| Ambient Temperature | -10 to 60 | no limit |
| Pre-Race Waiting | 30 or more | 5 or more; the hint still names 30 |
| Max Drivers per Car | 1 or more | -1 or more |
| Ballast, Entry List | 0 to 100 | -40 to 100, and the hint says "-40 to 100" instead of "0–100" (the hint was added during implementation) |
| Ballast, Balance of Performance | 0 or more | -40 to 100 |

All others already agree. Race number and grid position keep `min: 1`: an empty field means "auto" there, and the form shows -1 as empty.

`min` cannot express that Max Drivers per Car takes -1 but not 0, so the form says at the field that 0 is not accepted.

### 5.2 The label

`notInList()` makes every "(not in list)" text, so one string changes all of them: the lists in the forms (`99 (Custom Value)`). An unknown car on the dashboard shows as `Car model 99` since #51. "(not set)" is unchanged.

The label only says that the app's list does not have the value. A weather randomness of 9 in a hand-edited file shows as `9 (Custom Value)` and is still refused; the warning above the form says so.

### 5.3 Behaviour that needs no code

| Situation | What happens |
| --- | --- |
| Save with a value out of range | The #3 dialog lists the problems. The form keeps what was typed |
| Tab opened on a file that is out of range | The #3 warning lists the problems. The form shows the values and can fix them. After a save the warning is gone |
| Cloud level, weather randomness or day outside the limits | The list shows the value as its last, selected option, and saving it is refused by name. The user picks another |
| Session minutes or Max Connections left empty | An emptied number in a session row is sent as empty text, so the save check refuses it and names the setting. An empty Max Connections is refused as missing, as today |
| Preset out of range | Marked "needs fixing" in the list. Apply and Export show the problems |
| Import of a file out of range | Refused with the problems. No preset is created |

## 7. Existing issues nearby

Not part of this change.

- There is no way to edit a preset. One that needs fixing is saved again from the tabs, or deleted.
