# Config value checks and unreadable live files: technical design

Status: reviewed with the user on 2026-12-21; every open question is answered (section 8). Written against commit `07ac3bc` (branch `preset-import-export`). Fixes [issue #3](https://github.com/Crooked-One/matts-acc-manager/issues/3).

Test plan: [config-validation-test-plan.md](config-validation-test-plan.md).

## 1. Summary

The server checks every config before writing or storing it. Saving a config tab, saving a preset, applying a preset, importing a preset and exporting a preset all use one set of rules, in the new `app/config_rules.py`. If anything is wrong, nothing is written. The answer lists every problem (section, setting, what is expected), and the page shows the list in one dialog. The user's text and form input stay where they were.

A live file that is not valid JSON no longer disappears without a word:

- Its config tab says so, names the line and column, and opens Advanced JSON with the file's actual text and the bad line selected, so the user can repair it.
- Saving a preset, or applying a preset that touches that section, is refused with the same kind of list, and nothing is written. Preview says that the current file cannot be read, instead of showing a misleading comparison.

A live file that reads but holds invalid values (a hand edit) is listed in a warning when its tab opens. The form still works, so the user can fix it.

Saving a whole file also requires the few settings the server cannot start without (section 4.1). Advanced JSON asks before a save removes settings that are in the current file. If the user agrees and what remains lacks a required setting, the server still refuses with the problem list.

Presets stored before this fix that fail the check are marked "needs fixing" in the list. Apply and Export refuse them with the list.

UTF-8 files without a BOM, as most text editors save them, are read correctly. Today about half of them look corrupt (section 4.2).

**What checking cannot do.** The app never writes a file that is not valid JSON, so a corrupt file always comes from outside the app: a hand edit, another tool, a disk problem. These checks cannot prevent that. What this design guarantees is that the app tells the user, never builds on such a file, and never writes an invalid value itself.

**Out of scope:** limiting track, car model or car group to the app's lists, which are incomplete ([issue #4](https://github.com/Crooked-One/matts-acc-manager/issues/4), fixed separately afterwards; values outside the lists will then warn, never fail). Ranges such as hour 0 to 23 ([issue #5](https://github.com/Crooked-One/matts-acc-manager/issues/5), later). Required settings in presets, which hold parts of sections by design.

## 2. Decisions

| Topic | Decision | Decided by |
| --- | --- | --- |
| How strict | The type of every known setting, lists of objects where the game expects them, no `null`, plus rules that always hold: session type is `P`, `Q` or `R`; ports are whole numbers from 1 to 65535; on/off settings are 0, 1, true or false; a race weekend has a practice or qualifying session; server name not empty. Unknown keys pass. Track, car model and car group are not limited to the app's lists. | User |
| Unreadable live file in a config tab | A warning that stays visible names the file, the line and the column. Advanced JSON opens with the file's text and the bad line selected. The form is unavailable until the text is fixed and saved. | User |
| Line highlight | A textarea cannot colour one line, so the line is selected and scrolled into view. The warning keeps the line number, because the selection disappears on the first click. The same selection is used when the user's own text in Advanced JSON fails to parse, where the browser gives a position. | User asked; method is Design |
| Unreadable or invalid live file when saving or applying a preset | All or nothing. Nothing is saved or written. The dialog says "No changes were made" and lists every problem. Apply reads and checks every section before it writes any of them. | User |
| Apply and export | Same check as everywhere else. Presets stored before this fix that hold invalid values, including race-only weekends, are refused by Apply and Export with the list. They can still be previewed and deleted. | User |
| Where the rules live | One table per kind of row in `app/config_rules.py`. `check_types()`, `TEXT_KEYS` and `NUMBER_KEYS` leave `preset_transfer.py`. `ConfigStore.validate()` calls the new check. | Design |
| On/off settings | `FLAG` accepts 0, 1, `true` and `false`, as the forms and the app's defaults write them. Number settings no longer accept `true`. | Design |
| Answer format | HTTP 422 with `detail = {"message", "problems": [{"section", "setting", "message"}], "count"}`. At most 50 problems are sent; `count` is the total. Errors that are not about values, such as "not a preset file", keep a plain text `detail`. | Design |
| A preset whose live section cannot be read | Saving a preset refuses only for sections a preset can hold. A corrupt `configuration.json` does not block saving a preset. | Design |
| Values the game cannot read | NaN, Infinity and text that cannot be encoded as UTF-16 are refused anywhere in a section, including unknown keys. | Design |
| Nesting | A section may be nested as deeply as an imported file allows (31 levels counting the section), so that every saved value can be exported and imported again. | Design |
| Files without a BOM | Read as UTF-16LE when the second byte is 0, otherwise as UTF-8. Applies to live files, `cfg/current/` and presets, which all use `_decode()`. | User (review) |
| Removing settings in Advanced JSON | The page lists the top-level settings that the save would remove from the current file and asks "Save anyway?". The server then checks the whole file, required settings included, so agreeing cannot produce a file the server cannot start with. | User (review) |
| Required settings | Only for a whole file (`ConfigStore.validate()`, so tab saves and Apply's merged result). Network: `udpPort`, `tcpPort`, `maxConnections`. Server: `serverName`. Race Weekend: `track`, and `sessions` with at least one session. The other files have none. Presets never need them. | User (review) |
| Old presets that fail the check | Marked "⚠ needs fixing" with the number of problems on their card. Apply and Export stay and refuse with the list; Preview and Delete work. | User (review) |
| Race-only weekends | Refused. No official Kunos text was found; forum users and hosting providers report that the server does not start without a practice or qualifying session, and the app's help text already says so. The message explains why and how to fix it (section 4.1). | User (review) |
| Invalid values in a live file that reads | Its tab lists them in a warning when it opens, from `GET /api/config/{name}/problems`. The form stays usable. | User (review) |
| Ranges | Later, in [issue #5](https://github.com/Crooked-One/matts-acc-manager/issues/5). They are new kinds in `ROWS`; no caller changes. | User (review) |
| Issue #4 | Separate, after this fix. Once the lists are complete, a value outside them warns and never fails. | User (review) |
| Preview with an unreadable live section | That section shows "The current file cannot be read" and the error, instead of listing every value as new. | Design (review) |
| Import, then "Yes, Apply and Restart" | A refused apply shows the problem list in the dialog and says that no changes were made and the server was not restarted. | Design (review) |

## 3. Data

Nothing new is stored. Files are written only after every check has passed, as before with a backup in `cfg-backups/`.

`GET /api/config/{name}` for an unreadable file now returns the file's decoded text, so that the page can show it for repair. The same request already returns the file's values, passwords included, when it can be read, so no new data leaves the server. Text over 1 MB is not sent.

## 4. Backend

Apply with `python3 docs/qa_run.py apply docs/config-validation-design.md`.

### 4.1 New file: `app/config_rules.py`

```python file=app/config_rules.py
"""The one set of rules for config values.

Every path that writes or stores config uses check(): saving a config tab, and
saving, applying, importing and exporting a preset. It checks the type of each
known setting and a few rules that always hold. Unknown keys pass, so files from
newer game versions still save. check_file() adds the settings a whole live file
must have; presets hold parts of sections, so they use check() alone. Track,
car model and car group are not limited to the app's lists, because those lists
are incomplete (issue #4).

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
        flag=("dumpLeaderboards", "dumpEntryList", "isRaceLocked", "isPrepPhaseLocked",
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
```

### 4.2 `app/config_store.py`

`read()` raises `ConfigUnreadable` for a file that is not valid JSON, instead of a bare `JSONDecodeError` that became a 500. `write()` raises `ConfigProblems`. `write_many()` checks every section before it writes the first. `validate()` uses `check_file()`, so required settings count for every whole-file write. The file has no final newline, so the last block leaves its `return errs` line in place.

`_decode()` no longer guesses UTF-16 for every file without a BOM. Today a UTF-8 file of even length that does not start with `{"` (for example `{` and a newline, as editors write it) decodes as UTF-16 into garbled text. Every config starts with an ASCII character, so in UTF-16LE its second byte is 0, and in UTF-8 it never is. Invalid bytes still become U+FFFD, as before.

```python file=app/config_store.py
<<<<<<<
from typing import Any

=======
from typing import Any

from .config_rules import ConfigProblems, check_file

>>>>>>>
```

```python file=app/config_store.py
<<<<<<<
        # Accept UTF-16LE (with or without BOM) or plain UTF-8
        if raw.startswith(b"\xff\xfe"):
            return raw.decode("utf-16-le")[1:]  # strip BOM char
        if raw[:2] in (b"{\"",) or raw.startswith(b"\xef\xbb\xbf"):
            try:
                return raw.decode("utf-8-sig")
            except UnicodeDecodeError:
                pass
        try:
            return raw.decode("utf-16-le")
        except UnicodeDecodeError:
            return raw.decode("utf-8-sig", errors="replace")
=======
        """UTF-16LE with a BOM (what ACC and this app write), UTF-16LE without one,
        or UTF-8 with or without a BOM (what text editors write). Config text starts
        with an ASCII character, so UTF-16LE has a zero second byte and UTF-8 never does."""
        if raw.startswith(b"\xff\xfe"):
            return raw[2:].decode("utf-16-le", errors="replace")
        if len(raw) >= 2 and raw[1] == 0:
            return raw.decode("utf-16-le", errors="replace")
        return raw.decode("utf-8-sig", errors="replace")
>>>>>>>
```

```python file=app/config_store.py
<<<<<<<
class ConfigStore:
=======
class ConfigUnreadable(ValueError):
    """A live file that is not valid JSON. `line` and `column` count from 1 in `text`."""

    def __init__(self, name: str, filename: str, error: json.JSONDecodeError, text: str):
        self.name, self.text, self.line, self.column = name, text, error.lineno, error.colno
        super().__init__(f"{filename} is not valid JSON: {error.msg} (line {error.lineno}, column {error.colno})")


class ConfigStore:
>>>>>>>
```

```python file=app/config_store.py
<<<<<<<
            return default_for(name)
        return json.loads(self._decode(p.read_bytes()))

    def read_all_present(self) -> dict[str, Any]:
        result = {}
        for name in CONFIG_FILES:
            p = self.path_for(name)
            if p.is_file():
                try:
                    result[name] = json.loads(self._decode(p.read_bytes()))
                except json.JSONDecodeError as e:
                    result[name] = {"_error": f"Invalid JSON: {e}"}
        return result
=======
            return default_for(name)
        text = self._decode(p.read_bytes())
        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            raise ConfigUnreadable(name, p.name, e, text) from e

    def read_all_present(self) -> dict[str, Any]:
        """Every file that exists. An unreadable one becomes {"_error": message}, which
        PresetStore.save() refuses."""
        result = {}
        for name in CONFIG_FILES:
            if self.path_for(name).is_file():
                try:
                    result[name] = self.read(name)
                except ConfigUnreadable as e:
                    result[name] = {"_error": str(e)}
        return result
>>>>>>>
```

```python file=app/config_store.py
<<<<<<<
        """Validate and write one config file as UTF-16LE with BOM."""
        if name not in CONFIG_FILES:
            raise KeyError(f"Unknown config section '{name}'")
        errors = self.validate(name, data)
        if errors:
            raise ValueError("; ".join(errors))
=======
        """Check and write one config file as UTF-16LE with BOM. Raises ConfigProblems."""
        if name not in CONFIG_FILES:
            raise KeyError(f"Unknown config section '{name}'")
        problems = self.validate(name, data)
        if problems:
            raise ConfigProblems(problems)
>>>>>>>
```

```python file=app/config_store.py
<<<<<<<
    # ---------- validation (light sanity checks) ----------
    def validate(self, name: str, data: dict[str, Any]) -> list[str]:
        errs: list[str] = []
        if not isinstance(data, dict):
            return ["Top level must be a JSON object"]

        if name == "configuration":
            for key in ("udpPort", "tcpPort", "maxConnections"):
                if key in data and not isinstance(data[key], int):
                    errs.append(f"{key} must be a number")
        elif name == "settings":
            if "serverName" in data and not str(data.get("serverName", "")).strip():
                errs.append("serverName must not be empty")
        elif name == "event":
            sessions = data.get("sessions")
            if isinstance(sessions, list):
                types = [str(s.get("sessionType", s.get("type", ""))).lower() for s in sessions if isinstance(s, dict)]
                if sessions and not any(t not in ("race", "") for t in types):
                    errs.append("The race weekend needs at least one non-race session (e.g. practice or qualifying) or the server will not start")
=======
    def write_many(self, changes: dict[str, dict[str, Any]]) -> None:
        """Check every section, then write them all. Raises ConfigProblems before
        writing anything. A disk error during the writes can still stop partway."""
        problems = [p for name, data in changes.items() for p in self.validate(name, data)]
        if problems:
            raise ConfigProblems(problems)
        for name, data in changes.items():
            self.write(name, data)

    # ---------- validation: the rules are in config_rules.py ----------
    def validate(self, name: str, data: Any) -> list[dict[str, str]]:
        """Problems in a whole live file, required settings included."""
        errs = check_file(name, data)
>>>>>>>
```

### 4.3 `app/preset_transfer.py`

The type tables and the nesting limit move to `config_rules.py`. Import and export use `check_all()`, so a file that exports always imports. Before this, a live value nested 33 to 900 levels deep could be saved, stored in a preset and exported, and the file was then refused on import.

```python file=app/preset_transfer.py
<<<<<<<
from typing import Any

FORMAT = "acc-manager-preset"
=======
from typing import Any

from .config_rules import ConfigProblems, check_all, too_deep

FORMAT = "acc-manager-preset"
>>>>>>>
```

```python file=app/preset_transfer.py
<<<<<<<


# Expected types of the values ACC reads, checked on import. Keys not listed pass.
TEXT_KEYS = frozenset({
    "carGroup", "track", "metaData", "sessionType", "customCar",
    "firstName", "lastName", "shortName", "playerID",
})
NUMBER_KEYS = (PORTABLE_SETTINGS - TEXT_KEYS) | frozenset({
    # event and its sessions
    "ambientTemp", "cloudLevel", "rain", "weatherRandomness", "preRaceWaitingTimeSeconds",
    "sessionOverTimeSeconds", "postQualySeconds", "postRaceSeconds",
    "hourOfDay", "dayOfWeekend", "timeMultiplier", "sessionDurationMinutes",
    # eventRules
    "qualifyStandingType", "pitWindowLengthSec", "driverStintTimeSec", "mandatoryPitstopCount",
    "maxTotalDrivingTime", "maxDriversCount", "isRefuellingAllowedInRace", "isRefuellingTimeFixed",
    "isMandatoryPitstopRefuellingRequired", "isMandatoryPitstopTyreChangeRequired",
    "isMandatoryPitstopSwapDriverRequired", "tyreSetCount",
    # assistRules
    "stabilityControlLevelMax", "disableAutosteer", "disableAutoLights", "disableAutoWiper",
    "disableAutoEngineStart", "disableAutoPitLimiter", "disableAutoGear", "disableAutoClutch",
    "disableIdealLine",
    # entrylist and bop
    "forceEntryList", "raceNumber", "forcedCarModel", "overrideDriverInfo", "defaultGridPosition",
    "overrideCarModelForCustomCar", "driverCategory", "carModel", "ballastKg", "restrictor",
})
=======
>>>>>>>
```

```python file=app/preset_transfer.py
<<<<<<<
MAX_DEPTH = 32  # real presets use about six levels
=======
>>>>>>>
```

```python file=app/preset_transfer.py
<<<<<<<
def _too_deep(value: Any) -> bool:
    """True if lists/objects are nested more than MAX_DEPTH levels. Not recursive."""
    level = [value]
    for _ in range(MAX_DEPTH + 1):
        level = [v for v in level if isinstance(v, (dict, list))]
        if not level:
            return False
        level = [child for v in level for child in (v.values() if isinstance(v, dict) else v)]
    return True


=======
>>>>>>>
```

```python file=app/preset_transfer.py
<<<<<<<
    if _too_deep(doc.get("configs")):  # see section 5.5
=======
    if too_deep(doc.get("configs")):  # see section 5.5 of the preset import/export design
>>>>>>>
```

```python file=app/preset_transfer.py
<<<<<<<
def check_types(configs: dict[str, dict[str, Any]]) -> None:
    """Raise ValueError if a known setting has the wrong type. Call after portable_configs()."""
    for section, values in configs.items():
        rows = [values]
        if section == "event":
            rows += values.get("sessions", [])
        elif section in ("entrylist", "bop"):
            rows += values.get("entries", [])
        if section == "entrylist":
            rows += [d for entry in values.get("entries", []) for d in entry.get("drivers", [])]
        for row in rows:
            for key, value in row.items():
                if key in TEXT_KEYS and not isinstance(value, str):
                    raise ValueError(f"{section}: '{key}' must be text")
                # bool counts as a number: the app's own defaults use true/false for some
                if key in NUMBER_KEYS and not isinstance(value, (int, float)):
                    raise ValueError(f"{section}: '{key}' must be a number")


=======
def _check(configs: dict[str, dict[str, Any]]) -> None:
    problems = check_all(configs)
    if problems:
        raise ConfigProblems(problems)


>>>>>>>
```

```python file=app/preset_transfer.py
<<<<<<<
        raise ValueError("this preset has no race settings to export")
=======
        raise ValueError("this preset has no race settings to export")
    _check(configs)
>>>>>>>
```

```python file=app/preset_transfer.py
<<<<<<<
    check_types(configs)
=======
    _check(configs)
>>>>>>>
```

### 4.4 `app/preset_store.py`

`save()` refuses a section that the page could not read (the `_error` marker from `read_all_present()`) instead of leaving it out, and checks what it keeps. Only sections a preset can hold count, so a corrupt `configuration.json` does not block saving a preset.

```python file=app/preset_store.py
<<<<<<<
from .config_store import CONFIG_FILES, ConfigStore
from .preset_transfer import race_configs
=======
from .config_rules import ConfigProblems, check_all, problem
from .config_store import CONFIG_FILES, ConfigStore
from .preset_transfer import PORTABLE_SECTIONS, race_configs
>>>>>>>
```

```python file=app/preset_store.py
<<<<<<<
        preset["configs"] = race_configs(configs)
        if not preset["configs"]:
=======
        problems = []
        for section in PORTABLE_SECTIONS:
            values = configs.get(section)
            if section in configs and not isinstance(values, dict):
                problems.append(problem(section, "", "must be a JSON object"))
            elif isinstance(values, dict) and "_error" in values:
                problems.append(problem(section, "", str(values["_error"])))
        preset["configs"] = race_configs(configs)
        problems += check_all(preset["configs"])
        if problems:
            raise ConfigProblems(problems)
        if not preset["configs"]:
>>>>>>>
```

`list()` counts the problems of each stored preset, so the page can mark the ones that Apply and Export will refuse. Like `file`, `problems` is added only by `list()` and is never written or exported.

```python file=app/preset_store.py
<<<<<<<
            if not isinstance(preset, dict):  # unparseable, or e.g. []
                preset = {"name": p.stem, "label": p.stem, "_error": "unparseable preset file"}
=======
            if not isinstance(preset, dict):  # unparseable, or e.g. []
                preset = {"name": p.stem, "label": p.stem, "_error": "unparseable preset file"}
            elif isinstance(preset.get("configs"), dict):
                count = len(check_all(preset["configs"]))  # what Apply and Export would refuse
                if count:
                    preset["problems"] = count
>>>>>>>
```

### 4.5 `app/main.py`

```python file=app/main.py
<<<<<<<
from .config_store import CONFIG_FILES, ConfigStore
=======
from .config_rules import ConfigProblems, check_all, problem
from .config_store import CONFIG_FILES, ConfigStore, ConfigUnreadable
>>>>>>>
```

```python file=app/main.py
<<<<<<<
def _user(request: Request) -> str:
=======
MAX_PROBLEMS = 50  # sent in one answer; "count" gives the total


def _refused(e: ConfigProblems, message: str) -> HTTPException:
    """422 whose detail lists the problems. The page shows them in one dialog."""
    return HTTPException(422, {"message": message, "problems": e.problems[:MAX_PROBLEMS],
                               "count": len(e.problems)})


def _user(request: Request) -> str:
>>>>>>>
```

```python file=app/main.py
<<<<<<<
    try:
        return store.read(name)
    except FileNotFoundError as e:
        raise HTTPException(404, str(e)) from e
=======
    try:
        return store.read(name)
    except ConfigUnreadable as e:  # the page offers the text for repair
        text = e.text if len(e.text) <= MAX_IMPORT_BYTES else None
        raise HTTPException(422, {"message": str(e), "unreadable": {
            "line": e.line, "column": e.column, "text": text}}) from e
    except FileNotFoundError as e:
        raise HTTPException(404, str(e)) from e
>>>>>>>
```

The config tab asks for the problems of a live file that reads, so it can warn when it opens. A missing file reads as its defaults and has none.

```python file=app/main.py
<<<<<<<
@app.get("/api/config")
def get_all_configs():
=======
@app.get("/api/config/{name}/problems")
def get_config_problems(name: str):
    """What a save of this live file as it is would be refused for."""
    try:
        problems = store.validate(name, store.read(name))
    except ConfigUnreadable as e:
        problems = [problem(name, "", str(e))]
    except KeyError as e:
        raise HTTPException(400, str(e)) from e
    return {"problems": problems[:MAX_PROBLEMS], "count": len(problems)}


@app.get("/api/config")
def get_all_configs():
>>>>>>>
```

```python file=app/main.py
<<<<<<<
        result = store.write(name, body.data)
    except FileNotFoundError as e:
        raise HTTPException(404, str(e)) from e
    except KeyError as e:
        raise HTTPException(400, str(e)) from e
=======
        result = store.write(name, body.data)
    except FileNotFoundError as e:
        raise HTTPException(404, str(e)) from e
    except KeyError as e:
        raise HTTPException(400, str(e)) from e
    except ConfigProblems as e:
        raise _refused(e, "Nothing was saved. Fix these settings and save again.") from e
>>>>>>>
```

```python file=app/main.py
<<<<<<<
        raise HTTPException(404, "Preset not found") from e
    except ValueError as e:  # includes unparseable preset files
=======
        raise HTTPException(404, "Preset not found") from e
    except ConfigProblems as e:
        raise _refused(e, "This preset cannot be exported because some of its settings are not valid. "
                          "Delete it, or save it again from corrected settings.") from e
    except ValueError as e:  # includes unparseable preset files
>>>>>>>
```

```python file=app/main.py
<<<<<<<
        configs = parse_import(file.file.read(MAX_IMPORT_BYTES + 1))
        errors = [err for section, values in configs.items() for err in store.validate(section, values)]
        if errors:
            raise ValueError("; ".join(errors))
        replacing = presets.exists(name)
        if replacing and not overwrite:
            raise HTTPException(409, f"A preset named “{slugify(name)}” already exists")
        presets.save({"name": name, "label": label, "configs": configs})
    except ValueError as e:
=======
        configs = parse_import(file.file.read(MAX_IMPORT_BYTES + 1))
        replacing = presets.exists(name)
        if replacing and not overwrite:
            raise HTTPException(409, f"A preset named “{slugify(name)}” already exists")
        presets.save({"name": name, "label": label, "configs": configs})
    except ConfigProblems as e:
        raise _refused(e, "The preset was not imported. Some settings in the file are not valid.") from e
    except ValueError as e:
>>>>>>>
```

```python file=app/main.py
<<<<<<<
        result = presets.save({"name": name, "label": label, "configs": body.configs})
    except ValueError as e:
=======
        result = presets.save({"name": name, "label": label, "configs": body.configs})
    except ConfigProblems as e:
        raise _refused(e, "The preset was not saved. Fix these settings in their tabs and save again.") from e
    except ValueError as e:
>>>>>>>
```

```python file=app/main.py
<<<<<<<
    applied = []
    for section, values in (preset.get("configs") or {}).items():
        if section not in CONFIG_FILES:
            continue
        try:
            current = store.read(section)
        except FileNotFoundError:
            current = {}
        merged = {**current, **values}
        store.write(section, merged)
        applied.append(section)
=======
    configs = preset.get("configs")
    configs = {s: v for s, v in configs.items() if s in CONFIG_FILES} if isinstance(configs, dict) else {}
    problems = check_all(configs)
    if problems:
        raise _refused(ConfigProblems(problems), "No changes were made. Some settings in this preset are not "
                       "valid. Delete it, or save it again from corrected settings.")
    # Read and check every section before writing any, so that a bad live file
    # cannot leave the server half changed.
    merged = {}
    for section, values in configs.items():
        try:
            current = store.read(section)
        except ConfigUnreadable as e:
            problems.append(problem(section, "", str(e)))
            continue
        if not isinstance(current, dict):
            problems.append(problem(section, "", "must be a JSON object"))
            continue
        merged[section] = {**current, **values}
    problems += [p for section, values in merged.items() for p in store.validate(section, values)]
    if problems:
        raise _refused(ConfigProblems(problems), "No changes were made. Fix these current settings in "
                       "their tabs, then apply the preset again.")
    store.write_many(merged)
    applied = list(merged)
>>>>>>>
```

### 4.6 API contract

| Request | Result | Status |
| --- | --- | --- |
| `PUT /api/config/{name}`, invalid values or a required setting missing | Nothing written, problem list | 422 |
| `GET /api/config/{name}/problems` (new) | `{problems, count}` for the live file as it is; an unreadable file is one problem | 200 |
| `GET /api/presets` | A stored preset that fails the check has `problems`, its number of problems | 200 |
| `GET /api/config/{name}`, file is not valid JSON | `detail = {message, unreadable: {line, column, text}}`; `text` is `null` over 1 MB | 422 (was 500) |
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

All in `app/static/app.js`, plus a few lines in `styles.css`. All text from the server or from files is shown with `el()` or `textContent`.

### 5.1 `api()` and export errors

When `detail` is an object, the error's message is `detail.message`, and the error also carries `problems`, `count` and `unreadable`. When `detail` is a list (FastAPI's own validation errors), the message is "The request was not valid". `exportPreset()` reads errors with its own `fetch`, so both use one helper. In `api()`, `throw apiError(r.status, body)` replaces the three lines that build the error today; the 401 redirect stays first.

```js
/* Turn an error answer into an Error. A detail object carries a problem list or an unreadable file. */
function apiError(status, body) {
  const d = body.detail;
  const obj = d && typeof d === "object" && !Array.isArray(d) ? d : null;
  const msg = obj ? obj.message : Array.isArray(d) ? "The request was not valid" : d;
  const err = new Error(msg || body.error || `HTTP ${status}`);
  err.status = status;
  err.problems = obj?.problems || null;
  err.count = obj?.count || 0;
  err.unreadable = obj?.unreadable || null;
  return err;
}
```

### 5.2 The problems dialog

`showProblems(title, err, footer)` opens a modal `<dialog class="import-dialog problems-dialog">`:

- heading `title`; then `err.message`;
- a list with one line per problem: the section's tab label in bold (`sectionLabel()`), then `— <setting>: <message>`, or `: <message>` when `setting` is empty;
- "…and N more" when `count` is larger than the list;
- `footer` in muted text, if given;
- one **Close** button, which has focus. Escape also closes. The dialog removes itself when closed.

`problemList(problems, count)` builds the list on its own, so the import dialog can show it in its error area. The list scrolls past about 50 vh.

| Where | Title | Footer |
| --- | --- | --- |
| Config tab, Save (form) | Not saved | Your changes are still in the form. |
| Config tab, Save (Advanced JSON) | Not saved | Your text is still in the editor. |
| Presets, Save | Preset not saved | Open the tabs named to fix them. |
| Presets, Apply | Preset not applied | (none; the message says no changes were made) |
| Presets, Export | Preset not exported | (none) |
| Import dialog | the list goes under the existing error line | (none) |

An error without `problems` is shown as today: toast or error line.

On the config tab, the state text next to Save becomes "⚠ not saved" and nothing else changes: `loadedData` keeps the last saved values, the editor and the form keep the user's input.

The problem messages come from the server and are written to stand alone. The race-only one reads: "Race Weekend — sessions: has only race sessions. The ACC server does not start a race weekend without a practice or qualifying session. Add one; it can be 1 minute long". A missing required setting reads "Network — maxConnections: is missing. The server needs this setting, so it cannot be removed".

**Removing settings from Advanced JSON.** In the Save handler, after `JSON.parse()` succeeds and only in Advanced JSON mode: take the current values, `loadedData[name] || data`, and list the top-level keys they have and the new object lacks. If there are any, `confirm()` asks:

> Saving removes 3 settings from this file: maxConnections, registerToLobby, lanDiscovery. Save anyway?

Cancel leaves the editor as it is and sends nothing. OK sends the save, and the server still checks the whole file, so removing a required setting ends in the "Not saved" dialog. Show at most 10 names, then "and N more". Skip the question when the new value is not an object (the server refuses it anyway), and in repair mode, where there are no current values. A form save asks only about settings that were removed in the text and then carried over by switching to Form ([issue #43](https://github.com/Crooked-One/matts-acc-manager/issues/43)). It does not ask about a setting emptied in the form.

```js
/* Top-level keys of `before` that `after` no longer has. */
function removedKeys(before, after) {
  if (!before || typeof before !== "object" || !after || typeof after !== "object" || Array.isArray(after)) return [];
  return Object.keys(before).filter((k) => !(k in after));
}
```

**Invalid values in a file that reads.** `loadConfig()` also requests `GET /api/config/{name}/problems`, at the same time as the values (`Promise.all`); a failure of that second request is ignored. When `count` is above 0, `renderEditor()` puts a warning box (`role="alert"`, class `repair-warning`) above the mode buttons: "This file has settings the server may not accept. Fix them and save:" followed by `problemList()`. The form works as usual. The box stays until the tab is reloaded; a successful save reloads the tab with `loadConfig()` so that the box goes away.

### 5.3 A config tab whose file cannot be read

`loadConfig()` catches an error with `unreadable` and calls `renderEditor(name, tabId, {}, unreadable)` in repair mode:

- A warning box (`role="alert"`, class `repair-warning`) sits above the editor and stays until the tab is reloaded: "<message>. Fix the text below and save. Saving keeps a copy of the current file in cfg-backups." When `text` is `null`: "<message>. The file is too large to show here. Saving replaces it; a copy is kept in cfg-backups."
- Advanced JSON is shown with `text`. The Form button is disabled, with the title "Fix the JSON first".
- After the editor is in the page and visible, `selectLine(ta, line)` selects the bad line and scrolls it into view.
- `loadedData[name]` is not set, so opening the tab again reads the file again.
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
- **Apply:** the same. `reloadConfigTabs()` runs only on success, because nothing changed otherwise.
- **Export:** the same, through `apiError()`.
- **Import:** `showImportResult()` and the error line show `problemList()` under the message when there are problems. The dialog stays open, so the user can pick another file.
- **Import, then "Yes, Apply and Restart":** `activatePreset()` returns the error, not only a sentence. When it has `problems`, the dialog shows "The preset was imported, but it was not applied. No changes were made and the server was not restarted." with `problemList()` under it. Other errors keep today's text ("Some settings may already have changed"), because a disk error can still stop between two writes.
- **Cards of presets that fail the check:** when `p.problems` is set, the card's meta line ends with "⚠ needs fixing (N problems)" in the warning colour, with the title "Apply and Export will list the problems. Delete the preset, or save it again from corrected settings." Apply and Export stay, so a click shows the list. Preview and Delete work as before.
- **Preview:** for a section whose current value has `_error`, the preview shows "Current <tab label>: <the error>. Applying this preset will be refused until the file is fixed." instead of the comparison for that section, and does not count it as changes.

**Traps:**

- `renderEditor()` starts with `body.innerHTML = ""`. That is what wipes today's "showing defaults" warning, so the repair warning must be added inside `renderEditor()`.
- `setSelectionRange()` and `focus()` do nothing on a hidden textarea. Call `selectLine()` after `jsonWrap` is shown and in the page.
- The textarea turns `\r\n` into `\n`, which keeps line numbers. A file with only `\r` line endings would select the wrong line; the warning still gives the right numbers.
- `count` can be larger than the list. Do not count the list items.
- `renderEditor(name, tabId, data, unreadable = null, problems = null)`: both warning boxes are built inside it, after `body.innerHTML = ""`. Only one of the two can be set, because a file that cannot be read has no values to check.
- `removedKeys()` must compare with the values the tab last loaded or saved (`loadedData[name]`), not with the form's `data` alone: after a save from Advanced JSON, `data` is out of date until the tab reloads.
- The apply in `activatePreset()` is all or nothing now, so `reloadConfigTabs()` is only needed when it succeeded or failed without `problems`.

### 5.5 Styles

`.repair-warning` uses the warning colour from `.dialog-warning` with a border and padding. `.problem-list` has `max-height: 50vh; overflow: auto`, and `overflow-wrap: anywhere` for long values. `.needs-fixing` on a preset card's meta text uses the same warning colour. In repair mode the disabled Form button is dimmed (`.repair-warning ~ .row button:disabled`).

## 6. Tests

New file `test_config_rules.py`, plus small changes to `test_preset_transfer.py`.

| Case | Expected |
| --- | --- |
| The six bodies from issue #3 through `PUT /api/config/{name}` | 422, file unchanged, each problem named |
| `udpPort` set to `true`, 0, 9201.0 or 70000 in an otherwise complete file | each refused |
| Every `default_for()` section, every QA seed section, the six seed sections with an unknown key holding anything | 200 |
| Flags: `true`, `false`, 0, 1, 1.0 pass; 2, `"1"`, `null` fail | as stated |
| A race-only weekend; a weekend of only `P` | refused, with a message that says why; accepted |
| A whole file without a required setting; `sessions: []`; the four files without required settings saved as `{}`; a preset holding only `event.track` | refused; refused; 200; 200 |
| Apply onto a live `event.json` without `track`, from a preset that does not set it; then one that does | 422, nothing written; 200 |
| `bop.json` as UTF-8 without a BOM (even and odd length, non-ASCII text), UTF-8 with a BOM, UTF-16LE without a BOM | each reads |
| `GET /api/config/{name}/problems`: clean file, invalid value, unreadable file, unknown section | empty list; the setting; the parse error; 400 |
| `GET /api/presets` with a race-only preset | that card has `problems: 1`; the file on disk does not |
| NaN or a lone surrogate in an unknown key (raw JSON in the request body) | 422, file unchanged |
| A value nested 31 levels, counting the section; then 32 and 900 | saved, stored, exported and imported again; refused |
| Many problems (200 bad entries) | 50 listed, `count` 200 |
| Live `bop.json` is `not json`: `GET` | 422 with line 1, column 1 and the text |
| Same: save a preset from `GET /api/config` | 422, no preset file written |
| Same: corrupt `configuration.json`, save a preset | 200: presets never hold it |
| Same: apply a preset holding `bop` | 422, every live file unchanged, no backup made |
| Live `bop.json` is `[1,2]`, apply | 422 "must be a JSON object", nothing written |
| A stored preset with a race-only weekend: apply and export | 422 each, nothing written |
| Import with wrong types | 422 with a problem list (was text) |
| `test_preset_transfer.py` | passes, with `assert_rejected()` accepting a detail object |

`test_preset_transfer.py` changes: `assert_rejected()` checks that `detail` is text or an object with a `message`. Nothing else in it changes, because its fixtures already have a practice or qualifying session.

```python file=test_config_rules.py
"""Automated tests for the shared config checks (issue #3).

Run:  .venv/bin/python test_config_rules.py

Uses a temporary data folder and no Docker socket, so it never touches ./data
or a running server. Cases follow section 6 of docs/config-validation-design.md.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

# app.main reads these when it is imported, so set them first.
_TMP = tempfile.TemporaryDirectory(prefix="acc-rules-test-")
DATA = Path(_TMP.name)
os.environ["ACC_DATA_DIR"] = str(DATA)
os.environ["DOCKER_SOCKET"] = str(DATA / "no-docker.sock")
os.environ.pop("ACC_CONFIG_DIR", None)

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.auth import COOKIE_NAME  # noqa: E402
from app.config_rules import check  # noqa: E402
from app.config_store import CONFIG_FILES, default_for  # noqa: E402

SESSIONS = [{"sessionType": "Q", "hourOfDay": 10, "dayOfWeekend": 2, "timeMultiplier": 1,
             "sessionDurationMinutes": 15},
            {"sessionType": "R", "hourOfDay": 14, "dayOfWeekend": 3, "timeMultiplier": 1,
             "sessionDurationMinutes": 30}]
# What the forms in app.js send (collectForm), with an unknown key in each section.
FORMS = {
    "configuration": {"udpPort": 9201, "tcpPort": 9202, "maxConnections": 30, "registerToLobby": 1,
                      "lanDiscovery": 0, "configVersion": 1, "futureKey": [None]},
    "settings": {"serverName": "Mine", "carGroup": "GT3", "maxCarSlots": 30, "password": "",
                 "adminPassword": "x", "spectatorPassword": "", "safetyRatingRequirement": -1,
                 "racecraftRatingRequirement": -1, "trackMedalsRequirement": 0, "dumpLeaderboards": 1,
                 "dumpEntryList": 0, "isRaceLocked": 0, "isPrepPhaseLocked": 1, "doDriverSwapBroadcast": 1,
                 "shortFormationLap": 1, "formationLapType": 3, "allowAutoDQ": 1,
                 "randomizeTrackWhenEmpty": 0, "ignorePrematureDisconnects": 1, "latencyStrategy": 0,
                 "centralEntryListPath": "", "futureKey": {"a": 1}},
    "event": {"track": "red_bull_ring", "ambientTemp": 22, "cloudLevel": 0.3, "rain": 0.1,
              "weatherRandomness": 2, "preRaceWaitingTimeSeconds": 80, "sessionOverTimeSeconds": 120,
              "postQualySeconds": 10, "postRaceSeconds": 15, "metaData": "", "sessions": SESSIONS,
              "futureKey": None},
    "eventRules": {**default_for("eventRules"), "futureKey": "x"},  # holds true and false
    "assistRules": {**default_for("assistRules"), "futureKey": 2},
    "entrylist": {"forceEntryList": 1, "entries": [
        {"drivers": [{"playerID": "S76561198000000001", "firstName": "Zoë", "lastName": "D",
                      "shortName": "ZOE", "driverCategory": 2, "nationality": 0}],
         "raceNumber": 7, "forcedCarModel": 30, "overrideDriverInfo": 0, "isServerAdmin": 1,
         "defaultGridPosition": 2, "ballastKg": 10, "restrictor": 5, "customCar": "a.json"},
        {"drivers": [{"playerID": ""}], "raceNumber": -1, "forcedCarModel": -1,
         "overrideDriverInfo": 0, "isServerAdmin": 0}]},
    "bop": {"entries": [{"track": "spa", "carModel": 3, "ballastKg": 0, "restrictor": 0}],
            "futureKey": 1},
}


class ConfigRulesTest(unittest.TestCase):
    def setUp(self):
        for name in ("cfg", "cfg-backups", "presets", "log"):
            shutil.rmtree(DATA / name, ignore_errors=True)
        for section, values in FORMS.items():
            main.store.write(section, values, backup=False)
        self.client = TestClient(main.app)
        self.client.cookies.set(COOKIE_NAME, main.auth.create_session("tester"))

    # ---------- helpers ----------
    def live(self):
        return {p.name: p.read_bytes() for p in (DATA / "cfg").glob("*.json")}

    def backups(self):
        return sorted(p.name for p in (DATA / "cfg-backups").glob("*")) if (DATA / "cfg-backups").is_dir() else []

    def put(self, section, data):
        return self.client.put(f"/api/config/{section}", json={"data": data})

    def assert_refused(self, r, *settings):
        """422 with a problem list naming these settings, in this order."""
        self.assertEqual(r.status_code, 422, r.text)
        detail = r.json()["detail"]
        self.assertIsInstance(detail["message"], str)
        self.assertEqual([p["setting"] for p in detail["problems"]], list(settings))
        self.assertEqual(detail["count"], len(settings))
        return detail

    def corrupt(self, section, text="not json"):
        (DATA / "cfg" / CONFIG_FILES[section]).write_bytes(("\ufeff" + text).encode("utf-16-le"))

    def preset(self, slug, configs):
        path = DATA / "presets" / f"{slug}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(("\ufeff" + json.dumps({"name": slug, "configs": configs})).encode("utf-16-le"))

    # ---------- saving a config tab ----------
    def test_issue_examples_are_refused_and_nothing_is_written(self):
        before = self.live()
        cases = [
            ("entrylist", {"entries": [{"raceNumber": "23", "drivers": []}]}, ["Entry 1 › raceNumber"]),
            ("settings", {"serverName": "x", "carGroup": 7, "maxCarSlots": "lots"}, ["carGroup", "maxCarSlots"]),
            ("event", {"track": None, "sessions": "Q"}, ["track", "sessions"]),
            ("event", {"track": "spa", "sessions": [{"sessionType": "R"}]}, ["sessions"]),
            ("configuration", {"udpPort": True}, ["udpPort", "tcpPort", "maxConnections"]),
            ("bop", {"entries": [None]}, ["Entry 1"]),
        ]
        for section, data, settings in cases:
            with self.subTest(data):
                detail = self.assert_refused(self.put(section, data), *settings)
                self.assertTrue(all(p["section"] == section for p in detail["problems"]))
        self.assertEqual(self.live(), before)
        self.assertEqual(self.backups(), [])

    def test_forms_defaults_and_unknown_keys_still_save(self):
        for section in CONFIG_FILES:
            for data in (FORMS[section], default_for(section)):
                with self.subTest(section=section, data=data):
                    self.assertEqual(self.put(section, data).status_code, 200, self.put(section, data).text)

    def test_ports(self):
        net = FORMS["configuration"]
        for value in (True, 0, 70000, 9201.0, "9201", None):
            with self.subTest(value):
                self.assert_refused(self.put("configuration", {**net, "udpPort": value}), "udpPort")
        self.assertEqual(self.put("configuration", {**net, "udpPort": 1, "tcpPort": 65535}).status_code, 200)

    def test_required_settings(self):
        net = {k: v for k, v in FORMS["configuration"].items() if k != "maxConnections"}
        self.assert_refused(self.put("configuration", net), "maxConnections")
        self.assert_refused(self.put("settings", {"carGroup": "GT3"}), "serverName")
        self.assert_refused(self.put("event", {"sessions": SESSIONS}), "track")
        self.assert_refused(self.put("event", {"track": "spa", "sessions": []}), "sessions")
        for section in ("eventRules", "assistRules", "entrylist", "bop"):
            with self.subTest(section):
                self.assertEqual(self.put(section, {}).status_code, 200)
        # Presets hold parts of sections: no required settings there.
        body = {"name": "part", "configs": {"event": {"track": "spa"}}}
        self.assertEqual(self.client.post("/api/presets", json=body).status_code, 200)

    def test_apply_checks_required_settings_on_the_merged_file(self):
        self.corrupt("event", json.dumps({k: v for k, v in FORMS["event"].items() if k != "track"}))
        self.preset("p", {"event": {"ambientTemp": 20}})
        before = self.live()
        self.assert_refused(self.client.post("/api/presets/p/apply"), "track")
        self.assertEqual(self.live(), before)
        self.preset("q", {"event": {"track": "spa"}})  # supplies what is missing
        self.assertEqual(self.client.post("/api/presets/q/apply").status_code, 200)

    def test_flags_and_numbers(self):
        for value in (True, False, 0, 1, 1.0):
            with self.subTest(value):
                self.assertEqual(self.put("assistRules", {"disableAutosteer": value}).status_code, 200)
        for value in (2, -1, "1", None, [1]):
            with self.subTest(value):
                self.assert_refused(self.put("assistRules", {"disableAutosteer": value}), "disableAutosteer")
        self.assert_refused(self.put("assistRules", {"stabilityControlLevelMax": True}), "stabilityControlLevelMax")

    def test_race_weekend_needs_a_practice_or_qualifying_session(self):
        detail = self.assert_refused(
            self.put("event", {"track": "spa", "sessions": [{"sessionType": "R"}, {"sessionType": "R"}]}), "sessions")
        self.assertIn("practice or qualifying", detail["problems"][0]["message"])
        self.assert_refused(self.put("event", {"track": "spa", "sessions": [{"sessionType": "X"}]}),
                            "Session 1 › sessionType", "sessions")
        self.assertEqual(self.put("event", {"track": "spa", "sessions": [{"sessionType": "P"}]}).status_code, 200)

    def test_values_that_cannot_be_stored(self):
        before = self.live()
        for raw in ('{"data": {"futureKey": NaN}}', '{"data": {"futureKey": "\\ud800"}}'):
            with self.subTest(raw):
                r = self.client.put("/api/config/bop", content=raw, headers={"Content-Type": "application/json"})
                self.assert_refused(r, "")
        self.assertEqual(self.live(), before)

    def test_nesting_limit_matches_import(self):
        def deep(levels):  # levels of lists and objects, counting the section itself
            return {"entries": [], "x": json.loads("[" * (levels - 1) + "]" * (levels - 1))}
        self.assertEqual(self.put("bop", deep(31)).status_code, 200)
        self.assertEqual(self.client.post("/api/presets", json={"name": "deep", "configs": {"bop": deep(31)}}).status_code, 200)
        exported = self.client.get("/api/presets/deep/export")
        r = self.client.post("/api/presets/import", data={"name": "deep2"},
                             files={"file": ("x.accpreset.json", exported.content, "application/json")})
        self.assertEqual(r.status_code, 200, r.text)
        for levels in (32, 900):
            with self.subTest(levels):
                self.assert_refused(self.put("bop", deep(levels)), "")

    def test_problem_list_is_capped(self):
        detail = self.put("bop", {"entries": [{"track": 1}] * 200}).json()["detail"]
        self.assertEqual((len(detail["problems"]), detail["count"]), (50, 200))

    def test_labels(self):
        problems = check("entrylist", {"entries": [{}, {"drivers": [{}, {"playerID": 7}]}]})
        self.assertEqual(problems, [{"section": "entrylist", "setting": "Entry 2 › Driver 2 › playerID",
                                     "message": "must be text"}])
        self.assertEqual(check("bop", []), [{"section": "bop", "setting": "", "message": "must be a JSON object"}])

    # ---------- unreadable live files ----------
    def test_unreadable_file_is_offered_for_repair(self):
        self.corrupt("bop", '{"entries": [\n  {"track": "spa" "carModel": 3}\n]}')
        r = self.client.get("/api/config/bop")
        self.assertEqual(r.status_code, 422)
        detail = r.json()["detail"]
        self.assertIn("bop.json is not valid JSON", detail["message"])
        self.assertEqual((detail["unreadable"]["line"], detail["unreadable"]["column"]), (2, 19))
        self.assertTrue(detail["unreadable"]["text"].startswith('{"entries"'))  # BOM removed
        self.assertEqual(self.client.get("/api/config").json()["bop"]["_error"], detail["message"])
        self.assertEqual(self.put("bop", {"entries": []}).status_code, 200)  # repair works
        self.assertEqual(self.client.get("/api/config/bop").status_code, 200)

    def test_files_without_a_bom(self):
        text = '{\n  "entries": [{"track": "spa", "carModel": 3}]\n}'
        for label, raw in (("utf-8, even length", text.encode()), ("utf-8, odd length", (text + " ").encode()),
                           ("utf-8 with BOM", b"\xef\xbb\xbf" + text.encode()),
                           ("utf-16le without BOM", text.encode("utf-16-le")),
                           ("utf-8, not ASCII", '{"entries": [], "x": "Zoë"}'.encode())):
            with self.subTest(label):
                (DATA / "cfg" / "bop.json").write_bytes(raw)
                r = self.client.get("/api/config/bop")
                self.assertEqual(r.status_code, 200, r.text)
                self.assertIn("entries", r.json())
        self.assertEqual(self.client.get("/api/config/bop").json()["x"], "Zoë")
        self.assertEqual(len(self.client.get("/api/config/bop").json()), 2)

    def test_problems_of_a_live_file(self):
        self.assertEqual(self.client.get("/api/config/event/problems").json(), {"problems": [], "count": 0})
        self.corrupt("event", json.dumps({**FORMS["event"], "ambientTemp": "hot"}))
        r = self.client.get("/api/config/event/problems").json()
        self.assertEqual(([p["setting"] for p in r["problems"]], r["count"]), (["ambientTemp"], 1))
        self.corrupt("bop")
        r = self.client.get("/api/config/bop/problems").json()
        self.assertIn("bop.json is not valid JSON", r["problems"][0]["message"])
        self.assertEqual(self.client.get("/api/config/nope/problems").status_code, 400)

    def test_preset_list_marks_presets_that_fail_the_check(self):
        self.preset("race-only", {"event": {"track": "spa", "sessions": [{"sessionType": "R"}]}})
        self.preset("good", {"event": {"track": "spa"}})
        listed = {p["file"]: p for p in self.client.get("/api/presets").json()["presets"]}
        self.assertEqual(listed["race-only"].get("problems"), 1)
        self.assertNotIn("problems", listed["good"])
        stored = (DATA / "presets" / "race-only.json").read_bytes().decode("utf-16-le")
        self.assertNotIn('"problems"', stored)  # added by list() only, never written

    def test_saving_a_preset_refuses_an_unreadable_section(self):
        self.corrupt("bop")
        body = {"name": "n4", "configs": self.client.get("/api/config").json()}
        detail = self.assert_refused(self.client.post("/api/presets", json=body), "")
        self.assertEqual(detail["problems"][0]["section"], "bop")
        self.assertFalse((DATA / "presets" / "n4.json").exists())

    def test_saving_a_preset_ignores_sections_presets_never_hold(self):
        self.corrupt("configuration")
        body = {"name": "fine", "configs": self.client.get("/api/config").json()}
        self.assertEqual(self.client.post("/api/presets", json=body).status_code, 200)

    def test_saving_a_preset_refuses_invalid_values(self):
        body = {"name": "bad", "configs": {"event": {"track": 5, "sessions": SESSIONS}}}
        self.assert_refused(self.client.post("/api/presets", json=body), "track")
        self.assertFalse((DATA / "presets" / "bad.json").exists())

    def test_apply_writes_nothing_when_a_live_file_is_bad(self):
        self.preset("p", {"event": {"track": "spa"}, "bop": {"entries": []}})
        for text, message in (("not json", "bop.json is not valid JSON"), ("[1, 2]", "must be a JSON object")):
            with self.subTest(text):
                self.corrupt("bop", text)
                before = self.live()
                detail = self.assert_refused(self.client.post("/api/presets/p/apply"), "")
                self.assertIn(message, detail["problems"][0]["message"])
                self.assertTrue(detail["message"].startswith("No changes were made"))
                self.assertEqual(self.live(), before)
                self.assertEqual(self.backups(), [])

    def test_apply_checks_live_values_the_preset_does_not_replace(self):
        self.corrupt("event", json.dumps({**FORMS["event"], "ambientTemp": "hot"}))
        self.preset("p", {"event": {"track": "spa"}})
        before = self.live()
        self.assert_refused(self.client.post("/api/presets/p/apply"), "ambientTemp")
        self.assertEqual(self.live(), before)

    def test_old_invalid_presets_are_refused_by_apply_and_export(self):
        self.preset("race-only", {"event": {"track": "spa", "sessions": [{"sessionType": "R"}]}})
        before = self.live()
        self.assert_refused(self.client.post("/api/presets/race-only/apply"), "sessions")
        self.assert_refused(self.client.get("/api/presets/race-only/export"), "sessions")
        self.assertEqual(self.live(), before)
        self.assertEqual(self.client.delete("/api/presets/race-only").status_code, 200)

    def test_apply_and_round_trip_still_work(self):
        self.preset("good", {"event": {"track": "spa", "sessions": SESSIONS}, "bop": FORMS["bop"]})
        r = self.client.post("/api/presets/good/apply")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(sorted(r.json()["applied"]), ["bop", "event"])
        self.assertEqual(main.store.read("event")["track"], "spa")
        exported = self.client.get("/api/presets/good/export")
        self.assertEqual(exported.status_code, 200)
        r = self.client.post("/api/presets/import", data={"name": "again"},
                             files={"file": ("x.accpreset.json", exported.content, "application/json")})
        self.assertEqual(r.status_code, 200, r.text)


if __name__ == "__main__":
    unittest.main()
```

```python file=test_preset_transfer.py
<<<<<<<
        self.assertIsInstance(r.json()["detail"], str)
        self.assertIsNone(self.saved("imported"))
=======
        detail = r.json()["detail"]  # text, or an object with a problem list
        self.assertIsInstance(detail if isinstance(detail, str) else detail["message"], str)
        self.assertIsNone(self.saved("imported"))
>>>>>>>
```

**Verified so far (after the review, 2026-12-21):** the backend code in section 4 was applied to a throwaway copy (`qa_run.py proto`). On it, `test_config_rules.py` (22 tests) and `test_preset_transfer.py` (30 tests, with the `assert_rejected()` change) pass, and all 115 command-line checks in groups A to E of the test plan pass. On the unchanged app at `07ac3bc`, 70 of the 111 checks in groups B to E fail, each for a problem this design fixes. (First draft: 17 tests and 86 checks, 56 failing on the unchanged app.) Two of them show damage beyond the issue: apply writes `event.json` before failing on a broken `bop.json`, and a NaN ambient temperature is written into `event.json` as is. The frontend (section 5) is described in prose and was not built. The browser tests have not been run.

The prototype run also found one problem in the first draft, which this design now covers. A value nested 33 to 900 levels deep could be saved, stored in a preset and exported, and the exported file was then refused on import. The nesting limit now lives in `config_rules.py`, shared by saving and import (test plan E2).

## 7. Existing issues nearby

Already in the code. Do not fix them as part of this change.

- **Forms replace values that are not in their lists** ([#4](https://github.com/Crooked-One/matts-acc-manager/issues/4)). With `red_bull_ring` live, saving the Race Weekend form writes `barcelona`. The new check cannot see this, because `barcelona` is valid.
- **The other tabs show defaults after any load error** other than an unreadable file, and that warning is also wiped by `renderEditor()`. Saving then writes the defaults over the live file.
- **Presets with `/` in the name** and **names without letters or digits** (see section 10 of the preset import/export design).
- **Removing a nested item in Advanced JSON**, such as one session or one entry, is not asked about. Only top-level settings are compared (section 5.2).

Two issues that were listed here are now part of this design: files without a BOM (section 4.2) and Advanced JSON dropping settings (sections 4.1 and 5.2).

## 8. Review answers (2026-12-21)

Every question from the first draft was answered by the user; the decisions table (section 2) has the result.

1. **BOM-less UTF-8:** included (section 4.2).
2. **Advanced JSON dropping settings:** the page asks before removing settings, and the server requires the few settings the game needs on every whole-file save. Agreeing to remove one of those still ends in the problem list, because the value check alone would not notice a missing setting.
3. **Invalid old presets:** marked "needs fixing" in the list; Apply and Export still refuse them.
4. **Race-only weekends:** refused, with a message that explains why and how to fix it. No official Kunos text was found; community reports and hosting providers agree.
5. **Ranges:** later, in [issue #5](https://github.com/Crooked-One/matts-acc-manager/issues/5).
6. **Issue #4:** separate, after this fix. Values outside the completed lists will warn, never fail.

The review also found three paths the first draft missed, now covered: a config tab whose file reads but holds invalid values (section 5.2), Preview with an unreadable live section, and the import dialog's "Yes, Apply and Restart" (section 5.4).

## 9. Definition of done

- Behaviour in place, `test_config_rules.py`, `test_preset_transfer.py` and the test plan passing.
- README line 19 ("Light validation …") replaced: every save is checked, nothing is written when a value is wrong or a required setting is missing, a tab warns about problems in its file, and a tab whose file cannot be read offers the file's text for repair.
- Forms save everything they saved before, including unknown keys and `true`/`false` for 0/1.
- No new dependencies. No version bump.
