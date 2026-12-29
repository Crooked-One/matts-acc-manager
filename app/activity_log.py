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
import os
import threading
from pathlib import Path

from .safe_files import WriteFailed, write_files

# Keep the file bounded; old lines are dropped from the front.
MAX_LINES = 5000


class ActivityLog:
    def __init__(self, data_dir: str | Path):
        self.log_file = Path(data_dir) / "log" / "manager.log"
        self.lock = threading.Lock()  # routes run in threads

    def record(self, action: str, detail: str = "", user: str = "system") -> None:
        """Append one activity line, on a line of its own. Line breaks in what is logged become
        spaces, so that no text from a request or a file can add a line of its own. A character that
        cannot be encoded is written as "?". Never raises — logging must not break the request it
        describes."""
        try:
            ts = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
            line = f"{ts} | {user} | {action}" + (f" — {detail}" if detail else "")
            line = " ".join(line.split())
            data = (line + "\n").encode("utf-8", errors="replace")
            with self.lock:  # no other entry may come between shortening the file and replacing it
                self.log_file.parent.mkdir(parents=True, exist_ok=True)
                with open(self.log_file, "a+b") as f:
                    if f.seek(0, os.SEEK_END):  # not empty
                        f.seek(-1, os.SEEK_END)
                        if f.read(1) != b"\n":  # cut off or edited by hand
                            data = b"\n" + data
                    f.write(data)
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
        """Drop the oldest lines. If the disk refuses that, the log stays as it is."""
        try:
            with open(self.log_file, "r", encoding="utf-8", errors="replace") as f:
                all_lines = f.readlines()
            if len(all_lines) > MAX_LINES:
                content = "".join(all_lines[-MAX_LINES:]).encode("utf-8")
                write_files({"log": (self.log_file, content)})
        except (OSError, WriteFailed):  # write_files() has put the reason in the container log
            pass