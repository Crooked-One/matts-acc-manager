"use strict";

/* ============================================================
   Matt's ACC Manager — GUI logic (v0.3.3)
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
    { key: "isPrepPhaseLocked", label: "Lock Preparation Phase", type: "toggle", hint: "On = drivers who did not take part in qualifying cannot join before the grid forms (ACC 1.5.1 changelog)" },
    { key: "doDriverSwapBroadcast", label: "Broadcast Driver Swaps", type: "toggle", hint: "Announce driver swaps to all drivers" },
    { key: "shortFormationLap", label: "Short Formation Lap", type: "toggle", hint: "Use a shortened formation lap before the race" },
    { key: "formationLapType", label: "Formation Lap Type", type: "number", min: 0, max: 5, hint: "3 = default, with position control; 0 = old limiter lap; 1 = free, private servers only. The handbook does not describe other values" },
    { key: "allowAutoDQ", label: "Auto Disqualify", type: "toggle", hint: "1 = rule-breakers are disqualified automatically; 0 = they get a 30s Stop&Go penalty with three laps to use /dq or /clear" },
    { key: "randomizeTrackWhenEmpty", label: "Randomize Track When Empty", type: "toggle", hint: "Switch to a random track when the last driver leaves (resets to the first session)" },
    { key: "ignorePrematureDisconnects", label: "Ignore Premature Disconnects", type: "toggle", hint: "Keep on — stops drivers losing connections at random (Kunos recommends leaving this on)" },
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
    { key: "maxDriversCount", label: "Max Drivers per Car", type: "number", min: -1, hint: "Drivers sharing one car (endurance); -1, or 1 or more",
      zeroNote: "0 is not accepted. Use -1, or 1 or more." },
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
  event: [{ key: "sessions", label: "Sessions", fields: SESSION_FIELDS }],
  entrylist: [FORCE_ENTRY_LIST, { key: "entries", label: "Cars", fields: ENTRY_FIELDS }],
  bop: [{ key: "entries", label: "BoP Entries", fields: BOP_FIELDS }],
}[file] || [])];
/* The options of a field as [[value, label], …]. */
const optionsOf = (field) => field.options.map((o) => (Array.isArray(o) ? o : [o, prettyName(o)]));
/* Labels of a table's columns. The texts are ours, so they may go in as HTML. */
const headCells = (fields) => fields.map((f) => `<th>${f.label} ${tipHtml(f.hint)}</th>`).join("");

const CONFIG_TABS = [
  { id: "settings", label: "Server", file: "settings" },
  { id: "configuration", label: "Network", file: "configuration" },
  { id: "event", label: "Race Weekend", file: "event" },
  { id: "eventRules", label: "Race Rules", file: "eventRules" },
  { id: "assistRules", label: "Assists", file: "assistRules" },
  { id: "entrylist", label: "Entry List", file: "entrylist" },
  { id: "bop", label: "Balance of Performance", file: "bop" },
  { id: "presets", label: "Presets", file: null },
  { id: "results", label: "Results", file: null },
  { id: "account", label: "Account", file: null },
];

const loadedData = {}; // file name -> last loaded JSON; null: its tab shows a file that cannot be read, for repair
const unsavedIn = {}; // file name -> function: does its tab hold changes that were not saved?
const awaited = {}; // file name -> shared by the loads that may still fill its tab. The first good answer does
let liveTimer = null;

/* ---------- helpers ---------- */
function toast(msg, kind = "ok") {
  const t = $("#toast");
  t.textContent = msg;
  t.className = "toast " + kind;
  clearTimeout(t._h);
  t._h = setTimeout(() => (t.className = "toast hidden"), 3500);
}
/* Hide a success toast that is still there. An error stays. */
function hideSuccess() {
  const t = $("#toast");
  if (t.classList.contains("ok")) t.className = "toast hidden";
}

/* The text beside a button. One that ends in ✓ fades after a while; others stay until replaced. */
function buttonNote(note, text) {
  clearTimeout(note._h); // an older timer must not remove this text
  note.classList.remove("fading");
  note.textContent = text;
  if (!text.endsWith("✓")) return;
  note._h = setTimeout(() => {
    note.classList.add("fading");
    note._h = setTimeout(() => buttonNote(note, ""), 500); // as long as the transition in styles.css
  }, 3500);
}

/* What the app says about an answer that is not its own. */
const UNREADABLE = "The server's reply could not be read";
const notKnown = (what) => `${UNREADABLE}, so it is not known whether ${what}.`;

/* `withVersion`: answer { body, version }, for a config file.
   `opts.confirmed`: needed for every request that changes something. Given the answer, it returns
   true if that is the app's own. With a good status and any other answer, such as the page of a proxy,
   the change may have been made or not: api() then throws an error with `unconfirmed` and no status.
   `opts.stay`: for a request that no click asked for. Without a session it only fails: leaving the
   page by itself would discard unsaved changes in the other tabs.
   X-ACC-Manager tells the server that this page sent the request. See _from_another_origin(). */
async function api(path, opts = {}, withVersion = false) {
  const headers = { "X-ACC-Manager": "1", ...(opts.headers || { "Content-Type": "application/json" }) };
  const r = await fetch(path, { ...opts, headers });
  if (r.status === 401) {
    if (!opts.stay) window.location.href = "/login";
    throw Object.assign(new Error("Not authenticated"), { status: 401 });
  }
  let readable = true;
  const body = await r.json().catch(() => { readable = false; return {}; });
  if (!r.ok) throw apiError(r.status, body);
  // Data that was asked for must not be taken as empty: a form would show it as empty settings.
  const reads = (opts.method || "GET") === "GET";
  if (reads && !readable) throw new Error(UNREADABLE);
  if (!reads && !(isRow(body) && opts.confirmed?.(body))) {
    hideSuccess(); // that of an earlier change would look like the result of this one
    throw Object.assign(new Error(UNREADABLE), { unconfirmed: true });
  }
  return withVersion ? { body, version: r.headers?.get("X-Config-Version") } : body;
}

/* Turn an error answer into an Error. A detail object carries a problem list, an unreadable file,
   what was changed in the file since it was loaded, or what a failed write left behind: `disk` with
   unchanged, existed, advice and, after a failed save or apply, version or sections. */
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
  err.disk = obj?.disk || null;
  err.outdated = obj?.outdated || null; // the list of changes is no longer true: "changed" or "stopped"
  return err;
}

