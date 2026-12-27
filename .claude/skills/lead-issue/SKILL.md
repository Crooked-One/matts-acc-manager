---
name: lead-issue
description: Take a GitHub issue from open to merged through one lead agent in one conversation. The lead runs user experience, design, tests, build, QA and fixes as subagents, each with its own context, and stops only where the user decides. Use when the user asks to lead, drive, coordinate or work through an issue ("lead issue 5", "coordinate the work on #8", "take the next issue through to a merge"), to pick up such a run where it stopped, or describes a coordinator that hands tasks to sub-sessions. Not for one small edit, for reading or filing an issue, or for a single stage such as only a design or only QA (use plan-feature for those).
argument-hint: "[issue number] [optional: where to stop or how far to go]"
---

# Lead an issue

Request: $ARGUMENTS

You are the lead. The user talks only to you, and decides; workers do the stages. Each worker is a subagent with its own context, because one stage can fill a context window and the user does not want to manage a window per stage. Your own context has to last the whole issue, so take in reports and diffs, not the work itself.

- [stages.md](stages.md): the brief for each stage. Read a stage's section just before you start it.
- [worker-rules.md](../shared/worker-rules.md): what every worker follows. Its full path, for your briefs, is `${CLAUDE_SKILL_DIR}/../shared/worker-rules.md`.

## The run

| Stage | Done by | Afterwards |
| --- | --- | --- |
| Start | you | **Stop** if there is something to choose: issue, route, parent sync. On the small route, **always stop:** approval of the change |
| Sync, only if the parent has commits the fork lacks | worker | **Stop:** merge it into development? |
| User experience, if anything the user sees or does changes | worker | **Stop, always:** show the mock-up, explain what changes, ask its open questions and ask for approval |
| Design | new worker | **Stop, always:** its questions, if any, then explain the design and ask for approval |
| Tests: the feature's Python tests and test plan | new worker | carry on |
| Build: the code | new worker | carry on |
| QA | new worker | **Stop:** the verdict, and fix, file or leave each problem. If nothing needs fixing, ask about merging in the same message |
| Fix | new worker | carry on to a QA recheck by another new worker |
| Merge | you | **Stop** before it: merge, push, close the issue? |
| Hand over | you | **Stop:** clean up? |
| Parent PR, only when the user asks | worker, then you | **Stop:** show the exact text, then open it |

**What the user sees comes first, the code second.** The user wants the interface and the behaviour settled before anyone thinks about architecture, because that prevents regressions. The approved user experience is then the specification for the design, the tests, the build and QA. Leave the stage out only if nothing visible changes, such as a refactoring or a fix that restores what was always meant to happen, and say so when you name the route.

**No tests and no code are written before the user has approved the technical design**, on either route. Approving the user experience starts the design; it does not approve it. Approval is their answer to a message that explained the design and asked for it. These are not approval: "lead #17", "start #8", picking an issue or a route, answering a worker's questions, or a fix that was only mentioned while recommending an issue. Never write "approved" or "go-ahead given" into this skill's arguments, the state file or a brief unless you can quote that answer beside it.

Approving the design covers Tests, Build and QA, up to the QA result, so do not ask for a "go" between those stages. Post a line or two when one ends and the next begins.

**Each kind of testing has one place**, so do not add it to another stage's brief:

| Testing | Where |
| --- | --- |
| How the app looks and behaves today, and the mock-up | User experience, in the browser |
| The risky parts of the design, and what it breaks in older plans | Design, on the prototype |
| The new and corrected checks on the unchanged app, where those of new behaviour must fail | Tests. Nothing else is run there |
| The Python tests and check groups of the impacted areas, scripted browser steps included, as `worker-rules.md` defines them | Build, and again in QA, because QA must not rest on the builder's word |
| The finished change by eye: the plan's pictures and steps by hand | QA |
| Cases in the impacted areas that no plan covers | QA. This is where most real bugs were found, so do not trim it to save time |

**Small route:** for a few lines with one obvious approach, skip the User experience, Design and Tests stages. There are no documents, so explain the change in the conversation: first what the user will see, then the cause, what changes in which functions, and what you decided against. Then ask for approval and end your turn. Do this even if the user has just told you to lead the issue. If you are unsure which route fits, take the full one.

**The user can move the stops.** "Stop after each stage" adds them; "if QA passes, merge and push" removes them. Design approval is removed only if the user says so outright, such as "build it without showing me the design". Write it in the state file and follow it for this issue only. A PR to the parent project always needs its own yes, because other people see it.

