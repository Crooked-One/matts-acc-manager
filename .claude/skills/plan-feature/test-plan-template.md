# <Feature>: QA test plan

For an AI agent checking an implementation of [<name>-design.md](<name>-design.md). "§" refers to its sections.

## 1. Start and stop the test copy

```bash
python3 docs/qa_server.py start <test_data>    # http://127.0.0.1:8390, sign in with admin / admin
python3 docs/qa_server.py stop
```

`restart` loads backend changes. `reset <test_data>` restores the test data. `docker ok|fail|missing|slow|none` chooses how the fake Docker answers.

- Use `127.0.0.1`, not `localhost`, which shares its login cookie with the dev server.
- Report problems; do not fix them. Do not edit app code or `./data`.
- One agent per checkout at a time. Run `stop` when finished.

<!-- <test_data> is a file name in docs/qa_fixtures/ without .py. Leave it out if the base data is enough. -->

**Test data:** what is seeded, and which values must never leak.

## 2. Check first

Problems already found in the design, and the riskiest behaviour.

## 3. Command-line tests

```bash
python3 docs/qa_run.py checks docs/<name>-test-plan.md
```

<!-- Helpers from .qa/env.sh: $U (address), q (signed-in curl), code (status only),
     t ID EXPECTED ACTUAL (prints PASS or FAIL), live (fingerprint of the live config).
     Each "### X. Title" heading starts a group, whose sh fences run together. -->

### A. Scope and automated tests

```sh
. .qa/env.sh
.venv/bin/python test_<name>.py > .qa/unit.log 2>&1; t "A1 automated tests pass" 0 $?
t "A2 no new dependencies" "" "$(git diff <commit> -- requirements.txt)"
```

Read the diff: only the expected files changed.

<!-- Do not repeat values the Python tests already cover. Below: forms, the running server,
     damaged files, and one check per path that the rule is connected. -->

### B. <Area>

```sh
python3 docs/qa_server.py reset <test_data> && . .qa/env.sh
before=$(live)
t "B1 lists presets" 200 "$(code $U/api/presets)"
t "B1 live config untouched" "$before" "$(live)"
```

## 4. Browser tests

Only what the command line cannot show: layout, focus, messages, keyboard, 375px width.

<!-- To simulate choosing or dropping files, delay a request or capture a download,
     copy the js blocks from section 4 of docs/preset-import-export-test-plan.md. -->

| ID | Do this | Expected |
| --- | --- | --- |

## 5. What this plan cannot cover

## 6. Report

Report in your reply: the commit tested, PASS / FAIL / NOT RUN per ID, steps and evidence for each failure, and a verdict. Put longer notes in `.claude/run/qa.md`, because `clean` deletes `.qa/`. Do not record results in this plan. Blockers are …
