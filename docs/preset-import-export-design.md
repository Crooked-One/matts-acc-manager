# Preset import/export: technical design

Status: implemented. Written against commit `1e25f60` (v0.2.7) on 2026-12-21, and revised the same day after a prototype review.

Test plan: [preset-import-export-test-plan.md](preset-import-export-test-plan.md).

Changed after QA: [preset-import-export-changes.md](preset-import-export-changes.md) takes precedence where the two differ.

Reviewed: 2026-12-26, trimmed. Sections keep their numbers. The code, the tests and the other sections are in git, also section 8, which `test_preset_transfer.py` follows: `git show bb22f79:docs/preset-import-export-design.md`.

## 1. Summary

Add an **Export** button to each saved preset and an **Import Preset** button to the Presets tab.

- Export downloads one JSON file holding the race-related parts of a preset.
- Import saves such a file as a new preset. It never changes the live configuration by itself.
- Before an import saves anything, the user is asked whether to apply the preset and restart the server, apply it only, or only import it (#10).
- Server identity, passwords, network settings and admin rights are removed on export **and again on import**.

One JSON file is enough, so there is no `.zip`. The app stores presets as a single JSON object and does not manage any binary files. This also avoids unsafe-archive handling.

### Out of scope

- Exporting the live configuration directly. The user saves it as a preset first.
- Exporting several presets at once.
- Bundling custom livery files from `cfg/cars/`. The `customCar` file name travels, but the file does not.
- Importing raw ACC config files.
- A version bump. If one is wanted at release, the version appears in `app/main.py`, `app/static/app.js` (header comment), `app/static/index.html`, `README.md` and `unraid/acc-server-manager.xml`.

## 2. Decisions

| Topic | Decision | Decided by |
| --- | --- | --- |
| `settings.json` | Only the race-related fields in section 3 travel | User |
| Server Admin flag | Always set to 0, on export and import | User |
| Balance of Performance | Included | User |
| Name already exists | Warn, and require a "Replace existing preset" tick box | User |
| Restart after import | Only on an explicit Yes, with a warning beside it | User |
| File picker filter | Yes, `accept=".json,application/json"` | Design |
| File name | `<slug>.accpreset.json` | Design |
| Nesting limit | Files nested more than 32 levels deep are rejected | Design |
| Closing the dialog after Yes | Not possible: it stays open while it works (#10) | Design |
| Name and label fields | A new file refills them, except text the user typed; always editable | User |

The picker filter improves the experience but is not a check: users can override it, and drag and drop bypasses it. The dialog therefore checks the extension, and the server checks the content. Only require the name to end in `.json`, because browsers rename repeat downloads to forms like `league.accpreset (1).json`.

## 3. What travels

| Section | Exported | Notes |
| --- | --- | --- |
| `configuration` | **Never** | Ports, connections, lobby and LAN settings |
| `settings` | Listed fields only | See below |
| `event` | All | Track, sessions, time of day, weather |
| `eventRules` | All | Race rules |
| `assistRules` | All | Assists |
| `entrylist` | All, with `isServerAdmin` set to 0 on every entry | Contains driver names and Steam IDs |
| `bop` | All | Ballast and restrictor |

**`settings` fields that travel:** `carGroup`, `safetyRatingRequirement`, `racecraftRatingRequirement`, `trackMedalsRequirement`, `isRaceLocked`, `isPrepPhaseLocked`, `shortFormationLap`, `formationLapType`, `doDriverSwapBroadcast`, `allowAutoDQ`, `randomizeTrackWhenEmpty`.

**`settings` fields that stay behind:** `serverName`, `password`, `adminPassword`, `spectatorPassword`, `maxCarSlots`, `dumpLeaderboards`, `dumpEntryList`, `ignorePrematureDisconnects`, `latencyStrategy`, `centralEntryListPath`, `configVersion`, and **any key not on the first list**.

For `settings`, use an allowlist, never a blocklist. The Advanced JSON editor can store any key, so an unknown one must stay behind by default. The other sections are copied whole, so unknown keys there do travel.

## 4. File format

UTF-8 JSON without a BOM. This is deliberately not the UTF-16 format used in `cfg/`.

```json
{
  "format": "acc-manager-preset",
  "formatVersion": 1,
  "exportedAt": "2026-12-21T16:00:00+00:00",
  "appVersion": "0.2.7",
  "preset": { "name": "league-night", "label": "League Night" },
  "configs": {
    "settings": { "carGroup": "GT3", "allowAutoDQ": 1 },
    "event": { "track": "spa", "sessions": [] },
    "entrylist": { "entries": [], "forceEntryList": 0 }
  }
}
```

- The server requires `format`, `formatVersion` and `configs`. The rest is informational; the dialog uses `preset` for prefilling.
- Any subset of the portable sections is valid, but at least one must remain after filtering.
- Raise `formatVersion` only for changes that older versions would misread. Files with a higher version are rejected.
- `configs` may be nested at most 32 levels deep. Real presets use about six.
- Non-portable values in an imported file are dropped silently, not treated as errors.

## 5. Backend

No new dependencies: `python-multipart` is already in `requirements.txt`. The existing login middleware already protects the routes.

An import writes no live file unless the user chose to apply. The check before it (`/api/presets/import/check`) answers as the import would and saves nothing (#10).

### 5.4 API contract

| Request | Result | Status |
| --- | --- | --- |
| `GET /api/presets/{slug}/export` | File download | 200 |
| | Preset not found | 404 |
| | Unreadable preset, nothing portable in it, or settings that are not valid | 422 |
| `POST /api/presets/import` and `/import/check` (multipart: `file`, `name`, `label`, `overwrite`) | `{name, slug, label, sections, replaced, has_entries}` | 200 |
| | Name exists and `overwrite` is not true | 409 |
| | Bad file, name or label, or settings that are not valid | 422 |
| | The disk refused the preset file (import only, #23) | 422, or 500 if it may have changed |
| A `POST` from a page of another origin (#91) | Refused | 403 |
| Either, without a session | `{"detail": "Not authenticated"}` | 401 |

`detail` is a plain string for errors raised by these routes, because the UI displays it directly. The exceptions are objects: settings that are not valid give `{message, problems, count}`, and a refused disk `{message, disk}`. FastAPI's own 422 for a malformed request, such as a missing `file`, holds a list instead. The dialog never sends such a request.

### 5.5 Traps to avoid

- **Do not decode uploads with `ConfigStore._decode`.** It is made for config files and replaces bad bytes instead of refusing them. `json.loads(bytes)` detects the encoding correctly.
- **Do not accept NaN or Infinity.** One stored value would make `GET /api/presets` fail for every preset. Python reads `1e999` as Infinity, so checking for the literal words is not enough.
- **Do not drop the nesting limit.** Python fails on deep nesting at a different depth for each operation. Without the limit, a file about 970 to 985 levels deep imports successfully, and then `GET /api/presets` returns 500 for every preset.
- **Do not log text from the URL.** `%0A` in the path becomes a line break and forges a second activity-log line.
- **Do not call `POST /api/presets` to import.** It takes the page's config sections rather than a file, so none of the import checks on the file run.

## 6. Frontend

The page code is in `app/static/presets.js` and `app/static/styles.css`. Build elements with the existing `el()` helper and insert imported text only as text nodes, never through `innerHTML`.

### 6.2 Export button

Add a small **Export** button to each preset card, between Preview and Apply. Leave it out when the preset has `_error` or no race settings. Give it the tooltip "Downloads race settings only. Includes driver names, nationalities and Steam IDs from the entry list."

Fetch the file and then trigger the download, so an error shows as a message and an expired session goes to the login page.

The URL holds the preset's file stem (`file` from `GET /api/presets`), not its name. A name containing `/` returns 404 even when encoded.

### 6.3 Import dialog

Put an **Import Preset** button in the header of the "Saved presets" panel, using the existing `panel-head` class. Show it even when there are no presets. It opens `openImportDialog(existingSlugs)`.

Use a native `<dialog>` appended to `document.body` and opened with `showModal()`. This provides focus trapping, Esc to close and a backdrop. Remove the element on its `close` event.

**Step 1: form**

| Element | Behaviour |
| --- | --- |
| Drop zone | Accepts a dropped file, and highlights while a file is over it. Text: "Drag a preset file here, or choose a file". |
| Choose File | A real button that opens a hidden `<input type="file" accept=".json,application/json">`. Show the chosen file name afterwards. |
| Preset Name | Required, `maxlength` 64. Reuse the `presets/<slug>.json` hint from the save form. |
| Display Label | Optional, `maxlength` 100. If blank, send `titleCase(name)`, as the save form does. |
| Replace warning | Shown only when the slug exists: "⚠ A preset named “{slug}” already exists", with an unticked **Replace existing preset** box. Untick it whenever the name changes. |
| Import | Disabled until there is a valid file and a name, and the box is ticked if shown. Also disabled while uploading. It checks the file and saves nothing yet. |
| Cancel | Closes the dialog. |
| Error line | Inside the dialog, with `role="alert"`. |

When a file is chosen or dropped:

1. If several files are dropped, show "Choose one file at a time" and keep the current selection.
2. If the name does not end in `.json` (ignoring case), or the file is over 1 MB, show an error and clear the selection.
3. Read it with `JSON.parse(await file.text())`. Copy `preset.name` and `preset.label` into their fields, except into one the user typed in, then refresh the hints. A field the user emptied counts as untouched. Untick **Replace existing preset**, because the consent was for the previous file. Ignore parse errors here, because the server gives the final answer.

On failure, stay on this step, keep everything the user entered, and show "Import failed: {reason}". On a 409, also add the slug to `existingSlugs` and show the replace warning. This covers a preset created in another tab.

**Step 2: the question**, after the check and before anything is written. It is the same dialog that **Apply** on a card opens (#10, [apply-dialog-design.md](apply-dialog-design.md)):

[ Yes, Apply and Restart ] [ No, Apply Only ] [ Import Only ] [ Cancel ]

- Give **Cancel** the initial focus, so pressing Enter by accident changes nothing.
- Closing the dialog any other way counts as Cancel.
- Yes is disabled when the server is not running.

**Step 3: the work**, in this order, each step only after the one before it worked: `POST /api/presets/import`, `POST /api/presets/{slug}/apply`, then `POST /api/docker` with `{"action": "restart"}`.

After an apply, clear `loadedData` so the editor tabs reload. Do this also when apply failed with a status of 500 or above or with no answer, because some sections may have changed. Below 500 no live file changed, so the tabs keep their edits.

| Outcome | Message |
| --- | --- |
| Apply and restart succeed | Close the dialog and toast "“{label}” is now active. The server is restarting." |
| Apply fails | In the dialog: that the preset was imported, and whether settings changed. The server was not restarted. |
| Restart fails | "The preset was imported and applied, but the restart was not confirmed: {reason}. Check the server status on the Dashboard." |

A failed restart arrives as HTTP 200 with `ok: false`, so check `res.ok`. On a timeout `error` can be an empty string; use "no response from Docker" as the reason.

### 6.4 Traps to avoid

- **Toasts are hidden behind an open modal dialog.** Show errors inside the dialog, and toast only after closing it.
- **A file dropped outside the drop zone makes the browser open it**, leaving the app. While the dialog is open, call `preventDefault()` on `dragover` and `drop` at the `window` level. Remove those listeners on close.
- **The user can close the dialog during an upload.** The upload is only the check, so if the dialog is closed when the response arrives, do nothing: nothing was saved.
- **Esc cannot be blocked for good**, because browsers let a second press through. While the dialog is working, open it again if it was closed.
- **Choosing the same file twice fires no `change` event.** Reset the input's `value` after reading the file.
- **The `.hidden` class is a plain `display: none`.** Any class defined later in the stylesheet that sets `display` overrides it. Give new elements that use `.hidden` no `display` rule of their own.

### 6.5 Styles

Style the dialog like `.panel`, using the existing colour variables: width `min(520px, calc(100vw - 28px))` (600px while it asks the question), a dark `::backdrop`, a dashed border on the drop zone, and `--accent` while dragging. Below 760px, stack the buttons and check that the dialog scrolls on a phone.

## 7. How activation behaves

Applying a preset merges it into the live files, section by section and key by key. That is existing behaviour and needs no change. It has these consequences:

- The importing server keeps its own name, passwords, ports and car slots, because the imported preset does not contain them.
- A section missing from the file is left alone. For example, if the source preset had no entry list, the importing server's entry list stays in force.
- Lists are replaced, not combined. Imported `entries` and `sessions` replace the current ones, including any admin flags on current entries. The user re-ticks admins in the Entry List tab.
- The app does not record which preset is active. "Active" means its values have been written to `cfg/`.
- Applying is all-or-nothing: every section is read and checked before any is written (#3), and the files are replaced all or none (#23). If the disk also refuses to put old files back, the answer names what changed.
- Restarting a stopped container starts it.

## 10. Existing issues nearby

These are already in the code. Do not fix them as part of this feature.

- **Names without any A–Z letters or digits**, such as `日本`, all get the slug `preset`, so a second one is reported as a clash.
