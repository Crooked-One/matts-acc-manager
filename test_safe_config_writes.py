"""Automated tests for a disk that refuses a save, an apply or a preset (issue #23).

Run:  .venv/bin/python test_safe_config_writes.py

Uses a temporary data folder and no Docker socket, so it never touches ./data
or a running server. The texts are those of docs/safe-config-writes-ux.md, sections 3 and 5.
"""
from __future__ import annotations

import errno
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
import unittest
from fnmatch import fnmatchcase
from pathlib import Path
from unittest import mock

from test_helpers import DATA, AppTest, TestClient, as_file, main  # before anything from app

from app.auth import COOKIE_NAME

FOLDERS = ("cfg", "cfg-backups", "presets")
BASE = Path(os.path.realpath(DATA))  # names are compared after links, such as /var on macOS
FULL = (errno.ENOSPC, errno.EDQUOT)
ROOT_USER = not os.geteuid()
FOR_USERS = unittest.skipIf(ROOT_USER, "root may write whatever the permissions say")

EVENT = {"track": "monza", "ambientTemp": 24, "metaData": "m" * 20, "configVersion": 1,
         "sessions": [{"sessionType": "Q", "sessionDurationMinutes": 10},
                      {"sessionType": "R", "sessionDurationMinutes": 30}]}
RULES = {"mandatoryPitstopCount": 1, "tyreSetCount": 4}
BOP = {"entries": [{"track": "monza", "carModel": 3, "ballastKg": 10, "restrictor": 0}]}
SETTINGS = {"serverName": "SECRET-name", "adminPassword": "SECRET-admin", "password": "SECRET-join", "maxCarSlots": 20}
LIVE = {"event": EVENT, "eventRules": RULES, "bop": BOP, "settings": SETTINGS}
MODES = {"event": 0o640, "eventRules": 0o664, "bop": 0o600, "settings": 0o600}

PRESET, SLUG = "Spa Race Night", "spa-race-night"
THREE = ("event", "eventRules", "bop")  # in the order in which an apply writes them
# The sessions are those of the live file: without them, an apply that creates event.json is refused.
CONFIGS = {"event": {"track": "spa", "metaData": "n" * 60, "sessions": EVENT["sessions"]}, "eventRules": {"mandatoryPitstopCount": 2},
           "bop": {"entries": [{"track": "spa", "carModel": 3, "ballastKg": 5, "restrictor": 1}]}}
CREATED = "2026-01-02T03:04:05"

# Cause: words in the manager log, first sentence and advice (UX 5.1 and 5.5).
FILE = {
    "full": ("disk full", "The disk is full, so {} could not be written.", "Free some space on the server"),
    "permission": ("no permission", "The app has no permission to write {}.",
                   "Check the permissions of the file and its folder"),
    "read-only": ("read-only", "The folder with {} is read-only.", "Make the folder writable"),
    "other": ("disk error", "{} could not be written. The container log has the reason.", "Fix the cause"),
}
BACKUP = {
    "full": ("disk full", "No backup of {} could be made, because the disk is full.", "Free some space on the server"),
    "permission": ("no permission",
                   "No backup of {} could be made, because the app has no permission to write in cfg-backups.",
                   "Check the permissions of cfg-backups"),
    "read-only": ("read-only", "No backup of {} could be made, because the folder cfg-backups is read-only.",
                  "Make the folder cfg-backups writable"),
    "other": ("disk error", "No backup of {} could be made. The container log has the reason.", "Fix the cause"),
}

# How a file can be refused, as (cause, rules). A rule is what Disk.refuse() takes: the step, what
# follows the name of the file ("*": also the files beside it), the error, and more.
WHILE_WRITING = {
    "disk full": ("full", [("write", "*", errno.ENOSPC)]),
    "quota used up": ("full", [("write", "*", errno.EDQUOT)]),
    "disk full, only reported by the flush": ("full", [("flush", "*", errno.ENOSPC)]),
    "no permission": ("permission", [("open", "*", errno.EACCES)]),
    "not permitted": ("permission", [("open", "*", errno.EPERM)]),
    "read-only": ("read-only", [("open", "*", errno.EROFS)]),
    "disk fault": ("other", [("write", "*", errno.EIO)]),
}
# Taking over the name is refused, and writing over the old file as well.
WHILE_REPLACING = {
    "disk full at the end": ("full", [("rename", "", errno.ENOSPC), ("write", "", errno.ENOSPC, {"anywhere": True})]),
    "no permission at the end": ("permission", [("rename", "", errno.EACCES), ("write", "", errno.EACCES)]),
    "read-only at the end": ("read-only", [("rename", "", errno.EROFS), ("write", "", errno.EROFS)]),
    "disk fault at the end": ("other", [("rename", "", errno.EIO), ("write", "", errno.EIO)]),
    "an error is reported, but the new file is there": ("other", [("rename", "", errno.EIO, {"late": True, "times": 1})]),
}
FAULTS = {**WHILE_WRITING, **WHILE_REPLACING}


