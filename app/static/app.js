"use strict";

/* ============================================================
   Matt's ACC Manager — GUI logic (v0.2)
   ============================================================ */

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

/* ---------- reference data (from Kunos Server Admin Handbook) ---------- */
const TRACKS = [
  "monza", "zolder", "brands_hatch", "silverstone", "paul_ricard", "misano",
  "spa", "nurburgring", "barcelona", "hungaroring", "zandvoort", "kyalami",
  "mount_panorama", "suzuka", "laguna_seca", "imola", "oulton_park",
  "donington", "snetterton", "cota", "indianapolis", "watkins_glen",
  "valencia", "nurburgring_24h",
];
const CARS = [
  [-1, "Any (driver chooses)"], [0, "Porsche 991 GT3 R"], [1, "Mercedes-AMG GT3"],
  [2, "Ferrari 488 GT3"], [3, "Audi R8 LMS"], [4, "Lamborghini Huracan GT3"],
  [5, "McLaren 650S GT3"], [6, "Nissan GT-R Nismo GT3 2018"], [7, "BMW M6 GT3"],
  [8, "Bentley Continental GT3 2018"], [9, "Porsche 991II GT3 Cup"],
  [10, "Nissan GT-R Nismo GT3 2017"], [11, "Bentley Continental GT3 2016"],
  [12, "Aston Martin V12 Vantage GT3"], [13, "Lamborghini Gallardo R-EX"],
  [14, "Jaguar G3"], [15, "Lexus RC F GT3"], [16, "Lamborghini Huracan Evo (2019)"],
  [17, "Honda NSX GT3"],
];
const SESSION_DAYS = [[1, "Friday"], [2, "Saturday"], [3, "Sunday"]];
const SESSION_TYPES = [["P", "Practice"], ["Q", "Qualifying"], ["R", "Race"]];
const DRIVER_CATEGORIES = [[1, "Bronze"], [2, "Silver"], [3, "Gold"], [4, "Platinum"]];

