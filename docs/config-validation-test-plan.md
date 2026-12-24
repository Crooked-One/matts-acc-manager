# Config value checks and unreadable live files: QA test plan

For an AI agent checking an implementation of [config-validation-design.md](config-validation-design.md). "§" refers to its sections.

## 1. Start and stop the test copy

```bash
python3 docs/qa_server.py start config_validation    # http://127.0.0.1:8390, sign in with admin / admin
python3 docs/qa_server.py stop
```

`restart` loads backend changes. `reset config_validation` restores the test data. Set `QA_PORT` if 8390 is in use.

- Use `127.0.0.1`, not `localhost`, which shares its login cookie with the dev server.
- Report problems; do not fix them. Do not edit app code or `./data`. Do not run `test_auth_flow.py`.
- One agent per checkout at a time. Run `stop` when finished.

**Test data:** the base live config (Monza, values starting `LIVE-`) and preset `source`, plus:

| Preset | Contents |
| --- | --- |
| `with-bop` | Valid: Spa weekend and one BoP entry |
| `race-only` | Stored before the fix: a weekend with only a race |
| `bad-types` | Stored before the fix: `track` is 5, `disableAutosteer` is "yes" |

## 2. Check first

- **Nothing written on refusal.** Every refused request must leave `cfg/` byte for byte as it was and make no backup. Apply is the riskiest: it used to write some sections before failing.
- **Forms still save.** Reading a section and saving it back unchanged must succeed for all seven sections (B1). A false alarm here blocks every user.
- **Required settings stay out of presets.** A preset holding only `event.track` must still save and apply. Required settings apply only to whole files.
- **Nesting.** The prototype first accepted values nested 33 to 900 levels deep, which then exported but would not import. They must now be refused on save (B5).
- **Problem list format.** Value problems come back as an object `detail`. Other errors keep plain text. The page must show both.

## 3. Command-line tests

```bash
python3 docs/qa_run.py checks docs/config-validation-test-plan.md
```

Then the Python tests and every plan, side by side. All must pass:

```bash
python3 docs/qa_run.py all
```

What is accepted, refused and written, for every setting and on every path, is covered by `test_config_rules.py`.

### B. The running server, and files damaged on disk

```sh
python3 docs/qa_server.py reset config_validation && . .qa/env.sh
put() { q -o .qa/out.json -w '%{http_code}' -X PUT -H 'Content-Type: application/json' --data-binary "{\"data\":$2}" "$U/api/config/$1"; }
js() { python3 -c "import json; d=json.load(open('.qa/out.json')); print($1)"; }
corrupt() { python3 -c "import sys,pathlib; pathlib.Path('.qa/data/cfg/'+sys.argv[1]+'.json').write_bytes(('\ufeff'+sys.argv[2]).encode('utf-16-le'))" "$1" "$2"; }
nb() { ls .qa/data/cfg-backups 2>/dev/null | wc -l | tr -d ' '; }
before=$(live); codes=""
for s in configuration settings event eventRules assistRules entrylist bop; do
  codes="$codes $(put $s "$(q "$U/api/config/$s")")"
done
t "B1 every section saves back unchanged" " 200 200 200 200 200 200 200 $before" "$codes $(live)"
b0=$(nb)
t "B2 a refused save names every problem" "422 udpPort|tcpPort|maxConnections" "$(put configuration '{"udpPort":true}') $(js "'|'.join(p['setting'] for p in d['detail']['problems'])")"
t "B2 nothing written, no backup" "$before $b0" "$(live) $(nb)"
corrupt bop '{"entries": [
  {"track": "spa" "carModel": 3}
]}'
before=$(live)
t "B3 an unreadable file is offered for repair" "422 2 19" "$(q -o .qa/out.json -w '%{http_code}' $U/api/config/bop) $(js "f\"{d['detail']['unreadable']['line']} {d['detail']['unreadable']['column']}\"")"
t "B3 an apply that touches it writes nothing" "422 $before $b0" "$(code -X POST $U/api/presets/with-bop/apply) $(live) $(nb)"
t "B3 repaired by a save, with a backup of the broken file" "200 200 1" "$(put bop '{"entries":[]}') $(code $U/api/config/bop) $(ls .qa/data/cfg-backups | grep -c '^bop\.' | awk -v b="$(($(nb) - b0))" '{ print b }')"
printf '{"entries": [], "x": "Zo\303\253"}' > .qa/data/cfg/bop.json
t "B4 a UTF-8 file from a text editor" "Zoë" "$(q $U/api/config/bop | python3 -c "import json,sys; print(json.load(sys.stdin)['x'])")"
# How deep Python can go depends on the running process, so this is not left to the Python tests alone.
for n in 32 900 975 5000; do
  t "B5 $n levels refused" 422 "$(put bop "$(python3 -c "n=$n-1; print('{\"entries\":[],\"x\":' + '['*n + ']'*n + '}')")")"
done
t "B5 lists still load" "200 200 200" "$(code $U/api/presets) $(code $U/api/config) $(code $U/api/live)"
```

