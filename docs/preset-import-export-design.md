# Preset import/export: technical design

Status: ready to implement. Written against commit `1e25f60` (v0.2.7) on 2026-12-21, and revised the same day after a prototype review.

Test plan: [preset-import-export-test-plan.md](preset-import-export-test-plan.md).

Changed after QA: [preset-import-export-changes.md](preset-import-export-changes.md) takes precedence where the two differ.

## 1. Summary

Add an **Export** button to each saved preset and an **Import Preset** button to the Presets tab.

- Export downloads one JSON file holding the race-related parts of a preset.
- Import saves such a file as a new preset. It never changes the live configuration by itself.
- After a successful import, the user is asked whether to make the preset active, which applies it and restarts the server.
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
| Closing the dialog after Yes | Does not cancel; the outcome is shown as a toast | Design |
| Name and label fields | Prefilled from the file if still empty; always editable | Design |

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

The code blocks below can be applied by script instead of retyped: `python3 docs/qa_run.py apply docs/preset-import-export-design.md`. Blocks for existing files hold search/replace pairs.

No new dependencies: `python-multipart` is already in `requirements.txt`. The existing login middleware already protects both routes.

### 5.1 New file: `app/preset_transfer.py`

This code was run and tested in a scratch copy of the app (see section 8).

```python file=app/preset_transfer.py
"""Portable preset files: build them for export, check them on import.

A portable file holds only race-related values. Server identity, passwords,
network settings and admin rights are removed on export AND again on import,
because an imported file may be hand-edited or come from someone else.
"""
from __future__ import annotations

import datetime as dt
import json
from typing import Any

FORMAT = "acc-manager-preset"
FORMAT_VERSION = 1
FILE_SUFFIX = ".accpreset.json"
MAX_IMPORT_BYTES = 1024 * 1024
MAX_DEPTH = 32  # real presets use about six levels
MAX_NAME_LEN = 64
MAX_LABEL_LEN = 100

# Sections that may travel. "configuration" (ports, lobby) is never portable.
PORTABLE_SECTIONS = ("settings", "event", "eventRules", "assistRules", "entrylist", "bop")

# settings.json mixes identity and race options, so only these keys travel.
# This is an allowlist: a key nobody has reviewed stays on the server.
PORTABLE_SETTINGS = frozenset({
    "carGroup", "safetyRatingRequirement", "racecraftRatingRequirement",
    "trackMedalsRequirement", "isRaceLocked", "isPrepPhaseLocked",
    "shortFormationLap", "formationLapType", "doDriverSwapBroadcast",
    "allowAutoDQ", "randomizeTrackWhenEmpty",
})


def _object_list(section: str, key: str, value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list) or not all(isinstance(v, dict) for v in value):
        raise ValueError(f"{section}: '{key}' must be a list of objects")
    return value


def portable_configs(configs: Any) -> dict[str, dict[str, Any]]:
    """Return a new dict with only the portable values. The input is not changed."""
    if not isinstance(configs, dict):
        raise ValueError("'configs' must be an object")
    out: dict[str, dict[str, Any]] = {}
    for section in PORTABLE_SECTIONS:
        if section not in configs:
            continue
        values = configs[section]
        if not isinstance(values, dict):
            raise ValueError(f"{section}: must be an object")
        if "_error" in values:  # marker left by ConfigStore.read_all_present()
            continue
        if section == "settings":
            clean = {k: v for k, v in values.items()
                     if k in PORTABLE_SETTINGS and isinstance(v, (str, int, float))}
        else:
            clean = dict(values)
        if section == "event" and "sessions" in clean:
            _object_list(section, "sessions", clean["sessions"])
        if section in ("entrylist", "bop") and "entries" in clean:
            entries = _object_list(section, "entries", clean["entries"])
            if section == "entrylist":
                for entry in entries:
                    if "drivers" in entry:
                        _object_list(section, "drivers", entry["drivers"])
                clean["entries"] = [{**e, "isServerAdmin": 0} for e in entries]
        if clean:
            out[section] = clean
    return out


def _too_deep(value: Any) -> bool:
    """True if lists/objects are nested more than MAX_DEPTH levels. Not recursive."""
    level = [value]
    for _ in range(MAX_DEPTH + 1):
        level = [v for v in level if isinstance(v, (dict, list))]
        if not level:
            return False
        level = [child for v in level for child in (v.values() if isinstance(v, dict) else v)]
    return True


def build_export(preset: Any, app_version: str) -> bytes:
    if not isinstance(preset, dict):
        raise ValueError("the preset file is damaged")
    configs = portable_configs(preset.get("configs"))
    if not configs:
        raise ValueError("this preset has no race settings to export")
    name = str(preset.get("name") or "")
    doc = {
        "format": FORMAT,
        "formatVersion": FORMAT_VERSION,
        "exportedAt": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "appVersion": app_version,
        "preset": {"name": name, "label": str(preset.get("label") or name)},
        "configs": configs,
    }
    return json.dumps(doc, indent=2, ensure_ascii=False).encode("utf-8")


def parse_import(raw: bytes) -> dict[str, dict[str, Any]]:
    """Check an uploaded file and return its portable configs, or raise ValueError."""
    if len(raw) > MAX_IMPORT_BYTES:
        raise ValueError("the file is too large (limit 1 MB)")
    try:
        doc = json.loads(raw)  # detects UTF-8 / UTF-16; do not use ConfigStore._decode
    except (ValueError, RecursionError) as e:
        raise ValueError("the file is not valid JSON") from e
    if not isinstance(doc, dict) or doc.get("format") != FORMAT:
        raise ValueError("this is not an ACC Manager preset file")
    version = doc.get("formatVersion")
    if type(version) is not int or version < 1:
        raise ValueError("the file has no valid format version")
    if version > FORMAT_VERSION:
        raise ValueError("this file was made by a newer version of ACC Manager — update this server first")
    if _too_deep(doc.get("configs")):  # see section 5.5
        raise ValueError("the file is nested too deeply")
    configs = portable_configs(doc.get("configs"))
    if not configs:
        raise ValueError("the file contains no race settings")
    try:
        # Same encoder settings as PresetStore.save(); also rejects NaN/Infinity,
        # which would otherwise break GET /api/presets for every preset.
        json.dumps(configs, indent=2, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except ValueError as e:
        raise ValueError("the file contains values that cannot be stored") from e
    return configs


def clean_text(value: str, field: str, limit: int) -> str:
    """Collapse whitespace (newlines would forge activity-log lines) and cap length."""
    text = " ".join(value.split())
    if len(text) > limit:
        raise ValueError(f"{field} must be at most {limit} characters")
    return text
```