/* ---------- field schemas per config section ---------- */
const FIELDS = {
  settings: [
    { key: "serverName", label: "Server name", type: "text" },
    { key: "carGroup", label: "Car group", type: "select", options: ["FreeForAll", "GT3", "GT4", "GT2", "GTC", "TCX"] },
    { key: "password", label: "Join password", type: "text", hint: "empty = public server" },
    { key: "adminPassword", label: "Admin password", type: "text", hint: "drivers type /admin <password> in chat" },
    { key: "spectatorPassword", label: "Spectator password", type: "text", hint: "empty = no spectator gate" },
    { key: "safetyRatingRequirement", label: "Min safety rating", type: "number", min: -1, max: 100, hint: "-1 = no requirement" },
    { key: "racecraftRatingRequirement", label: "Min racecraft rating", type: "number", min: -1, max: 100, hint: "-1 = no requirement" },
    { key: "trackMedalsRequirement", label: "Min track medals", type: "number", min: 0, hint: "0 = no requirement" },
    { key: "dumpLeaderboards", label: "Dump leaderboards", type: "toggle", hint: "write a results JSON after each finished session" },
    { key: "dumpEntryList", label: "Dump entry list", type: "toggle" },
    { key: "isRaceLocked", label: "Lock race settings", type: "toggle", hint: "drivers keep their car once joined" },
    { key: "isPrePhaseLocked", label: "Lock pre-race phase", type: "toggle" },
    { key: "doDriverSwapBroadcast", label: "Broadcast driver swaps", type: "toggle" },
    { key: "shortFormationLap", label: "Short formation lap", type: "toggle" },
    { key: "formationLapType", label: "Formation lap type", type: "number", min: 0, max: 3, hint: "0-3, see handbook" },
    { key: "latencyStrategy", label: "Latency strategy", type: "number", min: 0, hint: "0 = default" },
    { key: "centralEntryListPath", label: "Central entry list path", type: "text", hint: "optional override for cfg/entrylist.json" },
  ],
  configuration: [
    { key: "udpPort", label: "UDP port", type: "number", min: 1, max: 65535, hint: "car position streaming & ping" },
    { key: "tcpPort", label: "TCP port", type: "number", min: 1, max: 65535, hint: "connection handshake" },
    { key: "maxConnections", label: "Max connections", type: "number", min: 1, max: 200, hint: "drivers + spectators" },
    { key: "registerToLobby", label: "Register to lobby", type: "toggle", hint: "1 = visible in the in-game server list" },
    { key: "lanDiscovery", label: "LAN discovery", type: "toggle" },
  ],
  event: [
    { key: "track", label: "Track", type: "select", options: TRACKS },
    { key: "ambientTemp", label: "Ambient temperature (°C)", type: "number", min: -10, max: 60 },
    { key: "cloudLevel", label: "Cloud level", type: "number", min: 0, max: 1, step: 0.1, hint: "0.0 clear … 1.0 overcast" },
    { key: "rain", label: "Rain", type: "number", min: 0, max: 1, step: 0.1 },
    { key: "weatherRandomness", label: "Weather randomness", type: "select", options: [
      [0, "0 — static weather"], [1, "1 — realistic"], [2, "2 — realistic"], [3, "3 — realistic"],
      [4, "4 — realistic"], [5, "5 — dramatic"], [6, "6 — dramatic"], [7, "7 — dramatic"],
    ], hint: "0 = static, 1-4 realistic, 5-7 sensational" },
    { key: "preRaceWaitingTimeSeconds", label: "Pre-race waiting (s)", type: "number", min: 30 },
    { key: "sessionOverTimeSeconds", label: "Session over-time (s)", type: "number", min: 0, hint: "grace period after timer hits 0:00" },
    { key: "postQualySeconds", label: "Post-qualify (s)", type: "number", min: 0 },
    { key: "postRaceSeconds", label: "Post-race (s)", type: "number", min: 0 },
    { key: "metaData", label: "Meta data", type: "text", hint: "free text, passed to result outputs" },
  ],
  eventRules: [
    { key: "qualifyStandingType", label: "Qualifying standing", type: "select", options: [[1, "Fastest lap"], [2, "Average lap"]] },
    { key: "pitWindowLengthSec", label: "Pit window (s)", type: "number", min: -1, hint: "-1 = open pit lane" },
    { key: "driverStintTimeSec", label: "Driver stint (s)", type: "number", min: -1, hint: "-1 = unlimited" },
    { key: "mandatoryPitstopCount", label: "Mandatory pit stops", type: "number", min: 0 },
    { key: "maxTotalDrivingTime", label: "Max total driving time (s)", type: "number", min: -1, hint: "-1 = unlimited" },
    { key: "maxDriversCount", label: "Max drivers per car", type: "number", min: 1 },
    { key: "isRefuellingAllowedInRace", label: "Refuelling allowed", type: "toggle" },
    { key: "isRefuellingTimeFixed", label: "Refuelling time fixed", type: "toggle" },
    { key: "isMandatoryPitstopRefuellingRequired", label: "Pit stop must refuel", type: "toggle" },
    { key: "isMandatoryPitstopTyreChangeRequired", label: "Pit stop must change tyres", type: "toggle" },
    { key: "isMandatoryPitstopSwapDriverRequired", label: "Pit stop must swap driver", type: "toggle" },
    { key: "tyreSetCount", label: "Tyre set count", type: "number", min: 1 },
  ],
  assistRules: [
    { key: "stabilityControlLevelMax", label: "Max stability control", type: "number", min: 0, max: 100 },
    { key: "disableAutosteer", label: "Disable autosteer", type: "toggle" },
    { key: "disableAutoLights", label: "Disable automatic lights", type: "toggle" },
    { key: "disableAutoWiper", label: "Disable automatic wipers", type: "toggle" },
    { key: "disableAutoEngineStart", label: "Disable automatic engine start", type: "toggle" },
    { key: "disableAutoPitLimiter", label: "Disable pit limiter", type: "toggle" },
    { key: "disableAutoGear", label: "Disable automatic gears", type: "toggle" },
    { key: "disableAutoClutch", label: "Disable automatic clutch", type: "toggle" },
    { key: "disableIdealLine", label: "Disable ideal line", type: "toggle" },
  ],
};

const CONFIG_TABS = [
  { id: "settings", label: "Server", icon: "🏷️", file: "settings" },
  { id: "configuration", label: "Network", icon: "🌐", file: "configuration" },
  { id: "event", label: "Race Weekend", icon: "🗓️", file: "event" },
  { id: "eventRules", label: "Race Rules", icon: "📏", file: "eventRules" },
  { id: "assistRules", label: "Assists", icon: "🛞", file: "assistRules" },
  { id: "entrylist", label: "Entry List", icon: "👥", file: "entrylist" },
  { id: "bop", label: "Balance of Performance", icon: "⚖️", file: "bop" },
  { id: "presets", label: "Presets", icon: "📦", file: null },
  { id: "results", label: "Results", icon: "🏆", file: null },
];

const loadedData = {}; // file name -> last loaded JSON
let liveTimer = null;

