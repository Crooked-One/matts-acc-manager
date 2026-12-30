/* Helpers for docs/connected-drivers-test-plan.md. The checks put this file in front of their own
   code: cat docs/qa_fixtures/connected_drivers.js - <<'JS' | node docs/qa_page.js
   They run on the test data connected_drivers. */

/* What the page must say: sections 5.1 and 5.2 of connected-drivers-ux.md. */
const SAYS = {
  checking: "Checking who is online…",
  signedOut: "You are signed out. Sign in again and this page carries on, with your unsaved changes.",
  noAnswer: "ACC Manager does not answer, so this page cannot tell who is online. Trying again…",
  unreachable: "The app cannot tell who is online, because it cannot reach the game container. The reason is under Game container above.",
  stopped: "The server is not running.",
  setup: "The app cannot show who is online yet. The game server reports joins and leaves minutes late until its container gets one extra setting.",
  unreadable: "The app cannot tell who is online, because it cannot read the game container's output. The reason is in the container log of ACC Manager.",
  nobody: "Nobody is on the server.",
};
const UNKNOWN = ["—", "Unknown"], LIVE = (n) => [String(n), "Live"], CHECKING = ["…", "Checking"];
const NEEDS_SETUP = ["—", "Setup Needed, See Connected Drivers"];

/* Section 5.6: the warning, then each heading with its steps, then the note. */
const WARNING = "⚠ Do this while nobody is racing. It disconnects everyone who is on the server.";
const STEPS = [
  ["Unraid", "On the Docker tab, click the icon of the game container and choose Edit.", "Switch on Advanced View at the top right.",
    "In Extra Parameters, add --tty. Keep what is already there, with a space in between.", "Click Apply."],
  ["Docker Compose", "Add tty: true to the service of the game server.", "Run docker compose up -d."],
  ["docker run", "Remove the game container. The folder it shares with this app stays.", "Create it again with the same command plus --tty."],
  ["Another tool", "Switch on the container option called TTY, then let the tool create the container again."],
];
const NOT_ENOUGH = "Restart Server in this app is not enough, because a restart keeps the old container settings.";
const THEN = "Once the game server runs with the new setting, this panel shows the drivers by itself.";

/* ---- what is on the page ---- */
const list = () => $("#clients-list");
/* The text that can be seen, without that of buttons. Parts are separated by " | ". */
function seen(node) {
  if (node.data !== undefined) return node.data;
  if (node.localName === "button" || node._classes().includes("hidden")) return "";
  const parts = node.childNodes.map(seen);
  return ["div", "ul", "ol", "section"].includes(node.localName) ? parts.filter(Boolean).join(" | ") : parts.join("");
}
const panel = () => seen(list());
/* The rows as ["Jane Doe", "#64", "Ford Mustang GT3"]. They are items of a list. */
const rows = () => list().querySelectorAll("li").map((r) => r.children.map((c) => c.textContent));
const names = () => rows().map((r) => r[0]);
/* The line about connections: what stands beside the list. */
const rest = () => list().children.filter((c) => c.localName !== "ul").map(seen).join(" | ");
const buttons = () => list().querySelectorAll("button").map((b) => b.textContent);
/* The value of a card and the line below it. */
function card(label) {
  const found = document.querySelectorAll("#live-cards .card").filter((c) => c.querySelector(".label")?.textContent === label);
  return found.length === 1 ? [found[0].querySelector(".value").textContent, found[0].querySelector(".sub").textContent] : `${found.length} cards`;
}
const online = () => card("Clients Online");
/* The line under Game container and the one in the sidebar. */
const lines = () => ["#docker-status", "#sidebar-docker-status"].map((id) => $(id).textContent);

/* ---- answers given by the page itself instead of the app ---- */
const realFetch = fetch;
const BOX = { ok: true, container: "game", status: "running", running: true };
const RUNNING = ["game: Running", "Server Running"];
const driver = (name, raceNumber = 64, carModel = 36) => ({ name, raceNumber, carModel });
const are = (clients, ...drivers) => ({ state: "online", docker: BOX, clients, drivers });
const JANE = driver("Jane Doe"), SAM = driver("Sam Sample", 5, 99);
const reply = (status, sent) => ({ status, ok: status < 300, headers: { get: () => null }, json: async () => sent });
/* What an answer says about the settings, for the second line of the status block. */
const settings = (state, more) => ({ state, why: null, count: 0, changed: [], unclear: [], broken: [], ...more });
let answer = null;    // to /api/live/drivers: an answer, an HTTP status, an Error, or a promise of one.
                      // /api/live/status and /api/running say the same, each in its own form
let asked = 0;        // how often that was asked for
let askedAt = 0;      // when that was last, on the page's clock
let others = null;    // an HTTP status for every other request
function fake() {
  fetch = async (to, opts = {}) => {
    const path = String(to).split("?")[0];
    if (!["/api/live/drivers", "/api/live/status", "/api/running"].includes(path) || (others && path !== "/api/live/drivers")) {
      return others ? reply(others, { detail: "QA: refused" }) : realFetch(to, opts);
    }
    if (path === "/api/live/drivers") {
      asked++;
      askedAt = Date.now();
    }
    let given = await answer;
    if (given instanceof Error) throw given;
    if (typeof given === "number") return reply(given, { detail: "QA: refused" });
    given = { settings: settings(given.docker?.ok ? (given.docker.status === "running" ? "live" : "stopped") : "unknown"), ...given };
    if (path === "/api/live/status") return reply(200, { docker: given.docker, settings: given.settings, age: 0 });
    if (path === "/api/running") given.settings = { seen: "qa", list: [], ...given.settings };
    return reply(200, given);
  };
}
const FAILED = new TypeError("Failed to fetch");
const never = new Promise(() => {});
/* The page has had this answer just now, and asks again in 5 seconds. */
async function now(given) { answer = given; await later(5); }
/* The same for an answer that is no good: the last list stays for 15 seconds. */
async function longAgo(given) { answer = given; await later(20); }
/* An answer that comes when the returned function is called. */
function slow() { let give; answer = new Promise((r) => { give = r; }); return async (given) => { give(given); answer = given; await settle(); }; }
/* The page has this answer, and it arrived at this very moment. So the next request is in exactly 5 seconds. */
async function begin(given) {
  answer = given;
  fake();
  await later(20);
  if (asked) await later((askedAt + 5000 - Date.now()) / 1000);
}
const autoRefresh = (checked) => $("#log-auto").onchange({ target: { checked } });
