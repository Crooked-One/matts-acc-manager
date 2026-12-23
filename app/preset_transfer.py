"""What a preset may hold, and portable preset files for export and import.

A portable file holds only race-related values. Server identity, passwords,
network settings and admin rights are removed on export AND again on import,
because an imported file may be hand-edited or come from someone else.
"""
from __future__ import annotations

import datetime as dt
import json
from typing import Any

from .config_rules import ConfigProblems, check_all, too_deep, true_false

FORMAT = "acc-manager-preset"
FORMAT_VERSION = 1
FILE_SUFFIX = ".accpreset.json"
MAX_IMPORT_BYTES = 1024 * 1024
MAX_NAME_LEN = 64
MAX_LABEL_LEN = 100

# Sections that may travel. "configuration" (ports, lobby) is never portable.
PORTABLE_SECTIONS = ("settings", "event", "eventRules", "assistRules", "entrylist", "bop")

# settings.json mixes identity and race options, so only these keys travel.
# This is an allowlist: a key nobody has reviewed stays on the server.
PORTABLE_SETTINGS = frozenset({
    "carGroup", "safetyRatingRequirement", "racecraftRatingRequirement",
    "trackMedalsRequirement", "isRaceLocked", "isPrepPhaseLocked",
    "shortFormationLap", "formationLapType", "doDriverSwapBroadcast",
    "allowAutoDQ", "randomizeTrackWhenEmpty",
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
            out[section] = true_false(section, values)
    return out


def _check(configs: dict[str, dict[str, Any]]) -> None:
    problems = check_all(configs)
    if problems:
        raise ConfigProblems(problems)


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


def build_export(preset: Any, app_version: str) -> bytes:
    if not isinstance(preset, dict):
        raise ValueError("the preset file is damaged")
    configs = portable_configs(preset.get("configs"))
    if not configs:
        raise ValueError("this preset has no race settings to export")
    _check(configs)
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
    if too_deep(doc.get("configs")):  # deep nesting could be saved but would break the preset list
        raise ValueError("the file is nested too deeply")
    configs = portable_configs(doc.get("configs"))
    if not configs:
        raise ValueError("the file contains no race settings")
    _check(configs)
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
