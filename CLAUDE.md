# ACC Manager

FastAPI app with a plain JavaScript frontend (no build step) that manages an Assetto Corsa Competizione game server through its config files and the Docker socket.

## Find code without reading everything

Do not read the page's scripts whole. List their sections and functions with line numbers, then read the range you need:

```bash
grep -nE '^(async )?function |^/\* -+ |^   [A-Z]' app/static/*.js
```

| Where | What |
| --- | --- |
| `app/main.py` | All routes, grouped under `# ---------- name ----------`, and the login middleware |
| `app/config_store.py` | Reads, validates and writes the seven `cfg/*.json` files; defaults; backups |
| `app/safe_files.py` | Replaces files as a whole, all or none, and tells why the disk refused one. Used for config files, their backups and presets |
| `app/config_compare.py` | Compares what a tab loaded, the file and what the tab saves, so that a save cannot undo a newer change |
| `app/config_rules.py` | The one set of rules for config values: types, limits and the checks used by config saves and presets |
| `app/preset_store.py` | Presets in `<data>/presets/<slug>.json` |
| `app/preset_transfer.py` | What a preset may hold; builds export files and parses imported ones |
| `app/live_store.py` | Dashboard data from the server's log, results and `cfg/current/` |
| `app/acc_api.py` | Client for the game server's own HTTP API: live monitoring and race control |
| `app/docker_ctl.py` | Start, stop and restart the game container; its state and its output |
| `app/online.py` | Who is online, read from the output of the game container |
| `app/auth.py`, `app/activity_log.py` | Login sessions; `<data>/log/manager.log` |
| `app/static/app.js` | `FIELDS` (form schemas), `CONFIG_TABS`, helpers `api()`, `el()`, `toast()`, then one section per other tab: `loadDashboard`, `loadResults`, … |
| `app/static/presets.js` | The Presets tab; `diffRow`, `changesIn`, `guardDialog`, also used by app.js. Loads before app.js |
| `app/static/login.html`, `app/static/new-password.html` | Sign-in; the page that asks for a new password while there is no `auth.json`. Each has its script inside |
| `app/static/styles.css` | Colours are variables in `:root`; the phone layout starts at 760px |

## Run and test

- For a change, run only the tests of the impacted areas: the Python test files of the changed modules, and the test plan groups that exercise the changed code.
- Groups of a test plan: `python3 docs/qa_run.py checks docs/<name>-test-plan.md [A B ...]`. It prints only problems.
- Browser steps are scripts too, in `docs/qa_steps/`, run by the plan's group M. One step alone: `python3 docs/qa_browser.py <name> W3`. Do not click through them.
- Everything, only when the user asks for it: `python3 docs/qa_run.py all`.
- One Python test file: `.venv/bin/python test_config_rules.py`. They share `test_helpers.py`. Name a new file in `.github/workflows/docker.yml` too.
- Disposable copy with test data and a fake Docker: `python3 docs/qa_server.py start`, `stop`, `reset`. It runs at `http://127.0.0.1:8390`; sign in with admin / admin, which its `auth.json` holds. Use this for testing. Delete `.qa/data/auth.json` to see the first sign-in.
- `node docs/qa_page.js` runs the page's real scripts against that copy from the command line, for checks of forms and lists. No packages needed.
- Use `.venv/bin/python` for the app. The system `python3` is 3.9 and has no packages. Starting the `docs/qa_*.py` scripts with it is fine: they switch to `.venv` themselves.
- Do not run `test_auth_flow.py` casually: it changes the password of the dev server on port 8383.

## UI text

- Use title case for all buttons and field labels unless told otherwise: "Import Preset", not "Import preset".

## Easy to get wrong

- Files in `cfg/` and `presets/` are UTF-16LE with a BOM. Go through `ConfigStore` or `PresetStore`.
- A failed Docker action returns HTTP 200 with `ok: false`.
- While `<data>/auth.json` is missing, all a session can do is open `/new-password`, change the password and sign out. Other API requests get 401, other pages lead to `/new-password`. A test with a data folder of its own needs `set_password()` first.
- A 401 from the API sends the page to `/login`. Use another status for anything but "not signed in".
- Send requests from the page with `api()`. It adds `X-ACC-Manager`, without which a change to presets can get 403 behind a proxy. A request that changes something needs `confirmed`, which recognises the app's own answer; without it every good reply counts as "not confirmed".
- `loadedData` in `app.js` caches the config tabs. Clear it when live config changes elsewhere.
- Show user or file text with `el()` or `textContent`, never `innerHTML`.
- The version number appears in five files; do not bump it unless asked.

## GitHub

- Issues are on the fork, `Crooked-One/matts-acc-manager` (`origin`). In a fresh clone `gh` may default to `upstream`; run `gh repo set-default Crooked-One/matts-acc-manager` once.

### PRs to the parent project

These files belong to the fork. They go no further than the fork's `main` and must never be in a PR to `matthewaasi/matts-acc-manager` (`upstream`):

- `docs/`
- `test_*.py` files the parent does not have (it has only `test_auth_flow.py`)
- `CLAUDE.md`, `.claude/` and the fork's `.gitignore` changes
- `.github/workflows/docker.yml`: its `test` job runs test files the parent does not have, so it would fail there and block the image

So never open a parent PR from `main` or `development`. Branch from `upstream/main` and bring over only the app changes, for example `git checkout development -- app README.md`. App code and comments must not refer to the fork's files. Before pushing, check the list from `git diff --name-only upstream/main...HEAD`.

## Larger changes

For a design document, test plan or QA run, use the `plan-feature` skill. Documents live in `docs/`. A `Reviewed:` line near the top says when one was last checked against the code. To list those without it: `grep -L '^Reviewed:' docs/*.md`
