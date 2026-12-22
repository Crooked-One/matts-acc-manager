"use strict";

/* ============================================================
   Matt's ACC Manager — GUI logic (v0.3.0)
   ============================================================ */

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

/* ---------- reference data (from Kunos Server Admin Handbook) ---------- */
const TRACKS = [
  "barcelona", "brands_hatch", "cota", "donington", "hungaroring", "imola",
  "indianapolis", "kyalami", "laguna_seca", "misano", "monza",
  "mount_panorama", "nurburgring", "nurburgring_24h", "oulton_park",
  "paul_ricard", "red_bull_ring", "silverstone", "snetterton", "spa",
  "suzuka", "valencia", "watkins_glen", "zandvoort", "zolder",
];
const CARS = [
  [-1, "Any (driver chooses)"], [50, "Alpine A110 GT4"], [20, "AMR V8 Vantage (2019)"],
  [51, "AMR V8 Vantage GT4"], [12, "Aston Martin V12 Vantage GT3"], [3, "Audi R8 LMS"],
  [19, "Audi R8 LMS Evo (2019)"], [80, "Audi R8 LMS GT2"], [31, "Audi R8 LMS GT3 evo II"],
  [52, "Audi R8 LMS GT4"], [11, "Bentley Continental GT3 2016"],
  [8, "Bentley Continental GT3 2018"], [27, "BMW M2 CS Racing"], [30, "BMW M4 GT3"],
  [53, "BMW M4 GT4"], [7, "BMW M6 GT3"], [55, "Chevrolet Camaro GT4"], [32, "Ferrari 296 GT3"],
  [26, "Ferrari 488 Challenge Evo"], [2, "Ferrari 488 GT3"], [24, "Ferrari 488 GT3 Evo 2020"],
  [36, "Ford Mustang GT3"], [56, "Ginetta G55 GT4"], [21, "Honda NSX Evo (2019)"],
  [17, "Honda NSX GT3"], [14, "Jaguar G3"], [57, "KTM X-Bow GT4"], [82, "KTM XBOW GT2"],
  [13, "Lamborghini Gallardo R-EX"], [16, "Lamborghini Huracan Evo (2019)"],
  [33, "Lamborghini Huracan Evo2"], [4, "Lamborghini Huracan GT3"],
  [29, "Lamborghini Huracán Super Trofeo EVO2"], [18, "Lamborghini Huracan SuperTrofeo"],
  [15, "Lexus RC F GT3"], [58, "Maserati MC GT4"], [83, "Maserati MC20 GT2"],
  [59, "McLaren 570S GT4"], [5, "McLaren 650S GT3"], [22, "McLaren 720S GT3 (2019)"],
  [35, "McLaren 720S GT3 Evo 2023"], [84, "Mercedes AMG GT2"], [1, "Mercedes-AMG GT3"],
  [25, "Mercedes-AMG GT3 2020"], [60, "Mercedes-AMG GT4"], [10, "Nissan GT-R Nismo GT3 2017"],
  [6, "Nissan GT-R Nismo GT3 2018"], [61, "Porsche 718 Cayman GT4"],
  [85, "Porsche 911 GT2 RS CS Evo"], [28, "Porsche 911 GT3 Cup (Type 992)"],
  [23, "Porsche 911II GT3 R (2019)"], [86, "Porsche 935"], [0, "Porsche 991 GT3 R"],
  [9, "Porsche 991II GT3 Cup"], [34, "Porsche 992 GT3 R"],
];
const BOP_CARS = CARS.filter(([v]) => v >= 0); // a BoP row needs one car, not "Any"
const SESSION_DAYS = [[1, "Friday"], [2, "Saturday"], [3, "Sunday"]];
const SESSION_TYPES = [["P", "Practice"], ["Q", "Qualifying"], ["R", "Race"]];
const DRIVER_CATEGORIES = [[0, "Bronze"], [1, "Silver"], [2, "Gold"], [3, "Platinum"]];
/* NationalityEnum of the Kunos broadcasting SDK. */
const NATIONALITIES = [
  [0, "Any"], [49, "Andorra"], [14, "Argentina"], [28, "Armenia"], [41, "Australia"],
  [9, "Austria"], [50, "Azerbaijan"], [79, "Bahrain"], [7, "Belgium"], [17, "Brazil"],
  [51, "Bulgaria"], [34, "Canada"], [82, "Chile"], [35, "China"], [81, "Chinese Taipei"],
  [47, "Colombia"], [33, "Croatia"], [52, "Cuba"], [53, "Czech Republic"], [32, "Denmark"],
  [54, "Estonia"], [31, "Finland"], [3, "France"], [55, "Georgia"], [2, "Germany"],
  [5, "Great Britain"], [22, "Greece"], [46, "Hong Kong"], [6, "Hungary"], [56, "India"],
  [38, "Indonesia"], [78, "Iran"], [16, "Ireland"], [57, "Israel"], [1, "Italy"], [58, "Jamaica"],
  [48, "Japan"], [45, "Kuwait"], [59, "Latvia"], [27, "Lebanon"], [60, "Lithuania"],
  [44, "Luxembourg"], [61, "Macau"], [84, "Madagascar"], [62, "Malaysia"], [29, "Mexico"],
  [15, "Monaco"], [63, "Nepal"], [12, "Netherlands"], [64, "New Caledonia"], [40, "New Zealand"],
  [65, "Nigeria"], [66, "Northern Ireland"], [24, "Norway"], [21, "Oman"],
  [67, "Papua New Guinea"], [68, "Philippines"], [13, "Poland"], [36, "Portugal"],
  [19, "Puerto Rico"], [69, "Qatar"], [70, "Romania"], [10, "Russia"], [42, "San Marino"],
  [23, "Saudi Arabia"], [71, "Scotland"], [72, "Serbia"], [37, "Singapore"], [20, "Slovakia"],
  [73, "Slovenia"], [18, "South Africa"], [26, "South Korea"], [4, "Spain"], [30, "Sweden"],
  [8, "Switzerland"], [74, "Taiwan"], [11, "Thailand"], [25, "Turkey"], [75, "Ukraine"],
  [43, "United Arab Emirates"], [83, "Uruguay"], [39, "USA"], [76, "Venezuela"], [77, "Wales"],
  [80, "Zimbabwe"],
];
const CLOUD_LEVELS = [
  [0, "Clear"], [0.1, "Mostly Clear"], [0.2, "Fair"], [0.3, "Light Clouds"],
  [0.4, "Scattered Clouds"], [0.5, "Partly Cloudy"], [0.6, "Broken Clouds"],
  [0.7, "Mostly Cloudy"], [0.8, "Cloudy"], [0.9, "Mainly Overcast"], [1, "Overcast"],
];

/* ---------- field schemas per config section ---------- */
const FIELDS = {
  settings: [
    { key: "serverName", label: "Server Name", type: "text", hint: "Shown in the in-game server list — give it a distinctive name so drivers can find it" },
    { key: "carGroup", label: "Car Group", type: "select", options: ["FreeForAll", "GT3", "GT4", "GT2", "GTC", "TCX"], hint: "Which car classes may join; FreeForAll allows everything" },
    { key: "maxCarSlots", label: "Max Car Slots", type: "number", min: 1, hint: "Cars the server can hold — capped at 30 on public servers; the track's pit slots may override this" },
    { key: "password", label: "Join Password", type: "text", hint: "Empty = public server (visible in the lobby, 30-car cap). A password makes it private and unlocks race rules & assists" },
    { key: "adminPassword", label: "Admin Password", type: "text", hint: "Drivers type /admin <password> in chat to unlock admin commands" },
    { key: "spectatorPassword", label: "Spectator Password", type: "text", hint: "Empty = no spectator gate. Spectators don't occupy a car or pit slot" },
    { key: "safetyRatingRequirement", label: "Min Safety Rating", type: "number", min: -1, max: 99, hint: "-1 = no requirement" },
    { key: "racecraftRatingRequirement", label: "Min Racecraft Rating", type: "number", min: -1, max: 99, hint: "-1 = no requirement" },
    { key: "trackMedalsRequirement", label: "Min Track Medals", type: "number", min: -1, max: 3, hint: "Medals earned on this track, up to 3; 0 = no requirement" },
    { key: "dumpLeaderboards", label: "Dump Leaderboards", type: "toggle", hint: "Write a results JSON after each finished session — powers the Results tab" },
    { key: "dumpEntryList", label: "Dump Entry List", type: "toggle", hint: "Write the entry list to a JSON file after each session" },
    { key: "isRaceLocked", label: "Lock Race Settings", type: "toggle", hint: "Drivers keep their car once joined" },
    { key: "isPrePhaseLocked", label: "Lock Pre-Race Phase", type: "toggle", hint: "Lock car and setup choices during the pre-race phase" },
    { key: "doDriverSwapBroadcast", label: "Broadcast Driver Swaps", type: "toggle", hint: "Announce driver swaps to all drivers" },
    { key: "shortFormationLap", label: "Short Formation Lap", type: "toggle", hint: "Use a shortened formation lap before the race" },
    { key: "formationLapType", label: "Formation Lap Type", type: "number", min: 0, max: 5, hint: "3 = default, with position control; 0 = old limiter lap; 1 = free, private servers only. The handbook does not describe other values" },
    { key: "allowAutoDQ", label: "Auto Disqualify", type: "toggle", dflt: 1, hint: "1 = rule-breakers are disqualified automatically; 0 = they get a 30s Stop&Go penalty with three laps to use /dq or /clear" },
    { key: "randomizeTrackWhenEmpty", label: "Randomize Track When Empty", type: "toggle", dflt: 0, hint: "Switch to a random track when the last driver leaves (resets to the first session)" },
    { key: "ignorePrematureDisconnects", label: "Ignore Premature Disconnects", type: "toggle", dflt: 1, hint: "Keep on — stops drivers losing connections at random (Kunos recommends leaving this on)" },
    { key: "latencyStrategy", label: "Latency Strategy", type: "number", hint: "0 = default" },
    { key: "centralEntryListPath", label: "Central Entry List Path", type: "text", hint: "Optional override for cfg/entrylist.json — share one roster across servers" },
  ],
  configuration: [
    { key: "udpPort", label: "UDP Port", type: "number", min: 1, max: 65535, hint: "Car position streaming & ping" },
    { key: "tcpPort", label: "TCP Port", type: "number", min: 1, max: 65535, hint: "Connection handshake; must match the port published by the game container" },
    { key: "maxConnections", label: "Max Connections", type: "number", min: 1, hint: "Drivers + spectators that may connect" },
    { key: "registerToLobby", label: "Register to Lobby", type: "toggle", hint: "1 = visible in the in-game server list" },
    { key: "lanDiscovery", label: "LAN Discovery", type: "toggle", hint: "Allow LAN discovery broadcasts (UDP 8999)" },
  ],
  event: [
    { key: "track", label: "Track", type: "select", options: TRACKS, hint: "Circuit the weekend runs on" },
    { key: "ambientTemp", label: "Ambient Temperature (°C)", type: "number", hint: "Baseline air temperature; track temperature is simulated from this" },
    { key: "cloudLevel", label: "Cloud Level", type: "select", options: CLOUD_LEVELS, hint: "From Clear to Overcast; large impact on rain chances (works together with weather randomness)" },
    { key: "rain", label: "Rain", type: "number", min: 0, max: 1, step: 0.1, hint: "0.0 dry … 1.0 heavy; the static level when weather randomness is 0" },
    { key: "weatherRandomness", label: "Weather Randomness", type: "select", options: [
      [0, "0 — static weather"], [1, "1 — realistic"], [2, "2 — realistic"], [3, "3 — realistic"],
      [4, "4 — realistic"], [5, "5 — dramatic"], [6, "6 — dramatic"], [7, "7 — dramatic"],
    ], hint: "0 = static, 1-4 realistic, 5-7 sensational" },
    { key: "preRaceWaitingTimeSeconds", label: "Pre-Race Waiting (s)", type: "number", min: 5, hint: "Preparation time before the race starts. The handbook asks for at least 30s" },
    { key: "sessionOverTimeSeconds", label: "Session Over-Time (s)", type: "number", min: 0, hint: "Grace period after the timer hits 0:00" },
    { key: "postQualySeconds", label: "Post-Qualify (s)", type: "number", min: 0, hint: "Time between the last qualifier finishing and race start" },
    { key: "postRaceSeconds", label: "Post-Race (s)", type: "number", min: 0, hint: "Time after the race before the next weekend starts" },
    { key: "metaData", label: "Meta Data", type: "text", hint: "Free text, passed to result outputs" },
  ],
  eventRules: [
    { key: "qualifyStandingType", label: "Qualifying Standing", type: "select", options: [[1, "Fastest lap"], [2, "Average lap"]], hint: "How the grid is ordered from qualifying results" },
    { key: "pitWindowLengthSec", label: "Pit Window (s)", type: "number", min: -1, hint: "-1 = open pit lane" },
    { key: "driverStintTimeSec", label: "Driver Stint (s)", type: "number", min: -1, hint: "Maximum time one driver may stint; -1 = unlimited" },
    { key: "mandatoryPitstopCount", label: "Mandatory Pit Stops", type: "number", min: 0, hint: "Pit stops required during the race" },
    { key: "maxTotalDrivingTime", label: "Max Total Driving Time (s)", type: "number", min: -1, hint: "Total driving time cap per car; -1 = unlimited" },
    { key: "maxDriversCount", label: "Max Drivers per Car", type: "number", min: -1, hint: "Drivers sharing one car (endurance)" },
    { key: "isRefuellingAllowedInRace", label: "Refuelling Allowed", type: "toggle", hint: "Drivers may refuel during pit stops" },
    { key: "isRefuellingTimeFixed", label: "Refuelling Time Fixed", type: "toggle", hint: "Fixed refuelling time instead of proportional to fuel added" },
    { key: "isMandatoryPitstopRefuellingRequired", label: "Pit Stop Must Refuel", type: "toggle", hint: "Every mandatory pit stop must include refuelling" },
    { key: "isMandatoryPitstopTyreChangeRequired", label: "Pit Stop Must Change Tyres", type: "toggle", hint: "Every mandatory pit stop must include a tyre change" },
    { key: "isMandatoryPitstopSwapDriverRequired", label: "Pit Stop Must Swap Driver", type: "toggle", hint: "Every mandatory pit stop must include a driver swap" },
    { key: "tyreSetCount", label: "Tyre Set Count", type: "number", min: 1, hint: "Tyre sets available per car for the weekend" },
  ],
  assistRules: [
    { key: "stabilityControlLevelMax", label: "Max Stability Control", type: "number", min: 0, max: 100, hint: "Highest stability control level drivers may use (0-100)" },
    { key: "disableAutosteer", label: "Disable Autosteer", type: "toggle", hint: "Drivers must steer manually" },
    { key: "disableAutoLights", label: "Disable Automatic Lights", type: "toggle", hint: "Drivers must manage lights manually" },
    { key: "disableAutoWiper", label: "Disable Automatic Wipers", type: "toggle", hint: "Drivers must manage wipers manually" },
    { key: "disableAutoEngineStart", label: "Disable Automatic Engine Start", type: "toggle", hint: "Drivers must start the engine manually" },
    { key: "disableAutoPitLimiter", label: "Disable Pit Limiter", type: "toggle", hint: "Drivers must manage the pit limiter manually" },
    { key: "disableAutoGear", label: "Disable Automatic Gears", type: "toggle", hint: "Drivers must shift gears manually" },
    { key: "disableAutoClutch", label: "Disable Automatic Clutch", type: "toggle", hint: "Drivers must operate the clutch manually" },
    { key: "disableIdealLine", label: "Disable Ideal Line", type: "toggle", hint: "Turn off the ideal racing line assist" },
  ],
};

