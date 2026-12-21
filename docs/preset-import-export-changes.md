# Preset import/export: technical change document

Status: ready to implement. Written against commit `7487786` (branch `preset-import-export`) on 2026-12-21, after a QA run of that commit.

Changes [preset-import-export-design.md](preset-import-export-design.md), called "the design" below. Where the two disagree, this document wins. Test plan: [preset-import-export-test-plan.md](preset-import-export-test-plan.md), already updated for these changes.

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
| Q3 | Medium | "Yes, apply and restart" replaced the live entry list and cleared all admin ticks without saying so | Say so in the dialog when the file has an entry list |
| Q4 | Medium | A preset with `/` in its name could not be applied or deleted in the UI | Both buttons use the slug, as Export does |
| Q5 | Low | Values of the wrong type, such as `"carGroup": 7` or `"track": null`, imported and could reach the live files | Reject the file with 422 |
| Q6 | Low | "Restart was not confirmed" disappeared after 3.5 seconds if the dialog had been closed | Failures stay until dismissed |
| Q7 | Low | Docker failures showed raw library text with a web link | Short, plain reasons |
| Q8 | Low | The save form allowed names that import then refuses | Same limits when saving: 64 for the name, 100 for the label |

### What this means for users

- Applying a preset can no longer change the server name, join password or car slots for one event.
- Per the app's own help text, race rules and assists only take effect on a server with a join password. Presets do not carry one, so the receiving server needs its own.
- Applying an **imported** preset later, from its card, also clears admin ticks. Only the import dialog warns about this; Preview shows that `entries` will change.

## 3. How to implement

1. Run `python3 docs/qa_run.py apply docs/preset-import-export-changes.md` on a checkout that contains `7487786`. It applies every code block below, or nothing if one does not fit. Do not retype the code.
2. If a block does not fit because the file has moved on, make that change by hand and keep its behaviour.
3. Run the test plan.

| File | Change |
| --- | --- |
| `app/preset_transfer.py` | `race_configs()` (Q2); type checks on import (Q5) |
| `app/preset_store.py` | Filter on save and on load (Q2) |
| `app/main.py` | Length limits when saving (Q8) |
| `app/docker_ctl.py` | Plain error text (Q7) |
| `app/static/app.js`, `app/static/styles.css` | Dialog, buttons and messages (Q1, Q3, Q4, Q6, Q8) |
| `test_preset_transfer.py`, `README.md`, the design | Tests and documentation |

No new dependencies, routes or status codes.

## 4. Presets hold race settings only (Q2)

The filter sits in `PresetStore`, so saving, listing, applying and exporting all share it. As a result, `GET /api/presets` no longer sends stored passwords to the browser, and Preview needs no change.

`race_configs()` is deliberately different from `portable_configs()`:

| | `race_configs()` | `portable_configs()` |
| --- | --- | --- |
| Used for | Every preset saved or loaded | Export and import files |
| Server values | Removed | Removed |
| Admin ticks | **Kept** | Cleared |
| Malformed section | Skipped | Error |

It also skips sections holding an `_error` marker, which fixes the third existing issue in section 10 of the design.

