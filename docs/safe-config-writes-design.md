# When the disk refuses a save: technical design

Status: approved by the user on 2026-12-24. Written against commit `a5087db` on 2026-12-24. Covers [#23](https://github.com/Crooked-One/matts-acc-manager/issues/23), widened to every save of a config tab and to preset files.

Specification: [safe-config-writes-ux.md](safe-config-writes-ux.md), approved. "UX 5.2" means its section 5.2; UX-1 to UX-15 and R1 to R18 are its requirements and its list of what must not change. Test plan: `safe-config-writes-test-plan.md`, written after approval.

Built, and shortened afterwards to what the code does not say. The sections keep their numbers. The rest, with the code and the behaviours B1 to B17 (7.2) that the tests name, is in git: `git show 0b83eee:docs/safe-config-writes-design.md`.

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

The folder is not flushed. After a power failure within seconds of "Saved ✓" the old file can be back, whole. Today nothing is flushed at all.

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

## 7. Tests

### 7.4 Only a real server can show

Not tried, because no Linux container was at hand. The first row is how most people run the app, so it should be tried before a release, on a test server:

| Case | Expected |
| --- | --- |
| The official image as root, files owned by another user | Owner, group and permissions unchanged after a save and an apply. The game server starts with the new settings |
| The data folder through `/mnt/user` instead of `/mnt/cache`, also with the share spread over several disks | The same. The new content is there when read again, and only one disk holds the file |
| `event.json` mounted into the container on its own | Saved in place |
| `cfg` mounted read-only | "The folder with event.json is read-only." Nothing changed |
| A save on an array with parity | No delay that one notices |

## 8. Existing issues nearby

- #110, the manager log: `write_files()` would suit its shortening, with a lock around it. Not done here.
- If a live file cannot be *read* during an apply, the answer is still "HTTP 500" and "Some settings may already have changed", although nothing was written. The UX covers refused writes only.
- A successful save answers with full paths (`written`, `backup`, `saved`). UX-7 is about failures.
