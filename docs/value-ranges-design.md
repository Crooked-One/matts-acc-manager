# Value ranges in config files: technical design

Status: approved by the user and implemented on 2026-12-21. Written against commit `1d6ea99`. Fixes [issue #5](https://github.com/Crooked-One/matts-acc-manager/issues/5), the follow-up to [issue #3](https://github.com/Crooked-One/matts-acc-manager/issues/3) ([its design](config-validation-design.md)).

Test plan: [value-ranges-test-plan.md](value-ranges-test-plan.md).

## 1. Summary

A number outside its limits, such as `hourOfDay: 40` or `rain: 5`, is refused when a config tab is saved and when a preset is saved, applied, imported or exported. The answer is the problem list from #3, for example "Session 2 › hourOfDay: must be a whole number from 0 to 23". Nothing is written.

The limits come from the Kunos Server Admin Handbook. Where there is evidence that the game accepts more than the handbook says, the wider limit is used, so that working server configs are not refused. Section 3 lists every limit with its source.

The label "(not in list)" in the forms and on the dashboard becomes "(Custom Value)".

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

Ports (1 to 65535) and on/off settings keep their rules from #3. Without limits: `ambientTemp` (HB gives none; accd says the game corrects it to 12-45, and a public file holds 5), `latencyStrategy` (not in HB), `qualifyStandingType`, `driverCategory`, `forcedCarModel`, `carModel`, `nationality` and `configVersion`. They must still be numbers, as in #3. Settings the app does not know may hold anything.

### 3.3 Where the evidence is weak

- **Ballast:** HB says 0 to 100, others say -40 to 40. The limit covers both. If accd is right, the game treats 41 to 100 as 40.
- **Formation lap type 4 and 5, and waiting times from 5 to 29:** each rests mainly on accd. The app accepts them and the form hints name the handbook's values.
- **Session Over-Time:** a comment in accd says that the game reads a negative value as "over-time off". The handbook does not mention this, the form does not allow it and none of the public files uses it. It is refused, as part of "lower limits only". Accepting it later is one changed number.
- **Decimals in whole-number settings:**
  - Hour, direct evidence: in a [forum thread of February 2022](https://www.overtake.gg/threads/accserver-hourofday-half-hour-increments.219474/) someone running accServer tried "commas, dots and quotation marks" and could not get a session to start at 20:15 or 20:30. This is one user's report, with no reply visible in the text that was read.
  - Hour, day and time multiplier, second-hand: accd reads them with `json_obj_get_int` (`accd/config.c`, lines 635 to 637), which cuts the decimals off, so 10.5 would be 10.
  - Other tools also store them as integers, for example accweb, CEKPET/ACCServerManager and avelinocneto/ACC-Dedicated-Server-GUI.
  - Weather randomness, ratings, medals, race number and formation lap type: only the handbook's lists of whole values.

## 4. Backend

Apply with `python3 docs/qa_run.py apply docs/value-ranges-design.md`. In the backend only `app/config_rules.py` changes. All five paths already use `check()`, and so do the preset list and the tab warning, so no caller changes.

A limit is a new kind in `ROWS`: a `Limits` value in place of a word such as `"number"`. The message is made from the limits, so the two cannot disagree.

```python file=app/config_rules.py
<<<<<<<
saving, applying, importing and exporting a preset. It checks the type of each
known setting and a few rules that always hold. Unknown keys pass, so files from
newer game versions still save. check_file() adds the settings a whole live file
must have; presets hold parts of sections, so they use check() alone. Track,
=======
saving, applying, importing and exporting a preset. It checks the type and the
limits of each known setting and a few rules that always hold. Unknown keys pass, so
files from newer game versions still save. check_file() adds the settings a whole live
file must have; presets hold parts of sections, so they use check() alone. Track,
>>>>>>>
<<<<<<<
from typing import Any
=======
from typing import Any, NamedTuple
>>>>>>>
<<<<<<<
def _kinds(**groups: tuple[str, ...]) -> dict[str, str]:
    return {key: kind for kind, keys in groups.items() for key in keys}


# Known keys of each kind of row. A key that is not listed may hold anything.
ROWS: dict[str, dict[str, str]] = {
    "configuration": _kinds(
        port=("udpPort", "tcpPort"),
        number=("maxConnections", "configVersion"),
        flag=("registerToLobby", "lanDiscovery"),
    ),
=======
class Limits(NamedTuple):
    """A number from `low` to `high`, or with no upper limit when `high` is None.
    `whole` refuses 10.5 but not 10.0. `also` is one more value that is accepted."""
    low: float
    high: float | None = None
    whole: bool = False
    also: int | None = None

    def allow(self, value: float) -> bool:
        if value == self.also:
            return True
        return (value >= self.low and (self.high is None or value <= self.high)
                and (not self.whole or value % 1 == 0))

    def expected(self) -> str:
        noun = "a whole number" if self.whole else "a number"
        limits = f"of {self.low} or more" if self.high is None else f"from {self.low} to {self.high}"
        other = "" if self.also is None else f"{self.also} or "
        return f"must be {other}{noun} {limits}"


def _kinds(**groups: tuple[str, ...]) -> dict[str, str | Limits]:
    return {key: kind for kind, keys in groups.items() for key in keys}


# Limits come from the Kunos Server Admin Handbook 1.10.2. Some are wider, because the
# game accepts more: a value that works on a server must never be refused here.
RATING = Limits(-1, 99, whole=True)
BALLAST = Limits(-40, 100)  # the handbook has 0 to 100; real Balance of Performance files go down to -40
RESTRICTOR = Limits(0, 20)

# Known keys of each kind of row. A key that is not listed may hold anything.
ROWS: dict[str, dict[str, str | Limits]] = {
    "configuration": {
        **_kinds(port=("udpPort", "tcpPort"), number=("configVersion",),
                 flag=("registerToLobby", "lanDiscovery")),
        "maxConnections": Limits(1),
    },
>>>>>>>
<<<<<<<
    "settings": _kinds(
        text=("serverName", "adminPassword", "password", "spectatorPassword", "carGroup",
              "centralEntryListPath"),
        number=("maxCarSlots", "trackMedalsRequirement", "safetyRatingRequirement",
                "racecraftRatingRequirement", "formationLapType", "latencyStrategy", "configVersion"),
        flag=("dumpLeaderboards", "dumpEntryList", "isRaceLocked", "isPrePhaseLocked",
              "shortFormationLap", "doDriverSwapBroadcast", "allowAutoDQ", "randomizeTrackWhenEmpty",
              "ignorePrematureDisconnects"),
    ),
    "event": _kinds(
        text=("track", "metaData"),
        number=("preRaceWaitingTimeSeconds", "sessionOverTimeSeconds", "ambientTemp", "cloudLevel",
                "rain", "weatherRandomness", "postQualySeconds", "postRaceSeconds", "configVersion"),
    ),
    "session": {**_kinds(number=("hourOfDay", "dayOfWeekend", "timeMultiplier", "sessionDurationMinutes")),
                "sessionType": SESSION_TYPE},
    "eventRules": _kinds(
        number=("qualifyStandingType", "pitWindowLengthSec", "driverStintTimeSec",
                "mandatoryPitstopCount", "maxTotalDrivingTime", "maxDriversCount", "tyreSetCount",
                "configVersion"),
        flag=("isRefuellingAllowedInRace", "isRefuellingTimeFixed",
              "isMandatoryPitstopRefuellingRequired", "isMandatoryPitstopTyreChangeRequired",
              "isMandatoryPitstopSwapDriverRequired"),
    ),
    "assistRules": _kinds(
        number=("stabilityControlLevelMax", "configVersion"),
        flag=("disableAutosteer", "disableAutoLights", "disableAutoWiper", "disableAutoEngineStart",
              "disableAutoPitLimiter", "disableAutoGear", "disableAutoClutch", "disableIdealLine"),
    ),
    "entrylist": _kinds(flag=("forceEntryList",), number=("configVersion",)),
    "entry": _kinds(
        text=("customCar",),
        number=("raceNumber", "forcedCarModel", "defaultGridPosition", "ballastKg", "restrictor"),
        flag=("overrideDriverInfo", "isServerAdmin", "overrideCarModelForCustomCar"),
    ),
=======
    "settings": {
        **_kinds(
            text=("serverName", "adminPassword", "password", "spectatorPassword", "carGroup",
                  "centralEntryListPath"),
            number=("latencyStrategy", "configVersion"),
            flag=("dumpLeaderboards", "dumpEntryList", "isRaceLocked", "isPrePhaseLocked",
                  "shortFormationLap", "doDriverSwapBroadcast", "allowAutoDQ", "randomizeTrackWhenEmpty",
                  "ignorePrematureDisconnects"),
        ),
        "maxCarSlots": Limits(1),
        "trackMedalsRequirement": Limits(-1, 3, whole=True),
        "safetyRatingRequirement": RATING,
        "racecraftRatingRequirement": RATING,
        "formationLapType": Limits(0, 5, whole=True),  # the handbook has 0, 1 and 3
    },
    "event": {
        **_kinds(text=("track", "metaData"), number=("ambientTemp", "configVersion")),
        "preRaceWaitingTimeSeconds": Limits(5),  # the handbook says 30; the game raises low values itself
        "sessionOverTimeSeconds": Limits(0),
        "postQualySeconds": Limits(0),
        "postRaceSeconds": Limits(0),
        "cloudLevel": Limits(0, 1),
        "rain": Limits(0, 1),
        "weatherRandomness": Limits(0, 7, whole=True),
    },
    "session": {
        "sessionType": SESSION_TYPE,
        "hourOfDay": Limits(0, 23, whole=True),
        "dayOfWeekend": Limits(1, 3, whole=True),
        "timeMultiplier": Limits(0, 24, whole=True),
        "sessionDurationMinutes": Limits(1),
    },
    "eventRules": {
        **_kinds(
            number=("qualifyStandingType", "configVersion"),
            flag=("isRefuellingAllowedInRace", "isRefuellingTimeFixed",
                  "isMandatoryPitstopRefuellingRequired", "isMandatoryPitstopTyreChangeRequired",
                  "isMandatoryPitstopSwapDriverRequired"),
        ),
        "pitWindowLengthSec": Limits(-1),  # -1 turns this and the next two off
        "driverStintTimeSec": Limits(-1),
        "maxTotalDrivingTime": Limits(-1),
        "mandatoryPitstopCount": Limits(0),
        "maxDriversCount": Limits(1, also=-1),
        "tyreSetCount": Limits(1),
    },
    "assistRules": {
        **_kinds(
            number=("configVersion",),
            flag=("disableAutosteer", "disableAutoLights", "disableAutoWiper", "disableAutoEngineStart",
                  "disableAutoPitLimiter", "disableAutoGear", "disableAutoClutch", "disableIdealLine"),
        ),
        "stabilityControlLevelMax": Limits(0, 100),
    },
    "entrylist": _kinds(flag=("forceEntryList",), number=("configVersion",)),
    "entry": {
        **_kinds(
            text=("customCar",),
            number=("forcedCarModel",),
            flag=("overrideDriverInfo", "isServerAdmin", "overrideCarModelForCustomCar"),
        ),
        "raceNumber": Limits(1, 998, whole=True, also=-1),  # -1: the driver chooses
        "defaultGridPosition": Limits(-1),  # below 1: no fixed position
        "ballastKg": BALLAST,
        "restrictor": RESTRICTOR,
    },
>>>>>>>
<<<<<<<
    "bopEntry": _kinds(text=("track",), number=("carModel", "ballastKg", "restrictor")),
=======
    "bopEntry": {**_kinds(text=("track",), number=("carModel",)),
                 "ballastKg": BALLAST, "restrictor": RESTRICTOR},
>>>>>>>
<<<<<<<
def _ok(kind: str, value: Any) -> bool:
=======
def _ok(kind: str | Limits, value: Any) -> bool:
>>>>>>>
<<<<<<<
    if kind == TEXT:
        return isinstance(value, str)
=======
    if isinstance(kind, Limits):
        return number and kind.allow(value)
    if kind == TEXT:
        return isinstance(value, str)
>>>>>>>
<<<<<<<
            out.append(problem(section, prefix + key, EXPECTED[rules[key]]))
=======
            rule = rules[key]
            out.append(problem(section, prefix + key,
                               rule.expected() if isinstance(rule, Limits) else EXPECTED[rule]))
>>>>>>>
```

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

The first block below is the label.

```js file=app/static/app.js
<<<<<<<
/* Label of a value that no option has, e.g. "red_bull_ring (not in list)". Text that would be
=======
/* Label of a value that no option has, e.g. "red_bull_ring (Custom Value)". Text that would be
>>>>>>>
<<<<<<<
  return `${text.length > 40 ? text.slice(0, 39) + "…" : text} (not in list)`;
=======
  return `${text.length > 40 ? text.slice(0, 39) + "…" : text} (Custom Value)`;
>>>>>>>
<<<<<<<
    { key: "safetyRatingRequirement", label: "Min Safety Rating", type: "number", min: -1, max: 100, hint: "-1 = no requirement" },
=======
    { key: "safetyRatingRequirement", label: "Min Safety Rating", type: "number", min: -1, max: 99, hint: "-1 = no requirement" },
>>>>>>>
<<<<<<<
    { key: "racecraftRatingRequirement", label: "Min Racecraft Rating", type: "number", min: -1, max: 100, hint: "-1 = no requirement" },
=======
    { key: "racecraftRatingRequirement", label: "Min Racecraft Rating", type: "number", min: -1, max: 99, hint: "-1 = no requirement" },
>>>>>>>
<<<<<<<
    { key: "trackMedalsRequirement", label: "Min Track Medals", type: "number", min: 0, hint: "Medals earned on this track; 0 = no requirement" },
=======
    { key: "trackMedalsRequirement", label: "Min Track Medals", type: "number", min: -1, max: 3, hint: "Medals earned on this track, up to 3; 0 = no requirement" },
>>>>>>>
<<<<<<<
    { key: "formationLapType", label: "Formation Lap Type", type: "number", min: 0, max: 3, hint: "0-3, see handbook" },
=======
    { key: "formationLapType", label: "Formation Lap Type", type: "number", min: 0, max: 5, hint: "3 = default, with position control; 0 = old limiter lap; 1 = free, private servers only. The handbook does not describe other values" },
>>>>>>>
<<<<<<<
    { key: "latencyStrategy", label: "Latency Strategy", type: "number", min: 0, hint: "0 = default" },
=======
    { key: "latencyStrategy", label: "Latency Strategy", type: "number", hint: "0 = default" },
>>>>>>>
<<<<<<<
    { key: "maxConnections", label: "Max Connections", type: "number", min: 1, max: 200, hint: "Drivers + spectators that may connect" },
=======
    { key: "maxConnections", label: "Max Connections", type: "number", min: 1, hint: "Drivers + spectators that may connect" },
>>>>>>>
<<<<<<<
    { key: "ambientTemp", label: "Ambient Temperature (°C)", type: "number", min: -10, max: 60, hint: "Baseline air temperature; track temperature is simulated from this" },
=======
    { key: "ambientTemp", label: "Ambient Temperature (°C)", type: "number", hint: "Baseline air temperature; track temperature is simulated from this" },
>>>>>>>
<<<<<<<
    { key: "preRaceWaitingTimeSeconds", label: "Pre-Race Waiting (s)", type: "number", min: 30, hint: "Preparation time before the race starts (minimum 30s)" },
=======
    { key: "preRaceWaitingTimeSeconds", label: "Pre-Race Waiting (s)", type: "number", min: 5, hint: "Preparation time before the race starts. The handbook asks for at least 30s" },
>>>>>>>
<<<<<<<
    { key: "maxDriversCount", label: "Max Drivers per Car", type: "number", min: 1, hint: "Drivers sharing one car (endurance)" },
=======
    { key: "maxDriversCount", label: "Max Drivers per Car", type: "number", min: -1, hint: "Drivers sharing one car (endurance)" },
>>>>>>>
<<<<<<<
  const ballast = el("input", { type: "number", min: 0, max: 100, value: e.ballastKg != null ? e.ballastKg : 0 });
=======
  const ballast = el("input", { type: "number", min: -40, max: 100, value: e.ballastKg != null ? e.ballastKg : 0 });
>>>>>>>
<<<<<<<
  const ballast = el("input", { type: "number", min: 0, value: e.ballastKg != null ? e.ballastKg : 0 }); ballast.dataset.role = "ballast";
=======
  const ballast = el("input", { type: "number", min: -40, max: 100, value: e.ballastKg != null ? e.ballastKg : 0 }); ballast.dataset.role = "ballast";
>>>>>>>
<<<<<<<
    mkField("Ballast (kg)", ballast, "0–100"),
=======
    mkField("Ballast (kg)", ballast, "-40 to 100"),
>>>>>>>
```

### 5.2 The label

`notInList()` makes every "(not in list)" text, so one string changes all of them: the lists in the forms (`99 (Custom Value)`) and an unknown car on the dashboard (`Car 99 (Custom Value)`). "(not set)" is unchanged.

The label only says that the app's list does not have the value. A weather randomness of 9 in a hand-edited file shows as `9 (Custom Value)` and is still refused; the warning above the form says so.

### 5.3 Behaviour that needs no code

| Situation | What happens |
| --- | --- |
| Save with a value out of range | The #3 dialog lists the problems. The form keeps what was typed |
| Tab opened on a file that is out of range | The #3 warning lists the problems. The form shows the values and can fix them. After a save the warning is gone |
| Cloud level, weather randomness or day outside the limits | The list shows the value as its last, selected option, and saving it is refused by name. The user picks another |
| Session minutes or Max Connections left empty | An empty number in a session row is sent as 0, so empty minutes are now refused. An empty hour or multiplier is still saved as 0, as today. An empty Max Connections is refused as missing, as today |
| Preset out of range | Marked "needs fixing" in the list. Apply and Export show the problems |
| Import of a file out of range | Refused with the problems. No preset is created |

## 6. Tests

### 6.1 Changes to the README and the automated tests

The first block is the README. The others change two old cases that expect the opposite of this design (section 6.2) and add the new ones.

```markdown file=README.md
<<<<<<<
  - Every save is **checked** first: value types, ports, session types, a practice or
=======
  - Every save is **checked** first: value types and ranges, ports, session types, a practice or
>>>>>>>
```

```python file=test_config_rules.py
<<<<<<<
    def test_values_outside_the_lists_are_stored_as_they_are(self):
        for section, build, setting in self.LIST_SETTINGS:
=======
    def test_values_outside_the_lists_are_stored_as_they_are(self):
        for section, build, setting in self.LIST_SETTINGS:
            if setting.endswith(("cloudLevel", "weatherRandomness", "dayOfWeekend")):
                continue  # these have limits: see LIMITS
>>>>>>>
<<<<<<<
    def test_ports(self):
=======
    # section, name of the row's list or None, setting, accepted values, refused values
    LIMITS = [
        ("configuration", None, "maxConnections", (1, 85, 5000), (0, -1)),
        ("settings", None, "maxCarSlots", (1, 60), (0, -1)),
        ("settings", None, "trackMedalsRequirement", (-1, 0, 3, 3.0), (-2, 4, 1.5)),
        ("settings", None, "safetyRatingRequirement", (-1, 0, 99), (-2, 100, 50.5)),
        ("settings", None, "racecraftRatingRequirement", (-1, 0, 99), (-2, 100, 50.5)),
        ("settings", None, "formationLapType", (0, 1, 2, 3, 4, 5), (-1, 6, 1.5)),
        ("settings", None, "latencyStrategy", (-1, 0, 9), ()),
        ("event", None, "preRaceWaitingTimeSeconds", (5, 30, 300), (4, 0, -1)),
        ("event", None, "sessionOverTimeSeconds", (0, 185), (-1,)),
        ("event", None, "postQualySeconds", (0, 120), (-1,)),
        ("event", None, "postRaceSeconds", (0, 200), (-1,)),
        ("event", None, "ambientTemp", (-30, 5, 70, 21.5), ()),
        ("event", None, "cloudLevel", (0, 0.25, 0.37, 0.30000001192092896, 1, 1.0), (-0.1, 1.01, 5)),
        ("event", None, "rain", (0, 0.0, 0.45, 1), (-0.1, 1.01, 5)),
        ("event", None, "weatherRandomness", (0, 7, 7.0), (-1, 8, 2.5)),
        ("event", "sessions", "hourOfDay", (0, 23, 10.0), (-1, 24, 40, 10.5)),
        ("event", "sessions", "dayOfWeekend", (1, 3), (0, 4, 1.5)),
        ("event", "sessions", "timeMultiplier", (0, 24), (-1, 25, 1.5)),
        ("event", "sessions", "sessionDurationMinutes", (1, 1440, 5000), (0, -5)),
        ("eventRules", None, "qualifyStandingType", (0, 1, 2, 7), ()),
        ("eventRules", None, "pitWindowLengthSec", (-1, 0, 600), (-2,)),
        ("eventRules", None, "driverStintTimeSec", (-1, 0, 4200), (-2,)),
        ("eventRules", None, "maxTotalDrivingTime", (-1, 0, 4200), (-2,)),
        ("eventRules", None, "mandatoryPitstopCount", (0, 5), (-1,)),
        ("eventRules", None, "maxDriversCount", (-1, 1, 5), (-2, 0)),
        ("eventRules", None, "tyreSetCount", (1, 50), (0, -1)),
        ("assistRules", None, "stabilityControlLevelMax", (0, 25, 100), (-1, 101)),
        ("entrylist", "entries", "raceNumber", (-1, 1, 998), (-2, 0, 999, 7.5)),
        ("entrylist", "entries", "defaultGridPosition", (-1, 0, 1, 60), (-2,)),
        ("entrylist", "entries", "ballastKg", (-40, 0, 2.5, 100), (-41, 101)),
        ("entrylist", "entries", "restrictor", (0, 20), (-1, 21)),
        ("bop", "entries", "ballastKg", (-40, 0, 2.5, 100), (-41, 101)),
        ("bop", "entries", "restrictor", (0, 20), (-1, 21)),
    ]

    def limit_cases(self):
        """Section, whole section data, setting as a problem names it, value, whether it is accepted."""
        for section, rows, key, good, bad in self.LIMITS:
            for value, ok in [(v, True) for v in good] + [(v, False) for v in bad]:
                if rows == "sessions":
                    data = {**FORMS["event"], "sessions": [SESSIONS[0], {**SESSIONS[1], key: value}]}
                    name = f"Session 2 › {key}"
                elif rows:
                    data, name = {"entries": [{}, {key: value}]}, f"Entry 2 › {key}"
                else:
                    data, name = {**FORMS[section], key: value}, key
                yield section, data, name, value, ok

    def test_limits_when_a_tab_is_saved(self):
        for section, data, name, value, ok in self.limit_cases():
            with self.subTest(section=section, setting=name, value=value):
                before = self.live()
                r = self.put(section, data)
                if ok:
                    self.assertEqual(r.status_code, 200, r.text)
                    self.assertEqual(self.client.get(f"/api/config/{section}").json(), data)
                else:
                    self.assert_refused(r, name)
                    self.assertEqual(self.live(), before)

    def test_limits_on_every_preset_path(self):
        def upload(configs):
            doc = {"format": "acc-manager-preset", "formatVersion": 1, "preset": {"name": "x"}, "configs": configs}
            return self.client.post("/api/presets/import", data={"name": "in"},
                                    files={"file": ("x.accpreset.json", json.dumps(doc), "application/json")})
        never = ("configuration", "maxCarSlots", "latencyStrategy")  # presets do not hold these
        for section, data, name, value, ok in self.limit_cases():
            if section in never or name in never:
                continue
            with self.subTest(section=section, setting=name, value=value):
                shutil.rmtree(DATA / "presets", ignore_errors=True)
                before = self.live()
                self.preset("old", {section: data})  # as stored before there were limits
                listed = self.client.get("/api/presets").json()["presets"][0].get("problems")
                self.assertEqual(listed, None if ok else 1)
                saved = self.client.post("/api/presets", json={"name": "new", "configs": {section: data}})
                answers = {"save": saved, "import": upload({section: data}),
                           "export": self.client.get("/api/presets/old/export"),
                           "apply": self.client.post("/api/presets/old/apply")}
                for path, r in answers.items():
                    with self.subTest(path):
                        if ok:
                            self.assertEqual(r.status_code, 200, r.text)
                        else:
                            self.assert_refused(r, name)
                if not ok:
                    self.assertEqual(self.live(), before)
                    self.assertEqual([p.name for p in (DATA / "presets").iterdir()], ["old.json"])

    def test_limit_messages(self):
        for section, data, message in (
                ("event", {"rain": 5}, "must be a number from 0 to 1"),
                ("event", {"weatherRandomness": 8}, "must be a whole number from 0 to 7"),
                ("event", {"preRaceWaitingTimeSeconds": 4}, "must be a number of 5 or more"),
                ("eventRules", {"maxDriversCount": 0}, "must be -1 or a number of 1 or more"),
                ("entrylist", {"entries": [{"raceNumber": 0}]}, "must be -1 or a whole number from 1 to 998")):
            with self.subTest(message):
                self.assertEqual([p["message"] for p in check(section, data)], [message])

    def test_live_file_out_of_range_opens_and_can_be_corrected(self):
        bad = {**FORMS["event"], "rain": 5}
        self.corrupt("event", json.dumps(bad))
        self.assertEqual(self.client.get("/api/config/event").json(), bad)
        problems = self.client.get("/api/config/event/problems").json()["problems"]
        self.assertEqual([p["setting"] for p in problems], ["rain"])
        # Blocked until corrected: this tab, presets that touch the file, a preset made from it.
        self.assert_refused(self.put("event", {**bad, "ambientTemp": 20}), "rain")
        self.preset("track", {"event": {"track": "spa"}})
        self.assert_refused(self.client.post("/api/presets/track/apply"), "rain")
        body = {"name": "now", "configs": self.client.get("/api/config").json()}
        self.assert_refused(self.client.post("/api/presets", json=body), "rain")
        # Not blocked: other tabs, presets that do not touch it, a preset that replaces the value.
        self.assertEqual(self.put("bop", FORMS["bop"]).status_code, 200)
        self.preset("bop", {"bop": {"entries": []}})
        self.assertEqual(self.client.post("/api/presets/bop/apply").status_code, 200)
        self.preset("dry", {"event": {"rain": 0}})
        self.assertEqual(self.client.post("/api/presets/dry/apply").status_code, 200)
        self.assertEqual(self.client.get("/api/config/event/problems").json()["count"], 0)

    def test_ports(self):
>>>>>>>
```

```python file=test_preset_transfer.py
<<<<<<<
            "event": {"track": "some_new_track", "cloudLevel": 0.37, "weatherRandomness": 9,
                      "sessions": [{"sessionType": "P", "dayOfWeekend": 0}]},
=======
            "event": {"track": "some_new_track", "cloudLevel": 0.37,
                      "sessions": [{"sessionType": "P"}]},
>>>>>>>
```

### 6.2 Existing checks that contradict this design

**Automated tests** (changed in the blocks above):

| Test | Expects today | New |
| --- | --- | --- |
| `test_config_rules.py`, `test_values_outside_the_lists_are_stored_as_they_are` | cloud level, weather randomness and day save as 99, 0, -1 and 0.37 | These three are left out here. The new `LIMITS` cases cover them: outside the limits is refused, cloud level 0.37 saves. The other seven settings are unchanged |
| `test_preset_transfer.py`, `test_values_outside_the_app_lists_survive` | weather randomness 9 and day 0 survive save, export, import and apply | Both values are removed from the test data. The rest is unchanged |

Neither file contains the text "(not in list)".

**[track-car-lists-test-plan.md](track-car-lists-test-plan.md)** and its test data:

| Place | Expects today | New |
| --- | --- | --- |
| `docs/qa_fixtures/track_car_lists.py` | The live event has weather randomness 9 and day 0 in session 1 | Keep the base data's 2 and 2 (Saturday). With the old values no save of the Race Weekend tab works, which also breaks C1, E4, E8, F1 to F8 and group I. The live files then hold 21 unlisted or absent values, not 23 |
| A2 | Only two app files differ from the commit before #4 | Fails already on `1d6ea99`, because later work changed other files. Remove it or mark it as history |
| A3 | `config_rules.py` differs from that commit only in a comment | Its code now changes. Remove it or mark it as history |
| C2, Race Weekend | `9 (not in list)` and `0 (not in list)` | `2 — realistic` and `Saturday` |
| D2, Cloud Level | -1 and 2 are kept | Shown as `-1 (Custom Value)` and `2 (Custom Value)`, save refused. 0.37 and 0.25 are still kept |
| D2, Weather Randomness | 8, 2.5 and -1 are kept | Shown with the label, save refused |
| D2, Session Day | 0 and 4 are kept | Shown with the label, save refused |
| D4, those three lists | `"99.5"` is read as 99.5 and saved; for weather `"8"` and for day `"0"` as well | Shown as a number with the label, save refused |
| F1, event | A JSON save with day 5 works | Use day 3 |

**The label** is expected in 32 lines of that plan. Every "(not in list)" becomes "(Custom Value)":

- the text at the top (lines 5 and 33), checks C2, D2, D4, D5, D6, E2, E3, E10, F7, G1 and G3, and the browser steps W3, W4, W5 and W7;
- **E5, E11 and F8 check that "not in list" is absent.** They would pass without testing anything if they were left as they are, so they must look for "Custom Value".

"(not set)" stays. No fixture, no `docs/qa_*` script and no other test plan contains the old label. [track-car-lists-design.md](track-car-lists-design.md) has it in 12 lines; that document records #4 as it was built, so a note at its top that points here is enough.

The other two plans, [config-validation-test-plan.md](config-validation-test-plan.md) and [preset-import-export-test-plan.md](preset-import-export-test-plan.md), need no change.

### 6.3 Verified so far

On the prototype (`qa_run.py proto`), 2026-12-21:

| Check | Result |
| --- | --- |
| Both automated test files, with 6.1 | 28 and 31 tests pass. They include every limit of section 3.2, on it and just outside it, on all five paths. `maxConnections` and `maxCarSlots` are only tested when a tab is saved, because presets never hold them |
| The same new tests on the unchanged app | 134 failures, so they do test the change |
| The app's defaults for all seven files | No problems |
| 174 public config files, before and after | The only new refusals are two entry lists with race number 999, both test data of accd. Files refused before for other reasons are still refused |
| `config-validation-test-plan.md`, `preset-import-export-test-plan.md` | 115 and 166 checks pass |
| `track-car-lists-test-plan.md` with the changes of 6.2 | Groups B to I: 200 pass, 0 fail. In group A only A2 and A3 fail, as listed |
| Forms through `qa_page.js` | Limits as in 5.1, negative ballast saved, 100 refused with the input kept, out-of-range file shown, corrected and saved |

Not run: a real browser, a phone, and a real ACC server.

## 7. Existing issues nearby

Not part of this change.

- **A number with more than about 300 digits stops the check.** `math.isfinite()` in `_ok()` raises `OverflowError`. Saving a tab and importing answer 500 and write nothing. If such a number is in a preset file that was put on the disk by hand, `GET /api/presets` answers 500, so no preset is listed. Fixed since, in [issue #28](https://github.com/Crooked-One/matts-acc-manager/issues/28).
- **`overrideCarModelForCustomCar: -1` is refused since #3**, because it must be 0 or 1. The handbook names only 0 and 1, but entry lists in three of the public repositories hold -1 (74 entries). If the game writes or accepts -1, valid files are refused.
- There is no way to edit a preset. One that needs fixing is saved again from the tabs, or deleted.

## 8. Definition of done

- The limits of section 3.2 hold on all five paths, and the values on each limit are accepted.
- The app's defaults, both test files and all test plans pass, with the cases of section 6.2 changed on purpose.
- The forms show the limits of section 5.1, and no text says "(not in list)".
- The README says that ranges are checked.
- No new dependency, no version bump. The parent project gets only the `app/` and README changes.
