---
name: loop-review
description: Repeat review and fix passes on a pull request in subagents until no finding of medium or high severity remains, then run `review-tests` and `rm-comments`, and report each finding and each fix. Each round runs `review-pr` in one subagent and `resolve-pr-comments` in a second subagent. Use when the user asks to review and fix a pull request until it is clean, to loop review and resolve, or to run loop-review on a pull request URL.
---

Arguments: $ARGUMENTS

`$ARGUMENTS` contains the following:
- The URL of the pull request.
- Optional: the maximum number of rounds. If the arguments give no number, use 5.
- Optional: more instructions for the reviews or the fixes.

# Review loop

Run review rounds on a pull request until no finding of medium or high severity remains. Each round has two subagents: a reviewer that runs `review-pr`, and a resolver that runs `resolve-pr-comments`. After the last round, run `review-tests`, then `rm-comments`, yourself. Then give the user a list of each finding and each fix from all rounds.

You are the orchestrator. Do not review or fix code yourself, except as `review-tests` and `rm-comments` say in steps 6 and 7. The subagents do the rest of that work. You keep the ledger, decide when the loop stops, and talk to the user.

## 1. Prepare

1. Load the pull request with the tools for the source control service in the JessStack glossary. Record the title, the number, the repository, the source branch, and the target branch.
2. Read the `pr review delivery` line and the `review report directory` line of the glossary. If the delivery line is missing or holds another value, use `report`. If the directory line is missing, use `~/jessstack/reviews`.
3. Run `git status`. If the working tree has uncommitted changes, stop and ask the user what to do with them. A resolver commits each change in the tree, and the user's changes would go into the pull request.
4. Check out the source branch and pull it.
5. Create the ledger file `<repo>-pr-<number>-loop-review-<YYYYMMDD-HHMM>.md` in the review report directory. Create the directory if it does not exist. Write the pull request URL, the title, and the date at the top.

If a service returns a 401, a 403, or another "unauthorized" error at any step, stop all work and tell the user. Do not try a different tool.

## 2. Review

Spawn one subagent with the Agent tool. Give it this prompt, with the values filled in:

```
Load the `jessstack:review-pr` skill with the Skill tool and review the pull request <url>.
<more review instructions from the arguments, if any>
When you finish, return each finding that survived the filter pass, in this format:

- severity: high | medium | low
  category: <category>
  confidence: <confidence>
  location: <path>:<line range>
  issue: <issue>
  fix: <suggested fix>

Then return the path of the report file, if you wrote one, and the merge risk verdict.
If no finding survived, return "no findings".
```

`review-pr` writes "priority" in its comments. Priority and severity are the same value.

## 3. Record the review

Add each finding to the ledger. Give each finding an ID in the form `R<round>-<n>`, for example `R2-3`. Record the round, the severity, the category, the location, the issue, and the suggested fix. Set its outcome to `open`.

Compare each new finding with the entries from earlier rounds. A finding is a repeat when it names the same file and the same defect as an earlier entry. Line numbers can move after a fix, so do not match on lines alone. Record the ID of the earlier entry in the repeat.

## 4. Decide

Count the findings of this round with medium or high severity. Then use the first rule that applies:

| Condition | Action |
|---|---|
| The count is 0. | Stop the loop. Go to step 6. |
| Each counted finding repeats an entry that a resolver did not change, and it gives no new reason. | Pause the loop. Mark these findings `disputed`. Show each one to the user with the resolver's reason, and ask the user to choose: fix it, or accept the reason. If the user accepts each reason, go to step 6. If not, go to step 5, and put the user's answer in the prompt. |
| A counted finding repeats an entry that a resolver fixed two times. | Stop the loop. Mark the finding `open`. Show the user the two fixes and the finding, and ask the user how to continue. |
| This round is the last round that the arguments allow. | Stop the loop. Mark each counted finding `open`. Go to step 6, and list the open findings in the report. |
| None of the above. | Go to step 5. |

A finding of low severity does not keep the loop going. The resolver still reads it, because `resolve-pr-comments` resolves each open comment.