/* Fields of the rows in lists. The tables and cards take their labels from here, and so do the
   comparisons in the save dialog and in a preset's Preview. */
const SESSION_FIELDS = [
  { key: "sessionType", label: "Type", options: SESSION_TYPES, hint: "P = Practice, Q = Qualifying, R = Race" },
  { key: "dayOfWeekend", label: "Day", options: SESSION_DAYS, hint: "Which weekend day the session runs on — affects grip and weather simulation" },
  { key: "hourOfDay", label: "Hour", hint: "Session start hour (0-23)" },
  { key: "sessionDurationMinutes", label: "Duration (min)", hint: "Session length in minutes" },
  { key: "timeMultiplier", label: "Time Multiplier", hint: "How fast session time advances relative to real time (0-24)" },
];
const DRIVER_FIELDS = [
  { key: "playerID", label: "Steam64 ID", hint: "Player's Steam ID with an 'S' in front, e.g. S76561198000000000" },
  { key: "firstName", label: "First Name", hint: "Used when overriding driver info" },
  { key: "lastName", label: "Last Name", hint: "Used when overriding driver info" },
  { key: "shortName", label: "Short Name", hint: "In-car HUD name, used when overriding driver info" },
  { key: "driverCategory", label: "Category", options: DRIVER_CATEGORIES, hint: "Driver rating category (bronze to platinum)" },
  { key: "nationality", label: "Nationality", options: NATIONALITIES, hint: "Not in the Kunos handbook, so the game may ignore it" },
];
const ENTRY_FIELDS = [
  { key: "raceNumber", label: "Race Number", hint: "1–998, blank = driver picks" },
  { key: "forcedCarModel", label: "Car", options: CARS },
  { key: "ballastKg", label: "Ballast (kg)", hint: "-40 to 100" },
  { key: "restrictor", label: "Restrictor (%)", hint: "0–20" },
  { key: "defaultGridPosition", label: "Grid Position", hint: "blank = auto without qualy" },
  { key: "customCar", label: "Custom Car", hint: "livery file in cfg/cars/" },
  { key: "overrideCarModelForCustomCar", label: "Override Custom Car Model", options: [[1, "On"], [0, "Off"], [undefined, "Default (On)"]], flag: true,
    hint: "Only used with a Custom Car. On: everyone drives the car model in that file. Off: the driver picks the car, and only the team name and livery are applied." },
  { key: "overrideDriverInfo", label: "Override Driver Info", type: "toggle", hint: "Use the names and category below instead of the player's own" },
  { key: "isServerAdmin", label: "Server Admin", type: "toggle", hint: "Automatically elevated to server admin when this driver joins" },
  { key: "drivers", fields: DRIVER_FIELDS },
];
const BOP_FIELDS = [
  { key: "track", label: "Track", options: TRACKS, hint: "Circuit this BoP entry applies to" },
  { key: "carModel", label: "Car", options: BOP_CARS, hint: "Car model this BoP entry applies to" },
  { key: "ballastKg", label: "Ballast (kg)", hint: "Kilograms added for this track/car combination" },
  { key: "restrictor", label: "Restrictor (%)", hint: "Engine power reduction in %" },
];
const FORCE_ENTRY_LIST = { key: "forceEntryList", label: "Force Entry List", type: "toggle", hint: "Reject drivers not on the list — private servers only" };

/* Every setting of a file that the form has a label for. `fields`: the settings of a row in a list. */
const fieldsOf = (file) => [...(FIELDS[file] || []), ...({
  event: [{ key: "sessions", fields: SESSION_FIELDS }],
  entrylist: [FORCE_ENTRY_LIST, { key: "entries", fields: ENTRY_FIELDS }],
  bop: [{ key: "entries", fields: BOP_FIELDS }],
}[file] || [])];
/* The options of a field as [[value, label], …]. */
const optionsOf = (field) => field.options.map((o) => (Array.isArray(o) ? o : [o, prettyName(o)]));
/* Labels of a table's columns. The texts are ours, so they may go in as HTML. */
const headCells = (fields) => fields.map((f) => `<th>${f.label} ${tipHtml(f.hint)}</th>`).join("");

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
  { id: "account", label: "Account", icon: "🔐", file: null },
];

const loadedData = {}; // file name -> last loaded JSON
const unsavedIn = {}; // file name -> function: does its tab hold changes that were not saved?
const notSaved = {}; // file name -> lists of changes that were taken out of its tab, see notSavedBox()
let liveTimer = null;

/* ---------- helpers ---------- */
function toast(msg, kind = "ok") {
  const t = $("#toast");
  t.textContent = msg;
  t.className = "toast " + kind;
  clearTimeout(t._h);
  t._h = setTimeout(() => (t.className = "toast hidden"), 3500);
}

/* `withVersion`: answer { body, version }, for a config file. */
async function api(path, opts = {}, withVersion = false) {
  const r = await fetch(path, { headers: { "Content-Type": "application/json" }, ...opts });
  if (r.status === 401) { window.location.href = "/login"; throw Object.assign(new Error("Not authenticated"), { status: 401 }); }
  const body = await r.json().catch(() => {
    // Data that was asked for must not be taken as empty: a form would show it as empty settings.
    // After a write there is nothing to show, and a good status is taken as done.
    if (r.ok && (opts.method || "GET") === "GET") throw new Error("The server's reply could not be read");
    return {};
  });
  if (!r.ok) throw apiError(r.status, body);
  return withVersion ? { body, version: r.headers?.get("X-Config-Version") } : body;
}

/* Turn an error answer into an Error. A detail object carries a problem list, an unreadable file,
   or what was changed in the file since it was loaded. */
function apiError(status, body) {
  const d = body.detail;
  const obj = d && typeof d === "object" && !Array.isArray(d) ? d : null;
  const msg = obj ? obj.message : Array.isArray(d) ? "The request was not valid" : d;
  const err = new Error(msg || body.error || `HTTP ${status}`);
  err.status = status;
  err.problems = obj?.problems || null;
  err.count = obj?.count || 0;
  err.unreadable = obj?.unreadable || null;
  err.changed = obj?.changed || null;
  return err;
}

/* Label of a config file's tab, e.g. "configuration" -> "Network". */
function configLabel(file) {
  const tab = CONFIG_TABS.find((t) => t.file === file);
  return tab ? tab.label : file;
}

/* One line per problem: "<tab> — <setting>: <message>". `count` can be larger than the list. */
function problemList(problems, count, label = sectionLabel) {
  const list = el("ul", { class: "problem-list" });
  for (const p of problems) {
    list.appendChild(el("li", {}, el("strong", {}, label(p.section)),
      p.setting ? ` — ${p.setting}: ${p.message}` : `: ${p.message}`));
  }
  if (count > problems.length) list.appendChild(el("li", { class: "muted" }, `…and ${count - problems.length} more`));
  return list;
}

/* Modal dialog listing the problems of a refused request. Removes itself when closed. */
function showProblems(title, err, footer = "", label = sectionLabel) {
  const closeBtn = el("button", { type: "button", class: "primary", onclick: () => dialog.close() }, "Close");
  const dialog = el("dialog", { class: "import-dialog problems-dialog", "aria-labelledby": "problems-title" },
    el("h2", { id: "problems-title" }, title),
    el("p", {}, err.message),
    problemList(err.problems || [], err.count || 0, label),
    footer ? el("p", { class: "muted" }, footer) : null,
    el("div", { class: "dialog-actions" }, closeBtn));
  dialog.addEventListener("close", () => dialog.remove());
  document.body.appendChild(dialog);
  dialog.showModal();
  closeBtn.focus();
}

/* Select one line (from 1) of a textarea and scroll to it. The textarea must be visible. */
function selectLine(ta, line) {
  const lines = ta.value.split("\n");
  const n = Math.min(Math.max(line, 1), lines.length);
  const start = lines.slice(0, n - 1).reduce((sum, l) => sum + l.length + 1, 0);
  ta.focus();
  ta.setSelectionRange(start, start + lines[n - 1].length);
  const lh = parseFloat(getComputedStyle(ta).lineHeight) || 18;
  ta.scrollTop = Math.max(0, (n - 1) * lh - ta.clientHeight / 3);
}

/* The line a JSON.parse error points at, or null when the browser does not say. */
function jsonErrorLine(text, message) {
  let m = /line (\d+) column \d+/.exec(message);
  if (m) return Number(m[1]);
  m = /position (\d+)/.exec(message);
  return m ? text.slice(0, Number(m[1])).split("\n").length : null;
}

/* Top-level keys of `before` that `after` no longer has. */
function removedKeys(before, after) {
  if (!before || typeof before !== "object" || !after || typeof after !== "object" || Array.isArray(after)) return [];
  return Object.keys(before).filter((k) => !(k in after));
}

/* Pretty display name for list values: "mount_panorama" -> "Mount Panorama".
   Values already in human form (e.g. "FreeForAll") pass through unchanged. */
function prettyName(s) {
  const str = String(s);
  if (!str.includes("_") && str !== str.toLowerCase()) return str;
  return str
    .toLowerCase()
    .split("_")
    .map((w) => w.replace(/(^|[^a-z])([a-z])/g, (_, p, c) => p + c.toUpperCase()))
    .join(" ");
}