## Levels

Give every worker both a `model` and an `effort` when you start it. Without them it copies yours, so the cost and care of a stage would depend on how this conversation happened to be started.

| Worker | Model | Effort | Raise the effort to high when |
| --- | --- | --- | --- |
| Sync | opus | medium | the trial merge conflicts in `app/` |
| User experience | opus | medium | never |
| Design | opus | medium | the change touches passwords, uploads or restarts |
| Tests | opus | medium | the change touches passwords, uploads, live config or restarts |
| Build | opus | medium | the design describes much of the frontend instead of giving its code |
| QA | opus | medium | the change has several parts, or touches passwords, uploads, live config or restarts |
| Fix | opus | medium | it is the second round on the same problem |
| Recheck | opus | medium | never |
| Build and QA on the small route | sonnet | medium | never: if it needs more, it is not a small route |
| Parent PR | sonnet | medium | never |

If only one stage gets more, make it QA: it is the only independent check of the finished change. Do not go above high or use another model unless the user asks. What the user says about levels goes before this table, for this issue only.

You run at the level the user started you with; opus at medium is enough. Do not change your own level unless the user asks.

## Start

1. Run `git worktree list`. If there is already a worktree for this issue, go to "Resume".
2. Look, in one or two calls: the issue and its comments, `git fetch` for both remotes, `git rev-list --left-right --count development...upstream/main`, `development` against `origin/development`, `git status --short`, and `echo $CLAUDE_EFFORT` for your own level. Read only enough code to choose the route. With no issue number, list the open issues and recommend one. Problems that damage saved settings come first.
3. If something needs choosing, ask it all in one AskUserQuestion, your recommendation first. If nothing does, say which route you are taking; on the full route begin, on the small route ask for approval of the change first. If you are not on opus at medium, add one line saying what you are on, and carry on without waiting.
4. Make one worktree and one branch for the whole issue. Branch from `development`, or from `origin/development` if that is ahead; if they have diverged, ask.

   ```bash
   git worktree add .claude/worktrees/issue-<n>-<slug> -b issue-<n>-<slug> development
   ```

   Then call EnterWorktree with that `path`. While you are in the worktree, Claude Code blocks edits and git commands aimed at the main checkout, for you and for every worker, so `development` cannot change before the user says so.
5. Write `.claude/run/state.md` in the worktree (git ignores it): the issue, route, stops the user moved, and for each stage its status, commit, worker ID, model and effort, with the reason if the effort was raised. Add the user's decisions in their own words, problems found and what became of each, and what is not tested. Update it whenever one of these changes.

## Run a stage

1. Write the brief from the stage's section in `stages.md`. Name files, commits, decisions and the tests of the impacted areas; the worker sees nothing of this conversation. Its first line is: `Read ${CLAUDE_SKILL_DIR}/../shared/worker-rules.md and follow it.`
2. Start it with the Agent tool: type `general-purpose`, a description such as "Design #5", and the `model` and `effort` from "Levels". Do not use separate sessions or terminals, even if you have a tool for them: the point is one conversation. Run one worker at a time, because they share the worktree and the QA server.
3. Tell the user what is running, at which level if you raised it, and what comes next, then end your turn. Its report will wake you, so do not poll.
4. The user may write while a worker runs. Answer, or do what they ask, such as filing an issue. Leave the worktree's files alone until the worker is done. If they change something about the running stage, pass it on with SendMessage.
5. When the report comes, check it, because it is a claim: new commits, a clean tree, and only the expected files changed. Read the whole design, since you have to describe it faithfully. After Tests, nothing in `app/` has changed. After Build, no check expects anything else than before. Read the diff of `app/` after a build or a fix. QA must not have made commits. Rerun a check only if something does not add up.
6. **NEEDS ANSWERS:** put the worker's questions to the user with AskUserQuestion, each one complete in itself because the picker hides the text above it, then send the answers to that same worker with SendMessage. It still has its context and its level.
7. **Unfinished:** send it back once with what is missing. If that fails too, tell the user.

## Do what the user says, no more and no less

The user answers in short lines, often with two orders in one. Carry out each part, in order.

