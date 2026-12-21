"""What a preset may hold, and portable preset files for export and import.

A portable file holds only race-related values. Server identity, passwords,
network settings and admin rights are removed on export AND again on import,
because an imported file may be hand-edited or come from someone else.
"""
from __future__ import annotations

import datetime as dt
import json
from typing import Any

FORMAT = "acc-manager-preset"
FORMAT_VERSION = 1
FILE_SUFFIX = ".accpreset.json"
MAX_IMPORT_BYTES = 1024 * 1024
MAX_DEPTH = 32  # real presets use about six levels
MAX_NAME_LEN = 64
MAX_LABEL_LEN = 100

# Sections that may travel. "configuration" (ports, lobby) is never portable.
PORTABLE_SECTIONS = ("settings", "event", "eventRules", "assistRules", "entrylist", "bop")

# settings.json mixes identity and race options, so only these keys travel.
# This is an allowlist: a key nobody has reviewed stays on the server.
PORTABLE_SETTINGS = frozenset({
    "carGroup", "safetyRatingRequirement", "racecraftRatingRequirement",
    "trackMedalsRequirement", "isRaceLocked", "isPrePhaseLocked",
    "shortFormationLap", "formationLapType", "doDriverSwapBroadcast",
    "allowAutoDQ", "randomizeTrackWhenEmpty",
})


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


def race_configs(configs: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Return only the race settings: what any preset on this server may hold.

    Unlike portable_configs() this keeps admin ticks, because the preset stays on
    this server, and it skips malformed sections instead of raising.
    """
    out: dict[str, dict[str, Any]] = {}
    for section in PORTABLE_SECTIONS:
        values = configs.get(section)
        if not isinstance(values, dict) or "_error" in values:
            continue
        if section == "settings":
            values = {k: v for k, v in values.items() if k in PORTABLE_SETTINGS}
        if values:
            out[section] = values
    return out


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


def _object_list(section: str, key: str, value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list) or not all(isinstance(v, dict) for v in value):
        raise ValueError(f"{section}: '{key}' must be a list of objects")
    return value


def portable_configs(configs: Any) -> dict[str, dict[str, Any]]:
    """Return a new dict with only the portable values. The input is not changed."""
    if not isinstance(configs, dict):
        raise ValueError("'configs' must be an object")
    out: dict[str, dict[str, Any]] = {}
    for section in PORTABLE_SECTIONS:
        if section not in configs:
            continue
        values = configs[section]
        if not isinstance(values, dict):
            raise ValueError(f"{section}: must be an object")
        if "_error" in values:  # marker left by ConfigStore.read_all_present()
            continue
        if section == "settings":
            clean = {k: v for k, v in values.items()
                     if k in PORTABLE_SETTINGS and isinstance(v, (str, int, float))}
        else:
            clean = dict(values)
        if section == "event" and "sessions" in clean:
            _object_list(section, "sessions", clean["sessions"])
        if section in ("entrylist", "bop") and "entries" in clean:
            entries = _object_list(section, "entries", clean["entries"])
            if section == "entrylist":
                for entry in entries:
                    if "drivers" in entry:
                        _object_list(section, "drivers", entry["drivers"])
                clean["entries"] = [{**e, "isServerAdmin": 0} for e in entries]
        if clean:
            out[section] = clean
    return out


def _too_deep(value: Any) -> bool:
    """True if lists/objects are nested more than MAX_DEPTH levels. Not recursive."""
    level = [value]
    for _ in range(MAX_DEPTH + 1):
        level = [v for v in level if isinstance(v, (dict, list))]
        if not level:
            return False
        level = [child for v in level for child in (v.values() if isinstance(v, dict) else v)]
    return True


def build_export(preset: Any, app_version: str) -> bytes:
    if not isinstance(preset, dict):
        raise ValueError("the preset file is damaged")
    configs = portable_configs(preset.get("configs"))
    if not configs:
        raise ValueError("this preset has no race settings to export")
    name = str(preset.get("name") or "")
    doc = {
        "format": FORMAT,
        "formatVersion": FORMAT_VERSION,
        "exportedAt": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "appVersion": app_version,
        "preset": {"name": name, "label": str(preset.get("label") or name)},
        "configs": configs,
    }
    return json.dumps(doc, indent=2, ensure_ascii=False).encode("utf-8")


def parse_import(raw: bytes) -> dict[str, dict[str, Any]]:
    """Check an uploaded file and return its portable configs, or raise ValueError."""
    if len(raw) > MAX_IMPORT_BYTES:
        raise ValueError("the file is too large (limit 1 MB)")
    try:
        doc = json.loads(raw)  # detects UTF-8 / UTF-16; do not use ConfigStore._decode
    except (ValueError, RecursionError) as e:
        raise ValueError("the file is not valid JSON") from e
    if not isinstance(doc, dict) or doc.get("format") != FORMAT:
        raise ValueError("this is not an ACC Manager preset file")
    version = doc.get("formatVersion")
    if type(version) is not int or version < 1:
        raise ValueError("the file has no valid format version")
    if version > FORMAT_VERSION:
        raise ValueError("this file was made by a newer version of ACC Manager — update this server first")
    if _too_deep(doc.get("configs")):  # see section 5.5
        raise ValueError("the file is nested too deeply")
    configs = portable_configs(doc.get("configs"))
    if not configs:
        raise ValueError("the file contains no race settings")
    check_types(configs)
    try:
        # Same encoder settings as PresetStore.save(); also rejects NaN/Infinity,
        # which would otherwise break GET /api/presets for every preset.
        json.dumps(configs, indent=2, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except ValueError as e:
        raise ValueError("the file contains values that cannot be stored") from e
    return configs


def clean_text(value: str, field: str, limit: int) -> str:
    """Collapse whitespace (newlines would forge activity-log lines) and cap length."""
    text = " ".join(value.split())
    if len(text) > limit:
        raise ValueError(f"{field} must be at most {limit} characters")
    return text
