"""Read/write ACC dedicated server config files.

ACC stores its settings as JSON files in <server>/cfg. Kunos requires every
file to be UTF-16LE with BOM; plain UTF-8 can make the server misread values.
We also keep a timestamped backup before every write.
"""
from __future__ import annotations

import datetime as dt
import json
import shutil
from pathlib import Path
from typing import Any

from .config_rules import ConfigProblems, check_file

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
            "dumpEntryList": 0, "isRaceLocked": 0, "isPrePhaseLocked": 0,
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


class ConfigUnreadable(ValueError):
    """A live file that is not valid JSON. `line` and `column` count from 1 in `text`."""

    def __init__(self, name: str, filename: str, error: json.JSONDecodeError, text: str):
        self.name, self.text, self.line, self.column = name, text, error.lineno, error.colno
        super().__init__(f"{filename} is not valid JSON: {error.msg} (line {error.lineno}, column {error.colno})")


class ConfigStore:
    def __init__(self, cfg_dir: str | Path):
        self.cfg_dir = Path(cfg_dir)
        self.backup_dir = self.cfg_dir.parent / "cfg-backups"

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
    @staticmethod
    def _decode(raw: bytes) -> str:
        """UTF-16LE with a BOM (what ACC and this app write), UTF-16LE without one,
        or UTF-8 with or without a BOM (what text editors write). Config text starts
        with an ASCII character, so UTF-16LE has a zero second byte and UTF-8 never does."""
        if raw.startswith(b"\xff\xfe"):
            return raw[2:].decode("utf-16-le", errors="replace")
        if len(raw) >= 2 and raw[1] == 0:
            return raw.decode("utf-16-le", errors="replace")
        return raw.decode("utf-8-sig", errors="replace")

    def read(self, name: str) -> dict[str, Any]:
        p = self.path_for(name)
        if not p.is_file():
            # Missing files (optional ones especially) fall back to sensible
            # defaults so the GUI can present a full form from the start.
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

    # ---------- write ----------
    def _backup(self, name: str) -> Path | None:
        p = self.path_for(name)
        if not p.is_file():
            return None
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        dest = self.backup_dir / f"{p.stem}.{stamp}{p.suffix}"
        shutil.copy2(p, dest)
        return dest

    def write(self, name: str, data: dict[str, Any], backup: bool = True) -> dict[str, Any]:
        """Check and write one config file as UTF-16LE with BOM. Raises ConfigProblems."""
        if name not in CONFIG_FILES:
            raise KeyError(f"Unknown config section '{name}'")
        problems = self.validate(name, data)
        if problems:
            raise ConfigProblems(problems)
        p = self.path_for(name)
        backup_path = self._backup(name) if backup else None
        self.cfg_dir.mkdir(parents=True, exist_ok=True)
        payload = "\ufeff" + json.dumps(data, indent=2, ensure_ascii=False)
        p.write_bytes(payload.encode("utf-16-le"))
        return {"written": str(p), "bytes": p.stat().st_size, "backup": str(backup_path) if backup_path else None}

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
        return errs