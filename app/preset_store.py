"""Named presets: bundles of config overrides stored under <data>/presets.

A preset looks like:
{
  "name": "league-night",
  "label": "League Night",
  "configs": {
    "settings": {"serverName": "...", ...},
    "event": {"track": "spa", ...},
    ...
  }
}
Only the sections/keys present are applied; the rest of the server's current
config is left untouched (shallow merge per section).
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .config_store import CONFIG_FILES, ConfigStore


def slugify(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "-", name).strip("-").lower() or "preset"


class PresetStore:
    def __init__(self, data_dir: str | Path):
        self.dir = Path(data_dir) / "presets"

    def _path(self, name: str) -> Path:
        return self.dir / f"{slugify(name)}.json"

    def list(self) -> list[dict[str, Any]]:
        if not self.dir.is_dir():
            return []
        out = []
        for p in sorted(self.dir.glob("*.json")):
            try:
                out.append(json.loads(ConfigStore._decode(p.read_bytes())))
            except Exception:  # noqa: BLE001
                out.append({"name": p.stem, "label": p.stem, "_error": "unparseable preset file"})
        return out

    def get(self, name: str) -> dict[str, Any]:
        p = self._path(name)
        if not p.is_file():
            raise FileNotFoundError(name)
        return json.loads(ConfigStore._decode(p.read_bytes()))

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
        self.dir.mkdir(parents=True, exist_ok=True)
        p = self._path(name)
        payload = "\ufeff" + json.dumps(preset, indent=2, ensure_ascii=False)
        p.write_bytes(payload.encode("utf-16-le"))
        return {"saved": str(p)}

    def delete(self, name: str) -> dict[str, Any]:
        p = self._path(name)
        if not p.is_file():
            raise FileNotFoundError(name)
        p.unlink()
        return {"deleted": str(p)}