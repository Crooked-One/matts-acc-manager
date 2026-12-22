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
| `track-only` | Valid: only `event.track` = suzuka |
| `race-only` | Stored before the fix: a weekend with only a race |
| `bad-types` | Stored before the fix: `track` is 5, `disableAutosteer` is "yes" |

## 2. Check first

- **Nothing written on refusal.** Every refused request must leave `cfg/` byte for byte as it was and make no backup. Apply is the riskiest: it used to write some sections before failing.
- **Forms still save.** Reading a section and saving it back unchanged must succeed for all seven sections (B2). A false alarm here blocks every user.
- **Required settings stay out of presets.** A preset holding only `event.track` must still save and apply (D4, D15). Required settings apply only to whole files.
- **Nesting.** The prototype first accepted values nested 33 to 900 levels deep, which then exported but would not import. They must now be refused on save (E2).
- **Problem list format.** Value problems come back as an object `detail`. Other errors keep plain text. The page must show both.

## 3. Command-line tests

```bash
python3 docs/qa_run.py checks docs/config-validation-test-plan.md
```

### A. Scope and automated tests

```sh
. .qa/env.sh
PY=$(cat .qa/python 2>/dev/null || echo .venv/bin/python)
[ -x "$PY" ] || PY="$(dirname "$(git rev-parse --git-common-dir)")/.venv/bin/python"
"$PY" test_config_rules.py > .qa/unit-rules.log 2>&1; t "A1 test_config_rules.py passes" 0 $?
"$PY" test_preset_transfer.py > .qa/unit-transfer.log 2>&1; t "A2 test_preset_transfer.py passes" 0 $?
t "A3 check_types is gone" "" "$(grep -rn 'check_types\|TEXT_KEYS\|NUMBER_KEYS' app || true)"
t "A4 one place for the rules" "1" "$(grep -rln '^ROWS' app | wc -l | tr -d ' ')"
```

Read the diff: only `app/config_rules.py` (new), `config_store.py`, `preset_transfer.py`, `preset_store.py`, `main.py`, `static/app.js`, `static/styles.css`, the two test files and the README change. No change to `requirements.txt` and no version bump.

### B. Saving a config tab

