/* Helpers for docs/tab-switch-typing-test-plan.md, used after those of stale_save.js and untrue_replies.js:
   cat docs/qa_fixtures/{stale_save,untrue_replies,tab_switch_typing}.js - <<'JS' | node docs/qa_page.js
   On an app that loses what is typed the checks fail one by one and go on. */
const E = "event", B = "bop", WEEKEND = "Race Weekend", BOP = "Balance of Performance", NO = "No, Apply Only";
const SAVE = "/api/config/event/save", CONFIG = (tab) => "/api/config/" + tab;
const BROKEN = "{ broken", OTHER = "{ broken too";
/* What is typed in repair mode, and what the file then holds. */
const FIXED = { ...EVENT, track: "zolder", rain: 0.7 }, TYPED = JSON.stringify(FIXED);

/* ---- the tab ---- */
/* What a tab shows, in one line: "loading…", "could not load: REASON", "repair: TEXT" or "form". The form of
   Race Weekend also says its track and its rain. The long TYPED is called "what was typed". */
function shows(tab) {
  const box = body(tab), text = area(tab);
  if (!text) return box.textContent.startsWith("Could not load this file") ? "could not load: " + box.querySelectorAll("p").at(-1).textContent : box.textContent;
  if (button(box, "Form").disabled) return REPAIR(text.value);
  return tab === E ? `form: ${field(E, "track").value}, rain ${field(E, "rain").value}` : "form";
}
const MONZA = "form: monza, rain 0.1", SPA = "form: spa, rain 0.1", ZOLDER = "form: zolder, rain 0.7", REPAIR = (text) => "repair: " + (text === TYPED ? "what was typed" : text);
/* Type in Race Weekend, in the form or in the text for repair. Returns what the tab must show from then on. */
function typeSomething() {
  const now = shows(E);
  if (now.startsWith("repair")) { edit(area(E), TYPED); return REPAIR(TYPED); }
  if (!now.startsWith("form")) return "a form or a text to type in";
  type(E, "rain", "0.7");
  return `form: ${field(E, "track").value}, rain 0.7`;
}
/* A click on another tab, and one back. `meanwhile` happens in between. */
async function away(tab, meanwhile = () => {}, over = "dashboard") { showTab(over); await settle(); await meanwhile(); showTab(tab); await settle(); }
/* The page as after a reload, on the Dashboard: no config tab has been opened. */
async function unopened(tab, value) { await fresh("dashboard"); setCfg(tab, value); }
/* Press a button of the tab. A failed check if it is not there. */
async function press(tab, label) {
  const b = body(tab).querySelectorAll("button").find((x) => x.textContent === label);
  if (b) b.click(); else t(`press "${label}" in ${tab}`, "a button", shows(tab));
  await settle();
}
/* How often the file of a tab was asked for since `from`, an earlier requests.length. */
const loads = (tab, from) => requests.slice(from).filter((r) => r === "GET " + CONFIG(tab)).length;
const fileText = (tab) => { try { return readFile(`.qa/data/cfg/${tab}.json`); } catch { return "no file"; } };

/* ---- answers that take their time ---- */
/* From here on the server answers each request for the file of this tab at once, but the page gets the
   answers only one by one: held.answer(0) gives it that of the first request. With `how`, it gets that
   instead. So an answer has what the file held when it was asked for. */
function holdBack(tab) {
  const waiting = [];
  fetch = async (to, opts = {}) => {
    const answer = realFetch(to, opts);
    if (to !== CONFIG(tab) || (opts.method || "GET") !== "GET") return answer;
    const { until, open } = gate();
    waiting.push(open);
    const [r, how] = await Promise.all([answer, until]);
    return how ? how() : r;
  };
  return {
    count: () => waiting.length,
    async answer(n, how) {
      if (waiting[n]) waiting[n](how); else t(`answer request ${n + 1}`, "a request", `only ${waiting.length}`);
      await settle();
    },
  };
}
const DISK_ERROR = reply(500, { detail: "Disk error" });
const BROKEN_OLD = reply(422, { detail: { message: "event.json is not valid JSON: old", unreadable: { line: 1, column: 1, text: "{ old", version: "bytes-old" } } });
/* Race Weekend opened, left and opened again before any answer. `files`: what the file holds at each request. */
async function twoLoads(files) {
  await unopened(E, files[0]);
  const held = holdBack(E);
  showTab(E); await settle();
  await away(E, () => setCfg(E, files[1]));
  return held;
}

/* ---- presets ---- */
const store = (name, configs) => realFetch("/api/presets", JSON_POST({ name, label: name, configs, overwrite: true }));
/* Press Apply on a preset, up to the question. Works with any tab open, as when the question is reached and the
   browser's Back button is used. */
async function askApply(name) { applyPreset({ file: name, name }); await settle(); }
/* The tabs that the question names, "" for none. */
const named = () => (title().startsWith("Apply “") ? /Unsaved changes in (.*?) will be lost/.exec(asked().textContent)?.[1] ?? "" : "no question: " + title());
/* Close the dialog that is open. */
const shut = async () => { dialog(); await settle(); };

/* ---- saves ---- */
/* The bodies of all saves from here on. */
function watchSaves() {
  const sent = [];
  fetch = async (to, opts = {}) => { if (opts.method === "PUT") sent.push(JSON.parse(opts.body)); return realFetch(to, opts); };
  return sent;
}
/* The version that the server gives for a file that is not valid JSON. */
const versionOfBroken = async (tab) => (await (await realFetch(CONFIG(tab))).json()).detail.unreadable.version;