/* ---------- helpers ---------- */
function toast(msg, kind = "ok") {
  const t = $("#toast");
  t.textContent = msg;
  t.className = "toast " + kind;
  clearTimeout(t._h);
  t._h = setTimeout(() => (t.className = "toast hidden"), 3500);
}

async function api(path, opts = {}) {
  const r = await fetch(path, { headers: { "Content-Type": "application/json" }, ...opts });
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(body.detail || body.error || `HTTP ${r.status}`);
  return body;
}

function fmtLap(ms) {
  if (ms == null) return "—";
  const m = Math.floor(ms / 60000);
  const s = ((ms % 60000) / 1000).toFixed(3).padStart(6, "0");
  return `${m}:${s}`;
}

function el(tag, attrs = {}, ...children) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "value" && (tag === "SELECT" || tag === "INPUT" || tag === "TEXTAREA")) e.value = v;
    else e.setAttribute(k, v);
  }
  for (const c of children) {
    if (c == null) continue;
    e.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
  }
  return e;
}

/* ============================================================
   Navigation
   ============================================================ */
function buildNav() {
  const nav = $("#nav");
  const items = [{ id: "dashboard", label: "Dashboard", icon: "📊" }, ...CONFIG_TABS];
  for (const item of items) {
    const b = el("button", { onclick: () => showTab(item.id) }, `${item.icon} ${item.label}`);
    b.dataset.tab = item.id;
    nav.appendChild(b);

    const sec = el("section", { class: "tab", id: "tab-" + item.id });
    if (item.id === "dashboard") continue; // already in HTML
    sec.innerHTML = `<h1>${item.label}</h1><div id="body-${item.id}"></div>`;
    $("#main").appendChild(sec);
  }
}

function showTab(id) {
  $$(".tab").forEach((t) => t.classList.toggle("active", t.id === "tab-" + id));
  $$("#nav button").forEach((b) => b.classList.toggle("active", b.dataset.tab === id));
  const tab = CONFIG_TABS.find((t) => t.id === id);
  if (!tab) return;
  if (tab.file && !(tab.file in loadedData)) loadConfig(tab.file, tab.id);
  if (id === "presets") loadPresets();
  if (id === "results") loadResults();
}

/* ============================================================
   Config editors (form + JSON fallback)
   ============================================================ */
async function loadConfig(name, tabId) {
  const body = $("#body-" + tabId);
  body.innerHTML = '<p class="muted">loading…</p>';
  let data;
  try {
    data = await api("/api/config/" + name);
  } catch (e) {
    data = name === "entrylist" || name === "bop" ? defaultFor(name) : {};
    body.innerHTML = `<p class="muted">⚠ ${e.message} — showing defaults</p>`;
  }
  loadedData[name] = data;
  renderEditor(name, tabId, data);
}

function defaultFor(name) {
  if (name === "entrylist") return { entries: [], forceEntryList: 0 };
  if (name === "bop") return { entries: [] };
  return {};
}

function renderEditor(name, tabId, data) {
  const body = $("#body-" + tabId);
  body.innerHTML = "";

  const mode = el("div", { class: "row", style: "margin-bottom:14px" });
  const formBtn = el("button", { class: "primary small" }, "Form");
  const jsonBtn = el("button", { class: "small" }, "Advanced JSON");
  mode.append(formBtn, jsonBtn);

  const formWrap = el("div");
  const jsonWrap = el("div", { class: "hidden" });
  const ta = el("textarea", { class: "editor", spellcheck: "false" });
  ta.value = JSON.stringify(data, null, 2);
  jsonWrap.appendChild(ta);

  if (name === "entrylist") renderEntryListEditor(formWrap, data);
  else if (name === "bop") renderBoPEditor(formWrap, data);
  else renderFormEditor(formWrap, name, data);

  const saveBar = el("div", { class: "save-bar" });
  const saveBtn = el("button", { class: "primary" }, "💾 Save");
  const state = el("span", { class: "muted" });
  saveBtn.onclick = async () => {
    let out;
    if (jsonWrap.classList.contains("hidden")) {
      out = collectForm(name, data);
    } else {
      try { out = JSON.parse(ta.value); } catch (e) { toast("Invalid JSON: " + e.message, "err"); return; }
    }
    state.textContent = "saving…";
    try {
      const res = await api("/api/config/" + name, { method: "PUT", body: JSON.stringify({ data: out }) });
      loadedData[name] = out;
      state.textContent = "saved ✓";
      toast(name + " saved", "ok");
    } catch (e) {
      state.textContent = "⚠ " + e.message;
      toast("Save failed: " + e.message, "err");
    }
  };
  saveBar.append(saveBtn, state);

  formBtn.onclick = () => { formWrap.classList.remove("hidden"); jsonWrap.classList.add("hidden"); formBtn.classList.add("primary"); jsonBtn.classList.remove("primary"); };
  jsonBtn.onclick = () => { jsonWrap.classList.remove("hidden"); formWrap.classList.add("hidden"); jsonBtn.classList.add("primary"); formBtn.classList.remove("primary"); };

  body.append(mode, formWrap, jsonWrap, saveBar);
}

