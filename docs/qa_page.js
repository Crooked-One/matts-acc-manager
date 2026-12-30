/* Run the app's real page code from the command line, for test plans.

     node docs/qa_page.js <<'JS'
     await open("bop");                      // the tab, freshly read from the file
     pick(lists("bop", "car")[0], "Audi R8 LMS");
     await save("bop");                      // presses Save; returns the text beside it
     t("X1 car saved", 3, cfg("bop").entries[0].carModel);
     JS

   Another page, with the script inside it, is named after the command:

     node docs/qa_page.js new-password.html <<'JS'
     await submit({ new: "abcd", confirm: "abcx" });       // fills the fields by id, then submits
     t("X2", "New password and confirmation do not match", $("#error").textContent);
     JS

   Needs Node 22 or newer and nothing else. The test copy must be running
   (docs/qa_server.py start): requests go to it, signed in, and cfg() reads its files.

   The page is a small imitation of a browser: elements, lists, clicks and innerHTML, but no
   layout or keyboard, and of the focus only where focus() put it (document.activeElement).
   Check those in a real browser. It stops with an error when the
   app uses something it does not know, so that a gap is never taken for a result. */
"use strict";
const fs = require("node:fs");
const { execFileSync } = require("node:child_process");
const path = require("node:path");
const vm = require("node:vm");

const ROOT = path.resolve(__dirname, "..");
const QA = path.join(ROOT, ".qa");
const [PAGE, QUERY = ""] = (process.argv[2] || "index.html").split("?"); // login.html?error=1
if (!fs.existsSync(path.join(ROOT, "app/static", PAGE))) { console.log(`FAIL there is no page ${PAGE}`); process.exit(1); }
const HTML = fs.readFileSync(path.join(ROOT, "app/static", PAGE), "utf8");