## 5. Resolve

Spawn a new subagent with the Agent tool. Give it this prompt, with the values filled in:

```
Load the `jessstack:resolve-pr-comments` skill with the Skill tool and resolve the open review comments on the pull request <url>.
<more fix instructions from the arguments, if any>
<answers from the user to earlier questions, if any>
Skip the `/rm-comments` step of the skill. The review loop runs it one time after the last round.
If you cannot ask the user a question, do not wait for an answer. Return the question.
When you finish, return one entry for each comment, in this format:

- location: <path>:<line range>
  issue: <the issue that the comment names>
  outcome: fixed | no change | question
  reason: <what you changed, or why you made no change, or the question>
  changes: <path>:<line> for each changed location
  evidence: <the test or command that proves the fix, and its result>
  commit: <commit SHA>

Then return each workaround that you found, with path:line.
If a check failed and you could not fix the cause, say so first, and give the check and its output.
```

When the delivery is `report`, the comments are not on the pull request. Add these lines to the prompt:

```
The review comments are in the report file <path>, not on the pull request.
Do not reply to comments on the pull request. Put your replies in your return.
```

When the resolver returns:

1. Match each entry to a ledger finding by location and issue. Set the outcome of the finding to `fixed`, `no change`, or `question`. Record the reason, the changed locations, the evidence, and the commit SHA.
2. Add each workaround that the resolver found to the ledger.
3. If the resolver reports a failed check that it could not fix, stop the loop. Show the user the check and its output, and ask the user how to continue. Do not start a new round until the user answers.
4. If the resolver returns a question, ask the user the question. Give the answer to the next resolver.
5. Save the ledger.
6. Pull the source branch, then go to step 2 for the next round.

## 6. Review the tests

1. Pull the source branch.
2. Run the `review-tests` skill yourself. Do not run it in a subagent. It spawns the `test-guy` agent, and it can need approval from the user. Give it the merge base of the source branch and the target branch as the base commit. Give it the acceptance criteria of the linked work item as the requirement, or the pull request description if no work item is linked.
3. Commit the changes from `review-tests` and push them. If a test fails and you could not fix the cause, do not push. Show the user the test and its output, and ask the user how to continue.
4. Add the report of `review-tests` to the ledger. Name each change that it made to product code, because no review round read that change.

## 7. Remove comments

1. Run the `rm-comments` skill yourself. Do not run it in a subagent. It spawns the `comment-terminator` agent, and it can need approval from the user. Give it the diff of the source branch against the target branch as the scope.
2. Commit the changes from `rm-comments` and push them.
3. Add the report of `rm-comments` to the ledger.

## 8. Report

Write the final report to the ledger file. Then show the same report to the user. The result is `clean` only if the loop stopped with a count of 0 and `review-tests` left no failed, flaky, or weakened test open. Use this template:

```markdown
# Loop review: <pull request title>

<pull request URL>

Rounds: <n>. Result: <clean | stopped: reason>.

## Findings

| ID | Severity | Category | Location | Issue | Outcome | Fix |
|---|---|---|---|---|---|---|
| R1-1 | high | bug | `src/a.rs:40-52` | <issue> | fixed | <what changed>, `src/a.rs:44`, <commit>. Evidence: <test and result>. |
| R1-2 | medium | logic | `src/b.rs:10` | <issue> | no change | <the reason> |

## Workarounds found

<each workaround with path:line, or "none">

## Test review

<the report items of review-tests, with the commit>
<each change to product code that no review round read, with path:line, or "none">

## Comment cleanup

<the report items of rm-comments, with the commit>

## Open items

<each finding with the outcome open, disputed, or question, and each open item from review-tests or rm-comments, or "none">
```

Include each finding from each round, of each severity. Include a repeat as its own row, and name the earlier ID in the Issue cell.

If the user configured a notification mechanism in the glossary, notify the user with this message:

```
The review loop on <pull request URL> finished after <n> rounds: <clean | stopped: reason>.
```
