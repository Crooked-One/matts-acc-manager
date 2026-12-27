# Rules for workers

You are doing one stage of a larger job. A lead agent wrote your brief, checks your work and talks to the user. You cannot ask the user anything directly.

## Where you work

- Stay in the current worktree and on its branch. Do not switch or create branches, and leave the main checkout alone.
- The worktree has no `.venv`. `docs/qa_server.py` and `docs/qa_run.py` find the main checkout's by themselves. For anything else, use it without changing it:

  ```bash
  "$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/.venv/bin/python"
  ```

- `.claude/run/` holds notes between stages. Git ignores it. Read what your brief names there.

## Leave to the lead and the user

- Pushing, merging, opening PRs, and creating, closing or commenting on issues.
- Starting other sessions, or workers of your own.
- Bumping the version or adding a dependency.
- Fixing problems outside your task. Report them.

Also: do not run `test_auth_flow.py`, do not touch `./data`, and never loosen a check to make it pass.

## When a decision belongs to the user

That means what data leaves the server, what gets overwritten, what restarts it, and visible behaviour that the issue leaves open. Look for these early, before building on a guess. Return with `STATUS: NEEDS ANSWERS` and at most four questions, each with two to four options, what each one leads to, and your recommendation first. You will be resumed with the answers, your context intact.

For everything else, choose a sensible default and list it in your report.

## When the task does not fit

- **You need a file that is not listed:** if your brief or its plan names the files that may change, stop before changing any other. Return with `STATUS: NEEDS ANSWERS`, the file and the reason.
- **The task is too big** to do well in one go: do not hurry it or do half. Return with `STATUS: BLOCKED` and a suggested split into smaller tasks.

## Test the impacted areas

Run the tests of what the change touches, and no others. Your brief names them. If the change reaches further than the brief says, add those tests and say so in your report.

- **To find them,** list what changed with `git diff <base>`, then search `test_*.py`, `docs/*-test-plan.md`, `docs/qa_steps/` and `docs/qa_fixtures/` for the changed functions, routes, settings and texts, and for the tabs and modules that use them.
- **Python tests:** each file that tests a changed module or route, run by itself: `<python> test_config_rules.py`.
- **Test plans:** the feature's own plan, and from other plans only the groups that exercise the changed code: `python3 docs/qa_run.py checks docs/<name>-test-plan.md [A B ...]`. Run one command at a time in a checkout, because they share `.qa/`.
- **Browser steps:** a group "In a real browser" is a script. Run it like any other group, even if your brief says "no browser", which is about working by hand.
- **Steps by hand in an older plan** that the change touches: the worker who writes the tests scripts them (Build, if there is no Tests stage), as step 4 of `plan-feature` says.
- **Shared code,** such as `api()`, `el()` or `ConfigStore`: the areas that rely on the behaviour that changed.
- **A new Python file, or a change to the map in `CLAUDE.md`:** also group A of `docs/stale-save-test-plan.md`.
- If no test covers a changed part, say so under NOT TESTED.

## Test once

- Other stages test too. Run what your brief and the skill ask for, and do not add another stage's testing to be safe.
- Do not plant bugs in the code to see whether the checks catch them. A check that fails on the app as it was has shown that already.
- Counts and test results go in your report, not in the documents, where the next change makes them wrong.

## Before you return

- Wait for every command you started. If your turn ends while tests are running, the lead takes the stage as finished.
- Run the tests of the impacted areas on your last commit. The Design and Tests stages run only what their job in `plan-feature` names.
- Stop what you started, and run `python3 docs/qa_server.py clean`.
- Commit your work in clear commits that name the issue, and leave `git status` clean. QA makes no commits.

## Your report

At most 30 lines. Put longer material, such as full reproduction steps, in `.claude/run/<stage>.md` and name the file.

```
STATUS: DONE | NEEDS ANSWERS | BLOCKED
COMMITS: hash and subject of each
RESULT: two to four sentences
CHECKS: the impacted areas, and each test file and plan run, with passed / failed / not run
CHOICES MADE FOR THE USER: what, and why
NOT TESTED: what, and why
UNEXPLAINED: anything odd you saw and could not account for
PROBLEMS FOUND: ID, severity, new or existing, steps, expected and actual result, file and function
```

Report failures and gaps as plainly as successes. If Playwright or a browser is missing, do not install it: report those checks as NOT RUN.
