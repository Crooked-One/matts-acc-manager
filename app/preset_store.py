"""Named presets: bundles of config overrides stored under <data>/presets.

A preset looks like:
{
  "name": "league-night",
  "label": "League Night",
  "created_at": "2026-12-18T13:16:05",
  "updated_at": "2026-12-18T13:16:05",
  "configs": {
    "settings": {"carGroup": "GT3", ...},
    "event": {"track": "spa", ...},
    ...
  }
}
Only the sections/keys present are applied; the rest of the server's current
config is left untouched (shallow merge per section). created_at/updated_at
are maintained by save() and survive overwrites.

Presets hold race settings only. Server name, passwords, car slots and network
settings are removed on save, and ignored in older files that still have them.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import threading
from pathlib import Path
from typing import Any

from .config_rules import ConfigProblems, check_all, problem
from .config_store import CONFIG_FILES, ConfigStore
from .preset_transfer import PORTABLE_SECTIONS, race_configs
from .safe_files import write_files


def slugify(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "-", name).strip("-").lower() or "preset"


class PresetStore:
    def __init__(self, data_dir: str | Path):
        self.dir = Path(data_dir) / "presets"
        self._lock = threading.Lock()  # held while a preset is written: write_files() needs it

    def _path(self, name: str) -> Path:
        return self.dir / f"{slugify(name)}.json"

    def _find(self, name: str) -> Path:
        """The file for apply, export and delete: an exact file stem as list() gives
        it, so that files whose stem is not a slug are reachable, else the slug."""
        p = self.dir / f"{name}.json"
        if name and p.parent == self.dir and p.is_file():
            return p
        return self._path(name)

    def exists(self, name: str) -> bool:
        return self._path(name).is_file()

    @staticmethod
    def _load(p: Path) -> Any:
        preset = json.loads(ConfigStore._decode(p.read_bytes()))
        # Replies are UTF-8 JSON: a lone surrogate, NaN or Infinity raises ValueError here.
        json.dumps(preset, ensure_ascii=False, allow_nan=False).encode("utf-8")
        if isinstance(preset, dict) and isinstance(preset.get("configs"), dict):
            preset["configs"] = race_configs(preset["configs"])
        return preset

    def list(self) -> list[dict[str, Any]]:
        if not self.dir.is_dir():
            return []
        out = []
        for p in sorted(self.dir.glob("*.json")):
            try:
                preset = self._load(p)
            except Exception:  # noqa: BLE001
                preset = None
            if not isinstance(preset, dict):  # unparseable, or e.g. []
                preset = {"name": p.stem, "label": p.stem, "_error": "unparseable preset file"}
            elif isinstance(preset.get("configs"), dict):
                count = len(check_all(preset["configs"]))  # what Apply and Export would refuse
                if count:
                    preset["problems"] = count
            # The page acts on presets by this. Only list() adds it, so it is
            # never written back to disk or exported.
            preset["file"] = p.stem
            out.append(preset)
        return out

    def get(self, name: str) -> dict[str, Any]:
        """Raises FileNotFoundError, or ValueError for a damaged file."""
        p = self._find(name)
        if not p.is_file():
            raise FileNotFoundError(name)
        try:
            preset = self._load(p)
        except ValueError:  # not JSON, not text, or cannot be sent
            preset = None
        if not isinstance(preset, dict):
            raise ValueError("the preset file is damaged")
        return preset

    def save(self, preset: dict[str, Any]) -> dict[str, Any]:
        """Raises ValueError for a preset that is not valid, WriteFailed when the disk refuses it."""
        name = str(preset.get("name") or "").strip()
        if not name:
            raise ValueError("preset needs a 'name'")
        configs = preset.get("configs")
        if not isinstance(configs, dict) or not configs:
            raise ValueError("preset needs a non-empty 'configs' object")
        for section in configs:
            if section not in CONFIG_FILES:
                raise ValueError(f"unknown config section '{section}'")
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
            raise ValueError("there are no race settings to save")
        p = self._path(name)
        # Timestamps: keep the original creation time when overwriting.
        now = dt.datetime.now().isoformat(timespec="seconds")
        if p.is_file():
            try:
                old = json.loads(ConfigStore._decode(p.read_bytes()))
                if old.get("created_at"):
                    preset["created_at"] = old["created_at"]
            except Exception:  # noqa: BLE001 — unparseable old file is fine to replace
                pass
        preset.setdefault("created_at", now)
        preset["updated_at"] = now
        payload = "\ufeff" + json.dumps(preset, indent=2, ensure_ascii=False)
        with self._lock:
            write_files({name: (p, payload.encode("utf-16-le"))})
        return {"saved": str(p)}

    def delete(self, name: str) -> dict[str, Any]:
        p = self._find(name)
        if not p.is_file():
            raise FileNotFoundError(name)
        p.unlink()
        return {"deleted": str(p)}