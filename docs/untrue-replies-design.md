# When the app does not know: technical design

Status: approved by the user on 2026-12-26. Written against commit `f823314` on 2026-12-26; its app code is that of `7d54d59`. Covers [#40](https://github.com/Crooked-One/matts-acc-manager/issues/40) and [#41](https://github.com/Crooked-One/matts-acc-manager/issues/41).

Specification: [untrue-replies-ux.md](untrue-replies-ux.md), approved. "UX 5.2" means its section 5.2; UX and R numbers are its requirements and its list of what must not change. Test plan: [untrue-replies-test-plan.md](untrue-replies-test-plan.md).

Reviewed: 2026-12-28, trimmed. Sections keep their numbers. "Today" means the app before this change. The code, the behaviours B1 to B28 (6.1) that the test plan names and the other sections are in git: `git show 883fbd9:docs/untrue-replies-design.md`.

## 1. Summary

- **#40:** the Presets tab says "No presets yet" only when the server sent an empty list. Otherwise it says that the list could not be loaded, why, and offers Try Again.
- **#41:** a change is reported as made only when the server's own answer says so. With a good status and any other answer the app says that the result is not known and how to find out. It never calls that "failed" either.

**In short:** `api()` gets one new rule. Each request that changes something says how to recognise the app's own answer. If a good reply does not match, `api()` throws an error marked `unconfirmed`, and each caller handles that mark before anything else. After an unconfirmed config save **the tab changes nothing in its memory**. The server already compares what a tab loaded with what the file holds, so the next Save finds out by itself whether the first one worked.

**The server does not change.** Only `app.js`, `presets.js` and `styles.css` do, and one line of `CLAUDE.md`.

**Out of scope:** UX section 11.

## 2. Decisions

All by design. The user's decisions are in the UX document.

| Topic | Decision | Alternatives, and why not |
| --- | --- | --- |
| Where a confirmation is recognised | In `api()`, with a test that each caller passes as `confirmed` | **Only "is it JSON?" in `api()`:** misses `{}` or another program's JSON (UX-4). **A check in each caller:** ten places to forget it |
| A caller that forgets `confirmed` | Every good reply counts as not confirmed | Taking it as done would bring #41 back unnoticed |
| The error | `unconfirmed: true` and no `status` | With `status: 200` the test `e.status < 500` would be true, and an apply would say "No changes were made" |
| The tab after an unconfirmed save | `version`, `base`, the edits and `loadedData` stay | **Take the save as done:** today's bug. **Set the version to "unknown":** not needed, and it would skip the quick check that nothing changed |
| The question about what a save removes (since #22 a dialog of the app) | Not asked again if the same content is saved again after an unconfirmed save | Asking again contradicts UX-7, "without a question". Any other content is asked about |
| The dialog | `showDiskError()`, renamed `showMessage()` | It already has the focus, double click, Escape and screen reader behaviour of UX 5.3 |
| The same dialog twice, after a double click on Restart for example | Shown once | Two on top of each other would have to be closed one by one |
| Loading the list | `loadPresets()` draws the whole tab, as today. `reloadPresetList()` replaces only the list | Always redrawing, and putting the typed text back: loses the focus and the cursor |
| Overlapping loads | Only the newest may draw | Today the last answer to arrive wins, and it can be the older one |
| A list with an entry that is not an object | Not the server's list, so "could not load" | The page would stop with an error while drawing |

## 3. How it fits in

### 3.1 What the server answers

Read in `main.py` and the modules it calls. None of these routes has another good answer.

| Request | The app's own answer | Recognised by |
| --- | --- | --- |
| `PUT /api/config/{name}/save` | `written`, `bytes`, `backup`, `version`, `corrected` | `version` is text |
| `POST /api/presets` | `saved`, `replaced` | `saved` is text |
| `DELETE /api/presets/{name}` | `deleted` | `deleted` is text |
| `POST /api/presets/{name}/apply` | `applied`, `preset` | `applied` is a list |
| `POST /api/presets/import/check`, `/import` | `name`, `slug`, `label`, `sections`, `replaced`, `has_entries` | `slug` and `label` are text and not empty |
| `POST /api/auth/password` | `ok`, `user` | `ok` is true and `user` is text |
| `POST /api/docker` | `ok: true, action`, or `ok: false, error` | The action that was asked for, or an `error` text, which can be empty |

### 3.2 Why Save again settles it

`ConfigStore.save()` decides from `version`, `base` (what the tab loaded) and `changed` (the user's settings). After an unconfirmed save the tab sends the same three again.

| The first save | Somebody else | What the server finds | Result |
| --- | --- | --- | --- |
| Not made | No | The version is the one the tab loaded | Saved |
| Made | No | Another version, but every setting equals what is sent | Saved, no question |
| Not made | Changed another setting | That setting is "elsewhere", the user's are "yours" | The dialog, with the user's changes listed |
| Made | Changed another setting | That setting is "elsewhere". The user's are in the file already | The dialog. It says "You have no unsaved changes", which is true here |

In repair mode there is no `base`, and the server compares the whole content instead. That gives the same four results, without the comparison in the dialog. After **Save Anyway** the same table holds. After **Save Unconflicted Changes** that did work, the newer settings are still "elsewhere", so the dialog comes again without what was saved. UX section 6 accepts that.

### 3.3 Earlier work this meets

| Document | What must fit |
| --- | --- |
| [stale-save-design.md](stale-save-design.md) 5.4 | It decided "counts as saved, as today" and left the question to #41. That line is now history. Its comparison is what 3.2 relies on |
| [safe-config-writes-design.md](safe-config-writes-design.md) | Its dialog is reused and renamed. A disk error has a status, so it is never `unconfirmed` |
| [apply-dialog-design.md](apply-dialog-design.md) 5.5 | "Below 500 means nothing changed" stays. The new case comes before that test |
| [preset-import-export-design.md](preset-import-export-design.md) | An import whose answer has no slug is never applied. That check moves into `confirmed` |
| [first-sign-in-design.md](first-sign-in-design.md) | The first sign-in page has its own request and stays as it is |
| [failed-load-test-plan.md](failed-load-test-plan.md) | The yellow box and Try Again are copied. Reading data works as before |

## 5. Behaviour and traps

Texts are in UX 3 and 5. This section has only what the code does not show at a glance.

### 5.1 After an unconfirmed result

| Change | What the page does, in this order |
| --- | --- |
| Config tab | Keeps `version`, `base`, `loadedData`, `unsavedIn` and both views. Text beside Save, then the dialog. From Save Anyway and Save Unconflicted Changes, the dialog about newer settings closes first |
| Preset save | Starts loading the list, then the dialog. The save button works again before the dialog is closed. If the fields were drawn again since Save was pressed, or another tab is open, the dialog leaves out "What you typed is still there.", and the focus goes to the heading, if the tab is shown |
| Delete | The same. The focus goes to the heading afterwards, because the card is gone |
| Import | The form comes back with its message, and the list loads behind it |
| Apply | All config tabs load again, and every open preview is closed, also one that is still loading. Then the message in the open dialog. No restart |
| Password | Text beside the button, then the dialog |
| Docker buttons | The dialog, and the status after 1.5 seconds as today |
| Any of them | First, `api()` hides a success toast that is still there from an earlier change. That is in `api()` because an apply and an import do not use `showMessage()`. An error toast stays, and nothing changes beside a disk error |

### 5.2 The Presets tab

- The names that exist belong to the drawn tab. Each load makes a new set, and the hint follows it at once. The import form gets the set that is current when it opens. If that set is empty or old, the server refuses and the form then offers Replace, as today.
- The heading, Import Preset and the panel above are not drawn again by `reloadPresetList()`. If the tab is itself still loading, it loads the whole tab instead.
- **Try Again:** the focus moves to "loading…", because its button goes. When the answer is there, the focus moves on only if it is still there.
- After a *confirmed* save, delete or import the whole tab is drawn as today, which empties both fields (R1).

### 5.3 The hint under Preset Name

Today the hints lie over the 40px of free space under the field, fixed to its lower edge, so a third line grows up into the field. In future they are part of the layout. Up to 40px, which is two lines, everything is where it is today. Beyond that the row grows downwards.

From 800px of window width the hints may use the space under both fields, at least 454px, so "⚠ List not loaded — saving asks if it exists" stays on one line. If a long name still wraps there, the save button moves down by that line while the fields stay level. A name without spaces wraps anywhere, so nothing is wider than a 320px screen.

This was calculated from the styles. W11 of the test plan measures it.

### 5.4 Traps

- **`e.unconfirmed` is tested first** in every `catch`. Without a status, the error would otherwise land in "Save failed", "Apply failed" or "Something went wrong".
- The import **check** throws the same error. There "Import failed" is right, because it saves nothing, so its `catch` must not look at `unconfirmed`.
- `loadedData[name] ??= saved` is needed for a preset that is applied while the save is still under way. Without it, opening the tab again would discard the edits. In repair mode `saved` is `null`, which keeps the text in the same way (since #50).
- Redirects are followed by the browser. A proxy that redirects to its sign-in page on the same address arrives as a good reply with a page.
- In repair mode a confirmed save opens the normal form, so the text beside Save is empty afterwards and only the toast says "saved". This is so today.

## 8. Existing issues nearby

Not fixed here.

- UX section 11, and the open issues #9, #47, #59, #106, #112, #113, #114 and #119.
- A preset applied while a save is under way, and that save then **fails** without an answer: opening the tab again discards the edits ([#124](https://github.com/Crooked-One/matts-acc-manager/issues/124)). After an unconfirmed save they are kept (5.4). Read in `saveFailed()`, not tried.
- A double click on Restart, Stop or Change Password sends the request twice ([#123](https://github.com/Crooked-One/matts-acc-manager/issues/123)).
- An error status whose reply is the JSON value `null` shows a JavaScript error text as the reason ([#125](https://github.com/Crooked-One/matts-acc-manager/issues/125)). Read in `apiError()`, not tried.