/* ---------- a small DOM ---------- */
const VOID = new Set(["area", "br", "col", "hr", "img", "input", "link", "meta", "rect", "source"]);
const decode = (s) => s.replace(/&(lt|gt|amp|quot|#39);/g, (_, n) => ({ lt: "<", gt: ">", amp: "&", quot: '"', "#39": "'" })[n]);
const kebab = (k) => "data-" + k.replace(/[A-Z]/g, (c) => "-" + c.toLowerCase());

class Text {
  constructor(text) { this.data = String(text); this.parentNode = null; }
  get textContent() { return this.data; }
  remove() { this.parentNode?._drop(this); }
}

class Element {
  constructor(tag) {
    this.localName = tag.toLowerCase();
    this.tagName = tag.toUpperCase();
    this.childNodes = [];
    this.parentNode = null;
    this.style = {};
    this._attrs = new Map();
    this._listeners = {};
    this._classes = () => (this.getAttribute("class") || "").split(/\s+/).filter(Boolean);
    this.dataset = new Proxy({}, {
      get: (_, k) => (typeof k === "string" ? this.getAttribute(kebab(k)) ?? undefined : undefined),
      set: (_, k, v) => { this.setAttribute(kebab(k), v); return true; },
      has: (_, k) => this._attrs.has(kebab(k)),
    });
    const setClasses = (list) => { this.className = list.join(" "); };
    this.classList = {
      contains: (c) => this._classes().includes(c),
      add: (...cs) => setClasses([...new Set([...this._classes(), ...cs])]),
      remove: (...cs) => setClasses(this._classes().filter((c) => !cs.includes(c))),
      toggle: (c, on = !this._classes().includes(c)) => { this.classList[on ? "add" : "remove"](c); return on; },
    };
  }
  /* attributes */
  getAttribute(k) { return this._attrs.has(k) ? this._attrs.get(k) : null; }
  setAttribute(k, v) { this._attrs.set(k.toLowerCase(), String(v)); }
  removeAttribute(k) { this._attrs.delete(k); }
  get id() { return this.getAttribute("id") || ""; }
  set id(v) { this.setAttribute("id", v); }
  get className() { return this.getAttribute("class") || ""; }
  set className(v) { this.setAttribute("class", v); }
  /* tree */
  get children() { return this.childNodes.filter((n) => n instanceof Element); }
  get firstChild() { return this.childNodes[0] || null; }
  _drop(node) { this.childNodes = this.childNodes.filter((n) => n !== node); node.parentNode = null; }
  appendChild(node) {
    if (!(node instanceof Element || node instanceof Text)) throw new TypeError("appendChild: not a node");
    node.parentNode?._drop(node);
    this.childNodes.push(node);
    node.parentNode = this;
    if (node._selected) node.selected = true; // the last selected option wins, as in a browser
    return node;
  }
  append(...nodes) { for (const n of nodes) this.appendChild(typeof n === "object" && n ? n : new Text(n)); }
  remove() { this.parentNode?._drop(this); }
  replaceWith(...nodes) {
    const parent = this.parentNode;
    if (!parent) return;
    const after = parent.childNodes.slice(parent.childNodes.indexOf(this) + 1);
    this.remove();
    parent.append(...nodes);
    for (const n of after) if (!nodes.includes(n)) parent.appendChild(n); // a node that is there moves to the end
  }
  get isConnected() { let n = this; while (n.parentNode) n = n.parentNode; return n === document; }
  get textContent() { return this.childNodes.map((n) => n.textContent).join(""); }
  set textContent(v) { this._clear(); if (v !== "" && v != null) this.appendChild(new Text(v)); }
  _clear() { for (const n of [...this.childNodes]) this._drop(n); }
  replaceChildren(...nodes) { this._clear(); this.append(...nodes); }
  set innerHTML(html) { this._clear(); parse(String(html), this); }
  _all() { return this.children.flatMap((c) => [c, ...c._all()]); }
  _matches(simple) {
    const parts = simple.match(/^[a-z][a-z0-9]*|#[\w-]+|\.[\w-]+|\[[\w-]+(?:="[^"]*")?\]/gi) || [];
    if (parts.join("") !== simple) throw new Error(`qa_page.js: selector not supported: ${simple}`);
    return parts.every((p) => {
      if (p[0] === "#") return this.id === p.slice(1);
      if (p[0] === ".") return this._classes().includes(p.slice(1));
      if (p[0] !== "[") return this.localName === p.toLowerCase();
      const [, k, v] = /^\[([\w-]+)(?:="([^"]*)")?\]$/.exec(p);
      return v === undefined ? this._attrs.has(k) : this.getAttribute(k) === v;
    });
  }
  querySelectorAll(selector) {
    const steps = selector.trim().split(/\s+(?![^[]*\])/);
    const last = steps.pop();
    return this._all().filter((e) => {
      if (!e._matches(last)) return false;
      let up = e.parentNode;
      for (const step of [...steps].reverse()) {
        while (up && !up._matches(step)) up = up.parentNode;
        if (!up) return false;
        up = up.parentNode;
      }
      return true;
    });
  }
  querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
  /* form fields */
  get options() { return this.children.filter((c) => c.localName === "option"); }
  get selectedOptions() {
    const chosen = this.options.filter((o) => o._selected);
    return chosen.length || this._none ? chosen : this.options.slice(0, 1);
  }
  get selected() { return this.parentNode?.localName === "select" ? this.parentNode.selectedOptions.includes(this) : !!this._selected; }
  set selected(on) {
    if (on && this.parentNode?.localName === "select") { this.parentNode._none = false; for (const o of this.parentNode.options) o._selected = false; }
    this._selected = Boolean(on);
  }
  get value() {
    if (this.localName === "select") return this.selectedOptions[0]?.value ?? "";
    if (this.localName === "option") return this.getAttribute("value") ?? this.textContent;
    const v = this._value ?? this.getAttribute("value") ?? "";
    return this.getAttribute("type") === "number" && !(/^-?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?$/i.test(v) && Number.isFinite(Number(v))) ? "" : v;
  }
  /* Only typing leaves bad input behind: a value set by the page that is no number just empties the field. */
  get validity() { return { badInput: Boolean(this._typed) && this.getAttribute("type") === "number" && this._value !== "" && this.value === "" }; }
  set value(v) {
    this._typed = false;
    if (this.localName === "option") { this.setAttribute("value", v); return; }
    if (this.localName !== "select") { this._value = String(v); return; }
    for (const o of this.options) o._selected = false;
    const found = this.options.find((o) => o.value === String(v));
    if (found) found.selected = true; else this._none = true;
  }
  /* events */
  addEventListener(type, fn) { (this._listeners[type] ||= []).push(fn); }
  removeEventListener(type, fn) { this._listeners[type] = (this._listeners[type] || []).filter((f) => f !== fn); }
  dispatchEvent(ev) {
    ev.target ??= this;
    for (let n = this; n; n = ev.bubbles ? n.parentNode : null) {
      n["on" + ev.type]?.(ev);
      for (const fn of n._listeners[ev.type] || []) fn.call(n, ev);
    }
    return true;
  }
  get _inert() { return Boolean(this.inert || this.parentNode?._inert); }
  click() { if (!this.disabled && !this._inert) this.dispatchEvent({ type: "click", bubbles: true, preventDefault() {}, stopPropagation() {} }); }
  showModal() { this.open = true; }
  close() { this.open = false; this.dispatchEvent({ type: "close" }); }
  focus() { document.activeElement = this; }
  setSelectionRange(a, b) { this.selectionStart = a; this.selectionEnd = b; }
}

function parse(html, root) {
  const open = [root];
  const token = /<!--[\s\S]*?-->|<!doctype[^>]*>|<\/([\w-]+)\s*>|<([\w-]+)((?:\s+[\w:-]+(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+))?)*)\s*(\/?)>|[^<]+|</gi;
  for (const [raw, end, tag, attrs, selfClosed] of html.matchAll(token)) {
    const parent = open[open.length - 1];
    if (end) {
      const at = open.findLastIndex((e) => e.localName === end.toLowerCase());
      if (at > 0) open.length = at;
    } else if (tag) {
      const e = new Element(tag);
      for (const [, k, d, s, u] of attrs.matchAll(/([\w:-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?/g)) e.setAttribute(k, decode(d ?? s ?? u ?? ""));
      parent.appendChild(e);
      if (!selfClosed && !VOID.has(e.localName)) open.push(e);
    } else if (!/^<!/.test(raw)) parent.appendChild(new Text(decode(raw)));
  }
}

/* ---------- the page ---------- */
const url = /^U='(.*)'$/m.exec(fs.readFileSync(path.join(QA, "env.sh"), "utf8"))[1];
const cookie = fs.readFileSync(path.join(QA, "cookies.txt"), "utf8").split("\n").map((l) => l.replace(/^#HttpOnly_/, "").split("\t"))
  .filter((f) => f.length === 7 && !f[0].startsWith("#")).map((f) => `${f[5]}=${f[6]}`).join("; ");

const document = new Element("#document");
document.createElement = (tag) => new Element(tag);
document.createTextNode = (text) => new Text(text);
document.getElementById = (id) => document.querySelector("#" + id);
parse(HTML, document);
document.body = document.querySelector("body");

let pending = 0;
let held = null; // while set, answers to requests that change something wait for it
const requests = []; // "PUT /api/config/bop", …
const confirms = []; // questions asked with confirm(). Only the Presets tab uses it
const opened = []; // [address, target] of each window.open()
const timers = []; // of setInterval(). They run only in later()
const clock = { now: null }; // null: the real time, until later() stops the clock
let hash = "";
const store = new Map();
const page = vm.createContext({
  document, console, setTimeout, clearTimeout, URL, URLSearchParams, Blob, FormData,
  localStorage: { getItem: (k) => store.get(k) ?? null, setItem: (k, v) => store.set(k, String(v)) },
  location: { get hash() { return hash; }, set hash(v) { hash = v ? "#" + String(v).replace(/^#/, "") : ""; }, href: url + "/",
    search: QUERY && "?" + QUERY, replace(to) { this.href = to; } },
  getComputedStyle: () => ({ lineHeight: "18px" }),
  addEventListener() {}, removeEventListener() {},
  setInterval(fn, ms) { timers.push({ id: timers.length + 1, fn, ms, next: page.qa_now() + ms }); return timers.length; },
  clearInterval(id) { const timer = timers.find((x) => x.id === id); if (timer) timer.fn = null; },
  open(to, target) { opened.push([to, target]); return null; },
  confirm: (question) => { confirms.push(question); return page.confirmAnswer; },
  confirmAnswer: true,
  offline: false, // true: requests fail as without a network
  fetch: async (to, opts = {}) => {
    const wait = opts.method && held;
    let answer;
    pending++;
    try {
      requests.push(`${opts.method || "GET"} ${to}`);
      if (page.offline) throw new TypeError("Failed to fetch");
      // A connection of its own: the app closes one after an error 500, and the next request would be lost with it.
      const r = await fetch(new URL(to, url), { ...opts, headers: { ...opts.headers, cookie, connection: "close" }, redirect: "manual" });
      answer = new Response([204, 304].includes(r.status) ? null : await r.arrayBuffer(), { status: r.status, headers: r.headers });
    } finally { pending--; }
    await wait;
    return answer;
  },
  requests, confirms,
});
page.window = page;
page.qa_clock = clock;
vm.runInContext("{ const real = Date.now; globalThis.qa_now = Date.now = () => qa_clock.now ?? real(); }", page);
document.hidden = false;

/* ---------- helpers for tests ---------- */
const file = (name) => path.join(QA, "data/cfg", name + ".json");
const body = (tab) => document.querySelector("#body-" + tab);
let failed = false;
const helpers = {
  /* Beside Save after a save that worked, while the game server runs. "Saved ✓" is only for a tab that is
     known to be live, so in a fresh test copy it comes only after knownStart(). */
  GOES_LIVE: "Saved. Goes live when the server restarts.",
  PARTLY: "⚠ Partly Saved. What was saved goes live when the server restarts.",
  /* t(ID, expected, actual): prints PASS or FAIL. Types count: 3 and "3" differ. */
  t(id, expected, actual) {
    const ok = JSON.stringify(expected) === JSON.stringify(actual);
    if (!ok) failed = true;
    const text = [expected, actual].map((v) => (typeof expected === "string" && typeof actual === "string" ? v : JSON.stringify(v) ?? "undefined"));
    let same = 0; // long values are shown from just before the first difference
    while (same < text[0].length && text[0][same] === text[1][same]) same++;
    const from = text.some((x) => x.length > 100) && same > 30 ? same - 20 : 0;
    const say = (x) => (from ? "…" : "") + x.slice(from, from + 120) + (x.length > from + 120 ? "…" : "");
    console.log((ok ? `PASS ${id}` : `FAIL ${id}: expected ${say(text[0])}, got ${say(text[1])}`).replace(/\n/g, "\\n"));
  },
  /* Wait until all requests, and what follows from them, are done. Held ones do not count. */
  async settle() { for (let quiet = 0; quiet < 5; quiet = pending ? 0 : quiet + 1) await new Promise((r) => setImmediate(r)); },
  /* A slow server: requests that change something are carried out, but their answers wait
     until the returned function is called. */
  hold() {
    let release;
    held = new Promise((r) => { release = r; });
    return () => { held = null; release(); };
  },
  /* Let this many seconds pass on the page's clock: what setInterval() asked for runs at its time,
     and everything that follows is done before the next. Between calls the clock stands still. */
  async later(seconds) {
    const end = (clock.now ??= page.qa_now()) + Math.round(seconds * 1000);
    for (;;) {
      const due = timers.filter((x) => x.fn && x.next <= end).sort((a, b) => a.next - b.next)[0];
      if (!due) break;
      clock.now = Math.max(clock.now, due.next);
      due.next += due.ms;
      due.fn();
      await helpers.settle();
    }
    clock.now = end;
    await helpers.settle();
  },
  /* Put the browser tab in the background, or bring it back. */
  hide(hidden) { document.hidden = hidden; document.dispatchEvent({ type: "visibilitychange" }); },
  opened,
  /* game("join", "Jane Doe", 64, 36): see "game" in qa_server.py. Returns what it prints. */
  game: (...args) => execFileSync("python3", ["docs/qa_server.py", "game", ...args.map(String)], { cwd: ROOT, encoding: "utf8" }).trim(),
  /* Until the app knows which settings the game server started with: see "known" in qa_server.py. Takes up to
     fifteen seconds, if it is not so already. Returns "live", or what the app says instead. */
  knownStart: () => execFileSync("python3", ["docs/qa_server.py", "known"], { cwd: ROOT, encoding: "utf8" }).trim(),
  /* Change a field as a user would. Returns false when the page does not let them. */
  edit(field, value) {
    for (let e = field; e; e = e.parentNode) if (e.inert || e.disabled || e._classes?.().includes("hidden")) return false;
    field.value = value;
    field._typed = true;
    field.dispatchEvent({ type: "input", bubbles: true });
    return true;
  },
  /* A live config file as JSON, and a way to write one past the save check. */
  cfg: (name) => JSON.parse(fs.readFileSync(file(name), "utf16le").replace(/^\ufeff/, "")),
  setCfg: (name, value) => fs.writeFileSync(file(name), "\ufeff" + (typeof value === "string" ? value : JSON.stringify(value, null, 2)), "utf16le"),
  removeCfg: (name) => fs.rmSync(file(name), { force: true }),
  /* Permissions of a file or folder of the test data: chmod("cfg/bop.json", 0o444). */
  chmod: (name, mode) => fs.chmodSync(path.join(QA, "data", name), mode),
  /* The backups of a live file as text, oldest first. */
  backupsOf(name) {
    const dir = path.join(QA, "data/cfg-backups");
    const names = fs.existsSync(dir) ? fs.readdirSync(dir).filter((f) => f.startsWith(name + ".")).sort() : [];
    return names.map((f) => fs.readFileSync(path.join(dir, f), "utf16le").replace(/^\ufeff/, ""));
  },
  /* Show a tab as after a page reload. */
  async open(tab) {
    vm.runInContext(`for (const k of Object.keys(loadedData)) delete loadedData[k]; showTab(${JSON.stringify(tab)})`, page);
    await helpers.settle();
    return body(tab);
  },
  async save(tab) {
    body(tab).querySelector(".save-bar button").click();
    await helpers.settle();
    return body(tab).querySelector(".save-bar .muted").textContent;
  },
  button(within, text) {
    const b = within.querySelectorAll("button").find((x) => x.textContent === text);
    if (!b) throw new Error(`no button "${text}"`);
    return b;
  },
  /* All lists of a tab with this data-key or data-role, top to bottom. */
  lists: (tab, key) => body(tab).querySelectorAll("select").filter((s) => [s.dataset.key, s.dataset.role].includes(key)),
  $: (selector) => document.querySelector(selector),
  /* Fill the fields with these ids and submit the form. The browser's own checks are not imitated. */
  async submit(values = {}) {
    for (const [id, value] of Object.entries(values)) helpers.edit(helpers.$("#" + id), value);
    helpers.$("form").dispatchEvent({ type: "submit", preventDefault() {} });
    await helpers.settle();
  },
  labels: (sel) => sel.options.map((o) => o.textContent),
  shown: (sel) => sel.selectedOptions[0]?.textContent,
  pick(sel, label) {
    const o = sel.options.find((x) => x.textContent === label);
    if (o) o.selected = true;
    else helpers.t(`pick "${label}"`, "an option", "no such option");
  },
  /* Close the open dialog and return its text, or "" when there is none. */
  dialog() {
    const d = document.querySelector("dialog");
    if (!d) return "";
    const text = d.textContent;
    d.close();
    return text;
  },
  /* The heading, paragraphs and list lines of the open dialog, from top to bottom; [] when there is none. */
  dialogTexts: () => (document.querySelector("dialog")?._all() ?? []).filter((e) => ["h2", "p", "li"].includes(e.localName)).map((e) => e.textContent),
  /* Press a button of the open dialog and wait for what follows. A failed check if there is no such button. */
  async answerDialog(label) {
    const b = document.querySelector("dialog")?.querySelectorAll("button").find((x) => x.textContent === label);
    if (b) b.click(); else helpers.t(`press "${label}" in the dialog`, "a button", helpers.dialogTexts()[0] ?? "no dialog");
    await helpers.settle();
  },
  /* Every difference between two JSON values, such as 'entries[0].carModel: 99 -> 12'. */
  diff(a, b, at = "") {
    const obj = (v) => v !== null && typeof v === "object";
    if (!obj(a) || !obj(b) || Array.isArray(a) !== Array.isArray(b)) return JSON.stringify(a) === JSON.stringify(b) ? [] : [`${at}: ${JSON.stringify(a)} -> ${JSON.stringify(b)}`];
    return [...new Set([...Object.keys(a), ...Object.keys(b)])].flatMap((k) => helpers.diff(a[k], b[k], Array.isArray(a) ? `${at}[${k}]` : at ? `${at}.${k}` : k));
  },
  readFile: (name) => fs.readFileSync(path.join(ROOT, name), "utf8"),
};
for (const [name, value] of Object.entries(helpers)) page["qa_" + name] = value;

(async () => {
  // The page's scripts in the order of the HTML, files and inline ones. As in a browser, they share their top-level names.
  for (const [tag, attributes, code] of HTML.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/g)) {
    const src = attributes.match(/^ src="\/static\/([^"]+)"$/)?.[1];
    if (attributes && !src) throw new Error(`${PAGE} has a script tag that qa_page.js does not know: ${tag.split("\n")[0]}`);
    const name = src ? "app/static/" + src : PAGE;
    if (src && !fs.existsSync(path.join(ROOT, name))) throw new Error(`${PAGE} loads ${name}, and there is no such file`);
    vm.runInContext(src ? helpers.readFile(name) : code, page, { filename: name });
  }
  await helpers.settle();
  // The helpers are local names of the test, so they cannot clash with the app's own.
  const names = Object.keys(helpers);
  const test = vm.runInContext(`(async ({${names.map((n) => `qa_${n}: ${n}`)}}) => {${fs.readFileSync(0, "utf8")}\n})`, page, { filename: "test" });
  await test(page);
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.log(`FAIL script stopped: ${String(e.stack || e).split("\n").slice(0, 3).join(" | ")}`); process.exit(1); });
process.on("unhandledRejection", (e) => { console.log(`FAIL error in the page: ${e?.stack || e}`); process.exitCode = 1; });