### 5.2 `app/preset_store.py`

Add one method to `PresetStore`. Leave `save()` unchanged.

```python file=app/preset_store.py
<<<<<<<
    def list(self) -> list[dict[str, Any]]:
=======
    def exists(self, name: str) -> bool:
        return self._path(name).is_file()

    def list(self) -> list[dict[str, Any]]:
>>>>>>>
```

### 5.3 `app/main.py`

Extend the imports, then add both routes to the presets section.

```python file=app/main.py
<<<<<<<
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
=======
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
>>>>>>>
<<<<<<<
from .preset_store import PresetStore
=======
from .preset_store import PresetStore, slugify
from .preset_transfer import (
    FILE_SUFFIX, MAX_IMPORT_BYTES, MAX_LABEL_LEN, MAX_NAME_LEN,
    build_export, clean_text, parse_import,
)
>>>>>>>
<<<<<<<
@app.post("/api/presets")
=======
@app.get("/api/presets/{name}/export")
def presets_export(name: str, request: Request):
    """Download a preset as a portable file with server-specific values removed."""
    try:
        content = build_export(presets.get(name), APP_VERSION)
    except FileNotFoundError as e:
        raise HTTPException(404, "Preset not found") from e
    except ValueError as e:  # includes unparseable preset files
        raise HTTPException(422, f"Cannot export this preset: {e}") from e
    # Log the slug: the name comes from the URL and may contain line breaks.
    activity.record("exported preset", detail=slugify(name), user=_user(request))
    return Response(
        content,
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="{slugify(name)}{FILE_SUFFIX}"',
            "Cache-Control": "no-store",
        },
    )


@app.post("/api/presets/import")
def presets_import(
    request: Request,
    file: UploadFile = File(...),
    name: str = Form(""),
    label: str = Form(""),
    overwrite: bool = Form(False),
):
    """Save an uploaded portable file as a preset. Never touches the live config."""
    try:
        name = clean_text(name, "Preset Name", MAX_NAME_LEN)
        label = clean_text(label, "Display Label", MAX_LABEL_LEN) or name
        if not name:
            raise ValueError("Give the preset a name")
        configs = parse_import(file.file.read(MAX_IMPORT_BYTES + 1))
        errors = [err for section, values in configs.items() for err in store.validate(section, values)]
        if errors:
            raise ValueError("; ".join(errors))
        replacing = presets.exists(name)
        if replacing and not overwrite:
            raise HTTPException(409, f"A preset named “{slugify(name)}” already exists")
        presets.save({"name": name, "label": label, "configs": configs})
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    activity.record("imported preset", detail=name, user=_user(request))
    return {"name": name, "slug": slugify(name), "label": label,
            "sections": list(configs), "replaced": replacing}


@app.post("/api/presets")
>>>>>>>
```

