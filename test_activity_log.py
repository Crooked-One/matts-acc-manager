"""Automated tests for the manager log: shortening, one line for each entry, a log without a line
break at its end, text that cannot be encoded, entries at once.

Run:  .venv/bin/python test_activity_log.py

Uses a temporary data folder and no Docker socket, so it never touches ./data
or a running server.
"""
from __future__ import annotations

import builtins
import errno
import json
import os
import re
import threading
import unittest
from contextlib import contextmanager
from unittest import mock

from test_helpers import DATA, AppTest, main  # before anything from app
from test_safe_config_writes import EVENT, FAULTS, Disk

from app.activity_log import MAX_LINES

LOG = DATA / "log" / "manager.log"
CHANGE = {"event": {"ambientTemp": 20}}


@contextmanager
def refused_log(rules):
    """The disk refuses to write the manager log anew: the rules of FAULTS, and for a log that is
    opened with "w" the same as a real full disk, which empties it and takes nothing. Appending an
    entry still works. Yields a list that is not empty once something was refused."""
    real_open = builtins.open

    def opened(file, mode="r", *args, **kwargs):
        f = real_open(file, mode, *args, **kwargs)
        if "w" in mode and str(file) == str(LOG):
            def refuse(*_):
                refused.append(("write", "log/manager.log"))
                raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
            f.write = f.writelines = refuse
        return f

    with Disk() as disk, mock.patch.object(builtins, "open", opened):
        refused = disk.refused
        disk.fail("log/manager.log", rules)
        yield refused


class ManagerLog(AppTest):
    def fill(self, count=MAX_LINES):
        """A log with `count` lines."""
        lines = [f"2026-01-01 00:00 | tester | entry {i}" for i in range(count)]
        LOG.parent.mkdir(parents=True, exist_ok=True)
        LOG.write_bytes("".join(line + "\n" for line in lines).encode())
        return lines

    def files(self):
        return sorted(p.name for p in LOG.parent.iterdir())

    def added(self, before):
        """The lines after `before`, without time."""
        lines = self.log_lines()
        self.assertEqual(lines[:len(before)], before)
        return [line.split(" | ", 1)[-1] for line in lines[len(before):]]


class Shortening(ManagerLog):
    def test_keeps_exactly_the_newest_lines(self):
        for count in (MAX_LINES - 1, MAX_LINES, MAX_LINES + 40):
            with self.subTest(count):
                old = self.fill(count)
                main.activity.record("newest", user="tester")
                lines = self.log_lines()
                self.assertEqual(len(lines), min(count + 1, MAX_LINES))
                self.assertEqual(lines[:-1], old[-(len(lines) - 1):])
                self.assertTrue(lines[-1].endswith(" | tester | newest"))
                raw = LOG.read_bytes()
                self.assertEqual(raw, "".join(line + "\n" for line in lines).encode())
                self.assertEqual(self.files(), ["manager.log"])

    def test_a_refused_shortening_keeps_every_line(self):
        for fault, (_, rules) in FAULTS.items():
            with self.subTest(fault):
                self.empty_folder()
                old = self.fill()
                with refused_log(rules) as refused:
                    main.activity.record("newest", user="tester")
                self.assertTrue(refused, "nothing was refused")
                self.assertEqual(self.added(old), ["tester | newest"])
                self.assertEqual(self.files(), ["manager.log"])

    def test_it_is_shortened_once_the_disk_has_room_again(self):
        self.fill()
        with refused_log(FAULTS["disk full"][1]):
            main.activity.record("refused", user="tester")
        main.activity.record("newest", user="tester")
        lines = self.log_lines()
        self.assertEqual(len(lines), MAX_LINES)
        self.assertTrue(lines[-2].endswith(" | refused"))
        self.assertTrue(lines[-1].endswith(" | newest"))

    def test_the_logged_request_still_succeeds(self):
        for fault in ("disk full", "no permission at the end"):
            with self.subTest(fault):
                self.empty_folder()
                old = self.fill()
                with refused_log(FAULTS[fault][1]) as refused:
                    r = self.client.post("/api/presets", json={"name": "new", "configs": {"event": EVENT}})
                self.assertTrue(refused, "nothing was refused")
                self.assertEqual(r.status_code, 200, r.text)
                self.assertEqual(self.added(old), ["tester | saved preset — new"])


