# Preset import/export: QA test plan

For an AI agent checking an implementation of [preset-import-export-design.md](preset-import-export-design.md) with the changes in [preset-import-export-changes.md](preset-import-export-changes.md). "§" refers to sections of the design and "Change §" to sections of the change document. Where they differ, the change document wins.

## 1. Start and stop the test copy

Run from the repo root:

```sh
python3 docs/qa_server.py start preset_transfer   # http://127.0.0.1:8390, sign in with admin / admin
python3 docs/qa_server.py stop
```

| Command | Use it to |
| --- | --- |
| `restart` | Load backend code changes. Frontend changes only need a page reload. |
| `reset` | Return to freshly seeded data. The test groups do this themselves. |
| `status` | Show the address, folders and log files |
| `docker ok\|fail\|missing\|slow\|slow-ok\|none` | Choose how the fake Docker answers. `slow` makes the app give up on a restart after 45 seconds. With `slow-ok` a restart takes 20 seconds and succeeds. |
| `clean` | Stop and delete `.qa/` |

[qa_server.py](qa_server.py) runs this checkout's code, but all data lives in `.qa/`, which git ignores. Docker is a fake that logs restart requests to `.qa/docker.log`, so clicking **Yes, Apply and Restart** is safe here.

**Rules**

- Use `127.0.0.1`, not `localhost`. Otherwise the login cookie collides with the normal dev server on port 8383.
- Do not run `test_auth_flow.py`. It changes the password of the dev server on port 8383.
- Report problems; do not fix them. Do not edit app code or `./data`.
- One agent per checkout at a time, because `.qa/` is shared.
- Run `stop` when finished.
- For section 4, keep the Browser pane visible. A hidden pane draws no animation frames, and Chromium then delays the dialog's `close` event. Old dialogs stay in the page and the tests give false results.

**Seeded data**

| Item | Contents |
| --- | --- |
| Live config | Monza, GT4, 17 car slots, one entry with the admin flag. Private values start with `LIVE-`. |
| Preset `source` | A preset from an older version: all seven sections, including the server values that new presets leave out. Spa, GT3, admin flag set. Private values start with `SECRET-`. |
| Preset `network-only` | Only `configuration`, so it holds no race settings |
| Preset `bop-error` | `event`, plus a `bop` holding an `_error` marker |
| Preset `Cup A/B` | Name contains `/`; its slug is `cup-a-b` |
| Preset `unreadable` | Not valid JSON |
| `.qa/fixtures/valid.accpreset.json` | Must import. Suzuka, GT2, "League Night". |
| `.qa/fixtures/hostile-secrets.accpreset.json` | Holds server values that must be removed. They start with `EVIL-`. |

## 2. Problems already found in the design

Building section 5 of the first draft in a scratch copy exposed these problems. The design now covers them. Names that start with `test_` are in `test_preset_transfer.py`.