### 5.4 API contract

| Request | Result | Status |
| --- | --- | --- |
| `GET /api/presets/{slug}/export` | File download | 200 |
| | Preset not found | 404 |
| | Unreadable preset, or nothing portable in it | 422 |
| `POST /api/presets/import` (multipart: `file`, `name`, `label`, `overwrite`) | `{name, slug, label, sections, replaced}` | 200 |
| | Name exists and `overwrite` is not true | 409 |
| | Bad file, name or label | 422 |
| Either, without a session | `{"detail": "Not authenticated"}` | 401 |

`detail` is always a plain string for errors raised by these routes, because the UI displays it directly. FastAPI's own 422 for a malformed request, such as a missing `file`, holds a list instead. The dialog never sends such a request.

### 5.5 Traps to avoid

- **Do not decode uploads with `ConfigStore._decode`.** It reads UTF-8 that starts with `{` and a newline as UTF-16, which can garble the file when its byte length is even. `json.loads(bytes)` detects the encoding correctly.
- **Do not accept NaN or Infinity.** One stored value would make `GET /api/presets` fail for every preset. Python reads `1e999` as Infinity, so checking for the literal words is not enough.
- **Do not drop the nesting limit.** Python fails on deep nesting at a different depth for each operation. Without the limit, a file about 970 to 985 levels deep imports successfully, and then `GET /api/presets` returns 500 for every preset.
- **Do not log text from the URL.** `%0A` in the path becomes a line break and forges a second activity-log line.
- **Do not call `POST /api/presets` to import.** It takes the page's config sections rather than a file, so none of the import checks on the file run.

## 6. Frontend

All changes are in `app/static/app.js` and `app/static/styles.css`. Build elements with the existing `el()` helper and insert imported text only as text nodes, never through `innerHTML`.

### 6.1 `api()` helper

Attach the status so the dialog can recognise a 409. This is the only change to the helper:

```js
if (!r.ok) {
  const err = new Error(body.detail || body.error || `HTTP ${r.status}`);
  err.status = r.status;
  throw err;
}
```

For the upload, pass `headers: {}` so the default JSON content type is not sent. The browser then sets the multipart boundary itself:

```js
const fd = new FormData();
fd.append("file", file);
fd.append("name", name);
fd.append("label", label);
fd.append("overwrite", String(overwrite));
const res = await api("/api/presets/import", { method: "POST", body: fd, headers: {} });
```

### 6.2 Export button

Add a small **Export** button to each preset card, between Preview and Apply. Leave it out when the preset has `_error` or no `configs`. Give it the tooltip "Downloads race settings only. Includes driver names and Steam IDs from the entry list."

Fetch the file and then trigger the download, so an error shows as a message and an expired session goes to the login page:

```js
async function exportPreset(p) {
  const slug = presetSlug(p.name);
  try {
    const r = await fetch(`/api/presets/${slug}/export`);
    if (r.status === 401) { window.location.href = "/login"; return; }
    if (!r.ok) {
      const body = await r.json().catch(() => ({}));
      throw new Error(body.detail || `HTTP ${r.status}`);
    }
    const url = URL.createObjectURL(await r.blob());
    const a = el("a", { href: url, download: `${slug}.accpreset.json` });
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
    toast(`Exported “${p.label || p.name}”`, "ok");
  } catch (e) { toast("Export failed: " + e.message, "err"); }
}
```

