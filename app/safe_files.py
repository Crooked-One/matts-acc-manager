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
        """Put the new content on the disk, and with `keep` a second copy of the old one. A copy and
        not a hard link, which would need no space: some file systems have none, nor do Unraid's
        user shares when they are turned off there."""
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
    if there is no room for it, cutting it off again leaves the file as it was.

    The rest goes over space that the file already has, so a full disk cannot refuse it. Not so on
    btrfs or ZFS, which never overwrite: there it can fail partway, and so can putting the old
    content back. The file is then damaged."""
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
