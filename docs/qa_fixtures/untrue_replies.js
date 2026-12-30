/* Helpers for docs/untrue-replies-test-plan.md. The checks put this file behind that of the stale
   save (group A) or of the apply dialog (all other groups), and in front of their own code:
   cat docs/qa_fixtures/apply_dialog.js docs/qa_fixtures/untrue_replies.js - <<'JS' | node docs/qa_page.js
   Nothing here stops the script when the app has no such dialog: the checks then fail one by one. */

/* What the app must say (sections 3 and 5.2 of the UX): the title, then all paragraphs as one text. */
const REASON = "The server's reply could not be read";
const unknown = (what) => `${REASON}, so it is not known whether ${what}.`;
const LOOK = "Check the server status on the Dashboard before you try again.";
const MESSAGE = {
  save: (file, inText = false) => ["Save not confirmed", `${unknown(`${file}.json was saved`)} `
    + (inText ? "Your text is still in the editor. Select Save again to be sure. If it was already saved, this does no harm. "
      : "Your changes are still in the form. Select Save again to be sure. If they were already saved, this does no harm. ")
    + "If this message comes back, check the connection to the server, for example a proxy."],
  // `kept`: the page still shows the fields that the user typed in.
  preset: (name, kept = true) => ["Preset save not confirmed", `${unknown(`the preset “${name}” was saved`)} Look for it under Saved presets, and at the time it was updated, before you save again.${kept ? " What you typed is still there." : ""}`],
  remove: (name) => ["Delete not confirmed", `${unknown(`the preset “${name}” was deleted`)} Look for it under Saved presets before you delete it again.`],
  password: ["Password change not confirmed", `${unknown("your password was changed")} Select Change Password again. If it then says “Current password is incorrect”, the new password is probably already in place. `
    + "Do not sign out before you know which password works. You can test it by signing in in a private window."],
  start: ["Start not confirmed", `${unknown("the game server was started")} ${LOOK}`],
  stop: ["Stop not confirmed", `${unknown("the game server was stopped")} ${LOOK}`],
  restart: ["Restart not confirmed", `${unknown("the game server was restarted")} ${LOOK} Another restart disconnects anyone connected.`],
  apply: (name, imported = false) => ["Apply not confirmed", `${imported ? "The preset was imported. " : ""}${unknown(`“${name}” was applied`)} The server was not restarted. `
    + "To check, select Preview on the preset. If it shows no changes, the preset was applied. Check before you apply it again or restart the server."],
  restartAfter: (imported = false) => ["Restart not confirmed", `The preset was ${imported ? "imported and " : ""}applied, but the restart was not confirmed: ${REASON}. Check the server status on the Dashboard.`],
};
const IMPORT_UNKNOWN = `Import not confirmed: ${REASON}. The preset may have been saved. Nothing was applied and the server was not restarted. Select Cancel and look for it in the list before you import again.`;

/* ---- answers that are not the app's own ---- */
const WEB_PAGE = "<!DOCTYPE html><title>Sign in</title><form><input name=user></form>";
const UNUSABLE = [["a web page", WEB_PAGE], ["a cut-off reply", '{"version": "settings-1'], ["an empty reply", ""], ["null", "null"], ["{}", "{}"],
  ["[]", "[]"], ["a text", '"saved"'], ['{"ok": true}', '{"ok": true}']];
const HOW = [["written", true], ["not written", false]];
const answerOf = (status, text) => ({ status, ok: status < 300, headers: { get: () => null }, json: async () => JSON.parse(text), text: async () => text });
let spoiled = 0; // answers replaced since the last spoil()
/* Requests of this method and path get `text` as their good answer. `written`: the server has carried
   the request out. Otherwise it never sees it; `requests` lists it all the same. `when`: only requests
   with such a body. `until`: the answer waits for this promise. */
function spoil(method, path, written, { text = WEB_PAGE, when = () => true, until } = {}) {
  spoiled = 0;
  fetch = async (to, opts = {}) => {
    if (to !== path || (opts.method || "GET") !== method || !when(opts.body)) return realFetch(to, opts);
    if (written) {
      const r = await realFetch(to, opts);
      if (!r.ok) return r;
    } else requests.push(`${method} ${to}`);
    spoiled++;
    await until;
    return answerOf(200, text);
  };
}
const honest = () => { fetch = realFetch; };
/* A promise and the function that ends it. */
function gate() { let open; const until = new Promise((r) => { open = r; }); return { until, open }; }

