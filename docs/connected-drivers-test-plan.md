# Connected Drivers: QA test plan

For an AI agent checking an implementation of [connected-drivers-design.md](connected-drivers-design.md) ([issue #51](https://github.com/Crooked-One/matts-acc-manager/issues/51)). "§" refers to its sections, "UX" to [connected-drivers-ux.md](connected-drivers-ux.md), whose texts and list of what must not change (R1 to R13) are the specification.

**Changed by issues #36 and #52** ([settings-not-live-ux.md](settings-not-live-ux.md) 6.1): the status texts are in title case, and "Status Unavailable" has a light instead of ⚠. The other line of the status block is tested in [settings-not-live-test-plan.md](settings-not-live-test-plan.md).

The feature in two sentences: the Dashboard lists who is on the server now, read from the output of the game container, which needs `--tty`. When the app cannot know, the page says so and shows neither names nor a number.

## 1. Start and stop the test copy

```bash
python3 docs/qa_server.py start connected_drivers    # http://127.0.0.1:8390, sign in with admin / admin
python3 docs/qa_server.py stop
```

`restart` loads backend changes and restarts ACC Manager, while the fake game server goes on. `reset connected_drivers` restores the test data, with nobody online. Set `QA_PORT`, for every command, if 8390 is in use.

- Use `127.0.0.1`, not `localhost`, which shares its login cookie with the dev server.
- Report problems; do not fix them. Do not edit app code or `./data`.
- One agent per checkout at a time. Run `clean` when finished.

**Who is online** in the test copy is up to you. `docs/qa_server.py` without arguments explains each:

```bash
python3 docs/qa_server.py game join "Jane Doe" 64 36   # name, race number, car; prints the connection, here 0
python3 docs/qa_server.py game connect                 # a connection without a name
python3 docs/qa_server.py game leave 0
python3 docs/qa_server.py game create off              # the container is created again without --tty; "on" with it
python3 docs/qa_server.py game status paused           # or exited, restarting, running
python3 docs/qa_server.py docker hang                  # Docker does not answer; also none, missing, no-output, stall, ok
```

The fake prints what a real server prints. [qa_container.py](qa_container.py) has the lines, and in `console_rows()` the way WINE's console cuts and ends them. That was checked against a part of a real output, [game_output.txt](qa_fixtures/game_output.txt), in which names and IDs are invented, and against the real rows of a handshake and a leave, `REAL_ROWS` in `test_online.py`.

**Test data** ([connected_drivers.py](qa_fixtures/connected_drivers.py)): an entry list with a blank row and a reserved place (Live Driver), and a server log that is late: it has Late Larry and "1 client(s) online". None of them may appear in the panel, nor the 1 on the card.

## 2. Check first

- **The right people and the right number (A).** The reason for the issue. Someone who has left must go, and nobody may be missing.
- **Nothing old is shown as current (C).** After 15 seconds without a good answer, and on return to the page.
- **Names that look like reports.** `FalseReportsTest` in the Python tests. A driver must not be able to remove others from the list.
- **The page never leaves by itself (D).** Unsaved changes in other tabs would be lost.

Known and not part of this feature: the server log and Recent activity are late (the notes say so), and [#30](https://github.com/Crooked-One/matts-acc-manager/issues/30), [#48](https://github.com/Crooked-One/matts-acc-manager/issues/48), [#68](https://github.com/Crooked-One/matts-acc-manager/issues/68), [#118](https://github.com/Crooked-One/matts-acc-manager/issues/118) and [#119](https://github.com/Crooked-One/matts-acc-manager/issues/119).

## 3. Command-line tests

```bash
python3 docs/qa_run.py checks docs/connected-drivers-test-plan.md
```

Then the tests of the other impacted areas: `test_online.py`, `test_live.py`, `test_preset_transfer.py`, `test_auth.py` and `test_config_rules.py`; and of the older plans `track-car-lists` G, `apply-dialog` B to D, `first-sign-in` A, F, G and H, `preset-import-export` D and `stale-save` A.

What the output means, who is listed after which lines, names of every length and kind, every state of the answer and what is logged are covered by `test_online.py`. Below: the page, and one check per path that it is connected.

Groups A to F need Node 22 or newer. They run the page's real scripts with [qa_page.js](qa_page.js). There `later(10)` lets 10 seconds pass on the page's clock, without waiting. The helpers and the expected texts are in [connected_drivers.js](qa_fixtures/connected_drivers.js).

### A. Joining and leaving, from the container to the page

```sh
python3 docs/qa_server.py reset connected_drivers && . .qa/env.sh
page() { cat docs/qa_fixtures/connected_drivers.js - | node docs/qa_page.js; }
page <<'JS'
const LONG = "Maximiliana Bernadette Featherstone-Cholmondeley van der Testwijk Smit";
const MAX = [LONG, "#118", "BMW M4 GT3"], DOE = ["Jane Doe", "#64", "Ford Mustang GT3"];
t("A1 nobody online: nobody listed, whatever the entry list and the log say", [[], SAYS.nobody, LIVE(0)], [rows(), panel(), online()]);
game("join", LONG, 118, 30); await later(10);
t("A2 a driver joins", [[MAX], "", LIVE(1)], [rows(), rest(), online()]);
game("join", "Jane Doe", 64, 36); await later(10);
t("A3 a second one, in the order they joined", [[MAX, DOE], "", LIVE(2)], [rows(), rest(), online()]);
game("connect"); await later(10);
t("A4 a connection without a name", [[MAX, DOE], "1 more connection without a driver name", LIVE(3)], [rows(), rest(), online()]);
game("leave", 0); await later(10);
t("A5 the first one leaves", [[DOE], "1 more connection without a driver name", LIVE(2)], [rows(), rest(), online()]);
game("leave", 2); game("leave", 1); await later(10);
t("A6 everyone has left", [[], SAYS.nobody, LIVE(0)], [rows(), panel(), online()]);
t("A7 the status lines", ["qa-fake-acc-server: Running", "Server Running"], lines());
JS
python3 docs/qa_server.py game join "Jane Doe" 64 36 >/dev/null
QA_QUIET=1 python3 docs/qa_server.py restart >/dev/null
page <<'JS'
t("A8 ACC Manager was restarted: still listed", [["Jane Doe"], LIVE(1)], [names(), online()]);
const posts = () => { try { return readFile(".qa/docker.log").trim().split("\n").length; } catch { return 0; } };
t("A9 the app has not started, stopped or restarted anything by itself", 0, posts());
button($("#tab-dashboard"), "Restart").click(); await settle();
t("A10 Restart says what it did", "restart sent to game container", $("#toast").textContent);
await later(10);
t("A10 nobody from before the restart", [[], SAYS.nobody, LIVE(0), 1], [rows(), panel(), online(), posts()]);
button($("#tab-dashboard"), "Stop").click(); await settle(); await later(10);
t("A11 stopped", [SAYS.stopped, ["0", "Server Not Running"], ["qa-fake-acc-server: Exited", "Server Stopped"]], [panel(), online(), lines()]);
button($("#tab-dashboard"), "Start").click(); await settle(); await later(10);
t("A12 started", [SAYS.nobody, LIVE(0)], [panel(), online()]);
game("create", "off"); await later(10);
t("A13 without --tty: why, and a button", [SAYS.setup, ["Show Setup Steps"], NEEDS_SETUP], [panel(), buttons(), online()]);
game("create", "on"); game("join", "Jane Doe", 64, 36); await later(10);
t("A14 with --tty again: the list comes by itself", [["Jane Doe"], LIVE(1)], [names(), online()]);
JS
```

### B. Every state with its texts

```sh
python3 docs/qa_server.py reset connected_drivers && . .qa/env.sh
cat docs/qa_fixtures/connected_drivers.js - <<'JS' | node docs/qa_page.js
const state = (id, text, number, status) => t(`${id}: panel, card and status lines`, [text, number, status], [panel(), online(), lines()]);
const docker = (more) => ({ ...BOX, ...more });
await begin(are(0));
state("B1 nobody", SAYS.nobody, LIVE(0), RUNNING);
for (const [word, shown] of [["exited", "Exited"], ["created", "Created"], ["paused", "Paused"], ["restarting", "Restarting"], ["dead", "Dead"]]) {
  await now({ state: "stopped", docker: docker({ status: word, running: ["paused", "restarting"].includes(word) }) });
  state(`B2 ${word}`, SAYS.stopped, ["0", "Server Not Running"], [`game: ${shown}`, "Server Stopped"]);
}
await now({ state: "no-tty", docker: BOX });
state("B3 no --tty", SAYS.setup, NEEDS_SETUP, RUNNING);
await longAgo({ state: "unreachable", docker: { ok: false, error: "container “game” not found" } });
state("B4 container not found", SAYS.unreachable, UNKNOWN, ["container “game” not found", "Status Unknown"]);
await longAgo({ state: "unreachable", docker: { ok: false, error: "docker socket not found at /x", hint: "mount it" } });
state("B4 no socket, with the hint", SAYS.unreachable, UNKNOWN, ["docker socket not found at /x — mount it", "Status Unknown"]);
await longAgo({ state: "unreadable", docker: BOX });
state("B5 output cannot be read", SAYS.unreadable, UNKNOWN, RUNNING);
await longAgo({ state: "checking", docker: BOX });
t("B6 the first reading takes long", [SAYS.checking, CHECKING], [panel(), online()]);
await longAgo(FAILED);
state("B7 no answer from the app", SAYS.noAnswer, UNKNOWN, ["⚠ Failed to fetch", "Status Unavailable"]);
await longAgo(500);
t("B7 an error of the app", [SAYS.noAnswer, UNKNOWN], [panel(), online()]);
await now(401);
state("B8 signed out, at once", SAYS.signedOut, UNKNOWN, ["Status Unknown", "Status Unknown"]);
t("B8 with a button", ["Sign In"], buttons());
await now(are(1, JANE));
state("B9 and back", "Jane Doe#64Ford Mustang GT3", LIVE(1), RUNNING);

const row = async (id, given, expected) => { await now(are(1, given)); t(`B10 ${id}`, [expected], rows()); };
await row("car that the app does not know", driver("Sam Sample", 5, 99), ["Sam Sample", "#5", "Car model 99"]);
await row("car 0, number 1", driver("A", 1, 0), ["A", "#1", "Porsche 991 GT3 R"]);
await row("car 32", driver("A", 998, 32), ["A", "#998", "Ferrari 296 GT3"]);
await row("no car: -1", driver("A", 64, -1), ["A", "#64"]);
await row("no car reported", driver("A", 64, null), ["A", "#64"]);
await row("number 0", driver("A", 0, 36), ["A", "Ford Mustang GT3"]);
await row("no number", driver("A", null, 36), ["A", "Ford Mustang GT3"]);
await row("no name", driver("", 118, 30), ["Unnamed driver", "#118", "BMW M4 GT3"]);
await row("unreadable name", driver("?? ????"), ["?? ????", "#64", "Ford Mustang GT3"]);
const HTML = "<img src=x onerror=window.PWN=1>";
await row("HTML is only text", driver(HTML), [HTML, "#64", "Ford Mustang GT3"]);
await now({ ...are(1, JANE), docker: docker({ container: HTML }) });
t("B10 HTML as the name of the container is only text", [`${HTML}: Running`, 0], [lines()[0], document.querySelectorAll("img").length]);
await now(are(2, JANE, JANE));
t("B11 the same name twice", ["Jane Doe", "Jane Doe"], names());
const connections = async (clients, drivers, expected) => { await now(are(clients, ...drivers)); t(`B12 ${clients} connections, ${drivers.length} names`, [drivers.length, expected, LIVE(clients)], [rows().length, rest(), online()]); };
await connections(1, [], "1 connection without a driver name");
await connections(2, [], "2 connections without a driver name");
await connections(3, [JANE, SAM], "1 more connection without a driver name");
await connections(4, [JANE, SAM], "2 more connections without a driver name");
await connections(2, [JANE, SAM], "");
t("B13 no other number beside the heading", ["Connected drivers"], document.querySelectorAll(".panel-head").map(seen).filter((x) => x.includes("Connected")));
JS
```

### C. Updating, missed updates and coming back

```sh
python3 docs/qa_server.py reset connected_drivers && . .qa/env.sh
page() { cat docs/qa_fixtures/connected_drivers.js - | node docs/qa_page.js; }
page <<'JS'
const both = () => [names(), online()], TWO = [["Jane Doe", "Sam Sample"], LIVE(2)];
await begin(are(2, JANE, SAM));
for (const [what, bad, text] of [["the app", FAILED, SAYS.noAnswer], ["Docker", { state: "unreachable", docker: { ok: false, error: "x" } }, SAYS.unreachable],
  ["the output", { state: "unreadable", docker: BOX }, SAYS.unreadable]]) {
  await now(bad);
  t(`C1 ${what}: one missed update changes nothing`, [...TWO, RUNNING], [...both(), lines()]);
  await later(5);
  t(`C1 ${what}: nor do two`, TWO, both());
  await later(4.9);
  t(`C1 ${what}: 14.9 seconds`, TWO, both());
  await later(0.1);
  t(`C1 ${what}: 15 seconds, no list and no number`, [[], text, UNKNOWN], [names(), panel(), online()]);
  await now(are(2, JANE, SAM));
  t(`C1 ${what}: the next good answer brings it back`, TWO, both());
}
await longAgo(never);
t("C2 an app that never answers", [[], SAYS.noAnswer, UNKNOWN], [names(), panel(), online()]);
await longAgo(are(2, JANE, SAM));
t("C2 it is asked again", TWO, both());

/* Away and back, in another tab of the app and with the browser tab in the background. */
const WAYS = { "another tab": [async () => { showTab("event"); await settle(); }, () => showTab("dashboard")],
  "a hidden page": [async () => { hide(true); await settle(); }, () => hide(false)] };
for (const [how, [leave, back]] of Object.entries(WAYS)) {
  for (const [away, expected] of [[5, TWO], [16, [[], CHECKING]], [60, [[], CHECKING]]]) {
    await now(are(2, JANE, SAM));
    await leave();
    const before = asked;
    await later(away);
    t(`C3 ${how}, ${away} s: no requests while away`, before, asked);
    if (how === "a hidden page") t(`C3 ${how}, ${away} s: it holds no list that could flash up`, [], names());
    const give = slow();
    back();
    t(`C3 ${how}, ${away} s: on return, before any answer`, expected, both());
    t(`C3 ${how}, ${away} s: asked at once`, before + 1, asked);
    await give(are(1, SAM));
    t(`C3 ${how}, ${away} s: then the current list`, [["Sam Sample"], LIVE(1)], both());
  }
}
JS
page <<'JS'
await begin(are(3, JANE, SAM));
const parts = () => [$("#clients-list li"), $("#clients-list li")?.children[0].childNodes[0], $("#docker-status").childNodes[0],
  ...document.querySelectorAll("#live-cards .card").filter((c) => c.querySelector(".label").textContent === "Clients Online").map((c) => c.querySelector(".value").childNodes[0])];
let was = parts();
await now(are(3, { ...JANE }, { ...SAM }));
await later(10);
t("C4 the same answer again: everything is still the same element, so marked text stays marked", [2, true, true, true, true],
  [rows().length, ...parts().map((p, i) => p === was[i])]);
const both = () => [names(), online()];
autoRefresh(true);
await later(6);
t("C5 with auto-refresh: the same as without it, not the number from the log", [["Jane Doe", "Sam Sample"], LIVE(3)], both());
t("C5 the other cards are there once", ["Monza", "LIVE-server-name", "1"], ["Track", "Server", "Results Collected"].map((c) => card(c)[0]));
const before = requests.filter((r) => r === "GET /api/live").length;
await later(10);
t("C5 it loads the Dashboard every 5 seconds", 2, requests.filter((r) => r === "GET /api/live").length - before);
autoRefresh(false);
await later(20);
t("C5 and stops when it is unticked", 2, requests.filter((r) => r === "GET /api/live").length - before);
others = 500; await loadDashboard(); await settle();
t("C6 the other data cannot be loaded: the reason, and the number stays", [true, LIVE(3)], [$("#live-cards").textContent.includes("QA: refused"), online()]);
JS
page <<'JS'
const setup = { state: "no-tty", docker: BOX };
const toggle = () => list().querySelector("button");
const steps = () => [buttons(), toggle()?.getAttribute("aria-expanded"), panel().includes(WARNING)];
const OPEN = [["Hide Setup Steps"], "true", true], CLOSED = [["Show Setup Steps"], "false", false];
await begin(setup);
t("C7 the steps are closed at first", CLOSED, steps());
toggle()?.focus(); toggle()?.click();
t("C7 open", OPEN, steps());
const was = toggle();
const same = () => [...steps(), Boolean(was) && toggle() === was, Boolean(was) && document.activeElement === was];
await later(10);
t("C8 open after two updates, with the focus on the button", [...OPEN, true, true], same());
autoRefresh(true); await later(11); autoRefresh(false);
t("C8 and with auto-refresh", [...OPEN, true, true], same());
hide(true); await later(60); hide(false); await settle();
t("C8 and after a minute in the background", [...OPEN, true, true], same());
showTab("event"); await later(60); showTab("dashboard"); await settle();
t("C8 and after a minute in another tab", OPEN, steps());
toggle()?.click();
t("C9 closed by the user", CLOSED, steps());
toggle()?.click(); toggle()?.focus();
await now(are(1, JANE));
t("C10 the setting is there: the list, and the focus on the heading", [["Jane Doe"], "Connected drivers"], [names(), document.activeElement?.textContent]);
await now(setup);
t("C10 the setting is gone again: the steps are closed", CLOSED, steps());
$("#log-auto").focus();
await now(are(1, JANE));
t("C10 a focus somewhere else stays there", true, document.activeElement === $("#log-auto"));
JS
```

### D. Signed out while the page is open

```sh
python3 docs/qa_server.py reset connected_drivers && . .qa/env.sh
cat docs/qa_fixtures/connected_drivers.js - <<'JS' | node docs/qa_page.js
const home = location.href;
const temperature = () => $("#body-event").querySelector('[data-key="ambientTemp"]');
showTab("event"); await settle();
edit(temperature(), "31"); // and not saved
showTab("dashboard"); await settle();
const other = () => [...["Track", "Server", "Results Collected"].map(card), ...["#activity-list", "#log-output", "#manager-log", "#recent-results"].map((id) => $(id).textContent)];
await begin(are(1, JANE));
const was = other();
const SIGNED_OUT = [SAYS.signedOut, UNKNOWN, ["Sign In"]], signedOut = () => [panel(), online(), buttons()];
others = 401;
await now(401);
t("D1 an update without a session: the panel says so", SIGNED_OUT, signedOut());
autoRefresh(true); await later(11);
t("D2 auto-refresh without a session: the same", SIGNED_OUT, signedOut());
t("D2 the rest of the Dashboard stays as it was", was, other());
t("D3 the page has not left", home, location.href);
showTab("event"); await later(6); // it was loaded before, so the click needs no session
t("D3 nor from another tab", home, location.href);
showTab("dashboard"); await settle();
autoRefresh(false);
const signIn = list().querySelector("button");
signIn?.focus(); signIn?.click();
t("D4 Sign In opens the sign-in page in a new browser tab", [["/login", "_blank"], home], [opened[0]?.slice(0, 2), location.href]);
others = null;
await now(are(1, JANE));
t("D5 signed in again: the page carries on, with the focus on the heading", [["Jane Doe"], LIVE(1), "Connected drivers"], [names(), online(), document.activeElement?.textContent]);
t("D5 what was typed in another tab is still there", "31", temperature().value);
others = 401;
$(".restart-btn").click(); await settle();
t("D6 a click that needs a session still leads to the sign-in page", "/login", location.href);
JS
```

### E. Docker in trouble, and the rest of the Dashboard

```sh
python3 docs/qa_server.py reset connected_drivers && . .qa/env.sh
state() { q "$U/api/live/drivers" | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d.get("state"), d.get("clients", ""), ",".join(x["name"] for x in d.get("drivers", [])))'; }
within() { python3 -c 'import sys; print("yes" if float(sys.argv[1]) < float(sys.argv[2]) else f"no, {sys.argv[1]} s")' "$(q -o /dev/null -w '%{time_total}' "$U$2")" "$1"; }
mode() { python3 docs/qa_server.py docker "$1" >/dev/null; }
python3 docs/qa_server.py game join "Jane Doe" 64 36 >/dev/null
t "E1 Jane is online" "online 1 Jane Doe" "$(state)"
mode hang
state > .qa/hang.txt & sleep 0.5
t "E2 Docker hangs: the rest of the Dashboard is not held up" "yes" "$(within 2 /api/live)"
wait $!
t "E2 Docker hangs: the answer says so" "unreachable  " "$(cat .qa/hang.txt)"
t "E2 Docker hangs: it takes less than 10 seconds" "yes" "$(within 10 /api/live/drivers)"
for m in none missing; do mode $m; t "E3 docker $m" "unreachable  " "$(state)"; done
mode no-output
for i in 1 2 3; do t "E4 the output cannot be read, request $i" "unreadable  " "$(state)"; done
t "E4 the container log has the reason once" 1 "$(grep -c 'HTTP 501' .qa/app-output.log)"
t "E4 the other routes work" "200 200" "$(code $U/api/live) $(code $U/api/docker/status)"
mode stall
t "E5 the output stops for 5 seconds" "online 1 Jane Doe" "$(state)"
mode ok
t "E6 all is well again" "online 1 Jane Doe" "$(state)"
t "E7 no session" 401 "$(curl -s -o /dev/null -w '%{http_code}' $U/api/live/drivers)"
t "E8 names and IDs are in no file and no log of the app" "" "$(python3 - <<'PY'
import pathlib
files = [p for p in pathlib.Path(".qa/data").rglob("*") if p.is_file()] + [pathlib.Path(".qa/app-output.log")]
print(*(p for p in files for word in ("Jane Doe", "S76561190000000001") for code in ("utf-8", "utf-16-le") if word.encode(code) in p.read_bytes()))
PY
)"
mode none
cat docs/qa_fixtures/connected_drivers.js - <<'JS' | node docs/qa_page.js
await later(20);
t("E9 without the Docker socket: only who is online is missing", [SAYS.unreachable, UNKNOWN], [panel(), online()]);
t("E9 the reason under Game container and in the sidebar, as before", [true, true, "Status Unknown"],
  [lines()[0].startsWith("docker socket not found at "), lines()[0].endsWith(" — mount /var/run/docker.sock into the manager container to enable control"), lines()[1]]);
t("E10 the other cards", [["Monza", "24°C · rain"], ["LIVE-server-name", "GT4"], ["1", "view in Results tab"]], ["Track", "Server", "Results Collected"].map(card));
t("E10 server log, activity, health and results are still there", [true, true, "healthy", "260101_200000_R.json"],
  [$("#log-output").textContent.includes("Late Larry"), $("#activity-list").textContent.includes("New connection received 184"), $("#health-chips").textContent, $("#recent-results").textContent]);
const head = (title) => document.querySelectorAll(".panel-head").find((h) => h.querySelector("h2").textContent === title).textContent;
t("E11 the notes beside the late panels", [true, true], ["Recent activity", "Server log"].map((h) => head(h).includes("can be minutes behind")));
JS
mode ok
```

### F. The setup steps in the app and in the README

```sh
python3 docs/qa_server.py reset connected_drivers && . .qa/env.sh
cat docs/qa_fixtures/connected_drivers.js - <<'JS' | node docs/qa_page.js
await begin({ state: "no-tty", docker: BOX });
list().querySelector("button")?.click();
t("F1 the steps in the app, word for word", [SAYS.setup, WARNING, ...STEPS.flat(), `${NOT_ENOUGH} ${THEN}`].join(" | "), panel());

const readme = readFile("README.md");
const plain = (text) => text.replace(/[`*]/g, "").replace(/^\s*(\d+\.|-|#+)\s+/gm, "").replace(/\s+/g, " ");
/* From a heading to the next one of the same or a higher level. */
function part(title) {
  const [before, after] = readme.split(new RegExp(`^(?=#+ ${title})`, "m"));
  const level = /^#+/.exec(after ?? "")?.[0].length;
  return level ? after.split(new RegExp(`^(?=#{1,${level}} )`, "m"))[0] : "";
}
const install = plain(part("First steps after installing"));
let at = 0;
const missing = [WARNING, ...STEPS.flat(), NOT_ENOUGH].filter((s) => { const i = install.indexOf(s, at); if (i >= 0) at = i + s.length; return i < 0; });
t("F2 the README has the warning and every step, in this order, as part of installing", [], missing);
t("F3 it says whose container it is", true, install.includes("not to the container of ACC Manager"));
const LINK = "(#show-who-is-online)";
t("F4 the parts about installing point to it", [], ["Requirements", "Option 1", "Option 2", "Other Docker hosts"].filter((p) => !part(p).includes(LINK)));
const slugs = readme.match(/^#+ .*$/gm).map((h) => h.replace(/^#+ /, "").toLowerCase().replace(/[^\p{L}\p{N} _-]/gu, "").replace(/ /g, "-"));
t("F4 every link within the README has its heading", [], [...readme.matchAll(/\]\(#([^)]+)\)/g)].map((m) => m[1]).filter((a) => !slugs.includes(a)));
const needs = plain(part("Requirements"));
t("F5 what is missing without the Docker socket", [true, true, true], [/\(Optional\) the Docker socket/, /start, stop/, /who is online/].map((r) => r.test(needs)));
t("F6 troubleshooting has the message", true, plain(part("Troubleshooting")).includes("The app cannot show who is online yet"));
JS
t "F7 the Unraid template is valid and says it beside the Docker socket" "True True" "$(python3 - <<'PY'
import xml.etree.ElementTree as ET
text = next(c.get("Description") for c in ET.parse("unraid/acc-server-manager.xml").iter("Config") if c.get("Name") == "Docker socket")
print("who is online" in text, "--tty" in text)
PY
)"
```

## 4. Browser tests

Only what the command line cannot show.

### M. In a real browser

A script does W2 (each state with its texts and lights) and W13 (the four buttons, with a driver online), in about two minutes. They are in [connected_drivers.py](qa_steps/connected_drivers.py); [qa_browser.py](qa_browser.py) says what it needs. Do not repeat them by hand. After a failure, run that step alone (`python3 docs/qa_browser.py connected_drivers W2`) and look at `.qa/shots/FAIL-W2.png`.

```sh
python3 docs/qa_server.py reset connected_drivers && python3 docs/qa_browser.py connected_drivers
```

### By hand

Run `python3 docs/qa_server.py reset connected_drivers`, open the test copy, sign in, and keep the Browser pane visible: in the background the page pauses, as it should. Compare with the wireframes in UX 3 and, if it is there, the mock-up `.claude/run/ux-mockup.html`.

| ID | Do this | Expected |
| --- | --- | --- |
| W1 | Look at the Dashboard without touching it. `game join "Jane Doe" 64 36`, then `game connect`, then `game leave 0`, each 10 seconds apart | Each shows within 10 seconds, without a reload: the row, the line about the connection, and the row gone. The card always has the number that fits. No flicker and no scrolling |
| W3 | Reload the page with `docker hang` | "Checking who is online…" at first. The other panels fill at once |
| W4 | Two drivers online. Mark a part of a name with the mouse and wait 12 seconds. The same with the number on the card, and once with auto-refresh ticked for the name | It stays marked over two updates. (With auto-refresh, text in Server log and Recent activity loses its mark, as before) |
| W5 | Scroll down to Server log. Let drivers join and leave | The page does not scroll by itself |
| W6 | A driver online. Open another browser tab in front for a minute. `game leave 0` meanwhile. Return and watch closely, or take a screenshot at once | "Checking who is online…" or already the current state. Never the driver who left |
| W7 | `game create off`. Reach **Show Setup Steps** with Tab. Press Enter, then Space, then Enter | It opens, closes and opens. The focus stays on the button and can be seen. It reads Hide Setup Steps while open |
| W8 | With the steps open and the focus on the button: wait 12 seconds, then `game create on` | First nothing changes. Then the list replaces the steps, and the focus is on the heading: press Tab once, and it goes to the next control after it, not to the top of the page |
| W9 | Read the page structure with two drivers and one connection without a name | A list with 2 items. The line about the connection is outside it. The Show Setup Steps button has its expanded state |
| W10 | In Race Weekend change Ambient Temperature without saving. Go to the Dashboard. End the session: open `/logout` in a second browser tab. Wait 10 seconds | "You are signed out. …" with **Sign In**. The page has not left. Sign In opens `/login` in a new browser tab. Sign in there and return: the list is back, and the temperature in Race Weekend is still the changed one |
| W11 | 375 px wide (`resize_window`, preset mobile, then reload), then 320 px. Driver with `game join "$(printf 'W%.0s' {1..70})" 64 36`, and one with a long name with spaces. Then the setup steps, open, and the signed-out state | `document.documentElement.scrollWidth <= clientWidth`. The whole name can be read, on several lines. **Show Setup Steps** and **Sign In** are at least 44 px high. Reset the size afterwards |
| W12 | Desktop width: the same two names, and the steps open | As in the mock-up. The steps are easy to read, and their commands stand out |
| W14 | View `README.md` rendered, for example with `gh markdown-preview` or on the branch on GitHub | The section "Show who is online" reads well, and the links jump to it. If there is no such view, NOT RUN |
| W15 | Read the console messages | No errors, apart from failed requests in W3 and W10 |

## 5. What this plan cannot cover

- **A real server** (§7, UX-18). The user does this last: one driver joins and leaves, a restart while the driver is on the server, a restart of ACC Manager while the driver is on it, and a refused connection. With two people also a reconnect and a driver swap.
- **How soon** a real server reports somebody whose connection broke.
- **The bytes of parts that no real output has shown yet:** a chat line, a reconnect, a refused connection, a carriage return or wide characters, such as Chinese ones, in a name. The fake prints them by the rules it does know.
- **Another image** of the game server, or a console that is not 80 wide.
- **A computer that sleeps.** W6 comes close to it.
- **Safari, Firefox, real phones and a screen reader.**

## 6. Report

Report in your reply: the commit tested, PASS / FAIL / NOT RUN per ID, steps and evidence for each failure, and a verdict. Put longer notes in `.claude/run/qa.md`, because `clean` deletes `.qa/`. Do not record results in this plan. Blockers are any failure in A, C or D or in `test_online.py`, a name or ID in a file or log, and HTML that runs.
