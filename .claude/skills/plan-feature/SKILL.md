---
name: plan-feature
description: Plan, test, implement or QA a feature in ACC Manager with little wasted effort - design documents whose code is proven in a throwaway prototype, and test plans that run with one command. Use whenever the user asks for a technical design, spec, implementation plan or test plan, asks to review or update one, or asks to write tests for, implement or QA something that has a document in docs/, even if they do not mention this skill. Not for small fixes that can simply be made.
---

# Plan a feature

The costly mistakes are reading code that is not needed, retyping code that already exists, and finding design errors after implementation. This method avoids them: scripts do the repetitive work, and the design is run before anyone builds on it.

## Match the effort to the change

| Change | Do |
| --- | --- |
| A few lines, one obvious approach | No documents. Make the change and check it. |
| One area, low risk | Short design: summary, decisions, code, what to test. Leave out empty sections. |
| Several parts, or touches passwords, uploads, live config or restarts | Full design, prototype and test plan |

## Pick your job

Each job is done by a different worker, in this order. If you are asked for more than one, give the others to new workers, such as subagents: whoever designs a feature never writes its tests.

- **Write a design:** steps 1 to 3, then 6. No tests and no test plan.
- **Write the tests:** step 4, then 6, once the design is approved. Report design problems you find, and do not redesign.
- **Build a design:** steps 5 and 6. The tests are already committed and fail.
- **QA an implementation:** follow the test plan in `docs/`. It stands alone, so skip the rest of this file.

## 1. Learn only what you need

1. Use the map in `CLAUDE.md`, grep for names, and read the matching ranges.
2. List the decisions that belong to the user: what data leaves the server, what gets overwritten, what restarts it. Ask them together, once, before writing. Choose sensible defaults for the rest and mark them "Design" in the decisions table.

## 2. Write the design

Copy [design-template.md](design-template.md) to `docs/<name>-design.md`.

Write backend code as blocks a script can apply. The formats are in `python3 docs/qa_run.py --help`. Describe frontend work in prose and tables, with code only where a detail is easy to get wrong.

## 3. Prove it before finishing it

```bash
python3 docs/qa_run.py proto docs/<name>-design.md
python3 docs/qa_run.py checks docs/<older>-test-plan.md [A B ...] --proto
```

The first command builds a copy of the app in `.qa/proto` with the design's code applied. Your checkout is not changed. The second runs groups of an existing test plan on that copy. For a Python test file, run it from inside `.qa/proto`.

"Impacted areas" below means what "Test the impacted areas" in [worker-rules.md](../shared/worker-rules.md) says.

- **The risky parts:** try them in `.qa/proto` with short throwaway scripts. In section 6, state the behaviours, limits and failure cases that must be proven, for the worker who writes the tests.
- **The existing tests of the impacted areas:** run them once, on the prototype. In section 6, name them for the later steps, and list the checks the design contradicts and what they should expect instead. Do not edit them.
- A new file in `app/` needs its line in the map in `CLAUDE.md`: make it part of the design's code, because a check in the stale-save plan looks for it.
- Do not run the unchanged app or open a browser. Later steps do that.

Confirming that the normal case works finds little. Look for what the design does not mention:

- **Sizes just under the point of failure**, not only huge ones. In the preset import design, 100,000 levels of nesting were rejected properly, but 975 were accepted and then broke the whole preset list.
- **What still works afterwards.** After each bad input, check that the lists and pages other data depends on still load.
- **Failure halfway.** If step 3 of 5 fails, what has already changed, and does the message say so?
- **Text from outside** reaching logs, HTML, file names or URLs, including line breaks.
- **Damaged files:** valid JSON of the wrong type, corrupt files, missing files.
- **The user acting mid-task:** closing, clicking twice, a second tab, an expired login.

Fix the design, not just the prototype, then run `proto` and whatever the fix affects again. Record existing bugs under "Existing issues nearby" instead of widening the work.

## 4. Write the tests

Write the Python tests in `test_*.py`, and name a new file in `.github/workflows/docker.yml` too. For the test plan, copy [test-plan-template.md](test-plan-template.md) to `docs/<name>-test-plan.md`.

- **Take expected results from the approved user experience and the behaviour the design states**, not from its code blocks: a check copied from the code repeats its mistakes. Use the blocks only for names, such as functions and routes.
- **Test each rule in one place.** Tables of values and what the API accepts, refuses or writes belong in the Python tests. The plan adds what those cannot show: forms, the running server, files damaged on disk, and one check per path that the rule is connected. Do not repeat a table from the Python tests.
- Prefer command-line checks (`docs/qa_page.js` for forms and lists). What only a real browser shows, such as layout, focus, keyboard, widths and timing, is a step in `docs/qa_steps/<name>.py`, which `docs/qa_browser.py` runs; its docstring says how. Nobody clicks through such steps.
  - Each step sets up its own data and runs alone and in any order. Measure instead of looking, and wait for conditions, not times. Run the file once with `--slow` to find reads that come too early.
  - A failure says what was expected and what was found, so that nobody has to open a browser to understand it.
  - By hand remain only what a hidden Chrome cannot do, such as native menus, and judging looks, from a few pictures the script takes. The plan names each picture and what to look for.
- Put test data for the feature in `docs/qa_fixtures/<name>.py`, using underscores in the name. `preset_transfer.py` is an example. Start private values with `SECRET-` or `LIVE-`, so one search finds a leak.
- Correct the older checks that the design contradicts, in plans and Python tests. Never loosen one so that it always passes.
- Run your new and corrected checks once on the unchanged app: `python3 docs/qa_run.py checks <plan> [groups]`, and each Python test file you touched. Checks of new behaviour must fail for the expected reason, not because of a mistake in the check; a failed import counts only if the design adds that module. A check that already passes there proves nothing about the feature unless it guards existing behaviour or is paired with one that fails. That is enough proof of the checks: do not plant bugs to test them.
- Leave out checks that fit only this change, such as "no other files changed" or "the test was added". They fail or prove nothing after the next one. Read the diff instead.
- Say what the plan cannot cover, such as real hardware or other browsers.
- Commit the tests, the plan, its test data and the corrected older checks. Do not run other tests or try the app by hand: Build and QA do that.

## 5. Put the code in

```bash
python3 docs/qa_run.py apply docs/<name>-design.md
python3 docs/qa_server.py restart
```

1. Apply the design rather than retyping its code, and write the parts it only describes. The restart matters: a test copy that is still running keeps the old backend.
2. Read the diff as a reviewer would.
3. Run the Python tests and check groups of the impacted areas, scripted browser steps included. Fix the cause of a failure, and correct the design where it was wrong. Do not change what a check expects: if one looks wrong, leave it failing and report it with evidence.
4. Leave the pictures and the steps by hand to QA, and say that they were not done.

## 6. Finish

Run `python3 docs/qa_server.py clean`. Tell the user what was run and what was not, the problems found, the choices you made for them, and what they must decide. Do not repeat the documents, and do not copy test results into them: they go out of date with the next change.

## Keep it cheap

- Print results, not logs. `qa_run.py` shows only problems; read `.qa/checks.log` only when one needs explaining.
- Change several places in a document with one script that requires each old text to occur exactly once. This avoids rereading the file.
- Group independent commands into one call. Run slow ones, such as a 15-second timeout, beside other work.
- When you write the same helper twice, add it to `docs/qa_server.py` or `docs/qa_run.py`. When something surprises you, add one line to `CLAUDE.md`, and remove lines that are no longer true.