function renderFormEditor(wrap, name, data) {
  const grid = el("div", { class: "form-grid" });
  for (const f of FIELDS[name] || []) {
    const val = data[f.key];
    const field = el("div", { class: "field" + (f.type === "text" && f.key.endsWith("Path") ? " wide" : "") });
    field.appendChild(el("label", {}, f.label));
    let input;
    if (f.type === "select") {
      input = el("select", { "data-key": f.key });
      for (const opt of f.options) {
        const [v, label] = Array.isArray(opt) ? opt : [opt, opt];
        const o = el("option", { value: v }, label);
        if (String(val) === String(v)) o.selected = true;
        input.appendChild(o);
      }
    } else if (f.type === "toggle") {
      const row = el("div", { class: "toggle-row" });
      const cb = el("input", { type: "checkbox", "data-key": f.key });
      cb.checked = val === 1 || val === true;
      const label = el("label", {}, f.label);
      if (f.hint) label.appendChild(el("span", { class: "hint" }, " — " + f.hint));
      row.append(cb, label);
      grid.appendChild(row);
      continue;
    } else {
      input = el("input", { type: f.type === "number" ? "number" : "text", "data-key": f.key });
      if (f.min != null) input.min = f.min;
      if (f.max != null) input.max = f.max;
      if (f.step != null) input.step = f.step;
      if (val != null) input.value = val;
    }
    field.appendChild(input);
    if (f.hint && f.type !== "toggle") field.appendChild(el("span", { class: "hint" }, f.hint));
    grid.appendChild(field);
  }
  wrap.appendChild(grid);

  if (name === "event") {
    wrap.appendChild(el("h2", { style: "margin-top:22px" }, "Sessions"));
    const table = el("table", { class: "editor", id: "sessions-table" });
    table.innerHTML = `<thead><tr><th>Type</th><th>Day</th><th>Hour</th><th>Duration (min)</th><th>Time multiplier</th><th></th></tr></thead><tbody></tbody>`;
    wrap.appendChild(table);
    wrap.appendChild(el("div", { style: "margin-top:8px" },
      el("button", { class: "small", onclick: () => addSessionRow(data) }, "+ Add session")));
    wrap.appendChild(el("p", { class: "hint muted" }, "At least one non-race session is required, or the server will not start."));
    const sessions = Array.isArray(data.sessions) ? data.sessions : [];
    sessions.forEach((s) => addSessionRow(data, s));
    if (!sessions.length) addSessionRow(data, { sessionType: "P", dayOfWeekend: 1, hourOfDay: 17, sessionDurationMinutes: 30, timeMultiplier: 1 });
  }
}

function addSessionRow(data, s = {}) {
  const tbody = $("#sessions-table tbody");
  if (!tbody) return;
  const tr = el("tr");
  const mk = (opts, val) => {
    const sel = el("select", { class: "sess-field" });
    for (const [v, label] of opts) {
      const o = el("option", { value: v }, label);
      if (String(val) === String(v)) o.selected = true;
      sel.appendChild(o);
    }
    return sel;
  };
  const tdType = el("td"); tdType.appendChild(mk(SESSION_TYPES, s.sessionType || "P")); tdType.firstChild.dataset.role = "type";
  const tdDay = el("td"); tdDay.appendChild(mk(SESSION_DAYS, s.dayOfWeekend || 1)); tdDay.firstChild.dataset.role = "day";
  const tdHour = el("td"); const h = el("input", { type: "number", min: 0, max: 23, value: s.hourOfDay != null ? s.hourOfDay : 17 }); h.dataset.role = "hour"; tdHour.appendChild(h);
  const tdDur = el("td"); const d = el("input", { type: "number", min: 1, value: s.sessionDurationMinutes != null ? s.sessionDurationMinutes : 20 }); d.dataset.role = "dur"; tdDur.appendChild(d);
  const tdMul = el("td"); const m = el("input", { type: "number", min: 0, max: 24, value: s.timeMultiplier != null ? s.timeMultiplier : 1 }); m.dataset.role = "mul"; tdMul.appendChild(m);
  const tdDel = el("td"); tdDel.appendChild(el("button", { class: "small danger", onclick: () => tr.remove() }, "✕"));
  tr.append(tdType, tdDay, tdHour, tdDur, tdMul, tdDel);
  tbody.appendChild(tr);
}