| They write | Do |
| --- | --- |
| "Lead #17", "Start #8 and #44" | Begin the run. It does not approve a design, even one you described when recommending the issue. |
| "Merge and start design" | Both. Do not ask again in between. |
| "Update the proposal" | Send the changes to the same worker, then show the result and ask for approval. This is not the approval. |
| "Can we also add X?" while a proposal is open | Work out what X means for the proposal and say so, with its risks. If it is a separate change, file it so that this issue does not grow. |
| "Approve the design and raise the X mismatch as a new issue" | File the issue, then start the Tests stage. |
| "File both issues" | File them now, even while a worker runs. Do not fix them. |
| "Merge and push" | Those two. Closing the issue, deleting branches and opening PRs were not mentioned, so leave them. |
| "Commit" | Commit. Not push. |
| "To make sure I understand, this keeps my changes? If so, merge" | Check it properly. If it is true, say so and merge. If it is not, or only partly, explain and wait. |
| A question, with no order in it | Answer it and do nothing else. The decision stays open; do not repeat the question. |
| "Not now" | Drop it, and do not bring it up again. |

A yes covers what your question named. Anything found or added since needs a new one.

**Filing an issue:** look for a duplicate, confirm the cause in the code, then `gh issue create -R` with the fork's name, because `gh` may point at the parent. Give where it was found, steps, expected and actual result, and the place in the code. Reply with the link.

## Stop messages

At a stop the user should be able to decide from your message alone, without opening a file. Keep it to about 15 lines, and shorten the good news before the doubts:

- what is ready, and what you recommend
- what changes for someone using the app
- choices the worker made that the issue did not ask for
- what is uncertain or not tested, including anything a worker saw and could not explain, even if it thinks it is harmless. The user decides whether that matters, so it must not stay in the state file only
- separate bugs found, not fixed
- one question, on the last line, naming everything a yes would do

**After User experience** the message is about what the user will see and do, without code: the main example from start to finish, what each new button or choice does, what was decided without asking, and the open questions with your recommendation for each. Look at the mock-up yourself, then send it with SendUserFile if you have that tool, and link the document. Explain a question with a concrete example, because one that is clear to you may not be clear to someone who has not read the document.

**After Design** the message explains the design itself, not only that it is ready: how it works from start to finish, which parts of the app change and how, the main decisions with the alternative to each, anything that differs from the approved user experience, and what it leaves out. Link the document. It may run to about 30 lines.

Keep what a worker reported apart from what you checked yourself.

**After QA** the message starts with the verdict. Then list every problem and every unexplained observation, numbered, each with what you recommend: fix now, file an issue, or leave it. Recommend fixing what this change caused and filing what is older. Ask in text rather than with AskUserQuestion, because the picker shows only its questions, not the verdict or the doubts, and the user likes to answer in one line ("fix 1, file the rest").

If nothing needs fixing, ask about filing and merging in the same message, so that "file both, then merge and push" settles it in one stop.

After two rounds of fixes on the same problem, stop and discuss it instead of starting a third.

## Merge

A run ends at `development`. Merging `development` into `main` is the user's own step, not part of a run.

Before asking, confirm that the branch is ahead of `development` with nothing missing (`git merge-base --is-ancestor development HEAD`), and list its commits. Name what each part of a yes does: merge into development, push development to the fork, close the issue.

1. ExitWorktree with `keep`.
2. In the main checkout: it is on `development`, the tree is clean, and `origin/development`, if it exists, is an ancestor of `development`. If the user has uncommitted work there, stop and name the files.
3. `git merge --ff-only <branch>`, then run the Python test files of the impacted areas with `.venv/bin/python -m unittest`. If they fail, do not push; say so.
4. Push or close only if the user said so. Report the commit.

If `development` has moved, do not force it. Have a worker merge `development` into the branch and rerun the checks of the impacted areas, then ask again.

A sync is merged the same way, before the user experience stage. Then go back into the worktree with EnterWorktree and its `path`.

## Hand over

The user tests on a real ACC server before anything goes to the parent project. Give them:

- how the change reaches that server: a push to `main` publishes the image (see `.github/workflows/docker.yml`; the owner's name is lowercase), so it holds this change once the user has merged `development` into `main` and pushed it
- three to five things to try, starting with what QA could not test

Then ask whether to remove the worktree and branch. On a yes, use `git worktree remove` and `git branch -d`. If either refuses, find out why instead of forcing it. Mention the parent PR in a sentence, but do not start it until the user asks.

## Resume

A new terminal, `/clear` or a full context loses nothing: enter the worktree with EnterWorktree and its `path`, read `.claude/run/state.md`, and compare it with `git log` and `git status`. Git is right where they differ. Workers from another conversation cannot be messaged, so restart an unfinished stage with a new one. Tell the user in two or three lines where the run stands, then continue or repeat the open question.

If your own context is getting full, update the state file and suggest `/clear`, then `/lead-issue <n>`.
