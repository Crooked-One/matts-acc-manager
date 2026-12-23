"""The one set of rules for config values.

Every path that writes or stores config uses check(): saving a config tab, and
saving, applying, importing and exporting a preset. It checks the type and the
limits of each known setting and a few rules that always hold. Unknown keys pass, so
files from newer game versions still save. check_file() adds the settings a whole live
file must have; presets hold parts of sections, so they use check() alone. Track,
car model and car group are not limited to the lists in app.js: the game can
add some at any time, and the forms show a value that is not in a list.

A problem is {"section": "event", "setting": "Session 2 › sessionType",
"message": "must be P, Q or R"}. "setting" is "" when it concerns the whole section.
"""
from __future__ import annotations

import json
import math
from typing import Any, NamedTuple

TEXT, NUMBER, FLAG, PORT, SESSION_TYPE = "text", "number", "flag", "port", "session type"
FLAG_OR_MINUS_1 = "flag or -1"
EXPECTED = {
    TEXT: "must be text",
    NUMBER: "must be a number",
    FLAG: "must be 0 or 1 (or true or false)",
    FLAG_OR_MINUS_1: "must be -1, 0 or 1 (or true or false)",
    PORT: "must be a whole number from 1 to 65535",
    SESSION_TYPE: "must be P, Q or R",
}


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


# The game server needs true and false for these settings of eventRules.json, and reads 1 as off.
EVENT_RULE_SWITCHES = ("isRefuellingAllowedInRace", "isRefuellingTimeFixed",
                       "isMandatoryPitstopRefuellingRequired", "isMandatoryPitstopTyreChangeRequired",
                       "isMandatoryPitstopSwapDriverRequired")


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
    "settings": {
        **_kinds(
            text=("serverName", "adminPassword", "password", "spectatorPassword", "carGroup",
                  "centralEntryListPath"),
            number=("latencyStrategy", "configVersion"),
            flag=("dumpLeaderboards", "dumpEntryList", "isRaceLocked", "isPrepPhaseLocked",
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
            flag=EVENT_RULE_SWITCHES,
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
            flag=("overrideDriverInfo", "isServerAdmin"),
        ),
        # The handbook has 0 and 1. Entry lists in use also hold -1.
        "overrideCarModelForCustomCar": FLAG_OR_MINUS_1,
        "raceNumber": Limits(1, 998, whole=True, also=-1),  # -1: the driver chooses
        "defaultGridPosition": Limits(-1),  # below 1: no fixed position
        "ballastKg": BALLAST,
        "restrictor": RESTRICTOR,
    },
    "driver": _kinds(text=("firstName", "lastName", "shortName", "playerID"),
                     number=("driverCategory", "nationality")),
    "bop": _kinds(number=("configVersion",)),
    "bopEntry": {**_kinds(text=("track",), number=("carModel",)),
                 "ballastKg": BALLAST, "restrictor": RESTRICTOR},
}

MAX_DEPTH = 32  # levels of lists and objects in an imported file's "configs"; real configs use about six

# Settings a whole live file must have, or the server cannot start. Checked by
# check_file() only. The other files have none.
REQUIRED_KEYS: dict[str, tuple[str, ...]] = {
    "configuration": ("udpPort", "tcpPort", "maxConnections"),
    "settings": ("serverName",),
    "event": ("track", "sessions"),
}
MISSING = "is missing. The server needs this setting, so it cannot be removed"
RACE_ONLY = ("has only race sessions. The ACC server does not start a race weekend without a practice "
             "or qualifying session. Add one; it can be 1 minute long")


def too_deep(value: Any, limit: int = MAX_DEPTH) -> bool:
    """True if lists/objects are nested more than `limit` levels. Not recursive."""
    level = [value]
    for _ in range(limit + 1):
        level = [v for v in level if isinstance(v, (dict, list))]
        if not level:
            return False
        level = [child for v in level for child in (v.values() if isinstance(v, dict) else v)]
    return True


# Keys that hold a list of rows: row kind -> {key: (kind of each item, label of each item)}
LISTS: dict[str, dict[str, tuple[str, str]]] = {
    "event": {"sessions": ("session", "Session")},
    "entrylist": {"entries": ("entry", "Entry")},
    "entry": {"drivers": ("driver", "Driver")},
    "bop": {"entries": ("bopEntry", "Entry")},
}


class ConfigProblems(ValueError):
    """Raised instead of writing anything when check() finds problems."""

    def __init__(self, problems: list[dict[str, str]]):
        self.problems = problems
        first = problems[0]
        text = f"{first['section']}: {first['setting'] + ' ' if first['setting'] else ''}{first['message']}"
        if len(problems) > 1:
            text += f" (and {len(problems) - 1} more)"
        super().__init__(text)


