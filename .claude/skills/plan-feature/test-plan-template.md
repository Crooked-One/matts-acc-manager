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

Then the tests of the other impacted areas: <Python test files, and older plans with their groups>.

<!-- Helpers from .qa/env.sh: $U (address), q (signed-in curl), code (status only),
     t ID EXPECTED ACTUAL (prints PASS or FAIL), live (fingerprint of the live config).
     Each "### X. Title" heading starts a group, whose sh fences run together. -->

<!-- The Python tests run by themselves.
     Do not start them here, and do not repeat values they cover. Below: forms, the running
     server, damaged files, and one check per path that the rule is connected. -->

What <the rule> accepts, refuses and writes is covered by `test_<name>.py`.

### A. <Area>

```sh
python3 docs/qa_server.py reset <test_data> && . .qa/env.sh
before=$(live)
t "A1 lists presets" 200 "$(code $U/api/presets)"
t "A1 live config untouched" "$before" "$(live)"
```

## 4. Browser tests

Only what the command line cannot show. A script does the steps, in [<name>.py](qa_steps/<name>.py); do not repeat them by hand. After a failure, run that step alone (`python3 docs/qa_browser.py <name> W3`) and look at `.qa/shots/FAIL-W3.png`.

<!-- <name> with underscores. For choosing files see docs/qa_steps/preset_import_export.py,
     for delayed answers W10 in docs/qa_steps/track_car_lists.py. -->

### M. In a real browser

```sh
python3 docs/qa_server.py reset <test_data> && python3 docs/qa_browser.py <name>
```

Look at these pictures in `.qa/shots/`, and at no others unless a check failed:

| Picture | Expected |
| --- | --- |

By hand, because a hidden Chrome cannot do it: <steps with IDs, or nothing>. Then explore freely: that finds what no script looks for.

## 5. What this plan cannot cover

## 6. Report

Report in your reply: the commit tested, PASS / FAIL / NOT RUN per ID, steps and evidence for each failure, and a verdict. Put longer notes in `.claude/run/qa.md`, because `clean` deletes `.qa/`. Do not record results in this plan. Blockers are …
