# Preset import/export: technical change document

Status: implemented. Written against commit `7487786` (branch `preset-import-export`) on 2026-12-21, after a QA run of that commit.

Changes [preset-import-export-design.md](preset-import-export-design.md), called "the design" below. Where the two disagree, this document wins. Test plan: [preset-import-export-test-plan.md](preset-import-export-test-plan.md), already updated for these changes.

Reviewed: 2026-12-26, trimmed. Sections keep their numbers. The code, the tests and the other sections are in git: `git show 2311b9a:docs/preset-import-export-changes.md`.

## 1. Summary

The feature works as designed: every test in the first plan passed. QA found eight problems the design did not cover, and the user chose how to handle each one.

The largest change affects all presets, not only imported ones: **a preset now holds race settings only.** Server name, passwords, car slots and network settings belong to the server. They are never saved in a preset, and any left in older presets are ignored.

### Out of scope

- Rewriting or deleting old preset files.
- Carrying the join password in any form.
- The other existing issues in section 9.
- A version bump.

## 2. Issues and decisions

| ID | Severity | Issue found in QA | Decision (all by the user) |
| --- | --- | --- | --- |
| Q1 | Medium | Choosing `monday.json` and then `friday.json` kept Monday's name and label, so Friday's race was saved as Monday | A new file refills both fields, except text the user typed |
| Q2 | Medium | "Replace existing preset" silently removed the old preset's server name, passwords and network settings | Presets never hold those values, so there is nothing to lose. Use the same list as exports (design section 3). |
| Q2a | | Old presets already contain those values | Ignore them when listing, previewing and applying. Leave the files unchanged. |
| Q2b | | Whether saved presets keep Server Admin ticks | Keep them in presets saved on this server. Exports and imports still clear them. |
| Q3 | Medium | "Yes, apply and restart" replaced the live entry list and cleared all admin ticks without saying so | Say so in the dialog when the file has an entry list. Since #10 the question before anything is written says so |
| Q4 | Medium | A preset with `/` in its name could not be applied or deleted in the UI | Both buttons use the slug, as Export does. Today every button uses the preset's file name, which need not be a slug |
| Q5 | Low | Values of the wrong type, such as `"carGroup": 7` or `"track": null`, imported and could reach the live files | Reject the file with 422 |
| Q6 | Low | "Restart was not confirmed" disappeared after 3.5 seconds if the dialog had been closed | Failures stay until dismissed. Since #10 they stay in the dialog until it is closed |
| Q7 | Low | Docker failures showed raw library text with a web link | Short, plain reasons |
| Q8 | Low | The save form allowed names that import then refuses | Same limits when saving: 64 for the name, 100 for the label |

### What this means for users

- Applying a preset can no longer change the server name, join password or car slots for one event.
- Per the app's own help text, race rules and assists only take effect on a server with a join password. Presets do not carry one, so the receiving server needs its own.
- Applying an **imported** preset later, from its card, also clears admin ticks. The question that Apply asks warns about this (#10).

## 4. Presets hold race settings only (Q2)

The filter sits in `PresetStore`, so saving, listing, applying and exporting all share it. As a result, `GET /api/presets` no longer sends stored passwords to the browser, and Preview needs no change.

`race_configs()` is deliberately different from `portable_configs()`:

| | `race_configs()` | `portable_configs()` |
| --- | --- | --- |
| Used for | Every preset saved or loaded | Export and import files |
| Server values | Removed | Removed |
| Admin ticks | **Kept** | Cleared |
| Malformed section | Skipped (saving refuses it) | Error |

It also skips sections holding an `_error` marker, so an old preset cannot write the marker into a live file.

The tests write the `source` preset straight to disk, as an older version would have left it. Going through `save()` would filter it, and the export tests would then prove nothing.

## 5. Limits when saving (Q8)

The save form and `POST`/`PUT /api/presets` now use the limits that import already has.

Presets already saved with a longer name still export. The import dialog shortens the prefilled name to fit (section 7).

## 6. Docker errors (Q7)

| Situation | `error` returned |
| --- | --- |
| No such container | `container “{name}” not found` |
| Docker answers with another error | `Docker reported an error (HTTP {code}): {Docker's message}` |
| No answer in time | `no response from Docker within {seconds} seconds` (15 for the status, 45 for an action, 8 for reading the output) |
| Anything else | `cannot reach Docker: {reason}` |

The Dashboard uses the same text. It inserts it as a text node, not through `innerHTML`, because the text can contain Docker's own message.

## 7. Frontend

| ID | Behaviour |
| --- | --- |
| Q1 | A valid new file first clears the name and label, then fills them from the file. A field the user typed in is kept; a field the user emptied counts as untouched. **Replace existing preset** is unticked, because the consent was for the previous file. |
| Q2 | The save panel says what is and is not saved. A preset with nothing left after filtering shows "no race settings" and has no Export button. The `settings` section is labelled "Race Options" on preset cards and in Preview, instead of "Server". |
| Q3 | The question before applying shows the entry list warning only when the preset or file has `entries`; `forceEntryList` alone does not replace the list. It says that admin ticks will be lost only if the live list has ticks that the preset lacks (#10). |
| Q6 | A failed import, apply or restart is shown in the dialog, which stays until closed. Successes use a toast (#10). |

### Traps

- **`replaceChildren()` turns `null` into the text "null".** `el()` skips null children, but `replaceChildren()` does not. That is why optional parts are spread from arrays.
- **Do not use a toast for a failure the user must not miss.** The next toast would overwrite the message.
- **Do not filter only in the save form.** Presets can also arrive through the API and from older files.

## 9. Known limits and existing issues

Leave these alone.

- **Old files keep their passwords on disk** until the preset is saved again or deleted. This was the user's choice (Q2a). The app no longer reads them out, but anyone with access to the data folder can.
- **`settings` values that are lists, objects or null** are dropped on import, as before, not rejected. They never reach the live file.