/* "league-night" / "league night" -> "League Night" (default display labels) */
function titleCase(s) {
  return s.replace(/[-_]+/g, " ").trim().replace(/\s+/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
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

/* `value` as a list with these options reads it. In a list of numbers, a number written as
   text is that number; null counts as missing. Everything else stays as it is. */
function listValue(options, value) {
  if (value === null) return undefined;
  const numeric = typeof options[0][0] === "number";
  return numeric && typeof value === "string" && /^\s*-?\d+(\.\d+)?\s*$/.test(value) ? Number(value) : value;
}

/* Label of a value that no option has, e.g. "red_bull_ring (Custom Value)". Text that would be
   unclear on its own ("", " spa") and other types are shown as JSON. */
function notInList(value, numeric) {
  const plain = !numeric && typeof value === "string" && value !== "" && value === value.trim();
  const text = plain ? value : JSON.stringify(value);
  return `${text.length > 40 ? text.slice(0, 39) + "…" : text} (Custom Value)`;
}

/* A <select> for [[value, label], …] that never changes the value it was given: a value that is
   not in the list, or is missing, gets its own option at the end. Read it with pickedValue(). */
function pickList(options, value, attrs = {}) {
  const sel = el("select", attrs);
  const current = listValue(options, value);
  const add = (v, label) => {
    const o = el("option", { value: v === undefined ? "" : String(v) }, label);
    o._value = v;
    sel.appendChild(o);
    if (v === current) o.selected = true;
  };
  for (const [v, label] of options) add(v, label);
  if (!options.some(([v]) => v === current)) {
    add(current, current === undefined ? "(not set)" : notInList(current, typeof options[0][0] === "number"));
  }
  return sel;
}

/* The chosen value with its own type. undefined means "(not set)": leave the key out. */
function pickedValue(sel) {
  return sel.selectedOptions[0]?._value;
}

/* Small "i" icon with a hover/focus tooltip. */
function tipIcon(text) {
  return el("span", { class: "tip-wrap", tabindex: "0" },
    el("span", { class: "tip-icon" }, "i"),
    el("span", { class: "tip-text", role: "tooltip" }, text));
}

/* Yellow warning triangle for the left edge of a row. Its tooltip opens to the right. The text is
   the icon's name for screen readers. Hide it with the class "hidden". */
function warnIcon(text) {
  return el("span", { class: "tip-wrap warn-wrap", tabindex: "0", role: "img", "aria-label": text },
    el("span", { class: "warn-icon", "aria-hidden": "true" }),
    el("span", { class: "tip-text", "aria-hidden": "true" }, text));
}

/* Same tooltip as inline HTML (for innerHTML-built table headers). */
function tipHtml(text) {
  return `<span class="tip-wrap" tabindex="0"><span class="tip-icon">i</span><span class="tip-text" role="tooltip">${text}</span></span>`;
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
  // Remember where the user is: the URL hash (shareable/refreshable) plus
  // localStorage (covers the post-login redirect, which drops the hash).
  try { localStorage.setItem("acc-tab", id); } catch (e) { /* storage unavailable */ }
  if (location.hash.replace("#", "") !== id) location.hash = id;
  const tab = CONFIG_TABS.find((t) => t.id === id);
  if (!tab) return;
  // While a tab is saving it stays as it is: renderEditor() updates it afterwards.
  if (tab.file && !(tab.file in loadedData) && !$("#body-" + id).inert) loadConfig(tab.file, tab.id);
  if (id === "presets") loadPresets();
  if (id === "results") loadResults();
  if (id === "account") loadAccount();
}

/* ============================================================
   Config editors (form + JSON fallback)
   ============================================================ */
async function loadConfig(name, tabId) {
  delete unsavedIn[name]; // it reads the controls that are removed here
  $("#body-" + tabId).innerHTML = '<p class="muted">loading…</p>';
  let read;
  try { read = await readConfig(name); } catch (e) { showLoadError(name, tabId, e); return; }
  showConfig(name, tabId, read);
}

/* Read a config file without touching its tab: { data, version, unreadable, problems }. The version
   names the state of the file that the data came from; the server compares it when the tab is saved.
   Throws when there is nothing to show. */
async function readConfig(name) {
  try {
    // The problems request only adds a warning, so its own failure is ignored.
    const [{ body, version }, check] = await Promise.all([
      api("/api/config/" + name, {}, true),
      api(`/api/config/${name}/problems`).catch(() => null),
    ]);
    return { data: body ?? {}, version, unreadable: null, problems: check?.count ? check : null };
  } catch (e) {
    if (!e.unreadable) throw e;
    return { data: {}, version: e.unreadable.version, unreadable: { message: e.message, ...e.unreadable }, problems: null };
  }
}

/* Fill a tab with what readConfig() returned. `after`: see renderEditor(). */
function showConfig(name, tabId, read, after) {
  // An unreadable file is not cached, so opening the tab again reads the file again.
  if (read.unreadable) delete loadedData[name];
  else loadedData[name] = read.data;
  delete unsavedIn[name];
  renderEditor(name, tabId, read, after);
}

/* No form and no Save: there is nothing to edit that would be safe to write back. */
function showLoadError(name, tabId, e) {
  // Nothing stays cached, not even what was just saved, so opening the tab again reads the file again.
  delete loadedData[name];
  delete unsavedIn[name];
  $("#body-" + tabId).replaceChildren(
    ...notSavedBoxes(name),
    el("div", { class: "repair-warning", role: "alert" },
      el("p", {}, "Could not load this file"), el("p", {}, e.message)),
    el("button", { class: "primary", onclick: () => loadConfig(name, tabId) }, "Try Again"));
}

/* `unreadable` ({message, line, column, text, version}) opens repair mode for a file that is not
   valid JSON. `problems` ({problems, count}) lists invalid values in a file that reads.
   At most one of the two is set. `after`, when an answer to the save dialog led here: `inJson` shows
   Advanced JSON, `state` is the text beside Save, `focus` is "box", "save" or "view". */
function renderEditor(name, tabId, { data, version, unreadable, problems }, after = {}) {
  const body = $("#body-" + tabId);
  body.innerHTML = "";
  body.append(...notSavedBoxes(name));

  if (unreadable) {
    const how = unreadable.text == null
      ? "The file is too large to show here. Saving replaces it; a copy is kept in cfg-backups."
      : "Fix the text below and save. Saving keeps a copy of the current file in cfg-backups.";
    body.appendChild(el("div", { class: "repair-warning", role: "alert" }, `${unreadable.message}. ${how}`));
  } else if (problems) {
    body.appendChild(el("div", { class: "repair-warning", role: "alert" },
      el("p", {}, "This file has settings the server may not accept. Fix them and save:"),
      problemList(problems.problems, problems.count, configLabel)));
  }

  const mode = el("div", { class: "row", style: "margin-bottom:14px" });
  const formBtn = el("button", { class: "primary small" }, "Form");
  const jsonBtn = el("button", { class: "small" }, "Advanced JSON");
  mode.append(formBtn, jsonBtn);

  const formWrap = el("div");
  const jsonWrap = el("div", { class: "hidden" });
  const ta = el("textarea", { class: "editor", spellcheck: "false" });
  ta.value = unreadable ? unreadable.text ?? "" : JSON.stringify(data, null, 2);
  jsonWrap.appendChild(ta);

  const buildForm = () => {
    formWrap.innerHTML = "";
    if (name === "entrylist") renderEntryListEditor(formWrap, data);
    else if (name === "bop") renderBoPEditor(formWrap, data);
    else renderFormEditor(formWrap, name, data);
  };
  if (unreadable) formWrap.classList.add("hidden"); // no form until the text is fixed and saved
  else buildForm();

  // `text` and `values` are what the two views held when they last showed the same settings, to
  // tell which one the user has changed since. `deleted`: settings removed in the text, each with
  // the value the form fills in for it, as JSON (undefined when the form leaves it out).
  // `carried`: a switch between the views carried changes over that are still not saved.
  let text, values, carried = false, saved = data;
  // What the file held when this tab loaded or last saved it, for the server to compare. null in
  // repair mode. `version` says the same in one word. Without one, the server compares `base` alone.
  let base = unreadable ? null : isRow(data) ? data : {};
  version ||= "unknown";
  // `edits`: settings the user changed before the last switch between the views. `untouched`: what
  // the form gives when nobody has touched it. It fills in settings that the file does not have and
  // turns some text into numbers, and none of that is the user's change.
  let edits = new Set(), untouched = {};
  // The settings that the user has changed, if `now` is what the visible view holds.
  const editsIn = (now, inJson) => {
    const before = JSON.parse(inJson ? text : values), own = inJson ? base : untouched;
    const out = new Set(edits);
    for (const k of new Set([...Object.keys(before), ...Object.keys(now)])) {
      if (sameSetting(now[k], before[k])) continue;
      if (sameSetting(now[k], own[k])) out.delete(k); else out.add(k);
    }
    return out;
  };
  const deleted = new Map();
  const setAgain = (k, now) => k in now && JSON.stringify(now[k]) !== deleted.get(k);
  const forgetSetAgain = (now) => { for (const k of [...deleted.keys()]) if (setAgain(k, now)) deleted.delete(k); };
  const formValues = () => JSON.stringify(collectForm(name, data));
  const inLine = () => { text = ta.value; values = formValues(); };
  const nothingEdited = () => { edits = new Set(); untouched = JSON.parse(values); };
  const jsonShown = () => !jsonWrap.classList.contains("hidden");
  // The text as JSON, or undefined after saying what is wrong with it.
  const readText = () => {
    try { return JSON.parse(ta.value); } catch (e) {
      toast("Invalid JSON: " + e.message, "err");
      const line = jsonErrorLine(ta.value, e.message);
      if (line) selectLine(ta, line);
    }
  };

  // False after saying which number fields cannot be read.
  const numbersReadable = (title) => {
    const bad = unreadableNumbers(name, formWrap);
    if (bad.length) {
      showProblems(title, { message: "Some fields do not hold a number.", problems: bad },
        "Your changes are still in the form.", configLabel);
    }
    return !bad.length;
  };

  const saveBar = el("div", { class: "save-bar" });
  const saveBtn = el("button", { class: "primary" }, "💾 Save");
  const state = el("span", { class: "muted" });
  saveBtn.onclick = async () => {
    const inJson = jsonShown();
    if (!inJson && !numbersReadable("Not saved")) { state.textContent = "⚠ not saved"; return; }
    const out = inJson ? readText() : collectForm(name, data);
    if (out === undefined) return;
    // Advanced JSON replaces the whole file, so say what would disappear. A form save does so
    // only for settings removed in the text: one emptied in the form was meant to go.
    const before = unreadable ? {} : loadedData[name] || saved;
    let gone = removedKeys(before, out);
    if (!inJson) gone = gone.filter((k) => deleted.has(k));
    // Deleted in the text, but filled in again by the form with something else than the file has.
    const plain = (v) => JSON.stringify(typeof v === "boolean" ? Number(v) : v);
    const reset = !isRow(out) ? [] : [...deleted.keys()].filter((k) =>
      k in before && k in out && !setAgain(k, out) && plain(out[k]) !== plain(before[k]));
    if (gone.length || reset.length) {
      const count = (keys) => `${keys.length} setting${keys.length === 1 ? "" : "s"}`;
      const names = (keys) => keys.slice(0, 10).join(", ") + (keys.length > 10 ? ` and ${keys.length - 10} more` : "");
      const parts = [];
      if (gone.length) parts.push(`Saving removes ${count(gone)} from this file: ${names(gone)}.`);
      if (reset.length) parts.push(`Saving resets ${count(reset)} that you deleted in Advanced JSON: ${names(reset)}.`);
      if (!confirm(`${parts.join(" ")} Save anyway?`)) return;
    }
    // The user's changes. Without a file to compare with, in repair mode, there are none to name.
    const changed = base && isRow(out) ? [...editsIn(out, inJson)].filter((k) => !sameSetting(out[k], base[k])) : [];
    await send(out, inJson, changed);
  };

  /* Lock the whole tab until the answer is in. The code after it replaces the other view, or
     the whole tab, and must not overwrite anything typed or saved in the meantime. */
  const lock = () => {
    body.inert = true;
    return () => {
      body.inert = false;
      if (document.activeElement === document.body) saveBtn.focus({ preventScroll: true }); // the lock took it away
    };
  };
  const put = (out, changed, answer) => api(`/api/config/${name}/save`, { method: "PUT",
    body: JSON.stringify({ data: out, version, base, changed, ...answer }) });

  /* Send a save. If it would undo a newer change, nothing is written and the user is asked. */
  const send = async (out, inJson, changed) => {
    state.textContent = "saving…";
    const unlock = lock();
    let reply;
    try { reply = await put(out, changed).finally(unlock); } catch (e) {
      if (!e.changed) { saveFailed(e, inJson); return; }
      state.textContent = "⚠ not saved";
      // A preset applied meanwhile took this tab out of the cache. It stays as it is while the user decides.
      if (!unreadable) loadedData[name] ??= saved;
      askAboutNewer(question(out, inJson, changed, e.changed));
      return;
    }
    savedAs(out, inJson, reply);
  };

  /* The tab after the file was replaced by `out`. */
  const savedAs = (out, inJson, reply) => {
    const outdated = !(name in loadedData); // unreadable file, or a preset was applied meanwhile
    loadedData[name] = out;
    state.textContent = "saved ✓";
    toast(name + " saved", "ok");
    if (outdated || problems) { loadConfig(name, tabId); return; } // drop the warning, show the normal form
    // Bring the other view up to date, so that saving it does not undo this save.
    data = saved = base = out;
    version = reply.version || "unknown"; // the reply to a save that worked can be unreadable
    carried = false;
    deleted.clear();
    if (inJson) buildForm();
    else ta.value = JSON.stringify(out, null, 2);
    inLine();
    nothingEdited();
  };

  const saveFailed = (e, inJson) => {
    if (e.problems) {
      state.textContent = "⚠ not saved";
      showProblems("Not saved", e,
        inJson ? "Your text is still in the editor." : "Your changes are still in the form.", configLabel);
    } else {
      state.textContent = "⚠ " + e.message;
      toast("Save failed: " + e.message, "err");
    }
  };

  /* What askAboutNewer() needs to ask about a refused save and to carry out the answer. */
  const question = (out, inJson, changed, found) => {
    const conflicts = found.settings.filter((s) => s.group === "conflict").map((s) => s.key);
    const answered = (choice) => put(out, changed, { choice, seen: found.version });
    return {
      name, out, changed, found, base, repair: Boolean(unreadable),
      again: (e) => question(out, inJson, changed, e.changed),
      failed: (e) => saveFailed(e, inJson),
      // Each returns what is left to do once the dialog is closed, or throws and has changed nothing here.
      async saveAll() {
        const reply = await answered("all");
        return () => savedAs(out, inJson, reply);
      },
      async saveUnconflicted() {
        await answered("unconflicted");
        if (conflicts.length) (notSaved[name] ||= []).unshift({ kind: "partly", keys: conflicts, base, out });
        // The changes are in the file from here on, so a failure below must not look like a failed save.
        let read, error;
        try { read = await readConfig(name); } catch (e) { error = e; }
        return () => {
          if (conflicts.length) toast("Some of your changes were not saved", "err");
          else toast("Your changes were added to the newer settings", "ok");
          if (error) { showLoadError(name, tabId, error); return; }
          showConfig(name, tabId, read, { inJson, state: conflicts.length ? "⚠ partly saved" : "saved ✓",
            focus: conflicts.length ? "box" : "save" });
        };
      },
      async load() {
        const read = await readConfig(name);
        // Compared with what was just read, which can be newer than what the dialog showed.
        const lost = changed.filter((k) => read.unreadable || !sameSetting(out[k], read.data?.[k]));
        return () => {
          if (lost.length) notSaved[name] = [{ kind: "loaded", keys: lost, base, out }];
          else { delete notSaved[name]; toast("Newer settings loaded", "ok"); }
          showConfig(name, tabId, read, { inJson, focus: lost.length ? "box" : "view" });
        };
      },
    };
  };
  saveBar.append(saveBtn, state);

  const show = (json) => {
    jsonWrap.classList.toggle("hidden", !json);
    formWrap.classList.toggle("hidden", json);
    jsonBtn.classList.toggle("primary", json);
    formBtn.classList.toggle("primary", !json);
  };
  // Switching carries unsaved changes over. A view that was not changed leaves the other as it
  // is: collectForm() adds defaults the user did not type.
  jsonBtn.onclick = () => {
    if (jsonShown() || !numbersReadable("Cannot switch to Advanced JSON")) return;
    if (formValues() !== values) {
      const now = collectForm(name, data);
      edits = editsIn(now, false);
      forgetSetAgain(now);
      ta.value = JSON.stringify(now, null, 2);
      inLine();
      carried = true;
    }
    show(true);
  };
  formBtn.onclick = () => {
    if (!jsonShown()) return;
    if (ta.value !== text) {
      const next = readText();
      if (next === undefined) return;
      if (!isRow(next)) { toast("The text must be a JSON object, with { and } around the settings.", "err"); return; }
      edits = editsIn(next, true);
      const removed = removedKeys(JSON.parse(text), next);
      forgetSetAgain(next);
      data = next;
      buildForm();
      inLine();
      carried = true;
      const filledIn = JSON.parse(values);
      for (const k of removed) deleted.set(k, JSON.stringify(filledIn[k]));
    }
    show(false);
  };

  body.append(mode, formWrap, jsonWrap, saveBar);

  if (unreadable) {
    formBtn.disabled = true;
    formBtn.title = "Fix the JSON first";
    show(true);
    if (unreadable.text != null) selectLine(ta, unreadable.line); // after the editor is shown and in the page
  } else {
    inLine(); // collectForm() finds the controls only once they are in the page
    nothingEdited();
    // A number field that holds "1e" reads as empty, so it is looked at separately.
    unsavedIn[name] = () => carried || (jsonShown() ? ta.value !== text
      : formValues() !== values || unreadableNumbers(name, formWrap).length > 0);
    if (after.inJson) show(true);
  }
  if (after.state) state.textContent = after.state;
  if (after.focus === "box") body.querySelector(".not-saved-box")?.focus();
  if (after.focus === "save") saveBtn.focus({ preventScroll: true });
  if (after.focus === "view") (jsonShown() ? jsonBtn : formBtn).focus({ preventScroll: true });
}

/* ---------- a save that would undo newer changes ---------- */
/* A value as it counts when settings are compared, with the same rules as config_compare.py: true
   is 1, null is a missing setting, and the order of names does not matter. */
const comparable = (v) => Array.isArray(v) ? v.map(comparable)
  : isRow(v) ? Object.fromEntries(Object.keys(v).filter((k) => v[k] != null).sort().map((k) => [k, comparable(v[k])]))
    : typeof v === "boolean" ? Number(v) : v;
const sameSetting = (a, b) => JSON.stringify(comparable(a ?? null)) === JSON.stringify(comparable(b ?? null));

/* `value` with every password in it replaced by whether it differs from `before`. The server sends
   the newer values in the same form. */
const isPassword = (key) => key.toLowerCase().includes("password");
function withoutPasswords(value, before, key = "") {
  if (isPassword(key)) return value == null ? null : sameSetting(value, before) ? "(not shown)" : "changed (not shown)";
  if (Array.isArray(value)) return value.map((v, i) => withoutPasswords(v, Array.isArray(before) ? before[i] : null));
  if (!isRow(value)) return value;
  return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, withoutPasswords(v, isRow(before) ? before[k] : null, k)]));
}

/* The changes of one setting between two versions of a file, passwords left out. */
function settingChanges(name, key, before, after, how = {}) {
  return changesIn(fieldsOf(name), key, withoutPasswords(before, before, key), after, { same: sameSetting, ...how });
}
const ownChanges = (name, key, base, out, how) => settingChanges(name, key, base?.[key], withoutPasswords(out[key], base?.[key], key), how);

/* Changes that were taken out of a tab without being saved. This is the only place that still has
   them, so nothing is shortened. Boxes stay until Dismiss or until the tab is loaded for another reason. */