### C. The on/off settings of Race Rules are written as true or false

The game server needs `true` and `false` for the five `is…` settings of `eventRules.json` and reads `1` as off. The other files use `1` and `0`. A check compares the JSON type, so `1` and `true` differ.

```sh
python3 docs/qa_server.py reset config_validation && . .qa/env.sh
node docs/qa_page.js <<'JS'
const KEYS = ["isRefuellingAllowedInRace", "isRefuellingTimeFixed", "isMandatoryPitstopRefuellingRequired", "isMandatoryPitstopTyreChangeRequired", "isMandatoryPitstopSwapDriverRequired"];
const written = () => KEYS.map((k) => cfg("eventRules")[k]);
setCfg("eventRules", { ...cfg("eventRules"), ...Object.fromEntries(KEYS.map((k, i) => [k, i % 2 ? 0 : 1])) });
const before = cfg("eventRules"), body = await open("eventRules");
const warning = () => body.querySelector(".repair-warning")?.textContent ?? "";
t("C1 the warning names each setting that holds 1, and no other", [true, false, true, false, true],
  KEYS.map((k) => warning().includes(`${k}: is 1, which the server reads as off. Saving this tab turns it on, unless you turn it off first`)));
await save("eventRules");
t("C2 saved without changes: true and false, no dialog", [[true, false, true, false, true], ""], [written(), dialog()]);
t("C2 nothing else changed", KEYS.length, diff(before, cfg("eventRules")).length);
t("C2 the warning is gone", "", warning());

button(body, "Advanced JSON").click();
edit(body.querySelector("textarea"), JSON.stringify({ ...cfg("eventRules"), isRefuellingTimeFixed: 1 }));
await save("eventRules");
t("C3 a typed 1 is written as true", [true, ""], [cfg("eventRules").isRefuellingTimeFixed, dialog()]);
t("C3 the tab is loaded again and shows true", [true, true],
  [JSON.parse(body.querySelector("textarea").value).isRefuellingTimeFixed, body.querySelector('[data-key="isRefuellingTimeFixed"]').checked]);

const server = await open("settings");
edit(server.querySelector('[data-key="maxCarSlots"]'), "12");
const box = server.querySelector('[data-key="isRaceLocked"]');
box.checked = true; box.dispatchEvent({ type: "input", bubbles: true });
const state = await save("settings");
t("C4 Server still writes 1 and 0, and is not loaded again", ["saved ✓", 1, 0], [state, cfg("settings").isRaceLocked, cfg("settings").dumpEntryList]);

// The server also removes the old name of Lock Preparation Phase, and the tab loads the file again.
button(server, "Advanced JSON").click();
edit(server.querySelector("textarea"), JSON.stringify({ ...cfg("settings"), isPrePhaseLocked: 1 }));
await save("settings");
t("C5 the old name is neither in the file nor in the tab", [false, false],
  [cfg("settings"), JSON.parse(server.querySelector("textarea").value)].map((v) => "isPrePhaseLocked" in v));
t("C5 the next save asks nothing and stays", ["saved ✓", ""], [await save("settings"), dialog()]);
JS
```

## 4. Browser tests

Only what the command line cannot show. Run `reset config_validation` first, sign in, and keep the Browser pane visible.