/* Start, stop or restart the game server. A refusal by Docker is an answer too: { ok: false, error }. */
const dockerAction = (action) => api("/api/docker", { method: "POST", body: JSON.stringify({ action }),
  confirmed: (r) => (r.ok === true ? r.action === action : r.ok === false && typeof r.error === "string") });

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

/* Modal dialog after a change that the disk refused or that was not confirmed, one paragraph per text.
   `back` gets the focus afterwards. It is mostly the button that started the change: that was disabled,
   locked or removed meanwhile, so the browser cannot return the focus by itself. It can be a function
   that finds the element on closing, for one that may be drawn again while the dialog is open. */
function showMessage(title, texts, back) {
  if ($("#message-text")?.textContent === texts[0]) return; // a button pressed twice, with the same result
  // detail > 1: the second click of a double click on that button.
  const closeBtn = el("button", { type: "button", class: "primary", onclick: (ev) => { if (!(ev.detail > 1)) dialog.close(); } }, "Close");
  const dialog = el("dialog", { class: "import-dialog", "aria-labelledby": "message-title", "aria-describedby": "message-text" },
    el("h2", { id: "message-title" }, title),
    ...texts.map((text, i) => el("p", i ? {} : { id: "message-text" }, text)),
    el("div", { class: "dialog-actions" }, closeBtn));
  dialog.addEventListener("close", () => { dialog.remove(); (typeof back === "function" ? back() : back)?.focus({ preventScroll: true }); });
  document.body.appendChild(dialog);
  dialog.showModal();
  closeBtn.focus();
}

/* Keep the rest of a double click from pressing what is there now, after `first`, its first click,
   opened or closed a dialog. Not every phone counts taps, so time and place decide too. */
function ignoreDoubleClick(first) {
  if (!first?.detail) return; // pressed with a key
  const types = ["mousedown", "click", "keydown"];
  const next = (ev) => {
    const same = ev.timeStamp - first.timeStamp < 500 && Math.hypot(ev.clientX - first.clientX, ev.clientY - first.clientY) < 20;
    if (ev.detail > 1 || (ev.detail && same)) { ev.preventDefault(); ev.stopImmediatePropagation(); return; }
    for (const type of types) window.removeEventListener(type, next, true);
  };
  for (const type of types) window.addEventListener(type, next, true);
}

/* Ask before something is done, instead of confirm(). `about`: the elements below the heading. `yes`:
   the button that goes on. `click`: the event that led here. Resolves to true, or to false after
   Cancel, Escape or the back gesture of a phone. */