function notSavedBox(name, item) {
  const rows = item.keys.flatMap((k) => ownChanges(name, k, item.base, item.out, { expand: true }));
  const text = item.kind === "partly"
    ? "Partly saved. These changes were not saved, because the settings were also changed somewhere else. The newer values were kept. Enter yours again if you still need them:"
    : "Newer settings loaded. Your changes were not saved. Enter them again if you still need them:";
  const box = el("div", { class: "repair-warning not-saved-box", tabindex: "-1", role: "group", "aria-label": text },
    el("p", {}, text),
    el("div", { class: "newer-changes", tabindex: "0", role: "group", "aria-label": "Changes that were not saved" },
      ...rows.map((c) => diffRow(c, { words: true, full: true }))),
    rows.some((c) => c.inList) ? el("p", {}, "Row numbers are those of your list before the newer settings were loaded.") : null,
    el("button", { type: "button", class: "small", onclick: () => {
      notSaved[name] = notSaved[name]?.filter((i) => i !== item);
      if (!notSaved[name]?.length) delete notSaved[name];
      const tab = box.parentNode;
      box.remove();
      tab.querySelector("button.primary")?.focus({ preventScroll: true }); // the selected view
    } }, "Dismiss"));
  return box;
}
const notSavedBoxes = (name) => (notSaved[name] || []).map((item) => notSavedBox(name, item));

/* Rows of the comparison: conflicts, changes made elsewhere, the user's changes. Empty groups are left out. */
function newerChanges({ name, out, changed, found, base }) {
  const of = (group) => found.settings.filter((s) => s.group === group);
  const theirs = (s) => settingChanges(name, s.key, base?.[s.key], s.now);
  const yours = (key) => ownChanges(name, key, base, out);
  const conflicts = of("conflict").flatMap((s) => {
    const [mine, other] = [yours(s.key), theirs(s)];
    // One setting: its name once, then both values. A list: the user's rows first, the others can be many.
    if (mine.length === 1 && other.length === 1 && mine[0].name === other[0].name) {
      return [diffRow(other[0], { words: true, tag: "elsewhere" }, [mine[0], { words: true, tag: "yours" }])];
    }
    return [...mine.map((c) => diffRow(c, { words: true, tag: "yours" })), ...other.map((c) => diffRow(c, { words: true, tag: "elsewhere" }))];
  });
  const plain = (changes) => changes.map((c) => diffRow(c, { words: true }));
  const mine = found.state === "changed" ? of("yours").map((s) => s.key) : changed;
  const groups = [
    ["Conflicts: Changed in Both Places", conflicts],
    ["Changed Elsewhere", plain(of("elsewhere").flatMap(theirs))],
    ["Your Changes", mine.length || conflicts.length ? plain(mine.flatMap(yours)) : [el("div", { class: "muted" }, "You have no unsaved changes.")]],
  ];
  return groups.filter(([, rows]) => rows.length).flatMap(([title, rows]) => [
    el("div", { class: "diff-section" }, title), ...rows.slice(0, MAX_PREVIEW_ROWS),
    ...(rows.length > MAX_PREVIEW_ROWS ? [el("div", { class: "muted" }, `…and ${rows.length - MAX_PREVIEW_ROWS} more`)] : [])]);
}

/* The texts of the dialog: { title, intro, buttons }, with one text per button. saveUnconflicted
   without a text has no button. */
function newerTexts({ name, changed, found, repair }) {
  const has = (group) => found.settings.some((s) => s.group === group);
  const file = `${name}.json`, state = found.state;
  const edits = state === "changed" ? has("yours") || has("conflict") : changed.length > 0;
  const intro = state === "deleted" ? `${file} was deleted after this tab loaded it. Nothing has been saved yet.`
    : repair ? `${file} was changed somewhere else after this tab opened it for repair. Nothing has been saved yet.`
      : state === "unreadable" ? `${file} was changed somewhere else and can no longer be read, so the newer changes cannot be shown. Nothing has been saved yet.`
        : "These settings were changed somewhere else after this tab loaded them. Nothing has been saved yet.";
  const [shows, showsOnly] = {
    changed: ["It shows the newer settings", "shows the newer settings in this tab"],
    deleted: ["It shows the default settings", "shows the default settings in this tab"],
    unreadable: ["It opens the file's text for repair", "opens the file's text for repair"],
  }[state];
  const above = state === "unreadable" ? "above it" : "above them";
  const load = repair ? "⚠ Load Newer Settings discards your text. To keep it, select Cancel and copy it first."
    : edits ? `Load Newer Settings saves nothing. ${shows} and lists your changes ${above}.` : `Load Newer Settings ${showsOnly}.`;
  const all = state === "deleted" ? "⚠ Save Anyway creates the file again from what this tab shows."
    : state === "unreadable" || repair ? "⚠ Save Anyway replaces the whole file with what this tab shows. A copy of the replaced file is kept in cfg-backups."
      : "⚠ Save Anyway saves this tab as it is and undoes the newer changes shown here. A copy of the replaced file is kept in cfg-backups.";
  const offered = state === "changed" && has("yours");
  const unconflicted = offered
    ? "Save Unconflicted Changes adds your changes to the newer settings. Check that they fit together."
      + (has("conflict") ? " Conflicts keep the newer value, and yours is listed above the settings." : "")
    : has("conflict") ? "All your changes conflict with newer ones." : null;
  return { title: `Not saved: ${configLabel(name)} ${state === "deleted" ? "was deleted" : "has changed"}`, intro, offered, unconflicted, load, all };
}

/* Ask what to do with a save that would undo newer changes. Nothing is written before the answer, and
   the tab keeps its edits until the answer has been carried out. `job`: see question() in renderEditor(). */
function askAboutNewer(job, dialog = null, changedAgain = false) {
  if (!dialog) {
    dialog = el("dialog", { class: "import-dialog apply-dialog newer-dialog", "aria-labelledby": "newer-title", "aria-describedby": "newer-intro" });
    guardDialog(dialog, () => dialog.remove());
    document.body.appendChild(dialog);
  }
  const says = newerTexts(job);
  const status = el("p", { class: "muted", role: "status" });
  const error = el("div", { role: "alert" });
  const choice = (label, doing, work, attrs = {}) => el("button", { type: "button", ...attrs, onclick: async (ev) => {
    if (dialog._busy || ev.detail > 1) return; // the second click of a double click, perhaps on Save
    dialog._busy = true;
    for (const b of buttons) b.disabled = true;
    status.textContent = doing;
    error.replaceChildren();
    let finish, failure;
    try { finish = await work(); } catch (e) { failure = e; } finally { dialog._busy = false; }
    if (!dialog.open) dialog.showModal();
    if (failure?.changed) { askAboutNewer(job.again(failure), dialog, true); return; }
    if (failure && work === job.load) {
      for (const b of buttons) b.disabled = false;
      status.textContent = "";
      error.appendChild(el("p", { class: "dialog-error" }, `Could not load the newer settings: ${sentence(failure.message)} Your changes are still in the tab.`));
      ev.target.focus();
      return;
    }
    dialog.close(); // first, because closing gives the focus back to where it was
    if (failure) job.failed(failure); else finish();
  } }, label);
  const cancelBtn = el("button", { type: "button", onclick: (ev) => { if (!(ev.detail > 1)) dialog.close(); } }, "Cancel");
  const buttons = [
    ...(says.offered ? [choice("Save Unconflicted Changes", "Saving…", job.saveUnconflicted, { class: "primary" })] : []),
    choice("Load Newer Settings", "Loading…", job.load, says.offered ? {} : { class: "primary" }),
    choice("Save Anyway", "Saving…", job.saveAll),
    cancelBtn, // last, and with the focus, so that pressing Enter by accident changes nothing
  ];
  const warn = (text) => el("p", text.startsWith("⚠") ? { class: "dialog-warning" } : {}, text);
  dialog.replaceChildren(
    el("h2", { id: "newer-title" }, says.title),
    ...(changedAgain ? [warn("⚠ The settings changed again while this question was open. Nothing was saved.")] : []),
    el("p", { id: "newer-intro" }, says.intro),
    ...(job.repair ? [] : [el("div", { class: "preset-diff newer-changes", tabindex: "0", role: "group", "aria-label": "Comparison" }, ...newerChanges(job))]),
    ...(says.unconflicted ? [warn(says.unconflicted)] : []), warn(says.load), warn(says.all),
    status, error, el("div", { class: "dialog-actions" }, ...buttons));
  if (!dialog.open) dialog.showModal();
  cancelBtn.focus({ preventScroll: true }); // on a small screen the text must be read first
  dialog.scrollTop = 0;
}

/* Labels of the config tabs with unsaved changes. A tab that is not in loadedData is loaded again
   when it is opened, so whatever it still holds is already lost. */
function unsavedTabs() {
  return CONFIG_TABS.filter((t) => t.file in loadedData && unsavedIn[t.file]?.()).map((t) => t.label);
}

function renderFormEditor(wrap, name, data) {
  const grid = el("div", { class: "form-grid" });
  for (const f of FIELDS[name] || []) {
    // dflt = value used when the key is missing from the stored config,
    // so toggles render at their ACC handbook default instead of 0/off.
    const val = data[f.key] !== undefined ? data[f.key] : f.dflt;
    const field = el("div", { class: "field" + (f.type === "text" && f.key.endsWith("Path") ? " wide" : "") });
    const flabel = el("label", {});
    flabel.appendChild(document.createTextNode(f.label));
    if (f.hint) flabel.appendChild(tipIcon(f.hint));
    field.appendChild(flabel);
    let input;
    if (f.type === "select") {
      input = pickList(optionsOf(f), val, { "data-key": f.key });
    } else if (f.type === "toggle") {
      const row = el("div", { class: "toggle-row" });
      const cb = el("input", { type: "checkbox", "data-key": f.key });
      cb.checked = val === 1 || val === true;
      rememberStored(cb, data[f.key]);
      const tlabel = el("label", {});
      tlabel.appendChild(document.createTextNode(f.label));
      if (f.hint) tlabel.appendChild(tipIcon(f.hint));
      row.append(cb, tlabel);
      grid.appendChild(row);
      continue;
    } else {
      input = el("input", { type: f.type === "number" ? "number" : "text", "data-key": f.key });
      if (f.min != null) input.min = f.min;
      if (f.max != null) input.max = f.max;
      if (f.step != null) input.step = f.step;
      if (val != null) input.value = val;
    }
    rememberStored(input, data[f.key]);
    field.appendChild(input);
    grid.appendChild(field);
  }
  wrap.appendChild(grid);

  if (name === "event") {
    wrap.appendChild(el("h2", { style: "margin-top:22px" }, "Sessions"));
    const table = el("table", { class: "editor", id: "sessions-table" });
    table.innerHTML = `<thead><tr>${headCells(SESSION_FIELDS)}<th></th></tr></thead><tbody></tbody>`;
    wrap.appendChild(table);
    const tbody = table.querySelector("tbody");
    wrap.appendChild(el("div", { style: "margin-top:8px" },
      el("button", { class: "small", onclick: () => addSessionRow(tbody) }, "+ Add Session")));
    wrap.appendChild(el("p", { class: "hint muted" }, "At least one non-race session is required, or the server will not start."));
    const sessions = Array.isArray(data.sessions) ? data.sessions : [];
    sessions.forEach((s) => addSessionRow(tbody, s));
    if (!sessions.length) addSessionRow(tbody, { sessionType: "P", dayOfWeekend: 1, hourOfDay: 17, sessionDurationMinutes: 30, timeMultiplier: 1 });
  }
}

/* Say what a row's controls save: [[key, control, read], …]. `read` turns the control into the
   value; undefined leaves the key out. */
function rowFields(node, fields) {
  node._fields = fields.map(([key, input, read]) => {
    const field = { key, input, read, start: shownIn(input), touched: false };
    input.addEventListener("input", () => { field.touched = true; });
    return field;
  });
}

const isRow = (v) => v !== null && typeof v === "object" && !Array.isArray(v);

/* What a control shows, to tell whether the user changed it. */
function shownIn(input) {
  if (input.localName === "select") return pickedValue(input);
  return input.getAttribute("type") === "checkbox" ? input.checked : input.value.trim();
}

/* Note what the file holds for a control that is not in a row, for keepsStored(). */
function rememberStored(input, stored) {
  input._stored = { value: stored, start: shownIn(input), touched: false };
  input.addEventListener("input", () => { input._stored.touched = true; });
}

/* True if the control cannot show the value from the file, such as text in a number field, and the
   user has not changed it. The value then stays as it is, so that the save check names it. */
function keepsStored(input) {
  const { value, start, touched } = input._stored;
  if (value == null || touched || shownIn(input) !== start) return false;
  if (typeof value === "object") return true;
  const type = input.getAttribute("type");
  if (type === "checkbox") return ![0, 1, true, false].includes(value);
  return type === "number" && input.value === "";
}

/* Number fields of a form that hold something that is no number, such as "1e", as a problem list.
   The browser reports them as empty, so saving would drop the setting. */
function unreadableNumbers(name, form) {
  const settings = new Map(); // control -> setting name, written as the server's save check does
  const addRow = (prefix, node) => { for (const f of node._fields) settings.set(f.input, `${prefix} › ${f.key}`); };
  form.querySelectorAll("#sessions-table tbody tr").forEach((tr, i) => addRow(`Session ${i + 1}`, tr));
  form.querySelectorAll("#bop-table tbody tr").forEach((tr, i) => addRow(`Entry ${i + 1}`, tr));
  Array.from(form.querySelector("#entrylist-entries")?.children || []).forEach((card, i) => addRow(`Entry ${i + 1}`, card));
  return Array.from(form.querySelectorAll("input")).filter((input) => input.validity.badInput)
    .map((input) => ({ section: name, setting: settings.get(input) || input.dataset.key, message: "must be a number" }));
}

/* True if any control of a row shows something else than when the row was built. */
const rowChanged = (node) => node._fields.some((f) => shownIn(f.input) !== f.start);

/* A saved value that its control shows as a value of the right type: a number stored as text,
   or text stored as a number. Corrected on every save. */
function needsType(saved, input, value) {
  if (typeof saved === "number") return value === String(saved);
  if (typeof saved !== "string") return false;
  return input.localName === "select" ? typeof value === "number"
    : input.getAttribute("type") === "number" && input.value !== "";
}

/* The row object to save. A row from the file (node._saved) keeps everything except the fields
   the user changed. _saved and the controls' starting state stay as they were when the row was
   built, so every later save works out the same way. `start` holds what a new row has besides
   its controls. */
function collectRow(node, start = {}) {
  const saved = node._saved;
  const isNew = saved === undefined;
  const changed = (f) => f.touched || shownIn(f.input) !== f.start;
  if (!isNew && !isRow(saved) && !node._fields.some(changed)) return saved; // the save check names it
  const row = { ...(isRow(saved) ? saved : start) };
  for (const f of node._fields) {
    const { key, input, read } = f;
    const value = read(input);
    if (!isNew && !changed(f)) {
      if (row[key] === null) delete row[key]; // counts as missing; the save check refuses it
      if (!(key in row) || !needsType(row[key], input, value)) continue;
    }
    if (value === undefined) delete row[key];
    else row[key] = value;
  }
  return row;
}

const asNumber = (input) => Number(input.value);
/* An emptied session number stays "", which the save check refuses by name. Number("") is 0, and
   a null would be dropped as a missing setting when the form is rebuilt from Advanced JSON. */
const asSessionNumber = (input) => input.value === "" ? "" : Number(input.value);