```python file=app/preset_transfer.py
<<<<<<<
"""Portable preset files: build them for export, check them on import.
=======
"""What a preset may hold, and portable preset files for export and import.
>>>>>>>
<<<<<<<
def _object_list(section: str, key: str, value: Any) -> list[dict[str, Any]]:
=======
# Expected types of the values ACC reads, checked on import. Keys not listed pass.
TEXT_KEYS = frozenset({
    "carGroup", "track", "metaData", "sessionType", "customCar",
    "firstName", "lastName", "shortName", "playerID",
})
NUMBER_KEYS = (PORTABLE_SETTINGS - TEXT_KEYS) | frozenset({
    # event and its sessions
    "ambientTemp", "cloudLevel", "rain", "weatherRandomness", "preRaceWaitingTimeSeconds",
    "sessionOverTimeSeconds", "postQualySeconds", "postRaceSeconds",
    "hourOfDay", "dayOfWeekend", "timeMultiplier", "sessionDurationMinutes",
    # eventRules
    "qualifyStandingType", "pitWindowLengthSec", "driverStintTimeSec", "mandatoryPitstopCount",
    "maxTotalDrivingTime", "maxDriversCount", "isRefuellingAllowedInRace", "isRefuellingTimeFixed",
    "isMandatoryPitstopRefuellingRequired", "isMandatoryPitstopTyreChangeRequired",
    "isMandatoryPitstopSwapDriverRequired", "tyreSetCount",
    # assistRules
    "stabilityControlLevelMax", "disableAutosteer", "disableAutoLights", "disableAutoWiper",
    "disableAutoEngineStart", "disableAutoPitLimiter", "disableAutoGear", "disableAutoClutch",
    "disableIdealLine",
    # entrylist and bop
    "forceEntryList", "raceNumber", "forcedCarModel", "overrideDriverInfo", "defaultGridPosition",
    "overrideCarModelForCustomCar", "driverCategory", "carModel", "ballastKg", "restrictor",
})


def race_configs(configs: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Return only the race settings: what any preset on this server may hold.

    Unlike portable_configs() this keeps admin ticks, because the preset stays on
    this server, and it skips malformed sections instead of raising.
    """
    out: dict[str, dict[str, Any]] = {}
    for section in PORTABLE_SECTIONS:
        values = configs.get(section)
        if not isinstance(values, dict) or "_error" in values:
            continue
        if section == "settings":
            values = {k: v for k, v in values.items() if k in PORTABLE_SETTINGS}
        if values:
            out[section] = values
    return out


def check_types(configs: dict[str, dict[str, Any]]) -> None:
    """Raise ValueError if a known setting has the wrong type. Call after portable_configs()."""
    for section, values in configs.items():
        rows = [values]
        if section == "event":
            rows += values.get("sessions", [])
        elif section in ("entrylist", "bop"):
            rows += values.get("entries", [])
        if section == "entrylist":
            rows += [d for entry in values.get("entries", []) for d in entry.get("drivers", [])]
        for row in rows:
            for key, value in row.items():
                if key in TEXT_KEYS and not isinstance(value, str):
                    raise ValueError(f"{section}: '{key}' must be text")
                # bool counts as a number: the app's own defaults use true/false for some
                if key in NUMBER_KEYS and not isinstance(value, (int, float)):
                    raise ValueError(f"{section}: '{key}' must be a number")


def _object_list(section: str, key: str, value: Any) -> list[dict[str, Any]]:
>>>>>>>
<<<<<<<
    if not configs:
        raise ValueError("the file contains no race settings")
=======
    if not configs:
        raise ValueError("the file contains no race settings")
    check_types(configs)
>>>>>>>
```

```python file=app/preset_store.py
<<<<<<<
    "settings": {"serverName": "...", ...},
=======
    "settings": {"carGroup": "GT3", ...},
>>>>>>>
<<<<<<<
Only the sections/keys present are applied; the rest of the server's current
config is left untouched (shallow merge per section). created_at/updated_at
are maintained by save() and survive overwrites.
"""
=======
Only the sections/keys present are applied; the rest of the server's current
config is left untouched (shallow merge per section). created_at/updated_at
are maintained by save() and survive overwrites.

Presets hold race settings only. Server name, passwords, car slots and network
settings are removed on save, and ignored in older files that still have them.
"""
>>>>>>>
<<<<<<<
from .config_store import CONFIG_FILES, ConfigStore
=======
from .config_store import CONFIG_FILES, ConfigStore
from .preset_transfer import race_configs
>>>>>>>
<<<<<<<
    def exists(self, name: str) -> bool:
        return self._path(name).is_file()
=======
    def exists(self, name: str) -> bool:
        return self._path(name).is_file()

    @staticmethod
    def _load(p: Path) -> Any:
        preset = json.loads(ConfigStore._decode(p.read_bytes()))
        if isinstance(preset, dict) and isinstance(preset.get("configs"), dict):
            preset["configs"] = race_configs(preset["configs"])
        return preset
>>>>>>>
<<<<<<<
                out.append(json.loads(ConfigStore._decode(p.read_bytes())))
=======
                out.append(self._load(p))
>>>>>>>
<<<<<<<
            raise FileNotFoundError(name)
        return json.loads(ConfigStore._decode(p.read_bytes()))
=======
            raise FileNotFoundError(name)
        return self._load(p)
>>>>>>>
<<<<<<<
                raise ValueError(f"unknown config section '{section}'")
=======
                raise ValueError(f"unknown config section '{section}'")
        preset["configs"] = race_configs(configs)
        if not preset["configs"]:
            raise ValueError("there are no race settings to save")
>>>>>>>
```