| ID | Severity | Problem in the first draft | Now required | Test |
| --- | --- | --- | --- | --- |
| R1 | High | A file nested about 970 to 985 levels deep imported with 200, and then `GET /api/presets` returned 500, so the UI showed no presets at all | More than 32 levels is rejected with 422 | B6, `test_nesting_limit` |
| R2 | Low | A line break in the export URL (`%0A`) split the activity-log entry in two | Export logs the slug | B5, `test_export_logs_one_line` |
| R3 | Low | Exporting a preset file that holds `[]` returned 500 | 422 | `test_export_missing_or_unusable_preset` |
| R4 | Medium | If a live file is corrupt, apply fails partway with earlier sections already written, and the message hid that | Since issue #3, every section is checked before any is written: nothing changes, and the message says so and names the file. "Some settings may already have changed" is left for other errors, such as a full disk. | F12 |
| R5 | Medium | Closing the dialog after pressing Yes was not defined | The dialog cannot be left while the work runs, and shows the outcome (issue #10) | F13 |

**Found by the QA run of `7487786`** (Change §2):

| ID | Severity | Problem | Now required | Test |
| --- | --- | --- | --- | --- |
| Q1 | Medium | A second file kept the first file's name | Untouched fields are refilled | F24 |
| Q2 | Medium | Replacing a preset lost its server values | Presets never hold server values; old ones are ignored | B4, `test_save_leaves_server_values_out`, `test_old_presets_do_not_change_server_values` |
| Q3 | Medium | Admin ticks were cleared without a warning | The dialog says so, before anything is written, if the live list has ticks that would be lost (issue #10) | F25 |
| Q4 | Medium | Presets with `/` in the name could not be applied or deleted | They can | F26 |
| Q5 | Low | Values of the wrong type were accepted | 422 | `test_rejects_wrong_types` |
| Q6 | Low | Failure messages vanished after 3.5 seconds | They stay in the dialog until it is closed (issue #10) | F13, F14 |
| Q7 | Low | Docker errors were raw library text | Plain wording | F14 |
| Q8 | Low | Names too long to import could be saved | Same limits everywhere | `test_save_limits`, F28 |

**Found by the QA run of `2311b9a`:**

| ID | Severity | Problem | Now required | Test |
| --- | --- | --- | --- | --- |
| N1 | Low | The buttons of a preset file with no name or label acted on `preset.json`, a different preset. Files whose stem is not a slug could not be reached, and the card was titled "undefined". | The buttons use the file name from `GET /api/presets` (`file`, never stored or exported). A card with no name or label shows the file name. | B5, `test_nameless_preset_is_not_confused_with_slug_preset`, `test_file_stem_that_is_not_a_slug`, F29 |
| N3 | Low | The entry list warning appeared for a file with only `forceEntryList` | The import response says `has_entries`; only an `entries` list, even an empty one, gives the warning | `test_import_says_whether_entries_are_replaced`, F25, F30 |

N2 and N4 (values of the wrong type, corrupt live files) are a separate issue and are not tested here.

## 3. Command-line tests

Run all groups with one command. It prints only failures and takes under half a minute, most of it the slow restart of group D.

```bash
python3 docs/qa_run.py checks docs/preset-import-export-test-plan.md
```

Then run the tests of the other areas the change impacts, if any.

Add a group letter, such as `H`, to run only that one. To run a block by hand, run it from the repo root after `start`.

What an export and a preset hold, which files are refused, and what an apply changes are covered by `test_preset_transfer.py`.

### B. Files through the running server

```sh
python3 docs/qa_server.py reset preset_transfer && . .qa/env.sh
q -D .qa/head.txt -o .qa/exp.json $U/api/presets/source/export
t "B1 export: no private values" 0 "$(grep -c -E 'SECRET-|configuration|udpPort|maxCarSlots' .qa/exp.json)"
t "B1 file name, and not cached" 2 "$(grep -i -c -E 'content-disposition: attachment; filename="source.accpreset.json"|cache-control: no-store' .qa/head.txt)"
before=$(live); cp .qa/exp.json .qa/fixtures/own.json
t "B2 its own export and another file import" "200 200" "$(imp own.json own) $(imp valid.accpreset.json league)"
t "B2 server values in a file are dropped" "200 0" "$(imp hostile-secrets.accpreset.json hostile) $(q $U/api/presets | jq -c '.presets[]|select(.name=="hostile")' | grep -c -E 'EVIL-|configuration|6666|maxCarSlots')"
t "B2 the name exists" "409 200" "$(imp valid.accpreset.json league) $(imp valid.accpreset.json league -F overwrite=true)"
t "B2 live config untouched by imports" "$before" "$(live)"
t "B3 apply the import" 200 "$(code -X POST $U/api/presets/own/apply)"
q $U/api/config > .qa/cfg.json
t "B3 race values changed" "spa GT3 23 0" "$(jq -r '"\(.event.track) \(.settings.carGroup) \(.entrylist.entries[0].raceNumber) \(.entrylist.entries[0].isServerAdmin)"' .qa/cfg.json)"
t "B3 identity kept" "LIVE-server-name LIVE-join-pw LIVE-admin-pw LIVE-spec-pw LIVE-central-path 17 9500" \
  "$(jq -r '"\(.settings.serverName) \(.settings.password) \(.settings.adminPassword) \(.settings.spectatorPassword) \(.settings.centralEntryListPath) \(.settings.maxCarSlots) \(.configuration.udpPort)"' .qa/cfg.json)"
q $U/api/config | jq '{name:"snap",label:"",configs:.}' > .qa/snap.json
t "B4 save the live config as a preset: no server values on disk" "200 0" "$(code -H 'Content-Type: application/json' -d @.qa/snap.json $U/api/presets) $(python3 -c "print(open('.qa/data/presets/snap.json','rb').read().decode('utf-16'))" | grep -c -E 'LIVE-(server|join|admin|spec|central|unknown)|configuration|udpPort|maxCarSlots')"
python3 -c "open('.qa/data/presets/My Cup.json','wb').write('\ufeff{\"name\":\"My Cup\",\"configs\":{\"event\":{\"track\":\"spa\"}}}'.encode('utf-16-le'))"
n=$(wc -l < .qa/data/log/manager.log)
t "B5 names in the address: a space, and a line break is one log line" "200 200 2" "$(code "$U/api/presets/My%20Cup/export") $(imp valid.accpreset.json "log probe" >/dev/null; code "$U/api/presets/log%0Aprobe/export") $(( $(wc -l < .qa/data/log/manager.log) - n - 1 ))"
t "B5 delete, and again" "200 404" "$(code -X DELETE "$U/api/presets/My%20Cup") $(code -X DELETE "$U/api/presets/My%20Cup")"
python3 -c "print('{\"format\":\"acc-manager-preset\",\"formatVersion\":1,\"configs\":{\"event\":{\"track\":\"spa\",\"x\":\"' + 'a'*1024*1024 + '\"}}}')" > .qa/fixtures/large.json
t "B6 a file over 1 MB" "422 the file is too large (limit 1 MB)" "$(imp large.json large) $(jq -r .detail .qa/out.json)"
# How deep Python can go depends on the running process, so this is not left to the Python tests alone.
got=""
for d in 31 900 950 975 1000 100000; do   # configs and event add two levels
  python3 -c "print('{\"format\":\"acc-manager-preset\",\"formatVersion\":1,\"configs\":{\"event\":{\"track\":\"spa\",\"x\":'+'['*$d+']'*$d+'}}}')" > .qa/fixtures/deep.json
  got="$got $(imp deep.json deep) $(code $U/api/presets)"
done
t "B6 deep nesting is refused and never breaks the preset list (R1)" " 422 200 422 200 422 200 422 200 422 200 422 200" "$got"
out() { curl -s -o /dev/null -w '%{http_code}' "$@"; }
t "B7 signed out" "401 401 401" "$(out $U/api/presets/source/export) $(out -F file=@.qa/fixtures/valid.accpreset.json -F name=x $U/api/presets/import) $(out -F file=@.qa/fixtures/valid.accpreset.json -F name=x $U/api/presets/import/check)"
```

### H. Saving asks before replacing (#19)

The server checks are in `test_preset_transfer.py`. This runs the save panel of the real page. `confirm()` is imitated, so check the dialog itself in a browser.

```sh
python3 docs/qa_server.py reset preset_transfer >/dev/null && . .qa/env.sh
node docs/qa_page.js <<'JS'
const panel = () => document.querySelector("#body-presets");
const inputs = () => panel().querySelectorAll("input");
const toasted = () => document.querySelector("#toast").textContent;
const stored = async (file) => (await (await fetch("/api/presets")).json()).presets.find((p) => p.file === file);
const posts = () => requests.filter((r) => r === "POST /api/presets").length;
async function saveAs(name, answer = true, label = "") {
  confirmAnswer = answer;
  confirms.length = 0;
  requests.length = 0;
  document.querySelector("#toast").textContent = "";
  edit(inputs()[0], name); edit(inputs()[1], label);
  button(panel(), "Save Current Race Settings as Preset").click();
  await settle();
}
await open("presets");

await saveAs("日本");
t("H1 a new name saves without a question", [0, 1, "Preset “日本” saved"], [confirms.length, posts(), toasted()]);

await saveAs("中国", false, "China");
t("H2 another name for the same file asks, and names the preset to go", [1, true, true, true],
  [confirms.length, confirms[0]?.includes("“日本”"), confirms[0]?.includes("presets/preset.json"), confirms[0]?.includes("cannot be undone")]);
t("H3 cancel saves nothing, keeps the typed text, shows no toast", [1, "日本", "中国", "China", "", false],
  [posts(), (await stored("preset")).name, inputs()[0].value, inputs()[1].value, toasted(),
    button(panel(), "Save Current Race Settings as Preset").disabled === true]);

await saveAs("中国", true, "China");
t("H4 yes replaces it", [1, 2, "中国", "China", "Preset “中国” replaced", ""],
  [confirms.length, posts(), (await stored("preset")).name, (await stored("preset")).label, toasted(), inputs()[0].value]);

// Saved elsewhere after the page loaded its list.
await fetch("/api/presets", { method: "POST", headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ name: "Spa (Wet)", configs: { event: cfg("event") } }) });
await saveAs("Spa Wet", false);
t("H5 a preset missing from the page's list is asked about, by its name", [1, true, "Spa (Wet)"],
  [confirms.length, confirms[0]?.includes("“Spa (Wet)”"), (await stored("spa-wet")).name]);
await saveAs("Spa Wet");
t("H6 and then says replaced", ["Preset “Spa Wet” replaced", "Spa Wet"], [toasted(), (await stored("spa-wet")).name]);

// Deleted elsewhere after the page loaded its list.
await fetch("/api/presets/spa-wet", { method: "DELETE" });
await saveAs("Spa Wet");
t("H7 nothing to replace: no question, and says saved", [0, "Preset “Spa Wet” saved"], [confirms.length, toasted()]);

// The second request can be refused too.
setCfg("event", { ...cfg("event"), rain: 5 });
confirmAnswer = true;
await saveAs("中国");
const said = dialog();
t("H8 a refused replacement shows the problems and keeps the old preset", [true, true, "China", "中国"],
  [said.includes("Preset not saved"), said.includes("rain: must be a number from 0 to 1"), (await stored("preset")).label, inputs()[0].value]);

// Replaced elsewhere after the page loaded its list, which still says "China".
setCfg("event", { ...cfg("event"), rain: 0 });
await fetch("/api/presets", { method: "POST", headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ name: "中国", label: "Made Elsewhere", overwrite: true, configs: { event: cfg("event") } }) });
await saveAs("中国", false);
t("H9 the question names the preset as it is now", [1, true, false, "Made Elsewhere"],
  [confirms.length, confirms[0]?.includes("“Made Elsewhere”"), confirms[0]?.includes("China"), (await stored("preset")).label]);
const hint = panel().querySelector(".warn").textContent;
t("H10 the hint names the file, says that saving asks, and is no longer than before #19", [true, true, true],
  [hint.includes("“preset”"), /ask/.test(hint), hint.length <= "⚠ A preset named “preset” already exists — saving will replace it".length]);

// The list cannot be read when the question is asked.
const realFetch = fetch;
let refused = 0;
globalThis.fetch = async (to, opts = {}) => {
  if (to === "/api/presets" && !opts.method) { refused++; throw new TypeError("Failed to fetch"); }
  return realFetch(to, opts);
};
await saveAs("中国", false);
const asked = [refused, confirms.length, confirms[0]?.includes("the preset “preset” (presets/preset.json)"), posts(), toasted()];
await saveAs("中国", true, "Again");
globalThis.fetch = realFetch;
t("H11 without the list it asks by file name, and Cancel and OK still work", [1, 1, true, 1, "", "Preset “中国” replaced", "Again"],
  [...asked, toasted(), (await stored("preset")).label]);
JS
```

### D. A slow restart that succeeds (#24)

The fake Docker takes 20 seconds, as a container can that is slow to stop and start.

```sh
python3 docs/qa_server.py reset preset_transfer >/dev/null && . .qa/env.sh
python3 docs/qa_server.py docker slow-ok >/dev/null
began=$SECONDS
answer=$(q -H 'Content-Type: application/json' -d '{"action":"restart"}' $U/api/docker)
t "D1 a restart of 20 seconds is reported as successful" '{"ok":true,"action":"restart"}' "$answer"
t "D2 it was that slow, and one restart was asked for" "yes 1" "$([ $((SECONDS - began)) -ge 19 ] && echo yes) $(grep -c '/restart$' .qa/docker.log)"
python3 docs/qa_server.py docker ok >/dev/null
```

### I. A damaged preset file, and deleting one that is gone (#100, #101)

The cards, Preview and Delete of the real page. `confirm()` is imitated.

```sh
python3 docs/qa_server.py reset preset_transfer >/dev/null && . .qa/env.sh
python3 - <<'PY'
for name, data in [("cut-off", '\ufeff{"name": "cut-off", "configs": {'.encode("utf-16-le")),
                   ("empty", b""), ("list", "\ufeff[]".encode("utf-16-le"))]:
    open(f".qa/data/presets/{name}.json", "wb").write(data)
PY
node docs/qa_page.js <<'JS'
const panel = () => document.querySelector("#body-presets");
const titles = () => panel().querySelectorAll(".preset-card strong").map((s) => s.textContent);
const card = (title) => panel().querySelectorAll(".preset-card").find((c) => c.querySelector("strong").textContent === title);
const toasted = () => { const e = document.querySelector("#toast"); return [e.textContent, e.className]; };
const buttons = (title) => card(title).querySelectorAll("button").map((b) => b.textContent);
async function click(title, text) {
  requests.length = 0;
  document.querySelector("#toast").textContent = "";
  button(card(title), text).click();
  await settle();
}
const GONE = "This preset file is damaged, so it cannot be compared or applied. To remove it from the list, click Delete.";
await open("presets");

for (const name of ["cut-off", "empty", "list"]) {
  const mark = card(name).querySelector(".preset-meta .needs-fixing");
  t(`I1 ${name}: the mark, what to do, and the buttons`,
    ["⚠ this preset file is damaged", "⚠ this preset file is damaged", "Delete the preset, or save it again under the same name.", ["Preview", "Apply", "Delete"]],
    [card(name).querySelector(".preset-meta")?.textContent, mark?.textContent, mark?.getAttribute("title"), buttons(name)]);
  await click(name, "Preview");
  const box = card(name).querySelector(".preview");
  t(`I2 ${name}: Preview says only that the file is damaged, and asks the server nothing`,
    [GONE, GONE, false, "Hide", []],
    [box?.textContent, box?.querySelector(".dialog-warning")?.textContent, box?.textContent.includes("No changes"), buttons(name)[0], [...requests]]);
  await click(name, "Hide");
  t(`I3 ${name}: Hide removes the box`, [true, "Preview"], [card(name).querySelector(".preview") === null, buttons(name)[0]]);
}

const meta = card("Source Preset").querySelector(".preset-meta");
await click("Source Preset", "Preview");
t("I4 an ordinary preset has no such mark and previews as before", [false, true, ["GET /api/config"]],
  [meta.textContent.includes("damaged"), card("Source Preset").querySelector(".preview").textContent.includes("everything else stays as it is."), [...requests]]);

// Removed elsewhere after the page loaded its list.
const others = titles().filter((x) => x !== "Network Only");
await fetch("/api/presets/network-only", { method: "DELETE" });
await click("Network Only", "Delete");
t("I5 deleting a preset that is gone says so", ["“Network Only” no longer exists. It was removed from the list.", "toast err"], toasted());
t("I6 and its card goes, the others stay", [others, ["DELETE /api/presets/network-only", "GET /api/presets"]], [titles(), [...requests]]);

const before = titles();
offline = true;
await click("Source Preset", "Delete");
offline = false;
t("I7 another failure says Delete failed, and the card stays without a reload",
  [["Delete failed: Failed to fetch", "toast err"], before, ["DELETE /api/presets/source"]], [toasted(), titles(), [...requests]]);

await click("empty", "Delete");
t("I8 a damaged preset is deleted as before", [["Preset deleted", "toast ok"], false], [toasted(), titles().includes("empty")]);
JS
```

### J. Preview of a file that does not exist (#104)

One grey line below the name of a section whose live file is missing. A file that holds `{}` or cannot be read is not missing.

```sh
python3 docs/qa_server.py reset preset_transfer >/dev/null && . .qa/env.sh
node docs/qa_page.js <<'JS'
const card = () => document.querySelector("#body-presets").querySelectorAll(".preset-card").find((c) => c.querySelector("strong").textContent === "Source Preset");
const texts = (within, cls) => within.querySelectorAll(cls).map((e) => e.textContent);
async function preview() {
  await open("presets");
  button(card(), "Preview").click();
  await settle();
  return card().querySelector(".preview");
}
// Every grey line about a missing file: what stands above it, its classes, its text, and what follows.
const lines = (box) => box.children.filter((e) => e.textContent.startsWith("The file "))
  .map((e) => { const all = box.children, i = all.indexOf(e); return [all[i - 1].textContent, e.getAttribute("class"), e.textContent, all[i + 1].getAttribute("class")]; });
const line = (section, file) => [sectionLabel(section), "muted", `The file ${file} does not exist. Applying will create it.`, "diff-row"];

setCfg("eventRules", { ...cfg("eventRules"), tyreSetCount: 9 }); // as in the preset, the section would not show
let box = await preview();
const sections = texts(box, ".diff-section");
t("J1 no line while every file exists", [[], true], [lines(box), sections.includes(sectionLabel("eventRules"))]);

removeCfg("eventRules");
box = await preview();
const rows = box.querySelectorAll(".diff-row").length;
t("J2 one line, for the missing file, between the name of its section and its settings", [line("eventRules", "eventRules.json")], lines(box));
t("J3 the rows are tagged new, and the count and the sections stay", [["new", "new"], true, sections],
  [texts(box, ".diff-tag").slice(0, 2), box.textContent.includes(`${rows} changes — everything else stays as it is.`), texts(box, ".diff-section")]);

removeCfg("settings");
removeCfg("bop");
box = await preview();
t("J4 each missing file is named under its own section",
  [line("settings", "settings.json"), line("eventRules", "eventRules.json"), line("bop", "bop.json")].sort(), lines(box).sort());

setCfg("eventRules", {});
setCfg("bop", "not json");
setCfg("settings", {});
box = await preview();
t("J5 none for a file that holds {} or cannot be read", [[], 1], [lines(box), box.querySelectorAll(".dialog-warning").length]);
JS
```

## 4. Browser tests

### M. In a real browser

A script does F18 and F22 in a real browser. They are in [preset_import_export.py](qa_steps/preset_import_export.py); [qa_browser.py](qa_browser.py) says what it needs. Do not repeat them by hand. The script also checks the console after every step. After a failure, run that step alone (`python3 docs/qa_browser.py preset_import_export F18`) and look at `.qa/shots/FAIL-F18.png`.

```sh
python3 docs/qa_server.py reset preset_transfer && python3 docs/qa_browser.py preset_import_export
```

In F18, Preview and Dashboard show the track with other capitals and without `_`, as they do for `red_bull_ring`. Before the Dashboard the script writes `cfg/current/event.txt`, as the game server would.

### By hand

Use the built-in browser at `http://127.0.0.1:8390/#presets`. Run `python3 docs/qa_server.py reset preset_transfer` first, then reload.

**Choosing and dropping files.** The system file picker cannot be driven, so run this once after each page load:

```js
window.qaDoc = (name, label, track = "suzuka") => JSON.stringify({ format: "acc-manager-preset", formatVersion: 1,
  preset: { name, label }, configs: { settings: { carGroup: "GT2" }, event: { track, sessions: [{ sessionType: "Q" }, { sessionType: "R" }] } } });
window.qaTransfer = (...files) => { const d = new DataTransfer(); files.forEach(([n, c]) => d.items.add(new File([c], n))); return d; };
// qaPick(["a.json", text]) acts like choosing a file
window.qaPick = (file) => { const i = document.querySelector("dialog[open] input[type=file]"); i.files = qaTransfer(file).files; i.dispatchEvent(new Event("change", { bubbles: true })); };
// qaDrop(target, ["a.json", text], ...) acts like dropping files; returns true if the browser was stopped from opening them
window.qaDrop = (target, ...files) => { const o = { dataTransfer: qaTransfer(...files), bubbles: true, cancelable: true };
  target.dispatchEvent(new DragEvent("dragenter", o)); target.dispatchEvent(new DragEvent("dragover", o)); return !target.dispatchEvent(new DragEvent("drop", o)); };
// qaClose() closes the dialog and waits until it is gone; opening another one too early gives false results
window.qaClose = async () => { document.querySelector("dialog").close(); while (document.querySelector("dialog")) await new Promise((r) => setTimeout(r, 25)); };
// the innermost element showing the drop zone text
window.qaZone = () => [...document.querySelectorAll("dialog[open] *")].filter((e) => /Drag a preset file here/i.test(e.textContent)).pop();
// qaSlow(ms) delays the check of an import and the import
window.qaSlow = (ms) => { const f = window.fetch; window.fetch = async (u, o) => { if (String(u).includes("/presets/import")) await new Promise((r) => setTimeout(r, ms)); return f(u, o); }; };
"ready"
```

Click and type with the normal browser tools for everything else.

| ID | Do this | Expected |
| --- | --- | --- |
| F1 | Look at the Presets tab | **Import Preset** is in the "Saved presets" header. Every card has **Export** between Preview and Apply, except `unreadable` and Network Only, which have none. (changed) Network Only says "no race settings", and no card has a Network or Server chip. Source Preset has a "Race Options" chip. The tooltip mentions driver names and Steam IDs. |
| F2 | Run the export snippet below, then click **Export** on Source Preset and Cup A/B. Run `await fetch("/api/presets/bop-error", {method: "DELETE"})` and click **Export** on BoP Error. | Source: `source.accpreset.json`, no `SECRET-`, success toast. Cup A/B: `cup-a-b.accpreset.json`. BoP Error: error toast, no download. |
| F3 | Open Import. Use Tab and Shift+Tab, then Esc. | Focus stays in the dialog and Esc closes it. The `<dialog>` is gone from the page. |
| F4 | `qaPick(["league.accpreset (1).json", qaDoc("league-night","League Night")])` | File name shown, both fields prefilled, slug hint shown, Import enabled |
| F5 | Type your own name first, then pick a file | Your name stays; only the empty label is filled |
| F6 | One at a time: pick `["a.txt","x"]`; pick `["big.json","a".repeat(1048577)]`; drop two files on `qaZone()` | Each shows an error **inside the dialog**. The first two clear the selection and disable Import. The third says "Choose one file at a time" and keeps the current selection. |
| F7 | `qaDrop(qaZone(), ["d.json", qaDoc("dropped","Dropped")])`, then `qaDrop(document.body, ["d.json", "{}"])` | The first selects the file. The second returns `true` and changes nothing. After closing the dialog, `qaDrop(document.body, …)` returns `false`. |
| F8 | Pick a file named `source`. Tick **Replace existing preset**, then edit the name and change it back. | Warning shown and Import disabled until ticked. The box is unticked again after the edit. |
| F9 | Pick `["bad.json","hello"]`, enter a name, Import. Then pick a good file. | "Import failed: the file is not valid JSON" in the dialog, with your input kept. The good file leads to the question "Import “…”?". |
| F10 | Import a file up to the question. Press Enter. | (changed by issue #10) The question comes before the preset is saved: "Import “…”?" with the restart warning and the buttons Yes, Apply and Restart; No, Apply Only; Import Only; Cancel. **Cancel** has focus. Enter closes the dialog, the live config is unchanged, `.qa/docker.log` has no new line and there is no new card. |
| F11 | Open the Race Weekend tab, return, import, click **Yes, Apply and Restart** | The buttons are disabled while it works, then the dialog closes with the "is now active" toast. The apply request comes before the restart request. `.qa/docker.log` gains exactly one line. Race Weekend now shows Suzuka without a page reload. |
| F12 | `printf 'not json' > .qa/data/cfg/entrylist.json`. In the dialog, pick a file with an entry list: `d = JSON.parse(qaDoc("p","P")); d.configs.entrylist = {entries: []}; qaPick(["p.json", JSON.stringify(d)])`. Import and click Yes. | (changed by issues #3 and #10) The question warns that Server Admin ticks in the current list *may* be lost, because the live list cannot be read. After Yes: "The preset was imported, but it was not applied. No changes were made. Fix these current settings in their tabs, then apply the preset again. The server was not restarted.", below it "Entry List: entrylist.json is not valid JSON…", and one **Close** button. No new line in `.qa/docker.log`. The other live files are unchanged, and the Race Weekend tab still shows the live track (R4). Run `reset` afterwards. |
| F13 | Set `docker slow`, import, click Yes, press Esc while it is working | (changed by issue #10) Esc does nothing: the dialog stays, with "Applying and restarting…". After 45 seconds the "restart was not confirmed" message appears in it, is still there after 10 seconds and closes with **Close** (R5, Q6). The preset was applied and `.qa/docker.log` gains one line. Repeat with `docker ok`: a success toast. |
| F14 | Set `docker` to `fail`, `missing`, `none`, then `slow`. Import and click Yes each time. | Each time, the "restart was not confirmed" message with a reason and one **Close** button. (changed, Q7) The reasons are "Docker reported an error (HTTP 500): QA: simulated Docker failure", "container “qa-fake-acc-server” not found", "docker socket not found at …" and "no response from Docker within 45 seconds". No web links. The Dashboard shows the same text for `missing`. The config **was** applied. Set `docker ok` afterwards. |
| F15 | Open the dialog and pick a file named `race`. Before importing, run `. .qa/env.sh; imp valid.accpreset.json race`. Then click Import. | (changed by issue #10) The replace warning appears (from the 409 of the check). After ticking it, Import leads to the question. Import Only then replaces the preset. |
| F16 | `qaSlow(4000)`, import, try to click Import again, then press Esc before it finishes | (changed by issue #10) The button says "Checking…" and is disabled. Esc cancels the import: no toast, no message, no new card, and the dialog does not reopen. Reload the page to remove the delay. |
| F17 | Pick a file, change the name, then pick the same file again | The second choice is handled. Also confirm the file input's `value` is empty after a pick. |
| F19 | Import with the name `Night 1/2`, then click Yes | Applies correctly, because the slug is used |
| F20 | With the page open, run `fetch("/logout")`, then click Export. Sign in and repeat with an import. | Both go to the login page |
| F21 | Set the viewport to 375×812 and go through both dialog steps | Everything reachable, dialog scrolls, no sideways scrolling. The buttons are stacked, full width and at least 44 px high, in the order Yes, No, Import Only, Cancel. Reset the viewport afterwards. |
| F23 | Read the console messages after these steps | No errors apart from expected 4xx/5xx responses |
| F24 | (new, Q1) Pick `["mon.json", qaDoc("monday","Monday")]`, then `["fri.json", qaDoc("friday","Friday")]`. Then type the name `mine` and pick the first file again. Then empty the name and pick the second file. Last, pick `["none.json", "{}"]`. | friday / Friday. Then mine / Monday. Then friday / Friday. Then both empty. |
| F25 | (new, Q3) Import a file with an entry list (as in F12), then one without | (changed, N3 and issue #10) The warning depends on `entries`, not on the section: see F30. The first question says that the entry list will be replaced and, because the live list has a Server Admin, that the ticks will be lost. The second says neither. **Cancel** has focus in both. |
| F26 | (new, Q4) On the Cup A/B card, click **Apply** and choose **No, Apply Only**, then click **Delete** | Both succeed, and the card disappears |
| F27 | (new, Q6) Run `qaSlow(3000)`, pick `["bad.json","hello"]`, enter a name, Import, close the dialog before it finishes | (changed by issue #10) Closing cancels the import, so there is no message and no new card |
| F28 | (new, Q8) Pick `["long.json", qaDoc("n".repeat(80), "Long")]`. Look at the save form. | The name is cut to 64 characters and imports. The save fields have `maxlength` 64 and 100, and the text above them says what is not saved. |
| F29 | (new, N1) Run `. .qa/env.sh; python3 -c "open('.qa/data/presets/zz-noname.json','wb').write('\ufeff{\"configs\":{\"event\":{\"track\":\"imola\"}}}'.encode('utf-16-le'))"` and import a preset named `日本`. Reload, then on the zz-noname card click **Apply** and choose **No, Apply Only**, then click **Delete** and accept. | The card is titled `zz-noname`; the question, the toast and the confirm text say “zz-noname”, never "undefined". Apply sets the track to Imola. Delete removes that card only: the 日本 card and `.qa/data/presets/preset.json` stay. |
| F30 | (new, N3) Import `d = JSON.parse(qaDoc("f","F")); d.configs.entrylist = {forceEntryList: 1}` | The question has no entry list warning. With `{entries: []}` it has one (F25). |
| F31 | (new, #100) Run `. .qa/env.sh; printf 'not json' > .qa/data/presets/a-very-long-name-for-a-damaged-preset-file.json`, set the viewport to 375×812 and reload. Look at the damaged cards, then click **Preview** on one. Reset the viewport and remove the file afterwards. | The mark and the Preview text are in the warning colour and wrap inside the card, the buttons stay reachable, and the page does not scroll sideways |
| F32 | (new, #101) Reload, run `await fetch("/api/presets/cup-a-b", {method: "DELETE"})`, then click **Delete** on Cup A/B and accept. | The red toast “Cup A/B” no longer exists. It was removed from the list. is readable while the card goes |

**Export snippet for F2.** It captures the file instead of saving it, so nothing is downloaded. Afterwards read `await qaExports[0].blob.text()`.

```js
window.qaExports = []; const mk = URL.createObjectURL; let last;
URL.createObjectURL = (b) => { last = b; return mk.call(URL, b); };
HTMLAnchorElement.prototype.click = function () { qaExports.push({ name: this.download, blob: last }); };
"ready"
```

Reload the page to undo it. Then do one real Export click to confirm that the browser downloads the file, asking the user first if your rules require it.

## 5. What this plan cannot cover

A person should check these on a real server:

- Restarting the real game container, with someone connected. Docker allows a container about 10 seconds to stop and the app waits 45 for the whole restart; a slower one is reported as "not confirmed" although it may succeed.
- That ACC accepts an imported configuration and starts the right session.
- Dragging a file from Finder or Explorer. The tests above simulate this.
- Safari and Firefox.
- That race rules and assists take effect. The app's help text says they need a join password, which presets never carry.

## 6. Report

Write `.qa/report.md` and summarise it in your reply:

- The commit tested, and whether there were uncommitted changes.
- One line per test ID: PASS, FAIL, or NOT RUN with the reason.
- For each FAIL: the steps, expected and actual results, the response or a screenshot, and the design section.
- The outcome of R1 to R5 and Q1 to Q8.
- A verdict: ready, ready with minor issues, or not ready. Any leaked private value, any restart without a Yes, any preset that changes a server value, and R1 are blockers.