class Disk:
    """Stands between the app and the disk while a `with` block runs. It refuses what a test asks
    for, and calls each_step(step, name) before and after everything the app does to a file.

    Steps: open (for writing), write, flush, rename (`name` is the new name), chown, remove.
    Names are relative to the data folder, such as "cfg/event.json". A full disk takes a part of
    the content first, and still lets a file be written over up to its present size."""

    def __init__(self):
        self.rules, self.steps, self.each_step = [], [], None
        self.refused = []  # (step, name) of everything that was refused
        self._partly, self._open_files = set(), {}

    def refuse(self, step, pattern, error, *, anywhere=False, late=False, times=None, when=None, source="*"):
        """anywhere  no room to write over a file either, as on a file system that never overwrites
        late      a rename is carried out and reports the error all the same, as on a network disk
        times     how often; when: only while this returns true; source: what is renamed"""
        self.rules.append({"step": step, "pattern": pattern, "error": error, "anywhere": anywhere, "late": late,
                           "times": times, "when": when, "source": source})

    def fail(self, file, rules):
        """Apply rules of FAULTS to a file."""
        for step, end, error, *how in rules:
            self.refuse(step, file + end, error, **(how[0] if how else {}))

    @staticmethod
    def name(path):
        path = Path(os.path.abspath(path))
        return os.path.relpath(Path(os.path.realpath(path.parent)) / path.name, BASE)

    def _step(self, *step):
        self.steps.append(step)
        if self.each_step:
            self.each_step(*step[:2])

    def _rule(self, step, name, source="", grows=True):
        for rule in self.rules:
            if (rule["step"] == step and fnmatchcase(name, rule["pattern"]) and fnmatchcase(source, rule["source"])
                    and rule["times"] != 0 and (not rule["when"] or rule["when"]())
                    and (grows or rule["anywhere"] or rule["error"] not in FULL)):
                return rule
        return None

    def _raise(self, rule, path, name):
        self.refused.append((rule["step"], name))
        if rule["times"]:
            rule["times"] -= 1
        raise OSError(rule["error"], os.strerror(rule["error"]), str(path))

    def _simple(self, step, real):
        """remove, chown"""
        def run(path, *args, **kwargs):
            if kwargs.get("dir_fd") is None:
                name = self.name(path)
                if (rule := self._rule(step, name)) and os.path.lexists(path):
                    self._raise(rule, path, name)
                self._step(step, name)
            return real(path, *args, **kwargs)
        return run

    def _open(self, path, flags, *args, **kwargs):
        name = "in another folder" if kwargs.get("dir_fd") is not None else self.name(path)
        if flags & (os.O_WRONLY | os.O_RDWR) and (flags & os.O_CREAT or os.path.exists(path)):
            if rule := self._rule("open", name):
                self._raise(rule, path, name)
            self._step("open", name)
        fd = self.real["open"](path, flags, *args, **kwargs)
        self._open_files[fd] = name
        return fd

    def _close(self, fd):
        self._open_files.pop(fd, None)
        self.real["close"](fd)

    def _pwrite(self, fd, content, at):
        name, size = self._open_files[fd], os.fstat(fd).st_size
        self._step("write", name)
        if rule := self._rule("write", name, grows=at + len(content) > size):
            if rule["error"] not in (*FULL, errno.EIO) or name in self._partly:
                self._raise(rule, name, name)
            self._partly.add(name)
            fits = max(0, size - at) if rule["error"] in FULL and not rule["anywhere"] else 0
            content = content[:fits + (len(content) - fits) // 2]
        done = self.real["pwrite"](fd, content, at)
        self._step("write", name)
        return done

    def _fsync(self, fd):
        name = self._open_files[fd]
        if rule := self._rule("flush", name):
            self._raise(rule, name, name)
        self._step("flush", name)
        return self.real["fsync"](fd)

    def _replace(self, source, target, **kwargs):
        name, source_name = self.name(target), self.name(source)
        rule = self._rule("rename", name, source_name)
        if rule and not rule["late"]:
            self._raise(rule, target, name)
        self._step("rename", name, source_name)
        self.real["replace"](source, target, **kwargs)
        self._step("renamed", name, source_name)
        if rule:
            self._raise(rule, target, name)

    # Ways to write a file that do not go through the steps above: the content is cut off all the same.
    def _written_over(self, path, content, write):
        name = self.name(path)
        if rule := self._rule("open", name):
            self._raise(rule, path, name)
        self._step("open", name)
        grows = not os.path.exists(path) or len(content) > os.path.getsize(path)
        rule = self._rule("write", name, grows=grows) or self._rule("flush", name, grows=grows)
        with open(path, "wb") as f:  # empties the file
            f.flush()
            self._step("write", name)
            if rule:
                f.write(content[:len(content) // 2])
        if rule:
            self._raise(rule, path, name)
        result = write()
        self._step("write", name)
        return result

    def __enter__(self):
        self.real = {name: getattr(os, name) for name in ("open", "close", "pwrite", "fsync", "replace", "chown", "unlink")}
        write_bytes, copy2 = Path.write_bytes, shutil.copy2
        self._patches = [
            mock.patch.object(os, "open", self._open), mock.patch.object(os, "close", self._close),
            mock.patch.object(os, "pwrite", self._pwrite),
            mock.patch.object(os, "fsync", self._fsync), mock.patch.object(os, "replace", self._replace),
            mock.patch.object(os, "chown", self._simple("chown", self.real["chown"])),
            mock.patch.object(os, "unlink", self._simple("remove", self.real["unlink"])),
            mock.patch.object(Path, "write_bytes", lambda path, content: self._written_over(
                path, content, lambda: write_bytes(path, content))),
            mock.patch.object(shutil, "copy2", lambda source, target, **how: self._written_over(
                target, Path(source).read_bytes(), lambda: copy2(source, target, **how))),
        ]
        for patch in self._patches:
            patch.start()
        return self

    def __exit__(self, *_):
        for patch in reversed(self._patches):
            patch.stop()


def other_owner(path):
    """Give a file to someone else, as far as this user may: root to another user and group,
    others to another of their own groups. Returns whether it worked."""
    if ROOT_USER:
        os.chown(path, 12345, 23456)
        return True
    for group in os.getgroups():
        if group != path.stat().st_gid:
            try:
                os.chown(path, -1, group)
                return True
            except OSError:
                pass
    return False


class SafeWrites(AppTest):
    def setUp(self):
        super().setUp()
        self.fresh()

    def new_client(self):
        """An answer 500 for an error in the app, as in a browser, instead of the error itself."""
        client = TestClient(main.app, raise_server_exceptions=False)
        client.cookies.set(COOKIE_NAME, main.auth.create_session("tester"))
        return client

    # ---------- files ----------
    def fresh(self, *missing):
        """The live files and the preset, without backups and log lines."""
        self.empty_folder()
        for section, value in LIVE.items():
            if section not in missing:
                self.write_cfg(section, value)
                path = self.path(section)
                other_owner(path)
                path.chmod(MODES[section])
        path = self.write_preset(SLUG, json.dumps({"name": PRESET, "label": PRESET, "configs": CONFIGS, "created_at": CREATED}))
        other_owner(path)
        path.chmod(0o640)
        (DATA / "cfg-backups").mkdir()

    @staticmethod
    def path(section):
        return DATA / "cfg" / f"{section}.json"

    def content(self, section):
        return json.loads(self.path(section).read_bytes().decode("utf-16"))

    def tree(self):
        """Every file in the three folders: content, owner, group and permissions."""
        out = {}
        for folder in FOLDERS:
            for path in sorted((DATA / folder).glob("*")):
                st = path.stat()
                out[f"{folder}/{path.name}"] = (path.read_bytes(), st.st_uid, st.st_gid, oct(st.st_mode))
        return out

    def assert_same_files(self, before):
        now = self.tree()
        words = ("content", "owner", "group", "permissions")
        found = [f"{name}: is gone" for name in before if name not in now] + \
            [f"{name}: is new" for name in now if name not in before] + \
            [f"{name}: other {word}" for name in before if name in now
             for word, a, b in zip(words, before[name], now[name]) if a != b]
        self.assertEqual("; ".join(found), "")

    def leftovers(self):
        return [name for name in self.tree() if name.endswith(".tmp")]

    # ---------- requests ----------
    def tab(self, section="event"):
        """What a tab keeps when it loads a section."""
        r = self.client.get(f"/api/config/{section}")
        self.assertEqual(r.status_code, 200, r.text)
        return {"version": r.headers["X-Config-Version"], "base": r.json()}

    def save(self, tab, section="event", how=None, **values):
        """Save a tab in which the user changed `values`."""
        return self.client.put(f"/api/config/{section}/save", json={
            **tab, "data": {**tab["base"], **values}, "changed": list(values), **(how or {})})

    def replace(self, section="event", **values):
        """The older address, for scripts and old pages."""
        return self.client.put(f"/api/config/{section}", json={"data": {**LIVE[section], **values}})

    # ---------- answers ----------
    def detail(self, r):
        self.assertEqual(r.headers["content-type"], "application/json", r.text)
        self.assertIsInstance(r.json()["detail"], dict, r.text)
        return r.json()["detail"]

    def assert_refused(self, r, cause, file, *, table=None, existed=True):
        """The answer after which the page may say that nothing changed."""
        self.assertEqual(r.status_code, 422, r.text)
        _, first, advice = (table or FILE)[cause]
        detail = self.detail(r)
        self.assertEqual(detail["message"], first.format(file))
        disk = {k: v for k, v in detail["disk"].items() if v is not None}  # a version would be null
        self.assertEqual(disk, {"unchanged": True, "existed": existed, "advice": advice})
        self.assert_no_paths(r)

    def assert_no_paths(self, r):
        for folder in (str(DATA), str(BASE)):
            self.assertNotIn(folder, r.text)

    def logged(self):
        """The manager log without time and user."""
        lines = [line.split(" | ", 2) for line in self.log_lines()]
        self.assertEqual({user for _, user, _ in lines} - {"tester"}, set())
        return [text for _, _, text in lines]


class NothingChanged(SafeWrites):
    """B1, B2, B4, B12, B13: a refusal that leaves everything as it was."""

    def test_apply(self):
        self.assertEqual(self.apply(SLUG).json()["applied"], list(THREE))  # the positions below
        for refused in THREE:
            for missing in (None, *THREE):
                for what, (cause, rules) in FAULTS.items():
                    with self.subTest(what, refused=refused, missing=missing):
                        self.fresh(missing)
                        before = self.tree()
                        with Disk() as disk:
                            disk.fail(f"cfg/{refused}.json", rules)
                            r = self.apply(SLUG)
                        self.assert_same_files(before)
                        self.assert_refused(r, cause, f"{refused}.json", existed=refused != missing)
                        self.assertEqual(self.logged(), [
                            f"could not apply preset — {PRESET} ({FILE[cause][0]}, nothing changed)"])

    def test_apply_when_a_backup_or_the_copy_to_go_back_to_is_refused(self):
        for refused in THREE:
            for what, (cause, rules) in WHILE_WRITING.items():
                with self.subTest(what, backup=refused):
                    self.fresh()
                    before = self.tree()
                    with Disk() as disk:
                        disk.fail(f"cfg-backups/{refused}.", rules)
                        r = self.apply(SLUG)
                    self.assert_same_files(before)
                    self.assert_refused(r, cause, f"{refused}.json", table=BACKUP)
            if refused == THREE[-1]:
                continue
            with self.subTest("no room for the copy", copy=refused):
                self.fresh()
                before = self.tree()
                with Disk() as disk:
                    disk.refuse("write", f"cfg/{refused}.json.old.tmp", errno.ENOSPC)
                    r = self.apply(SLUG)
                self.assert_same_files(before)
                self.assert_refused(r, "full", f"{refused}.json")

    def test_apply_with_one_section(self):
        """The last file has no copy to go back to, and here it is the only one."""
        for what, (cause, rules) in FAULTS.items():
            with self.subTest(what):
                self.fresh()
                self.write_preset("one", {"event": CONFIGS["event"]})
                before = self.tree()
                with Disk() as disk:
                    disk.fail("cfg/event.json", rules)
                    r = self.apply("one")
                self.assert_same_files(before)
                self.assert_refused(r, cause, "event.json")

    def test_the_same_apply_works_once_the_cause_is_gone(self):
        before = {section: self.path(section).read_bytes() for section in THREE}
        with Disk() as disk:
            disk.fail("cfg/bop.json", FAULTS["disk full"][1])
            self.assertEqual(self.apply(SLUG).status_code, 422)
        r = self.apply(SLUG)
        self.assertEqual((r.status_code, r.json()), (200, {"applied": list(THREE), "preset": PRESET}))
        for section in THREE:
            self.assertEqual(self.content(section), {**LIVE[section], **CONFIGS[section]})
        self.assertEqual({p.name.split(".")[0]: p.read_bytes() for p in self.backups()}, before)
        self.assertEqual(self.leftovers(), [])

    def test_save_of_a_tab(self):
        for route in ("save", "older address"):
            for missing in (False, True):
                for what, (cause, rules) in FAULTS.items():
                    with self.subTest(what, route=route, missing=missing):
                        self.fresh(*(["bop"] if missing else []))
                        tab, before = self.tab("bop"), self.tree()
                        entries = [{"track": "spa", "carModel": n, "ballastKg": 1, "restrictor": 0} for n in range(9)]
                        send = (lambda: self.save(tab, "bop", entries=entries)) if route == "save" \
                            else (lambda: self.replace("bop", entries=entries))
                        with Disk() as disk:
                            disk.fail("cfg/bop.json", rules)
                            r = send()
                        self.assert_same_files(before)
                        self.assert_refused(r, cause, "bop.json", existed=not missing)
                        self.assertEqual(self.logged(), [f"could not save config — bop ({FILE[cause][0]})"])
                        # Once the cause is gone: no reload, and no question about newer settings.
                        r = send()
                        self.assertEqual(r.status_code, 200, r.text)
                        self.assertEqual(self.content("bop"), {"entries": entries})
                        self.assertEqual(self.logged()[1:], ["saved config — bop"])

    def test_save_of_a_tab_when_its_backup_is_refused(self):
        for what, (cause, rules) in {**WHILE_WRITING, "disk fault at the end": ("other", [("rename", "*", errno.EIO)])}.items():
            for send in (lambda: self.save(self.tab(), ambientTemp=30), lambda: self.replace(ambientTemp=30)):
                with self.subTest(what):
                    self.fresh()
                    before = self.tree()
                    with Disk() as disk:
                        disk.fail("cfg-backups/event.", rules)
                        r = send()
                    self.assert_same_files(before)
                    self.assert_refused(r, cause, "event.json", table=BACKUP)
                    self.assertEqual(self.logged(), [f"could not save config — event ({BACKUP[cause][0]})"])

    def test_repair_leaves_the_damaged_file(self):
        self.write_cfg("event", "{ broken")
        version = self.client.get("/api/config/event").json()["detail"]["unreadable"]["version"]
        before = self.tree()
        with Disk() as disk:
            disk.fail("cfg/event.json", FAULTS["disk full"][1])
            r = self.save({"version": version, "base": {}}, how={"base": None, "data": EVENT})
        self.assert_same_files(before)
        self.assert_refused(r, "full", "event.json")
        self.assertEqual(self.save({"version": version, "base": {}}, how={"base": None, "data": EVENT}).status_code, 200)

    def test_an_answer_to_the_question_about_newer_settings(self):
        for choice in ("all", "unconflicted"):
            with self.subTest(choice):
                self.fresh()
                tab = self.tab()
                self.write_cfg("event", {**EVENT, "track": "spa"})
                seen = self.save(tab, ambientTemp=30).json()["detail"]["changed"]["version"]
                before = self.tree()
                with Disk() as disk:
                    disk.fail("cfg/event.json", FAULTS["disk full"][1])
                    r = self.save(tab, ambientTemp=30, how={"choice": choice, "seen": seen})
                self.assert_same_files(before)
                self.assert_refused(r, "full", "event.json")
                self.assertEqual(self.save(tab, ambientTemp=30).status_code, 409)  # the newer settings are still there

    def preset_requests(self):
        body = {"name": PRESET, "label": "New", "configs": {"event": {**EVENT, "track": "imola"}}}
        return {
            "save": lambda: self.client.post("/api/presets", json={**body, "overwrite": True}),
            "update": lambda: self.client.put(f"/api/presets/{SLUG}", json=body),
            "import": lambda: self.upload(body["configs"], name=PRESET, label="New", overwrite="true"),
        }

    def test_preset(self):
        for route, send in self.preset_requests().items():
            for exists in (True, False):
                for what, (cause, rules) in FAULTS.items():
                    with self.subTest(what, route=route, exists=exists):
                        self.fresh()
                        path = DATA / f"presets/{SLUG}.json"
                        if not exists:
                            path.unlink()
                        before = self.tree()
                        with Disk() as disk:
                            disk.fail(f"presets/{SLUG}.json", rules)
                            r = send()
                        self.assert_same_files(before)
                        self.assert_refused(r, cause, f"{SLUG}.json", existed=exists)
                        self.assertEqual(self.logged(), [f"could not save preset — {SLUG} ({FILE[cause][0]})"])
                        listed = self.client.get("/api/presets").json()["presets"]
                        self.assertEqual([(p["file"], p["label"], "_error" in p) for p in listed],
                                         [(SLUG, PRESET, False)] if exists else [])
                        if exists:
                            self.assertEqual(self.apply(SLUG).status_code, 200)
                            self.assertEqual(self.content("event")["track"], "spa")
                        self.assertEqual(send().status_code, 200)
                        saved = main.presets.get(SLUG)
                        self.assertEqual((saved["label"], saved["configs"]["event"]["track"]), ("New", "imola"))
                        self.assertEqual(saved["created_at"] == CREATED, exists)

    # ---------- logs ----------
    def test_the_reason_is_in_the_container_log_and_no_value_is_anywhere(self):
        for pattern, table in (("cfg/settings.json", FILE), ("cfg-backups/settings.", BACKUP)):
            for what, (cause, rules) in WHILE_WRITING.items():
                with self.subTest(what, pattern=pattern):
                    self.fresh()
                    with self.assertLogs("uvicorn.error", "ERROR") as log, Disk() as disk:
                        disk.fail(pattern, rules)
                        r = self.replace("settings", adminPassword="SECRET-new", maxCarSlots=21)
                    self.assert_refused(r, cause, "settings.json", table=table)
                    self.assertEqual(len(log.output), 1)
                    self.assertIn(str(DATA / "cfg/settings.json"), log.output[0])
                    self.assertIn(os.strerror(rules[0][2]), log.output[0])
                    self.assertNotIn("SECRET", "\n".join([r.text, *log.output, *self.log_lines()]))

    def test_a_log_that_cannot_be_written_changes_no_answer(self):
        self.write_preset("one", {"event": CONFIGS["event"]})
        requests = [lambda: self.replace(ambientTemp=30), lambda: self.apply("one"),
                    lambda: self.client.post("/api/presets", json={"name": "new", "configs": {"event": EVENT}})]
        for send in requests:
            answers = []
            for writable in (True, False):
                shutil.rmtree(DATA / "log", ignore_errors=True)
                if not writable:
                    (DATA / "log").write_text("a file where the folder should be")
                with Disk() as disk:
                    disk.refuse("write", "cfg/*", errno.ENOSPC)
                    disk.refuse("write", "presets/*", errno.ENOSPC)
                    r = send()
                answers.append((r.status_code, r.text))
            (DATA / "log").unlink()
            self.assertEqual(answers[0], answers[1])
            self.assertEqual(answers[0][0], 422)


class NotTakenBack(SafeWrites):
    """B3, B10, B13: the disk refuses the old files as well."""

    def begin(self, configs=CONFIGS, missing=None):
        """Fresh files and a preset. Notes what each file holds now and what the apply would write."""
        def files():
            self.fresh(missing)
            self.write_preset(SLUG, json.dumps({"name": PRESET, "configs": configs}))
        files()
        self.assertEqual(self.apply(SLUG).status_code, 200)
        self.new = {section: self.path(section).read_bytes() for section in THREE}
        files()
        self.old = {section: None if section == missing else self.path(section).read_bytes() for section in THREE}

    def assert_partly(self, r, states, log, message="The disk is full, so bop.json could not be written, "
                                                    "and not all old files could be put back."):
        self.assertEqual(r.status_code, 500, r.text)
        detail = self.detail(r)
        self.assertEqual(detail["message"], message)
        self.assertEqual((detail["disk"]["unchanged"], detail["disk"]["sections"]), (False, states))
        self.assert_no_paths(r)
        self.assertEqual(self.logged(), [f"partly applied preset — {PRESET} ({log})"])
        backups = {p.name.split(".")[0]: p.read_bytes() for p in self.backups()}
        self.assertEqual(backups, {section: old for section, old in self.old.items() if old})
        self.assertEqual(self.leftovers(), [])

    def file_states(self):
        """What the files are, by their content."""
        now = {s: self.path(s).read_bytes() if self.path(s).exists() else None for s in THREE}
        return {s: "unchanged" if now[s] == self.old[s] else "changed" if now[s] == self.new[s] else "unknown" for s in THREE}

    def refuse_the_last(self, disk):
        disk.refuse("rename", "cfg/bop.json", errno.ENOSPC)
        disk.refuse("write", "cfg/bop.json", errno.ENOSPC, anywhere=True)

    def test_one_file_keeps_the_new_settings(self):
        self.begin()
        with Disk() as disk:
            self.refuse_the_last(disk)
            disk.refuse("rename", "cfg/event.json", errno.EIO, source="*.old.tmp")
            r = self.apply(SLUG)
        states = {"event": "changed", "eventRules": "unchanged", "bop": "unchanged"}
        self.assertEqual(self.file_states(), states)
        self.assert_partly(r, states, "disk full, changed: event")
        self.assertEqual(r.json()["detail"]["disk"]["advice"], "Free some space on the server")
        self.assertEqual(self.apply(SLUG).status_code, 200)  # once the cause is gone
        self.assertEqual(self.file_states(), dict.fromkeys(THREE, "changed"))

    def test_a_file_that_was_missing_cannot_be_removed(self):
        self.begin(missing="event")
        with Disk() as disk:
            self.refuse_the_last(disk)
            disk.refuse("remove", "cfg/event.json", errno.EACCES)
            r = self.apply(SLUG)
        states = {"event": "changed", "eventRules": "unchanged", "bop": "unchanged"}
        self.assertEqual(self.file_states(), states)
        self.assert_partly(r, states, "disk full, changed: event")

    def test_a_damaged_file_is_not_known(self):
        """Race Weekend keeps the new settings. Race Rules was written in place, and only half of
        its old content could be written back."""
        self.begin({**CONFIGS, "eventRules": {"mandatoryPitstopCount": 2, "longer": "y" * 50}})
        with Disk() as disk:
            self.refuse_the_last(disk)
            disk.refuse("rename", "cfg/event.json", errno.EIO, source="*.old.tmp")
            disk.refuse("rename", "cfg/eventRules.json", errno.EBUSY)
            disk.refuse("write", "cfg/eventRules.json", errno.EIO, when=lambda: ("rename", "cfg/bop.json") in disk.refused)
            r = self.apply(SLUG)
        states = {"event": "changed", "eventRules": "unknown", "bop": "unchanged"}
        self.assertEqual(self.file_states(), states)
        self.assert_partly(r, states, "disk full, changed: event, not known: eventRules")

    def test_old_content_that_the_disk_does_not_confirm_is_not_known(self):
        self.begin()
        with Disk() as disk:
            self.refuse_the_last(disk)
            disk.refuse("rename", "cfg/event.json", errno.EBUSY)
            disk.refuse("flush", "cfg/event.json", errno.EIO, when=lambda: ("rename", "cfg/bop.json") in disk.refused
                        and self.path("event").read_bytes() == self.old["event"])
            r = self.apply(SLUG)
        self.assertEqual(self.file_states(), dict.fromkeys(THREE, "unchanged"))
        self.assert_partly(r, {"event": "unknown", "eventRules": "unchanged", "bop": "unchanged"}, "disk full, not known: event")

    def test_the_other_causes_name_the_file_too(self):
        for error, message, words in (
                (errno.EACCES, "The app has no permission to write bop.json, and not all old files could be put back.", "no permission"),
                (errno.EROFS, "The folder with bop.json is read-only, and not all old files could be put back.", "read-only"),
                (errno.EIO, "bop.json could not be written, and not all old files could be put back. "
                            "The container log has the reason.", "disk error")):
            with self.subTest(words):
                self.begin()
                with Disk() as disk:
                    disk.refuse("rename", "cfg/bop.json", error)
                    disk.refuse("write", "cfg/bop.json", error)
                    disk.refuse("rename", "cfg/event.json", errno.EIO, source="*.old.tmp")
                    r = self.apply(SLUG)
                self.assert_partly(r, {"event": "changed", "eventRules": "unchanged", "bop": "unchanged"},
                                   f"{words}, changed: event", message)

    # ---------- a single save, B10 ----------
    def damage(self, send):
        """The file cannot be replaced, and writing over it and writing back both fail halfway."""
        with Disk() as disk:
            disk.refuse("rename", "cfg/event.json", errno.EBUSY)
            disk.refuse("write", "cfg/event.json", errno.ENOSPC, anywhere=True)
            r = send()
        with self.assertRaises(ValueError):
            self.content("event")
        self.assertEqual(r.status_code, 500, r.text)
        detail = self.detail(r)
        self.assertEqual(detail["message"], "The disk is full, so event.json could not be written.")
        self.assertEqual((detail["disk"]["unchanged"], detail["disk"]["existed"], detail["disk"]["advice"]),
                         (False, True, "Free some space on the server"))
        self.assert_no_paths(r)
        self.assertEqual(self.backups()[-1].read_bytes(), self.whole)  # "A copy of the old file is in cfg-backups"
        self.assertEqual(self.logged()[-1], "could not save config — event (disk full)")
        return detail["disk"].get("version")

    def long_event(self):
        """With this at its start, half of a shorter file followed by the rest of it is not JSON."""
        self.fresh()
        self.write_cfg("event", {"metaData": "x" * 600, **{k: v for k, v in EVENT.items() if k != "metaData"}})
        self.whole = self.path("event").read_bytes()
        return self.tab()

    def test_a_save_that_damaged_the_file_can_be_repeated(self):
        tab = self.long_event()
        version = self.damage(lambda: self.save(tab, metaData=""))
        self.assertEqual(version, self.client.get("/api/config/event").json()["detail"]["unreadable"]["version"])
        self.assertEqual(self.save(tab, metaData="").status_code, 409)  # the version from before
        r = self.save({**tab, "version": version}, metaData="")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.content("event"), {**EVENT, "metaData": ""})

    def test_after_an_answer_to_the_question_the_next_save_asks_again(self):
        tab = self.long_event()
        self.write_cfg("event", {**json.loads(self.whole.decode("utf-16")), "ambientTemp": 11})
        self.whole = self.path("event").read_bytes()
        seen = self.save(tab, metaData="").json()["detail"]["changed"]["version"]
        self.assertIsNone(self.damage(lambda: self.save(tab, metaData="", how={"choice": "all", "seen": seen})))
        self.assertEqual(self.save(tab, metaData="").status_code, 409)

    def test_the_older_address(self):
        self.long_event()
        self.assertIsNone(self.damage(lambda: self.replace(metaData="")))


class WholeFiles(SafeWrites):
    """B5, B6: what others see, and what a stopped app leaves behind."""

    def seen_during(self, send, *rules):
        """Every content that a live file or the preset had at any step, and the answer."""
        names, seen = [*(f"cfg/{s}.json" for s in LIVE), f"presets/{SLUG}.json"], {}

        def look(*_):
            for name in names:
                seen.setdefault(name, set()).add((DATA / name).read_bytes())
        with Disk() as disk:
            disk.each_step = look
            for rule in rules:
                disk.refuse(*rule)
            r = send()
        return seen, r

    def test_others_see_the_old_or_the_new_content(self):
        before = {name: value[0] for name, value in self.tree().items()}
        self.assertEqual(self.apply(SLUG).status_code, 200)
        applied = {name: value[0] for name, value in self.tree().items()}
        self.fresh()
        for what, send, rules, status in (
                ("save", lambda: self.save(self.tab(), ambientTemp=30), [], 200),
                ("apply", lambda: self.apply(SLUG), [], 200),
                ("apply taken back", lambda: self.apply(SLUG), [("rename", "cfg/bop.json", errno.ENOSPC), ("write", "cfg/bop.json", errno.ENOSPC)], 422),
                ("preset", lambda: self.client.put(f"/api/presets/{SLUG}", json={"name": PRESET, "configs": {"event": EVENT}}), [], 200)):
            with self.subTest(what):
                self.fresh()
                seen, r = self.seen_during(send, *rules)
                after = {name: value[0] for name, value in self.tree().items()}
                for name, contents in seen.items():
                    strange = contents - {before[name], after[name], applied[name]}
                    self.assertEqual([len(c) for c in strange], [], f"{name} was seen with neither the old nor the new content")
                self.assertEqual(r.status_code, status, r.text)

    def test_content_is_on_the_disk_before_it_gets_its_name(self):
        for send in (lambda: self.replace(ambientTemp=30), lambda: self.apply(SLUG),
                     lambda: self.client.put(f"/api/presets/{SLUG}", json={"name": PRESET, "configs": {"event": EVENT}})):
            self.fresh()
            with Disk() as disk:
                self.assertEqual(send().status_code, 200)
            renamed = [(i, *step[1:]) for i, step in enumerate(disk.steps) if step[0] == "rename"]
            self.assertTrue(renamed, "no file was replaced as a whole")
            for i, name, source in renamed:
                last = [step for step, at, *_ in disk.steps[:i] if at == source and step in ("write", "flush")][-1:]
                self.assertEqual(last, ["flush"], name)

    def test_passwords_are_not_readable_by_others_at_any_step(self):
        self.path("settings").chmod(0o600)
        found = set()

        def look(*_):
            for folder in FOLDERS:
                for path in (DATA / folder).glob("*"):
                    if "SECRET".encode("utf-16-le") in path.read_bytes() and path.stat().st_mode & 0o077:
                        found.add(path.name)
        self.write_preset("server", {"settings": {"carGroup": "GT4"}, "event": {"track": "spa"}})
        for send in (lambda: self.replace("settings", maxCarSlots=21), lambda: self.apply("server")):
            with Disk() as disk:
                disk.each_step = look
                self.assertEqual(send().status_code, 200)
        self.assertEqual(found, set())

    def test_nobody_reads_or_saves_in_the_middle_of_an_apply_that_is_taken_back(self):
        old = self.path("event").read_bytes()
        reader, started, answers, waiting = self.new_client(), [], [], []

        def meanwhile(*_):
            if not started and self.path("event").read_bytes() != old:
                started.append(threading.Thread(target=lambda: answers.append(reader.get("/api/config/event"))))
                started[0].start()
                time.sleep(0.1)
                waiting.append(not answers)
        with Disk() as disk:
            disk.each_step = meanwhile
            disk.refuse("rename", "cfg/bop.json", errno.ENOSPC)
            disk.refuse("write", "cfg/bop.json", errno.ENOSPC)
            self.assertEqual(self.apply(SLUG).status_code, 422)
        started[0].join()
        self.assertEqual((waiting, answers[0].json()["track"]), ([True], "monza"))

    def test_two_saves_of_one_preset_at_once(self):
        clients, out = [self.new_client(), self.new_client()], []

        def send(client, track):
            out.append(client.put(f"/api/presets/{SLUG}", json={"name": PRESET, "configs": {"event": {**EVENT, "track": track}}}).status_code)
        with Disk() as disk:
            disk.each_step = lambda *_: time.sleep(0.001)
            for _ in range(5):
                threads = [threading.Thread(target=send, args=pair) for pair in zip(clients, ("spa", "imola"))]
                for t in threads:
                    t.start()
                for t in threads:
                    t.join()
                [saved] = main.presets.list()
                self.assertNotIn("_error", saved)
                self.assertIn(saved["configs"]["event"]["track"], ("spa", "imola"))
        self.assertEqual((out, self.leftovers()), ([200] * 10, []))

    # ---------- stopped by force ----------
    def test_stopped_by_force_at_any_step(self):
        done = subprocess.run([sys.executable, "-W", "ignore", "-c", "import test_safe_config_writes as t; t.stop_at_every_step()"],
                              cwd=Path(__file__).resolve().parent, capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr[-2000:])
        result = json.loads(done.stdout)
        self.assertEqual(result["problems"][:10], [])
        self.assertGreater(min(result["steps"].values()), 3, result["steps"])

    # ---------- what a stopped app left ----------
    def leave(self, *names):
        for name in names:
            (DATA / name).write_bytes(as_file("SECRET left behind"))

    def beside(self, section):
        """Each file that can be beside a live file, alone and both together."""
        new, old = f"cfg/{section}.json.new.tmp", f"cfg/{section}.json.old.tmp"
        return [new], [old], [new, old]

    def test_a_save_removes_what_was_left_beside_the_file(self):
        def linked():
            os.link(self.path("event"), DATA / "second-name.json")
            self.addCleanup((DATA / "second-name.json").unlink, missing_ok=True)
        ways = {
            "replaced": (lambda: None, [], 200),
            "in place": (lambda: None, [("rename", "cfg/event.json", errno.EBUSY)], 200),
            "hard link": (linked, [], 200),
            "refused, read-only": (lambda: None, [("open", "cfg/event.json", errno.EROFS)], 422),
            "refused, no backup": (lambda: None, [("write", "cfg-backups/*", errno.ENOSPC)], 422),
        }
        for what, (prepare, rules, status) in ways.items():
            for names in self.beside("event"):
                for send in (lambda: self.save(self.tab(), ambientTemp=30), lambda: self.replace(ambientTemp=30)):
                    with self.subTest(what, names=names):
                        self.fresh()
                        (DATA / "second-name.json").unlink(missing_ok=True)
                        prepare()
                        self.leave(*names)
                        with Disk() as disk:
                            for rule in rules:
                                disk.refuse(*rule)
                            r = send()
                        self.assertEqual(self.leftovers(), [])
                        self.assertEqual(r.status_code, status, r.text)

    @FOR_USERS
    def test_a_save_refused_for_a_protected_file_removes_them_too(self):
        for names in self.beside("event"):
            self.fresh()
            self.leave(*names)
            self.path("event").chmod(0o444)
            self.assertEqual(self.replace(ambientTemp=30).status_code, 422)
            self.assertEqual(self.leftovers(), [])

    def test_an_apply_removes_them_wherever_the_file_stands(self):
        for section in THREE:
            for refused in (None, *THREE):
                for names in self.beside(section):
                    with self.subTest(section, refused=refused, names=names):
                        self.fresh()
                        self.leave(*names)
                        with Disk() as disk:
                            if refused:
                                disk.refuse("open", f"cfg/{refused}.json", errno.EACCES)
                            r = self.apply(SLUG)
                        self.assertEqual(self.leftovers(), [])
                        self.assertEqual(r.status_code, 422 if refused else 200, r.text)

    def test_a_preset_and_a_backup(self):
        self.leave(f"presets/{SLUG}.json.new.tmp", "cfg-backups/event.json.tmp")
        listed = self.client.get("/api/presets").json()["presets"]
        self.assertEqual([p["file"] for p in listed], [SLUG])  # not taken for a preset
        body = {"name": PRESET, "configs": {"event": EVENT}}
        self.assertEqual(self.client.put(f"/api/presets/{SLUG}", json=body).status_code, 200)
        self.assertEqual(self.replace(ambientTemp=30).status_code, 200)
        self.assertEqual(self.leftovers(), [])


def stop_at_every_step():
    """Runs in a process of its own. Stops a copy of it by force before and after each step of a
    write, until one gets to the end, and looks at the files each time."""
    case = SafeWrites()
    merged = {s: {**LIVE[s], **CONFIGS[s]} for s in THREE}
    preset = {"name": PRESET, "label": PRESET, "configs": {"event": merged["event"]}}
    jobs = {"save": lambda: main.store.write("event", merged["event"]),
            "apply": lambda: main.store.write_many(merged),
            "preset": lambda: main.presets.save(json.loads(json.dumps(preset)))}
    problems, steps = [], {}
    for what, job in jobs.items():
        for n in range(1, 1000):
            case.fresh()
            child = os.fork()
            if not child:
                with Disk() as disk:
                    disk.each_step = lambda *_: len(disk.steps) >= n and os.kill(os.getpid(), signal.SIGKILL)
                    job()
                os._exit(0)
            ended = os.waitpid(child, 0)[1]
            found = _looks_whole(case, merged, preset)
            try:
                job()
                found += [f"{name} stays after the next one" for name in case.leftovers()]
            except Exception as e:  # noqa: BLE001
                found.append(f"the next one fails: {e}")
            problems += [f"{what}, step {n}: {text}" for text in found]
            if not os.WIFSIGNALED(ended):
                if ended:
                    problems.append(f"{what}: ended with {ended}")
                steps[what] = n
                break
    print(json.dumps({"problems": problems, "steps": steps}))


def _looks_whole(case, merged, preset):
    allowed = {f"{name}.json" for name in LIVE} | {f"{SLUG}.json"} | {f"{n}.json{end}" for n in (*LIVE, SLUG) for end in (".new.tmp", ".old.tmp")}
    out = []
    for folder in FOLDERS:
        for path in (DATA / folder).glob("*"):
            section = path.name.split(".")[0]
            if path.name.endswith(".tmp"):
                if path.name not in allowed and not (folder == "cfg-backups" and path.name == f"{section}.json.tmp"):
                    out.append(f"{folder}/{path.name} is not a known name")
                continue
            try:
                value = json.loads(path.read_bytes().decode("utf-16"))
            except ValueError:
                value = None
            if folder == "presets":
                good = isinstance(value, dict) and value.get("configs") in (CONFIGS, preset["configs"])
            else:
                good = value in ([LIVE[section]] if folder == "cfg-backups" else [LIVE[section], merged.get(section)])
            if not good:
                out.append(f"{folder}/{path.name} is not whole")
    listed = [(p["file"], "_error" in p) for p in main.presets.list()]
    if listed != [(SLUG, False)]:
        out.append(f"the list of presets is {listed}")
    return out


class WhoMayUseTheFiles(SafeWrites):
    """B7 to B9, B11: owner, permissions, links, mounts and protected files (R9, R11 to R13)."""

    def test_a_save_keeps_owner_group_and_permissions(self):
        for mode in (0o600, 0o640, 0o664, 0o666):
            with self.subTest(oct(mode)):
                self.path("event").chmod(mode)
                before = self.tree()["cfg/event.json"][1:]
                self.assertEqual(self.replace(ambientTemp=30).status_code, 200)
                self.assertEqual(self.tree()["cfg/event.json"][1:], before)
        before = {name: value[1:] for name, value in self.tree().items() if not name.startswith("cfg-backups")}
        self.assertEqual(self.apply(SLUG).status_code, 200)
        self.assertEqual(self.client.put(f"/api/presets/{SLUG}", json={"name": PRESET, "configs": {"event": EVENT}}).status_code, 200)
        self.assertEqual({name: value[1:] for name, value in self.tree().items() if not name.startswith("cfg-backups")}, before)

    def test_a_file_of_another_group_or_owner(self):
        path, probe = self.path("event"), DATA / "cfg/probe"
        probe.write_text("")
        before, own = self.tree()["cfg/event.json"][1:], self.tree()["cfg/probe"][1:]
        if before[:2] == own[:2]:  # fresh() tried
            self.skipTest("this user is in one group only and may not give a file away")
        self.assertEqual(self.replace(ambientTemp=30).status_code, 200)
        self.assertEqual(self.tree()["cfg/event.json"][1:], before)
        # The app may not hand a new file to its owner: the old file is written over, as before.
        inode = path.stat().st_ino
        with Disk() as disk:
            disk.refuse("chown", "*", errno.EPERM)
            r = self.replace(ambientTemp=31)
        self.assertEqual((r.status_code, self.content("event")["ambientTemp"], path.stat().st_ino), (200, 31, inode))
        self.assertEqual((self.tree()["cfg/event.json"][1:], self.leftovers()), (before, []))

    def test_dates_and_names(self):
        path, day = self.path("event"), 1_600_000_000
        os.utime(path, (day, day))
        begun = time.time()
        self.assertEqual(self.replace(ambientTemp=30).status_code, 200)
        self.assertGreater(path.stat().st_mtime, begun - 2)
        [backup] = self.backups()
        self.assertRegex(backup.name, r"^event\.\d{8}-\d{6}\.json$")
        self.assertEqual((int(backup.stat().st_mtime), backup.read_bytes()), (day, as_file(json.dumps(EVENT))))
        os.utime(path, (day + 60, day + 60))
        self.assertEqual(self.apply(SLUG).status_code, 200)
        self.assertGreater(path.stat().st_mtime, begun - 2)
        self.assertIn(day + 60, [int(p.stat().st_mtime) for p in self.backups()])

    def test_a_new_file_is_as_accessible_as_one_that_any_program_makes(self):
        for umask in (0o022, 0o002, 0o027):
            with self.subTest(oct(umask)):
                self.fresh("bop")
                (DATA / f"presets/{SLUG}.json").unlink()
                old = os.umask(umask)
                try:
                    with open(DATA / "cfg/probe", "w"):
                        pass
                    self.assertEqual(self.replace("bop").status_code, 200)
                    self.assertEqual(self.client.post("/api/presets", json={"name": PRESET, "configs": {"event": EVENT}}).status_code, 200)
                finally:
                    os.umask(old)
                tree = self.tree()
                self.assertEqual(tree["cfg/bop.json"][1:], tree["cfg/probe"][1:])
                self.assertEqual(tree[f"presets/{SLUG}.json"][3], tree["cfg/probe"][3])

    @unittest.skipUnless(hasattr(os, "setxattr"), "Python has extended attributes on Linux only")
    def test_extended_attributes_stay(self):
        path = self.path("event")
        try:
            os.setxattr(path, "user.test", b"kept")
        except OSError as e:
            self.skipTest(f"not on this file system: {e.strerror}")
        self.assertEqual(self.replace(ambientTemp=30).status_code, 200)
        self.assertEqual((os.getxattr(path, "user.test"), self.content("event")["ambientTemp"]), (b"kept", 30))

    # ---------- links ----------
    def elsewhere(self):
        folder = DATA / "elsewhere"
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir()
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        return folder

    def test_a_link_to_a_file_stays_and_its_target_is_written(self):
        path, target = self.path("event"), self.elsewhere() / "real.json"
        os.replace(path, target)
        path.symlink_to(target)
        self.assertEqual(self.replace(ambientTemp=30).status_code, 200)
        self.assertEqual(self.apply(SLUG).status_code, 200)
        self.assertTrue(path.is_symlink())
        self.assertEqual(json.loads(target.read_bytes().decode("utf-16")), {**EVENT, **CONFIGS["event"], "ambientTemp": 30})
        self.assertEqual([p.name for p in target.parent.iterdir()], ["real.json"])
        before = target.read_bytes()
        with Disk() as disk:
            disk.refuse("write", "elsewhere/*", errno.ENOSPC)
            r = self.replace(metaData="n" * 500)
        self.assertEqual((path.is_symlink(), target.read_bytes() == before, [p.name for p in target.parent.iterdir()]), (True, True, ["real.json"]))
        self.assert_refused(r, "full", "event.json")

    def test_a_link_to_nothing_creates_its_target(self):
        path, target = self.path("event"), self.elsewhere() / "real.json"
        path.unlink()
        path.symlink_to(target)
        self.assertEqual(self.replace().status_code, 200)
        self.assertTrue(path.is_symlink())
        self.assertEqual(json.loads(target.read_bytes().decode("utf-16")), EVENT)

    def test_cfg_itself_is_a_link(self):
        folder = self.elsewhere()
        shutil.copytree(DATA / "cfg", folder, dirs_exist_ok=True)
        shutil.rmtree(DATA / "cfg")
        (DATA / "cfg").symlink_to(folder)
        self.addCleanup((DATA / "cfg").unlink)
        self.assertEqual(self.replace(ambientTemp=30).status_code, 200)
        self.assertEqual(self.apply(SLUG).status_code, 200)
        self.assertTrue((DATA / "cfg").is_symlink())
        self.assertEqual(json.loads((folder / "event.json").read_bytes().decode("utf-16"))["track"], "spa")
        self.assertEqual(self.leftovers(), [])

    def test_a_hard_link_shows_the_new_content_under_both_names(self):
        path, second = self.path("event"), DATA / "second-name.json"
        second.unlink(missing_ok=True)
        os.link(path, second)
        self.addCleanup(second.unlink)
        for send in (lambda: self.replace(ambientTemp=30), lambda: self.apply(SLUG)):
            self.assertEqual(send().status_code, 200)
            self.assertEqual((path.stat().st_ino, path.read_bytes()), (second.stat().st_ino, second.read_bytes()))
        self.assertEqual((self.content("event")["track"], self.leftovers()), ("spa", []))

    # ---------- a file that cannot be replaced ----------
    def test_a_file_that_cannot_be_replaced_is_written_in_place(self):
        """As for a file that is connected into the container on its own (R12)."""
        for error in (errno.EBUSY, errno.EPERM, errno.EXDEV):
            for length in (0, 20, 500):  # shorter than, as long as and longer than the old one
                with self.subTest(errno.errorcode[error], length=length):
                    self.fresh()
                    before, inode = self.tree()["cfg/event.json"], self.path("event").stat().st_ino
                    with Disk() as disk:
                        disk.refuse("rename", "cfg/event.json", error)
                        r = self.replace(metaData="n" * length)
                    self.assertEqual(r.status_code, 200, r.text)
                    self.assertEqual(self.content("event"), {**EVENT, "metaData": "n" * length})
                    self.assertEqual(self.path("event").stat().st_ino, inode)
                    self.assertEqual(self.tree()["cfg/event.json"][1:], before[1:])
                    self.assertEqual(([p.read_bytes() for p in self.backups()], self.leftovers()), ([before[0]], []))

    def test_in_place_on_a_full_disk(self):
        """A full disk refuses what goes beyond the end of the file, and nothing else."""
        second = DATA / "second-name.json"
        self.addCleanup(second.unlink, missing_ok=True)
        for length in (0, 20, 500):
            with self.subTest(length=length):
                second.unlink(missing_ok=True)
                self.fresh()
                text = json.dumps(EVENT, indent=2, ensure_ascii=False)
                self.path("event").write_bytes(as_file(text))  # laid out as the app does
                os.link(self.path("event"), second)
                before = self.tree()
                with Disk() as disk:
                    disk.refuse("write", "cfg/event.json*", errno.ENOSPC)
                    r = self.replace(metaData="n" * length)
                if length <= 20:
                    self.assertEqual((r.status_code, self.content("event")["metaData"]), (200, "n" * length), r.text)
                else:
                    self.assert_same_files(before)
                    self.assert_refused(r, "full", "event.json")

    def test_in_place_with_a_fault_that_passes(self):
        """The new content is written halfway, and the old one can be written back."""
        self.write_cfg("event", {**EVENT, "metaData": "m" * 600})
        before, inode = self.tree(), self.path("event").stat().st_ino
        with Disk() as disk:
            disk.refuse("rename", "cfg/event.json", errno.EBUSY)
            disk.refuse("write", "cfg/event.json", errno.EIO, times=1)
            r = self.replace(metaData="")
        self.assert_same_files(before)
        self.assertEqual(self.path("event").stat().st_ino, inode)
        self.assert_refused(r, "other", "event.json")

    def test_a_file_written_in_place_is_put_back_when_a_later_one_is_refused(self):
        for text in ("n" * 60, "", "n" * 900):  # the preset's content is longer, shorter, much longer
            with self.subTest(length=len(text)):
                self.fresh()
                self.write_preset(SLUG, json.dumps({"name": PRESET, "configs": {**CONFIGS, "event": {"track": "spa", "metaData": text}}}))
                before, inode = self.tree(), self.path("event").stat().st_ino
                with Disk() as disk:
                    disk.refuse("rename", "cfg/event.json", errno.EBUSY)
                    disk.refuse("rename", "cfg/bop.json", errno.ENOSPC)
                    disk.refuse("write", "cfg/bop.json", errno.ENOSPC, anywhere=True)
                    r = self.apply(SLUG)
                self.assert_same_files(before)
                self.assertEqual(self.path("event").stat().st_ino, inode)
                self.assert_refused(r, "full", "bop.json")

    # ---------- real permissions ----------
    def lock_folder(self, name):
        (DATA / name).chmod(0o555)
        self.addCleanup((DATA / name).chmod, 0o755)

    @FOR_USERS
    def test_a_protected_file_stays_refused(self):
        self.path("bop").chmod(0o444)
        before = self.tree()
        self.assert_refused(self.replace("bop", entries=[]), "permission", "bop.json")
        self.assert_same_files(before)
        self.assert_refused(self.apply(SLUG), "permission", "bop.json")
        self.assert_same_files(before)
        path = DATA / f"presets/{SLUG}.json"
        path.chmod(0o444)
        before = self.tree()
        r = self.client.put(f"/api/presets/{SLUG}", json={"name": PRESET, "configs": {"event": EVENT}})
        self.assert_refused(r, "permission", f"{SLUG}.json")
        self.assert_same_files(before)

    @FOR_USERS
    def test_a_folder_that_is_closed(self):
        self.path("bop").unlink()
        inode = self.path("event").stat().st_ino
        self.lock_folder("cfg")
        r = self.replace(ambientTemp=30)  # an open file in it can still be saved, as before
        self.assertEqual((r.status_code, self.content("event")["ambientTemp"], self.path("event").stat().st_ino), (200, 30, inode), r.text)
        self.assertEqual(self.leftovers(), [])
        before = self.tree()
        self.assert_refused(self.replace("bop"), "permission", "bop.json", existed=False)
        self.assert_same_files(before)

    @FOR_USERS
    def test_a_backup_folder_that_is_closed(self):
        self.lock_folder("cfg-backups")
        before = self.tree()
        self.assert_refused(self.replace(ambientTemp=30), "permission", "event.json", table=BACKUP)
        self.assert_refused(self.apply(SLUG), "permission", "event.json", table=BACKUP)
        self.assert_same_files(before)


if __name__ == "__main__":
    unittest.main()