/* ---- the page ---- */
const dialogs = () => document.querySelectorAll("dialog");
const top = () => dialogs().at(-1);
/* The message on screen: its title, and its paragraphs as one text. */
const message = () => (top() ? [top().querySelector("h2")?.textContent, top().querySelectorAll("p").map((p) => p.textContent).filter(Boolean).join(" ")] : ["no dialog", ""]);
/* The toast that can be seen. */
const toastSeen = () => { const e = document.querySelector("#toast"); return e.classList.contains("hidden") ? "" : e.textContent; };
const messageButtons = () => (top()?.querySelectorAll("button") ?? []).map((b) => b.textContent);
const closeMessage = async () => { top()?.querySelectorAll("button").find((b) => b.textContent === "Close")?.click(); await settle(); };
const note = (tab) => body(tab).querySelector(".save-bar .muted")?.textContent ?? "no Save";
/* "undefined" in anything the user can see. */
const strays = () => [...dialogs(), document.querySelector("#toast"), document.querySelector(".tab.active")].some((e) => e?.textContent.includes("undefined"));
const inPage = (e) => { while (e && e !== document) e = e.parentNode; return Boolean(e); };
/* Where the focus is: the text of the control, or "gone" if it is no longer in the page. */
const focusOn = () => { const e = document.activeElement; return e === document.body ? "nothing" : inPage(e) ? e.textContent : "gone"; };
/* A live file as settings. {} if it does not exist or is not JSON: then the checks go on. */
const fileOf = (tab) => { try { return cfg(tab); } catch { return {}; } };

/* ---- the Presets tab ---- */
const inputs = () => body("presets").querySelectorAll("input");
const fieldTexts = () => inputs().slice(0, 2).map((i) => i.value);
const typeName = (name, label = "") => { edit(inputs()[0], name); edit(inputs()[1], label); };
const SAVE_PRESET = "Save Current Race Settings as Preset";
/* The hints under Preset Name that can be seen. */
const hints = () => body("presets").querySelectorAll(".preset-hint").filter((p) => !p.classList.contains("hidden")).map((p) => p.textContent).filter(Boolean);
/* The panel Saved presets as one text, and its cards. */
const listText = () => body("presets").querySelectorAll(".panel").at(-1)?.textContent ?? "no panel";
const cards = () => body("presets").querySelectorAll(".preset-card strong").map((s) => s.textContent);
const FAILED = (reason) => `Saved presetsImport PresetCould not load the presets${reason}Try Again`;
const EMPTY = "Saved presetsImport PresetNo presets yet — save your first one above.", WAITING = "Saved presetsImport Presetloading…";
/* The list is asked for with GET /api/presets. From here on `how` answers that. */
const listIs = (how) => { fetch = async (to, opts = {}) => (to === "/api/presets" && (opts.method || "GET") === "GET" ? how() : realFetch(to, opts)); };
const listLoads = (from) => requests.slice(from).filter((r) => r === "GET /api/presets").length;
/* Press Try Again. False, after a failed check, if there is no such button. */
function tryAgain(id) {
  const b = body("presets").querySelectorAll("button").find((x) => x.textContent === "Try Again");
  if (b) b.click(); else t(`${id}: press Try Again`, "a button", "no such button");
  return Boolean(b);
}

/* ---- for the groups behind apply_dialog.js ---- */
const JSON_POST = (value) => ({ method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(value) });
/* Is this the password now? The server lets a password be replaced by itself. */
const passwordIs = async (p) => (await realFetch("/api/auth/password", JSON_POST({ current_password: p, new_password: p, confirm_password: p }))).ok;
const passwordFields = () => body("account").querySelectorAll('input[type="password"]');
const typePasswords = (now, next) => { const f = passwordFields(); edit(f[0], now); edit(f[1], next); edit(f[2], next); };
/* Whether the page asked how the game server is after the request to Docker that it sent since `from`. */
const askedAfterwards = (from) => { const sent = requests.slice(from); return sent.slice(sent.indexOf("POST /api/docker") + 1).some((r) => ["GET /api/live/status", "GET /api/live/drivers"].includes(r)); };
const dockerDid = (action) => disk(".qa/docker.log").split("\n").filter((l) => l.endsWith("/" + action)).length;
/* `prepare` returns { act, done, path } where done() is true if the server has carried the change out.
   `want` is what message() must be, `beside` the text beside the button. */
async function everyReply(id, { method = "POST", path, almost, prepare, want, beside = () => null, besideWant = null, restarts: allowed = 0 }) {
  for (const [how, written] of HOW) {
    const wrong = [];
    for (const [reply, text] of [...UNUSABLE, ...almost.map((v) => [JSON.stringify(v), JSON.stringify(v)])]) {
      await tidy();
      const job = await prepare();
      toast("");
      const from = requests.length;
      spoil(method, job.path ?? path, written, { text });
      await job.act(); await done(); honest();
      const sent = requests.slice(from).filter((r) => r === "POST /api/docker").length;
      const got = [message(), beside(), toastText(), strays(), spoiled, sent, job.done ? await job.done() : written];
      const right = [job.want ?? want, besideWant, "", false, 1, allowed, written];
      if (JSON.stringify(got) !== JSON.stringify(right)) wrong.push(`${reply}: ${got[0].join(": ")} | ${JSON.stringify(got.slice(1))}`);
    }
    t(`${id}, ${how}: not known, no toast, and the server did what it should`, [], wrong);
  }
  await tidy();
}