```sh
python3 docs/qa_server.py reset config_validation && . .qa/env.sh
put() { q -o .qa/out.json -w '%{http_code}' -X PUT -H 'Content-Type: application/json' --data-binary "{\"data\":$2}" "$U/api/config/$1"; }
js() { python3 -c "import json; d=json.load(open('.qa/out.json')); print($1)"; }
settings() { js "'|'.join(p['setting'] for p in d['detail']['problems'])"; }
nb() { ls .qa/data/cfg-backups 2>/dev/null | wc -l | tr -d ' '; }
before=$(live); b0=$(nb)
t "B1a entrylist raceNumber text" "422" "$(put entrylist '{"entries":[{"raceNumber":"23","drivers":[]}]}')"
t "B1a names it" "Entry 1 › raceNumber" "$(settings)"
t "B1b settings" "422" "$(put settings '{"serverName":"x","carGroup":7,"maxCarSlots":"lots"}')"
t "B1b lists both" "carGroup|maxCarSlots" "$(settings)"
t "B1b count" "2" "$(js "d['detail']['count']")"
t "B1c event null track, text sessions" "422" "$(put event '{"track":null,"sessions":"Q"}')"
t "B1c lists both" "track|sessions" "$(settings)"
t "B1d race-only weekend" "422" "$(put event '{"track":"spa","sessions":[{"sessionType":"R"}]}')"
t "B1e port true" "422" "$(put configuration '{"udpPort":true}')"
t "B1e message" "must be a whole number from 1 to 65535" "$(js "d['detail']['problems'][0]['message']")"
t "B1f bop null entry" "422" "$(put bop '{"entries":[null]}')"
t "B1f section named" "bop" "$(js "d['detail']['problems'][0]['section']")"
t "B1 message says nothing saved" "True" "$(js "d['detail']['message'].startswith('Nothing was saved')")"
t "B1 live config untouched" "$before" "$(live)"
t "B1 no backups made" "$b0" "$(nb)"
for s in configuration settings event eventRules assistRules entrylist bop; do
  q "$U/api/config/$s" > .qa/sec.json
  t "B2 $s saves back unchanged" 200 "$(put $s "$(cat .qa/sec.json)")"
done
t "B2 content unchanged" "$before" "$(live)"
t "B3 unknown key with anything" 200 "$(put bop '{"entries":[],"futureKey":{"a":[null,true,"x"]}}')"
t "B3 track not in the app list" 200 "$(put event '{"track":"some_new_track","sessions":[{"sessionType":"P"}]}')"
t "B4 flags accept true/false" 200 "$(put eventRules '{"isRefuellingAllowedInRace":true,"isRefuellingTimeFixed":false,"tyreSetCount":50}')"
t "B4 flag 2 refused" 422 "$(put assistRules '{"disableAutosteer":2}')"
t "B4 number true refused" 422 "$(put assistRules '{"stabilityControlLevelMax":true}')"
t "B5 session type X" 422 "$(put event '{"track":"spa","sessions":[{"sessionType":"X"},{"sessionType":"Q"}]}')"
t "B5 names it" "Session 1 › sessionType" "$(settings)"
t "B6 server name blank" 422 "$(put settings '{"serverName":"  "}')"
t "B7 not an object" 422 "$(put bop '[1,2]')"
t "B1d race-only message says why" "True" "$(put event '{"track":"spa","sessions":[{"sessionType":"R"}]}' >/dev/null; js "'practice or qualifying' in d['detail']['problems'][0]['message']")"
python3 docs/qa_server.py reset config_validation >/dev/null; . .qa/env.sh; before=$(live)
t "B8 partial Network save" 422 "$(put configuration '{"udpPort":9300}')"
t "B8 lists what is missing" "tcpPort|maxConnections" "$(settings)"
t "B8 message" "True" "$(js "d['detail']['problems'][0]['message'].startswith('is missing')")"
t "B8 Server without serverName" "serverName" "$(put settings '{"carGroup":"GT3"}' >/dev/null; settings)"
t "B8 Race Weekend without track" "track" "$(put event '{"sessions":[{"sessionType":"P"}]}' >/dev/null; settings)"
t "B8 no sessions" "sessions" "$(put event '{"track":"spa","sessions":[]}' >/dev/null; settings)"
t "B8 nothing written" "$before" "$(live)"
for s in eventRules assistRules entrylist bop; do t "B9 $s has no required settings" 200 "$(put $s '{}')"; done
```

### C. Unreadable live files

