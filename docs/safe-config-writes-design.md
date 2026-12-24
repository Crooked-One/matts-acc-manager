# When the disk refuses a save: technical design

Status: approved by the user on 2026-12-24. Written against commit `a5087db` on 2026-12-24. Covers [#23](https://github.com/Crooked-One/matts-acc-manager/issues/23), widened to every save of a config tab and to preset files.

Specification: [safe-config-writes-ux.md](safe-config-writes-ux.md), approved. "UX 5.2" means its section 5.2; UX-1 to UX-15 and R1 to R18 are its requirements and its list of what must not change. Test plan: `safe-config-writes-test-plan.md`, written after approval.

## 1. Summary

Today the app overwrites each file in place. In future it writes the new content to a file beside the old one and then gives it the old one's name. That last step needs no space on the disk and is atomic.

An apply does all the writing for all its files first, including a second copy of each old file. Only then does it replace them, one after the other. If one is refused, the old copies take their names back, which needs no space either. Then the app **reads every file it touched** and tells the page "nothing changed" only if each one is byte for byte as before.

Where a new file cannot stand in for the old one, for example because the app may not give it the same owner, the file is overwritten in place, as today, with more care (section 4.2). There are only these two ways.

**Out of scope:** UX section 11, and the open issues nearby (section 8).

## 2. Decisions

All by design. The user's decisions are in the UX document.

| Topic | Decision | Alternatives, and why not |
| --- | --- | --- |
| How a file is written | A file beside it takes over its name; in place where that is not possible | **Always in place, with more care:** one way instead of two, and owner and links need no thought. But a reader or a forced stop can meet half a file, on every save (UX-4). **Only by replacing:** refuses saves that work today (R12), or changes the owner (R11) |
| When it is done in place | When making the file, giving it the same owner, rights and attributes, or replacing is refused. The result is compared, not assumed. Also for a file with a second name (hard link) | A list of situations to detect beforehand, such as mounts: easy to leave one out |
| Protected files | The old file is opened for writing before anything else, without changing it | Checking permission bits: wrong for root, ACLs, `chattr +i` and read-only mounts |
| What an apply restores from | A second copy of the old file, written beforehand | **A hard link to the old file:** no space and the very same file, but some file systems and Unraid's user shares with hard links turned off do not have them, so it would need a third way. **The backup in `cfg-backups`:** can be on another disk, and would be gone afterwards. **Memory:** needs space at the worst moment; used only for files written in place |
| What the answer is based on | Reading the files after the failure | Concluding it from which step failed. A rename can report an error and still have happened, on NFS for example |
| fsync | Yes, for each file written, before it takes over a name (section 4.4) | Without: after a power failure the name can point to an empty file, and a network disk may report "full" only at that point |
| Status of a certain failure | 422, with `disk.unchanged: true` | **507 "Insufficient Storage"** fits best by name, but it is above 499: every open page from before the update would say "Some settings may already have changed" and throw away unsaved edits. **409** means "newer settings" or "already exists" to the page, **403** a wrong origin, **401** sign in. 422 is what a save already answers when a file "could not be checked, so nothing was saved" |
| Status of an uncertain failure | 500, with `disk.unchanged: false` | |
| Texts | First sentence and advice are made by the server, the rest by the page | All in the page: the table of causes would be in two places, and scripts and old pages would get no reason |
| Backups of a failed attempt | Removed, if nothing changed | Keeping them, which the UX allows: every further try on a full disk would add another copy of the same file |
| Leftovers after a forced stop | Fixed names; the next write of the same file removes them (section 4.5) | Random names, and a search for old ones at the start of the app or at every save |
| Sharing code with `AuthManager` | No. Sign-in stays as it is | `AuthManager._write()` replaces two files and restores neither, must never fall back to writing in place, and keeps only the permissions. The common part is about five lines |

## 3. What the systems do

Read on 2026-12-24.

| Fact | Source |
| --- | --- |
| A rename replaces an existing file atomically. It replaces a symbolic link itself, not what it points to. On NFS a rename that reports an error may have happened | [rename(2)](https://man7.org/linux/man-pages/man2/rename.2.html) |
| A file that is a mount point in the container cannot be replaced: `EBUSY` | [Linux 6.12, `vfs_rename()`](https://github.com/torvalds/linux/blob/v6.12/fs/namei.c), `is_local_mountpoint` |
| `fsync` can be the first to report `ENOSPC` or `EDQUOT`, where the file system does not reserve space at the write. It does not cover the folder entry | [fsync(2)](https://man7.org/linux/man-pages/man2/fsync.2.html) |
| ext4 by default writes the data before such a rename, to avoid empty files after a crash. The option can be off, and it is an option of ext4 only | [ext4, `auto_da_alloc`](https://www.kernel.org/doc/html/latest/admin-guide/ext4.html) |
| `shutil.copymode()` copies the permission bits, `copystat()` also times and, on Linux, extended attributes "where possible". Neither copies owner or group | [Python `shutil`](https://docs.python.org/3.12/library/shutil.html) |
| A container that has a *single file* mounted keeps the old file when another one takes its name on the host. After a restart of the container it has the new one | [moby#15793](https://github.com/moby/moby/issues/15793) |
| Unraid: `/mnt/user` goes through its own layer (shfs), `/mnt/cache` does not. Hard links in user shares came with 6.2 | [Unraid forum on paths](https://forums.unraid.net/topic/148073-appdata-path-turning-user-into-cache/), [on hard links](https://forums.unraid.net/topic/48636-rfc-62-rc2-experimental-shfs-hard-link-support-amp-appdata-share-discussion/) |

**Where sources disagree:**

- rename(2) describes `EBUSY` for folders only. The kernel's code checks files too. The design follows the code, and does not depend on it: any refusal leads to writing in place.
- Python's documentation says that `copystat()` never reports a failure, and that ACLs are lost. [Its code](https://github.com/python/cpython/blob/3.12/Lib/shutil.py) passes on an error from `chmod`, skips attributes that it may not copy without a word, and copies whatever Linux lists as an attribute, which includes POSIX ACLs. So the design compares afterwards.

**Not found:** any description of what shfs does when a file is replaced by one that it has placed on another disk of the same share. The README and the Unraid template use `/mnt/cache`, where this cannot happen. See section 7.4.

## 4. How it works

### 4.1 Steps

`write_files()` in the new `app/safe_files.py`, for one file or several:

1. For each file, in order: open the old one for writing (refused if it is protected), read it, make its backup, write the new content beside it. In an apply also a copy of the old content, except for the last file: after it, nothing can fail any more.
2. For each file: rename the new one to the real name.
3. On an error in 1, nothing has been touched. On an error in 2, take back what was replaced: rename the copy back, or remove a file that was not there before. Read each file that was touched and compare it with its old and its new content.
4. In every case, also after a refusal in 1, remove both files beside each file by their names, whoever left them there.

Files beside are made with the rights `0600`, because `settings.json` holds passwords, and get the rights of the old file before they take its place.

"Not known" (UX-3) means: the file cannot be read, or holds neither the old nor the new content, or the disk has not confirmed what was put back.

### 4.2 Each kind of file

| Case | What happens |
| --- | --- |
| Normal file, the app owns it or runs as root | Replaced. Owner, group, permissions, attributes and ACL are copied, then compared |
| Owned by someone else, the app is not root | It may not give the owner away, so in place |
| Symbolic link, for the file or for `cfg` | The file it points to is replaced, in its own folder. The link stays. A link to nothing: that file is created, as today |
| Hard link | In place, so that the other name keeps showing the same content |
| Single file mounted into this container | The rename is refused, so in place |
| Single file mounted into the *game's* container | Replaced. The game sees it after a restart of its container, which new settings need anyway |
| `cfg` writable, the file not | Refused, as today: "no permission" or "read-only" |
| The file writable, `cfg` not | In place |
| `cfg` not writable, no file yet | Refused, as today |
| New file | Made as today, with the app's owner and umask, and what the folder passes on |

**In place** starts with what goes beyond the present end of the file. If the disk is full, that part fails, is cut off again, and the file is as it was. The rest goes over space that the file already has. If a write still fails there, the old content is written back.

**What is promised there (the exception in UX-1 and UX-4):** a full disk leaves the file as it was. Only a disk fault, or a full disk with a file system that never overwrites, such as btrfs or ZFS, can leave it damaged, and then the page says "Save failed" (UX 5.2). For a moment another program can read a half-written file, and a forced stop in that moment leaves one. The backup is on the disk by then.

### 4.3 Answers

| Request | Outcome | Status | `detail` |
| --- | --- | --- | --- |
| Both save addresses of a tab, apply, preset save, import | Every file is as before | 422 | `message` (first sentence of UX 5.1), `disk`: `unchanged: true`, `existed`, `advice` |
| Both save addresses, preset save, import | The old file could not be put back | 500 | The same with `unchanged: false`. The save of a tab adds `version` |
| Apply | Not all old files could be put back | 500 | The same with `unchanged: false`, and `sections`: name → `changed`, `unchanged` or `unknown` |

- The page shows the new texts only if `disk` is there. An error page of a proxy cannot have it. Without it, today's rule and texts apply.
- **Pages from before the update** show `message` after "Save failed:", and after a failed apply "*message* No changes were made. The server was not restarted." That is why `message` does not say "nothing was saved" itself.
- `version`, after a failed save that damaged the file, names what the file holds now. The page sends it with the next save, which then works without the question about newer settings (UX-8). It is left out (`null`) after Save Anyway and Save Unconflicted Changes, because there were newer settings and the next save has to ask.

### 4.4 Cost of fsync

One file: two, the backup and the new content. An apply of *n* files: 3*n* − 1, so 17 for a preset with all six sections. A hard disk needs roughly 10 to 30 ms for each, an Unraid array with parity more: a save stays well below what one notices (R1), and a large apply takes up to about half a second while the dialog says "Applying…". On the recommended `/mnt/cache` it is a few milliseconds. This is an estimate and was not measured on an array (section 7.4).

The folder is not flushed. After a power failure within seconds of "saved ✓" the old file can be back, whole. Today nothing is flushed at all.

### 4.5 Extra files

| Name | Holds | Exists |
| --- | --- | --- |
| `cfg/event.json.new.tmp`, `presets/<slug>.json.new.tmp` | New content | During a write |
| `cfg/event.json.old.tmp` | Old content | During an apply |
| `cfg-backups/event.json.tmp` | A backup that is not complete | During a write |

The app reads settings by their exact names and lists presets as `*.json`, and the game reads its files by name, so none of these is taken for anything. After a forced stop at most these stay, one of each per file. A leftover of `settings.json` holds passwords, so this is what removes them:

- **The two files beside:** every later write of the same file, whether it works, fails, or is refused by the disk before anything is written, whichever way the file is written, and wherever it stands in an apply. An apply that is refused at one file still does it for all its files. A save that does not get as far as writing (refused values, or the question about newer settings) removes nothing. A folder in which the app may not delete keeps them too.
- **A backup that is not complete:** the next backup of the same file. A save that is refused before that point leaves it, with the rights `0600` or those of the old file, beside the complete backups that hold the same.
- **After a preset was deleted** its leftover stays until a preset with the same file name is saved. Presets hold no passwords.

Fixed names need a lock around each write: `ConfigStore` has one, `PresetStore` gets one. The app runs as one process (`Dockerfile`).

## 5. Backend

Apply with `python3 docs/qa_run.py apply docs/safe-config-writes-design.md`. It also makes the changes of section 6.

### 5.1 `app/safe_files.py`

```python file=app/safe_files.py
"""Replace files as a whole, several together, and put the old ones back if the disk refuses one.

The new content goes into a file beside the old one, which then takes over its name: whoever reads
the file gets all of the old or all of the new content. Where that cannot be done without changing
who may use the file, or what a link or a mount points to, the file is overwritten in place instead.
"""
from __future__ import annotations

import contextlib
import errno
import logging
import os
import shutil
import stat
from collections.abc import Callable
from pathlib import Path

# uvicorn's own logger, so that messages show in the container log
log = logging.getLogger("uvicorn.error")

# What a file is after a write that failed, compared with what it was before.
CHANGED, UNCHANGED, UNKNOWN = "changed", "unchanged", "unknown"

# The system does not allow a new file beside the old one, or not in its place: no right to the
# folder, or to hand the file to its owner; a file that is a mount of its own; a file system
# without the feature.
_NOT_ALLOWED = {errno.EPERM, errno.EACCES, errno.EROFS, errno.EBUSY, errno.EXDEV,
                errno.ENOTSUP, errno.EOPNOTSUPP}

_BINARY = getattr(os, "O_BINARY", 0)  # without it, Windows writes other line ends

_CAUSES = {errno.ENOSPC: "full", errno.EDQUOT: "full", errno.EACCES: "permission",
           errno.EPERM: "permission", errno.EROFS: "read-only"}
# cause -> words for the manager log; then text and advice for the file, and for its backup
_WORDS = {
    "full": ("disk full",
             "The disk is full, so {file} could not be written.", "Free some space on the server",
             "No backup of {file} could be made, because the disk is full.", "Free some space on the server"),
    "permission": ("no permission",
                   "The app has no permission to write {file}.",
                   "Check the permissions of the file and its folder",
                   "No backup of {file} could be made, because the app has no permission to write in cfg-backups.",
                   "Check the permissions of cfg-backups"),
    "read-only": ("read-only",
                  "The folder with {file} is read-only.", "Make the folder writable",
                  "No backup of {file} could be made, because the folder cfg-backups is read-only.",
                  "Make the folder cfg-backups writable"),
    "other": ("disk error",
              "{file} could not be written. The container log has the reason.", "Fix the cause",
              "No backup of {file} could be made. The container log has the reason.", "Fix the cause"),
}


class WriteFailed(Exception):
    """The disk refused a file. The message is for the user and names only that file. It is not an
    OSError or a ValueError on purpose: both have other meanings where files are written.

    states      what each file is now, by the names given to write_files()
    unchanged   whether every file is certain to be as it was
    existed     whether the refused file was there before
    """

    def __init__(self, error: OSError, path: Path, backup: bool, existed: bool, states: dict[str, str]):
        self.words, text, advice, backup_text, backup_advice = _WORDS[_CAUSES.get(error.errno, "other")]
        self.advice = backup_advice if backup else advice
        self.states, self.existed = states, existed
        self.unchanged = all(state == UNCHANGED for state in states.values())
        self.version: str | None = None  # set by ConfigStore.save()
        super().__init__((backup_text if backup else text).format(file=path.name))


def write_files(changes: dict[str, tuple[Path, bytes]],
                backup: Callable[[str], Path] | None = None) -> dict[str, Path | None]:
    """Write all files or none: name -> (path, content). `backup` says for a name where the copy of
    its old file goes. Returns the backups made. Raises WriteFailed.

    Everything that needs space on the disk is done before the first file is replaced. The caller
    holds a lock, because the files beside the old ones have fixed names."""
    jobs = {name: _Job(path, content) for name, (path, content) in changes.items()}
    job, copying = None, False
    try:
        for name, job in jobs.items():
            job.look()
            if backup and job.old is not None:
                copying = True
                job.back_up(backup(name))
                copying = False
            job.prepare(keep=name != list(jobs)[-1])  # nothing can fail after the last one
        for job in jobs.values():
            job.put()
    except BaseException as e:
        states = {name: j.undo() for name, j in jobs.items()}
        if all(state == UNCHANGED for state in states.values()):
            for j in jobs.values():
                _remove(j.backup)  # the same as the live file, and each new try would add another
        if not isinstance(e, OSError):
            raise
        log.error("%s could not be written%s: %s", job.path, ", because its backup failed" if copying else "", e)
        raise WriteFailed(e, job.path, copying, job.existed, states) from e
    finally:
        for j in jobs.values():
            j.tidy()
    return {name: j.backup for name, j in jobs.items()}


class _Job:
    """One file on its way from `old` to `new`. `old` is None if there was no file."""

    def __init__(self, path: Path, new: bytes):
        self.path, self.new = path, new
        self.real = Path(os.path.realpath(path))  # replacing a link would leave its target as it was
        self.old: bytes | None = None
        self.existed = os.path.lexists(path)
        self.begun = False
        self.alone = True  # the file has no other name (hard link) that would keep the old content
        self.backup: Path | None = None
        self.beside = [self.real.with_name(self.real.name + end) for end in (".new.tmp", ".old.tmp")]
        self.ready: Path | None = None  # the first of them: the new content, if it can take over the name
        self.kept: Path | None = None  # the second: the old content, to take it back

    def look(self) -> None:
        """Read the old file. Refused like overwriting it would be, so that a file protected
        against writing stays protected in a folder that is not."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            fd = os.open(self.real, os.O_WRONLY)
        except FileNotFoundError:
            return
        try:
            self.alone = os.fstat(fd).st_nlink == 1
        finally:
            os.close(fd)
        self.old = self.real.read_bytes()

    def back_up(self, dest: Path) -> None:
        """A copy with the date of the old file. It gets its name when it is complete."""
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(self.path.name + ".tmp")
        try:
            _create(tmp, self.old, 0o600)
            shutil.copystat(self.real, tmp)
            os.replace(tmp, dest)
        except BaseException:
            _remove(tmp)
            raise
        self.backup = dest

    def prepare(self, keep: bool) -> None:
        """Put the new content on the disk, and with `keep` a second copy of the old one."""
        if self.alone:
            self.ready = self._make(self.beside[0], self.new)
        if keep and self.ready and self.old is not None:
            self.kept = self._make(self.beside[1], self.old)

    def _make(self, tmp: Path, content: bytes) -> Path | None:
        """A file beside the real one that the same users can use in the same way, or None if the
        app may not make one."""
        try:
            # Until it has the rights of the old file, only the app may read it: it can hold passwords.
            _create(tmp, content, 0o666 if self.old is None else 0o600)
            if self.old is None:
                return tmp
            st = os.stat(self.real)
            if (st.st_uid, st.st_gid) != (os.stat(tmp).st_uid, os.stat(tmp).st_gid):
                os.chown(tmp, st.st_uid, st.st_gid)
            shutil.copystat(self.real, tmp)
            if content is self.new:
                os.utime(tmp)  # the time of this save
            if _access(tmp) == _access(self.real):  # copystat() leaves out what it cannot copy
                return tmp
        except OSError as e:
            if self.old is None or e.errno not in _NOT_ALLOWED:
                raise
        _remove(tmp)
        return None

    def put(self) -> None:
        self.begun = True
        if self.ready:
            try:
                os.replace(self.ready, self.real)
                return
            except OSError as e:
                if self.old is None or e.errno not in _NOT_ALLOWED:
                    raise
            self.tidy()  # frees the space for the other way
        _overwrite(self.real, self.new)

    def state(self) -> str:
        try:
            now = self.real.read_bytes()
        except FileNotFoundError:
            now = None
        except OSError:
            return UNKNOWN
        return UNCHANGED if now == self.old else CHANGED if now == self.new else UNKNOWN

    def undo(self) -> str:
        """Take put() back if it left a trace. Returns what the file is now, from reading it."""
        if not self.begun or self.state() == UNCHANGED:
            return UNCHANGED
        try:
            if self.old is None:
                self.real.unlink()
            elif self.kept:
                os.replace(self.kept, self.real)
            else:
                _overwrite(self.real, self.old)
        except OSError as e:
            log.error("The old content of %s could not be put back: %s", self.path, e)
            # Read back as before, but the disk has not confirmed it.
            return UNKNOWN if self.state() == UNCHANGED else self.state()
        return self.state()

    def tidy(self) -> None:
        """Remove both files beside the real one, also those that a stopped app left behind."""
        for tmp in self.beside:
            _remove(tmp)
        self.ready = self.kept = None


def _access(path: Path) -> tuple:
    """Who may use a file: owner, group, permissions and, on Linux, its attributes with the ACL."""
    st = os.stat(path)
    attributes = {}
    if hasattr(os, "listxattr"):
        with contextlib.suppress(OSError):  # a file system without attributes
            attributes = {name: os.getxattr(path, name) for name in os.listxattr(path)}
    return st.st_uid, st.st_gid, stat.S_IMODE(st.st_mode), attributes


def _create(path: Path, content: bytes, mode: int) -> None:
    """A new file, on the disk when this returns. One left by a stopped app is replaced."""
    path.unlink(missing_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | _BINARY, mode)
    try:
        _write_at(fd, content, 0)
    finally:
        os.close(fd)


def _overwrite(path: Path, content: bytes) -> None:
    """Replace the content of a file in place. What goes beyond its present end is written first:
    if there is no room for it, cutting it off again leaves the file as it was."""
    fd = os.open(path, os.O_WRONLY | _BINARY)
    try:
        size = os.fstat(fd).st_size
        if len(content) > size:
            try:
                _write_at(fd, content[size:], size)
            except OSError:
                os.ftruncate(fd, size)
                raise
        _write_at(fd, content[:size], 0)
        os.ftruncate(fd, len(content))
        os.fsync(fd)
    finally:
        os.close(fd)


def _write_at(fd: int, content: bytes, at: int) -> None:
    """Write all of it and wait until it is on the disk: some disks report only then that they
    are full, and a file must not take over a name before its content is safe."""
    while content:
        if hasattr(os, "pwrite"):
            done = os.pwrite(fd, content, at)
        else:  # Windows
            os.lseek(fd, at, os.SEEK_SET)
            done = os.write(fd, content)
        content, at = content[done:], at + done
    os.fsync(fd)


def _remove(path: Path | None) -> None:
    if path:
        with contextlib.suppress(OSError):
            path.unlink()
```

```markdown file=CLAUDE.md
<<<<<<<
| `app/config_compare.py` | Compares what a tab loaded, the file and what the tab saves, so that a save cannot undo a newer change |
=======
| `app/safe_files.py` | Replaces files as a whole, all or none, and tells why the disk refused one. Used for config files, their backups and presets |
| `app/config_compare.py` | Compares what a tab loaded, the file and what the tab saves, so that a save cannot undo a newer change |
>>>>>>>
```

```markdown file=README.md
<<<<<<<
  - A timestamped **backup** is kept in `cfg-backups/` before every save.
=======
  - A timestamped **backup** is kept in `cfg-backups/` before every save.
  - A save that the disk refuses, for example because it is **full**, leaves the old file as it
    was, and applying a preset changes all its files or none. The page says which file and why.
>>>>>>>
```

### 5.2 `app/config_store.py`

```python file=app/config_store.py
<<<<<<<
import json
import shutil
import threading
=======
import json
import threading
>>>>>>>
<<<<<<<
from .config_rules import MAX_DEPTH, ConfigProblems, check_file, problem, too_deep, true_false
=======
from .config_rules import MAX_DEPTH, ConfigProblems, check_file, problem, too_deep, true_false
from .safe_files import WriteFailed, write_files
>>>>>>>
<<<<<<<
        # routes run in threads. Reentrant, because write_many() and save() call write().
=======
        # routes run in threads. Reentrant, because save() calls write().
>>>>>>>
<<<<<<<
    def _backup(self, name: str) -> Path | None:
        p = self.path_for(name)
        if not p.is_file():
            return None
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        dest, n = self.backup_dir / f"{p.stem}.{stamp}{p.suffix}", 1
=======
    def _backup(self, name: str) -> Path:
        """Where the next backup of a file goes. write_files() makes it."""
        p = self.path_for(name)
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        dest, n = self.backup_dir / f"{p.stem}.{stamp}{p.suffix}", 1
>>>>>>>
<<<<<<<
            dest = self.backup_dir / f"{p.stem}.{stamp}_{n:02}{p.suffix}"  # "_" sorts after "."
        shutil.copy2(p, dest)
        return dest
=======
            dest = self.backup_dir / f"{p.stem}.{stamp}_{n:02}{p.suffix}"  # "_" sorts after "."
        return dest
>>>>>>>
<<<<<<<
        """Check and write one config file as UTF-16LE with BOM. Raises ConfigProblems."""
        if name not in CONFIG_FILES:
=======
        """Check and write one config file as UTF-16LE with BOM. Raises ConfigProblems, or
        WriteFailed when the disk refuses it."""
        content = self._content(name, data)
        with self.lock:
            kept = write_files({name: (self.path_for(name), content)}, self._backup if backup else None)[name]
        return {"written": str(self.path_for(name)), "bytes": len(content), "backup": str(kept) if kept else None}

    def _content(self, name: str, data: dict[str, Any]) -> bytes:
        """The settings, checked, as they go into the file."""
        if name not in CONFIG_FILES:
>>>>>>>
<<<<<<<
        p = self.path_for(name)
        data = true_false(name, data)
        payload = "\ufeff" + json.dumps(data, indent=2, ensure_ascii=False)
        with self.lock:
            backup_path = self._backup(name) if backup else None
            self.cfg_dir.mkdir(parents=True, exist_ok=True)
            p.write_bytes(payload.encode("utf-16-le"))
            size = p.stat().st_size
        return {"written": str(p), "bytes": size, "backup": str(backup_path) if backup_path else None}
=======
        return ("\ufeff" + json.dumps(true_false(name, data), indent=2, ensure_ascii=False)).encode("utf-16-le")
>>>>>>>
<<<<<<<
        differs from `data`, also only as 1 differs from true: the tab then loads it again.
        """
=======
        differs from `data`, also only as 1 differs from true: the tab then loads it again.

        WriteFailed has the version of the file too if the disk refused the old content as well.
        With it the tab can save again without being told that somebody else changed the file. Not
        after a choice: then there were newer settings, and the next save must ask again.
        """
>>>>>>>
<<<<<<<
            result = self.write(name, data)
            written, version = self.read_with_version(name)
=======
            try:
                result = self.write(name, data)
            except WriteFailed as e:
                if not e.unchanged and not choice:
                    with contextlib.suppress(ValueError):  # it cannot even be read
                        e.version = self._live(name).version
                raise
            written, version = self.read_with_version(name)
>>>>>>>
<<<<<<<
        """Check every section, then write them all. Raises ConfigProblems before
        writing anything. A disk error during the writes can still stop partway."""
=======
        """Check every section, then write all of them or none. Raises ConfigProblems, or
        WriteFailed, whose states say if some could not be taken back."""
>>>>>>>
<<<<<<<
        with self.lock:
            for name, data in changes.items():
                self.write(name, data)
=======
        contents = {name: (self.path_for(name), self._content(name, data)) for name, data in changes.items()}
        with self.lock:
            write_files(contents, self._backup)
>>>>>>>
<<<<<<<
from __future__ import annotations

import datetime as dt
=======
from __future__ import annotations

import contextlib
import datetime as dt
>>>>>>>
```

### 5.3 `app/preset_store.py`

```python file=app/preset_store.py
<<<<<<<
import re
from pathlib import Path
=======
import re
import threading
from pathlib import Path
>>>>>>>
<<<<<<<
from .preset_transfer import PORTABLE_SECTIONS, race_configs
=======
from .preset_transfer import PORTABLE_SECTIONS, race_configs
from .safe_files import write_files
>>>>>>>
<<<<<<<
        self.dir = Path(data_dir) / "presets"

=======
        self.dir = Path(data_dir) / "presets"
        self._lock = threading.Lock()  # held while a preset is written: write_files() needs it

>>>>>>>
<<<<<<<
    def save(self, preset: dict[str, Any]) -> dict[str, Any]:
=======
    def save(self, preset: dict[str, Any]) -> dict[str, Any]:
        """Raises ValueError for a preset that is not valid, WriteFailed when the disk refuses it."""
>>>>>>>
<<<<<<<
        self.dir.mkdir(parents=True, exist_ok=True)
        p = self._path(name)
=======
        p = self._path(name)
>>>>>>>
<<<<<<<
        p.write_bytes(payload.encode("utf-16-le"))
        return {"saved": str(p)}
=======
        with self._lock:
            write_files({name: (p, payload.encode("utf-16-le"))})
        return {"saved": str(p)}
>>>>>>>
```

### 5.4 `app/main.py`

```python file=app/main.py
<<<<<<<
import logging
import os
from collections.abc import Callable, Iterator
=======
import logging
import os
import re
from collections.abc import Callable, Iterator
>>>>>>>
<<<<<<<
    build_export, clean_text, parse_import,
)
=======
    build_export, clean_text, parse_import,
)
from .safe_files import CHANGED, UNKNOWN, WriteFailed
>>>>>>>
<<<<<<<
def _user(request: Request) -> str:
=======
def _disk_refused(e: WriteFailed, message: str = "", **more: Any) -> HTTPException:
    """The answer when the disk refused a file. 422 only if every file is certain to be as before:
    the page then keeps all edits, also a page from before this answer existed. The reason is in
    the container log. The answer has file names, but no paths and no settings."""
    return HTTPException(422 if e.unchanged else 500, {"message": message or str(e), "disk": {
        "unchanged": e.unchanged, "existed": e.existed, "advice": e.advice, **more}})


def _user(request: Request) -> str:
>>>>>>>
<<<<<<<
        raise _refused(e, "Nothing was saved. Fix these settings and save again.") from e
=======
        raise _refused(e, "Nothing was saved. Fix these settings and save again.") from e
    except WriteFailed as e:
        activity.record("could not save config", detail=f"{name} ({e.words})", user=_user(request))
        raise _disk_refused(e, version=e.version) from e
>>>>>>>
<<<<<<<
def _import_preset(file: UploadFile, name: str, label: str, overwrite: bool, *, save: bool) -> dict:
    """Check an uploaded portable file and its name, and store it as a preset if `save` is set.
    One function for both, so that the import accepts whatever the check accepted."""
=======
def _store_preset(preset: dict[str, Any], user: str) -> dict[str, Any]:
    try:
        return presets.save(preset)
    except WriteFailed as e:
        activity.record("could not save preset", detail=f"{slugify(preset['name'])} ({e.words})", user=user)
        raise _disk_refused(e) from e


def _import_preset(file: UploadFile, name: str, label: str, overwrite: bool, *, save_as: str | None) -> dict:
    """Check an uploaded portable file and its name, and store it as a preset for the user
    `save_as`, if given. One function for both, so that the import accepts whatever the check accepted."""
>>>>>>>
<<<<<<<
        if save:
            presets.save({"name": name, "label": label, "configs": configs})
=======
        if save_as:
            _store_preset({"name": name, "label": label, "configs": configs}, save_as)
>>>>>>>
<<<<<<<
    return _import_preset(file, name, label, overwrite, save=False)
=======
    return _import_preset(file, name, label, overwrite, save_as=None)
>>>>>>>
<<<<<<<
    result = _import_preset(file, name, label, overwrite, save=True)
=======
    result = _import_preset(file, name, label, overwrite, save_as=_user(request))
>>>>>>>
<<<<<<<
        result = presets.save({"name": name, "label": label, "configs": body.configs})
=======
        result = _store_preset({"name": name, "label": label, "configs": body.configs}, _user(request))
>>>>>>>
<<<<<<<
        store.write_many(merged)
    applied = list(merged)
=======
        try:
            store.write_many(merged)
        except WriteFailed as e:
            raise _apply_failed(e, preset.get("name") or name, _user(request)) from e
    applied = list(merged)
>>>>>>>
<<<<<<<
@app.post("/api/presets/{name}/apply")
=======
def _apply_failed(e: WriteFailed, title: Any, user: str) -> HTTPException:
    if e.unchanged:
        activity.record("could not apply preset", detail=f"{title} ({e.words}, nothing changed)", user=user)
        return _disk_refused(e)
    listed = [f"{word}: {', '.join(found)}" for word, state in (("changed", CHANGED), ("not known", UNKNOWN))
              if (found := [section for section, s in e.states.items() if s == state])]
    activity.record("partly applied preset", detail=f"{title} ({', '.join([e.words, *listed])})", user=user)
    # Goes into the first sentence. The full stop in "event.json" is not the end of one.
    message = re.sub(r"\.(?= |$)", ", and not all old files could be put back.", str(e), count=1)
    return _disk_refused(e, message, sections=e.states)


@app.post("/api/presets/{name}/apply")
>>>>>>>
```

### 5.5 Traps

- `WriteFailed` must not be an `OSError` or a `ValueError`: `_write_config()` and the preset routes give both another meaning.
- `ConfigStore._backup()` keeps its name and is called inside the lock. It now only picks the name; tests slow it down to provoke collisions.
- After the last rename nothing may raise. That is why `write()` takes the size from the content and no longer from the file.
- The README describes local development in PowerShell. Python on Windows has no `os.pwrite`, and `os.open()` changes line ends there without `O_BINARY`. Both are handled in `safe_files.py`; the image does not need it.
- `copystat()` also copies the date. The new file must get its own again, or every save would look as old as the first.

## 6. Frontend

### 6.1 `app/static/app.js`

```js file=app/static/app.js
<<<<<<<
/* Turn an error answer into an Error. A detail object carries a problem list, an unreadable file,
   or what was changed in the file since it was loaded. */
=======
/* Turn an error answer into an Error. A detail object carries a problem list, an unreadable file,
   what was changed in the file since it was loaded, or what a failed write left behind: `disk` with
   unchanged, existed, advice and, after a failed save or apply, version or sections. */
>>>>>>>
<<<<<<<
  err.changed = obj?.changed || null;
=======
  err.changed = obj?.changed || null;
  err.disk = obj?.disk || null;
>>>>>>>
<<<<<<<
/* Select one line (from 1) of a textarea and scroll to it. The textarea must be visible. */
=======
/* Modal dialog after a save that the disk refused, one paragraph per text. `back` is the button that
   started it: it was disabled or locked meanwhile, so the browser cannot return the focus by itself. */
function showDiskError(title, texts, back) {
  // detail > 1: the second click of a double click on that button.
  const closeBtn = el("button", { type: "button", class: "primary", onclick: (ev) => { if (!(ev.detail > 1)) dialog.close(); } }, "Close");
  const dialog = el("dialog", { class: "import-dialog", "aria-labelledby": "disk-error-title", "aria-describedby": "disk-error-text" },
    el("h2", { id: "disk-error-title" }, title),
    ...texts.map((text, i) => el("p", i ? {} : { id: "disk-error-text" }, text)),
    el("div", { class: "dialog-actions" }, closeBtn));
  dialog.addEventListener("close", () => { dialog.remove(); back.focus({ preventScroll: true }); });
  document.body.appendChild(dialog);
  dialog.showModal();
  closeBtn.focus();
}

/* Select one line (from 1) of a textarea and scroll to it. The textarea must be visible. */
>>>>>>>
<<<<<<<
  const saveFailed = (e, inJson) => {
    if (e.problems) {
=======
  const saveFailed = (e, inJson) => {
    const kept = inJson ? "Your text is still in the editor." : "Your changes are still in the form.";
    if (e.disk) {
      state.textContent = "⚠ not saved";
      if (e.disk.version) version = e.disk.version; // the file as this save left it: nobody else changed it
      showDiskError(...(e.disk.unchanged
        ? ["Not saved", [`${e.message} Nothing was saved${e.disk.existed ? ", and the old file is unchanged" : ""}.`,
          `${kept} ${e.disk.advice}, then save again.`]]
        : ["Save failed", [`${e.message} The old file could not be put back and may be damaged.`,
          `${kept} Keep this tab open. ${e.disk.advice}, then save again. A copy of the old file is in cfg-backups.`]]), saveBtn);
    } else if (e.problems) {
>>>>>>>
<<<<<<<
      showProblems("Not saved", e,
        inJson ? "Your text is still in the editor." : "Your changes are still in the form.", configLabel);
=======
      showProblems("Not saved", e, kept, configLabel);
>>>>>>>
```

### 6.2 `app/static/presets.js`

```js file=app/static/presets.js
<<<<<<<
      if (e.problems) showProblems("Preset not saved", e, "Open the tabs named to fix them.");
=======
      if (e.problems) showProblems("Preset not saved", e, "Open the tabs named to fix them.");
      else if (e.disk?.unchanged) {
        showDiskError("Preset not saved", [
          `${e.message} Nothing was saved${e.disk.existed ? ", and the old preset is unchanged" : ""}.`,
          `${e.disk.advice}, then save again.`], saveBtn);
      }
>>>>>>>
<<<<<<<
    actions.appendChild(el("button", { class: "small primary", onclick: () => applyPreset(p) }, "Apply"));
=======
    actions.appendChild(el("button", { class: "small primary", onclick: (ev) => applyPreset(p, ev.target) }, "Apply"));
>>>>>>>
<<<<<<<
/* Apply on a preset's card. */
function applyPreset(p) {
  const dialog = el("dialog", { class: "import-dialog", "aria-labelledby": "import-title" });
  guardDialog(dialog, () => dialog.remove());
=======
/* Apply on a preset's card. `button` gets the focus afterwards: not every browser gives it to a
   button that is clicked, and then the dialog cannot return it. */
function applyPreset(p, button) {
  const dialog = el("dialog", { class: "import-dialog", "aria-labelledby": "import-title" });
  guardDialog(dialog, () => { dialog.remove(); button?.focus({ preventScroll: true }); });
>>>>>>>
<<<<<<<
      ...(result.err?.problems ? [problemList(result.err.problems, result.err.count)] : []),
=======
      ...(result.err?.problems ? [problemList(result.err.problems, result.err.count)] : []),
      ...(result.more || []),
>>>>>>>
<<<<<<<
   { done: message }, { notSaved: error }, or { title, text, err } to show in the dialog. */
=======
   { done: message }, { notSaved: error }, or { title, text, err, more } to show in the dialog, where
   `more` are elements below the text. */
>>>>>>>
<<<<<<<
    // Every answer below 500 is given before the first file is written, so the tabs keep their edits.
    if (e.status < 500) {
      return { title: "Preset not applied", err: e,
=======
    // Every answer below 500 means that no file changed, so the tabs keep their edits.
    if (e.status < 500) {
      const unsaved = unsavedTabs();
      return { title: "Preset not applied", err: e,
        more: e.disk ? [el("p", {}, `${job.save ? "The preset is in your list. " : ""}${e.disk.advice}, then apply ${job.save ? "it there" : "the preset again"}.`
          + (unsaved.length ? ` Your unsaved changes in ${unsaved.join(", ")} are still there.` : ""))] : [],
>>>>>>>
<<<<<<<
    // Anything else, such as a disk error or a lost connection, can come after some or all of the
    // files were written. An open tab must not save its old values over them.
    reloadConfigTabs();
=======
    // After anything else, such as a lost connection, some or all of the files can be new. An open
    // tab must not save its old values over them.
    reloadConfigTabs();
    const found = e.disk?.sections;
    if (found) {
      const says = { changed: "has the preset's settings", unchanged: "not changed" };
      return { title: "Preset only partly applied",
        text: `${job.save ? "The preset was imported, but only partly applied. " : ""}${e.message} The server was not restarted.`,
        more: [
          el("ul", { class: "problem-list" }, ...CONFIG_TABS.filter((t) => t.file in found).map((t) =>
            el("li", {}, `${sectionLabel(t.file)}: ${says[found[t.file]] || "not known. Check it in its tab."}`))),
          el("p", { class: "dialog-warning" }, "⚠ Do not restart the server yet. It would start with a mix of old and new settings."),
          el("p", {}, `${e.disk.advice}, then apply the preset again. The old files are in cfg-backups.`)] };
    }
>>>>>>>
<<<<<<<
          const refused = e.status < 500;
          failed(e, refused ? " Nothing was saved or applied."
=======
          const refused = e.status < 500;
          failed(e, refused && e.disk ? ` Nothing was saved or applied, and the server was not restarted. ${e.disk.advice}, then import again.`
            : refused ? " Nothing was saved or applied."
>>>>>>>
```

### 6.3 Texts

| Outcome | Title | Where the text is built |
| --- | --- | --- |
| Save fails | Not saved, or Save failed | `saveFailed()`, also after an answer in the dialog about newer settings, which has closed by then |
| Apply or import with apply fails, nothing changed | Preset not applied | `usePreset()`, the branch below 500. The tabs are not reloaded |
| Partly applied | Preset only partly applied | `usePreset()`. The tabs are reloaded. The list has the order and names of the tabs, with "Race Options" for `settings`, as everywhere in Presets |
| Preset save fails | Preset not saved | `loadPresets()`. If it is not certain: the toast "Save failed: …", as today |
| Import fails at saving | The import form | `back()` in `openImportDialog()` |

**Traps:**

- Save Current Race Settings as Preset is disabled while it works, so the browser forgets its focus. `showDiskError()` gives it back itself when the dialog closes.
- The page's `version` may change only after a failed save that says so, never after a certain one: there the file still has the old version.

No change to `styles.css`: the classes exist, and the phone layout already makes the only button full width and 44px high.

## 7. What the tests must prove

### 7.1 How to make a disk fail

- **Python tests:** replace `os.pwrite` (writing), `os.fsync`, `os.replace` (taking over the name) or `os.chown` through `mock.patch("app.safe_files.os.…")`, raising `OSError(errno.ENOSPC, …)` for chosen files. A full disk is most real when `pwrite` first writes a part and returns its length, and raises on the next call. Restrict a mock of `replace` by its target, or it also hits backups. To make the restore fail, refuse sources that end in `.old.tmp`.
- **Running test copy:** `chmod 444` on a file (certain failure, "no permission"), `chmod 555` on `cfg-backups` (backup), `chmod 555` on `cfg` (in place, works). These need no mock, but do nothing for root.
- **Page:** `qa_page.js` with `fetch` replaced for one address, for the answers with 500.

### 7.2 Behaviours

| # | Behaviour |
| --- | --- |
| B1 | An apply of three sections refused at the first, the middle and the last file, while writing and while replacing, for each cause, also with one of the files missing before: every live file has the same bytes, owner, group and permissions, a missing one is still missing, `cfg`, `cfg-backups` and `presets` hold no other files than before. 422, `unchanged: true` |
| B2 | The same for a single save through both addresses, and for a preset saved over another one; that one can still be applied |
| B3 | The restore fails: 500, and each section is `changed`, `unchanged` or `unknown` as its file really is. The backups are still there |
| B4 | The first sentence and the advice for each of the four causes, for the file and for its backup, `EDQUOT` like `ENOSPC` and `EPERM` like `EACCES`. The full path and reason are in the container log, not in the answer. No value of a setting is in either |
| B5 | A reader in a loop during many saves and applies only sees whole contents, old or new |
| B6 | Stopped by force (`SIGKILL`) in a loop of writes: files and backups are whole, and the preset list shows no extra entry. Then, not left to chance, put `x.json.new.tmp` and `x.json.old.tmp` there by hand, each alone and both together: they are gone after (a) a single save, (b) an apply with `x` as the first, a middle and the last file, (c) a save of `x` with a hard link, (d) a save refused because `x` is read-only, (e) an apply refused at an earlier file. The same for `.new.tmp` of a preset. `cfg-backups/x.json.tmp` is gone after the next save that works |
| B7 | A save keeps owner, group and permissions (`600`, `640`, `664`, `666`), and gives the file a new date. A new file has what `open()` gives it under the same umask. The backup has the date of the old file |
| B8 | Symbolic link to a file and to `cfg`: the link stays, the target is written. Hard link: both names show the new content |
| B9 | A rename refused with `EBUSY`, `EPERM` or `EXDEV`, and an owner that cannot be set: saved in place, same inode. Then a full disk in place: the file is as before. Then a later file of the same apply refused: put back |
| B10 | In place, writing and writing back both fail: 500 with `version`. A save with that version works, one with the old version gets 409. After Save Anyway `version` is `null` |
| B11 | A read-only file is refused and unchanged, in a writable folder |
| B12 | After a certain failure the same save works once the cause is gone, with 200 and not 409 |
| B13 | The manager log has exactly the lines of UX 5.5, one for each failure. If a section is not known: `partly applied preset — name (disk full, changed: event, not known: bop)`. If the log cannot be written, the answer is the same |
| B14 | Page, config tab: titles, texts, "⚠ not saved", edits and view kept, no toast; for Form, Advanced JSON, repair and a missing file; for Save, Save Anyway and Save Unconflicted Changes |
| B15 | Page, presets: every row of UX 5.3. Edits in two tabs survive a certain failure and can be saved; after a partial one the tabs reload. No request to `/api/docker`. The import form keeps its file, the two fields their text |
| B16 | A 500 without `disk`, a 502 with an HTML page and a lost answer still give today's texts |
| B17 | Browser: focus on Close, then on Save, Save Current Race Settings as Preset or Apply; Enter, Space and Escape; a double click on Save; 320px and 760px with a preset name of 64 letters |

**Limits:** an apply with one section, which has no copy to restore from. An apply without sections: 200 and nothing written. New content shorter than, as long as and longer than the old, in place.

**On Linux only, as in the pipeline:** a file with an extended attribute (`os.setxattr`, `user.test`) keeps it. macOS has no such functions in Python, so skip it there.

### 7.3 Older checks

The Python tests and all older plans pass unchanged on the prototype. One text is no longer true: [config-validation-test-plan.md](config-validation-test-plan.md), in the list of what it does not cover, says that the writes of one apply are not atomic. It should point to the new plan. The "Trap" about the status in [apply-dialog-design.md](apply-dialog-design.md), "Do not add a refusal after that call", now reads: only one that is certain that no file changed.

### 7.4 Only a real server can show

Not tried, because no Linux container was at hand. The first row is how most people run the app, so it should be tried before a release, on a test server:

| Case | Expected |
| --- | --- |
| The official image as root, files owned by another user | Owner, group and permissions unchanged after a save and an apply. The game server starts with the new settings |
| The data folder through `/mnt/user` instead of `/mnt/cache`, also with the share spread over several disks | The same. The new content is there when read again, and only one disk holds the file |
| `event.json` mounted into the container on its own | Saved in place |
| `cfg` mounted read-only | "The folder with event.json is read-only." Nothing changed |
| A save on an array with parity | No delay that one notices |

### 7.5 Requirements

| UX | Delivered by | Proved by |
| --- | --- | --- |
| UX-1 | 4.1; the exception in 4.2 | B2, B9, B10 |
| UX-2 | 4.1 | B1 |
| UX-3 | 4.1 step 3, 4.3, `_apply_failed()` | B3, B15 |
| UX-4 | 4.1, 4.4; the exception in 4.2 | B5, B6 |
| UX-5 | 4.1 step 3, 4.3 | B1, B3, B16 |
| UX-6 | `_CAUSES` and `_WORDS` in 5.1 | B4 |
| UX-7 | `WriteFailed`, `_disk_refused()` | B4 |
| UX-8 | 4.3 `version`, `saveFailed()` | B10, B12, B14 |
| UX-9 | `usePreset()` | B15 |
| UX-10 | `usePreset()` returns before the restart, as today | B15 |
| UX-11 | 4.1 step 4, 4.5 | B1, B6 |
| UX-12 | `_make()` in 5.1 | B7; 7.4 |
| UX-13 | `write_files()`, 5.4 | B4, B13 |
| UX-14 | 5.3 | B2, B4, B6 |
| UX-15 | `showDiskError()`, the existing dialog of an apply | B17 |

| Existing behaviour | At risk? Why it still holds |
| --- | --- |
| R1 | Slightly, by two fsyncs (4.4). The page's path after a good save is unchanged |
| R2 | No. Same answer; only the time in 4.4 |
| R3 | No. Checks come before `write_files()` |
| R4 | No. `write_many()` checks all, `presets_apply()` merges as before |
| R5 | Yes, the new answers had to fit it: 4.3 |
| R6 | No. Both failure branches return before the restart |
| R7 | No. The lock is held as before, from the comparison to the last rename and through a restore |
| R8 | No. Readers in the app wait for the lock, and others see whole files |
| R9 | Yes, `_backup()` was rewritten. Same names, date copied, one for each success: B7 |
| R10 | No. The same bytes as today go through `_content()` |
| R11 | **Yes**, a rename alone would lose the owner. Copied, compared, else in place: B7, B9, 7.4 |
| R12 | **Yes.** Every refusal leads to writing in place: B8, B9. One limit from UX section 8: more free space is needed for a moment, about twice the new file, in an apply also the old ones |
| R13 | **Yes**, a rename ignores the file's own protection. The test opening comes first: B11 |
| R14 | No. Repair and missing files go through the same `save()` |
| R15 | No. `true_false()` and `without_old_names()` are called as before |
| R16 | No. Success lines are unchanged; refused values still write none |
| R17 | No. The import check does not save |
| R18 | No. `created_at` is read from the old file before the write |

## 8. Existing issues nearby

- #110, the manager log: `write_files()` would suit its shortening, with a lock around it. Not done here.
- If a live file cannot be *read* during an apply, the answer is still "HTTP 500" and "Some settings may already have changed", although nothing was written. The UX covers refused writes only.
- A successful save answers with full paths (`written`, `backup`, `saved`). UX-7 is about failures.

## 9. Definition of done

- The behaviours in 7.2 are in place and proved, older tests pass, README and the map in `CLAUDE.md` updated (both are in 5.1).
- Nothing in R1 to R18 has changed. No new dependency, no new version number.
- 7.4 is tried on a test server, or the release notes say that it was not.