function collectSessions() {
  return $$("#sessions-table tbody tr").map((tr) => {
    const get = (role) => tr.querySelector(`[data-role="${role}"]`);
    return {
      sessionType: get("type").value,
      dayOfWeekend: Number(get("day").value),
      hourOfDay: Number(get("hour").value),
      sessionDurationMinutes: Number(get("dur").value),
      timeMultiplier: Number(get("mul").value),
    };
  });
}

function renderEntryListEditor(wrap, data) {
  const forceRow = el("div", { class: "toggle-row", style: "max-width:420px;margin-bottom:10px" });
  const cb = el("input", { type: "checkbox", id: "forceEntryList" });
  cb.checked = data.forceEntryList === 1;
  forceRow.append(cb, el("label", {}, "Force entry list — reject drivers not on the list (private servers only)"));
  wrap.appendChild(forceRow);

  const table = el("table", { class: "editor", id: "entrylist-table" });
  table.innerHTML = `<thead><tr>
    <th>Race #</th><th>Steam64 ID</th><th>First</th><th>Last</th><th>Short</th>
    <th>Category</th><th>Car</th><th>Ballast (kg)</th><th>Restrictor (%)</th><th>Admin</th><th></th>
  </tr></thead><tbody></tbody>`;
  wrap.appendChild(table);
  wrap.appendChild(el("div", { style: "margin-top:8px" },
    el("button", { class: "small", onclick: () => addEntryRow() }, "+ Add driver entry")));
  wrap.appendChild(el("p", { class: "hint muted" },
    "Steam64 ID = the player's Steam ID with an “S” in front (e.g. S76561198000000000). Entries bypass rating requirements."));

  const entries = Array.isArray(data.entries) ? data.entries : [];
  entries.forEach((e) => addEntryRow(e));
  if (!entries.length) addEntryRow();
}

function addEntryRow(e = {}) {
  const tbody = $("#entrylist-table tbody");
  if (!tbody) return;
  const drivers = Array.isArray(e.drivers) && e.drivers.length ? e.drivers[0] : {};
  const tr = el("tr");
  const num = el("input", { type: "number", min: 1, max: 998, value: e.raceNumber != null ? e.raceNumber : "", placeholder: "auto" }); num.dataset.role = "raceNumber";
  const pid = el("input", { type: "text", value: drivers.playerID || "", placeholder: "S765611…" }); pid.dataset.role = "playerID";
  const first = el("input", { type: "text", value: drivers.firstName || "" }); first.dataset.role = "firstName";
  const last = el("input", { type: "text", value: drivers.lastName || "" }); last.dataset.role = "lastName";
  const short = el("input", { type: "text", value: drivers.shortName || "" }); short.dataset.role = "shortName";
  const cat = el("select"); cat.dataset.role = "category";
  for (const [v, label] of DRIVER_CATEGORIES) {
    const o = el("option", { value: v }, label);
    if (Number(drivers.driverCategory) === v) o.selected = true;
    cat.appendChild(o);
  }
  const car = el("select"); car.dataset.role = "car";
  for (const [v, label] of CARS) {
    const o = el("option", { value: v }, label);
    if (Number(e.forcedCarModel) === v) o.selected = true;
    car.appendChild(o);
  }
  const ballast = el("input", { type: "number", min: 0, max: 100, value: e.ballastKg != null ? e.ballastKg : 0 }); ballast.dataset.role = "ballast";
  const restrictor = el("input", { type: "number", min: 0, max: 20, value: e.restrictor != null ? e.restrictor : 0 }); restrictor.dataset.role = "restrictor";
  const admin = el("input", { type: "checkbox" }); admin.checked = e.isServerAdmin === 1; admin.dataset.role = "admin";
  const tdAdmin = el("td"); tdAdmin.appendChild(admin);
  const tdDel = el("td"); tdDel.appendChild(el("button", { class: "small danger", onclick: () => tr.remove() }, "✕"));
  tr.append(
    el("td", {}, num), el("td", {}, pid), el("td", {}, first), el("td", {}, last), el("td", {}, short),
    el("td", {}, cat), el("td", {}, car), el("td", {}, ballast), el("td", {}, restrictor), tdAdmin, tdDel,
  );
  tbody.appendChild(tr);
}