Use the slug in the URL, not the raw name. A name containing `/` returns 404 even when encoded.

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
| Import | Disabled until there is a valid file and a name, and the box is ticked if shown. Also disabled while uploading. |
| Cancel | Closes the dialog. |
| Error line | Inside the dialog, with `role="alert"`. |

When a file is chosen or dropped:

1. If several files are dropped, show "Choose one file at a time" and keep the current selection.
2. If the name does not end in `.json` (ignoring case), or the file is over 1 MB, show an error and clear the selection.
3. Read it with `JSON.parse(await file.text())`. If `preset.name` or `preset.label` is a string, copy it into its field only if that field is empty, then refresh the hints. Ignore parse errors here, because the server gives the final answer.

On failure, stay on this step, keep everything the user entered, and show "Import failed: {reason}". On a 409, also add the slug to `existingSlugs` and show the replace warning. This covers a preset created in another tab.

**Step 2: result**

On success, call `loadPresets()` and replace the dialog content with:

> **Preset imported**
>
> “League Night” was saved to your presets. *(or "replaced the existing preset")*
>
> Would you like to make it the active configuration?
>
> ⚠ Selecting Yes will restart the server. Anyone connected will be disconnected and the current session will end.
>
> [ No ] [ Yes, Apply and Restart ]

- Give **No** the initial focus, so pressing Enter by accident does not restart the server.
- Closing the dialog any other way counts as No, until Yes is pressed.

**Step 3: only after Yes**

Disable both buttons, show "Applying and restarting…", then run these in order:

1. `POST /api/presets/{slug}/apply`, using the `slug` from the import response.
2. Clear `loadedData`, as `applyPreset()` does, so the editor tabs reload. Do this even if apply failed, because some sections may have changed.
3. If apply succeeded, `POST /api/docker` with `{"action": "restart"}`.
4. `setTimeout(loadDockerStatus, 1500)`, as the existing restart button does.

Closing the dialog now does not cancel anything: finish the remaining steps and show the outcome below as a toast. Do not try to block Esc, because browsers let a second press through.

| Outcome | Message |
| --- | --- |
| Both succeed | Close the dialog and toast "“{label}” is now active. The server is restarting." |
| Apply fails | "The preset was imported, but applying it failed: {reason}. Some settings may already have changed. The server was not restarted." |
| Restart fails | "The preset is now the active configuration, but the restart was not confirmed: {reason}. Check the server status on the Dashboard." |

Show failures in the dialog with a single **Close** button. A failed restart arrives as HTTP 200 with `ok: false`, so check `res.ok`. On a timeout `error` can be an empty string; use "no response from Docker" as the reason.

### 6.4 Traps to avoid

- **Toasts are hidden behind an open modal dialog.** Show errors inside the dialog, and toast only after closing it.
- **A file dropped outside the drop zone makes the browser open it**, leaving the app. While the dialog is open, call `preventDefault()` on `dragover` and `drop` at the `window` level. Remove those listeners on close.
- **The user can close the dialog during an upload.** If it is closed when the response arrives, reload the preset list and show the result as a toast. Do not reopen it or offer activation.
- **Choosing the same file twice fires no `change` event.** Reset the input's `value` after reading the file.
- **The `.hidden` class is a plain `display: none`.** Any class defined later in the stylesheet that sets `display` overrides it. Give new elements that use `.hidden` no `display` rule of their own.

### 6.5 Styles

Style the dialog like `.panel`, using the existing colour variables: width `min(520px, calc(100vw - 28px))`, a dark `::backdrop`, a dashed border on the drop zone, and `--accent` while dragging. Below 760px, stack the buttons and check that the dialog scrolls on a phone.

## 7. How activation behaves

Applying a preset merges it into the live files, section by section and key by key. That is existing behaviour and needs no change. It has these consequences:

- The importing server keeps its own name, passwords, ports and car slots, because the imported preset does not contain them.
- A section missing from the file is left alone. For example, if the source preset had no entry list, the importing server's entry list stays in force.
- Lists are replaced, not combined. Imported `entries` and `sessions` replace the current ones, including any admin flags on current entries. The user re-ticks admins in the Entry List tab.
- The app does not record which preset is active. "Active" means its values have been written to `cfg/`.
- Applying is not all-or-nothing. If one live file is corrupt, the sections before it are already written when apply fails (see section 10).
- Restarting a stopped container starts it.

