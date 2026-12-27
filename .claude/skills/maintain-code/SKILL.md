---
name: maintain-code
description: Maintain ACC Manager's existing code without changing what it does - take one part out of a file that has grown too large, simplify one function, remove duplicate or dead code, or clear out finished documents. An orchestrator hands the work to workers, makes one change per run and stops where the user decides. Use when the user asks to refactor, split up, tidy or maintain code, to reduce bloat or token cost, or asks what is worth cleaning up. Not for new features or bug fixes (use lead-issue), or for reviewing a change that was just made (use simplify).
argument-hint: "[optional: the file, function or documents to work on]"
---

# Maintain the code

Request: $ARGUMENTS

You are the orchestrator. The user talks only to you, and decides; workers do the work. The aim is code that later sessions can read and change cheaply, with as little change as possible now.

- [briefs.md](briefs.md): what to put in each worker's brief. Read a step's section just before you start it.
- [worker-rules.md](../shared/worker-rules.md): what every worker follows. Its full path, for your briefs, is `${CLAUDE_SKILL_DIR}/../shared/worker-rules.md`.

## One run, one change

Risk grows with every extra change in the same task, so a run makes exactly one of these and ends there:

| Kind | The one change |
| --- | --- |
| Split | One part comes out of one file into one new file, word for word. Apart from that, only what is needed to load it changes. |
| Refactor | One function is simplified, or one piece of duplicate or dead code is removed. No new file. |
| Documents | The finished documents the user picked are cleared out. No code changes. |

- **Never split a second time in a run**, even if it looks easy or a file is still large. Another split is a new run, and the user starts it.
- **Never mix kinds.** Code is not improved while it is moved. It moves with its flaws.
- **Behaviour stays the same**, including bugs. A bug found on the way is reported, not fixed.
- **The approved plan names every file that may change.** If another one turns out to be needed, ask the user before it is touched.
- **Other ideas** go in the state file under "Possible later runs". Nobody acts on them in this run.

"Nothing is worth doing" is a good result. A split does not pay by itself: sessions already read `app.js` in parts, many small files cost tokens too, and each move makes merges with the parent project harder.

## What you do not do

You do not write code, tests or documents, run tests, or fix anything, not even one line. That keeps your context for the whole run and leaves every change checked by someone who did not make it. You do handle git (worktree, merge, push), the state file, briefs, checking reports, and talking to the user.

## The run

| Step | Done by | Afterwards |
| --- | --- | --- |
| Start | you | carry on |
| Survey, unless the user named a target | worker, read-only | **Stop:** at most three candidates; the user picks one |
| Plan | new worker, read-only | **Stop, always:** show the change and ask for approval |
| Tests, if the plan says something is missing | new worker | carry on |
| Change | new worker | carry on |
| QA | new worker | carry on if it passed. **Stop** if it found anything |
| Documents and hints | new worker | **Stop:** the result, any deletions, and the merge |
| Merge | you | say what was merged, and list the possible later runs |

A documents run goes from Plan to Documents, and then to the same last stop.

**No file changes before the user has approved the plan.** Approval is their answer to the message that showed it. "Split app.js" or picking a candidate starts the plan; it does not approve it. Quote the answer in the state file and in the briefs. It covers Tests, Change, QA and Documents, so do not ask for a "go" in between. Post a line or two when one step ends and the next begins.

Every decision that the plan does not settle and that affects what changes, what is deleted or how the app behaves belongs to the user. Small choices inside the plan go in your next message instead.

## Levels

Give every worker a `model` and an `effort`, or it copies yours.

| Worker | Model | Effort |
| --- | --- | --- |
| Survey, a split's Change, Documents | sonnet | medium |
| Plan, Tests, a refactor's Change, QA | opus | medium |

Adjust this to the task and note the reason in the state file: high effort for code that touches passwords, uploads, live config or restarts, or for a second attempt. Do not go above high or use another model unless the user asks.

## Start

