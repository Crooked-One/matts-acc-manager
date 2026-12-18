"""File-based live data for ACC Server Manager.

The ACC dedicated server has no HTTP API, so the live view reads the files
the server itself produces:
  <data>/cfg/current/*.txt  - UTF-16LE JSON snapshots of the running config
  <data>/log/server.log     - server log (timestamped lines)
  <data>/results/*.json     - session results (when dumpLeaderboards is on)
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .config_store import ConfigStore

CURRENT_FILES = {
    "configuration": "configuration.txt",
    "settings": "settings.txt",
    "event": "event.txt",
    "eventRules": "eventRules.txt",
    "entrylist": "entrylist.txt",
}


class LiveStore:
    def __init__(self, data_dir: str | Path):
        self.data_dir = Path(data_dir)
        self.current_dir = self.data_dir / "cfg" / "current"
        self.log_file = self.data_dir / "log" / "server.log"
        self.results_dir = self.data_dir / "results"

    # ---------- current state ----------
    def state(self) -> dict[str, Any]:
        current: dict[str, Any] = {}
        for name, fname in CURRENT_FILES.items():
            p = self.current_dir / fname
            if p.is_file():
                try:
                    current[name] = json.loads(ConfigStore._decode(p.read_bytes()))
                except Exception as e:  # noqa: BLE001
                    current[name] = {"_error": str(e)}
        return {
            "current": current,
            "clients_online": self.clients_online(),
            "log_tail": self.log_tail(12),
            "results_count": len(self.list_results()),
        }

    # ---------- log ----------
    def log_tail(self, lines: int = 50) -> list[str]:
        if not self.log_file.is_file():
            return []
        with open(self.log_file, "r", encoding="utf-8", errors="replace") as f:
            tail = f.readlines()[-max(1, min(lines, 1000)) :]
        return [l.strip() for l in tail if l.strip()]

    def clients_online(self) -> int | None:
        """Parse the most recent 'N client(s) online' line from the log."""
        for line in reversed(self.log_tail(300)):
            m = re.search(r"(\d+)\s+client\(s\)\s+online", line)
            if m:
                return int(m.group(1))
        return None

    # ---------- results ----------
    def list_results(self) -> list[str]:
        if not self.results_dir.is_dir():
            return []
        return sorted((p.name for p in self.results_dir.glob("*.json")), reverse=True)[:100]

    def read_result(self, name: str) -> dict[str, Any]:
        if not name.endswith(".json") or "/" in name or "\\" in name:
            raise ValueError("invalid result filename")
        p = self.results_dir / name
        if not p.is_file():
            raise FileNotFoundError(name)
        return json.loads(ConfigStore._decode(p.read_bytes()))