def problem(section: str, setting: str, message: str) -> dict[str, str]:
    return {"section": section, "setting": setting, "message": message}


def _is_number(value: Any, wanted: tuple[int, ...]) -> bool:
    return type(value) in (int, float) and value in wanted


def true_false(section: str, values: Any) -> Any:
    """`values` as they are written: in eventRules, an on/off setting that is the number 1 or 0
    becomes true or false. Anything else stays, for check() to judge. The argument is not changed."""
    if section != "eventRules" or not isinstance(values, dict):
        return values
    return {k: bool(v) if k in EVENT_RULE_SWITCHES and _is_number(v, (0, 1)) else v
            for k, v in values.items()}


def read_as_off(section: str, values: Any) -> list[dict[str, str]]:
    """The settings of a live file that look on but that the game server reads as off.
    A warning only: check() accepts them, and writing the file corrects them."""
    if section != "eventRules" or not isinstance(values, dict):
        return []
    message = "is 1, which the server reads as off. Saving this tab turns it on, unless you turn it off first"
    return [problem(section, key, message)
            for key in EVENT_RULE_SWITCHES if _is_number(values.get(key), (1,))]


def _finite(value: int | float) -> bool:
    try:
        return math.isfinite(value)
    except OverflowError:  # an int too large for a float
        return False


def _ok(kind: str | Limits, value: Any) -> bool:
    number = isinstance(value, (int, float)) and not isinstance(value, bool) and _finite(value)
    if isinstance(kind, Limits):
        return number and kind.allow(value)
    if kind == TEXT:
        return isinstance(value, str)
    if kind == NUMBER:
        return number
    if kind == FLAG:
        return (number or isinstance(value, bool)) and value in (0, 1)
    if kind == FLAG_OR_MINUS_1:
        return _ok(FLAG, value) or (number and value == -1)
    if kind == PORT:
        return type(value) is int and 1 <= value <= 65535
    return value in ("P", "Q", "R")  # SESSION_TYPE


def _row(section: str, kind: str, prefix: str, row: dict[str, Any], out: list[dict[str, str]]) -> None:
    rules, lists = ROWS.get(kind, {}), LISTS.get(kind, {})
    for key, value in row.items():
        if key in lists:
            item_kind, label = lists[key]
            if not isinstance(value, list):
                out.append(problem(section, prefix + key, "must be a list"))
                continue
            for i, item in enumerate(value, 1):
                name = f"{prefix}{label} {i}"
                if isinstance(item, dict):
                    _row(section, item_kind, name + " › ", item, out)
                else:
                    out.append(problem(section, name, "must be an object"))
        elif key in rules and not _ok(rules[key], value):
            rule = rules[key]
            out.append(problem(section, prefix + key,
                               rule.expected() if isinstance(rule, Limits) else EXPECTED[rule]))


def check(section: str, data: Any) -> list[dict[str, str]]:
    """Every problem in one section, in file order. An empty list means it may be written."""
    if not isinstance(data, dict):
        return [problem(section, "", "must be a JSON object")]
    out: list[dict[str, str]] = []
    _row(section, section, "", data, out)
    name = data.get("serverName")
    if section == "settings" and isinstance(name, str) and not name.strip():
        out.append(problem(section, "serverName", "must not be empty"))
    sessions = data.get("sessions")
    if section == "event" and isinstance(sessions, list) and sessions and not any(
            isinstance(s, dict) and s.get("sessionType") in ("P", "Q") for s in sessions):
        out.append(problem(section, "sessions", RACE_ONLY))
    if too_deep(data, MAX_DEPTH - 1):  # one level less: an import counts "configs" too
        out.append(problem(section, "", "is nested too deeply"))
        return out
    try:  # same encoder settings as ConfigStore.write() and PresetStore.save()
        json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False).encode("utf-16-le")
    except ValueError:  # NaN or Infinity, or a lone surrogate
        out.append(problem(section, "", "holds a value that cannot be stored"))
    return out


def check_all(configs: dict[str, Any]) -> list[dict[str, str]]:
    return [p for section, values in configs.items() for p in check(section, values)]


def check_file(section: str, data: Any) -> list[dict[str, str]]:
    """check() plus the settings a whole file must have. For writing a live file,
    never for presets, which hold parts of sections."""
    out = check(section, data)
    if not isinstance(data, dict):
        return out
    out += [problem(section, key, MISSING) for key in REQUIRED_KEYS.get(section, ()) if key not in data]
    if section == "event" and data.get("sessions") == []:
        out.append(problem(section, "sessions", "needs at least one session"))
    return out