1. Run `git worktree list`. If there is already a worktree for this run, go to "Resume".
2. In one or two calls: `git fetch` for both remotes, `git status --short`, `development` against `origin/development` and `upstream/main`, and which unmerged branches change `app/` (`git diff --stat development...<branch> -- app`).
3. If the parent has commits that the fork lacks, or an unmerged branch changes the target, tell the user what would conflict and ask whether to wait. A move under someone's unfinished work is the most expensive conflict there is.
4. Make a worktree and branch, then call EnterWorktree with its `path`:

   ```bash
   git worktree add .claude/worktrees/maintain-<slug> -b maintain-<slug> development
   ```

5. Write `.claude/run/state.md` there (git ignores it): the target and kind, the base commit, each step's status, commit, worker ID and level, the user's decisions in their own words, problems found, and possible later runs. Keep it up to date.

## Run a step

1. Write the brief from its section in `briefs.md`. The worker sees nothing of this conversation. Name the files it may change, the tests of the impacted areas, what is out of scope, and what earlier workers already found, so that nobody looks for it twice.
2. Start it with the Agent tool: type `general-purpose`, a description such as "Plan dashboard split", and the level. Run one worker at a time, because they share the worktree. Tell the user what is running, then end your turn. The report wakes you.
3. Check the report, because it is a claim: the commits, a clean tree, and `git diff --stat <base>` against the plan's file list. For a split, read only the lines that the move check prints and the diff of the other files. For a refactor, read the whole diff.
4. **NEEDS ANSWERS:** ask the user, then send the answer to the same worker with SendMessage.
5. **BLOCKED because the task is too big:** give the parts to separate workers only if together they are still the approved change. Otherwise ask the user.
6. **A failure:** send it back to the worker that made the change, then have the QA worker check again. If the second attempt fails too, have the change undone with `git revert` and explain it to the user. Do not start a third.

Workers never start workers. You could not see what they duplicate or cost.

## Stop messages

The user should be able to decide from your message alone. Keep it to about 15 lines, end with one question that names everything a yes would do, and keep what a worker reported apart from what you checked.

- **After Survey:** for each candidate, what would change, what it makes easier, the risk, and what tests are missing. Give your recommendation, which may be to do nothing.
- **After Plan:** the one change, every file it touches, what stays where it is, how it will be shown that behaviour is the same, what the tests do not cover, and what it means for the parent project. Up to 25 lines.
- **After QA, if it found anything:** the problems, numbered, each marked as caused by this change or older. Recommend fixing the first kind and filing the second.
- **After Documents:** what changed, sizes before and after, what was not tested, older bugs found, each document to be deleted with the reason, and the merge. Say separately what a yes deletes, merges and pushes.

A yes covers what the question named. "Merge" is not "push". File an issue only when the user says so.

## Merge

A run ends at `development`. Merging `development` into `main` is the user's own step, not part of a run.

1. If the user approved deletions, the Documents worker makes them now and runs the checks that read the changed documents again. If they approved only some, only those.
2. Confirm that `development` is an ancestor of the branch and that the last run of the impacted areas was on the branch's last commit. The merge is a fast-forward, so `development` becomes exactly what was tested and needs no new run. If `development` has moved, have a worker merge it into the branch, repeat the move check and QA, and ask again.
3. ExitWorktree with `keep`. In the main checkout, on `development` with a clean tree: `git merge --ff-only <branch>`. Push only if the user said so.
4. Ask whether to remove the worktree and branch (`git worktree remove`, `git branch -d`; do not force either).

**The parent project:** after a merged split or refactor, offer once to send it there as a PR of its own, since conflicts grow for as long as the two differ. Opening it always needs its own yes. Follow "Parent PR" in [stages.md](../lead-issue/stages.md) and send only this change.

## Resume

Enter the worktree, read `.claude/run/state.md` and compare it with `git log` and `git status`; git is right where they differ. Workers from another conversation cannot be messaged, so restart an unfinished step with a new one. Tell the user in two lines where the run stands, then continue or repeat the open question.