## 8. Tests

Add `test_preset_transfer.py` in the repo root, using `unittest` and `fastapi.testclient.TestClient`. Set `ACC_DATA_DIR` to a temporary folder and `DOCKER_SOCKET` to a path that does not exist **before** importing `app.main`, because the module reads them on import. Run it with `.venv/bin/python test_preset_transfer.py`.

| Case | Expected |
| --- | --- |
| Export a preset with distinctive secrets in `serverName`, all three passwords, `centralEntryListPath`, an unknown `settings` key and `udpPort` | None of them appear anywhere in the response |
| Export with `isServerAdmin: 1` | The file has 0 |
| Export with `bop: {"_error": …}` | `bop` is left out |
| Export headers | Attachment, named `<slug>.accpreset.json` |
| Export a missing / unreadable preset | 404 / 422 |
| Export a preset file that holds `[]` | 422 |
| Export with `%0A` in the URL name | One line in the activity log |
| Import only | Live `cfg/` files are unchanged |
| Export, import, apply on a server with its own name and passwords | Track and car group change; name, passwords and car slots do not |
| Import a hand-edited file with `adminPassword`, `configuration` and `isServerAdmin: 1` | 200, with those values removed |
| Existing name without / with `overwrite=true` | 409 / 200 with `replaced: true` |
| Same name in different case | 409 |
| Empty file, zip file, `[]`, other JSON, `formatVersion` 2 or `true`, network settings only | 422 |
| `NaN`, `1e999`, `\ud800` | 422, and `GET /api/presets` still works |
| `configs` nested 32 levels, counting `configs` itself | 200 |
| `configs` nested 33, 975 and 100,000 levels | 422, and `GET /api/presets` still works |
| `sessions` is text, `entries` is `[null]`, `drivers` is null | 422 |
| File over 1 MB, blank name, 65-character name | 422 |
| UTF-8 of odd and even length, UTF-8 with BOM, UTF-16 | 200 |
| Newline in the preset name | One line in the activity log |
| Either route without a session | 401 |

Then follow the [test plan](preset-import-export-test-plan.md). It uses `docs/qa_server.py`, which runs a disposable copy of the app with test data and a fake Docker. In the browser, at minimum:

1. Export downloads the file straight away.
2. Import works by picker and by drag and drop, using mouse and keyboard.
3. A non-JSON file and a file dropped outside the zone are both handled.
4. A name clash shows the warning and needs the tick box.
5. **No** leaves the live configuration unchanged.
6. **Yes** applies the preset and restarts. Without Docker, the "restart was not confirmed" message appears.
7. Closing the dialog after **Yes** still shows the outcome.
8. The dialog is usable at 375px wide.

**Verified so far:** the backend code in section 5 was built in a scratch copy of the app and passes the command-line export, import and apply checks in the test plan (groups B to D). `test_preset_transfer.py` has not been written. The frontend has not been built or run, and restarting a real container has not been tested.

## 9. Documentation

Extend the **Presets** bullet in `README.md` to say that presets can be exported and imported, that server name, passwords and network settings are never included, and that exported files contain driver names and Steam IDs.

## 10. Existing issues nearby

These are already in the code. Do not fix them as part of this feature.

- **Race-only weekends pass validation.** `ConfigStore.validate` looks for `"race"`, but the app stores `"R"`. An imported race-only weekend is therefore accepted, although the app's own text says the server will not start with one.
- **Presets with `/` in the name** can be saved but not applied or deleted from the UI.
- **A preset saved while a config file is corrupt** stores an `_error` marker for that section, and applying that preset writes the marker into the live file. Exports leave such sections out.
- **Apply stops partway if a live file is corrupt.** `presets_apply` returns a 500 after writing the earlier sections. Copies of the overwritten files are in `cfg-backups/`.
- **Names without any A–Z letters or digits**, such as `日本`, all get the slug `preset`, so a second one is reported as a clash.

## 11. Definition of done

- The behaviour in sections 3 to 7 is in place, with the automated tests passing and the browser checks done.
- `README.md` is updated and no dependencies are added.
- Existing save, preview, apply and delete behaviour is unchanged.