function addSessionRow(tbody, saved) {
  const s = saved === undefined ? { sessionType: "P", dayOfWeekend: 1, hourOfDay: 17, sessionDurationMinutes: 20, timeMultiplier: 1 }
    : isRow(saved) ? saved : {};
  const tr = el("tr");
  tr._saved = saved;
  const tdType = el("td", {}, pickList(SESSION_TYPES, s.sessionType, { class: "sess-field", "data-role": "type" }));
  const tdDay = el("td", {}, pickList(SESSION_DAYS, s.dayOfWeekend, { class: "sess-field", "data-role": "day" }));
  const tdHour = el("td"); const h = el("input", { type: "number", min: 0, max: 23, value: s.hourOfDay ?? "", placeholder: "not set" }); h.dataset.role = "hour"; tdHour.appendChild(h);
  const tdDur = el("td"); const d = el("input", { type: "number", min: 1, value: s.sessionDurationMinutes ?? "", placeholder: "not set" }); d.dataset.role = "dur"; tdDur.appendChild(d);
  const tdMul = el("td"); const m = el("input", { type: "number", min: 0, max: 24, value: s.timeMultiplier ?? "", placeholder: "not set" }); m.dataset.role = "mul"; tdMul.appendChild(m);
  const tdDel = el("td"); tdDel.appendChild(el("button", { class: "small danger", onclick: () => tr.remove() }, "✕"));
  tr.append(tdType, tdDay, tdHour, tdDur, tdMul, tdDel);
  rowFields(tr, [
    ["sessionType", tdType.firstChild, pickedValue],
    ["dayOfWeekend", tdDay.firstChild, pickedValue],
    ["hourOfDay", h, asSessionNumber],
    ["sessionDurationMinutes", d, asSessionNumber],
    ["timeMultiplier", m, asSessionNumber],
  ]);
  tbody.appendChild(tr);
}

function collectSessions() {
  return $$("#sessions-table tbody tr").map((tr) => collectRow(tr));
}

/* Goes right after a list of entries; the stylesheet hides it while the list has any. */
const emptyNote = () => el("p", { class: "muted empty-note" }, "No entries yet");

function renderEntryListEditor(wrap, data) {
  const forceRow = el("div", { class: "toggle-row", style: "max-width:460px;margin-bottom:14px" });
  const cb = el("input", { type: "checkbox", id: "forceEntryList" });
  cb.checked = data.forceEntryList === 1 || data.forceEntryList === true;
  rememberStored(cb, data.forceEntryList);
  const forceLabel = el("label", {});
  forceLabel.appendChild(document.createTextNode(FORCE_ENTRY_LIST.label));
  forceLabel.appendChild(tipIcon(FORCE_ENTRY_LIST.hint));
  forceRow.append(cb, forceLabel);
  wrap.appendChild(forceRow);

  wrap.appendChild(el("div", { id: "entrylist-entries" }));
  const entriesContainer = wrap.querySelector("#entrylist-entries");
  const entries = Array.isArray(data.entries) ? data.entries : [];
  for (const e of entries) addEntryCard(entriesContainer, e);
  wrap.appendChild(emptyNote());
  wrap.appendChild(el("div", { style: "margin-top:10px" },
    el("button", { class: "small", onclick: () => addEntryCard(entriesContainer) }, "+ Add Car Entry")));
  wrap.appendChild(el("p", { class: "hint muted" },
    "Each card is one car. Add several drivers to a card for endurance teams — the first to join takes the car, the others wait as spectators until a swap. Steam64 ID = the player's Steam ID with an “S” in front. Entries bypass rating requirements."));
}

function addEntryCard(container, saved) {
  const e = saved === undefined ? { forcedCarModel: -1 } : isRow(saved) ? saved : {};
  const card = el("div", { class: "panel", style: "margin-bottom:12px" });
  card._saved = saved;

  const row = el("div", { class: "form-grid" });
  const fieldOf = (key) => ENTRY_FIELDS.find((f) => f.key === key);
  const mkField = (key, input) => {
    const { label, hint } = fieldOf(key);
    const f = el("div", { class: "field" });
    const lab = el("label", {});
    lab.appendChild(document.createTextNode(label));
    if (hint) lab.appendChild(tipIcon(hint));
    f.appendChild(lab);
    f.appendChild(input);
    return f;
  };
  const raceNumber = el("input", { type: "number", min: 1, max: 998, value: e.raceNumber != null && e.raceNumber !== -1 ? e.raceNumber : "", placeholder: "auto" });
  raceNumber.dataset.role = "raceNumber";
  const car = pickList(CARS, e.forcedCarModel, { "data-role": "car" });
  const ballast = el("input", { type: "number", min: -40, max: 100, value: e.ballastKg != null ? e.ballastKg : 0 });
  ballast.dataset.role = "ballast";
  const restrictor = el("input", { type: "number", min: 0, max: 20, value: e.restrictor != null ? e.restrictor : 0 });
  restrictor.dataset.role = "restrictor";
  const noFixedPosition = typeof e.defaultGridPosition === "number" && e.defaultGridPosition >= -1 && e.defaultGridPosition < 1;
  const gridPos = el("input", { type: "number", min: 1, value: noFixedPosition ? "" : e.defaultGridPosition ?? "", placeholder: "auto" });
  gridPos.dataset.role = "gridPos";
  const customCar = el("input", { type: "text", value: e.customCar || "", placeholder: "e.g. myteam.json" });
  customCar.dataset.role = "customCar";
  const adminWrap = el("div", { class: "toggle-row" });
  const admin = el("input", { type: "checkbox" });
  admin.checked = e.isServerAdmin === 1 || e.isServerAdmin === true;
  admin.dataset.role = "admin";
  const adminLabel = el("label", {});
  adminLabel.appendChild(document.createTextNode(fieldOf("isServerAdmin").label));
  adminLabel.appendChild(tipIcon(fieldOf("isServerAdmin").hint));
  adminWrap.append(admin, adminLabel);

  const customModel = pickList(fieldOf("overrideCarModelForCustomCar").options,
    typeof e.overrideCarModelForCustomCar === "boolean" ? Number(e.overrideCarModelForCustomCar) : e.overrideCarModelForCustomCar,
    { "data-role": "customModel" });
  const overrideWrap = el("div", { class: "toggle-row" });
  const override = el("input", { type: "checkbox", "data-role": "overrideInfo" });
  override.checked = e.overrideDriverInfo === 1 || e.overrideDriverInfo === true;
  overrideWrap.append(override, el("label", {}, fieldOf("overrideDriverInfo").label, tipIcon(fieldOf("overrideDriverInfo").hint)));

  row.append(
    mkField("raceNumber", raceNumber),
    mkField("forcedCarModel", car),
    mkField("ballastKg", ballast),
    mkField("restrictor", restrictor),
    mkField("defaultGridPosition", gridPos),
    mkField("customCar", customCar),
    mkField("overrideCarModelForCustomCar", customModel),
    overrideWrap,
    adminWrap,
  );
  card.appendChild(row);

  rowFields(card, [
    ["raceNumber", raceNumber, (i) => (i.value ? Number(i.value) : -1)],
    ["forcedCarModel", car, pickedValue],
    ["isServerAdmin", admin, (i) => (i.checked ? 1 : 0)],
    ["defaultGridPosition", gridPos, (i) => (i.value ? Number(i.value) : undefined)],
    ["ballastKg", ballast, (i) => Number(i.value) || undefined],
    ["restrictor", restrictor, (i) => Number(i.value) || undefined],
    ["customCar", customCar, (i) => i.value.trim() || undefined],
    ["overrideDriverInfo", override, (i) => (i.checked ? 1 : 0)],
    ["overrideCarModelForCustomCar", customModel, pickedValue],
  ]);

  const driversWrap = el("div", { style: "margin-top:12px" });
  driversWrap.appendChild(el("h2", { style: "margin:0 0 6px" }, "Drivers"));
  const unusedHint = el("p", { class: "hint muted", "data-role": "unusedHint" },
    "Override Driver Info is off, so the server uses each player's own name and category, not the ones below.");
  const refreshHint = () => unusedHint.classList.toggle("hidden", override.checked);
  override.addEventListener("input", refreshHint);
  refreshHint();
  driversWrap.appendChild(unusedHint);
  const dtable = el("table", { class: "editor drivers" });
  dtable.innerHTML = `<thead><tr>
    <th class="warn-cell" aria-label="Warnings"></th>
    ${headCells(DRIVER_FIELDS)}
    <th></th>
    </tr></thead><tbody></tbody>`;
  driversWrap.appendChild(el("div", { class: "drivers-scroll" }, dtable));
  driversWrap.appendChild(el("div", { style: "margin-top:6px" },
    el("button", { class: "small", onclick: () => addDriverRow(dtable) }, "+ Add Driver")));
  card.appendChild(driversWrap);

  card.appendChild(el("div", { style: "margin-top:10px;text-align:right" },
    el("button", { class: "small danger", onclick: () => card.remove() }, "Remove This Car")));

  container.appendChild(card);
  const drivers = Array.isArray(e.drivers) && e.drivers.length ? e.drivers : [undefined]; // one new row
  for (const d of drivers) addDriverRow(dtable, d);
}

function addDriverRow(table, saved) {
  const d = saved === undefined ? { driverCategory: DRIVER_CATEGORIES[0][0] } : isRow(saved) ? saved : {};
  const tbody = table.querySelector("tbody");
  const tr = el("tr");
  tr._saved = saved;
  const pid = el("input", { type: "text", value: d.playerID || "", placeholder: "S765611…" });
  pid.dataset.role = "playerID";
  const noId = warnIcon("No Steam ID: the server cannot recognize this driver.");
  noId.dataset.role = "noId";
  const first = el("input", { type: "text", value: d.firstName || "" });
  first.dataset.role = "firstName";
  const last = el("input", { type: "text", value: d.lastName || "" });
  last.dataset.role = "lastName";
  const short = el("input", { type: "text", value: d.shortName || "" });
  short.dataset.role = "shortName";
  const cat = pickList(DRIVER_CATEGORIES, d.driverCategory, { "data-role": "category" });
  const nation = pickList(NATIONALITIES, d.nationality, { "data-role": "nationality" });
  const del = el("td");
  del.appendChild(el("button", { class: "small danger", onclick: () => tr.remove() }, "✕"));
  tr.append(
    el("td", { class: "warn-cell" }, el("div", { class: "warn-slot" }, noId)),
    el("td", {}, pid),
    el("td", {}, first), el("td", {}, last), el("td", {}, short),
    el("td", {}, cat),
    el("td", {}, nation),
    del,
  );
  rowFields(tr, [
    ["playerID", pid, (i) => i.value.trim()],
    ["firstName", first, (i) => i.value || undefined],
    ["lastName", last, (i) => i.value || undefined],
    ["shortName", short, (i) => i.value || undefined],
    ["driverCategory", cat, pickedValue],
    ["nationality", nation, pickedValue],
  ]);
  const refreshWarning = () => noId.classList.toggle("hidden", Boolean(pid.value.trim()) || isBlankRow(tr));
  tr.addEventListener("input", refreshWarning);
  refreshWarning();
  tbody.appendChild(tr);
}

/* A driver row added in the form and not filled in. Saving leaves it out. */
const isBlankRow = (tr) => tr._saved === undefined && !rowChanged(tr);

function renderBoPEditor(wrap, data) {
  const table = el("table", { class: "editor", id: "bop-table" });
  table.innerHTML = `<thead><tr>${headCells(BOP_FIELDS)}<th></th></tr></thead><tbody></tbody>`;
  wrap.appendChild(table);
  const tbody = table.querySelector("tbody");
  wrap.appendChild(emptyNote());
  wrap.appendChild(el("div", { style: "margin-top:8px" },
    el("button", { class: "small", onclick: () => addBoPRow(tbody) }, "+ Add BoP Entry")));
  wrap.appendChild(el("p", { class: "hint muted" },
    "Each row applies ballast/restrictor when both the track and car match. Values are additive on top of the entry list."));
  const entries = Array.isArray(data.entries) ? data.entries : [];
  entries.forEach((e) => addBoPRow(tbody, e));
}

function addBoPRow(tbody, saved) {
  const e = saved === undefined ? { track: TRACKS[0], carModel: BOP_CARS[0][0] } : isRow(saved) ? saved : {};
  const tr = el("tr");
  tr._saved = saved;
  const track = pickList(TRACKS.map((t) => [t, prettyName(t)]), e.track, { "data-role": "track" });
  const car = pickList(BOP_CARS, e.carModel, { "data-role": "car" });
  const ballast = el("input", { type: "number", min: -40, max: 100, value: e.ballastKg != null ? e.ballastKg : 0 }); ballast.dataset.role = "ballast";
  const restrictor = el("input", { type: "number", min: 0, max: 20, value: e.restrictor != null ? e.restrictor : 0 }); restrictor.dataset.role = "restrictor";
  const tdDel = el("td"); tdDel.appendChild(el("button", { class: "small danger", onclick: () => tr.remove() }, "✕"));
  tr.append(el("td", {}, track), el("td", {}, car), el("td", {}, ballast), el("td", {}, restrictor), tdDel);
  rowFields(tr, [
    ["track", track, pickedValue],
    ["carModel", car, pickedValue],
    ["ballastKg", ballast, asNumber],
    ["restrictor", restrictor, asNumber],
  ]);
  tbody.appendChild(tr);
}

/* ---------- collect form values into the data object ---------- */
function collectForm(name, data) {
  const out = { ...data }; // keep unknown keys
  const body = $("#body-" + tabIdForFile(name));
  if (name === "entrylist") {
    const force = $("#forceEntryList");
    if (!keepsStored(force)) out.forceEntryList = force.checked ? 1 : 0;
    out.entries = Array.from($("#entrylist-entries").children).map((card) => {
      const drivers = Array.from(card.querySelectorAll("table tbody tr")).filter((tr) => !isBlankRow(tr)).map((tr) => collectRow(tr));
      // A card whose saved entry had no drivers keeps that as it was until one is added.
      const hadDrivers = Array.isArray(card._saved?.drivers) && card._saved.drivers.length > 0;
      const keepNone = card._saved !== undefined && !hadDrivers && !drivers.length;
      if (!drivers.length) drivers.push({ playerID: "" });
      // Every key a new card writes, in file order; the controls fill them in.
      const entry = collectRow(card, { drivers, raceNumber: -1, forcedCarModel: -1, overrideDriverInfo: 0, isServerAdmin: 0 });
      if (keepNone) {
        if (entry?.drivers === null) delete entry.drivers; // counts as missing, like a null in a field
        return entry;
      }
      return { ...(isRow(entry) ? entry : {}), drivers };
    });
    return out;
  }
  if (name === "bop") {
    out.entries = $$("#bop-table tbody tr").map((tr) => collectRow(tr));
    return out;
  }
  for (const f of FIELDS[name] || []) {
    const node = body.querySelector(`[data-key="${f.key}"]`);
    if (!node || keepsStored(node)) continue;
    if (f.type === "toggle") out[f.key] = node.checked ? 1 : 0;
    else if (f.type === "number") out[f.key] = node.value === "" ? null : Number(node.value);
    else if (f.type === "select") out[f.key] = pickedValue(node);
    else out[f.key] = node.value;
    if (out[f.key] == null) delete out[f.key];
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
      liveCard("Track", ev.track ? prettyName(ev.track) : "—", `${ev.ambientTemp != null ? ev.ambientTemp + "°C" : ""} ${ev.rain > 0 ? "· rain" : ""}`),
      liveCard("Server", st.serverName || "—", st.carGroup || ""),
      liveCard("Clients Online", live.clients_online != null ? String(live.clients_online) : "—", "from server log"),
      liveCard("Results Collected", String(live.results_count ?? 0), live.results_count ? "view in Results tab" : "enable Dump Leaderboards"),
    );
    const log = $("#log-output");
    log.textContent = (live.log_tail || []).join("\n") || "no log lines yet";
    log.scrollTop = log.scrollHeight;

    renderActivity(live.events || [], live.health || {});
    renderClients(live);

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
  loadManagerLog();
}

