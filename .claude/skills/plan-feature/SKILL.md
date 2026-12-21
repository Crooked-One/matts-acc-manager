---
name: plan-feature
description: Plan, implement or QA a feature in ACC Manager with little wasted effort - design documents whose code is proven in a throwaway prototype, and test plans that run with one command. Use whenever the user asks for a technical design, spec, implementation plan or test plan, asks to review or update one, or asks to implement or QA something that has a document in docs/, even if they do not mention this skill. Not for small fixes that can simply be made.
---

# Plan a feature

The costly mistakes are reading code that is not needed, retyping code that already exists, and finding design errors after implementation. This method avoids them: scripts do the repetitive work, and the design is run before anyone builds on it.

## Match the effort to the change

| Change | Do |
| --- | --- |
| A few lines, one obvious approach | No documents. Make the change and check it. |
| One area, low risk | Short design: summary, decisions, code, tests. Leave out empty sections. |
| Several parts, or touches passwords, uploads, live config or restarts | Full design, prototype and test plan |

## Pick your job

- **Write a design:** steps 1 to 4.
- **Write a test plan for an existing design:** steps 3 and 4. Report design problems you find, and change the design only if asked.
- **Implement a design:** run `python3 docs/qa_run.py apply docs/<name>-design.md` rather than retyping its code. Write the parts it only describes, then run the test plan.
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
python3 docs/qa_run.py checks docs/<name>-test-plan.md B C --proto
```

The first command builds a copy of the app in `.qa/proto` with the design's code applied. Your checkout is not changed. Write the command-line checks now (step 4), because they are also how you test the prototype.

Confirming that the normal case works finds little. Look for what the design does not mention:

- **Sizes just under the point of failure**, not only huge ones. In the preset import design, 100,000 levels of nesting were rejected properly, but 975 were accepted and then broke the whole preset list.
- **What still works afterwards.** After each bad input, check that the lists and pages other data depends on still load.
- **Failure halfway.** If step 3 of 5 fails, what has already changed, and does the message say so?
- **Text from outside** reaching logs, HTML, file names or URLs, including line breaks.
- **Damaged files:** valid JSON of the wrong type, corrupt files, missing files.
- **The user acting mid-task:** closing, clicking twice, a second tab, an expired login.

Fix the design, not just the prototype, and run `proto` and `checks` again. Record existing bugs under "Existing issues nearby" instead of widening the work.

## 4. Write the test plan

Copy [test-plan-template.md](test-plan-template.md) to `docs/<name>-test-plan.md`.

- Prefer command-line checks. One browser step can cost as much as dozens of them, so keep the browser for what only it can show.
- Put test data for the feature in `docs/qa_fixtures/<name>.py`, using underscores in the name. `preset_transfer.py` is an example. Start private values with `SECRET-` or `LIVE-`, so one search finds a leak.
- Also run the checks without `--proto`, on the app as it is now. A check that already passes there proves nothing about the feature unless it guards existing behaviour or is paired with one that fails.
- Say what the plan cannot cover, such as real hardware or other browsers.

## 5. Finish

Run `python3 docs/qa_server.py clean`. Tell the user what was run and what was not, the problems found, the choices you made for them, and what they must decide. Do not repeat the documents.

## Keep it cheap

- Print results, not logs. `qa_run.py` shows only problems; read `.qa/checks.log` only when one needs explaining.
- Change several places in a document with one script that requires each old text to occur exactly once. This avoids rereading the file.
- Group independent commands into one call. Run slow ones, such as a 15-second timeout, beside other work.
- When you write the same helper twice, add it to `docs/qa_server.py` or `docs/qa_run.py`. When something surprises you, add one line to `CLAUDE.md`, and remove lines that are no longer true.