```sh
python3 docs/qa_server.py reset config_validation && . .qa/env.sh
js() { python3 -c "import json; d=json.load(open('.qa/out.json')); print($1)"; }
corrupt() { python3 -c "import sys,pathlib; pathlib.Path('.qa/data/cfg/'+sys.argv[1]+'.json').write_bytes(('\ufeff'+sys.argv[2]).encode('utf-16-le'))" "$1" "$2"; }
corrupt bop '{"entries": [
  {"track": "spa" "carModel": 3}
]}'
t "C1 GET unreadable" 422 "$(q -o .qa/out.json -w '%{http_code}' $U/api/config/bop)"
t "C1 line" 2 "$(js "d['detail']['unreadable']['line']")"
t "C1 column" 19 "$(js "d['detail']['unreadable']['column']")"
t "C1 text without BOM" "True" "$(js "d['detail']['unreadable']['text'].startswith('{\"entries\"')")"
t "C1 message names the file" "True" "$(js "'bop.json is not valid JSON' in d['detail']['message']")"
q $U/api/config > .qa/out.json
t "C2 all-configs marker" "True" "$(js "'bop.json is not valid JSON' in d['bop']['_error']")"
t "C2 other sections still read" "monza" "$(js "d['event']['track']")"
t "C3 repair by saving" 200 "$(q -o /dev/null -w '%{http_code}' -X PUT -H 'Content-Type: application/json' -d '{"data":{"entries":[]}}' $U/api/config/bop)"
t "C3 readable again" 200 "$(code $U/api/config/bop)"
t "C3 backup kept of the broken file" "1" "$(ls .qa/data/cfg-backups | grep -c '^bop\.')"
raw() { python3 -c "import sys,pathlib; pathlib.Path('.qa/data/cfg/bop.json').write_bytes(eval(sys.argv[1]))" "$1"; }
T='{\n  "entries": [{"track": "spa", "carModel": 3}]\n}'
raw "b'$T'";                       t "C4 UTF-8 without BOM, even length" 200 "$(code $U/api/config/bop)"
raw "b'$T '";                      t "C4 UTF-8 without BOM, odd length" 200 "$(code $U/api/config/bop)"
raw "b'\xef\xbb\xbf$T'";           t "C4 UTF-8 with BOM" 200 "$(code $U/api/config/bop)"
raw "'$T'.encode('utf-16-le')";    t "C4 UTF-16LE without BOM" 200 "$(code $U/api/config/bop)"
raw "'{\"entries\": [], \"x\": \"Zoë\"}'.encode()"
t "C4 non-ASCII UTF-8 kept" "Zoë" "$(q $U/api/config/bop | python3 -c "import json,sys; print(json.load(sys.stdin)['x'])")"
q -o .qa/out.json $U/api/config/event/problems
t "C5 problems of a clean file" "0" "$(js "d['count']")"
python3 - <<'EOF'
import json, pathlib
p = pathlib.Path(".qa/data/cfg/event.json")
d = json.loads(p.read_bytes().decode("utf-16-le").lstrip("\ufeff")); d["ambientTemp"] = "hot"; del d["track"]
p.write_bytes(("\ufeff" + json.dumps(d)).encode("utf-16-le"))
EOF
q -o .qa/out.json $U/api/config/event/problems
t "C5 problems of a hand-edited file" "ambientTemp|track" "$(js "'|'.join(p['setting'] for p in d['problems'])")"
t "C5 the file still loads" 200 "$(code $U/api/config/event)"
raw "b'not json'"; q -o .qa/out.json $U/api/config/bop/problems
t "C5 unreadable file is one problem" "True" "$(js "'bop.json is not valid JSON' in d['problems'][0]['message']")"
t "C5 unknown section" 400 "$(code $U/api/config/nope/problems)"
```

### D. Presets

