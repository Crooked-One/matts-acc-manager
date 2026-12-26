# Stage briefs

Each section says what to put in the brief. `../shared/worker-rules.md` already covers the worktree, `.venv`, what not to touch, cleaning up and the report, so do not repeat those.

Every brief has five parts:

1. `Read <full path>/shared/worker-rules.md and follow it.`
2. Two or three sentences of background: the issue, what is done, what comes after.
3. The task, with files, commits and the user's decisions that affect it.
4. The tests of the impacted areas: Python test files, and test plans with their groups.
5. What is out of scope, including issues already filed, and what done means.

Give the worker what you know and say where it comes from. Do not present a guess as a fact.

From the end of Build on, every check of the impacted areas must pass, on any branch. Before that, only the checks the Tests stage wrote or corrected may fail. A check that fails because the design changes what it expects is corrected with the change, never loosened.

## Sync

- Merge `upstream/main` into the branch with a merge commit, not a rebase.
- Say how many commits each side has that the other lacks, which files conflict in a trial merge, and what each side was trying to do there.
- Both sides' behaviour must survive. The worker reads the history of a conflicting part before choosing, and looks for problems in the files that merged cleanly.
- The version is the parent's, the same everywhere `CLAUDE.md` says it appears.
- Run the tests of the areas that the merged commits changed, and load those areas in a browser.
- **Done:** the merge is committed, there are no conflict markers, and each conflict is explained.

## User experience

What the user sees and can do, and what the app promises. Not how it is built: no mechanism, API, functions or data formats. Where the experience needs something technical, it is a requirement ("the app must be able to tell that ...").

- Give what is known about the problem, and say which parts are an idea and not a decision, such as an approach that the issue suggests.
- Look at the running copy first (`docs/qa_server.py`, in the browser), so that the proposal fits the app's dialogs, colours and wording. See the problem happen once, if possible.
- The document, `docs/<name>-ux.md`, has:
  1. the problem from the user's side, and when it really happens
  2. today and in future, step by step for the main situations
  3. every new or changed screen, message, button and state, with exact wording and a text wireframe; also focus, keyboard, screen reader and phone width
  4. every place where it can come up, each with its behaviour or the reason to leave it alone
  5. what must not change: a numbered regression list (R1, R2, ...) with the source of each item, from the code and the older designs
  6. two or three approaches, what each costs the user, and a recommendation
  7. decisions, with who made each, and at most four open questions with options, written as if the recommendation were accepted
  8. numbered requirements for the design (UX-1, UX-2, ...), each one visible to a user or a test, and what is out of scope
- What the user needs in order to decide comes first and takes at most five minutes to read. The rest is marked as reference. Leave out sections that a small change does not need.
- A mock-up in `.claude/run/ux-mockup.html`: one self-contained page with the app's real styles that shows each new state at desktop width and at 375 px. The worker looks at every state in full.
- Open questions go into the proposal and the report, not into NEEDS ANSWERS, so that the user decides on everything at once.
- No app code, technical design, prototype or test plan.
- **Done:** the document is committed as a proposal, the mock-up exists, and the report has the experience in five lines and the open questions.

Send the user's changes to the same worker. When the user approves, record it yourself: the status and the decisions in the document, in a commit of its own.

## Design

- Read the issue with `gh issue view`. Use the `plan-feature` skill, job "Write a design", sized to the change.
- If there is an approved `docs/<name>-ux.md`, name it and its commit. It is the specification: the design does not reopen it or add visible behaviour. If something in it cannot be built, contradicts itself or costs far more than it is worth, the worker returns NEEDS ANSWERS with evidence and options.
- The design maps every UX requirement to the section that delivers it and the behaviour in section 6 that proves it, and says for each item of the regression list whether it is at risk and why it still holds.
- Restate the outcomes the issue asks for, and name the nearby code and documents it must fit in with.
- List what must be looked up rather than remembered, such as game data. It needs a source, and disagreements between sources are flagged.
- The worker returns its questions for the user before writing, as `plan-feature` step 1 says.
- Prove the risky parts with the prototype. Name the one result that would show it works.
- Run the existing tests of the impacted areas once, on the prototype only.
- No app code in the checkout, no tests, no test plan and no browser. Section 6 tells the Tests worker what to prove and which older checks to correct, and names the tests of the impacted areas.
- **Done:** `docs/<name>-design.md` is committed and makes sense without this conversation, because later workers only have the document.

## Tests

Always a new worker, never the one that wrote the design: whoever designs a feature tests what they had in mind. It comes before Build because a check written after the code tends to repeat what the code does.