function askFirst(title, about, yes, click) {
  return new Promise((resolve) => {
    const answer = (value) => (ev) => { ignoreDoubleClick(ev); resolve(value); dialog.close(); dialog.remove(); };
    const cancelBtn = el("button", { type: "button", onclick: answer(false) }, "Cancel");
    const dialog = el("dialog", { class: "import-dialog ask-dialog", "aria-labelledby": "ask-title", "aria-describedby": "ask-about" },
      el("h2", { id: "ask-title" }, title),
      el("div", { id: "ask-about" }, ...about),
      el("div", { class: "dialog-actions" },
        el("button", { type: "button", class: "primary", onclick: answer(true) }, yes),
        cancelBtn)); // last, and with the focus, so that pressing Enter by accident changes nothing
    dialog.addEventListener("close", () => { dialog.remove(); resolve(false); }); // counts only if no button did
    document.body.appendChild(dialog);
    dialog.showModal();
    cancelBtn.focus({ preventScroll: true }); // on a small screen the text must be read first
    dialog.scrollTop = 0;
    ignoreDoubleClick(click);
  });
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

/* The items in the lists of the config files: the setting that holds the list, the words for one and
   for several, and how many `data` has. Anything can be in a damaged file, and counts as none. */
const listLength = (list) => (Array.isArray(list) ? list.length : 0);
const ITEM_KINDS = {
  event: [{ key: "sessions", one: "session", many: "sessions", count: (data) => listLength(data.sessions) }],
  entrylist: [
    { key: "entries", one: "car entry", many: "car entries", count: (data) => listLength(data.entries) },
    { key: "entries", one: "driver", many: "drivers",
      count: (data) => (Array.isArray(data.entries) ? data.entries : []).reduce((sum, e) => sum + listLength(e?.drivers), 0) },
  ],
  bop: [{ key: "entries", one: "BoP entry", many: "BoP entries", count: (data) => listLength(data.entries) }],
};
const itemKinds = (name) => ITEM_KINDS[name] || [];

/* How many items fewer `after` has than `before`, for each of itemKinds(name). Below 0: more. */
const fewerItems = (name, before, after) => itemKinds(name).map((kind) => kind.count(before) - kind.count(after));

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
  const items = [{ id: "dashboard", label: "Dashboard" }, ...CONFIG_TABS];
  for (const item of items) {
    const b = el("button", { onclick: () => showTab(item.id) }, item.label);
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
  if (id === "dashboard") resumeWho();
  const tab = CONFIG_TABS.find((t) => t.id === id);
  if (!tab) return;
  // While a tab is saving it stays as it is: renderEditor() updates it afterwards.
  if (tab.file && mustLoad(tab.file) && !$("#body-" + id).inert) loadConfig(tab.file, tab.id);
  if (id === "presets") loadPresets();
  if (id === "results") loadResults();
  if (id === "account") loadAccount();
}

/* ============================================================
   Config editors (form + JSON fallback)
   ============================================================ */
/* Does opening the tab read its file? A file for repair is read again until its text is changed: it
   may have been fixed elsewhere. */
function mustLoad(name) {
  return !(name in loadedData) || (loadedData[name] === null && !unsavedIn[name]?.());
}

async function loadConfig(name, tabId, after) {
  delete unsavedIn[name]; // it reads the controls that are removed here
  $("#body-" + tabId).innerHTML = '<p class="muted">loading…</p>';
  const mine = awaited[name] ??= {};
  let read, error;
  try { read = await readConfig(name); } catch (e) { error = e; }
  if (awaited[name] !== mine) return; // another load has filled the tab, or the file has changed since
  if (error) showLoadError(name, tabId, error);
  else showConfig(name, tabId, read, after);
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
  delete savedNotes[name]; // its text goes with the old tab
  loadedData[name] = read.unreadable ? null : read.data;
  delete awaited[name]; // a later answer must not replace what is typed from here on
  delete unsavedIn[name];
  renderEditor(name, tabId, read, after);
}

/* No form and no Save: there is nothing to edit that would be safe to write back. */
function showLoadError(name, tabId, e) {
  // Nothing stays cached, not even what was just saved, so opening the tab again reads the file again.
  delete loadedData[name];
  delete unsavedIn[name];
  $("#body-" + tabId).replaceChildren(
    el("div", { class: "repair-warning", role: "alert" },
      el("p", {}, "Could not load this file"), el("p", {}, e.message)),
    el("button", { class: "primary", onclick: () => loadConfig(name, tabId) }, "Try Again"));
}

/* `unreadable` ({message, line, column, text, version}) opens repair mode for a file that is not
   valid JSON. `problems` ({problems, count}) lists invalid values in a file that reads.
   At most one of the two is set. `after`, when an answer to the save dialog led here: `inJson` shows
   Advanced JSON, `saved` ({ live, partly }) is for the text beside Save, `focus` is "save" or "view". */
function renderEditor(name, tabId, { data, version, unreadable, problems }, after = {}) {
  const body = $("#body-" + tabId);
  body.innerHTML = "";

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
    const note = el("p", { class: "muted not-set-note", id: "not-set-" + name }, NOT_SET_NOTE);
    formWrap.replaceChildren(note);
    if (name === "entrylist") renderEntryListEditor(formWrap, data);
    else if (name === "bop") renderBoPEditor(formWrap, data);
    else renderFormEditor(formWrap, name, data);
    // Lists in rows have no data-key. The note stays as it is until the form is built again.
    const notSet = Array.from(formWrap.querySelectorAll("select[data-key]")).filter((sel) => pickedValue(sel) === undefined);
    for (const sel of notSet) sel.setAttribute("aria-describedby", note.id);
    if (!notSet.length) note.remove();
  };
  if (unreadable) formWrap.classList.add("hidden"); // no form until the text is fixed and saved
  else buildForm();

  // `text` and `values` are what the two views held when they last showed the same settings, to
  // tell which one the user has changed since. `deleted`: settings removed in the text, each with
  // the value the form fills in for it, as JSON (undefined when the form leaves it out).
  // `carried`: a switch between the views carried changes over that are still not saved.
  let text, values, carried = false, saved = unreadable ? null : data;
  // What the file held when this tab loaded or last saved it, for the server to compare. null in
  // repair mode. `version` says the same in one word. Without one, the server compares `base` alone.
  let base = unreadable ? null : isRow(data) ? data : {};
  version ||= "unknown";
  // `edits`: settings the user changed before the last switch between the views. `untouched`: what
  // the form gives when nobody has touched it. It fills in a first session when there is none and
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
  // Items removed in the text and not put back there, a number for each of itemKinds(). In doubt it is
  // too high, never too low: it only decides whether to ask, and the question counts for itself.
  let itemsGone = [];
  const setAgain = (k, now) => k in now && JSON.stringify(now[k]) !== deleted.get(k);
  const forgetSetAgain = (now) => { for (const k of [...deleted.keys()]) if (setAgain(k, now)) deleted.delete(k); };
  const formValues = () => JSON.stringify(collectForm(name, data, base));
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
  const saveBtn = el("button", { class: "primary" }, "Save");
  const state = el("span", { class: "muted", role: "status" });
  const reviewBtn = el("button", { type: "button", class: "hidden", onclick: (ev) => openChanges(ev, null, reviewBtn, tabId) }, "Review and Restart");
  // Every text beside Save goes through one of these two, so the button never outlives its text.
  const note = (text) => {
    delete savedNotes[name];
    reviewBtn.classList.add("hidden");
    buttonNote(state, text);
  };
  const noteSaved = (live, partly) => {
    const said = savedText(name, live?.settings, partly);
    note(said.text);
    reviewBtn.classList.toggle("hidden", !said.review);
    if (said.stays) savedNotes[name] = { ...said, clear: () => note("") };
    if (!live) return;
    takeWho(live); // the block and the dots,
    if (who.waiting) askWho(true); // and an answer from before the save must not undo them
  };
  // The question about what a save removes, with what was to be saved, that the user said yes to: `asked`
  // for the save under way, `agreed` after one that was not confirmed. The same save asks it only once.
  let asked = null, agreed = null;
  saveBtn.onclick = async (ev) => {
    const inJson = jsonShown();
    if (!inJson && !numbersReadable("Not saved")) { note("⚠ Not Saved"); return; }
    const out = inJson ? readText() : collectForm(name, data, base);
    if (out === undefined) return;
    // Advanced JSON replaces the whole file, so say what would disappear. A form save does so
    // only for what was removed in the text: what was emptied or removed in the form was meant to go.
    const before = unreadable ? {} : loadedData[name] || saved;
    let gone = removedKeys(before, out);
    if (!inJson) gone = gone.filter((k) => deleted.has(k));
    // Deleted in the text, but filled in again by the form with something else than the file has.
    const plain = (v) => JSON.stringify(typeof v === "boolean" ? Number(v) : v);
    const reset = !isRow(out) ? [] : [...deleted.keys()].filter((k) =>
      k in before && k in out && !setAgain(k, out) && plain(out[k]) !== plain(before[k]));
    // Text that is no object has no items to compare. The server refuses it.
    const fewer = isRow(out) ? fewerItems(name, before, out) : [];
    const byText = inJson || fewer.some((n, i) => n > 0 && itemsGone[i]);
    const items = itemKinds(name).flatMap(({ key, one, many }, i) => (
      byText && fewer[i] > 0 && !gone.includes(key) && !reset.includes(key) ? [`${fewer[i]} ${fewer[i] === 1 ? one : many}`] : []));
    asked = null;
    if (gone.length || reset.length || items.length) {
      const settings = (keys) => (keys.length ? [`${keys.length} setting${keys.length === 1 ? "" : "s"}: ${keys.slice(0, 10).join(", ")}`
        + (keys.length > 10 ? ` and ${keys.length - 10} more` : "")] : []);
      const removes = [...settings(gone), ...items];
      const resets = settings(reset);
      asked = JSON.stringify([removes, resets, out]);
      if (asked !== agreed) {
        const part = (text, lines) => (lines.length ? [el("p", { class: "dialog-warning" }, `⚠ ${text}`),
          el("ul", { class: "problem-list" }, ...lines.map((line) => el("li", {}, line)))] : []);
        const unlock = lock(); // the browser's Back button could otherwise load the tab again meanwhile
        const yes = await askFirst(`Save ${configLabel(name)}?`, [...part("Saving removes from this file:", removes),
          ...part("Saving resets what you deleted in Advanced JSON:", resets)], "Save", ev).finally(unlock);
        saveBtn.focus({ preventScroll: true });
        if (!yes) return;
      }
    }
    agreed = null;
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
    body: JSON.stringify({ data: out, version, base, changed, ...answer }), confirmed: (r) => typeof r.version === "string" });

  /* Send a save. If it would undo a newer change, nothing is written and the user is asked. */
  const send = async (out, inJson, changed) => {
    note("Saving…");
    const unlock = lock();
    let reply;
    try { reply = await put(out, changed).finally(unlock); } catch (e) {
      if (!e.changed) { saveFailed(e, inJson); return; }
      note("⚠ Not Saved");
      // A preset applied meanwhile took this tab out of the cache. It stays as it is while the user decides.
      loadedData[name] ??= saved;
      askAboutNewer(question(out, inJson, changed, e.changed));
      return;
    }
    savedAs(out, inJson, reply);
  };

  /* The tab after the file was replaced by `out`. */
  const savedAs = (out, inJson, reply) => {
    const outdated = unreadable || !(name in loadedData); // not there: a preset was applied meanwhile
    delete awaited[name]; // a load from before this save has the old settings
    loadedData[name] = out;
    noteSaved(reply.live);
    toast(name + " saved", "ok");
    // Also load it again when the server wrote something else than was sent.
    if (outdated || problems || reply.corrected) { loadConfig(name, tabId); return; } // drop the warning, show the normal form
    // Bring the other view up to date, so that saving it does not undo this save.
    data = saved = base = out;
    version = reply.version;
    carried = false;
    deleted.clear();
    itemsGone = [];
    if (inJson) buildForm();
    else ta.value = JSON.stringify(out, null, 2);
    inLine();
    nothingEdited();
  };

  const saveFailed = (e, inJson) => {
    const kept = inJson ? "Your text is still in the editor." : "Your changes are still in the form.";
    if (e.unconfirmed) {
      // Saved or not. Nothing here changes, so the next save sends the same `version`, `base` and
      // changes again. The server compares them with the file and asks only about changes of others.
      loadedData[name] ??= saved; // a preset applied meanwhile took it out: keep the edits
      agreed = asked;
      note("⚠ Save Not Confirmed");
      showMessage("Save not confirmed", [notKnown(`${name}.json was saved`),
        `${kept} Select Save again to be sure. If ${inJson ? "it was" : "they were"} already saved, this does no harm.`,
        "If this message comes back, check the connection to the server, for example a proxy."], saveBtn);
    } else if (e.disk) {
      note("⚠ Not Saved");
      if (e.disk.version) version = e.disk.version; // the file as this save left it: nobody else changed it
      showMessage(...(e.disk.unchanged
        ? ["Not saved", [`${e.message} Nothing was saved${e.disk.existed ? ", and the old file is unchanged" : ""}.`,
          `${kept} ${e.disk.advice}, then save again.`]]
        : ["Save failed", [`${e.message} The old file could not be put back and may be damaged.`,
          `${kept} Keep this tab open. ${e.disk.advice}, then save again. A copy of the old file is in cfg-backups.`]]), saveBtn);
    } else if (e.problems) {
      note("⚠ Not Saved");
      showProblems("Not saved", e, kept, configLabel);
    } else {
      note("⚠ " + e.message);
      toast("Save failed: " + e.message, "err");
    }
  };

  /* What askAboutNewer() needs to ask about a refused save and to carry out the answer. */
  const question = (out, inJson, changed, found) => {
    const partly = found.settings.some((s) => s.group === "conflict"); // Save Unconflicted Changes leaves some out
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
        const { live } = await answered("unconflicted");
        // The changes are in the file from here on, so a failure below must not look like a failed save.
        let read, error;
        try { read = await readConfig(name); } catch (e) { error = e; }
        return () => {
          if (partly) toast("Some of your changes were not saved", "err");
          else toast("Your changes were added to the newer settings", "ok");
          if (error) { showLoadError(name, tabId, error); askWho(true); return; }
          showConfig(name, tabId, read, { inJson, saved: { live, partly }, focus: "save" });
        };
      },
      async load() {
        const read = await readConfig(name);
        return () => {
          toast("Newer settings loaded", "ok");
          showConfig(name, tabId, read, { inJson, focus: "view" });
        };
      },
    };
  };
  saveBar.append(saveBtn, state, reviewBtn);

  const show = (json) => {
    jsonWrap.classList.toggle("hidden", !json);
    formWrap.classList.toggle("hidden", json);
    jsonBtn.classList.toggle("primary", json);
    formBtn.classList.toggle("primary", !json);
  };
  // Switching carries unsaved changes over. A view that was not changed leaves the other as it
  // is: collectForm() can add or correct values that the user did not type.
  jsonBtn.onclick = () => {
    if (jsonShown() || !numbersReadable("Cannot switch to Advanced JSON")) return;
    if (formValues() !== values) {
      const now = collectForm(name, data, base);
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
      const before = JSON.parse(text);
      const removed = removedKeys(before, next);
      const fewer = fewerItems(name, before, next);
      itemsGone = itemKinds(name).map(({ key }, i) => (sameSetting(next[key], base[key]) ? 0
        : Math.max(0, (itemsGone[i] || 0) + fewer[i])));
      // The form puts its first session in place of an emptied list, as it does for a deleted one.
      if (name === "event" && "sessions" in next && !listLength(next.sessions) && itemsGone[0]) removed.push("sessions");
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
  // After an edit, "Saved" is no longer true. The other texts report something still to be done.
  const editedSinceSave = () => { if (state.textContent === "Saved ✓" || savedNotes[name]) note(""); };
  formWrap.addEventListener("input", editedSinceSave);
  jsonWrap.addEventListener("input", editedSinceSave);

  if (unreadable) {
    formBtn.disabled = true;
    formBtn.title = "Fix the JSON first";
    show(true);
    if (unreadable.text != null) selectLine(ta, unreadable.line); // after the editor is shown and in the page
    text = ta.value; // not unreadable.text: the editor changes line ends
    unsavedIn[name] = () => ta.value !== text;
  } else {
    inLine(); // collectForm() finds the controls only once they are in the page
    nothingEdited();
    // A number field that holds "1e" reads as empty, so it is looked at separately.
    unsavedIn[name] = () => carried || (jsonShown() ? ta.value !== text
      : formValues() !== values || unreadableNumbers(name, formWrap).length > 0);
    if (after.inJson) show(true);
  }
  if (after.saved) noteSaved(after.saved.live, after.saved.partly);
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
function settingChanges(name, key, before, after) {
  return changesIn(fieldsOf(name), key, withoutPasswords(before, before, key), after, sameSetting);
}
const ownChanges = (name, key, base, out) => settingChanges(name, key, base?.[key], withoutPasswords(out[key], base?.[key], key));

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

/* The texts of the dialog. `offered`: is there something that Save Unconflicted Changes would save?
   Without it there is no such button, and `unconflicted` can say why. */
function newerTexts({ name, changed, found, repair }) {
  const has = (group) => found.settings.some((s) => s.group === group);
  const file = `${name}.json`, state = found.state;
  const edits = state === "changed" ? has("yours") || has("conflict") : changed.length > 0;
  const intro = state === "deleted" ? `${file} was deleted after this tab loaded it. Nothing has been saved yet.`
    : repair ? `${file} was changed somewhere else after this tab opened it for repair. Nothing has been saved yet.`
      : state === "unreadable" ? `${file} was changed somewhere else and can no longer be read, so the newer changes cannot be shown. Nothing has been saved yet.`
        : "These settings were changed somewhere else after this tab loaded them. Nothing has been saved yet.";
  const shows = { changed: "shows the newer settings", deleted: "shows the default settings", unreadable: "opens the file's text for repair" }[state];
  const load = repair ? "⚠ Load Newer Settings discards your text. To keep it, select Cancel and copy it first."
    : edits ? `⚠ Load Newer Settings discards your changes and ${shows}.`
      : `Load Newer Settings ${shows}${state === "unreadable" ? "" : " in this tab"}.`;
  const all = state === "deleted" ? "⚠ Save Anyway creates the file again from what this tab shows."
    : state === "unreadable" || repair ? "⚠ Save Anyway replaces the whole file with what this tab shows. A copy of the replaced file is kept in cfg-backups."
      : "⚠ Save Anyway saves this tab as it is and undoes the newer changes shown here. A copy of the replaced file is kept in cfg-backups.";
  const offered = state === "changed" && has("yours");
  const unconflicted = offered
    ? "Save Unconflicted Changes adds your changes to the newer settings. Check that they fit together."
      + (has("conflict") ? " Conflicts keep the newer value, and yours is discarded." : "")
    : has("conflict") ? "All your changes conflict with newer ones." : null;
  return { title: `Not saved: ${configLabel(name)} ${state === "deleted" ? "file was deleted" : "changed elsewhere"}`, intro, offered, unconflicted, load, all };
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

const NOT_SET_NOTE = "“(not set)” means that this file does not have the setting, so the game server decides what it uses. "
  + "Saving leaves it out until you choose a value.";

/* An on/off setting outside rows: a tick box, or a list with "(not set)" when the setting is missing,
   because an empty tick box would say that it is off. Read either with toggleValue(). */
function toggleField(f, value) {
  const missing = value == null;
  const input = missing ? pickList([[1, "On"], [0, "Off"]], undefined, { "data-key": f.key, "aria-label": f.label })
    : el("input", { type: "checkbox", "data-key": f.key });
  if (!missing) input.checked = value === 1 || value === true;
  rememberStored(input, value);
  const label = el("label", {}, f.label, f.hint ? tipIcon(f.hint) : null);
  return missing ? el("div", { class: "field" }, label, input) : el("div", { class: "toggle-row" }, input, label);
}

/* On or off as the file needs it; undefined leaves the setting out. The game server needs true and
   false in eventRules.json, and reads 1 as off. The other files use 1 and 0. */
function toggleValue(name, input) {
  const on = input.localName === "select" ? pickedValue(input) : Number(input.checked);
  return name === "eventRules" && on !== undefined ? Boolean(on) : on;
}

function renderFormEditor(wrap, name, data) {
  const grid = el("div", { class: "form-grid" });
  for (const f of FIELDS[name] || []) {
    if (f.type === "toggle") { grid.appendChild(toggleField(f, data[f.key])); continue; }
    const val = data[f.key];
    const field = el("div", { class: "field" + (f.type === "text" && f.key.endsWith("Path") ? " wide" : "") });
    const flabel = el("label", {});
    flabel.appendChild(document.createTextNode(f.label));
    if (f.hint) flabel.appendChild(tipIcon(f.hint));
    field.appendChild(flabel);
    let input;
    if (f.type === "select") {
      input = pickList(optionsOf(f), val, { "data-key": f.key });
    } else {
      input = el("input", { type: f.type === "number" ? "number" : "text", "data-key": f.key });
      if (f.min != null) input.min = f.min;
      if (f.max != null) input.max = f.max;
      if (f.step != null) input.step = f.step;
      if (val != null) input.value = val;
    }
    rememberStored(input, data[f.key]);
    field.appendChild(input);
    if (f.zeroNote) { // min cannot say "not 0"
      const note = el("span", { class: "preset-hint warn", id: "zero-" + f.key, role: "status" });
      const check = () => {
        const zero = input.value !== "" && Number(input.value) === 0;
        note.textContent = zero ? f.zeroNote : "";
        // Only while there is text: the field is otherwise not described by anything.
        if (zero) input.setAttribute("aria-describedby", note.id); else input.removeAttribute("aria-describedby");
      };
      input.addEventListener("input", check);
      check();
      field.appendChild(note);
    }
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
  const forceField = toggleField(FORCE_ENTRY_LIST, data.forceEntryList);
  forceField.setAttribute("style", "max-width:460px;margin-bottom:14px");
  forceField.querySelector("[data-key]").id = "forceEntryList";
  wrap.appendChild(forceField);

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
/* `data` is what the form was built from, `base` what the file held when the tab last loaded or saved
   it. They differ after a switch from Advanced JSON. A missing setting stays missing until the user
   gives it a value. */
function collectForm(name, data, base) {
  const out = { ...data }; // keep unknown keys
  const body = $("#body-" + tabIdForFile(name));
  // An empty field or list is saved if it empties what the file has, or if Advanced JSON has it empty.
  // Otherwise the setting is still missing.
  const savesEmpty = (key, empty) => data[key] != null && (base?.[key] != null || sameJson(data[key], empty));
  const setRows = (rows) => { if (rows.length || savesEmpty("entries", [])) out.entries = rows; else delete out.entries; };
  for (const f of fieldsOf(name)) {
    const node = f.fields ? null : body.querySelector(`[data-key="${f.key}"]`);
    if (!node || keepsStored(node)) continue;
    if (f.type === "toggle") out[f.key] = toggleValue(name, node);
    else if (f.type === "number") out[f.key] = node.value === "" ? null : Number(node.value);
    else if (f.type === "select") out[f.key] = pickedValue(node);
    else out[f.key] = node.value !== "" || savesEmpty(f.key, "") ? node.value : null;
    if (out[f.key] == null) delete out[f.key];
  }
  if (name === "entrylist") {
    setRows(Array.from($("#entrylist-entries").children).map((card) => {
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
    }));
    return out;
  }
  if (name === "bop") {
    setRows($$("#bop-table tbody tr").map((tr) => collectRow(tr)));
    return out;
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
    const live = await api("/api/live", { stay: true });
    const cards = $("#live-cards");
    cards.innerHTML = "";
    const ev = live.current?.event || {};
    const st = live.current?.settings || {};
    const sess = (ev.sessions || []).map((s) => `${s.sessionType} ${s.hourOfDay}:00`).join(", ") || "—";
    cards.append(
      liveCard("Track", ev.track ? prettyName(ev.track) : "—", `${ev.ambientTemp != null ? ev.ambientTemp + "°C" : ""} ${ev.rain > 0 ? "· rain" : ""}`),
      liveCard("Server", st.serverName || "—", st.carGroup || ""),
      whoCard,
      liveCard("Results Collected", String(live.results_count ?? 0), live.results_count ? "view in Results tab" : "enable Dump Leaderboards"),
    );
    const log = $("#log-output");
    log.textContent = (live.log_tail || []).join("\n") || "no log lines yet";
    log.scrollTop = log.scrollHeight;

    renderActivity(live.events || [], live.health || {});

    // recent results shortcuts
    try {
      const { results } = await api("/api/live/results", { stay: true });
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
    // Signed out: the panel says so, and the rest stays as it was.
    if (e.status !== 401) $("#live-cards").replaceChildren(el("div", { class: "card" }, "⚠ " + e.message), whoCard);
  }
  askWho();
  loadManagerLog();
}

/* Manager activity log (persisted in appdata — survives container restarts). */
async function loadManagerLog() {
  const box = $("#manager-log");
  if (!box) return;
  try {
    const { lines } = await api("/api/activity?lines=15", { stay: true });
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
    if (e.status === 401) return;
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

/* ---------- what is true now: who is online, the server status and the settings that are not live ----------
   One clock asks for all of it, on every tab. On the Dashboard, and while the list of changes is open,
   everything comes from one answer of /api/live/drivers. Other tabs need no names, so they ask
   /api/live/status, which costs the server nothing. Status, settings and dots are always drawn from
   the same answer (who.side), so they cannot contradict each other.
   The names come from the output of the game container. The entry list has no part in it: it says
   who has a reserved place, not who is there. */
const WHO_EVERY = 5000;     // ms between requests while the page is on screen
const WHO_GOOD_FOR = 15000; // an answer older than this is not shown
const WHO_GIVE_UP = 12000;  // then the next request does not wait for this one
const who = {
  good: null, goodAt: 0,  // the last answer that says who is online, or that the server is off or needs the setting
  bad: null,              // a later answer that does not, or that there was none
  side: null, sideAt: 0,  // the last answer that knows the container: { docker, settings }
  sideBad: null,          // a later answer that does not, or that there was none
  signedOut: false,
  since: Date.now(),      // when the page or the Dashboard came on screen
  asked: 0, waiting: null,
  stepsOpen: false,
  drawn: {}, button: null,
};
const whoCard = liveCard("Clients Online", "…", "Checking");
/* Not Date.now() - t alone: a clock that is set back must not keep an old answer alive. */
const within = (t, ms) => Math.abs(Date.now() - t) < ms;
const dashboardShown = () => !document.hidden && $("#tab-dashboard").classList.contains("active");
const needsDrivers = () => dashboardShown() || Boolean($(".live-dialog"));

const WHO_TEXTS = {
  checking: ["Checking who is online…", "…", "Checking"],
  "signed-out": ["You are signed out. Sign in again and this page carries on, with your unsaved changes.", "—", "Unknown"],
  "no-answer": ["ACC Manager does not answer, so this page cannot tell who is online. Trying again…", "—", "Unknown"],
  unreachable: ["The app cannot tell who is online, because it cannot reach the game container. The reason is under Game container above.", "—", "Unknown"],
  stopped: ["The server is not running.", "0", "Server Not Running"],
  "no-tty": ["The app cannot show who is online yet. The game server reports joins and leaves minutes late until its container gets one extra setting.", "—", "Setup Needed, See Connected Drivers"],
  unreadable: ["The app cannot tell who is online, because it cannot read the game container's output. The reason is in the container log of ACC Manager.", "—", "Unknown"],
};

/* What is true now. The first rule that applies counts. */
function whoNow() {
  // While nobody can see the page, it holds no list and no number, so none can flash up on return.
  if (document.hidden && who.good && who.good.state !== "no-tty") return { state: "checking" };
  if (who.signedOut) return { state: "signed-out" };
  if (who.good && within(who.goodAt, WHO_GOOD_FOR)) return who.good;
  if (who.bad) return who.bad;
  return { state: within(who.since, WHO_GOOD_FOR) ? "checking" : "no-answer" };
}

/* The status and the settings that are true now, by the same rule. */
function sideNow() {
  if (who.signedOut) return { state: "signed-out" };
  if (who.side && within(who.sideAt, WHO_GOOD_FOR)) return who.side;
  if (who.sideBad) return who.sideBad;
  return { state: within(who.since, WHO_GOOD_FOR) ? "checking" : "no-answer" };
}

/* `fresh`: something was just changed here, so an answer on its way is out of date. */
async function askWho(fresh = false) {
  if (!fresh && who.waiting && within(who.asked, WHO_GIVE_UP)) return;
  const mine = who.waiting = {};
  who.asked = Date.now();
  const drivers = needsDrivers();
  let answer;
  try {
    answer = await api(drivers ? "/api/live/drivers" : "/api/live/status", { stay: true });
    if (drivers ? answer?.state !== "online" && !WHO_TEXTS[answer?.state] : !isRow(answer?.docker)) throw new Error(UNREADABLE);
  } catch (e) {
    answer = { state: e.status === 401 ? "signed-out" : "no-answer", error: e.message };
  }
  if (who.waiting !== mine) return; // a newer request has taken over
  who.waiting = null;
  if (!within(who.asked, WHO_GIVE_UP)) return askWho(); // the computer slept: the answer can be hours old
  takeWho(answer);
}

/* An answer of /api/live/drivers, /api/live/status or /api/running, or what stands for a missing one. */
function takeWho(answer) {
  who.signedOut = answer.state === "signed-out";
  if (who.signedOut) Object.assign(who, { side: null, sideBad: null });
  else if (answer.docker?.ok) Object.assign(who, { side: answer, sideAt: Date.now() - (answer.age || 0) * 1000, sideBad: null });
  else who.sideBad = answer.docker?.error || answer.error ? answer : { state: "checking" };
  if (!answer.state) { drawWho(); return; } // it says nothing about drivers
  if (["online", "stopped", "no-tty"].includes(answer.state)) {
    Object.assign(who, { good: answer, goodAt: Date.now(), bad: null });
    if (answer.state === "online") who.stepsOpen = false; // the setting is there
  } else if (who.signedOut) Object.assign(who, { good: null, bad: null });
  else who.bad = answer;
  drawWho();
}

/* What the page knew about the server is no longer true, for example after a restart. */
function askAgain() {
  Object.assign(who, { good: null, bad: null, side: null, sideBad: null, since: Date.now() });
  drawWho();
  askWho(true);
}

/* The Dashboard, or the browser tab, comes on screen. */
function resumeWho() {
  who.since = Date.now();
  if (!within(who.sideAt, WHO_GOOD_FOR)) Object.assign(who, { side: null, sideBad: null });
  if (who.good?.state === "no-tty") who.goodAt = who.since; // no list, and the steps may be open
  if (!within(who.goodAt, WHO_GOOD_FOR)) who.good = null;
  if (!within(who.asked, WHO_GOOD_FOR)) Object.assign(who, { bad: null, signedOut: false });
  drawWho();
  askWho();
}

function whoTick() {
  if (document.hidden) return;
  if (!within(who.asked, WHO_EVERY)) askWho();
  drawWho(); // an old answer goes, also when no new one comes
}

/* Changes only what differs from what is there, so that marked text stays marked. */
function drawWho() {
  const now = whoNow();
  const draw = (part, key, how) => {
    if (who.drawn[part] === (key = JSON.stringify(key))) return;
    who.drawn[part] = key;
    how();
  };
  const [, number, below] = WHO_TEXTS[now.state] || ["", String(now.clients), "Live"];
  draw("card", [number, below], () => {
    whoCard.querySelector(".value").textContent = number;
    whoCard.querySelector(".sub").textContent = below;
  });
  draw("panel", [now.state, now.clients, now.drivers], () => drawWhoPanel(now));
  if (document.hidden) return;
  $(".live-dialog")?._drivers?.(); // the number of drivers in the open list of changes
  const side = sideNow();
  draw("lines", [side.state, side.docker, side.error, side.settings], () => {
    drawDockerStatus(side);
    drawTabDots(side);
    dropUntrueNotes(side);
  });
}

function drawWhoPanel(now) {
  const box = $("#clients-list");
  const hadFocus = who.button && document.activeElement === who.button;
  who.button = null;
  const text = WHO_TEXTS[now.state]?.[0];
  if (now.state === "no-tty") box.replaceChildren(el("p", { class: "setup-text muted" }, text), ...setupSteps());
  else if (now.state === "signed-out") {
    who.button = el("button", { class: "setup-btn", onclick: () => window.open("/login", "_blank", "noopener") }, "Sign In");
    box.replaceChildren(el("p", { class: "setup-text muted" }, text), who.button);
  } else if (text || !now.clients) box.replaceChildren(el("div", { class: "muted" }, text || "Nobody is on the server."));
  else box.replaceChildren(...driverRows(now));
  if (hadFocus) $("#clients-title").focus({ preventScroll: true });
}

function driverRows({ clients, drivers }) {
  // role: Safari does not take a list without bullets as a list
  const list = el("ul", { class: "clients", role: "list" }, ...drivers.map((d) => {
    const car = (CARS.find(([v]) => v === d.carModel) || [])[1] || `Car model ${d.carModel}`;
    return el("li", { class: "client-row" },
      el("span", { class: "client-name" }, d.name || "Unnamed driver"),
      d.raceNumber > 0 ? el("span", { class: "chip" }, `#${d.raceNumber}`) : null,
      d.carModel >= 0 && d.carModel != null ? el("span", { class: "chip" }, car) : null);
  }));
  const rest = clients - drivers.length;
  const line = `${rest}${drivers.length ? " more" : ""} connection${rest === 1 ? "" : "s"} without a driver name`;
  return [drivers.length ? list : null, rest > 0 ? el("div", { class: "client-row muted" }, line) : null].filter(Boolean);
}

/* The README has the same steps in the same words. */
const SETUP_STEPS = [
  ["Unraid", [
    "On the Docker tab, click the icon of the game container and choose Edit.",
    "Switch on Advanced View at the top right.",
    "In Extra Parameters, add `--tty`. Keep what is already there, with a space in between.",
    "Click Apply."]],
  ["Docker Compose", [
    "Add `tty: true` to the service of the game server.",
    "Run `docker compose up -d`."]],
  ["docker run", [
    "Remove the game container. The folder it shares with this app stays.",
    "Create it again with the same command plus `--tty`."]],
  ["Another tool", "Switch on the container option called TTY, then let the tool create the container again."],
];

function setupSteps() {
  const withCode = (tag, text, attrs = {}) => el(tag, attrs, ...text.split("`").map((t, i) => (i % 2 ? el("code", {}, t) : t)));
  const steps = el("div", { class: "setup-steps", id: "setup-steps" },
    el("p", { class: "dialog-warning" }, "⚠ Do this while nobody is racing. It disconnects everyone who is on the server."),
    ...SETUP_STEPS.flatMap(([title, todo]) => [el("h3", {}, title),
      Array.isArray(todo) ? el("ol", {}, ...todo.map((t) => withCode("li", t))) : withCode("p", todo)]),
    el("p", { class: "muted" }, "Restart Server in this app is not enough, because a restart keeps the old container settings. Once the game server runs with the new setting, this panel shows the drivers by itself."));
  const button = who.button = el("button", { class: "setup-btn", "aria-controls": "setup-steps", onclick: () => show(!who.stepsOpen) });
  const show = (open) => {
    who.stepsOpen = open;
    steps.classList.toggle("hidden", !open);
    button.setAttribute("aria-expanded", String(open));
    button.textContent = open ? "Hide Setup Steps" : "Show Setup Steps";
  };
  show(who.stepsOpen);
  return [button, steps];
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

/* The line under Game container and the block in the sidebar. */
function drawDockerStatus({ state, docker, error, settings }) {
  const box = $("#docker-status");
  const dot = (kind) => el("span", { class: "dot " + kind });
  let line;
  if (docker?.ok) {
    // Docker counts a paused or restarting container as running. Nobody can play on it.
    const up = docker.status === "running";
    box.replaceChildren(dot(up ? "ok" : "bad"), `${docker.container}: `, el("strong", {}, titleCase(docker.status)));
    line = up ? ["ok", "Server Running"] : ["bad", "Server Stopped"];
  } else if (docker?.error) {
    box.replaceChildren(dot("warn"), `${docker.error}${docker.hint ? " — " + docker.hint : ""}`);
    line = ["warn", "Status Unknown"];
  } else if (state === "checking") {
    line = ["idle", box.textContent = "Checking…"];
  } else {
    box.replaceChildren(...(error ? ["⚠ " + error] : [dot("warn"), "Status Unknown"]));
    line = ["warn", error ? "Status Unavailable" : "Status Unknown"];
  }
  drawStatusBlock(line, settingsLine(settings, state));
}

/* The second line of the block: light, text, and whether the block is a button. */
function settingsLine(settings, state) {
  if (settings?.state === "waiting") return ["warn", `${settings.count} Change${settings.count === 1 ? "" : "s"} Not Live`, true];
  if (settings?.state === "live") return ["ok", "Saved Settings Are Live", false];
  if (settings?.state === "stopped") return ["idle", "Saved Settings Load on Start", false];
  if (settings?.state === "checking" || (!settings && state === "checking")) return ["idle", "Checking Settings…", false];
  return ["idle", "Can't Compare Settings", true];
}

function drawStatusBlock(server, [kind, text, isButton]) {
  let block = $("#status-block");
  if ((block.localName === "button") !== isButton) {
    const hadFocus = document.activeElement === block;
    const next = isButton
      ? el("button", { type: "button", id: "status-block", onclick: (ev) => openChanges(ev) })
      : el("div", { id: "status-block" });
    next.append(...block.childNodes);
    block.replaceWith(next);
    block = next;
    if (hadFocus) $(".sidebar .restart-btn").focus({ preventScroll: true });
  }
  block.className = "status-block" + (kind === "warn" ? " waiting" : "");
  if (isButton) block.setAttribute("aria-label", `${server[1]}, ${text}`);
  [[server[0], "#sidebar-docker-status", server[1]], [kind, "#sidebar-settings-status", text]].forEach(([light, id, words], i) => {
    block.children[i].children[0].className = "dot " + light;
    $(id).textContent = words;
  });
}

/* A dot on each tab whose settings are not live. It says nothing about unsaved edits. */
function drawTabDots({ settings }) {
  for (const { id, file } of CONFIG_TABS) {
    const button = $(`#nav button[data-tab="${id}"]`), there = button.querySelector(".tab-dot");
    const wanted = Boolean(file && settings?.changed.includes(file));
    if (wanted && !there) button.append(el("span", { class: "dot warn tab-dot", role: "img", title: "Changes Not Live", "aria-label": "Changes Not Live" }));
    if (!wanted) there?.remove();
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
    buttonNote(state, "Saving…");
    try {
      await api("/api/auth/password", {
        method: "POST",
        body: JSON.stringify({ current_password: cur.value, new_password: np.value, confirm_password: cp.value }),
        confirmed: (r) => r.ok === true && typeof r.user === "string",
      });
      buttonNote(state, "Password Updated ✓");
      toast("Password changed", "ok");
      cur.value = np.value = cp.value = "";
    } catch (e) {
      if (e.unconfirmed) {
        buttonNote(state, "⚠ Change Not Confirmed");
        showMessage("Password change not confirmed", [notKnown("your password was changed"),
          "Select Change Password again. If it then says “Current password is incorrect”, the new password is probably already in place.",
          "Do not sign out before you know which password works. You can test it by signing in in a private window."], saveBtn);
        return;
      }
      // Without an answer, or with one that a proxy made up, there is no message for the user.
      const known = e.status < 500 && e.message !== `HTTP ${e.status}`;
      const msg = known ? e.message : "Something went wrong. Please try again, or check the container log.";
      buttonNote(state, "⚠ " + msg);
      toast("Password change failed: " + msg, "err");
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

/* The sign-in adds this when a damaged sessions.json had ended this browser's session. */
if (new URLSearchParams(location.search).has("sessions-damaged")) {
  history.replaceState(null, "", location.pathname + location.hash); // so that a reload does not say it again
  showMessage("You were signed out", [
    "The file that remembers who is signed in was damaged, so you had to sign in again.",
    "Your password and server settings were not changed."]);
}

window.addEventListener("hashchange", () => {
  const h = location.hash.replace("#", "");
  if (TAB_IDS.includes(h)) showTab(h);
});

const DOCKER_DONE = { start: ["Start", "started"], stop: ["Stop", "stopped"], restart: ["Restart", "restarted"] };
document.addEventListener("click", (ev) => {
  const t = ev.target, action = t.dataset.docker;
  if (action === "restart") restartServer(t, ev);
  else if (action) runDocker(action, t);
  if (t.id === "btn-results-go") showTab("results");
});

async function runDocker(action, button) {
  try {
    const res = await dockerAction(action);
    toast(res.ok ? `${action} sent to game container` : `⚠ ${res.error}`, res.ok ? "ok" : "err");
    askAgain();
  } catch (e) {
    if (e.unconfirmed) {
      const [label, done] = DOCKER_DONE[action];
      showMessage(`${label} not confirmed`, [notKnown(`the game server was ${done}`),
        "Check the server status on the Dashboard before you try again."
        + (action === "restart" ? " Another restart disconnects anyone connected." : "")], button);
      askAgain();
    } else toast("Docker action failed: " + e.message, "err");
  }
}

setInterval(whoTick, 1000);
// Before the page is hidden its list goes, and it comes back only if it is still new enough.
document.addEventListener("visibilitychange", () => (document.hidden ? drawWho() : resumeWho()));

$("#log-auto").onchange = (ev) => {
  clearInterval(liveTimer);
  if (ev.target.checked) liveTimer = setInterval(loadDashboard, 5000);
};