```sh
python3 docs/qa_server.py reset config_validation && . .qa/env.sh
js() { python3 -c "import json; d=json.load(open('.qa/out.json')); print($1)"; }
corrupt() { python3 -c "import sys,pathlib; pathlib.Path('.qa/data/cfg/'+sys.argv[1]+'.json').write_bytes(('\ufeff'+sys.argv[2]).encode('utf-16-le'))" "$1" "$2"; }
nb() { ls .qa/data/cfg-backups 2>/dev/null | wc -l | tr -d ' '; }
savep() { q $U/api/config > .qa/all.json; python3 -c "import json,sys; print(json.dumps({'name': sys.argv[1], 'configs': json.load(open('.qa/all.json'))}))" "$1" > .qa/body.json
          q -o .qa/out.json -w '%{http_code}' -X POST -H 'Content-Type: application/json' --data-binary @.qa/body.json $U/api/presets; }
apply() { q -o .qa/out.json -w '%{http_code}' -X POST "$U/api/presets/$1/apply"; }
t "D1 save from a good live config" 200 "$(savep fine)"
corrupt bop 'not json'
t "D2 save with unreadable bop" 422 "$(savep n4)"
t "D2 section named" "bop" "$(js "d['detail']['problems'][0]['section']")"
t "D2 no preset file" "no" "$([ -e .qa/data/presets/n4.json ] && echo yes || echo no)"
before=$(live); b0=$(nb)
t "D3 apply touching unreadable bop" 422 "$(apply with-bop)"
t "D3 says no changes" "True" "$(js "d['detail']['message'].startswith('No changes were made')")"
t "D3 nothing written (event comes first)" "$before" "$(live)"
t "D3 no backups" "$b0" "$(nb)"
t "D4 apply not touching bop still works" 200 "$(apply track-only)"
corrupt bop '[1, 2]'; before=$(live)
t "D5 bop is a list" 422 "$(apply with-bop)"
t "D5 message" "must be a JSON object" "$(js "d['detail']['problems'][0]['message']")"
t "D5 nothing written" "$before" "$(live)"
python3 docs/qa_server.py reset config_validation >/dev/null
corrupt configuration 'not json'
t "D6 corrupt configuration does not block saving a preset" 200 "$(savep fine2)"
python3 docs/qa_server.py reset config_validation >/dev/null
python3 - <<'EOF'
import json, pathlib
p = pathlib.Path(".qa/data/cfg/event.json")
d = json.loads(p.read_bytes().decode("utf-16-le").lstrip("\ufeff")); d["ambientTemp"] = "hot"
p.write_bytes(("\ufeff" + json.dumps(d)).encode("utf-16-le"))
EOF
before=$(live)
t "D7 live value the preset does not replace" 422 "$(apply track-only)"
t "D7 names it" "ambientTemp" "$(js "d['detail']['problems'][0]['setting']")"
t "D7 nothing written" "$before" "$(live)"
python3 docs/qa_server.py reset config_validation >/dev/null; before=$(live)
t "D8 old race-only preset: apply" 422 "$(apply race-only)"
t "D8 names sessions" "sessions" "$(js "d['detail']['problems'][0]['setting']")"
t "D8 export" 422 "$(code $U/api/presets/race-only/export)"
t "D9 bad-types: apply lists both" "2" "$(apply bad-types >/dev/null; js "d['detail']['count']")"
t "D9 nothing written" "$before" "$(live)"
t "D9 still listed" "True" "$(q $U/api/presets | python3 -c "import json,sys; print(any(p['file']=='bad-types' for p in json.load(sys.stdin)['presets']))")"
t "D9 deletable" 200 "$(code -X DELETE $U/api/presets/bad-types)"
t "D10 good apply" 200 "$(apply with-bop)"
t "D10 applied both" "bop,event" "$(js "','.join(sorted(d['applied']))")"
q -o .qa/export.json $U/api/presets/with-bop/export
t "D11 export then import" 200 "$(q -o .qa/out.json -w '%{http_code}' -F name=again -F 'file=@.qa/export.json;type=application/json' $U/api/presets/import)"
printf '{"format":"acc-manager-preset","formatVersion":1,"configs":{"event":{"track":7}}}' > .qa/bad.json
t "D12 import wrong type" 422 "$(q -o .qa/out.json -w '%{http_code}' -F name=bad -F 'file=@.qa/bad.json;type=application/json' $U/api/presets/import)"
t "D12 problem list" "track" "$(js "d['detail']['problems'][0]['setting']")"
printf 'not a preset' > .qa/bad.json
t "D13 other import errors stay text" "str" "$(q -o .qa/out.json -F name=bad -F 'file=@.qa/bad.json;type=application/json' $U/api/presets/import; js "type(d['detail']).__name__")"
python3 docs/qa_server.py reset config_validation >/dev/null
q -o .qa/out.json $U/api/presets
t "D14 list marks failing presets" "bad-types:2 race-only:1" "$(js "' '.join(f\"{p['file']}:{p['problems']}\" for p in sorted(d['presets'], key=lambda p: p['file']) if 'problems' in p)")"
t "D14 not written to the file" "0" "$(python3 -c "print(open('.qa/data/presets/race-only.json','rb').read().decode('utf-16-le').count('\"problems\"'))")"
python3 - <<'EOF'
import json, pathlib
p = pathlib.Path(".qa/data/cfg/event.json")
d = json.loads(p.read_bytes().decode("utf-16-le").lstrip("\ufeff")); del d["track"]
p.write_bytes(("\ufeff" + json.dumps(d)).encode("utf-16-le"))
EOF
t "D15 a partial preset saves" 200 "$(q -o .qa/out.json -w '%{http_code}' -X POST -H 'Content-Type: application/json' -d '{"name":"weather","configs":{"event":{"ambientTemp":20}}}' $U/api/presets)"
before=$(live)
t "D15 apply onto a file missing track" 422 "$(apply weather)"
t "D15 names track" "track" "$(js "d['detail']['problems'][0]['setting']")"
t "D15 nothing written" "$before" "$(live)"
t "D15 a preset that sets track repairs it" 200 "$(apply track-only)"
```

