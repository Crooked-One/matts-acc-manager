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
            "events": self.events(),
            "health": self.health(),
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

    # ---------- parsed events & health ----------
    # (pattern, kind) — first match wins; kinds drive the dashboard badges
    EVENT_PATTERNS: list[tuple[re.Pattern, str]] = [
        (re.compile(r"RegisterToLobby|lobby registration|updating lobby", re.I), "lobby"),
        (re.compile(r"(?i)track .*set|event changed|resetting weekend|session"), "session"),
        (re.compile(r"==ERR"), "error"),
        (re.compile(r"New connection received"), "join"),
        (re.compile(r"Removing dead connection|timed out"), "leave"),
        (re.compile(r"(?i)running late|not enough CPU"), "warning"),
    ]

    def _parse_line(self, line: str) -> tuple[str, str] | None:
        """Return (kind, text) for a notable log line, or None for noise."""
        for pattern, kind in self.EVENT_PATTERNS:
            if pattern.search(line):
                # strip the leading '<ts>: ' prefix for display
                text = re.sub(r"^\d+:\s*", "", line)
                return kind, text
        return None

    def events(self, lines: int = 400, max_events: int = 12) -> list[dict[str, Any]]:
        """Recent notable log lines as structured events (newest last)."""
        out: list[dict[str, Any]] = []
        last_ts: int | None = None
        for line in reversed(self.log_tail(lines)):
            m = re.match(r"^(\d+):", line)
            ts = int(m.group(1)) if m else None
            if ts is not None and last_ts is None:
                last_ts = ts
            parsed = self._parse_line(line)
            if not parsed:
                continue
            kind, text = parsed
            if out and out[-1]["kind"] == kind and out[-1]["text"] == text:
                continue  # collapse consecutive duplicates
            age_ms = (last_ts - ts) if (ts is not None and last_ts is not None) else None
            out.append({"kind": kind, "text": text, "age_ms": age_ms})
            if len(out) >= max_events:
                break
        out.reverse()  # oldest first for display
        return out

    def health(self, lines: int = 500) -> dict[str, Any]:
        """Error/warning counts over the recent log window."""
        tail = self.log_tail(lines)
        errors = sum(1 for l in tail if "==ERR" in l)
        warnings = sum(1 for l in tail if re.search(r"(?i)running late|not enough CPU", l))
        return {"window_lines": len(tail), "errors": errors, "warnings": warnings}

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