function renderBoPEditor(wrap, data) {
  const table = el("table", { class: "editor", id: "bop-table" });
  table.innerHTML = `<thead><tr><th>Track</th><th>Car</th><th>Ballast (kg)</th><th>Restrictor (%)</th><th></th></tr></thead><tbody></tbody>`;
  wrap.appendChild(table);
  wrap.appendChild(el("div", { style: "margin-top:8px" },
    el("button", { class: "small", onclick: () => addBoPRow() }, "+ Add BoP entry")));
  wrap.appendChild(el("p", { class: "hint muted" },
    "Each row applies ballast/restrictor when both the track and car match. Values are additive on top of the entry list."));
  const entries = Array.isArray(data.entries) ? data.entries : [];
  entries.forEach((e) => addBoPRow(e));
  if (!entries.length) addBoPRow();
}

function addBoPRow(e = {}) {
  const tbody = $("#bop-table tbody");
  if (!tbody) return;
  const tr = el("tr");
  const track = el("select");
  for (const t of TRACKS) {
    const o = el("option", { value: t }, t);
    if (e.track === t) o.selected = true;
    track.appendChild(o);
  }
  track.dataset.role = "track";
  const car = el("select"); car.dataset.role = "car";
  for (const [v, label] of CARS.filter(([v]) => v >= 0)) {
    const o = el("option", { value: v }, label);
    if (Number(e.carModel) === v) o.selected = true;
    car.appendChild(o);
  }
  const ballast = el("input", { type: "number", min: 0, value: e.ballastKg != null ? e.ballastKg : 0 }); ballast.dataset.role = "ballast";
  const restrictor = el("input", { type: "number", min: 0, max: 20, value: e.restrictor != null ? e.restrictor : 0 }); restrictor.dataset.role = "restrictor";
  const tdDel = el("td"); tdDel.appendChild(el("button", { class: "small danger", onclick: () => tr.remove() }, "✕"));
  tr.append(el("td", {}, track), el("td", {}, car), el("td", {}, ballast), el("td", {}, restrictor), tdDel);
  tbody.appendChild(tr);
}

/* ---------- collect form values into the data object ---------- */
function collectForm(name, data) {
  const out = { ...data }; // keep unknown keys
  const body = $("#body-" + tabIdForFile(name));
  if (name === "entrylist") {
    out.forceEntryList = $("#forceEntryList")?.checked ? 1 : 0;
    out.entries = $$("#entrylist-table tbody tr").map((tr) => {
      const get = (role) => tr.querySelector(`[data-role="${role}"]`);
      const entry = {
        drivers: [{ playerID: get("playerID").value.trim() }],
        raceNumber: get("raceNumber").value ? Number(get("raceNumber").value) : -1,
        forcedCarModel: Number(get("car").value),
        overrideDriverInfo: 0,
        isServerAdmin: get("admin").checked ? 1 : 0,
      };
      const d = entry.drivers[0];
      if (get("firstName").value) { d.firstName = get("firstName").value; d.lastName = get("lastName").value; d.shortName = get("shortName").value; d.driverCategory = Number(get("category").value); }
      const b = Number(get("ballast").value); if (b) entry.ballastKg = b;
      const r = Number(get("restrictor").value); if (r) entry.restrictor = r;
      return entry;
    }).filter((e) => e.drivers[0].playerID || e.raceNumber !== -1 || e.forcedCarModel !== -1);
    return out;
  }
  if (name === "bop") {
    out.entries = $$("#bop-table tbody tr").map((tr) => {
      const get = (role) => tr.querySelector(`[data-role="${role}"]`);
      return { track: get("track").value, carModel: Number(get("car").value), ballastKg: Number(get("ballast").value), restrictor: Number(get("restrictor").value) };
    });
    return out;
  }
  for (const f of FIELDS[name] || []) {
    const node = body.querySelector(`[data-key="${f.key}"]`);
    if (!node) continue;
    if (f.type === "toggle") out[f.key] = node.checked ? 1 : 0;
    else if (f.type === "number") out[f.key] = node.value === "" ? null : Number(node.value);
    else out[f.key] = node.value;
    if (out[f.key] === null) delete out[f.key];
  }
  if (name === "event") out.sessions = collectSessions();
  // clean nulls
  for (const k of Object.keys(out)) if (out[k] === null) delete out[k];
  return out;
}

function tabIdForFile(file) {
  const tab = CONFIG_TABS.find((t) => t.file === file);
  return tab ? tab.id : file;
}

