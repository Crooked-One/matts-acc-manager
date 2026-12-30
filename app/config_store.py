"""Read/write ACC dedicated server config files.

ACC stores its settings as JSON files in <server>/cfg. Kunos requires every
file to be UTF-16LE with BOM; plain UTF-8 can make the server misread values.
We also keep a timestamped backup before every write.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import hashlib
import json
import threading
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any, NamedTuple

from .config_compare import COMBINED, canonical, combine, compare, same
from .config_rules import MAX_DEPTH, ConfigProblems, check_file, problem, too_deep, true_false
from .safe_files import UNCHANGED, WriteFailed, write_files

# Logical name -> filename in the cfg folder
CONFIG_FILES: dict[str, str] = {
    "configuration": "configuration.json",
    "settings": "settings.json",
    "event": "event.json",
    "eventRules": "eventRules.json",
    "assistRules": "assistRules.json",
    "entrylist": "entrylist.json",
    "bop": "bop.json",
}

# Optional files (private multiplayer etc.) may not exist yet
REQUIRED = {"configuration", "settings", "event"}


def default_for(name: str) -> dict[str, Any]:
    """Sensible starting config for a section whose file does not exist yet."""
    defaults: dict[str, dict[str, Any]] = {
        "configuration": {
            "udpPort": 9201, "tcpPort": 9201, "maxConnections": 30,
            "registerToLobby": 1, "lanDiscovery": 1, "configVersion": 1,
        },
        "settings": {
            "serverName": "ACC Server", "adminPassword": "", "password": "",
            "spectatorPassword": "", "carGroup": "GT3", "maxCarSlots": 30,
            "trackMedalsRequirement": 0, "safetyRatingRequirement": -1,
            "racecraftRatingRequirement": -1, "dumpLeaderboards": 1,
            "dumpEntryList": 0, "isRaceLocked": 0, "isPrepPhaseLocked": 0,
            "shortFormationLap": 1, "formationLapType": 3,
            "doDriverSwapBroadcast": 1, "allowAutoDQ": 1,
            "randomizeTrackWhenEmpty": 0, "ignorePrematureDisconnects": 1,
            "latencyStrategy": 0,
            "centralEntryListPath": "", "configVersion": 1,
        },
        "event": {
            "track": "monza", "preRaceWaitingTimeSeconds": 80,
            "sessionOverTimeSeconds": 120, "ambientTemp": 22,
            "cloudLevel": 0.1, "rain": 0.0, "weatherRandomness": 1,
            "sessions": [
                {"hourOfDay": 17, "dayOfWeekend": 1, "timeMultiplier": 1,
                 "sessionType": "P", "sessionDurationMinutes": 20},
                {"hourOfDay": 14, "dayOfWeekend": 2, "timeMultiplier": 1,
                 "sessionType": "Q", "sessionDurationMinutes": 15},
                {"hourOfDay": 16, "dayOfWeekend": 3, "timeMultiplier": 2,
                 "sessionType": "R", "sessionDurationMinutes": 30},
            ],
            "configVersion": 1,
        },
        "eventRules": {
            "qualifyStandingType": 1, "pitWindowLengthSec": -1,
            "driverStintTimeSec": -1, "mandatoryPitstopCount": 0,
            "maxTotalDrivingTime": -1, "maxDriversCount": 1,
            "isRefuellingAllowedInRace": True, "isRefuellingTimeFixed": False,
            "isMandatoryPitstopRefuellingRequired": False,
            "isMandatoryPitstopTyreChangeRequired": False,
            "isMandatoryPitstopSwapDriverRequired": False, "tyreSetCount": 50,
        },
        "assistRules": {
            "stabilityControlLevelMax": 100, "disableAutosteer": 1,
            "disableAutoLights": 0, "disableAutoWiper": 0,
            "disableAutoEngineStart": 0, "disableAutoPitLimiter": 0,
            "disableAutoGear": 0, "disableAutoClutch": 0, "disableIdealLine": 0,
        },
        "entrylist": {"entries": [], "forceEntryList": 0},
        "bop": {"entries": []},
    }
    # fresh copy each call so callers can mutate freely
    return json.loads(json.dumps(defaults.get(name, {})))


def without_old_names(name: str, settings: Any) -> Any:
    """Server settings without isPrePhaseLocked. Older versions of the app wrote this name and
    the game never read it. Its value is dropped on purpose: a lock that never had an effect
    must not start to work by itself."""
    if name != "settings" or not isinstance(settings, dict):
        return settings
    return {k: v for k, v in settings.items() if k != "isPrePhaseLocked"}


def decode(raw: bytes) -> str:
    """UTF-16LE with a BOM (what ACC and this app write), UTF-16LE without one,
    or UTF-8 with or without a BOM (what text editors write). Config text starts
    with an ASCII character, so UTF-16LE has a zero second byte and UTF-8 never does."""
    if raw.startswith(b"\xff\xfe"):
        return raw[2:].decode("utf-16-le", errors="replace")
    if len(raw) >= 2 and raw[1] == 0:
        return raw.decode("utf-16-le", errors="replace")
    return raw.decode("utf-8-sig", errors="replace")


def parse_config(name: str, raw: bytes) -> Any:
    """The settings in a file, for comparing. ValueError if it is not valid JSON or holds what an answer
    cannot, RecursionError if it is nested far deeper than any save allows."""
    settings = json.loads(decode(raw))
    canonical(settings)
    json.dumps(settings, ensure_ascii=False, allow_nan=False).encode()
    return without_old_names(name, settings)


class ConfigUnreadable(ValueError):
    """A live file that is not valid JSON. `line` and `column` count from 1 in `text`."""

    def __init__(self, name: str, filename: str, error: json.JSONDecodeError, text: str, version: str):
        self.name, self.text, self.line, self.column = name, text, error.lineno, error.colno
        self.version = version
        super().__init__(f"{filename} is not valid JSON: {error.msg} (line {error.lineno}, column {error.colno})")


# States of a live file, as a refused save reports them.
CHANGED, DELETED, UNREADABLE = "changed", "deleted", "unreadable"
NO_FILE = "no file"  # the version of a file that does not exist


def _bytes_version(raw: bytes) -> str:
    """Names the content of a file that cannot be read or compared."""
    return "bytes-" + hashlib.sha256(raw).hexdigest()


def _settings_version(settings: Any, raw: bytes = b"") -> str:
    """Names the settings in a file, whatever its layout."""
    try:
        return "settings-" + hashlib.sha256(canonical(settings).encode()).hexdigest()
    except RecursionError:  # nested far deeper than any save allows
        return _bytes_version(raw)


class Live(NamedTuple):
    """What one read of a live file found. `settings` is for the state CHANGED only."""
    state: str
    version: str
    settings: Any = None


class ConfigChanged(ValueError):
    """Raised instead of writing anything when a save would undo a newer change. `settings`
    is the answer of compare(), or empty when the file cannot be compared."""

    def __init__(self, live: Live, settings: list[dict[str, Any]]):
        self.state, self.version, self.settings = live.state, live.version, settings
        super().__init__("Nothing was saved, because the settings were changed after they were loaded.")


class ConfigStore:
    def __init__(self, cfg_dir: str | Path):
        self.cfg_dir = Path(cfg_dir)
        self.backup_dir = self.cfg_dir.parent / "cfg-backups"
        # Held from reading a file until it is written, by everything that writes one: the
        # routes run in threads. Reentrant, because save() calls write().
        self.lock = threading.RLock()
        # Called before files are written, and afterwards with their names. See RunningSettings.look().
        self.look: Callable[[Iterable[str]], None] = lambda wrote=(): None

    # ---------- existence ----------
    def path_for(self, name: str) -> Path:
        if name not in CONFIG_FILES:
            raise KeyError(f"Unknown config section '{name}'")
        return self.cfg_dir / CONFIG_FILES[name]

    def status(self) -> dict[str, Any]:
        out: dict[str, Any] = {"cfg_dir": str(self.cfg_dir), "exists": self.cfg_dir.is_dir(), "files": {}}
        for name, fname in CONFIG_FILES.items():
            p = self.cfg_dir / fname
            out["files"][name] = {
                "filename": fname,
                "present": p.is_file(),
                "required": name in REQUIRED,
            }
        return out

    # ---------- read ----------
    _decode = staticmethod(decode)

    def read(self, name: str) -> dict[str, Any]:
        return self.read_with_version(name)[0]

    def read_with_version(self, name: str) -> tuple[dict[str, Any], str]:
        """The settings and their version, both from one read of the file."""
        p = self.path_for(name)
        with self.lock:  # never a file that is half written
            if not p.is_file():
                # Missing files (optional ones especially) fall back to sensible
                # defaults so the GUI can present a full form from the start.
                return default_for(name), NO_FILE
            raw = p.read_bytes()
        text = self._decode(raw)
        try:
            settings = json.loads(text)
        except json.JSONDecodeError as e:
            raise ConfigUnreadable(name, p.name, e, text, _bytes_version(raw)) from e
        settings = without_old_names(name, settings)
        return settings, _settings_version(settings, raw)

    def _live(self, name: str) -> Live:
        """The file as it is now, for save()."""
        p = self.path_for(name)
        try:
            if not p.is_file():
                return Live(DELETED, NO_FILE)
            raw = p.read_bytes()
        except OSError as e:
            raise ValueError(f"{p.name} could not be checked, so nothing was saved: {e.strerror}") from e
        try:
            settings = parse_config(name, raw)
        except (ValueError, RecursionError):
            return Live(UNREADABLE, _bytes_version(raw))
        return Live(CHANGED, _settings_version(settings), settings)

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

    # ---------- write ----------
    def _backup(self, name: str) -> Path:
        """Where the next backup of a file goes. write_files() makes it."""
        p = self.path_for(name)
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        dest, n = self.backup_dir / f"{p.stem}.{stamp}{p.suffix}", 1
        while dest.exists():  # a second write within this second, or the clock was set back
            n += 1
            dest = self.backup_dir / f"{p.stem}.{stamp}_{n:02}{p.suffix}"  # "_" sorts after "."
        return dest

    def _put(self, contents: dict[str, bytes], backup: bool = True) -> dict[str, Path | None]:
        """Write these files, all or none. Returns the backups. Every write goes through here."""
        with self.lock:
            self.look()
            try:
                kept = write_files({name: (self.path_for(name), content) for name, content in contents.items()},
                                   self._backup if backup else None)
            except WriteFailed as e:  # some files can hold the new content all the same
                self.look([name for name, state in e.states.items() if state != UNCHANGED])
                raise
            self.look(contents)
            return kept

    def put_back(self, contents: dict[str, bytes]) -> None:
        """Put old files back as they were, also with settings that a save would refuse. Raises WriteFailed."""
        self._put(contents)

    def write(self, name: str, data: dict[str, Any], backup: bool = True) -> dict[str, Any]:
        """Check and write one config file as UTF-16LE with BOM. Raises ConfigProblems, or
        WriteFailed when the disk refuses it."""
        content = self._content(name, data)
        kept = self._put({name: content}, backup)[name]
        return {"written": str(self.path_for(name)), "bytes": len(content), "backup": str(kept) if kept else None}

    def _content(self, name: str, data: dict[str, Any]) -> bytes:
        """The settings, checked, as they go into the file."""
        if name not in CONFIG_FILES:
            raise KeyError(f"Unknown config section '{name}'")
        data = without_old_names(name, data)
        problems = self.validate(name, data)
        if problems:
            raise ConfigProblems(problems)
        return ("\ufeff" + json.dumps(true_false(name, data), indent=2, ensure_ascii=False)).encode("utf-16-le")

    def save(self, name: str, data: dict[str, Any], version: str, base: Any, changed: list[str],
             choice: str | None = None, seen: str = "") -> dict[str, Any]:
        """Write one file for a tab that loaded it earlier, unless that would undo a newer
        change. Then nothing is written and ConfigChanged is raised.

        version, base   what the tab loaded; base is None if that was not valid JSON
        changed         the settings that the user changed in the tab
        choice, seen    the user's answer to an earlier ConfigChanged, and its version:
                        COMBINED writes the newest settings with the user's changes that do
                        not conflict, any other choice writes `data` as it is

        The answer has the version of the file as written. Its "corrected" is true if that
        differs from `data`, also only as 1 differs from true: the tab then loads it again.

        WriteFailed has the version of the file too if the disk refused the old content as well.
        With it the tab can save again without being told that somebody else changed the file. Not
        after a choice: then there were newer settings, and the next save must ask again.
        """
        sent = data
        if too_deep(data, MAX_DEPTH - 1):  # before anything here goes through it level by level
            raise ConfigProblems([problem(name, "", "is nested too deeply")])
        data = without_old_names(name, data)
        with self.lock:
            live = self._live(name)
            try:
                settings = compare(base, live.settings, data, changed) \
                    if live.state == CHANGED and base is not None else []
                if choice:
                    ask = seen != live.version
                elif version == live.version:
                    ask = False
                elif live.state != CHANGED:
                    ask = True
                elif base is None:
                    ask = not same(live.settings, data)
                else:
                    ask = any(s["group"] != "yours" for s in settings)
            except RecursionError as e:
                raise ValueError("The settings are nested too deeply to compare, so nothing was saved") from e
            if ask:
                raise ConfigChanged(live, settings)
            if choice == COMBINED:
                data = combine(live.settings, data, settings)
            try:
                result = self.write(name, data)
            except WriteFailed as e:
                if not e.unchanged and not choice:
                    with contextlib.suppress(ValueError):  # it cannot even be read
                        e.version = self._live(name).version
                raise
            written, version = self.read_with_version(name)
        return {**result, "version": version, "corrected": json.dumps(written) != json.dumps(sent)}

    def write_many(self, changes: dict[str, dict[str, Any]]) -> None:
        """Check every section, then write all of them or none. Raises ConfigProblems, or
        WriteFailed, whose states say if some could not be taken back."""
        problems = [p for name, data in changes.items() for p in self.validate(name, data)]
        if problems:
            raise ConfigProblems(problems)
        self._put({name: self._content(name, data) for name, data in changes.items()})

    # ---------- validation: the rules are in config_rules.py ----------
    def validate(self, name: str, data: Any) -> list[dict[str, str]]:
        """Problems in a whole live file, required settings included."""
        errs = check_file(name, data)
        return errs