## 5. Limits when saving (Q8)

The save form and `POST`/`PUT /api/presets` now use the limits that import already has. `clean_text()` also collapses line breaks, so a saved name can no longer add a second line to the activity log.

```python file=app/main.py
<<<<<<<
@app.post("/api/presets")
def presets_create(body: PresetBody, request: Request):
    try:
        result = presets.save(body.model_dump())
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    activity.record("saved preset", detail=body.name, user=_user(request))
    return result
=======
def _save_preset(body: PresetBody, action: str, request: Request) -> dict:
    try:
        name = clean_text(body.name, "Preset Name", MAX_NAME_LEN)
        label = clean_text(body.label, "Display Label", MAX_LABEL_LEN) or name
        result = presets.save({"name": name, "label": label, "configs": body.configs})
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    activity.record(action, detail=name, user=_user(request))
    return result


@app.post("/api/presets")
def presets_create(body: PresetBody, request: Request):
    return _save_preset(body, "saved preset", request)
>>>>>>>
<<<<<<<
def presets_update(name: str, body: PresetBody, request: Request):
    try:
        result = presets.save(body.model_dump())
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    activity.record("updated preset", detail=body.name, user=_user(request))
    return result
=======
def presets_update(name: str, body: PresetBody, request: Request):
    return _save_preset(body, "updated preset", request)
>>>>>>>
```

Presets already saved with a longer name still export. The import dialog shortens the prefilled name to fit (section 7).

## 6. Docker errors (Q7)

| Situation | `error` returned |
| --- | --- |
| No such container | `container “{name}” not found` |
| Docker answers with another error | `Docker reported an error (HTTP {code}): {Docker's message}` |
| No answer in time | `no response from Docker within 15 seconds` |
| Anything else | `cannot reach Docker: {reason}` |

The Dashboard uses the same text. It inserted the error through `innerHTML`, so section 7 also changes that to a text node, because the text can now contain Docker's own message.

```python file=app/docker_ctl.py
<<<<<<<
ACTIONS = ("start", "stop", "restart")
=======
ACTIONS = ("start", "stop", "restart")
TIMEOUT_SECONDS = 15
>>>>>>>
<<<<<<<
            timeout=15.0,
        )
=======
            timeout=TIMEOUT_SECONDS,
        )

    def _explain(self, e: httpx.HTTPError) -> str:
        """A short reason to show to the user."""
        if isinstance(e, httpx.TimeoutException):
            return f"no response from Docker within {TIMEOUT_SECONDS} seconds"
        if isinstance(e, httpx.HTTPStatusError):
            if e.response.status_code == 404:
                return f"container “{self.container}” not found"
            try:
                message = str(e.response.json()["message"])[:200]
            except (ValueError, KeyError, TypeError):
                message = ""
            return f"Docker reported an error (HTTP {e.response.status_code})" + (f": {message}" if message else "")
        return "cannot reach Docker" + (f": {e}" if str(e) else "")
>>>>>>>
<<<<<<<
                    "running": state.get("Running", False),
                }
=======
                    "running": state.get("Running", False),
                }
        except httpx.HTTPError as e:
            return {"ok": False, "error": self._explain(e)}
>>>>>>>
<<<<<<<
                return {"ok": True, "action": action}
=======
                return {"ok": True, "action": action}
        except httpx.HTTPError as e:
            return {"ok": False, "error": self._explain(e)}
>>>>>>>
```

