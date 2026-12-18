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

    def read(self, name: str) -> dict[str, Any]:
        p = self.path_for(name)
        if not p.is_file():
            # Missing files (optional ones especially) fall back to sensible
            # defaults so the GUI can present a full form from the start.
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
        """Validate and write one config file as UTF-16LE with BOM."""
        if name not in CONFIG_FILES:
            raise KeyError(f"Unknown config section '{name}'")
        errors = self.validate(name, data)
        if errors:
            raise ValueError("; ".join(errors))
        p = self.path_for(name)
        backup_path = self._backup(name) if backup else None
        self.cfg_dir.mkdir(parents=True, exist_ok=True)
        payload = "\ufeff" + json.dumps(data, indent=2, ensure_ascii=False)
        p.write_bytes(payload.encode("utf-16-le"))
        return {"written": str(p), "bytes": p.stat().st_size, "backup": str(backup_path) if backup_path else None}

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
        return errs