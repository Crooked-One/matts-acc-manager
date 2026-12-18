"""Persistent activity log for manager operations.

Every notable action taken through the GUI (sign-ins, config saves, preset
changes, docker control, password changes) is appended as one plain-text
line to <data>/log/manager.log. The file lives inside the mounted appdata
volume, so the history survives container restarts and updates — unlike
uvicorn's stdout logs, which vanish when the container is recreated.

Line format:
    2026-12-18 13:16 | admin | saved config — settings
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

# Keep the file bounded; old lines are dropped from the front.
MAX_LINES = 5000


class ActivityLog:
    def __init__(self, data_dir: str | Path):
        self.log_file = Path(data_dir) / "log" / "manager.log"

    def record(self, action: str, detail: str = "", user: str = "system") -> None:
        """Append one activity line. Never raises — logging must not break
        the request it describes."""
        try:
            ts = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
            line = f"{ts} | {user} | {action}" + (f" — {detail}" if detail else "")
            self.log_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(line + "\n")
            self._trim()
        except OSError:
            pass

    def tail(self, lines: int = 30) -> list[str]:
        """Most recent lines, oldest first."""
        if not self.log_file.is_file():
            return []
        try:
            with open(self.log_file, "r", encoding="utf-8", errors="replace") as f:
                all_lines = f.readlines()
        except OSError:
            return []
        return [l.strip() for l in all_lines[-max(1, min(lines, 500)): ] if l.strip()]

    def _trim(self) -> None:
        try:
            with open(self.log_file, "r", encoding="utf-8", errors="replace") as f:
                all_lines = f.readlines()
            if len(all_lines) > MAX_LINES:
                with open(self.log_file, "w", encoding="utf-8") as f:
                    f.writelines(all_lines[-MAX_LINES:])
        except OSError:
            pass