## 7. Frontend

| ID | Behaviour |
| --- | --- |
| Q1 | A valid new file first clears the name and label, then fills them from the file. A field the user typed in is kept; a field the user emptied counts as untouched. **Replace existing preset** is unticked, because the consent was for the previous file. |
| Q2 | The save panel says what is and is not saved. A preset with nothing left after filtering shows "no race settings" and has no Export button. The `settings` section is labelled "Race Options" on preset cards and in Preview, instead of "Server". |
| Q3 | The result step shows the entry list warning only when `sections` in the import response contains `entrylist`. |
| Q4 | Apply and Delete use `presetSlug()`. |
| Q6 | `notice()` shows a message at the top of the page with a **Dismiss** button. It is used for a failed import, apply or restart when the dialog is already closed. Successes still use a toast. Several notices stack. |
| Q8 | `maxlength` on both save fields. |

Message for Q3: "⚠ This preset has an entry list. It will replace your current one, and all Server Admin ticks will be cleared. To restore them, tick your admins again in the Entry List tab and restart."

```js file=app/static/app.js
<<<<<<<
async function api(path, opts = {}) {
=======
/* A failure the user must not miss: unlike a toast, it stays until dismissed. */
function notice(msg) {
  let box = $("#notices");
  if (!box) { box = el("div", { id: "notices" }); document.body.appendChild(box); }
  const n = el("div", { class: "notice", role: "alert" }, el("span", {}, msg),
    el("button", { type: "button", class: "small", onclick: () => n.remove() }, "Dismiss"));
  box.appendChild(n);
}

async function api(path, opts = {}) {
>>>>>>>
<<<<<<<
      box.innerHTML = `<span class="dot warn"></span>${s.error}${s.hint ? " — " + s.hint : ""}`;
=======
      box.replaceChildren(el("span", { class: "dot warn" }), `${s.error}${s.hint ? " — " + s.hint : ""}`);
>>>>>>>
<<<<<<<
function sectionLabel(file) {
=======
function sectionLabel(file) {
  if (file === "settings") return "Race Options"; // presets leave out the server values of that tab
>>>>>>>
<<<<<<<
    "Snapshots the server's current config files. Applying a preset merges its sections into the live config."));
=======
    "Saves the current race settings: race weekend, rules, assists, entry list, balance of performance and race options. Server name, passwords, car slots and network settings stay with the server."));
>>>>>>>
<<<<<<<
  const nameInput = el("input", { type: "text", placeholder: "preset name, e.g. league-night" });
  const labelInput = el("input", { type: "text", placeholder: "display label, e.g. League Night" });
=======
  const nameInput = el("input", { type: "text", maxlength: "64", placeholder: "preset name, e.g. league-night" });
  const labelInput = el("input", { type: "text", maxlength: "100", placeholder: "display label, e.g. League Night" });
>>>>>>>
<<<<<<<
  const saveBtn = el("button", { class: "primary" }, "💾 Save current server config as preset");
=======
  const saveBtn = el("button", { class: "primary" }, "💾 Save current race settings as preset");
>>>>>>>
<<<<<<<
    if (sections.length) bits.push(`${sections.length} section${sections.length === 1 ? "" : "s"}`);
=======
    if (sections.length) bits.push(`${sections.length} section${sections.length === 1 ? "" : "s"}`);
    else if (!p._error) bits.push("no race settings");
>>>>>>>
<<<<<<<
    const res = await api(`/api/presets/${encodeURIComponent(p.name)}/apply`, { method: "POST" });
=======
    // The slug, not the name: a name containing "/" returns 404 even when encoded.
    const res = await api(`/api/presets/${presetSlug(p.name || p.label || "")}/apply`, { method: "POST" });
>>>>>>>
<<<<<<<
    await api(`/api/presets/${encodeURIComponent(p.name)}`, { method: "DELETE" });
=======
    await api(`/api/presets/${presetSlug(p.name || p.label || "")}`, { method: "DELETE" });
>>>>>>>
<<<<<<<
  const selectFile = async (picked) => {
=======
  const typed = new Set(); // fields the user filled in; choosing a file never changes these
  const prefill = (info) => {
    for (const [input, value] of [[nameInput, info?.name], [labelInput, info?.label]]) {
      if (!typed.has(input)) input.value = typeof value === "string" ? value.trim().slice(0, input.maxLength) : "";
    }
  };

  const selectFile = async (picked) => {
>>>>>>>
<<<<<<<
    file = problem ? null : picked;
    showError(problem);
=======
    file = problem ? null : picked;
    replaceBox.checked = false; // the user agreed to it for the previous file
    if (!problem) prefill(null); // forget what the previous file filled in
    showError(problem);
>>>>>>>
<<<<<<<
    if (typeof info?.label === "string" && !labelInput.value.trim()) labelInput.value = info.label;
    if (typeof info?.name === "string" && !nameInput.value.trim()) { nameInput.value = info.name; nameChanged(); }
=======
    prefill(info);
    refresh();
>>>>>>>
<<<<<<<
  for (const input of [nameInput, labelInput]) {
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); importBtn.click(); } });
  }
=======
  for (const input of [nameInput, labelInput]) {
    input.addEventListener("input", () => { if (input.value.trim()) typed.add(input); else typed.delete(input); });
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); importBtn.click(); } });
  }
>>>>>>>
<<<<<<<
      if (!dialog.open) { loadPresets(); toast("Import failed: " + e.message, "err"); }
=======
      if (!dialog.open) { loadPresets(); notice("Import failed: " + e.message); }
>>>>>>>
<<<<<<<
      toast(problem || `“${res.label}” is now active. The server is restarting.`, problem ? "err" : "ok");
=======
      if (problem) notice(problem);
      else toast(`“${res.label}” is now active. The server is restarting.`, "ok");
>>>>>>>
<<<<<<<
      "⚠ Selecting Yes will restart the server. Anyone connected will be disconnected and the current session will end."),
=======
      "⚠ Selecting Yes will restart the server. Anyone connected will be disconnected and the current session will end."),
    ...(res.sections.includes("entrylist") ? [el("p", { class: "dialog-warning" },
      "⚠ This preset has an entry list. It will replace your current one, and all Server Admin ticks will be cleared. To restore them, tick your admins again in the Entry List tab and restart.")] : []),
>>>>>>>
```