/* Manager activity log (persisted in appdata — survives container restarts). */
async function loadManagerLog() {
  const box = $("#manager-log");
  if (!box) return;
  try {
    const { lines } = await api("/api/activity?lines=15");
    if (!lines.length) {
      box.textContent = "no manager activity yet — config saves, preset changes and restarts show up here";
      box.className = "muted";
      return;
    }
    box.innerHTML = "";
    box.className = "";
    for (const line of [...lines].reverse()) { // newest first
      const [ts, user, ...rest] = line.split(" | ");
      const row = el("div", { class: "activity-row" });
      row.appendChild(el("span", {
        class: "muted",
        style: "font-size:.75rem;flex-shrink:0;font-family:Consolas,monospace",
      }, (ts || "").slice(5))); // drop the year — roomy enough on one line
      row.appendChild(el("span", { class: "activity-text" }, `${user || "?"} — ${rest.join(" | ")}`));
      box.appendChild(row);
    }
  } catch (e) {
    box.textContent = "⚠ " + e.message;
    box.className = "muted";
  }
}

function liveCard(label, value, sub) {
  return el("div", { class: "card" },
    el("div", { class: "label" }, label),
    el("div", { class: "value" }, value),
    el("div", { class: "sub" }, sub || ""));
}

/* Connected drivers — the server writes who is connected into its live
   entry list snapshot (cfg/current/entrylist.txt); the online count comes
   from the server log. One row per driver, grouped by car slot. */
function renderClients(live) {
  const box = $("#clients-list");
  const note = $("#clients-note");
  if (!box) return;
  const entries = live.current?.entrylist?.entries || [];
  const online = live.clients_online;
  if (note) note.textContent = online != null ? `${online} client(s) online per server log` : "";

  const rows = [];
  for (const e of entries) {
    const drivers = Array.isArray(e.drivers) && e.drivers.length ? e.drivers : [null];
    for (const d of drivers) rows.push({ entry: e, driver: d });
  }

  box.innerHTML = "";
  if (!rows.length) {
    box.className = "muted";
    box.textContent = online
      ? `${online} client(s) online, but the server hasn't written driver details to its live entry list yet.`
      : "No drivers connected yet — they appear here as clients join (live entry list).";
    return;
  }
  box.className = "";
  const catName = (n) => (DRIVER_CATEGORIES.find(([v]) => v === listValue(DRIVER_CATEGORIES, n)) || [])[1];
  const carName = (n) => (CARS.find(([v]) => v === listValue(CARS, n)) || [])[1] || `Car ${notInList(n, true)}`;
  for (const { entry, driver } of rows) {
    const row = el("div", { class: "client-row" });
    if (driver) {
      const name = [driver.firstName, driver.lastName].filter(Boolean).join(" ")
        || driver.shortName
        || (driver.playerID ? `Driver ${driver.playerID}` : "Unnamed driver");
      row.appendChild(el("span", { class: "client-name" }, name));
      const cat = catName(driver.driverCategory);
      if (cat) row.appendChild(el("span", { class: "chip cat-" + cat.toLowerCase() }, cat));
    } else {
      row.appendChild(el("span", { class: "client-name muted" }, "Open car slot"));
    }
    if (entry.raceNumber != null && Number(entry.raceNumber) > 0) {
      row.appendChild(el("span", { class: "chip" }, `#${entry.raceNumber}`));
    }
    if (entry.forcedCarModel != null && Number(entry.forcedCarModel) >= 0) {
      row.appendChild(el("span", { class: "chip" }, carName(entry.forcedCarModel)));
    }
    if (entry.isServerAdmin === 1) {
      row.appendChild(el("span", { class: "chip cat-platinum" }, "admin"));
    }
    box.appendChild(row);
  }
}

function fmtAge(ms) {
  const s = Math.round(ms / 1000);
  if (s < 60) return s + "s ago";
  const m = Math.floor(s / 60);
  if (m < 60) return m + "m ago";
  return Math.floor(m / 60) + "h ago";
}

function renderActivity(events, health) {
  const list = $("#activity-list");
  if (!list) return;
  if (!events.length) {
    list.textContent = "no notable log lines yet";
    list.className = "muted";
  } else {
    list.innerHTML = "";
    list.className = "";
    for (const ev of events) {
      const row = el("div", { class: "activity-row" });
      row.appendChild(el("span", { class: "badge-" + ev.kind }, ev.kind));
      row.appendChild(el("span", { class: "activity-text" }, ev.text));
      if (ev.age_ms != null) row.appendChild(el("span", { class: "muted", style: "margin-left:auto;font-size:.75rem;flex-shrink:0" }, fmtAge(ev.age_ms)));
      list.appendChild(row);
    }
  }
  const chips = $("#health-chips");
  if (chips) {
    chips.innerHTML = "";
    if (health.errors) chips.appendChild(el("span", { class: "chip" }, health.errors + " errors"));
    if (health.warnings) chips.appendChild(el("span", { class: "chip" }, health.warnings + " warnings"));
    if (!health.errors && !health.warnings) chips.appendChild(el("span", { class: "chip" }, "healthy"));
  }
}

async function loadDockerStatus() {
  const box = $("#docker-status");
  const side = $("#sidebar-docker-status");
  try {
    const s = await api("/api/docker/status");
    if (s.ok) {
      box.innerHTML = `<span class="dot ${s.running ? "ok" : "bad"}"></span>${s.container}: <strong>${s.status}</strong>`;
      if (side) side.innerHTML = `<span class="dot ${s.running ? "ok" : "bad"}"></span>server ${s.running ? "running" : "stopped"}`;
    } else {
      box.replaceChildren(el("span", { class: "dot warn" }), `${s.error}${s.hint ? " — " + s.hint : ""}`);
      if (side) side.innerHTML = `<span class="dot warn"></span>status unknown`;
    }
  } catch (e) {
    box.textContent = "⚠ " + e.message;
    if (side) side.textContent = "⚠ status unavailable";
  }
}

/* ============================================================
   Presets
   ============================================================ */
/* Mirrors PresetStore.slugify on the server so the hints show the real file name. */
function presetSlug(name) {
  return name.replace(/[^a-zA-Z0-9_-]+/g, "-").replace(/^-+|-+$/g, "").toLowerCase() || "preset";
}

/* A saved preset's buttons act on its real file, p.file from GET /api/presets.
   Its slug may differ: a file may have no name, or a stem that is not a slug. */
function presetUrl(p) {
  return `/api/presets/${encodeURIComponent(p.file)}`;
}

/* What a card and its messages call a preset: label, name, else the file name. */
function presetTitle(p) {
  return [p.label, p.name].find((v) => typeof v === "string" && v.trim()) || p.file;
}

/* "Dec 18, 1:38 PM" from an ISO timestamp; "" when absent or unparseable. */
function fmtStamp(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  if (isNaN(d.getTime())) return "";
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric" })
    + ", " + d.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
}

/* Friendly section name (from the tab list) for a config file key. */
function sectionLabel(file) {
  if (file === "settings") return "Race Options"; // presets leave out the server values of that tab
  return configLabel(file);
}

async function loadPresets() {
  const body = $("#body-presets");
  body.innerHTML = '<p class="muted">loading…</p>';

  let existing = [];
  try { existing = (await api("/api/presets")).presets || []; } catch (e) { /* hints still work without the list */ }
  const existingSlugs = new Set(existing.map((p) => p.file)); // the files that saving may replace

  body.innerHTML = "";

  /* ---- save panel ---- */
  const savePanel = el("div", { class: "panel" });
  savePanel.appendChild(el("h2", {}, "Save a preset"));
  savePanel.appendChild(el("p", { class: "hint muted", style: "margin:0 0 14px" },
    "Saves the current race settings: race weekend, rules, assists, entry list, balance of performance and race options. Server name, passwords, car slots and network settings stay with the server."));

  const mkField = (label, tip, input) => {
    const f = el("div", { class: "field" });
    const lab = el("label", {});
    lab.appendChild(document.createTextNode(label));
    lab.appendChild(tipIcon(tip));
    f.append(lab, input);
    return f;
  };

  const nameInput = el("input", { type: "text", maxlength: "64", placeholder: "preset name, e.g. league-night" });
  const labelInput = el("input", { type: "text", maxlength: "100", placeholder: "display label, e.g. League Night" });
  const nameHint = el("p", { class: "preset-hint" });
  const overwriteHint = el("p", { class: "preset-hint warn hidden" });

  const nameField = mkField("Preset Name", "Short identifier used in the preset file name, e.g. league-night", nameInput);
  const hintBox = el("div", { class: "preset-hints" });
  hintBox.append(nameHint, overwriteHint);
  nameField.append(hintBox);
  const labelField = mkField("Display Label", "Friendly name shown in the preset list — defaults to the preset name if left blank", labelInput);
  const saveBtn = el("button", { class: "primary" }, "💾 Save Current Race Settings as Preset");

  const refreshHints = () => {
    const raw = nameInput.value.trim();
    const slug = presetSlug(raw);
    nameHint.textContent = raw ? `Saved as presets/${slug}.json` : "";
    const clash = Boolean(raw) && existingSlugs.has(slug);
    overwriteHint.textContent = clash ? `⚠ Preset “${slug}” exists — saving asks first` : "";
    overwriteHint.classList.toggle("hidden", !clash);
  };
  nameInput.addEventListener("input", refreshHints);

  saveBtn.onclick = async () => {
    const name = nameInput.value.trim();
    if (!name) { toast("Give the preset a name", "err"); nameInput.focus(); return; }
    saveBtn.disabled = true;
    try {
      const all = await api("/api/config");
      const preset = { name, label: labelInput.value.trim() || titleCase(name), configs: all };
      const send = (overwrite) => api("/api/presets", { method: "POST", body: JSON.stringify({ ...preset, overwrite }) });
      let res;
      try {
        res = await send(false);
      } catch (e) {
        if (e.status !== 409) throw e;
        // The list on this page may be out of date, so ask the server what would be lost.
        const slug = presetSlug(name);
        let old;
        try { old = (await api("/api/presets")).presets.find((p) => p.file === slug); } catch (e) { /* the question then shows the file name */ }
        if (!confirm(`Saving “${name}” will replace the preset “${old ? presetTitle(old) : slug}” (presets/${slug}.json). This cannot be undone.`)) return;
        res = await send(true);
      }
      toast(res.replaced ? `Preset “${name}” replaced` : `Preset “${name}” saved`, "ok");
      nameInput.value = "";
      labelInput.value = "";
      refreshHints();
      loadPresets();
    } catch (e) {
      if (e.problems) showProblems("Preset not saved", e, "Open the tabs named to fix them.");
      else toast("Save failed: " + e.message, "err");
    } finally {
      saveBtn.disabled = false;
    }
  };
  for (const input of [nameInput, labelInput]) {
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); saveBtn.click(); } });
  }

  savePanel.appendChild(el("div", { class: "preset-save-row" }, nameField, labelField, saveBtn));
  body.appendChild(savePanel);

  /* ---- saved presets ---- */
  const listPanel = el("div", { class: "panel" });
  listPanel.appendChild(el("div", { class: "panel-head" },
    el("h2", {}, "Saved presets"),
    el("button", { onclick: () => openImportDialog(existingSlugs) }, "Import Preset")));
  if (!existing.length) {
    listPanel.appendChild(el("p", { class: "muted" }, "No presets yet — save your first one above."));
  }
  for (const p of existing) {
    const card = el("div", { class: "preset-card" });
    const info = el("div");
    info.appendChild(el("strong", {}, presetTitle(p)));
    const sections = p.configs ? Object.keys(p.configs) : [];
    const bits = [];
    if (sections.length) bits.push(`${sections.length} section${sections.length === 1 ? "" : "s"}`);
    else if (!p._error) bits.push("no race settings");
    const stamp = fmtStamp(p.updated_at || p.created_at);
    if (stamp) bits.push(`updated ${stamp}`);
    if (bits.length || p.problems) {
      const meta = el("div", { class: "preset-meta" }, bits.join(" · "));
      if (p.problems) {
        // Counted by the server with the same check Apply and Export use.
        if (bits.length) meta.appendChild(document.createTextNode(" · "));
        meta.appendChild(el("span", {
          class: "needs-fixing",
          title: "Apply and Export will list the problems. Delete the preset, or save it again from corrected settings.",
        }, `⚠ needs fixing (${p.problems} problem${p.problems === 1 ? "" : "s"})`));
      }
      info.appendChild(meta);
    }
    if (sections.length) {
      info.appendChild(el("div", { class: "chips" }, ...sections.map((s) => el("span", { class: "chip" }, sectionLabel(s)))));
    }
    const actions = el("div", { class: "preset-actions" });
    actions.appendChild(el("button", { class: "small", onclick: (ev) => togglePreview(p, card, ev.target) }, "Preview"));
    if (sections.length && !p._error) {
      actions.appendChild(el("button", {
        class: "small",
        title: "Downloads race settings only. Includes driver names, nationalities and Steam IDs from the entry list.",
        onclick: () => exportPreset(p),
      }, "Export"));
    }
    actions.appendChild(el("button", { class: "small primary", onclick: () => applyPreset(p) }, "Apply"));
    actions.appendChild(el("button", { class: "small danger", onclick: () => deletePreset(p) }, "Delete"));
    card.append(info, actions);
    listPanel.appendChild(card);
  }
  body.appendChild(listPanel);
}

/* Forget cached config tabs after the live config changed, and refresh the open one. */
function reloadConfigTabs() {
  for (const k of Object.keys(loadedData)) delete loadedData[k];
  for (const k of Object.keys(notSaved)) delete notSaved[k];
  const active = $(".tab.active");
  if (active) { const id = active.id.replace("tab-", ""); const tab = CONFIG_TABS.find((t) => t.id === id); if (tab?.file) loadConfig(tab.file, id); }
}

/* Apply on a preset's card. */
function applyPreset(p) {
  const dialog = el("dialog", { class: "import-dialog", "aria-labelledby": "import-title" });
  guardDialog(dialog, () => dialog.remove());
  document.body.appendChild(dialog);
  return openApplyQuestion(dialog, {
    label: presetTitle(p),
    url: presetUrl(p),
    entries: p.configs?.entrylist?.entries,
    empty: !p._error && !Object.keys(p.configs || {}).length,
  });
}

/* Keep the dialog open while dialog._busy is set. A browser can close it all the same, for example
   on a second Escape or the back gesture of a phone; then it is opened again. */
function guardDialog(dialog, onClosed) {
  dialog.addEventListener("cancel", (e) => { if (dialog._busy) e.preventDefault(); });
  dialog.addEventListener("close", () => {
    if (dialog.open) return; // opened again before this event arrived
    if (dialog._busy) dialog.showModal();
    else onClosed();
  });
}