| ID | Do this | Expected |
| --- | --- | --- |
| F1 | Network tab, Advanced JSON, replace the text with `{"udpPort": true, "tcpPort": "x"}`, Save | A dialog titled "Not saved" lists "Network — udpPort: must be a whole number from 1 to 65535" and the tcpPort line, with the footer "Your text is still in the editor." Close has focus. Escape closes it. The editor still holds the typed text, the state says "⚠ not saved", and reloading the tab shows the old values. |
| F2 | In Advanced JSON, type `{"udpPort": 9201,,}` and Save | Toast "Invalid JSON…". In Chrome the line holding `,,` is selected. No request is sent. |
| F3 | Write `{"entries": [\n  {"track": "spa" "carModel": 3}\n]}` to `cfg/bop.json` (as `corrupt` in group B does), open Balance of Performance | A warning that stays visible: "bop.json is not valid JSON: Expecting ',' delimiter (line 2, column 19). Fix the text below and save…". Advanced JSON is open with the file's text, line 2 is selected and in view, and Form is disabled. |
| F4 | Continue F3: add the missing comma, Save | Saved. The tab reloads into the normal BoP form with one Spa row. |
| F5 | Corrupt `bop.json` again, Presets tab, save a preset named `n4` | Dialog "Preset not saved" lists "Balance of Performance: bop.json is not valid JSON…" with the footer "Open the tabs named to fix them." The name field keeps `n4`. No card `n4` appears. |
| F6 | Same state, Apply on `With BoP`, choose "No, Apply Only" | Dialog "Preset not applied" says "No changes were made…" and lists the bop problem. Race Weekend still shows Monza. |
| F7 | `reset`, Apply on `Race Only` and choose "No, Apply Only", then Export on it | Both end in a dialog that names "Race Weekend — sessions". The card still offers Preview and Delete. |
| F8 | Import a file whose `configs` is `{"event": {"track": 7, "metaData": 5}}`, then choose another file | The import dialog stays open, with its error line and a list of both problems under it. Choosing another file clears both. (A shape error such as `"sessions": "Q"` is found by the import's own structure check first and stays one line of text.) |
| F9 | Save the Balance of Performance form with 200 rows whose track was set to `1` through Advanced JSON | The list scrolls inside the dialog and ends with "…and 150 more". |
| F10 | Repeat F1 at 375 px wide | The dialog fits the screen, long lines wrap, Close is reachable. |
| F11 | Save each tab's form without changes, once each | "saved" every time, with no dialog and no question. |
| F12 | Network tab, Advanced JSON, delete the `lanDiscovery` and `maxConnections` lines, Save | A question names both settings and asks "Save anyway?". Cancel: nothing is sent and the text stays. OK: the "Not saved" dialog lists "Network — maxConnections: is missing…". Put `maxConnections` back and Save again: the question names only `lanDiscovery`; OK saves. |
| F13 | `reset`, then set `ambientTemp` to `"hot"` in `cfg/event.json`, open Race Weekend | A warning above the form lists "Race Weekend — ambientTemp: must be a number". The form works. After fixing the temperature in the form and saving, the tab reloads without the warning. |
| F14 | `reset`, Presets tab | The cards `Race Only` and `Bad Types` say "⚠ needs fixing (1 problem)" and "(2 problems)"; the other cards do not. |
| F15 | Corrupt `bop.json`, Preview on `With BoP` | The BoP part says the current file cannot be read and that applying will be refused. The Race Weekend part still lists its changes. |
| F16 | Corrupt `bop.json`, import an export of `With BoP` and choose "Yes, Apply and Restart" | The dialog says the preset was imported but not applied, no changes were made and the server was not restarted, and lists the bop problem. Race Weekend still shows Monza. |
| F17 | In F7's dialog | The race-only message explains that the server does not start without a practice or qualifying session and says to add one. |

To select a file for F8 without a file picker, copy the `js` block for choosing files from section 4 of [preset-import-export-test-plan.md](preset-import-export-test-plan.md).

## 5. What this plan cannot cover

- Whether the real game server accepts every config that passes. The rules come from the Kunos handbook and the app's forms, not from running ACC.
- Safari and Firefox: F2's line selection depends on the browser's error message, and only Chrome is tested here.
- A disk that refuses a file in the middle of an apply. [safe-config-writes-test-plan.md](safe-config-writes-test-plan.md) covers it.
- Whether the real game server reads UTF-8 files. The app reads them (B4) and always writes UTF-16LE with a BOM when it saves.
- Whether the required settings (§2) are exactly what the real server needs. They are the minimum the user agreed on.

## 6. Report

Write `.qa/report.md` and summarise it in your reply: the commit tested, PASS / FAIL / NOT RUN per ID, steps and evidence for each failure, and a verdict. Blockers are any refused request that changes `cfg/`, any failure in B1 or F11, and a value problem shown as "[object Object]".
