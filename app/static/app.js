"use strict";

const $ = (sel) => document.querySelector(sel);
const tabsEl = $("#tabs");

const SECTIONS = [
  { id: "dashboard", label: "Dashboard" },
  { id: "settings", label: "Server & Identity", file: "settings" },
  { id: "configuration", label: "Network", file: "configuration" },
  { id: "event", label: "Race Weekend", file: "event" },
  { id: "eventRules", label: "Race Rules", file: "eventRules" },
  { id: "assistRules", label: "Assists", file: "assistRules" },
  { id: "entrylist", label: "Entry List", file: "entrylist" },
  { id: "bop", label: "Balance of Performance", file: "bop" },
];

const HINTS = {
  settings: "Server name, join/admin/spectator passwords, car group, rating requirements. A join password makes the server private (unlocks eventRules & assistRules).",
  configuration: "Ports and lobby registration: udpPort (telemetry), tcpPort (handshake), maxConnections, registerToLobby (show in in-game server list).",
  event: "Track, sessions list, weather, temperatures and session timers. At least one non-race session is required.",
  eventRules: "Pit window/stops, fuel & tyre rules, stint limits. Private servers only.",
  assistRules: "Which driving assists drivers may use. Private servers only.",
  entrylist: "League roster: reserved numbers, forced cars, ballast, admin rights.",
  bop: "Per-track, per-car balance of performance.",
};

let liveTimer = null;

// ---------- helpers ----------
function toast(msg, kind = "ok") {
  const t = $("#toast");
  t.textContent = msg;
  t.className = "toast " + kind;
  clearTimeout(t._h);
  t._h = setTimeout(() => (t.className = "toast hidden"), 3500);
}

async function api(path, opts = {}) {
  const r = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(body.detail || body.error || `HTTP ${r.status}`);
  return body;
}

// ---------- tabs ----------
function buildTabs() {
  for (const s of SECTIONS) {
    const btn = document.createElement("button");
    btn.textContent = s.label;
    btn.dataset.tab = s.id;
    btn.onclick = () => showTab(s.id);
    tabsEl.appendChild(btn);

    if (s.file) {
      const sec = document.createElement("section");
      sec.id = "tab-" + s.id;
      sec.className = "tab";
      sec.innerHTML = `
        <h2>${s.label}</h2>
        <p class="hint">${HINTS[s.file] || ""}</p>
        <div class="editor-wrap">
          <textarea class="editor" id="editor-${s.file}" spellcheck="false"></textarea>
          <div class="row">
            <button data-save="${s.file}">💾 Save</button>
            <button data-format="${s.file}">Format</button>
            <span class="hint" id="state-${s.file}"></span>
          </div>
        </div>`;
      $("main").appendChild(sec);
    }
  }
}

function showTab(id) {
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.id === "tab-" + id));
  tabsEl.querySelectorAll("button").forEach((b) => b.classList.toggle("active", b.dataset.tab === id));
  if (SECTIONS.find((s) => s.id === id)?.file) loadConfig(SECTIONS.find((s) => s.id === id).file);
}

// ---------- config editors ----------
async function loadConfig(name) {
  const ta = $("#editor-" + name);
  const state = $("#state-" + name);
  state.textContent = "loading…";
  try {
    const data = await api("/api/config/" + name);
    ta.value = JSON.stringify(data, null, 2);
    state.textContent = "";
  } catch (e) {
    ta.value = "";
    state.textContent = "⚠ " + e.message;
  }
}

async function saveConfig(name) {
  const ta = $("#editor-" + name);
  const state = $("#state-" + name);
  let data;
  try {
    data = JSON.parse(ta.value);
  } catch (e) {
    toast("Invalid JSON: " + e.message, "err");
    state.textContent = "⚠ invalid JSON";
    return;
  }
  state.textContent = "saving…";
  try {
    const res = await api("/api/config/" + name, { method: "PUT", body: JSON.stringify({ data }) });
    state.textContent = "saved ✓ (backup: " + (res.backup || "none") + ")";
    toast(name + " saved", "ok");
  } catch (e) {
    state.textContent = "⚠ " + e.message;
    toast("Save failed: " + e.message, "err");
  }
}

// ---------- dashboard ----------
async function loadStatus() {
  try {
    const st = await api("/api/status");
    const wrap = $("#cfg-status");
    wrap.innerHTML = "";
    for (const [name, info] of Object.entries(st.files)) {
      const div = document.createElement("div");
      div.className = "card";
      div.innerHTML = `
        <div class="name"><span class="dot ${info.present ? "ok" : "missing"}"></span>${name}</div>
        <div class="meta">${info.present ? info.filename : (info.required ? "missing (required)" : "missing (optional)")}</div>`;
      wrap.appendChild(div);
    }
  } catch (e) {
    $("#cfg-status").innerHTML = `<div class="card">⚠ ${e.message}</div>`;
  }
}

async function probe() {
  const out = $("#live-output");
  out.textContent = "probing…";
  try {
    const r = await api("/api/live/probe");
    const lines = [`Live API base: ${r.live_url}`, `Reachable: ${r.reachable ? "yes ✓" : "no ✗"}`, ""];
    for (const [ep, v] of Object.entries(r.endpoints)) {
      lines.push(`${v.ok ? "✓" : "✗"} ${ep}  ${v.ok ? "HTTP " + v.status : v.error}`);
    }
    out.textContent = lines.join("\n");
    const badge = $("#server-badge");
    badge.textContent = r.reachable ? "server reachable" : "server unreachable";
    badge.className = "badge " + (r.reachable ? "online" : "offline");
  } catch (e) {
    out.textContent = "⚠ " + e.message;
  }
}

async function fetchLive() {
  const ep = $("#live-endpoint").value;
  const out = $("#live-output");
  try {
    const r = await api("/api/live" + ep);
    out.textContent = r.ok
      ? JSON.stringify(r.data, null, 2)
      : `⚠ ${r.error}\nendpoint: ${r.endpoint}`;
  } catch (e) {
    out.textContent = "⚠ " + e.message;
  }
}

async function sendControl(action) {
  let payload = null;
  if (action === "message") {
    const text = prompt("Message to send to all drivers:");
    if (!text) return;
    payload = { message: text };
  }
  if (action === "kick") {
    const name = prompt("Driver name / ID to kick:");
    if (!name) return;
    payload = { name };
  }
  const out = $("#control-output");
  out.textContent = `sending '${action}'…`;
  try {
    const r = await api("/api/control", { method: "POST", body: JSON.stringify({ action, payload }) });
    out.textContent = r.ok
      ? JSON.stringify(r, null, 2)
      : `⚠ ${r.error}\n\n${r.hint || ""}`;
  } catch (e) {
    out.textContent = "⚠ " + e.message;
  }
}

// ---------- wire up ----------
buildTabs();
loadStatus();
probe();

document.addEventListener("click", (ev) => {
  const t = ev.target;
  if (t.dataset.save) saveConfig(t.dataset.save);
  if (t.dataset.format) {
    const ta = $("#editor-" + t.dataset.format);
    try { ta.value = JSON.stringify(JSON.parse(ta.value), null, 2); } catch (e) { toast("Invalid JSON: " + e.message, "err"); }
  }
  if (t.dataset.action) sendControl(t.dataset.action);
});

$("#btn-probe").onclick = probe;
$("#btn-live").onclick = fetchLive;
$("#auto-refresh").onchange = (ev) => {
  clearInterval(liveTimer);
  if (ev.target.checked) { liveTimer = setInterval(fetchLive, 5000); fetchLive(); }
};

showTab("dashboard");