/* `text` with a full stop, unless it already ends like a sentence. */
const sentence = (text) => /[.!?]$/.test(text) ? text : text + ".";

/* True only if Docker says that the game server is not running. Asked afresh, because the sidebar
   may be out of date. False when the state is not known: no Docker, no container, an error, or no
   answer in time. A paused or restarting container counts as running, as in Docker. */
async function serverStopped() {
  const answer = api("/api/docker/status").catch(() => null);
  const late = new Promise((done) => setTimeout(() => done(null), 2000));
  const s = await Promise.race([answer, late]);
  return Boolean(s?.ok) && s.running === false && s.status !== "unknown"; // "unknown": Docker did not say
}

/* What applying `entries`, the entry list of a preset, takes away from the live one. */
async function entryListWarnings(entries, stopped) {
  if (!Array.isArray(entries)) return []; // forceEntryList alone does not replace the list
  const warnings = ["This preset has an entry list. It will replace your current one."];
  const again = "To restore them, tick your admins again in the Entry List tab " + (stopped ? "before you start the server." : "and restart.");
  // Steam IDs of the drivers in entries with the Server Admin tick.
  const admins = (list) => (Array.isArray(list) ? list : [])
    .filter((e) => isRow(e) && (e.isServerAdmin === 1 || e.isServerAdmin === true))
    .flatMap((e) => (Array.isArray(e.drivers) ? e.drivers : [])).map((d) => d?.playerID);
  try {
    const live = await api("/api/config/entrylist"); // the cached copy may be out of date
    const kept = admins(entries);
    if (admins(live?.entries).some((id) => !kept.includes(id))) {
      warnings.push(`Your current list has Server Admin ticks that this preset does not have. They will be lost. ${again}`);
    }
  } catch (e) {
    warnings.push(`Server Admin ticks in your current list may be lost. ${again}`);
  }
  return warnings;
}

/* Ask what to do with a preset, before anything is written. Apply and import share this.
   job: label, url, entries (undefined without an entry list), empty (no race settings);
   an import also has save(), which stores the preset, and back(err), for when that failed. */
async function openApplyQuestion(dialog, job) {
  const title = el("h2", { id: "import-title" }, `${job.save ? "Import" : "Apply"} “${job.label}”?`);
  // detail > 1: the second click of a double click, perhaps meant for the button that was here before.
  const closer = (label) => el("button", { type: "button", onclick: (ev) => { if (!(ev.detail > 1)) dialog.close(); } }, label);
  const cancelBtn = closer("Cancel");
  dialog.classList.add("apply-dialog");
  dialog.replaceChildren(title, el("p", { class: "muted" }, "Checking the server…"),
    el("div", { class: "dialog-actions" }, cancelBtn));
  // Open before waiting, so that a second click on Apply cannot open a second dialog.
  if (!dialog.open) dialog.showModal();
  cancelBtn.focus();

  const stopped = await serverStopped();
  const warnings = await entryListWarnings(job.entries, stopped);
  if (!dialog.open) return; // cancelled meanwhile
  // From here on nobody can type in a tab: the dialog is modal and stays open during the work.
  const unsaved = unsavedTabs();
  if (unsaved.length) {
    warnings.push(`Unsaved changes in ${unsaved.join(", ")} will be lost if you select ${stopped ? "No" : "Yes or No"}. ${job.save ? "Import Only and Cancel keep" : "Cancel keeps"} them.`);
  }

  const status = el("p", { class: "muted", role: "status" });
  const choice = (label, doing, apply, restart, attrs = {}) => el("button", { type: "button", ...attrs, onclick: async (ev) => {
    if (dialog._busy || ev.detail > 1) return;
    dialog._busy = true;
    for (const b of buttons) b.disabled = true;
    status.textContent = doing;
    let result;
    try {
      // The server may have stopped since the question was asked. Then write nothing and ask again.
      result = restart && await serverStopped() ? { askAgain: true } : await usePreset(job, apply, restart, stopped);
    } finally { dialog._busy = false; }
    if (result.done) { dialog.close(); toast(result.done, "ok"); return; }
    if (!dialog.open) dialog.showModal();
    if (result.askAgain) return openApplyQuestion(dialog, job);
    if (result.notSaved) { job.back(result.notSaved); return; }
    const closeBtn = closer("Close");
    title.textContent = result.title;
    dialog.replaceChildren(title, el("p", { class: "dialog-error", role: "alert" }, result.text),
      ...(result.err?.problems ? [problemList(result.err.problems, result.err.count)] : []),
      el("div", { class: "dialog-actions" }, closeBtn));
    closeBtn.focus();
  } }, label);
  const yesBtn = choice("Yes, Apply and Restart", "Applying and restarting…", true, true,
    stopped ? { class: "unavailable", "aria-describedby": "restart-unavailable" } : { class: "primary" });
  yesBtn.disabled = stopped;
  const buttons = [
    yesBtn,
    choice("No, Apply Only", "Applying…", true, false),
    ...(job.save ? [choice("Import Only", "Importing…", false, false)] : []),
    cancelBtn, // last, and with the focus, so that pressing Enter by accident changes nothing
  ];

  dialog.replaceChildren(
    title,
    ...(job.empty ? [el("p", {}, "This preset has no race settings, so applying it changes nothing.")] : []),
    stopped ? el("p", { class: "dialog-warning", id: "restart-unavailable" },
      "⚠ Restarting is disabled because the server is currently not running.")
      : el("p", { class: "dialog-warning" },
        "⚠ Selecting Yes will restart the server. Anyone connected will be disconnected and the current session will end."),
    el("p", {}, stopped ? "Selecting No will apply the settings. They will take effect when the server is started."
      : "Selecting No will apply the settings, but they won't take effect until the server is restarted."),
    ...(job.save ? [el("p", {}, "Selecting Import Only will save the preset to your list. Your current settings will not change.")] : []),
    ...warnings.map((w) => el("p", { class: "dialog-warning" }, `⚠ ${w}`)),
    status, el("div", { class: "dialog-actions" }, ...buttons));
  cancelBtn.focus({ preventScroll: true }); // on a small screen the text must be read first
  dialog.scrollTop = 0;
}

/* Save (import only), apply, restart: each step only after the one before it worked. `stopped`:
   the server was not running when the question was asked. Returns
   { done: message }, { notSaved: error }, or { title, text, err } to show in the dialog. */
async function usePreset(job, apply, restart, stopped) {
  if (job.save) {
    try { await job.save(); } catch (e) { return { notSaved: e }; }
    loadPresets();
    if (!apply) return { done: `Preset “${job.label}” imported` };
  }

  let res;
  try {
    res = await api(`${job.url}/apply`, { method: "POST" });
  } catch (e) {
    const reason = e.status === 404 ? "The preset no longer exists" : e.message;
    // Every answer below 500 is given before the first file is written, so the tabs keep their edits.
    if (e.status < 500) {
      return { title: "Preset not applied", err: e,
        text: `${job.save ? "The preset was imported, but it was not applied. " : ""}${sentence(reason)}${e.problems ? "" : " No changes were made."} The server was not restarted.` };
    }
    // Anything else, such as a disk error or a lost connection, can come after some or all of the
    // files were written. An open tab must not save its old values over them.
    reloadConfigTabs();
    return { title: "Apply failed",
      text: `${job.save ? "The preset was imported, but applying it failed" : "Applying the preset failed"}: ${sentence(reason)} Some settings may already have changed. Check them in their tabs. The server was not restarted.` };
  }
  reloadConfigTabs();
  if (!restart) {
    const updated = res.applied ? ` — updated: ${res.applied.join(", ") || "nothing"}` : "";
    const next = res.applied?.length === 0 ? ""
      : stopped ? " The new settings take effect when the server is started." : " Restart the server to use the new settings.";
    return { done: `${job.save ? "Imported and applied" : "Applied"} “${job.label}”${updated}.${next}` };
  }

  let problem = "";
  try {
    const r = await api("/api/docker", { method: "POST", body: JSON.stringify({ action: "restart" }) });
    if (!r.ok) problem = r.error || "no response from Docker";
  } catch (e) { problem = e.message; }
  setTimeout(loadDockerStatus, 1500);
  if (!problem) return { done: `“${job.label}” is now active. The server is restarting.` };
  return { title: "Restart not confirmed",
    text: `The preset was ${job.save ? "imported and " : ""}applied, but the restart was not confirmed: ${sentence(problem)} Check the server status on the Dashboard.` };
}

/* Download a preset as a portable file. Uses fetch rather than a plain link so
   errors become a message and an expired session goes to the login page. */
async function exportPreset(p) {
  try {
    const r = await fetch(`${presetUrl(p)}/export`);
    if (r.status === 401) { window.location.href = "/login"; return; }
    if (!r.ok) {
      const body = await r.json().catch(() => ({}));
      throw apiError(r.status, body);
    }
    const url = URL.createObjectURL(await r.blob());
    const a = el("a", { href: url, download: `${presetSlug(p.file)}.accpreset.json` });
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
    toast(`Exported “${presetTitle(p)}”`, "ok");
  } catch (e) {
    if (e.problems) showProblems("Preset not exported", e);
    else toast("Export failed: " + e.message, "err");
  }
}

/* ---- import dialog ---- */
const MAX_IMPORT_BYTES = 1024 * 1024; // same limit as preset_transfer.py

/* Choose a file and name it. The server checks it, then openApplyQuestion() asks what to
   do with it. A 409 adds the slug to existingSlugs. */
function openImportDialog(existingSlugs) {
  const dialog = el("dialog", { class: "import-dialog", "aria-labelledby": "import-title" });

  // Without this, a file dropped outside the drop zone replaces the whole app.
  const blockDrop = (e) => e.preventDefault();
  window.addEventListener("dragover", blockDrop);
  window.addEventListener("drop", blockDrop);
  guardDialog(dialog, () => {
    window.removeEventListener("dragover", blockDrop);
    window.removeEventListener("drop", blockDrop);
    dialog.remove();
  });

  let file = null;
  let uploading = false;

  const fileInput = el("input", { type: "file", accept: ".json,application/json", class: "hidden" });
  const chooseBtn = el("button", { type: "button", onclick: () => fileInput.click() }, "Choose File");
  const fileName = el("p", { class: "import-file muted" }, "No file chosen");
  const dropZone = el("div", { class: "drop-zone" },
    el("p", {}, "Drag a preset file here, or choose a file"), chooseBtn, fileInput, fileName);

  const nameInput = el("input", { type: "text", id: "import-name", maxlength: "64", placeholder: "preset name, e.g. league-night" });
  const nameHint = el("p", { class: "preset-hint" });
  const labelInput = el("input", { type: "text", id: "import-label", maxlength: "100", placeholder: "display label, e.g. League Night" });

  const replaceText = el("p", { class: "preset-hint warn" });
  const replaceBox = el("input", { type: "checkbox", id: "import-replace" });
  const replaceWarning = el("div", { class: "replace-warning hidden" }, replaceText,
    el("div", { class: "toggle-row" }, replaceBox, el("label", { for: "import-replace" }, "Replace existing preset")));

  const errorLine = el("p", { class: "dialog-error hidden", role: "alert" });
  const problemsBox = el("div");
  const importBtn = el("button", { type: "button", class: "primary" }, "Import");
  const cancelBtn = el("button", { type: "button", onclick: () => dialog.close() }, "Cancel");
  const fields = el("fieldset", {}, dropZone,
    el("div", { class: "field" }, el("label", { for: "import-name" }, "Preset Name"), nameInput, nameHint),
    el("div", { class: "field" }, el("label", { for: "import-label" }, "Display Label (optional)"), labelInput),
    replaceWarning);

  /* `err` with a problem list adds the list under the message. */
  const showError = (msg, err = null) => {
    errorLine.textContent = msg;
    errorLine.classList.toggle("hidden", !msg);
    problemsBox.replaceChildren(...(msg && err?.problems ? [problemList(err.problems, err.count)] : []));
  };
  const refresh = () => {
    const name = nameInput.value.trim();
    const slug = presetSlug(name);
    const clash = Boolean(name) && existingSlugs.has(slug);
    nameHint.textContent = name ? `Saved as presets/${slug}.json` : "";
    replaceText.textContent = clash ? `⚠ A preset named “${slug}” already exists` : "";
    replaceWarning.classList.toggle("hidden", !clash);
    fileName.textContent = file ? file.name : "No file chosen";
    fields.disabled = uploading;
    importBtn.disabled = uploading || !file || !name || (clash && !replaceBox.checked);
    importBtn.textContent = uploading ? "Checking…" : "Import";
  };
  const nameChanged = () => { replaceBox.checked = false; refresh(); };

  const typed = new Set(); // fields the user filled in; choosing a file never changes these
  const prefill = (info) => {
    for (const [input, value] of [[nameInput, info?.name], [labelInput, info?.label]]) {
      if (!typed.has(input)) input.value = typeof value === "string" ? value.trim().slice(0, input.maxLength) : "";
    }
  };

  const selectFile = async (picked) => {
    let problem = "";
    if (!picked.name.toLowerCase().endsWith(".json")) problem = "Choose a preset file with a name ending in .json";
    else if (picked.size > MAX_IMPORT_BYTES) problem = "The file is too large (limit 1 MB)";
    file = problem ? null : picked;
    replaceBox.checked = false; // the user agreed to it for the previous file
    if (!problem) prefill(null); // forget what the previous file filled in
    showError(problem);
    refresh();
    if (problem) return;

    let text;
    try {
      text = await picked.text();
    } catch (e) { // e.g. a folder, or a file deleted since it was chosen
      if (file !== picked) return;
      file = null;
      showError("The file could not be read");
      refresh();
      return;
    }
    if (file !== picked) return; // another file was chosen meanwhile
    let info;
    try { info = JSON.parse(text)?.preset; } catch (e) { /* the server gives the final answer */ }
    prefill(info);
    refresh();
  };

  fileInput.addEventListener("change", () => {
    const picked = fileInput.files[0];
    if (picked) selectFile(picked);
    fileInput.value = ""; // so that choosing the same file again fires "change"
  });
  dropZone.addEventListener("dragover", () => dropZone.classList.toggle("dragging", !uploading));
  dropZone.addEventListener("dragleave", (e) => {
    if (!dropZone.contains(e.relatedTarget)) dropZone.classList.remove("dragging");
  });
  dropZone.addEventListener("drop", (e) => {
    dropZone.classList.remove("dragging");
    const dropped = e.dataTransfer.files;
    if (uploading || !dropped.length) return;
    if (dropped.length > 1) showError("Choose one file at a time");
    else selectFile(dropped[0]);
  });
  nameInput.addEventListener("input", nameChanged);
  replaceBox.addEventListener("change", refresh);
  for (const input of [nameInput, labelInput]) {
    input.addEventListener("input", () => { if (input.value.trim()) typed.add(input); else typed.delete(input); });
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); importBtn.click(); } });
  }

  const failed = (e, more = "") => {
    uploading = false;
    if (e.status === 409) { existingSlugs.add(presetSlug(nameInput.value.trim())); replaceBox.checked = false; }
    refresh();
    showError(`Import failed: ${more ? sentence(e.message) + more : e.message}`, e);
  };

  importBtn.onclick = async () => {
    const name = nameInput.value.trim();
    const label = labelInput.value.trim() || titleCase(name);
    const fd = new FormData(); // sent twice, so that what is saved is what was checked
    // Empty headers: the browser must set the multipart boundary itself. A reply without a slug
    // must stop the import: applying could then use an older preset with this name.
    const send = async (path) => {
      const res = await api(path, { method: "POST", body: fd, headers: {} });
      if (!res.slug) throw new Error("The server's reply could not be read");
      return res;
    };
    uploading = true;
    showError("");
    refresh();
    try {
      fd.append("file", new Blob([await file.arrayBuffer()]), file.name);
      fd.append("name", name);
      fd.append("label", label);
      fd.append("overwrite", String(replaceBox.checked));
      const found = await send("/api/presets/import/check");
      if (!dialog.open) return; // cancelled; nothing was saved
      openApplyQuestion(dialog, {
        label: found.label,
        url: `/api/presets/${found.slug}`,
        entries: found.has_entries ? [] : undefined, // an import never brings Server Admin ticks
        save: () => send("/api/presets/import"),
        back: (e) => {
          dialog.classList.remove("apply-dialog");
          dialog.replaceChildren(...form);
          const refused = e.status < 500;
          failed(e, refused ? " Nothing was saved or applied."
            : " The preset may have been saved. Nothing was applied and the server was not restarted.");
          if (!refused) loadPresets();
        },
      });
    } catch (e) { failed(e); }
  };

  const form = [
    el("h2", { id: "import-title" }, "Import preset"),
    el("p", { class: "hint muted" }, "Checks the file, then asks what to do with it. Nothing is saved before you choose."),
    fields, errorLine, problemsBox,
    el("div", { class: "dialog-actions" }, cancelBtn, importBtn)];
  dialog.append(...form);
  refresh();
  document.body.appendChild(dialog);
  dialog.showModal();
}

