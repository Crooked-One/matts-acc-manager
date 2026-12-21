"""The one set of rules for config values.

Every path that writes or stores config uses check(): saving a config tab, and
saving, applying, importing and exporting a preset. It checks the type of each
known setting and a few rules that always hold. Unknown keys pass, so files from
newer game versions still save. check_file() adds the settings a whole live file
must have; presets hold parts of sections, so they use check() alone. Track,
car model and car group are not limited to the lists in app.js: the game can
add some at any time, and the forms show a value that is not in a list.

A problem is {"section": "event", "setting": "Session 2 › sessionType",
"message": "must be P, Q or R"}. "setting" is "" when it concerns the whole section.
"""
from __future__ import annotations

import json
import math
from typing import Any

TEXT, NUMBER, FLAG, PORT, SESSION_TYPE = "text", "number", "flag", "port", "session type"
EXPECTED = {
    TEXT: "must be text",
    NUMBER: "must be a number",
    FLAG: "must be 0 or 1 (or true or false)",
    PORT: "must be a whole number from 1 to 65535",
    SESSION_TYPE: "must be P, Q or R",
}


def _kinds(**groups: tuple[str, ...]) -> dict[str, str]:
    return {key: kind for kind, keys in groups.items() for key in keys}


# Known keys of each kind of row. A key that is not listed may hold anything.
ROWS: dict[str, dict[str, str]] = {
    "configuration": _kinds(
        port=("udpPort", "tcpPort"),
        number=("maxConnections", "configVersion"),
        flag=("registerToLobby", "lanDiscovery"),
    ),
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
    "driver": _kinds(text=("firstName", "lastName", "shortName", "playerID"),
                     number=("driverCategory", "nationality")),
    "bop": _kinds(number=("configVersion",)),
    "bopEntry": _kinds(text=("track",), number=("carModel", "ballastKg", "restrictor")),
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


def _ok(kind: str, value: Any) -> bool:
    number = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    if kind == TEXT:
        return isinstance(value, str)
    if kind == NUMBER:
        return number
    if kind == FLAG:
        return (number or isinstance(value, bool)) and value in (0, 1)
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
            out.append(problem(section, prefix + key, EXPECTED[rules[key]]))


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