### E. Limits

```sh
python3 docs/qa_server.py reset config_validation && . .qa/env.sh
js() { python3 -c "import json; d=json.load(open('.qa/out.json')); print($1)"; }
raw() { q -o .qa/out.json -w '%{http_code}' -X PUT -H 'Content-Type: application/json' --data-binary "$2" "$U/api/config/$1"; }
before=$(live)
many=$(python3 -c "import json; print(json.dumps({'data': {'entries': [{'track': 1}] * 200}}))")
t "E1 200 problems" 422 "$(raw bop "$many")"
t "E1 capped at 50, count 200" "50 200" "$(js "f\"{len(d['detail']['problems'])} {d['detail']['count']}\"")"
deep() { python3 -c "import sys; n=int(sys.argv[1])-1; print('{\"data\":{\"entries\":[],\"x\":' + '['*n + ']'*n + '}}')" "$1"; }
t "E2 31 levels saves" 200 "$(raw bop "$(deep 31)")"
t "E2 32 levels refused" 422 "$(raw bop "$(deep 32)")"
t "E2 900 levels refused" 422 "$(raw bop "$(deep 900)")"
t "E2 message" "is nested too deeply" "$(js "d['detail']['problems'][0]['message']")"
t "E3 NaN in an unknown key" 422 "$(raw bop '{"data":{"entries":[],"x":NaN}}')"
t "E3 lone surrogate" 422 "$(raw bop '{"data":{"entries":[],"x":"\ud800"}}')"
t "E3 NaN in a known key" 422 "$(raw event '{"data":{"ambientTemp":NaN}}')"
python3 docs/qa_server.py reset config_validation >/dev/null; . .qa/env.sh; before=$(live)
raw bop '{"data":{"entries":[{"track":1}]}}' >/dev/null
t "E4 refused saves write nothing" "$before" "$(live)"
t "E5 lists still load" "200 200 200" "$(code $U/api/presets) $(code $U/api/config) $(code $U/api/live)"
```

## 4. Browser tests

Only what the command line cannot show. Run `reset config_validation` first, sign in, and keep the Browser pane visible.