async function deletePreset(p) {
  if (!confirm(`Delete preset “${presetTitle(p)}”? This cannot be undone.`)) return;
  try {
    await api(presetUrl(p), { method: "DELETE" });
    toast("Preset deleted", "ok");
    loadPresets();
  } catch (e) { toast("Delete failed: " + e.message, "err"); }
}

/* A config value as the comparisons show it: as the form does for a tick box or a list to pick from,
   else as it is stored. `exact` shows text in quotes, for text in lists. `full` never shortens or
   beautifies it: text in lists then has quotes around it, and nothing else is added. */
function fmtVal(v, { field, exact = false, full = false } = {}) {
  if (v == null || (v === "" && !exact)) return "—";
  if (field?.type === "toggle" && [0, 1, true, false].includes(v)) return Number(v) ? "On" : "Off";
  if (field?.options) {
    const options = optionsOf(field), value = listValue(options, field.flag && typeof v === "boolean" ? Number(v) : v);
    const option = options.find(([o]) => o === value);
    if (option) return option[1];
  }
  const s = typeof v !== "string" ? JSON.stringify(v) : full ? (exact ? `"${v}"` : v) : exact ? JSON.stringify(v) : prettyName(v);
  return s.length > 60 && !full ? s.slice(0, 57) + "…" : s;
}

/* One change as a row: name, then old → new (or just new + a "new" tag). `change` comes from
   changesIn(). how: `full` as in fmtVal(); `tag` says whose change it is; `words` adds the words that
   a screen reader needs, and a tag for a setting that is gone. `second`: another change of the same
   setting, as [change, how]. */
function diffRow(change, how = {}, second = null) {
  const row = el("div", { class: "diff-row" }, el("span", { class: "diff-key" }, change.name));
  const vals = [diffVals(change, how), ...(second ? [diffVals(...second)] : [])];
  row.appendChild(second ? el("div", { class: "diff-sides" }, ...vals) : vals[0]);
  return row;
}

function diffVals({ field, before, after, inList, secret }, { full, tag, words } = {}) {
  const vals = el("span", { class: "diff-vals" });
  const add = (cls, text) => vals.append(el("span", { class: cls }, text));
  const say = (text) => { if (words) add("sr-only", text); };
  if (secret) add("diff-new", "changed (not shown)");
  else {
    let texts = [before, after].map((v) => fmtVal(v, { field, exact: inList, full }));
    // Different in the file but alike in the form, such as true and 1: say what the file has.
    if (texts[0] === texts[1]) texts = [before, after].map((v) => (v == null ? "—" : fmtVal(v, { exact: true, full })));
    if (before != null) {
      say("from ");
      add("diff-old", texts[0]);
      add("diff-arrow", "→");
      say(" to ");
    }
    add("diff-new", texts[1]);
    if (before == null) add("diff-tag", "new");
    if (words && texts[1] === "—") add("diff-tag gone", "removed");
  }
  if (tag) add("diff-tag " + tag, tag);
  return vals;
}

/* The changes between two values of the setting `key`, as [{ name, field, before, after, secret,
   inList }]. `fields` are the settings of its level, see fieldsOf(). Names are the labels of the form;
   a setting without one keeps its own name. Lists of rows are compared row by row, by position,
   because a save or an apply replaces the whole list: "Entry 2 › Driver 1 › Nationality", 2, 14.
   how: `same` compares two values; `expand` lists a new row setting by setting. */
const ROW_NAMES = { entries: "Entry", sessions: "Session", drivers: "Driver" };
const sameJson = (a, b) => (a == null && b == null) || JSON.stringify(a) === JSON.stringify(b);
function changesIn(fields, key, before, after, how = {}, prefix = "") {
  const { same = sameJson, expand = false } = how;
  const field = fields?.find((f) => f.key === key);
  const change = (name, a, b, more) => ({ name: prefix + name, before: a, after: b, inList: prefix !== "", ...more });
  if (same(before, after)) return [];
  const old = expand && before == null ? [] : before;
  if (!ROW_NAMES[key] || !Array.isArray(old) || !Array.isArray(after)) {
    return [change(field?.label || key, before, after, { field, secret: isPassword(key) })];
  }
  const out = [];
  for (let i = 0; i < Math.max(old.length, after.length); i++) {
    const [a, b, name] = [old[i], after[i], `${ROW_NAMES[key]} ${i + 1}`];
    if (same(a, b)) continue;
    const from = expand && a == null ? {} : a;
    const had = out.length;
    if (isRow(from) && isRow(b)) {
      for (const k of new Set([...Object.keys(from), ...Object.keys(b)])) out.push(...changesIn(field?.fields, k, from[k], b[k], how, `${prefix}${name} › `));
      if (a != null || out.length > had) continue; // else a new row that is empty
    }
    out.push(change(name, a, b, { inList: true }));
  }
  return out;
}
const MAX_PREVIEW_ROWS = 50; // per section

async function togglePreview(p, card, btn) {
  let box = card.querySelector(".preview");
  if (box) { box.remove(); btn.textContent = "Preview"; return; }
  btn.textContent = "Hide";
  box = el("div", { class: "preview preset-diff" }, el("div", { class: "muted" }, "comparing with current config…"));
  card.appendChild(box);
  try {
    const current = await api("/api/config");
    box.innerHTML = "";
    let changes = 0;
    let unreadable = 0;
    for (const [section, values] of Object.entries(p.configs || {})) {
      const cur = current[section] || {};
      if (cur && typeof cur === "object" && "_error" in cur) { // the live file is not valid JSON
        unreadable++;
        box.appendChild(el("div", { class: "diff-section" }, sectionLabel(section)));
        box.appendChild(el("div", { class: "dialog-warning" },
          `Current ${sectionLabel(section)}: ${cur._error}. Applying this preset will be refused until the file is fixed.`));
        continue;
      }
      const rows = [];
      for (const [key, val] of Object.entries(values || {})) {
        const fields = fieldsOf(section), field = fields.find((f) => f.key === key);
        if (!(key in cur)) rows.push({ name: field?.label || key, field, before: null, after: val });
        else rows.push(...changesIn(fields, key, cur[key], val));
      }
      if (!rows.length) continue;
      changes += rows.length;
      box.appendChild(el("div", { class: "diff-section" }, sectionLabel(section)));
      for (const r of rows.slice(0, MAX_PREVIEW_ROWS)) box.appendChild(diffRow(r));
      if (rows.length > MAX_PREVIEW_ROWS) box.appendChild(el("div", { class: "muted" }, `…and ${rows.length - MAX_PREVIEW_ROWS} more`));
    }
    if (changes) {
      box.appendChild(el("div", { class: "diff-note muted" },
        `${changes} change${changes === 1 ? "" : "s"} — everything else stays as it is.`));
    } else if (!unreadable) {
      box.appendChild(el("div", { class: "muted" }, "No changes — the preset matches the current config."));
    }
  } catch (e) {
    box.innerHTML = "";
    box.appendChild(el("div", {}, "⚠ " + e.message));
  }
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
    detail.appendChild(el("h2", {}, `${d.sessionType || "?"} session — ${d.trackName ? prettyName(d.trackName) : "?"}`));
    const board = d.sessionResult?.leaderboard || d.leaderboard || [];
    if (Array.isArray(board) && board.length) {
      const table = el("table", { class: "editor" });
      table.innerHTML = "<thead><tr><th>Pos</th><th>Best Lap</th><th>Last Lap</th><th>Total Time</th><th>Laps</th></tr></thead><tbody></tbody>";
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

    // laps
    const laps = Array.isArray(d.laps) ? d.laps : [];
    if (laps.length) {
      detail.appendChild(el("h2", { style: "margin-top:18px" }, "Laps"));
      const lt = el("table", { class: "editor" });
      lt.innerHTML = "<thead><tr><th>#</th><th>Car</th><th>Driver</th><th>Lap Time</th><th>Valid</th></tr></thead><tbody></tbody>";
      const ltb = lt.querySelector("tbody");
      laps.forEach((lp, i) => {
        const tr = el("tr");
        tr.append(
          el("td", {}, String(i + 1)),
          el("td", {}, lp.carId != null ? String(lp.carId) : "—"),
          el("td", {}, lp.driverIndex != null ? String(lp.driverIndex + 1) : "—"),
          el("td", {}, fmtLap(lp.laptime)),
          el("td", {}, lp.isValidForBest ? "✓" : "✗"),
        );
        ltb.appendChild(tr);
      });
      detail.appendChild(lt);
    }

    // penalties
    const pens = Array.isArray(d.penalties) ? d.penalties : [];
    if (pens.length) {
      detail.appendChild(el("h2", { style: "margin-top:18px" }, "Penalties"));
      const pt = el("table", { class: "editor" });
      pt.innerHTML = "<thead><tr><th>Car</th><th>Driver</th><th>Reason</th><th>Penalty</th><th>Value</th><th>Lap</th><th>Cleared</th></tr></thead><tbody></tbody>";
      const ptb = pt.querySelector("tbody");
      pens.forEach((pn) => {
        const tr = el("tr");
        tr.append(
          el("td", {}, pn.carId != null ? String(pn.carId) : "—"),
          el("td", {}, pn.driverIndex != null ? String(pn.driverIndex + 1) : "—"),
          el("td", {}, pn.reason || "—"),
          el("td", {}, pn.penalty || "—"),
          el("td", {}, pn.penaltyValue != null ? String(pn.penaltyValue) : "—"),
          el("td", {}, pn.violationInLap != null ? String(pn.violationInLap + 1) : "—"),
          el("td", {}, pn.clearedInLap != null ? String(pn.clearedInLap + 1) : "—"),
        );
        ptb.appendChild(tr);
      });
      detail.appendChild(pt);
    }
  } catch (e) {
    detail.innerHTML = `<p class="muted">⚠ ${e.message}</p>`;
  }
}

/* ============================================================
   Account
   ============================================================ */
async function loadAccount() {
  const body = $("#body-account");
  body.innerHTML = '<p class="muted">loading…</p>';
  let me = { user: "", version: "" };
  try { me = await api("/api/auth/me"); } catch (e) { /* fall back to defaults */ }
  body.innerHTML = "";

  const panel = el("div", { class: "panel" });
  panel.appendChild(el("h2", {}, "Account"));
  panel.appendChild(el("p", {}, "Signed in as ", el("strong", {}, me.user || "admin"), "."));

  const form = el("div", { class: "form-grid", style: "max-width:540px" });
  const mkField = (label, input, hint) => {
    const f = el("div", { class: "field" });
    const lab = el("label", {});
    lab.appendChild(document.createTextNode(label));
    if (hint) lab.appendChild(tipIcon(hint));
    f.appendChild(lab);
    f.appendChild(input);
    return f;
  };
  const cur = el("input", { type: "password", autocomplete: "current-password" });
  const np = el("input", { type: "password", autocomplete: "new-password" });
  const cp = el("input", { type: "password", autocomplete: "new-password" });
  form.append(
    mkField("Current Password", cur),
    mkField("New Password", np, "At least 4 characters"),
    mkField("Confirm New Password", cp),
  );
  panel.appendChild(form);

  const saveBar = el("div", { class: "save-bar" });
  const saveBtn = el("button", { class: "primary" }, "Change Password");
  const state = el("span", { class: "muted" });
  saveBtn.onclick = async () => {
    state.textContent = "saving…";
    try {
      await api("/api/auth/password", {
        method: "POST",
        body: JSON.stringify({ current_password: cur.value, new_password: np.value, confirm_password: cp.value }),
      });
      state.textContent = "password updated ✓";
      toast("Password changed", "ok");
      cur.value = np.value = cp.value = "";
    } catch (e) {
      state.textContent = "⚠ " + e.message;
      toast("Password change failed: " + e.message, "err");
    }
  };
  saveBar.append(saveBtn, state);
  panel.appendChild(saveBar);
  body.appendChild(panel);

  const sessionPanel = el("div", { class: "panel" });
  sessionPanel.appendChild(el("h2", {}, "Session"));
  sessionPanel.appendChild(el("p", { class: "muted" },
    `App version ${me.version ? "v" + me.version : "?"}. A session lasts 30 days and survives container restarts — signing out asks you to sign in again.`));
  sessionPanel.appendChild(el("div", { class: "row" },
    el("button", { onclick: () => { window.location.href = "/logout"; } }, "Sign Out")));
  body.appendChild(sessionPanel);
}

async function syncAccount() {
  try {
    const me = await api("/api/auth/me");
    const vt = $("#version-tag");
    if (vt && me.version) vt.textContent = "v" + me.version;
  } catch (e) { /* the page works fine without this */ }
}

/* ============================================================
   Wire up
   ============================================================ */
const TAB_IDS = ["dashboard", ...CONFIG_TABS.map((t) => t.id)];

/* Restore the last tab: URL hash wins, then localStorage, else dashboard. */
function initialTab() {
  const fromHash = location.hash.replace("#", "");
  if (TAB_IDS.includes(fromHash)) return fromHash;
  try {
    const saved = localStorage.getItem("acc-tab");
    if (TAB_IDS.includes(saved)) return saved;
  } catch (e) { /* storage unavailable */ }
  return "dashboard";
}

buildNav();
showTab(initialTab());
loadDashboard();
syncAccount();

window.addEventListener("hashchange", () => {
  const h = location.hash.replace("#", "");
  if (TAB_IDS.includes(h)) showTab(h);
});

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