# When the disk refuses a save: QA test plan

For an AI agent checking an implementation of [safe-config-writes-design.md](safe-config-writes-design.md) ([#23](https://github.com/Crooked-One/matts-acc-manager/issues/23)). "§" refers to its sections, "UX" to [safe-config-writes-ux.md](safe-config-writes-ux.md), which has the exact texts.

## 1. Start and stop the test copy

```bash
python3 docs/qa_server.py start ""    # http://127.0.0.1:8390, sign in with admin / admin
python3 docs/qa_server.py stop
```

`restart` loads backend changes. `reset ""` restores the test data. `clean` stops it and deletes `.qa/`. If port 8390 is in use, set `QA_PORT=8391` for every command.

- Use `127.0.0.1`, not `localhost`, which shares its login cookie with the dev server.
- Report problems; do not fix them. Do not edit app code or `./data`. Do not run `test_auth_flow.py`.
- One agent per checkout at a time, because `.qa/` is shared. Run `clean` when finished.
- Run the plan as a normal user. Root may write protected files, so `chmod` refuses nothing.
- Groups B and C need Node 22 or newer and no packages.

**Test data:** the base data. The live config is Monza, the preset `Source Preset` is Spa. Live private values start with `LIVE-`, those of the preset with `SECRET-`.

**To make the disk refuse**, take away permissions in `.qa/data`, and give them back afterwards:

| Command | Effect |
| --- | --- |
| `chmod 444 .qa/data/cfg/bop.json`, then `644` | This file is refused: "no permission" |
| `chmod 555 .qa/data/cfg-backups`, then `755` | Its backup is refused. The folder exists after the first save |
| `chmod 555 .qa/data/presets`, then `755` | A new preset is refused |

## 2. Check first

- **"No changes were made" is true.** An apply of three sections, refused at the first, the middle or the last file, leaves every file as it was: bytes, owner, group and permissions. `NothingChanged.test_apply` in `test_safe_config_writes.py`. A failure here blocks everything.
- **The page takes the answer for what it is.** 422 keeps the edits in all tabs, 500 reloads them (C1 to C3). A mix-up loses edits, or lets old values be saved over new ones.
- **What a stopped app left beside a file is removed by the next write of it**, wherever the file stands in an apply and also when the write is refused. An earlier version of the design failed here, and a leftover of `settings.json` holds passwords.
- **Files keep their owner, and links stay links** (R11, R12).

## 3. Command-line tests

```bash
python3 docs/qa_run.py checks docs/safe-config-writes-test-plan.md
```

Then run the tests of the other areas the change impacts, if any.

`test_safe_config_writes.py` covers what is written, answered and logged. Its class `Disk` stands between the app and the disk and refuses single steps: opening, writing, flushing, or taking over a name.

| Behaviour (§7.2) | In `test_safe_config_writes.py` |
| --- | --- |
| B1, B2, B4, B12, B13 | `NothingChanged`: every cause at every step and position, through the save addresses, apply, and the three ways to store a preset |
| B3, B10, B13 | `NotTakenBack` |
| B5, B6 | `WholeFiles`. The app is stopped by force before and after every single step, not at random moments |
| B7 to B9, B11 | `WhoMayUseTheFiles` |

Below is what only the page and the running server show (B14 to B16). `chmod` makes the refusals. Only answers about a full disk, or about files that could not be put back, are imitated.

### B. Config tabs (UX 5.2)

```sh
[ "$(id -u)" = 0 ] && { echo "FAIL run this plan as a normal user: root may write protected files"; exit; }
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/apply_dialog.js docs/qa_fixtures/safe_config_writes.js - <<'JS' | node docs/qa_page.js
const UNCHANGED = "Nothing was saved, and the old file is unchanged.", FORM = "Your changes are still in the form.", TEXT = "Your text is still in the editor.";
const PUT = "/api/config/event/save";

// Each tab, with a file that may not be written.
for (const tab of CONFIG_TABS.filter((x) => x.file)) {
  await clear(); await open(tab.id); const file = `cfg/${tab.file}.json`, was = disk(".qa/data/" + file);
  protect(file); await press(tab.id);
  t(`B1 ${tab.label}: the dialog`, ["Not saved", [`${DENIED(tab.file + ".json")} ${UNCHANGED}`, `${FORM} ${RIGHTS}, then save again.`], ["Close"]], shows());
  t(`B1 ${tab.label}: beside Save, no toast, the file as before`, ["⚠ Not Saved", "", true], [beside(tab.id), toastText(), was === disk(".qa/data/" + file)]);
}

// One tab in full. The full disk is imitated: these are the words of the picture in UX 3.1.
await clear(); await type33(); answer("PUT", PUT, refusal(422, FULL("event.json"), { unchanged: true, advice: SPACE })); await press("event");
t("B2 full disk: as in the picture", ["Not saved", ["The disk is full, so event.json could not be written. Nothing was saved, and the old file is unchanged.",
  "Your changes are still in the form. Free some space on the server, then save again."], ["Close"]], shows());
t("B2 the focus is on Close", "Close", focus());
t("B2 the dialog has the title as its name", "Not saved", box()?.querySelector("#" + (box()?.getAttribute("aria-labelledby") || "none"))?.textContent);
choice("Close")?.dispatchEvent({ type: "click", bubbles: true, detail: 2 });
t("B2 the second click of a double click does not close it", "Not saved", title());
await choose("Close");
t("B2 closed: the focus is on Save, the edit and the mark as unsaved stay", ["no dialog", "Save", "33", ["Race Weekend"], false, 24],
  [title(), focus(), temp().value, unsavedTabs(), inText("event"), cfg("event").ambientTemp]);
await clear(); await press("event");
t("B2 once the cause is gone, Save works without a question", ["Saved ✓", "no dialog", "event saved", 33, []], [beside("event"), title(), toastText(), cfg("event").ambientTemp, unsavedTabs()]);

// Advanced JSON.
await type33(); button(body("event"), "Advanced JSON").click();
edit(area("event"), JSON.stringify({ ...LIVE, ambientTemp: 31 })); protect("cfg/event.json"); await press("event");
t("B3 Advanced JSON", ["Not saved", [`${DENIED("event.json")} ${UNCHANGED}`, `${TEXT} ${RIGHTS}, then save again.`], ["Close"]], shows());
await choose("Close");
t("B3 Advanced JSON: the text and the view stay", ["⚠ Not Saved", true, 31, "Save"], [beside("event"), inText("event"), JSON.parse(area("event").value).ambientTemp, focus()]);
await clear(); await press("event");
t("B3 Advanced JSON: then it is saved", ["Saved ✓", "no dialog", 31], [beside("event"), title(), cfg("event").ambientTemp]);

// Repair.
await clear(); setCfg("event", "{ broken"); await open("event"); edit(area("event"), JSON.stringify({ ...LIVE, ambientTemp: 32 }));
protect("cfg/event.json"); await press("event");
t("B4 repair", ["Not saved", [`${DENIED("event.json")} ${UNCHANGED}`, `${TEXT} ${RIGHTS}, then save again.`], ["Close"]], shows());
await choose("Close");
t("B4 repair: the file is as damaged as before, the text stays", ["{ broken", 32, true], [disk(".qa/data/cfg/event.json").includes("b\0r\0o\0k\0e\0n") ? "{ broken" : "other", JSON.parse(area("event").value).ambientTemp, body("event").textContent.includes("is not valid JSON")]);
await clear(); await press("event");
t("B4 repair: then it is saved", ["no dialog", 32], [title(), cfg("event").ambientTemp]);

// A file that did not exist.
await clear(); removeCfg("bop"); await open("bop"); closed("cfg"); await press("bop");
t("B5 missing file: no word about an old one", ["Not saved", [`${DENIED("bop.json")} Nothing was saved.`, `${FORM} ${RIGHTS}, then save again.`], ["Close"], "⚠ Not Saved"], [...shows(), beside("bop")]);
await clear();
t("B5 missing file: still missing", "", disk(".qa/data/cfg/bop.json"));
await press("bop");
t("B5 missing file: then it is made", ["Saved ✓", "no dialog", []], [beside("bop"), title(), cfg("bop").entries]);

// The backup.
await type33(); closed("cfg-backups"); await press("event");
t("B6 the backup is refused", ["Not saved", [`${NO_BACKUP("event.json")} ${UNCHANGED}`, `${FORM} ${BACKUP_RIGHTS}, then save again.`], ["Close"]], shows());

// Refused after an answer to the question about newer settings.
for (const label of ["Save Anyway", "Save Unconflicted Changes"]) {
  await clear(); await type33(); setCfg("event", { ...LIVE, track: "spa" }); await press("event");
  t(`B7 ${label}: the question`, true, title().startsWith("Not saved: Race Weekend changed elsewhere"));
  protect("cfg/event.json"); await choose(label);
  t(`B7 ${label}: that dialog has closed, this one is open`, ["Not saved", [`${DENIED("event.json")} ${UNCHANGED}`, `${FORM} ${RIGHTS}, then save again.`], ["Close"], 1],
    [...shows(), document.querySelectorAll("dialog").length]);
  await choose("Close");
  t(`B7 ${label}: nothing combined or discarded, the focus is on Save`, ["⚠ Not Saved", "33", "monza", "spa", 24, "Save"],
    [beside("event"), temp().value, body("event").querySelector('[data-key="track"]').value, cfg("event").track, cfg("event").ambientTemp, focus()]);
  await clear(); await press("event");
  t(`B7 ${label}: the next save asks again`, true, title().startsWith("Not saved: Race Weekend changed elsewhere"));
}

// The old file could not be put back. The file is damaged for real, the answer is imitated.
const DAMAGED = ["Save failed", [`${FULL("event.json")} The old file could not be put back and may be damaged.`,
  `${FORM} Keep this tab open. ${SPACE}, then save again. A copy of the old file is in cfg-backups.`], ["Close"]];
async function damaged(known) {
  await clear(); await type33();
  answer("PUT", PUT, async () => {
    setCfg("event", "{ broken");
    const version = (await (await realFetch("/api/config/event")).json()).detail.unreadable.version;
    return refusal(500, FULL("event.json"), { unchanged: false, advice: SPACE, version: known ? version : null })();
  });
  await press("event");
}
const degrees = () => { try { return cfg("event").ambientTemp; } catch { return "still damaged"; } };
await damaged(true);
t("B8 not put back: the dialog", DAMAGED, shows());
await choose("Close");
t("B8 not put back: beside Save, no toast, the edit stays", ["⚠ Not Saved", "", "33", "Save"], [beside("event"), toastText(), temp().value, focus()]);
await clear(); await press("event");
t("B8 not put back: the next save asks nothing", ["Saved ✓", "no dialog", 33], [beside("event"), title(), degrees()]);
await damaged(false); await choose("Close"); await clear(); await press("event");
t("B8 without a version, the next save asks", true, title().startsWith("Not saved: Race Weekend"));
await clear();
JS
```

An answer 500 without word about the disk, and a lost one, are covered by group F of [stale-save-test-plan.md](stale-save-test-plan.md): today's texts beside Save and in the toast.

### C. Presets (UX 5.3)

```sh
[ "$(id -u)" = 0 ] && { echo "FAIL run this plan as a normal user: root may write protected files"; exit; }
python3 docs/qa_server.py reset "" && . .qa/env.sh
cat docs/qa_fixtures/apply_dialog.js docs/qa_fixtures/safe_config_writes.js - <<'JS' | node docs/qa_page.js
const RACE = { event: WEEKEND, bop: { entries: [] } };
const NOTHING = "No changes were made. The server was not restarted.", KEPT = "Your unsaved changes in Race Weekend, Assists are still there.";
await store("race", RACE);
const steer = () => body("assistRules").querySelector('[data-key="stabilityControlLevelMax"]');
/* 33 degrees typed in Race Weekend and 44 in Assists, both not saved. */
async function twoEdits() { await clear(); await type33(); await go("assistRules"); edit(steer(), "44"); }
/* Both edits are still there and can be saved. */
async function bothSave(id) {
  await clear(); await go("event");
  const seen = [temp().value, unsavedTabs()], first = await save("event");
  await go("assistRules"); seen.push(steer().value);
  t(`${id}: both edits are there and can be saved`, [["33", ["Race Weekend", "Assists"], "44"], "Saved ✓", "Saved ✓", "no dialog", "monza", 33, 44],
    [seen, first, await save("assistRules"), title(), cfg("event").track, cfg("event").ambientTemp, cfg("assistRules").stabilityControlLevelMax]);
  const assists = cfg("assistRules"); assists.stabilityControlLevelMax = 0; setCfg("assistRules", assists);
}
let n = 0;

for (const label of [NO, YES]) {
  const id = label.split(",")[0];
  // On a card. Balance of Performance is the last file, Race Weekend comes before it.
  await twoEdits(); protect("cfg/bop.json");
  let was = await state(), from = requests.length;
  await apply("Race"); await choose(label);
  t(`C1 Apply, ${id}: the dialog`, ["Preset not applied", [`${DENIED("bop.json")} ${NOTHING}`, `${RIGHTS}, then apply the preset again. ${KEPT}`], ["Close"]], shows());
  t(`C1 Apply, ${id}: no file changed, no restart asked for`, [["log"], 0, 1], [await changed(was), asked(from, "/api/docker"), asked(from, "/apply")]);
  t(`C1 Apply, ${id}: the box is announced, the focus is on Close`, ["alert", "Close"], [box()?.querySelector(".dialog-error")?.getAttribute("role"), focus()]);
  await choose("Close");
  t(`C1 Apply, ${id}: the focus is on Apply`, "Apply", focus());
  await bothSave(`C1 Apply, ${id}`);

  // After an import.
  await twoEdits(); protect("cfg/bop.json"); const name = "imp" + ++n;
  was = await state(); from = requests.length;
  await importFile(name, portable(RACE)); await choose(label);
  t(`C2 Import, ${id}: the dialog`, ["Preset not applied", [`The preset was imported, but it was not applied. ${DENIED("bop.json")} ${NOTHING}`,
    `The preset is in your list. ${RIGHTS}, then apply it there. ${KEPT}`], ["Close"]], shows());
  t(`C2 Import, ${id}: in the list, nothing applied, no restart asked for`, [["presets", "log"], true, true, 0],
    [await changed(was), Boolean(await stored(name)), Boolean(card("Imp" + n)), asked(from, "/api/docker")]);
  await choose("Close"); await bothSave(`C2 Import, ${id}`);
}

// Without unsaved edits there is no word about them. The full disk is imitated, as in UX 3.2.
await clear(); setCfg("event", LIVE); await open("presets"); await apply("Race");
answer("POST", "/api/presets/race/apply", refusal(422, FULL("bop.json"), { unchanged: true, advice: SPACE })); await choose(NO);
t("C3 full disk, nothing unsaved", ["Preset not applied", ["The disk is full, so bop.json could not be written. No changes were made. The server was not restarted.",
  "Free some space on the server, then apply the preset again."], ["Close"]], shows());

// Partly applied: Race Weekend has changed. All six sections, not in the order of the tabs.
const SECTIONS_NOW = { bop: "unchanged", entrylist: "unknown", event: "changed", settings: "changed", assistRules: "unchanged", eventRules: "unchanged" };
const NOT_ALL = "The disk is full, so bop.json could not be written, and not all old files could be put back.";
const LINES = ["Race Options: has the preset's settings", "Race Weekend: has the preset's settings", "Race Rules: not changed", "Assists: not changed",
  "Entry List: not known. Check it in its tab.", "Balance of Performance: not changed"];
const MIX = "⚠ Do not restart the server yet. It would start with a mix of old and new settings.", AGAIN = `${SPACE}, then apply the preset again. The old files are in cfg-backups.`;
for (const [flow, start, path, first] of [["Apply", () => apply("Race"), () => "race", ""],
  ["Import", () => importFile("part" + ++n, portable(RACE)), () => "part" + n, "The preset was imported, but only partly applied. "]]) {
  for (const label of [NO, YES]) {
    const id = `${flow}, ${label.split(",")[0]}`;
    await twoEdits(); await start();
    answer("POST", `/api/presets/${path()}/apply`, () => { setCfg("event", { ...LIVE, track: "spa" });
      return refusal(500, NOT_ALL, { unchanged: false, advice: SPACE, sections: SECTIONS_NOW })(); });
    const from = requests.length; await choose(label);
    t(`C4 ${id}: title, box, list, warning and advice, in this order`, ["Preset only partly applied", `${first}${NOT_ALL} The server was not restarted.`, ...LINES, MIX, AGAIN, "Close"].join(""), box()?.textContent ?? "no dialog");
    t(`C4 ${id}: a list, and the warning in its colour`, [LINES, "dialog-warning"], [box()?.querySelectorAll("li").map((x) => x.textContent), box()?.querySelectorAll("p").find((p) => p.textContent === MIX)?.className]);
    t(`C4 ${id}: no restart asked for, and the button for it stays usable`, [0, false], [asked(from, "/api/docker"), Boolean($('.restart-btn').disabled)]);
    await tidy(); await go("event");
    t(`C4 ${id}: the tabs show the files, not the old values`, ["24", "Spa", []], [temp().value, shown(body("event").querySelector('[data-key="track"]')), unsavedTabs()]);
    await go("assistRules"); t(`C4 ${id}: also the other tab`, "0", steer().value);
  }
}

// Saving a preset.
const form = () => body("presets").querySelectorAll("input"), SAVE = "Save Current Race Settings as Preset";
async function savePreset(name, label) { toast(""); edit(form()[0], name); edit(form()[1], label); button(body("presets"), SAVE).click(); await done(); }
await clear(); await open("presets"); let was = await state();
protect("presets/source.json"); await savePreset("source", "New Label");
t("C5 over a preset", ["Preset not saved", [`${DENIED("source.json")} Nothing was saved, and the old preset is unchanged.`, `${RIGHTS}, then save again.`], ["Close"]], shows());
t("C5 over a preset: it is as before, no toast", [["log"], ""], [await changed(was), toastText()]);
t("C5 the focus is on Close", ["Preset not saved", "Close"], [title(), focus()]);
await choose("Close");
t("C5 the fields keep their text, the focus is on the button", ["source", "New Label", SAVE, false], [form()[0].value, form()[1].value, focus(), Boolean(button(body("presets"), SAVE).disabled)]);
await clear(); button(body("presets"), SAVE).click(); await done();
t("C5 then it is saved", ["no dialog", "New Label", ""], [title(), (await stored("source")).label, form()[0].value]);
closed("presets"); await savePreset("fresh", "Fresh");
t("C6 a new preset: no word about an old one", ["Preset not saved", [`${DENIED("fresh.json")} Nothing was saved.`, `${RIGHTS}, then save again.`], ["Close"]], shows());
t("C6 a new preset: not in the list", false, Boolean(await stored("fresh")));

// An import that fails at saving the preset.
for (const label of [ONLY, NO, YES]) {
  const name = "refused" + ++n, id = label.split(",")[0];
  await clear(); setCfg("event", LIVE); await open("presets"); was = await state(); const from = requests.length;
  await importFile(name, portable(RACE)); closed("presets"); await choose(label);
  t(`C7 ${id}: in the import form`, ["Import preset", `Import failed: ${DENIED(name + ".json")} Nothing was saved or applied, and the server was not restarted. ${RIGHTS}, then import again.`],
    [title(), box()?.querySelector(".dialog-error")?.textContent]);
  t(`C7 ${id}: nothing saved, applied or restarted`, [["log"], 0, 0], [await changed(was), asked(from, "/apply"), asked(from, "/api/docker")]);
  t(`C7 ${id}: the form keeps the file and the names`, ["x.accpreset.json", name, "R" + name.slice(1), false],
    [box()?.querySelector(".import-file")?.textContent, box()?.querySelector("#import-name")?.value, box()?.querySelector("#import-label")?.value, off("Import")]);
  unlock(); await choose("Import"); await choose(ONLY);
  t(`C7 ${id}: importing again works`, ["no dialog", true], [title(), Boolean(await stored(name))]);
}

// Where it is not certain that the old preset is still there, the texts are those of before.
await clear(); await open("presets"); answer("POST", "/api/presets", refusal(500, FULL("late.json"), { unchanged: false, advice: SPACE }));
await savePreset("late", "Late");
t("C8 saving, not certain: a toast that claims nothing", ["no dialog", `Save failed: ${FULL("late.json")}`, "late"], [title(), toastText(), form()[0].value]);
await clear(); await open("presets"); await importFile("late");
answer("POST", "/api/presets/import", refusal(500, FULL("late.json"), { unchanged: false, advice: SPACE })); await choose(NO);
t("C8 importing, not certain", `Import failed: ${FULL("late.json")} The preset may have been saved. Nothing was applied and the server was not restarted.`, box()?.querySelector(".dialog-error")?.textContent);
await clear();
JS
```

An apply that ends in 500 without word about the disk, a 502 with an HTML page, and a lost answer are covered by D1 and D2 of [apply-dialog-test-plan.md](apply-dialog-test-plan.md), other refusals by D4 and D5.

### D. The running server

```sh
[ "$(id -u)" = 0 ] && { echo "FAIL run this plan as a normal user: root may write protected files"; exit; }
python3 docs/qa_server.py reset "" && . .qa/env.sh
trap 'chmod 755 .qa/data/cfg; chmod 644 .qa/data/cfg/*.json' EXIT
put() { q -o .qa/out.json -w '%{http_code}' -X PUT -H 'Content-Type: application/json' -d "{\"data\":$(q $U/api/config/$1)}" $U/api/config/$1; }
log=.qa/app-output.log
before=$(live)
chmod 444 .qa/data/cfg/settings.json
t "D1 a protected file is refused" "422 $before" "$(put settings) $(live)"
t "D1 the container log has the full path and the reason" 1 "$(grep 'data/cfg/settings.json' $log | grep -c 'Permission denied')"
t "D1 the answer has the file name and no path" "1 0" "$(grep -c 'settings.json' .qa/out.json) $(grep -c '/cfg' .qa/out.json)"
t "D1 no value of a setting in the answer or a log" 0 "$(cat .qa/out.json $log .qa/data/log/manager.log | grep -c 'LIVE-')"
t "D1 the Dashboard shows one line" 1 "$(q "$U/api/activity" | grep -o 'could not save config — settings (no permission)' | wc -l | tr -d ' ')"
chmod 644 .qa/data/cfg/settings.json
t "D2 then it is saved, and nothing extra stays in the folders" "200 7 0" "$(put settings) $(ls .qa/data/cfg | wc -l | tr -d ' ') $(find .qa/data -name '*.tmp' | wc -l | tr -d ' ')"
```

## 4. What must not change (UX 7)

| # | Checked by |
| --- | --- |
| R1 | `stale-save-test-plan.md` K1 to K5. The time a save takes: W8 |
| R2 | `apply-dialog-test-plan.md` B1 to B4, C4 |
| R3 | `test_config_rules.py` `test_issue_examples_are_refused_and_nothing_is_written`; `config-validation-test-plan.md` B and F1 |
| R4 | `test_config_rules.py` `test_apply_writes_nothing_when_a_live_file_is_bad`; `test_preset_transfer.py` `test_round_trip_keeps_server_identity` |
| R5 | `apply-dialog-test-plan.md` D1, D2, D4, D5. **New:** C1 to C4 |
| R6 | `apply-dialog-test-plan.md` D1, D4, D5. **New:** C1, C2, C4 |
| R7 | `test_config_save.py` `test_no_question_when_nothing_is_undone`, `test_of_two_saves_at_once_one_is_asked`, `test_a_save_and_an_apply_at_once`. **New:** `test_nobody_reads_or_saves_in_the_middle_of_an_apply_that_is_taken_back` |
| R8 | **New:** `test_others_see_the_old_or_the_new_content`, and the one of R7 |
| R9 | `test_config_save.py` `test_saves_within_one_second_all_leave_a_backup`. **New:** `test_dates_and_names` |
| R10 | `test_config_save.py` `test_utf8_file_is_the_same_file`; `test_config_rules.py` `test_files_without_a_bom`. Every new test reads the files as UTF-16 |
| R11 | **New:** `test_a_save_keeps_owner_group_and_permissions`, `test_a_file_of_another_group_or_owner`, `test_a_new_file_is_as_accessible_as_one_that_any_program_makes`, `test_extended_attributes_stay`; section 6 |
| R12 | **New:** the tests of links, of files that cannot be replaced, and `test_a_folder_that_is_closed`; section 6 |
| R13 | **New:** `test_a_protected_file_stays_refused`, B1, D1 |
| R14 | `test_config_save.py` `test_repair`; `failed-load-test-plan.md`; `missing-settings-test-plan.md`. **New:** B4, B5 |
| R15 | `missing-settings-test-plan.md`; `test_config_save.py` `test_1_and_0_are_saved_as_true_and_false` |
| R16 | `stale-save-test-plan.md` K1 and B2. **New:** `NothingChanged.test_save_of_a_tab` |
| R17 | `test_preset_transfer.py` `test_check_answers_like_the_import_and_writes_nothing`, `test_round_trip_keeps_server_identity` |
| R18 | `test_preset_transfer.py` `test_existing_name_needs_overwrite`. **New:** `NothingChanged.test_preset` |

## 5. Browser tests

Only what the command line cannot show.

### M. In a real browser

A script does W5: an apply that the disk refuses, with changes in two tabs. It is in [safe_config_writes.py](qa_steps/safe_config_writes.py); [qa_browser.py](qa_browser.py) says what it needs. Do not repeat it by hand. After a failure look at `.qa/shots/FAIL-W5.png`.

```sh
python3 docs/qa_server.py reset "" && python3 docs/qa_browser.py safe_config_writes
```

### By hand

Run `reset ""` first and keep the Browser pane visible, because a hidden one delays the `close` event of dialogs. For the widths use `resize_window`, then reload.

**Snippet 1**, in the page, imitates one answer. Reload to get rid of it. `part` is for an apply that was not taken back:

```js
window.refuse = (method, end, part) => {
  const f = window.fetch;
  window.fetch = async (to, o = {}) => (o.method === method && String(to).endsWith(end)
    ? new Response(JSON.stringify({ detail: { message: `The disk is full, so bop.json could not be written${part ? ", and not all old files could be put back" : ""}.`,
        disk: { unchanged: !part, existed: true, advice: "Free some space on the server", ...(part ? { sections: { event: "changed", eventRules: "unchanged", bop: "unknown" } } : {}) } } }),
      { status: part ? 500 : 422, headers: { "Content-Type": "application/json" } })
    : f(to, o));
};
```

**Snippet 2**, with a dialog open, for the layout:

```js
(() => {
  const d = document.querySelector("dialog[open]"), page = document.documentElement;
  return { focus: document.activeElement.textContent, width: d.clientWidth, height: [d.clientHeight, d.scrollHeight],
    sideways: [d, page].map((e) => e.scrollWidth - e.clientWidth),
    buttons: [...d.querySelectorAll("button")].map((b) => { const r = b.getBoundingClientRect(); return [b.textContent, Math.round(r.width), Math.round(r.height)]; }) };
})()
```

| ID | Do this | Expected |
| --- | --- | --- |
| W1 | `chmod 444 .qa/data/cfg/event.json`. Race Weekend, type 33 as the temperature, Save. Then `chmod 644`, close, Save | The dialog of UX 3.1 with "The app has no permission to write event.json." The focus is on Close. No toast. "⚠ Not Saved" beside Save, and 33 is still there. Afterwards "Saved ✓" without a question |
| W2 | As W1. Close the dialog with Enter, then again with Space, with Escape and with a click | Each closes it. `document.activeElement` is Save each time |
| W3 | As W1, with a real double click on Save | The dialog stays open |
| W4 | As W1, but change the track in a second browser tab first, and choose Save Anyway | One dialog at the end, "Not saved". After closing it the focus is on Save |
| W6 | `chmod 444 .qa/data/presets/source.json`. Save a preset with the name `source`, agree to replace it. Close | "Preset not saved". The name and the label stay. The focus is on Save Current Race Settings as Preset |
| W7 | `refuse("POST", "/apply", true)`, Apply on Source Preset, No | "Preset only partly applied" as in UX 3.3: red box, a list with one line for each section, the yellow warning, the advice. The state is said in words. Restart Server can still be pressed (do not press it) |
| W8 | Save Race Weekend five times, and apply Source Preset, without anything refused | Everything looks as before the change: "Saving…", "Saved ✓", the green toast. No delay that one notices |
| W9 | The dialogs of W1, W5, W6 and W7 at 760, 375 and 320 px. Snippet 2 in each. For W6 save a preset with a name of 64 letters without a space, with `chmod 555 .qa/data/presets`; for the dialog of W5 make `bop.json` read-only (`chmod 444`), then import and apply a preset with such a name and label | Close is full width and at least 44 px high. `sideways` is 0 for the dialog and the page. The long name wraps. A dialog that is taller than the screen scrolls, and Close can be reached |
| W10 | The dialogs of W1 and W7 in the accessibility tree (`read_page`) | The dialog has the title as its name. In W1 its description is the cause and "Nothing was saved". The red box of W7 has the role alert, and the list is a list |
| W11 | Read the console messages | No errors apart from the expected 422 and 500 answers |

Then the browser steps of older plans that this change touches. Group M of each plan runs those that a script does: `python3 docs/qa_run.py checks docs/<name>-test-plan.md M`.

| Plan | In group M | By hand | Why |
| --- | --- | --- | --- |
| `apply-dialog` | W1, W9 | W5 to W7 | The dialog of an apply gets the focus back to Apply, and more below its text |
| `stale-save` | W1, W4, W9 | | Focus after a save |
| `config-validation` | F1 | F5, F6 | The other dialogs "Not saved", "Preset not saved" and "Preset not applied" |

## 6. For a real server, before a release

Not part of the QA pass. Try these on a test server, or say in the release notes that they were not tried (§7.4):

| Case | Expected |
| --- | --- |
| The official image as root, with files that belong to another user. Save a tab, apply a preset, compare `ls -ln` before and after | Owner, group and permissions are the same. The game server starts with the new settings, and the network share can still change the files |
| The data folder through `/mnt/user` instead of `/mnt/cache`, also with the share spread over several disks | The same. Reading the file again shows the new content, and only one disk holds it |
| `event.json` mounted into the container on its own | Saved in place: the file on the host has the new content without a restart of the container |
| `cfg` mounted read-only | "The folder with event.json is read-only." Nothing changed |
| A save, and an apply of all six sections, on an array with parity | No delay that one notices for the save, about half a second for the apply |

## 7. What this plan cannot cover

- A disk that is really full, a real quota, a network disk and a power failure. The Python tests imitate their errors at each step. Content being flushed before it gets its name is checked, not what the disk then does with it.
- A real mount of a single file. The error it gives is imitated.
- Extended attributes and ACLs on macOS, where Python cannot read them. The test runs on Linux.
- Another program that changes a file in the milliseconds of a save, and more than one server process.
- Without root, and for a user who is in one group only, files of another owner or group. As root, the tests with real `chmod` are skipped; the same refusals are imitated.
- Screen readers, a real phone, and browsers other than the one used.

## 8. Report

Report in your reply: the commit tested, PASS / FAIL / NOT RUN per ID, steps and evidence for each failure, and a verdict. Put longer notes in `.claude/run/qa.md`, because `clean` deletes `.qa/`. Do not record results in this plan. Blockers are: a live file or preset that is empty, cut off or mixed after a failure, "nothing was saved" or "no changes were made" when it is not true, a restart after a failed apply, an edit lost after an apply that changed nothing, a file whose owner or permissions changed, and a password or a full path in an answer.
