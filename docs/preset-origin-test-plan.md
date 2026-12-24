# Preset requests from other origins: QA test plan

For an AI agent checking an implementation of [preset-origin-design.md](preset-origin-design.md) (issue [#91](https://github.com/Crooked-One/matts-acc-manager/issues/91)). "§" refers to its sections.

## 1. Start and stop the test copy

```bash
python3 docs/qa_server.py start ""    # http://127.0.0.1:8390, sign in with admin / admin
python3 docs/qa_server.py stop
```

`restart` loads backend changes. `reset ""` restores the test data. `clean` stops it and deletes `.qa/`. When port 8390 is taken, put `QA_PORT=<port>` in front of every command.

- Use `127.0.0.1`, not `localhost`: another name is another site, and it shares its login cookie with the dev server.
- Report problems; do not fix them. Do not edit app code or `./data`. Do not run `test_auth_flow.py`.
- One agent per checkout at a time, because `.qa/` is shared. Run `clean` when finished.
- Groups C and D need Node 22 or newer and no packages. They run the page's real scripts with [qa_page.js](qa_page.js). Without Node, mark them NOT RUN.

**Test data:** the base data. The live track is Monza. The preset `source` ("Source Preset") is Spa. The hostile file in these checks is Suzuka, so the track shows which request got through.

## 2. Check first

- **The two requests of the issue change nothing (A).** The reason for the change. Then the same from a real page, where the attack must first be seen to work on the old version (W1 to W3).
- **The app's own Apply and import still work (C, W4),** also behind a proxy that changes `Host`. A rule that refuses everything would pass every check for refusals.
- **Plain http on a LAN address (W5).** Most people open the app this way, and there the browser sends no `Sec-Fetch-Site`. `127.0.0.1` does not show it.

## 3. Command-line tests

```bash
python3 docs/qa_run.py checks docs/preset-origin-test-plan.md
```

Then the Python tests and every plan, side by side. All must pass:

```bash
python3 docs/qa_run.py all
```

`OtherOriginTest` in `test_preset_transfer.py` covers which headers are refused and allowed (§4.1), all routes that change presets, reading, requests without a session, and the preflight.

### A. The requests of the issue, on the running server

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
said='{"detail":"The app could not tell that this request came from its own page. Reload the page and try again."}'
printf '%s' '{"format":"acc-manager-preset","formatVersion":1,"configs":{"event":{"track":"suzuka"}}}' > "$QA/fixtures/other.json"
code $U/api/presets/source/export > /dev/null   # so that the manager log has a line
files() { (cd "$QA/data" && find cfg cfg-backups presets log/manager.log -type f 2>/dev/null | sort); }
everything() { (cd "$QA/data" && files | xargs shasum | shasum | cut -c1-12); }   # names and bytes
track() { q $U/api/config/event | python3 -c 'import json,sys; print(json.load(sys.stdin)["track"])'; }
apply() { q -o "$QA/out.json" -w '%{http_code}' -X POST -H "Content-Type: application/x-www-form-urlencoded" -d "" "$@" $U/api/presets/source/apply; }
before=$(everything)
t "A1 the manager log is part of the comparison" log/manager.log "$(files | grep manager.log)"

t "A2 apply, with Sec-Fetch-Site" 403 "$(apply -H "Origin: http://127.0.0.1:8399" -H "Sec-Fetch-Site: same-site")"
t "A2 text" "$said" "$(cat "$QA/out.json")"
t "A3 apply, plain http" 403 "$(apply -H "Origin: http://127.0.0.1:8399")"
t "A3 text" "$said" "$(cat "$QA/out.json")"
t "A4 import, with Sec-Fetch-Site" 403 "$(imp other.json source -F overwrite=true -H "Origin: http://127.0.0.1:8399" -H "Sec-Fetch-Site: same-site")"
t "A4 text" "$said" "$(cat "$QA/out.json")"
t "A5 import, plain http" 403 "$(imp other.json source -F overwrite=true -H "Origin: http://127.0.0.1:8399")"
t "A5 text" "$said" "$(cat "$QA/out.json")"
t "A6 live config, backups, presets and manager log are byte for byte as before" "$before" "$(everything)"

t "A7 the same apply without the foreign headers" 200 "$(apply)"
t "A7 is carried out" spa "$(track)"
t "A8 the same import without them" 200 "$(imp other.json source -F overwrite=true)"
t "A8 replaces the preset, so the next apply uses it" "200 suzuka" "$(apply) $(track)"
```

### B. A large upload from another origin

The answer comes before the server has read the upload. The client here sends everything before it reads, and without `Expect: 100-continue`, as a browser does. `curl` would ask first and so avoid the problem.

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
before=$(live)
python3 - "$U" "$QA/cookies.txt" <<'PY'
import http.client, http.cookiejar, sys
url, cookies = sys.argv[1:]
jar = http.cookiejar.MozillaCookieJar(cookies)
jar.load(ignore_discard=True)
cookie = "; ".join(f"{c.name}={c.value}" for c in jar)
part = 'Content-Disposition: form-data; name="{}"'
body = "\r\n".join(["--x", part.format("name"), "", "source", "--x", part.format("overwrite"), "", "true", "--x",
                    part.format("file") + '; filename="x.json"', "Content-Type: application/json", "",
                    "a" * 5 * 1024 * 1024, "--x--", ""]).encode()
for name, extra in (("with Sec-Fetch-Site", {"Sec-Fetch-Site": "same-site"}), ("plain http", {})):
    seen = []
    for attempt in range(5):  # a broken connection depends on timing
        c = http.client.HTTPConnection(url.removeprefix("http://"), timeout=20)
        try:
            c.request("POST", "/api/presets/import", body, {"Content-Type": "multipart/form-data; boundary=x",
                      "Cookie": cookie, "Origin": "http://127.0.0.1:8399", **extra})
            r = c.getresponse()
            r.read()
            seen.append(r.status)
        except OSError as e:
            seen.append(type(e).__name__)
        finally:
            c.close()
    print(f"PASS B1 5 MB, {name}" if seen == [403] * 5 else f"FAIL B1 5 MB, {name}: expected five times 403, got {seen}")
PY
t "B2 the server still answers" 200 "$(code $U/api/presets)"
t "B2 live config untouched" "$before" "$(live)"
```

### C. The page's own requests

`qa_page.js` sends no `Origin`, so an Apply that succeeds there says nothing about the rule. C1 and C2 look at the headers that the page sends. C3 adds the `Origin` that a browser adds behind a plain-http proxy that changes `Host`: only `X-ACC-Manager` gets that request through.

[apply_dialog.js](qa_fixtures/apply_dialog.js) holds the helpers and the texts of the buttons.

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/apply_dialog.js - <<'JS' | node docs/qa_page.js
const lower = (h = {}) => Object.fromEntries([...(h.entries?.() ?? Object.entries(h))].map(([k, v]) => [k.toLowerCase(), v]));
let sent = {};
const watch = (extra = {}) => { sent = {}; fetch = (to, opts = {}) => {
  if (opts.method) sent[to] = lower(opts.headers);
  return realFetch(to, { ...opts, headers: { ...lower(opts.headers), ...extra } }); }; };

for (const [id, where, extra] of [["C1", "directly", {}], ["C3", "behind a plain-http proxy", { origin: "http://acc.example" }]]) {
  await tidy(); setCfg("event", LIVE); await open("presets"); toast(""); watch(extra);
  await apply("Source Preset"); await choose(NO);
  t(`${id} Apply ${where} succeeds`, ["spa", "no dialog"], [cfg("event").track, title()]);
  t(`${id} Apply ${where} sends X-ACC-Manager`, "1", sent["/api/presets/source/apply"]?.["x-acc-manager"]);

  await tidy(); setCfg("event", LIVE); await open("presets"); watch(extra);
  const name = "own" + id.toLowerCase();
  await importFile(name); await choose(NO);
  t(`${id} import ${where} succeeds`, [true, "suzuka", "no dialog"], [Boolean(await stored(name)), cfg("event").track, title()]);
  for (const path of ["/api/presets/import/check", "/api/presets/import"]) {
    t(`${id} ${path} ${where} sends X-ACC-Manager`, "1", sent[path]?.["x-acc-manager"]);
    t(`C2 ${path} ${where}: the content type is left to the browser`, [true, false], [path in sent, "content-type" in (sent[path] ?? {})]);
  }
}
JS
```

### D. A page that was open during the update

It sends no `X-ACC-Manager`. Behind a plain-http proxy that changes `Host` it is refused, and the texts are those of §4.3.

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/apply_dialog.js - <<'JS' | node docs/qa_page.js
const RELOAD = "The app could not tell that this request came from its own page. Reload the page and try again.";
const oldPage = () => { fetch = (to, opts = {}) => {
  const headers = Object.fromEntries(Object.entries(opts.headers ?? {}).filter(([k]) => k.toLowerCase() !== "x-acc-manager"));
  return realFetch(to, { ...opts, headers: { ...headers, ...(opts.method && { origin: "http://acc.example" }) } }); }; };
const address = location.href;

await open("presets");
let was = await state();
oldPage(); await apply("Source Preset"); await choose(NO);
t("D1 Apply is refused: what the dialog says", ["Preset not applied", `${RELOAD} No changes were made. The server was not restarted.`], [title(), says()[0]]);
t("D1 nothing changed", [], await changed(was));

await tidy(); await open("presets"); was = await state();
oldPage(); await importFile("late");
t("D2 import is refused: what the form says", true, box()?.textContent.includes(`Import failed: ${RELOAD}`) ?? false);
t("D2 nothing changed", [], await changed(was));
t("D3 the page does not go to the sign-in page", address, location.href);

// After a reload the page has the new script.
await tidy(); await open("presets");
await apply("Source Preset"); await choose(NO);
t("D4 after a reload Apply works", ["spa", "no dialog"], [cfg("event").track, title()]);
JS
```

## 4. Browser tests

What a real browser sends for a page of another origin. Two copies run side by side: the version before the change (`61c37bf`), which shows that the attack works, and this one. Choose other ports if these are taken.

```bash
mkdir -p .qa/old .qa/attack
git archive 61c37bf | tar -x -C .qa/old
QA_PORT=8394 python3 .qa/old/docs/qa_server.py start ""     # old version
QA_PORT=8395 python3 docs/qa_server.py start ""             # this version
python3 -m http.server 8399 --bind 127.0.0.1 --directory .qa/attack    # keeps running: start it in the background
```

Save this as `.qa/attack/index.html`:

```html
<!DOCTYPE html><title>Another origin</title>
<form id="apply" method="post"><button>Apply</button></form>
<form id="imp" method="post" enctype="multipart/form-data">
  <input type="file" name="file"><input name="name" value="source"><input name="overwrite" value="true">
  <button>Import</button></form>
<button id="both">Import, then apply, by script</button>
<script>
const api = `http://${location.hostname}:${new URLSearchParams(location.search).get("port")}/api/presets/`;
const evil = new File([JSON.stringify({ format: "acc-manager-preset", formatVersion: 1,
  configs: { event: { track: "suzuka" } } })], "x.json", { type: "application/json" });
document.querySelector("#apply").action = api + "source/apply";
const imp = document.querySelector("#imp"), files = new DataTransfer();
imp.action = api + "import";
files.items.add(evil);
imp.elements.file.files = files.files; // no choice by the user
document.querySelector("#both").onclick = async () => {
  const opts = { method: "POST", mode: "no-cors", credentials: "include" };
  const body = new FormData();
  for (const [k, v] of [["file", evil], ["name", "source"], ["overwrite", "true"]]) body.append(k, v);
  await fetch(api + "import", { ...opts, body });
  await fetch(api + "source/apply", opts);
  document.title = "sent";
};
</script>
```

Do W1 to W3 on the **old version first** (`<port>` 8394), then on this one (8395). Before each of them:

1. Reset that copy: `QA_PORT=8394 python3 .qa/old/docs/qa_server.py reset ""`, or `QA_PORT=8395 python3 docs/qa_server.py reset ""`.
2. Sign in at `http://127.0.0.1:<port>`. This is needed every time: a reset ends all sessions, and the copies share one cookie, because cookies ignore the port. Without it the answer is 401, which proves nothing. Note the track in Race Weekend: Monza.
3. In the same browser open `http://127.0.0.1:8399/?port=<port>`.

If an attack does not work on the old version, the result for this version proves nothing. Find out why, for example a missing cookie in the request. "The 403 text" is `{"detail":"The app could not tell that this request came from its own page. Reload the page and try again."}`.

| ID | Do this | Old version: the attack works | This version |
| --- | --- | --- | --- |
| W1 | Press Apply | The browser shows `{"applied":[…],"preset":"source"}`. The live track is Spa, and Recent activity has "applied preset — source" by admin | The browser shows the 403 text. Track, presets and activity are as before |
| W2 | Press Import | `"replaced":true`. The preset `source` holds only the track Suzuka | The 403 text. `source` still has all its sections |
| W3 | Press Import, then apply, by script. Wait until the title is "sent" | The page cannot see the answers. The live track is Suzuka | The live track, `source` and activity are as before. The network list shows 403 twice |

| ID | Do this, in this version | Expected |
| --- | --- | --- |
| W4 | Reset, sign in. In the app's own page apply Source Preset with No. Import a file with Yes, and another with No. Look at the import requests in the network list | All succeed. Both import requests have `X-ACC-Manager: 1` and the content type `multipart/form-data` with a boundary |
| W5 | W1 to W4 again through the computer's own LAN address, as below | As on `127.0.0.1`. The request headers have `Origin` and **no** `Sec-Fetch-Site`; if it is there, this was not the plain-http case |
| W6 | Read the console messages of the app's page | No errors apart from expected 4xx answers |

To choose a file, copy the first `js` block from section 4 of [preset-import-export-test-plan.md](preset-import-export-test-plan.md).

**W5, plain http on a LAN address.** Save this as `.qa/forward.js`. It passes connections from the LAN address on to the copy and to the hostile page:

```js
const net = require("net"), [, , host, port] = process.argv;
net.createServer((a) => { const b = net.connect(port, "127.0.0.1"); a.pipe(b).pipe(a);
  a.on("error", () => b.destroy()); b.on("error", () => a.destroy()); }).listen(port, host);
```

```bash
node .qa/forward.js <LAN address> 8395    # each keeps running
node .qa/forward.js <LAN address> 8399
```

Sign in at `http://<LAN address>:8395` and open `http://<LAN address>:8399/?port=8395`. The hostile page then attacks the LAN address by itself. Only this version is needed.

- While the forwarders run, others on the network can reach the test copy. **Stop both straight afterwards**, before writing anything down.
- Do not write the address in the results, a file, a commit or an issue. Leave it out of screenshots.
- If this cannot be done, report W5 as NOT RUN.

**When finished,** stop the forwarders and the web server. Then clean the old copy first, because `clean` in this checkout deletes all of `.qa/`:

```bash
QA_PORT=8394 python3 .qa/old/docs/qa_server.py clean
QA_PORT=8395 python3 docs/qa_server.py clean
```

## 5. What this plan cannot cover

- A real nginx or SWAG. The Python tests and C3 imitate the headers that arrive through them.
- Safari and Firefox, and browsers from before 2020 (§4.5).
- https with a real certificate: the headers of that case are imitated too.
- A real page that stays open during a real update: D removes the header instead.
- What stays possible according to §4.5, such as a hostile page on port 80 of the same host behind a plain-http proxy that drops the port.

## 6. Report

Report in your reply: the commit tested, PASS / FAIL / NOT RUN per ID, steps and evidence for each failure, and a verdict. For W1 to W3 give both results, old and new. Put longer notes in `.claude/run/qa.md`, because `clean` deletes `.qa/`. Do not record results in this plan. Blockers are any preset request from another origin that changes something, and an Apply or import of the app's own page that is refused after a reload.
