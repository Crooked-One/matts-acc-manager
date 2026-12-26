# A config tab that cannot load its file: QA test plan

For an AI agent checking the fix for [issue #18](https://github.com/Crooked-One/matts-acc-manager/issues/18). There is no design document.

The fix in short: a config tab that cannot load its file shows "Could not load this file", the reason and a "Try Again" button, with no form and no Save, and opening the tab again loads it again. A reply with a good status that is not JSON is an error when the request reads data (GET), so it is never taken for empty settings. After a write (a save, an apply) a good status alone does not mean that it was carried out: without the app's own answer the page says that the result is not known (issue #41, [untrue-replies-test-plan.md](untrue-replies-test-plan.md)). A refused preset apply leaves the open tabs, and what was typed in them, alone. An apply that failed in another way may have written something, so the open tabs load their files again (issue #39). A missing file still opens with defaults, and a file that is not valid JSON still opens in repair mode.

## 1. Start and stop the test copy

```bash
python3 docs/qa_server.py start    # http://127.0.0.1:8390, sign in with admin / admin
python3 docs/qa_server.py stop
```

`reset ""` restores the test data. `clean` stops it and deletes `.qa/`.

- Use `127.0.0.1`, not `localhost`, which shares its login cookie with the dev server.
- Report problems; do not fix them. Do not edit app code or `./data`. Do not run `test_auth_flow.py`.
- One agent per checkout at a time. Run `clean` when finished.
- Group A needs Node 22 or newer and no packages. It runs the real `app.js` with [qa_page.js](qa_page.js). Without Node, mark it NOT RUN.

## 2. Check first

- **The live file stays as it was after a failed load (A1, W1).** The reason for the issue.

## 3. Command-line tests

```bash
python3 docs/qa_run.py checks docs/failed-load-test-plan.md
```

Then run the tests of the other areas the change impacts, if any.

### A. Failed loads

[failed_load.js](qa_fixtures/failed_load.js) holds the checks. It imitates each failure in the page. Three files are removed first, for the missing-file case. A12 and A13 save and apply for real and make only the reply unreadable; the page then says that this is not confirmed. A14 lets an apply be refused, and fail with nothing written, and A15 saves a preset while the current settings cannot be read.

```sh
python3 docs/qa_server.py reset "" && . .qa/env.sh
rm .qa/data/cfg/assistRules.json .qa/data/cfg/event.json .qa/data/cfg/configuration.json
node docs/qa_page.js < docs/qa_fixtures/failed_load.js
```

## 4. Browser tests

Run `reset ""` first. A server error is made by taking away the app's right to read a file: `chmod 000 .qa/data/cfg/bop.json`, and `chmod 644` to give it back.

| ID | Do this | Expected |
| --- | --- | --- |
| W1 | Run the `chmod 000` for `bop.json`, `entrylist.json` and `eventRules.json`, reload, open the three tabs | Each shows a warning box with "Could not load this file" and "HTTP 500", and a "Try Again" button. No Form or Advanced JSON buttons, no fields, no Save |
| W2 | Run the `chmod 644` for them. On Entry List press Try Again. Open another tab, then Race Rules again. Save both | Both show the values of the file, the second without pressing anything. Both say "Saved ✓" |
| W3 | On Balance of Performance run `window.fetch = async () => { throw new TypeError("Failed to fetch") }`, then press Try Again. Look at it at 375 px too (`resize_window`, preset mobile) | The same view with "Failed to fetch". It fits the width. Reload afterwards |
| W4 | Read the console messages | No errors apart from the failed requests themselves |

## 5. What this plan cannot cover

- A real proxy or a connection that drops halfway: A5, A6 and A11 to A15 imitate their replies.
- An apply that was written before the connection dropped: see group D of [apply-dialog-test-plan.md](apply-dialog-test-plan.md).

## 6. Report

Report in your reply: the commit tested, PASS / FAIL / NOT RUN per ID, steps and evidence for each failure, and a verdict. A live file changed after a failed load is a blocker.
