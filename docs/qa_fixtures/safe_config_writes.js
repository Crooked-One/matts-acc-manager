/* Helpers for docs/safe-config-writes-test-plan.md. The checks put this file behind that of the
   apply dialog and in front of their own code:
   cat docs/qa_fixtures/apply_dialog.js docs/qa_fixtures/safe_config_writes.js - <<'JS' | node docs/qa_page.js */

/* First sentences and advice (section 5.1 of the UX). */
const DENIED = (file) => `The app has no permission to write ${file}.`, RIGHTS = "Check the permissions of the file and its folder";
const FULL = (file) => `The disk is full, so ${file} could not be written.`, SPACE = "Free some space on the server";
const NO_BACKUP = (file) => `No backup of ${file} could be made, because the app has no permission to write in cfg-backups.`;
const BACKUP_RIGHTS = "Check the permissions of cfg-backups";

/* ---- the page ---- */
const beside = (tab) => body(tab).querySelector(".save-bar .muted")?.textContent ?? "no Save";
const area = (tab) => body(tab).querySelector("textarea.editor");
const inText = (tab) => !area(tab).parentNode.classList.contains("hidden");
const focus = () => document.activeElement?.textContent ?? "nothing";
/* The open dialog: title, paragraphs and buttons. */
const shows = () => [title(), says(), choices()];
const press = async (tab) => { toast(""); body(tab).querySelector(".save-bar button").click(); await done(); };
/* Restarts, and applies, that the page asked for since `from`. */
const asked = (from, what) => requests.slice(from).filter((r) => r.startsWith("POST") && r.endsWith(what)).length;

/* ---- a disk that refuses ---- */
const protect = (...files) => { for (const f of files) chmod(f, 0o444); };
const closed = (...folders) => { for (const f of folders) chmod(f, 0o555); };
/* Everything can be written again. */
function unlock() {
  for (const f of ["cfg", "cfg-backups", "presets"]) try { chmod(f, 0o755); } catch { /* not there */ }
  for (const f of [...SECTIONS.map((s) => `cfg/${s}.json`), "presets/source.json"]) try { chmod(f, 0o644); } catch { /* not there */ }
}
const clear = async () => { unlock(); await tidy(); };
/* An answer about the disk, as section 4.3 of the design describes it. */
const refusal = (status, message, disk) => reply(status, { detail: { message, disk: { existed: true, ...disk } } });
/* The page gets the answer of `how` to requests of this method and path. The server does not see them. */
const answer = (method, path, how) => { fetch = async (to, opts = {}) => (to === path && opts.method === method ? how() : realFetch(to, opts)); };
