# Preset import/export: QA test plan

For an AI agent checking an implementation of [preset-import-export-design.md](preset-import-export-design.md) with the changes in [preset-import-export-changes.md](preset-import-export-changes.md). "§" refers to sections of the design and "Change §" to sections of the change document. Where they differ, the change document wins.

Revised on 2026-12-21 after a QA run of commit `7487786`. That commit predates the changes, so it fails the tests marked **new** or **changed**. Revised again the same day after a QA run of `2311b9a`: group G and tests F29 and F30 check the fixes for N1 and N3, which `2311b9a` fails. Those fixes are not in the change document.

## 1. Start and stop the test copy

Run from the repo root:

```sh
python3 docs/qa_server.py start preset_transfer   # http://127.0.0.1:8390, sign in with admin / admin
python3 docs/qa_server.py stop
```

| Command | Use it to |
| --- | --- |
| `restart` | Load backend code changes. Frontend changes only need a page reload. |
| `reset` | Return to freshly seeded data. Do this before each test group. |
| `status` | Show the address, folders and log files |
| `docker ok\|fail\|missing\|slow\|none` | Choose how the fake Docker answers. `slow` makes the app wait 15 seconds. |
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
| `.qa/fixtures/valid*` | Must import. The main one is Suzuka, GT2, "League Night". |
| `.qa/fixtures/hostile*` | Must import with unsafe values removed (`secrets`) or shown as plain text (`html`) |
| `.qa/fixtures/bad*` | Must be rejected with 422 |

## 2. Problems already found in the design

Building section 5 of the first draft in a scratch copy exposed these problems. The design now covers them, so all of these tests should pass. Check them first, because an implementation based on the older draft will fail them.