/* ============================================================
   Dashboard
   ============================================================ */
async function loadDashboard() {
  try {
    const live = await api("/api/live");
    const cards = $("#live-cards");
    cards.innerHTML = "";
    const ev = live.current?.event || {};
    const st = live.current?.settings || {};
    const sess = (ev.sessions || []).map((s) => `${s.sessionType} ${s.hourOfDay}:00`).join(", ") || "—";
    cards.append(
      liveCard("Track", ev.track || "—", `${ev.ambientTemp != null ? ev.ambientTemp + "°C" : ""} ${ev.rain > 0 ? "· rain" : ""}`),
      liveCard("Server", st.serverName || "—", st.carGroup || ""),
      liveCard("Clients online", live.clients_online != null ? String(live.clients_online) : "—", "from server log"),
      liveCard("Results collected", String(live.results_count ?? 0), live.results_count ? "view in Results tab" : "enable dump leaderboards"),
    );
    const log = $("#log-output");
    log.textContent = (live.log_tail || []).join("\n") || "no log lines yet";
    log.scrollTop = log.scrollHeight;

    // recent results shortcuts
    try {
      const { results } = await api("/api/live/results");
      const box = $("#recent-results");
      if (results.length) {
        box.innerHTML = "";
        box.className = "row";
        for (const name of results.slice(0, 5)) {
          box.appendChild(el("button", { class: "small", onclick: () => { showTab("results"); setTimeout(() => viewResult(name), 300); } }, name));
        }
      } else {
        box.innerHTML = "none yet — enable “dump leaderboards” in Server settings to collect them";
        box.className = "muted";
      }
    } catch { /* results list is optional on the dashboard */ }
  } catch (e) {
    $("#live-cards").innerHTML = `<div class="card">⚠ ${e.message}</div>`;
  }
  loadDockerStatus();
}

function liveCard(label, value, sub) {
  return el("div", { class: "card" },
    el("div", { class: "label" }, label),
    el("div", { class: "value" }, value),
    el("div", { class: "sub" }, sub || ""));
}

async function loadDockerStatus() {
  const box = $("#docker-status");
  try {
    const s = await api("/api/docker/status");
    if (s.ok) {
      box.innerHTML = `<span class="dot ${s.running ? "ok" : "bad"}"></span>${s.container}: <strong>${s.status}</strong>`;
    } else {
      box.innerHTML = `<span class="dot warn"></span>${s.error}${s.hint ? " — " + s.hint : ""}`;
    }
  } catch (e) {
    box.textContent = "⚠ " + e.message;
  }
}

/* ============================================================
   Presets
   ============================================================ */
async function loadPresets() {
  const body = $("#body-presets");
  body.innerHTML = "";
  const savePanel = el("div", { class: "panel" });
  const nameInput = el("input", { type: "text", placeholder: "preset name, e.g. league-night" });
  const labelInput = el("input", { type: "text", placeholder: "display label, e.g. League Night" });
  const saveBtn = el("button", { class: "primary" }, "Save current server config as preset");
  saveBtn.onclick = async () => {
    const name = nameInput.value.trim();
    if (!name) { toast("Give the preset a name", "err"); return; }
    try {
      const all = await api("/api/config");
      await api("/api/presets", { method: "POST", body: JSON.stringify({ name, label: labelInput.value.trim() || name, configs: all }) });
      toast("Preset saved", "ok");
      loadPresets();
    } catch (e) { toast("Save failed: " + e.message, "err"); }
  };
  savePanel.append(
    el("h2", {}, "Save a preset"),
    el("p", { class: "hint muted" }, "Snapshots the server's current config files. Applying a preset merges its sections into the live config."),
    el("div", { class: "row" }, nameInput, labelInput, saveBtn),
  );
  body.appendChild(savePanel);

  const listPanel = el("div", { class: "panel" });
  listPanel.appendChild(el("h2", {}, "Saved presets"));
  try {
    const { presets } = await api("/api/presets");
    if (!presets.length) listPanel.appendChild(el("p", { class: "muted" }, "No presets yet."));
    for (const p of presets) {
      const card = el("div", { class: "preset-card" });
      const info = el("div");
      info.appendChild(el("strong", {}, p.label || p.name));
      info.appendChild(el("div", { class: "chips" }, ...(p.configs ? Object.keys(p.configs).map((s) => el("span", { class: "chip" }, s)) : [])));
      const actions = el("div", { class: "row" });
      actions.appendChild(el("button", { class: "small primary", onclick: () => applyPreset(p.name) }, "Apply"));
      actions.appendChild(el("button", { class: "small danger", onclick: () => deletePreset(p.name) }, "Delete"));
      card.append(info, actions);
      listPanel.appendChild(card);
    }
  } catch (e) {
    listPanel.appendChild(el("p", { class: "muted" }, "⚠ " + e.message));
  }
  body.appendChild(listPanel);
}

