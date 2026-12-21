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
from pathlib import Path
from typing import Any

from .config_store import CONFIG_FILES, ConfigStore
from .preset_transfer import race_configs


def slugify(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "-", name).strip("-").lower() or "preset"


class PresetStore:
    def __init__(self, data_dir: str | Path):
        self.dir = Path(data_dir) / "presets"

    def _path(self, name: str) -> Path:
        return self.dir / f"{slugify(name)}.json"

    def exists(self, name: str) -> bool:
        return self._path(name).is_file()

    @staticmethod
    def _load(p: Path) -> Any:
        preset = json.loads(ConfigStore._decode(p.read_bytes()))
        if isinstance(preset, dict) and isinstance(preset.get("configs"), dict):
            preset["configs"] = race_configs(preset["configs"])
        return preset

    def list(self) -> list[dict[str, Any]]:
        if not self.dir.is_dir():
            return []
        out = []
        for p in sorted(self.dir.glob("*.json")):
            try:
                out.append(self._load(p))
            except Exception:  # noqa: BLE001
                out.append({"name": p.stem, "label": p.stem, "_error": "unparseable preset file"})
        return out

    def get(self, name: str) -> dict[str, Any]:
        p = self._path(name)
        if not p.is_file():
            raise FileNotFoundError(name)
        return self._load(p)

    def save(self, preset: dict[str, Any]) -> dict[str, Any]:
        name = str(preset.get("name") or "").strip()
        if not name:
            raise ValueError("preset needs a 'name'")
        configs = preset.get("configs")
        if not isinstance(configs, dict) or not configs:
            raise ValueError("preset needs a non-empty 'configs' object")
        for section in configs:
            if section not in CONFIG_FILES:
                raise ValueError(f"unknown config section '{section}'")
        preset["configs"] = race_configs(configs)
        if not preset["configs"]:
            raise ValueError("there are no race settings to save")
        self.dir.mkdir(parents=True, exist_ok=True)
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
        p.write_bytes(payload.encode("utf-16-le"))
        return {"saved": str(p)}

    def delete(self, name: str) -> dict[str, Any]:
        p = self._path(name)
        if not p.is_file():
            raise FileNotFoundError(name)
        p.unlink()
        return {"deleted": str(p)}