- Use `plan-feature`, job "Write the tests". Name the design and its commit, and quote the words with which the user approved it. Without them, do not start this stage.
- List what the tests must cover, starting with the central check, the steps by hand in older plans that the change touches, and any test problems the design stage reported. With a user experience document, that includes its exact texts and its regression list.
- The worker checks only its own work: its new and corrected checks, once, on the unchanged app. No other tests and no QA pass; Build and QA do those.
- It reports problems in the design and does not redesign.
- No code in `app/`.
- **Done:** the Python tests, test plan, test data and corrected older checks are committed, and the report says which checks fail on the unchanged app and why, which pass and what they guard, and any design problems.

If it reports a design problem that affects what a check expects, settle it before Build: the Design worker corrects the design, then the Tests worker its checks. If the correction would change what the user approved, ask the user first.

## Build

Always a new worker, never the one that wrote the design or the tests.

- Use `plan-feature`, job "Build a design". Name the design, the commit with the tests, and the checks that fail there. Quote the approval, as for Tests.
- Say which files in `app/` are expected to change.
- The worker writes the code only and makes the failing checks pass without changing what a check expects. If a check looks wrong, it leaves it failing, finishes the rest and reports it with evidence.
- Read the diff afterwards as a reviewer would, including how it meets the code around it.
- No browser by hand. Report which steps by hand in older plans touch the changed code, by plan and ID.
- **Done:** the code is committed, the Python tests and check groups of the impacted areas are at 0 failed, apart from checks reported as wrong, and the report has any difference from the design.

If the design turns out to be wrong or incomplete, the worker corrects small things that follow from what the user approved, in the design too, and lists them. If a correction would change what the user approved, it stops and reports, and you tell the user.

If you agree that a check is wrong, the Tests worker corrects it and the Build worker runs the tests of the impacted areas again, before QA. If you do not, send Build back to the code.

On the small route there is no design: describe the approved change exactly, quote the approval, and ask for a check that fails before it and passes after it, where that is practical. Then the tests of the impacted areas.

## QA

Always a new worker, never one that wrote the design, the tests or the code.

- Say so: "You did not write this code. Do not treat earlier passing results as evidence."
- Give the commit to test, the commit before the change, and the test plan. It stands alone. Give the user experience document too, if there is one: QA compares the app with it, because a test plan can repeat a mistake of the design.
- Run the Python tests and check groups of the impacted areas, then do what this feature's plan leaves to eyes and hands. Do not repeat scripted steps by hand.
- Then the steps by hand in older plans that you name, by plan and ID: at most ten, chosen from the build report. The rest are reported in one line as not run.
- Try up to ten cases in the impacted areas that the plan does not cover, in the browser where they show there. Suggest some that suit the change: saving twice quickly, switching tabs or views during a save, a refused save followed by a corrected one, an expired login, damaged files, phone width.
- For anything wrong, check whether the earlier commit does the same, so new problems are kept apart from old ones.
- List issues already filed, so they are not reported again.
- Report, do not fix. No commits. Details go in `.claude/run/qa.md`. Older plans ask for `.qa/report.md`, but cleaning up deletes that folder.
- **Done:** a verdict (ready to merge or not), counts per plan, and problems described well enough for someone without this context.

**On the small route:** the tests of the impacted areas, a look in the browser at each thing that changed, and two or three extra cases. A label change does not need a full QA run.

**Recheck after a fix:** a new worker with a narrow brief: the problems, the fix commits, the code they touch, and the tests of the areas the fix impacts. Try to break the fix, in the browser where it shows there, and do not repeat QA's exploration.

## Fix

- Give each problem the user chose to fix: its ID, steps, expected and actual result, and the likely place. Name the problems they chose to file or leave as out of scope.
- Reproduce first. You may suggest a fix, but the worker may choose a better small one and explain why.
- Add a check for each problem that fails before the fix and passes after it. Update the design where its behaviour changed.
- Run the tests of the areas the fix impacts. Leave the browser to the recheck, unless a problem can only be reproduced there.
- **Done:** committed, with the result of each reproduction before and after.

## Parent PR

Only when the user asks for it.

- `git log upstream/main..development` lists what the PR would carry, which may be more than this issue. Ask the user first whether to send all of it or part. Always leave out the fork's own files, listed in `CLAUDE.md` under "PRs to the parent project".
- The worker makes the PR branch, and this is the one stage where it creates a branch: from `upstream/main`, in this worktree, with only the agreed changes. It reruns the tests that still apply there, without committing the fork's test files.
- It writes the title and description to `.claude/run/pr.md`: what changed and why, grouped by feature, and what was not tested.
- **Done:** the branch is committed locally and the text is ready. Show the user the exact title, description and file list. After their yes, you push the branch to the fork and open the PR with `gh pr create -R` and the parent's name.