```css file=app/static/styles.css
<<<<<<<
.hidden { display: none; }
/* ---------- presets ---------- */
=======
.hidden { display: none; }
#notices {
  position: fixed; top: 14px; left: 50%; transform: translateX(-50%); z-index: 11;
  width: min(560px, calc(100vw - 28px)); display: flex; flex-direction: column; gap: 8px;
}
.notice {
  display: flex; gap: 12px; align-items: center; justify-content: space-between;
  background: var(--panel2); border: 1px solid var(--err); border-radius: 8px; padding: 10px 14px; font-size: .9rem;
}
.notice span { overflow-wrap: anywhere; min-width: 0; }
.notice button { flex: none; }
/* ---------- presets ---------- */
>>>>>>>
```

### Traps

- **`replaceChildren()` turns `null` into the text "null".** `el()` skips null children, but `replaceChildren()` does not. That is why the entry list warning is spread from an array.
- **Do not reuse `#toast` for notices.** The next toast would overwrite the message.
- **Do not filter only in the save form.** Presets can also arrive through the API and from older files.

## 8. Tests and documentation

The seeded `source` preset is now written straight to disk, as an older version would have left it. Going through `save()` would filter it, and the export tests would then prove nothing.

```python file=test_preset_transfer.py
<<<<<<<
import io
import json
=======
import asyncio
import io
import json
>>>>>>>
<<<<<<<
from fastapi.testclient import TestClient  # noqa: E402
=======
import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
>>>>>>>
<<<<<<<
from app.auth import COOKIE_NAME  # noqa: E402
=======
from app.auth import COOKIE_NAME  # noqa: E402
from app.config_store import default_for  # noqa: E402
from app.docker_ctl import DockerCtl  # noqa: E402
>>>>>>>
<<<<<<<
        main.presets.save({"name": "source", "label": "Source", "configs": SOURCE})
        self.client = TestClient(main.app)
=======
        self.old_preset("source", SOURCE)
        self.client = TestClient(main.app)
>>>>>>>
<<<<<<<
    # ---------- helpers ----------
=======
    # ---------- helpers ----------
    def old_preset(self, slug, configs):
        """Write a preset the way versions before race-only presets did, unfiltered."""
        path = DATA / "presets" / f"{slug}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        preset = {"name": slug, "label": slug.title(), "configs": configs}
        path.write_bytes(("\ufeff" + json.dumps(preset, ensure_ascii=False)).encode("utf-16-le"))
        return path

>>>>>>>
<<<<<<<
        main.presets.save({"name": "p", "configs": {**EVENT, "bop": {"_error": "Invalid JSON"}}})
=======
        self.old_preset("p", {**EVENT, "bop": {"_error": "Invalid JSON"}})
>>>>>>>
<<<<<<<
    # ---------- login ----------
=======
    def test_rejects_wrong_types(self):
        for configs in ({"settings": {"carGroup": 7}},
                        {"settings": {"allowAutoDQ": "yes"}},
                        {"event": {"track": None}},
                        {"event": {"sessions": [{"sessionType": ["Q"]}]}},
                        {"event": {"sessions": [{"sessionType": "Q", "hourOfDay": "10"}]}},
                        {"eventRules": {"tyreSetCount": "4"}},
                        {"assistRules": {"disableAutosteer": {}}},
                        {"entrylist": {"entries": [{"raceNumber": "x"}]}},
                        {"entrylist": {"entries": [{"drivers": [{"playerID": 7}]}]}},
                        {"bop": {"entries": [{"track": 5}]}}):
            with self.subTest(configs):
                self.assert_rejected(text(doc(configs)))

    def test_accepts_every_default_and_unknown_keys(self):
        configs = {s: default_for(s) for s in ("settings", "event", "eventRules", "assistRules", "entrylist")}
        configs["event"]["someNewKey"] = {"a": [1]}
        r = self.upload(text(doc(configs)))  # eventRules defaults include true and false
        self.assertEqual(r.status_code, 200, r.text)

    # ---------- presets hold race settings only ----------
    def test_save_leaves_server_values_out(self):
        body = {"name": "mine", "label": "Mine", "configs": SOURCE}
        self.assertEqual(self.client.post("/api/presets", json=body).status_code, 200)
        stored = (DATA / "presets" / "mine.json").read_bytes().decode("utf-16-le")
        for private in ("SECRET-", "unknownKey", "configuration", "maxCarSlots"):
            self.assertNotIn(private, stored)
        configs = self.saved("mine")["configs"]
        self.assertEqual(configs["entrylist"], SOURCE["entrylist"])  # admin tick kept
        body["configs"] = {"configuration": {"udpPort": 1}}
        self.assertEqual(self.client.post("/api/presets", json=body).status_code, 422)

    def test_old_presets_do_not_change_server_values(self):
        path = DATA / "presets" / "source.json"
        before = path.read_bytes()
        self.assertNotIn("SECRET-", self.client.get("/api/presets").text)
        self.assertEqual(self.client.post("/api/presets/source/apply").status_code, 200)
        settings = main.store.read("settings")
        for key in ("serverName", "password", "adminPassword", "spectatorPassword", "maxCarSlots"):
            self.assertEqual(settings[key], LIVE["settings"][key])
        self.assertEqual(main.store.read("configuration"), LIVE["configuration"])
        self.assertEqual(settings["carGroup"], "GT3")
        self.assertEqual(main.store.read("entrylist")["entries"][0]["isServerAdmin"], 1)
        self.assertEqual(path.read_bytes(), before)

    def test_save_limits(self):
        for name, label, status in (("a" * 64, "b" * 100, 200), ("a" * 65, "", 422), ("ok", "b" * 101, 422)):
            with self.subTest(len(name)):
                r = self.client.post("/api/presets", json={"name": name, "label": label, "configs": EVENT})
                self.assertEqual(r.status_code, status)
        before = len(self.log_lines())
        self.client.post("/api/presets", json={"name": "two\nlines", "configs": EVENT})
        self.assertEqual(len(self.log_lines()), before + 1)

    # ---------- Docker messages ----------
    def test_docker_errors_are_readable(self):
        def timeout(request):
            raise httpx.ReadTimeout("", request=request)

        cases = (
            (lambda r: httpx.Response(404, json={"message": "No such container"}), "container “acc” not found"),
            (lambda r: httpx.Response(500, json={"message": "port in use"}),
             "Docker reported an error (HTTP 500): port in use"),
            (lambda r: httpx.Response(500, text="oops"), "Docker reported an error (HTTP 500)"),
            (timeout, "no response from Docker within 15 seconds"),
        )
        ctl = DockerCtl(socket=str(DATA), container="acc")  # any path that exists
        for handler, expected in cases:
            with self.subTest(expected):
                ctl._client = lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://x")
                for result in (asyncio.run(ctl.action("restart")), asyncio.run(ctl.status())):
                    self.assertEqual((result["ok"], result["error"]), (False, expected))

    # ---------- login ----------
>>>>>>>
```

