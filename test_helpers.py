"""What the Python test files share. It holds no tests.

Import it before anything from `app`: app.main reads the data folder when it is imported.
Here that is a temporary folder without a Docker socket, so the tests never touch ./data
or a running server. Files that run in one process share the folder, in any order.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path

_TMP = tempfile.TemporaryDirectory(prefix="acc-shared-test-")
os.environ["ACC_DATA_DIR"] = _TMP.name
os.environ["DOCKER_SOCKET"] = str(Path(_TMP.name) / "no-docker.sock")
os.environ.pop("ACC_CONFIG_DIR", None)

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.auth import COOKIE_NAME  # noqa: E402
from app.config_store import CONFIG_FILES  # noqa: E402

# Another test file may have imported app.main first, with a test folder of its own.
DATA = Path(main.DATA_DIR)
if not re.match(r"acc-[a-z]+-test-", DATA.name):
    raise SystemExit(f"app.main uses {DATA}, which is not a test folder")
main.auth.set_password("tester", "test-pass")  # without one, a session can only choose a password


def as_file(text: str) -> bytes:
    """How the app and the game server store text: UTF-16LE with a BOM."""
    return ("\ufeff" + text).encode("utf-16-le")


def preset_doc(configs, **extra) -> dict:
    """The content of an exported preset file."""
    return {"format": "acc-manager-preset", "formatVersion": 1, "configs": configs, **extra}


class AppTest(unittest.TestCase):
    """Starts each test with an empty data folder and a signed-in client."""

    def setUp(self):
        self.empty_folder()
        self.client = self.new_client()

    def empty_folder(self):
        for name in ("cfg", "cfg-backups", "presets", "log"):
            shutil.rmtree(DATA / name, ignore_errors=True)

    def new_client(self):
        client = TestClient(main.app)
        client.cookies.set(COOKIE_NAME, main.auth.create_session("tester"))
        return client

    # ---------- files, past the checks of the app ----------
    def write_cfg(self, section, value):
        """Change a live file as something outside the app would. Text is written as it is."""
        path = DATA / "cfg" / CONFIG_FILES[section]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(as_file(value if isinstance(value, str) else json.dumps(value)))

    def write_preset(self, stem, value):
        """Store a preset file: its text, or the configs it holds, unfiltered as in old versions."""
        path = DATA / "presets" / f"{stem}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        if not isinstance(value, str):
            value = json.dumps({"name": stem, "label": stem.title(), "configs": value}, ensure_ascii=False)
        path.write_bytes(as_file(value))
        return path

    def live(self):
        return {p.name: p.read_bytes() for p in (DATA / "cfg").glob("*.json")}

    def backups(self):
        """The backup files, oldest first."""
        return sorted((DATA / "cfg-backups").glob("*"))

    def log_lines(self):
        log = DATA / "log" / "manager.log"
        return log.read_text(encoding="utf-8").splitlines() if log.is_file() else []

    # ---------- requests ----------
    def upload(self, content, name="imported", route="/api/presets/import", filename="x.accpreset.json", **data):
        """Import a file: its bytes, or the configs of an otherwise valid one."""
        if not isinstance(content, bytes):
            content = json.dumps(preset_doc(content)).encode()
        return self.client.post(route, data={"name": name, **data},
                                files={"file": (filename, content, "application/json")})

    def apply(self, name):
        return self.client.post(f"/api/presets/{name}/apply")

    def export(self, name):
        return self.client.get(f"/api/presets/{name}/export")
