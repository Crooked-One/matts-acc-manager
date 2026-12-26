# Worker briefs

Every brief has:

1. `Read <full path>/shared/worker-rules.md and follow it.`
2. The target, the kind of run, the base commit, and what earlier workers found.
3. From Tests on: the path of `.claude/run/plan.md`, and the user's approval, quoted.
4. The task below, the files it may change, the tests of the impacted areas, and what is out of scope. Say which bugs are already filed.

The rules cover the worktree, `.venv`, cleaning up and the report, so do not repeat those. Where a brief says not to run tests or commit, it goes before the rules.

## Survey

Read-only: no changes, tests or commits.

- Find what costs the most to work with: files over about 60 KB (the Read tool refuses about 25,000 tokens at once), functions over about 100 lines, code that exists twice, code nothing calls, finished documents that searches keep hitting. Measure with commands; do not read whole files.
- Use `git log` to see what changes often. A large file nobody touches costs nothing.
- For each candidate, check which open issues, unmerged branches and test gaps touch it.
- Leave alone what is only a matter of taste, and files under about 40 KB.
- **Done:** at most three candidates, best first, each with one change that fits one run, its benefit with numbers, its risk and the missing tests. Or "nothing is worth doing", with the reason.

## Plan

Changes no tracked file, runs no test suite and makes no commit. The plan goes in `.claude/run/plan.md`, at most 80 lines, so that it adds no document to the project.

- Read the target and find everything that depends on it: callers, shared variables, load order, comments and hints that say where it is, and tests that read the source.
- The plan has:
  1. the one change, naming functions rather than line numbers
  2. **every file that may change**, with the reason
  3. what stays where it is, and tempting changes that are left out
  4. the behaviours at risk, each with the test that covers it (Python file, or plan and group), or "missing". These tests are the impacted areas that later steps run
  5. the browser steps for QA: at most eight
  6. lines in `CLAUDE.md`, skills and documents that will no longer be true
  7. whether it can go to the parent project as it is
- If the target needs more than one change, plan the one with the best ratio of benefit to risk and list the others as possible later runs.
- If the change is not worth its risk, say so instead of planning it.

**For a split of `app/static/app.js`:**

- The new file is a plain script in `app/static/` with its own `<script src>` line in `index.html`. No modules and no build step.
- Plain scripts share their top-level names. Code that runs while loading needs what it uses loaded first; function bodies do not care about the order. The wiring at the end of `app.js` runs while loading.
- Do not copy the version number from the head of `app.js` into the new file.
- A new script needs its own `"use strict";` line, because it counts per script. The move check prints it.

**For a documents run:** a design or user experience document is finished when its change is merged, and no unmerged branch or open issue builds on it. List each one, the rules in it that still matter and are stated nowhere else, where each rule should go, and every link to it. Test plans and `docs/qa_*` stay: they are run.

## Tests

Only what the plan marks as missing, on the unchanged app.

- The tests describe what the app does today, including behaviour that looks wrong. They must pass now and after the change.
- Test behaviour, not where code lives.
- If tests read the source by file name, make them work before and after the move. For `app.js`: `docs/qa_page.js` runs every `<script src>` of the page in order, and E14 searches `app/static/*.js`.
- **Never change what an existing check expects.**
- Name a new Python test file in `.github/workflows/docker.yml`.
- **Done:** committed, no change in `app/`, and the tests of the impacted areas pass.

## Change

- Make the change in the plan and nothing else. No renaming, reformatting or fixing along the way.
- Do not touch tests, test plans or `docs/`. If a check fails, the change is wrong, or the plan is: report it.
- Correct comments in `app/` that name the old place. App code must not mention the fork's files, which `CLAUDE.md` lists.
- A new file gets its line in the map in `CLAUDE.md` in the same commit. A check fails if a Python file is missing there.
- **For a split,** run this. It prints every line that was changed, lost, added or put in another order, so a pure move prints nothing. Explain each line that it prints; a new Python file needs imports, for example.

  ```bash
  B=<base commit>; O=<old file>; N=<new file>; T=.claude/run/old.txt
  git show "$B:$O" > $T
  for f in "$O" "$N"; do
    awk -v f="$f" 'NR==FNR{a[++n]=$0;next} {k=i; while(++i<=n && a[i]!=$0); if(i>n){i=k; print "added or moved in " f ": " $0}}' $T "$f"
  done
  diff <(sort $T) <(sort "$O" "$N") | grep '^[<>]'
  ```

- **Done:** one commit, only files from the plan changed, the tests of the impacted areas pass, and the report has the output of the move check.

## QA

A new worker, which has done no other step. Say so: "You did not make this change. Do not treat earlier passing results as evidence."

- Give it the base commit, the commit to test and the plan.
- Run the tests of the impacted areas. For a split, run the move check from "Change" again; copy it into the brief.
- Read `git diff <base>` for the tests, plans and `docs/qa_*`: no check may expect something else, or have been removed or loosened.
- In a real browser, on the test copy: the tabs that use the changed code open without a console error (for a split of a script, every tab, because load order affects them all), then the plan's browser steps, with the changed part at desktop width and at 375 px. The command-line checks have no layout or keyboard, so only this shows them.
- Try up to three cases that the plan does not name.
- For anything wrong, check whether the base commit does the same.
- No fixes and no commits. Details go in `.claude/run/qa.md`.
- **Done:** a verdict, and each problem with steps and "new" or "older".

**Checking a fix:** send it to the same QA worker: the problem, the tests of the areas the fix impacts, the move check, and the browser only where the fix shows.

## Documents

The aim is less to read, not more. In a split or refactor run, handle only documents about the code that changed.

- Correct what is no longer true: the map and the "Find code" part of `CLAUDE.md`, the skills, test plans that say where code is, and `README.md` if it is affected. Search for the old names and places.
- `CLAUDE.md` is loaded in every session. Replace or shorten lines rather than adding any. Add a hint only if a worker in this run lost time for want of it.
- Do not record this run: no history, test results or "was moved from". Git has it.
- Finished design and user experience documents about the changed code: move each rule that still matters and is stated nowhere else to the test plan or `CLAUDE.md`, and correct the links to them. **List them for deletion, with the reason, but do not delete them.** The user decides, and you will be resumed.
- **Trimming a document of a feature that is built:** cut the code blocks, test lists, requirement tables and definition of done. Keep decisions with their rejected alternatives, sources, rules, traps, open checks and existing issues. Keep the section numbers, because other files refer to them. Check what stays against today's code, and correct what is no longer true. First search the test plans for `readFile("docs/<name>`: some checks read tables from a design, and those must stay.
- **Record the review** in one line above "## 1.", replacing an older one: `Reviewed: <date>, trimmed.` or `Reviewed: <date>, nothing to trim.` After trimming, add the command that shows the full version: `git show <commit>:docs/<file>`. Which to look at next: first those without the line (`grep -L '^Reviewed:' docs/*.md`), then the oldest (`grep -H '^Reviewed:' docs/*.md | sort -t: -k3`). `git log --since=<date> --oneline -- app` shows what has changed since.
- Never change what a check in a test plan expects.
- **Done:** committed, the checks that read the changed documents pass, the size of `CLAUDE.md` and `docs/` before and after, and the list of proposed deletions.

After the user's yes: delete exactly the approved documents, check that nothing links to them, run the checks that read the changed documents, and commit.