```md file=README.md
<<<<<<<
- **Presets** — snapshot the current config and re-apply it later (with a
  preview/diff of what will change). Presets can be **exported** to a file and
  **imported** on another server. The server name, passwords and network
  settings are never included, but exported files do contain the driver names
  and Steam IDs from the entry list.
=======
- **Presets** — save the current race settings and re-apply them later (with a
  preview/diff of what will change). The server name, passwords, car slots and
  network settings belong to the server and are never part of a preset. Presets
  can be **exported** to a file and **imported** on another server. Exported
  files contain the driver names and Steam IDs from the entry list.
>>>>>>>
```

```md file=docs/preset-import-export-design.md
<<<<<<<
Test plan: [preset-import-export-test-plan.md](preset-import-export-test-plan.md).
=======
Test plan: [preset-import-export-test-plan.md](preset-import-export-test-plan.md).

Changed after QA: [preset-import-export-changes.md](preset-import-export-changes.md) takes precedence where the two differ.
>>>>>>>
```

### Verified so far

The blocks in this document were applied to a throwaway prototype of `7487786` and tested there. The app itself has not been changed.

| Check | Result |
| --- | --- |
| `test_preset_transfer.py` | 24 tests pass |
| Test plan groups B to E | All pass. On the unchanged `7487786`, the new and changed checks in C, D and E fail, as they should. |
| Browser: F1, F14 (`fail`, `missing`), F13 (`slow`), F24 to F28, notices at 375px | Pass |
| Rest of section 4 of the test plan | Passed on `7487786`; **not repeated** on the prototype |
| Test plan group A, a real file download, a real game server | Not run on the prototype |

## 9. Known limits and existing issues

Leave these alone.

- **Old files keep their passwords on disk** until the preset is saved again or deleted. This was the user's choice (Q2a). The app no longer reads them out, but anyone with access to the data folder can.
- **Applying an imported preset from its card** clears admin ticks without a warning. Only Preview shows the change.
- **`settings` values that are lists, objects or null** are dropped on import, as before, not rejected. They never reach the live file.
- **Weekends with no sessions, or with only a race session,** pass validation, although ACC will not start with a race-only weekend (design section 10).
- **Apply stops partway if a live file is corrupt**, and names without A–Z letters or digits all get the slug `preset` (design section 10).

## 10. Definition of done

- Every block is applied, and the whole test plan passes, including group A and all browser tests.
- No preset saved, listed, exported or applied contains or changes a server value.
- Server Admin ticks survive saving and applying on the same server, and never travel in a file.
- No new dependencies, and no version bump unless the user asks.