async function applyPreset(name) {
  try {
    const res = await api(`/api/presets/${encodeURIComponent(name)}/apply`, { method: "POST" });
    toast(`Applied preset — updated: ${(res.applied || []).join(", ")}`, "ok");
    for (const k of Object.keys(loadedData)) delete loadedData[k];
    const active = $(".tab.active");
    if (active) { const id = active.id.replace("tab-", ""); const tab = CONFIG_TABS.find((t) => t.id === id); if (tab?.file) loadConfig(tab.file, id); }
  } catch (e) { toast("Apply failed: " + e.message, "err"); }
}

async function deletePreset(name) {
  if (!confirm(`Delete preset "${name}"?`)) return;
  try { await api(`/api/presets/${encodeURIComponent(name)}`, { method: "DELETE" }); toast("Preset deleted", "ok"); loadPresets(); }
  catch (e) { toast("Delete failed: " + e.message, "err"); }
}

/* ============================================================
   Results
   ============================================================ */
async function loadResults() {
  const body = $("#body-results");
  body.innerHTML = "";
  const panel = el("div", { class: "panel" });
  panel.appendChild(el("h2", {}, "Session results"));
  try {
    const { results } = await api("/api/live/results");
    if (!results.length) {
      panel.appendChild(el("p", { class: "muted" }, "No results yet. Turn on “Dump leaderboards” in Server settings — the server then writes a JSON file after every finished session."));
    }
    for (const name of results) {
      const btn = el("button", { class: "small", style: "margin:0 6px 6px 0", onclick: () => viewResult(name) }, name);
      panel.appendChild(btn);
    }
  } catch (e) {
    panel.appendChild(el("p", { class: "muted" }, "⚠ " + e.message));
  }
  body.appendChild(panel);
  body.appendChild(el("div", { class: "panel", id: "result-detail" }));
}

async function viewResult(name) {
  const detail = $("#result-detail");
  detail.innerHTML = '<p class="muted">loading…</p>';
  try {
    const d = await api("/api/live/results/" + encodeURIComponent(name));
    detail.innerHTML = "";
    detail.appendChild(el("h2", {}, `${d.sessionType || "?"} session — ${d.trackName || "?"}`));
    const board = d.sessionResult?.leaderboard || d.leaderboard || [];
    if (Array.isArray(board) && board.length) {
      const table = el("table", { class: "editor" });
      table.innerHTML = "<thead><tr><th>Pos</th><th>Best lap</th><th>Last lap</th><th>Total time</th><th>Laps</th></tr></thead><tbody></tbody>";
      const tbody = table.querySelector("tbody");
      board.forEach((row, i) => {
        const t = row.timing || {};
        const tr = el("tr");
        tr.append(
          el("td", {}, String(i + 1)),
          el("td", {}, fmtLap(t.bestLap)),
          el("td", {}, fmtLap(t.lastLap)),
          el("td", {}, fmtLap(t.totalTime)),
          el("td", {}, t.lapCount != null ? String(t.lapCount) : "—"),
        );
        tbody.appendChild(tr);
      });
      detail.appendChild(table);
    } else {
      detail.appendChild(el("pre", { class: "output" }, JSON.stringify(d, null, 2)));
    }
  } catch (e) {
    detail.innerHTML = `<p class="muted">⚠ ${e.message}</p>`;
  }
}

/* ============================================================
   Wire up
   ============================================================ */
buildNav();
showTab("dashboard");
loadDashboard();

document.addEventListener("click", async (ev) => {
  const t = ev.target;
  if (t.dataset.docker) {
    try {
      const res = await api("/api/docker", { method: "POST", body: JSON.stringify({ action: t.dataset.docker }) });
      toast(res.ok ? `${t.dataset.docker} sent to game container` : `⚠ ${res.error}`, res.ok ? "ok" : "err");
      setTimeout(loadDockerStatus, 1500);
    } catch (e) { toast("Docker action failed: " + e.message, "err"); }
  }
  if (t.id === "btn-results-go") showTab("results");
});

$("#log-auto").onchange = (ev) => {
  clearInterval(liveTimer);
  if (ev.target.checked) liveTimer = setInterval(loadDashboard, 5000);
};