| ID | Do this | Expected |
| --- | --- | --- |
| F1 | Network tab, Advanced JSON, replace the text with `{"udpPort": true, "tcpPort": "x"}`, Save | A dialog titled "Not saved" lists "Network — udpPort: must be a whole number from 1 to 65535" and the tcpPort line, with the footer "Your text is still in the editor." Close has focus. Escape closes it. The editor still holds the typed text, the state says "⚠ not saved", and reloading the tab shows the old values. |
| F2 | In Advanced JSON, type `{"udpPort": 9201,,}` and Save | Toast "Invalid JSON…". In Chrome the line holding `,,` is selected. No request is sent. |
| F3 | Write `{"entries": [\n  {"track": "spa" "carModel": 3}\n]}` to `cfg/bop.json` (as in group C), open Balance of Performance | A warning that stays visible: "bop.json is not valid JSON: Expecting ',' delimiter (line 2, column 19). Fix the text below and save…". Advanced JSON is open with the file's text, line 2 is selected and in view, and Form is disabled. |
| F4 | Continue F3: add the missing comma, Save | Saved. The tab reloads into the normal BoP form with one Spa row. |
| F5 | Corrupt `bop.json` again, Presets tab, save a preset named `n4` | Dialog "Preset not saved" lists "Balance of Performance: bop.json is not valid JSON…" with the footer "Open the tabs named to fix them." The name field keeps `n4`. No card `n4` appears. |
| F6 | Same state, Apply on `With BoP`, choose "No, Apply Only" | Dialog "Preset not applied" says "No changes were made…" and lists the bop problem. Race Weekend still shows Monza. |
| F7 | `reset`, Apply on `Race Only` and choose "No, Apply Only", then Export on it | Both end in a dialog that names "Race Weekend — sessions". The card still offers Preview and Delete. |
| F8 | Import a file whose `configs` is `{"event": {"track": 7, "metaData": 5}}`, then choose another file | The import dialog stays open, with its error line and a list of both problems under it. Choosing another file clears both. (A shape error such as `"sessions": "Q"` is found by the import's own structure check first and stays one line of text.) |
| F9 | Save the Balance of Performance form with 200 rows whose track was set to `1` through Advanced JSON | The list scrolls inside the dialog and ends with "…and 150 more". |
| F10 | Repeat F1 at 375 px wide | The dialog fits the screen, long lines wrap, Close is reachable. |
| F11 | Save each tab's form without changes, once each | "saved" every time, with no dialog and no question. |
| F12 | Network tab, Advanced JSON, delete the `lanDiscovery` and `maxConnections` lines, Save | A question names both settings and asks "Save anyway?". Cancel: nothing is sent and the text stays. OK: the "Not saved" dialog lists "Network — maxConnections: is missing…". Put `maxConnections` back and Save again: the question names only `lanDiscovery`; OK saves. |
| F13 | `reset`, then set `ambientTemp` to `"hot"` in `cfg/event.json` (as in C5), open Race Weekend | A warning above the form lists "Race Weekend — ambientTemp: must be a number". The form works. After fixing the temperature in the form and saving, the tab reloads without the warning. |
| F14 | `reset`, Presets tab | The cards `Race Only` and `Bad Types` say "⚠ needs fixing (1 problem)" and "(2 problems)"; the other cards do not. |
| F15 | Corrupt `bop.json`, Preview on `With BoP` | The BoP part says the current file cannot be read and that applying will be refused. The Race Weekend part still lists its changes. |
| F16 | Corrupt `bop.json`, import an export of `With BoP` and choose "Yes, Apply and Restart" | The dialog says the preset was imported but not applied, no changes were made and the server was not restarted, and lists the bop problem. Race Weekend still shows Monza. |
| F17 | In F7's dialog | The race-only message explains that the server does not start without a practice or qualifying session and says to add one. |

To select a file for F8 without a file picker, copy the `js` block for choosing files from section 4 of [preset-import-export-test-plan.md](preset-import-export-test-plan.md).

## 5. What this plan cannot cover

- Whether the real game server accepts every config that passes. The rules come from the Kunos handbook and the app's forms, not from running ACC.
- Safari and Firefox: F2's line selection depends on the browser's error message, and only Chrome is tested here.
- A disk error between two writes of one apply. `write_many()` checks first, but the writes themselves are not atomic.
- Whether the real game server reads UTF-8 files. The app reads them (C4) and always writes UTF-16LE with a BOM when it saves.
- Whether the required settings (§2) are exactly what the real server needs. They are the minimum the user agreed on.

## 6. Report

Write `.qa/report.md` and summarise it in your reply: the commit tested, PASS / FAIL / NOT RUN per ID, steps and evidence for each failure, and a verdict. Blockers are any refused request that changes `cfg/`, any failure in B2 or F11, and a value problem shown as "[object Object]".

**Implementation run, 2026-12-21:** on branch `claude/config-validation-review`, groups A to E pass (115 checks), both unit test files pass, and browser tests F1 to F17 pass in Chrome (the Browser pane). F8 was corrected as above. The checks of `preset-import-export-test-plan.md` B to G pass after its C1 check was updated to accept a problem list.

**Prototype run, 2026-12-21, after the review:** groups A to E pass on the prototype of the design's backend code (`--proto`): 115 checks. On the unchanged app at `07ac3bc`, 70 of the 111 checks in groups B to E fail, as they should. The checks that pass there guard existing behaviour (B2 to B4, B9, C3, the C4 cases the old decoder already read, D1, D4, D6, D10, D11, D13, D14's file check, D15's partial save and repair, E2 at 31 levels, E5). Browser tests were not run, because the frontend is described in prose and not prototyped.