class OneLineEach(ManagerLog):
    def test_line_breaks_in_any_part(self):
        for gap in ("\n", "\r", "\r\n", "\n\n", "\x0b", "\x0c", "\x85", "\u2028", "\u2029", "\t"):
            with self.subTest(repr(gap)):
                self.empty_folder()
                main.activity.record(f"did{gap}this", detail=f"to{gap}that{gap}", user=f"some{gap}one")
                self.assertEqual(LOG.read_text(encoding="utf-8").splitlines(), self.log_lines())
                self.assertEqual(self.added([]), ["some one | did this — to that"])

    def presets(self):
        """(address, name in the log): without a name in the file, and with a line break in it."""
        self.write_cfg("event", EVENT)
        self.write_preset("no-name", json.dumps({"configs": CHANGE}))
        self.write_preset("named", json.dumps({"name": "two\nlines", "configs": CHANGE}))
        return ("no%0Aname", "no name"), ("named", "two lines")

    def test_applying_adds_one_line(self):
        for address, name in self.presets():
            with self.subTest(address):
                before = self.log_lines()
                r = self.apply(address)
                self.assertEqual(r.status_code, 200, r.text)
                self.assertEqual(self.added(before), [f"tester | applied preset — {name} (event)"])

    def test_a_failed_apply_adds_one_line(self):
        for address, name in self.presets():
            with self.subTest(address):
                before = self.log_lines()
                with Disk() as disk:
                    disk.refuse("write", "cfg/*", errno.ENOSPC)
                    r = self.apply(address)
                self.assertEqual(r.status_code, 422, r.text)
                self.assertEqual(self.added(before),
                                 [f"tester | could not apply preset — {name} (disk full, nothing changed)"])


class HowTheLogEnds(ManagerLog):
    OLD = b"2026-01-01 00:00 | tester | old\n"

    def record_after(self, content):
        """What record() adds to a log that holds `content`; None is no log. The rest must stay."""
        self.empty_folder()
        if content is not None:
            LOG.parent.mkdir(parents=True, exist_ok=True)
            LOG.write_bytes(content)
        main.activity.record("newest", user="tester")
        raw = LOG.read_bytes()
        self.assertEqual(raw[:len(content or b"")], content or b"")
        return raw[len(content or b""):]

    def assert_added(self, content, start):
        added = self.record_after(content)
        entry = rb"\d{4}-\d\d-\d\d \d\d:\d\d \| tester \| newest\n"
        self.assertTrue(re.fullmatch(re.escape(start) + entry, added), added)

    def test_a_last_line_without_a_line_break_is_ended_first(self):
        for case, content in (("whole line", self.OLD[:-1]), ("after other lines", self.OLD + b"2026-01-0"),
                              ("cut in a character", self.OLD + "saved \u2014".encode()[:-1])):
            with self.subTest(case):
                self.assert_added(content, b"\n")
                self.assertTrue(self.log_lines_as_read()[-1].endswith(" | tester | newest"))

    def test_no_empty_line_otherwise(self):
        for case, content in (("no log", None), ("empty", b""), ("ends with a line break", self.OLD)):
            with self.subTest(case):
                self.assert_added(content, b"")

    def log_lines_as_read(self):
        """As the Dashboard gets them: a cut character does not stop the reading."""
        return main.activity.tail()


class TextThatCannotBeEncoded(ManagerLog):
    def test_it_is_written_with_question_marks(self):
        for part, args in (("action", ("did\ud800", "that", "one")), ("detail", ("did", "that\udfff", "one")),
                           ("user", ("did", "that", "one\ud800"))):
            with self.subTest(part):
                self.empty_folder()
                main.activity.record(*args)
                action, detail, user = (a.encode("utf-8", "replace").decode() for a in args)
                self.assertEqual(self.added([]), [f"{user} | {action} \u2014 {detail}"])
                self.assertEqual(LOG.read_bytes().count(b"?"), 1)


class AtOnce(ManagerLog):
    def test_entries_from_several_threads_are_all_kept(self):
        self.fill()
        threads, each = 8, 20
        start = threading.Barrier(threads)

        def write(n):
            start.wait()
            for i in range(each):
                main.activity.record("at once", detail=f"{n}.{i}", user="tester")

        running = [threading.Thread(target=write, args=(n,)) for n in range(threads)]
        for thread in running:
            thread.start()
        for thread in running:
            thread.join()
        lines = self.log_lines()
        found = sorted(line.split(" — ")[1] for line in lines if " | at once — " in line)
        self.assertEqual(found, sorted(f"{n}.{i}" for n in range(threads) for i in range(each)))
        self.assertEqual(len(lines), MAX_LINES)
        self.assertEqual(self.files(), ["manager.log"])


if __name__ == "__main__":
    unittest.main()