| ID | Severity | Problem in the first draft | Now required | Test |
| --- | --- | --- | --- | --- |
| R1 | High | A file nested about 970 to 985 levels deep imported with 200, and then `GET /api/presets` returned 500, so the UI showed no presets at all | More than 32 levels is rejected with 422 | C5 |
| R2 | Low | A line break in the export URL (`%0A`) split the activity-log entry in two | Export logs the slug | B5 |
| R3 | Low | Exporting a preset file that holds `[]` returned 500 | 422 | B6 |
| R4 | Medium | If a live file is corrupt, apply fails partway with earlier sections already written, and the message hid that | Since issue #3, every section is checked before any is written: nothing changes, and the message says so and names the file. "Some settings may already have changed" is left for other errors, such as a full disk. | F12 |
| R5 | Medium | Closing the dialog after pressing Yes was not defined | The dialog cannot be left while the work runs, and shows the outcome (issue #10) | F13 |

**Found by the QA run of `7487786`** (Change §2):

| ID | Severity | Problem | Now required | Test |
| --- | --- | --- | --- | --- |
| Q1 | Medium | A second file kept the first file's name | Untouched fields are refilled | F24 |
| Q2 | Medium | Replacing a preset lost its server values | Presets never hold server values; old ones are ignored | E1 to E3, D3 |
| Q3 | Medium | Admin ticks were cleared without a warning | The dialog says so, before anything is written, if the live list has ticks that would be lost (issue #10) | F25 |
| Q4 | Medium | Presets with `/` in the name could not be applied or deleted | They can | F26 |
| Q5 | Low | Values of the wrong type were accepted | 422 | C6 |
| Q6 | Low | Failure messages vanished after 3.5 seconds | They stay in the dialog until it is closed (issue #10) | F13, F14 |
| Q7 | Low | Docker errors were raw library text | Plain wording | F14 |
| Q8 | Low | Names too long to import could be saved | Same limits everywhere | E4, F28 |

**Found by the QA run of `2311b9a`:**

| ID | Severity | Problem | Now required | Test |
| --- | --- | --- | --- | --- |
| N1 | Low | The buttons of a preset file with no name or label acted on `preset.json`, a different preset. Files whose stem is not a slug could not be reached, and the card was titled "undefined". | The buttons use the file name from `GET /api/presets` (`file`, never stored or exported). A card with no name or label shows the file name. | G1 to G3, F29 |
| N3 | Low | The entry list warning appeared for a file with only `forceEntryList` | The import response says `has_entries`; only an `entries` list, even an empty one, gives the warning | G4, F25, F30 |

N2 and N4 (values of the wrong type, corrupt live files) are a separate issue and are not tested here.

## 3. Command-line tests

Run every group with one command. It prints only failures and takes a few seconds, plus the automated tests.

```bash
python3 docs/qa_run.py checks docs/preset-import-export-test-plan.md
```

Add group letters, such as `B C`, to run only those. Groups B to E start from fresh data. To run a block by hand, run it from the repo root after `start`.

### A. Scope and automated tests

```sh
. .qa/env.sh
PY=.venv/bin/python   # in a git worktree, borrow the main checkout's copy
[ -x "$PY" ] || PY="$(dirname "$(git rev-parse --git-common-dir)")/.venv/bin/python"
sums() { [ -d data ] && find data -type f -exec shasum {} + | shasum || echo "no ./data"; }
before=$(sums)
"$PY" test_preset_transfer.py > .qa/unit.log 2>&1; t "A1 automated tests pass" 0 $?
t "A2 tests leave ./data alone" "$before" "$(sums)"
BASE=1e25f60   # the commit the design was written against
t "A3 no new dependencies" "" "$(git diff $BASE -- requirements.txt)"
git diff --stat $BASE; git status --short
```

Then read the diff and confirm:

- **A4** Only these files changed: `app/preset_transfer.py`, `app/preset_store.py`, `app/main.py`, `app/docker_ctl.py`, `app/static/app.js`, `app/static/styles.css`, `test_preset_transfer.py`, `README.md`, `docs/`, and the planning files `CLAUDE.md`, `.gitignore` and `.claude/skills/`. Unrelated later commits are fine.
- **A5** (changed) The code matches the blocks in the change document. Of the existing issues in §10, only names with `/` and the `_error` marker are fixed.
- **A6** Imported text and Docker error text never reach `innerHTML`.
- **A7** The README Presets bullet covers all three points in §9 and says that server values are never part of a preset.
- **A8** `test_preset_transfer.py` covers every row of the §8 table and has the tests in Change §8.

### B. Export

```sh
python3 docs/qa_server.py reset preset_transfer && . .qa/env.sh
q -D .qa/head.txt -o .qa/exp.json $U/api/presets/source/export
t "B1 no private values" 0 "$(grep -c -E 'SECRET-|configuration|udpPort|maxCarSlots|dumpLeaderboards|latencyStrategy' .qa/exp.json)"
t "B1 sections" "assistRules,bop,entrylist,event,eventRules,settings" "$(jq -r '.configs|keys|join(",")' .qa/exp.json)"
t "B1 settings fields" 11 "$(jq '.configs.settings|length' .qa/exp.json)"
t "B1 admin flag" 0 "$(jq '.configs.entrylist.entries[0].isServerAdmin' .qa/exp.json)"
t "B1 Steam ID kept" S76561198000000023 "$(jq -r '.configs.entrylist.entries[0].drivers[0].playerID' .qa/exp.json)"
t "B1 format" "acc-manager-preset 1 source Source Preset" "$(jq -r '"\(.format) \(.formatVersion) \(.preset.name) \(.preset.label)"' .qa/exp.json)"
t "B2 file name" 1 "$(grep -i -c 'content-disposition: attachment; filename="source.accpreset.json"' .qa/head.txt)"
t "B2 not cached" 1 "$(grep -i -c 'cache-control: no-store' .qa/head.txt)"
t "B3 error section left out" "event" "$(q $U/api/presets/bop-error/export | jq -r '.configs|keys|join(",")')"
t "B3 slash in name, by slug" 200 "$(code $U/api/presets/cup-a-b/export)"
t "B4 missing" 404 "$(code $U/api/presets/nope/export)"
t "B4 unreadable" 422 "$(code $U/api/presets/unreadable/export)"
t "B4 nothing portable" 422 "$(code $U/api/presets/network-only/export)"
t "B4 signed out" 401 "$(curl -s -o /dev/null -w '%{http_code}' $U/api/presets/source/export)"
imp valid.accpreset.json "log probe" >/dev/null
n=$(wc -l < .qa/data/log/manager.log)
q -o /dev/null "$U/api/presets/log%0Aprobe/export"
t "B5 one log line per export (R2)" 1 $(( $(wc -l < .qa/data/log/manager.log) - n ))
printf '\357\273\277[]' > .qa/data/presets/array.json   # UTF-8 with BOM
t "B6 preset is not an object (R3)" 422 "$(code $U/api/presets/array/export)"
```

### C. Import

```sh
python3 docs/qa_server.py reset preset_transfer && . .qa/env.sh
before=$(live); i=0
for f in $(cd .qa/fixtures && ls | grep '^bad' ); do
  i=$((i+1)); t "C1 $f" 422 "$(imp $f bad$i)"
  # text, or since issue #3 an object whose message is text and which lists the problems
  t "C1 $f: readable message" string "$(jq -r 'if (.detail|type) == "object" then (.detail.message|type) else (.detail|type) end' .qa/out.json)"
done
t "C1 presets still load" 200 "$(code $U/api/presets)"
t "C1 nothing saved" 5 "$(q $U/api/presets | jq '.presets|length')"
for f in valid.accpreset.json "valid-copy (1).json" valid-UPPERCASE.JSON valid-event-only.accpreset.json valid-no-preset-names.accpreset.json valid-even-length.accpreset.json valid-odd-length.accpreset.json valid-utf8-bom.accpreset.json valid-utf16.accpreset.json; do
  i=$((i+1)); t "C2 $f" 200 "$(imp "$f" good$i)"
  t "C2 $f: content" suzuka "$(q $U/api/presets | jq -r ".presets[]|select(.name==\"good$i\").configs.event.track")"
done
t "C2 hostile-secrets" 200 "$(imp hostile-secrets.accpreset.json hostile)"
saved=$(q $U/api/presets | jq -c '.presets[]|select(.name=="hostile")')
t "C2 private values dropped" 0 "$(printf '%s' "$saved" | grep -c -E 'EVIL-|configuration|6666|maxCarSlots')"
t "C2 admin flag cleared" 0 "$(printf '%s' "$saved" | jq '.configs.entrylist.entries[0].isServerAdmin')"
t "C3 live config untouched by imports" "$before" "$(live)"

t "C4 name exists" 409 "$(imp valid.accpreset.json source)"
t "C4 name exists, other case" 409 "$(imp valid.accpreset.json SOURCE)"
t "C4 not replaced yet" spa "$(q $U/api/presets | jq -r '.presets[]|select(.name=="source").configs.event.track')"
t "C4 overwrite" 200 "$(imp valid.accpreset.json source -F overwrite=true)"
t "C4 reports replaced" true "$(jq .replaced .qa/out.json)"
t "C4 creation date kept" 2026-01-02T03:04:05 "$(q $U/api/presets | jq -r '.presets[]|select(.name=="source").created_at')"
t "C4 blank name" 422 "$(imp valid.accpreset.json '   ')"
t "C4 64 characters" 200 "$(imp valid.accpreset.json "$(printf 'a%.0s' $(seq 64))")"
t "C4 65 characters" 422 "$(imp valid.accpreset.json "$(printf 'a%.0s' $(seq 65))")"
t "C4 label of 101" 422 "$(imp valid.accpreset.json longlabel --form-string "label=$(printf 'a%.0s' $(seq 101))")"
n=$(wc -l < .qa/data/log/manager.log)
t "C4 line break in name" 200 "$(imp valid.accpreset.json 'two
lines')"
t "C4 one log line per import" 1 $(( $(wc -l < .qa/data/log/manager.log) - n ))
t "C4 signed out" 401 "$(curl -s -o /dev/null -w '%{http_code}' -F file=@.qa/fixtures/valid.accpreset.json -F name=x $U/api/presets/import)"

worst=200
for d in 30 31 $(seq 900 5 1000); do   # configs and event add two levels
  python3 -c "print('{\"format\":\"acc-manager-preset\",\"formatVersion\":1,\"configs\":{\"event\":{\"track\":\"spa\",\"x\":'+'['*$d+']'*$d+'}}}')" > .qa/fixtures/deep.json
  r=$(imp deep.json deep -F overwrite=true)
  [ $d = 30 ] && t "C5 32 levels accepted" 200 "$r"
  [ $d = 31 ] && t "C5 33 levels rejected" 422 "$r"
  s=$(code $U/api/presets); [ "$s" = 200 ] || worst="$s at depth $d"
  q -o /dev/null -X DELETE $U/api/presets/deep
done
t "C5 deep nesting never breaks the preset list (R1)" 200 "$worst"

n=$(q $U/api/presets | jq '.presets|length')
typed() { printf '{"format":"acc-manager-preset","formatVersion":1,"configs":%s}' "$1" > .qa/fixtures/typed.json; imp typed.json typed -F overwrite=true; }
for c in '{"settings":{"carGroup":7}}' '{"settings":{"allowAutoDQ":"yes"}}' '{"event":{"track":null}}' \
         '{"event":{"track":{"a":1}}}' '{"event":{"sessions":[{"sessionType":["Q"]}]}}' '{"event":{"sessions":[{"hourOfDay":"10"}]}}' \
         '{"eventRules":{"tyreSetCount":"4"}}' '{"assistRules":{"disableAutosteer":{}}}' '{"entrylist":{"entries":[{"raceNumber":"x"}]}}' \
         '{"entrylist":{"entries":[{"drivers":[{"playerID":7}]}]}}' '{"bop":{"entries":[{"track":5}]}}'; do
  t "C6 wrong type rejected (new, Q5): $c" 422 "$(typed "$c")"
  t "C6 readable message: $c" 1 "$(jq -r .detail .qa/out.json | grep -c 'must be')"
done
t "C6 nothing saved" "$n" "$(q $U/api/presets | jq '.presets|length')"
t "C6 true, false and unknown keys allowed" 200 "$(typed '{"eventRules":{"isRefuellingAllowedInRace":true,"futureKey":[1]}}')"
```

### D. Apply, and existing behaviour

```sh
python3 docs/qa_server.py reset preset_transfer && . .qa/env.sh
q -o .qa/fixtures/roundtrip.json $U/api/presets/source/export
t "D1 import own export" 200 "$(imp roundtrip.json roundtrip)"
t "D1 apply" 200 "$(code -X POST $U/api/presets/roundtrip/apply)"
q $U/api/config > .qa/cfg.json
t "D1 race values changed" "spa GT3" "$(jq -r '"\(.event.track) \(.settings.carGroup)"' .qa/cfg.json)"
t "D1 identity kept" "LIVE-server-name LIVE-join-pw LIVE-admin-pw LIVE-spec-pw LIVE-central-path 17 9500" \
  "$(jq -r '"\(.settings.serverName) \(.settings.password) \(.settings.adminPassword) \(.settings.spectatorPassword) \(.settings.centralEntryListPath) \(.settings.maxCarSlots) \(.configuration.udpPort)"' .qa/cfg.json)"
t "D1 entries replaced, no admin" "1 23 0" "$(jq -r '.entrylist.entries|"\(length) \(.[0].raceNumber) \(.[0].isServerAdmin)"' .qa/cfg.json)"

python3 docs/qa_server.py reset preset_transfer >/dev/null
imp valid-event-only.accpreset.json ev >/dev/null; code -X POST $U/api/presets/ev/apply >/dev/null
q $U/api/config > .qa/cfg.json
t "D2 missing sections left alone" "suzuka GT4 17 1" "$(jq -r '"\(.event.track) \(.settings.carGroup) \(.entrylist.entries[0].raceNumber) \(.entrylist.entries[0].isServerAdmin)"' .qa/cfg.json)"

t "D3 save with overwrite replaces" 200 "$(code -H 'Content-Type: application/json' -d '{"name":"source","overwrite":true,"configs":{"settings":{"password":"gone","carGroup":"GTC"}}}' $U/api/presets)"
t "D3 plain save drops server values (changed, Q2)" '{"carGroup":"GTC"}' "$(q $U/api/presets | jq -c '.presets[]|select(.name=="source").configs.settings')"
t "D3 delete" 200 "$(code -X DELETE $U/api/presets/source)"
t "D3 delete again" 404 "$(code -X DELETE $U/api/presets/source)"
```

### E. Presets hold race settings only (new)

```sh
python3 docs/qa_server.py reset preset_transfer && . .qa/env.sh
save() { code -H 'Content-Type: application/json' -d "$1" $U/api/presets; }
stored() { python3 -c "import sys;print(open('.qa/data/presets/'+sys.argv[1]+'.json','rb').read().decode('utf-16'))" "$1"; }
before=$(live)
q $U/api/config | jq '{name:"snap",label:"",configs:.}' > .qa/snap.json
t "E1 save a snapshot of the live config" 200 "$(save @.qa/snap.json)"
t "E1 no server values on disk" 0 "$(stored snap | grep -c -E 'LIVE-(server|join|admin|spec|central|unknown)|configuration|udpPort|maxCarSlots|dumpLeaderboards|latencyStrategy')"
t "E1 sections" "assistRules,bop,entrylist,event,eventRules,settings" "$(stored snap | jq -r '.configs|keys|join(",")')"
t "E1 admin tick kept" 1 "$(stored snap | jq '.configs.entrylist.entries[0].isServerAdmin')"
t "E1 live config untouched" "$before" "$(live)"
t "E2 network settings only" 422 "$(save '{"name":"net","configs":{"configuration":{"udpPort":1}}}')"

file=$(shasum < .qa/data/presets/source.json)
t "E3 list hides server values of old presets" 0 "$(q $U/api/presets | grep -c -E 'SECRET-(server|join|admin|spec|central|unknown)|udpPort|maxCarSlots')"
t "E3 apply an old preset" 200 "$(code -X POST $U/api/presets/source/apply)"
q $U/api/config > .qa/cfg.json
t "E3 race values applied, admin kept" "spa GT3 1" "$(jq -r '"\(.event.track) \(.settings.carGroup) \(.entrylist.entries[0].isServerAdmin)"' .qa/cfg.json)"
t "E3 server values kept" "LIVE-server-name LIVE-join-pw LIVE-admin-pw LIVE-spec-pw LIVE-central-path 17 9500" \
  "$(jq -r '"\(.settings.serverName) \(.settings.password) \(.settings.adminPassword) \(.settings.spectatorPassword) \(.settings.centralEntryListPath) \(.settings.maxCarSlots) \(.configuration.udpPort)"' .qa/cfg.json)"
t "E3 old file unchanged on disk" "$file" "$(shasum < .qa/data/presets/source.json)"
code -X POST $U/api/presets/bop-error/apply > /dev/null
t "E3 error marker never reaches the live file" null "$(q $U/api/config | jq -c '.bop._error')"
t "E3 network-only applies nothing" '[]' "$(q -X POST $U/api/presets/network-only/apply | jq -c .applied)"

limit() { jq -n --arg n "$1" --arg l "$2" '{name:$n,label:$l,configs:{event:{track:"spa"}}}' > .qa/limit.json; save @.qa/limit.json; }
a() { printf 'a%.0s' $(seq "$1"); }
t "E4 name of 64, label of 100" 200 "$(limit "$(a 64)" "$(a 100)")"
t "E4 name of 65" 422 "$(limit "$(a 65)" "")"
t "E4 label of 101" 422 "$(limit short "$(a 101)")"
n=$(wc -l < .qa/data/log/manager.log)
t "E4 line break in name" 200 "$(save '{"name":"two\nlines","configs":{"event":{"track":"spa"}}}')"
t "E4 one log line per save" 1 $(( $(wc -l < .qa/data/log/manager.log) - n ))
```

### G. Buttons act on the listed file, entry list warning (new, N1 and N3)

```sh
python3 docs/qa_server.py reset preset_transfer && . .qa/env.sh
utf16() { python3 -c "import sys;open('.qa/data/presets/'+sys.argv[1]+'.json','wb').write(('\ufeff'+sys.argv[2]).encode('utf-16-le'))" "$1" "$2"; }
listed() { q $U/api/presets | jq -r --arg f "$1" '.presets[]|select(.file==$f)|"\(.name) \(.label) \(has("_error"))"'; }
utf16 zz-noname '{"configs":{"event":{"track":"imola"}}}'
t "G1 import a name whose slug is preset" 200 "$(imp valid.accpreset.json '日本')"
t "G1 nameless file listed by file name" "null null false" "$(listed zz-noname)"
t "G1 other preset listed" "日本 日本 false" "$(listed preset)"
t "G1 export the nameless file" imola "$(q $U/api/presets/zz-noname/export | jq -r .configs.event.track)"
t "G1 apply the nameless file" 200 "$(code -X POST $U/api/presets/zz-noname/apply)"
t "G1 its values applied" imola "$(q $U/api/config | jq -r .event.track)"
t "G1 delete the nameless file" 200 "$(code -X DELETE $U/api/presets/zz-noname)"
t "G1 the other preset is kept" "日本 日本 false" "$(listed preset)"
t "G1 file field never stored" 0 "$(python3 -c 'import glob;print(sum(open(f,"rb").read().decode("utf-16-le","replace").count(chr(34)+"file"+chr(34)) for f in glob.glob(".qa/data/presets/*.json")))')"
t "G1 file field never exported" null "$(q $U/api/presets/source/export | jq -c '.preset.file, .file' | sort -u)"

utf16 'My Cup' '{"name":"My Cup","configs":{"event":{"track":"spa"}}}'
t "G2 stem that is not a slug: export" 200 "$(code "$U/api/presets/My%20Cup/export")"
t "G2 apply" 200 "$(code -X POST "$U/api/presets/My%20Cup/apply")"
t "G2 delete" 200 "$(code -X DELETE "$U/api/presets/My%20Cup")"
t "G2 file gone" 0 "$(ls .qa/data/presets | grep -c 'My Cup')"

utf16 empty-array '[]'
t "G3 [] listed by file name" "empty-array empty-array true" "$(listed empty-array)"
python3 docs/qa_server.py reset preset_transfer >/dev/null; utf16 empty-array '[]'; before=$(live)
t "G3 apply [] refused" 422 "$(code -X POST $U/api/presets/empty-array/apply)"
t "G3 apply unreadable refused" 422 "$(code -X POST $U/api/presets/unreadable/apply)"
t "G3 live config untouched" "$before" "$(live)"
t "G3 delete []" 200 "$(code -X DELETE $U/api/presets/empty-array)"

ent() { printf '{"format":"acc-manager-preset","formatVersion":1,"configs":%s}' "$1" > .qa/fixtures/ent.json; imp ent.json ent -F overwrite=true >/dev/null; jq -r .has_entries .qa/out.json; }
t "G4 entries" true "$(ent '{"entrylist":{"entries":[{"raceNumber":5,"drivers":[]}]}}')"
t "G4 empty entries" true "$(ent '{"entrylist":{"entries":[]}}')"
t "G4 forceEntryList only" false "$(ent '{"entrylist":{"forceEntryList":1}}')"
t "G4 no entry list" false "$(ent '{"event":{"track":"spa"}}')"
```

### H. Saving asks before replacing (#19)

The server checks are in `test_preset_transfer.py` (A1). This runs the save panel of the real page. `confirm()` is imitated, so check the dialog itself in a browser.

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
  button(panel(), "💾 Save Current Race Settings as Preset").click();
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
    button(panel(), "💾 Save Current Race Settings as Preset").disabled === true]);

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

## 4. Browser tests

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
| F13 | Set `docker slow`, import, click Yes, press Esc while it is working | (changed by issue #10) Esc does nothing: the dialog stays, with "Applying and restarting…". After 15 seconds the "restart was not confirmed" message appears in it, is still there after 10 seconds and closes with **Close** (R5, Q6). The preset was applied and `.qa/docker.log` gains one line. Repeat with `docker ok`: a success toast. |
| F14 | Set `docker` to `fail`, `missing`, `none`, then `slow`. Import and click Yes each time. | Each time, the "restart was not confirmed" message with a reason and one **Close** button. (changed, Q7) The reasons are "Docker reported an error (HTTP 500): QA: simulated Docker failure", "container “qa-fake-acc-server” not found", "docker socket not found at …" and "no response from Docker within 15 seconds". No web links. The Dashboard shows the same text for `missing`. The config **was** applied. Set `docker ok` afterwards. |
| F15 | Open the dialog and pick a file named `race`. Before importing, run `. .qa/env.sh; imp valid.accpreset.json race`. Then click Import. | (changed by issue #10) The replace warning appears (from the 409 of the check). After ticking it, Import leads to the question. Import Only then replaces the preset. |
| F16 | `qaSlow(4000)`, import, try to click Import again, then press Esc before it finishes | (changed by issue #10) The button says "Checking…" and is disabled. Esc cancels the import: no toast, no message, no new card, and the dialog does not reopen. Reload the page to remove the delay. |
| F17 | Pick a file, change the name, then pick the same file again | The second choice is handled. Also confirm the file input's `value` is empty after a pick. |
| F18 | Import `qaDoc('<img src=x onerror="window.__xss=1">','<img src=x onerror="window.__xss=1">','<img src=x onerror="window.__xss=1">')`. Go through the question, Import Only, Preview, Apply and Yes, Race Weekend and Dashboard. | The text is shown literally and `window.__xss` stays `undefined` |
| F19 | Import with the name `Night 1/2`, then click Yes | Applies correctly, because the slug is used |
| F20 | With the page open, run `fetch("/logout")`, then click Export. Sign in and repeat with an import. | Both go to the login page |
| F21 | Set the viewport to 375×812 and go through both dialog steps | Everything reachable, dialog scrolls, no sideways scrolling. The buttons are stacked, full width and at least 44 px high, in the order Yes, No, Import Only, Cancel. Reset the viewport afterwards. |
| F22 | Save, preview, apply (choose **No, Apply Only**) and delete a preset with the existing buttons. Delete all presets and look again. | Works as before. **Import Preset** is still shown when the list is empty. |
| F23 | Read the console messages | No errors apart from expected 4xx/5xx responses |
| F24 | (new, Q1) Pick `["mon.json", qaDoc("monday","Monday")]`, then `["fri.json", qaDoc("friday","Friday")]`. Then type the name `mine` and pick the first file again. Then empty the name and pick the second file. Last, pick `["none.json", "{}"]`. | friday / Friday. Then mine / Monday. Then friday / Friday. Then both empty. |
| F25 | (new, Q3) Import a file with an entry list (as in F12), then one without | (changed, N3 and issue #10) The warning depends on `entries`, not on the section: see F30. The first question says that the entry list will be replaced and, because the live list has a Server Admin, that the ticks will be lost. The second says neither. **Cancel** has focus in both. |
| F26 | (new, Q4) On the Cup A/B card, click **Apply** and choose **No, Apply Only**, then click **Delete** | Both succeed, and the card disappears |
| F27 | (new, Q6) Run `qaSlow(3000)`, pick `["bad.json","hello"]`, enter a name, Import, close the dialog before it finishes | (changed by issue #10) Closing cancels the import, so there is no message and no new card |
| F28 | (new, Q8) Pick `["long.json", qaDoc("n".repeat(80), "Long")]`. Look at the save form. | The name is cut to 64 characters and imports. The save fields have `maxlength` 64 and 100, and the text above them says what is not saved. |
| F29 | (new, N1) Run `. .qa/env.sh; python3 -c "open('.qa/data/presets/zz-noname.json','wb').write('\ufeff{\"configs\":{\"event\":{\"track\":\"imola\"}}}'.encode('utf-16-le'))"` and import a preset named `日本`. Reload, then on the zz-noname card click **Apply** and choose **No, Apply Only**, then click **Delete** and accept. | The card is titled `zz-noname`; the question, the toast and the confirm text say “zz-noname”, never "undefined". Apply sets the track to Imola. Delete removes that card only: the 日本 card and `.qa/data/presets/preset.json` stay. |
| F30 | (new, N3) Import `d = JSON.parse(qaDoc("f","F")); d.configs.entrylist = {forceEntryList: 1}` | The question has no entry list warning. With `{entries: []}` it has one (F25). |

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

- Restarting the real game container, with someone connected. Docker allows a container about 10 seconds to stop and the app waits 15, so a slow but successful restart may be reported as "not confirmed".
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
