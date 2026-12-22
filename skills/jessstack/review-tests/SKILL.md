---
name: review-tests
description: Spawn the test-guy agent on a change to run its tests and judge their signal, audit its report, then fix what it found. Restores tests, types, and contracts that were weakened to get a pass, fixes the code that they hid, and rewrites, merges, or deletes new tests that cannot fail or that repeat other tests. Use to review or clean up the tests of a branch, a diff, or a pull request, when a suite passes but you doubt it, or when the user asks to run test-guy. To write new tests, use unit-test-writing.
---

# Review tests

Spawn the `test-guy` agent. Audit its report. Fix the findings that you accept.

The agent did not write the tests, and it has no stake in a green run. If you wrote the change, you do. Trust its judgment unless a step below tells you to reject it.

## Scope

Use the base commit, the files, or the diff that the caller gives. If the caller gives none, use the change from the merge base with the base branch to the working tree. Include uncommitted and new files.

Find what the change must do: the work item, the acceptance criteria, or the request of the user. The agent needs it to tell a weakened test from a changed requirement.

## 1. Record the state

1. Copy each changed file to a backup directory in the session scratchpad. Record the path. Steps 3 and 5 restore files from this backup. Do not use `git checkout`, `git restore`, or `git stash` to revert. They remove uncommitted changes that existed before this skill ran.
2. Save the output of `git status --porcelain` and `git diff <base>` next to it. Step 3 compares them.

## 2. Spawn

Spawn the agent with the Agent tool and `subagent_type="jessstack:test-guy"`. Give it:

- the absolute path of the repository, and the base commit,
- the requirement, quoted. If you have none, say so,
- limits from the caller, for example "changed code only".

Do not defend the tests in the prompt, and do not name the edits that you think are fine. Do not repeat the rules of the agent.

Wait for the notification that the agent finished. Change no files in the repository before that.

## 3. Audit

1. Compare `git status --porcelain` and `git diff <base>` with the saved output. If the agent changed a file, restore it from the backup.
2. Run `python3 -B ${CLAUDE_PLUGIN_ROOT}/skills/jessstack/code-writing/scripts/test-diff.py --base <base>`. Check that the report covers each signal: weakened, unclear, justified, or counted as no effect.
3. Reject the report if one of these is true:
   - It claims a pass for a run with zero tests, or it gives no test count.
   - It leaves out signals.
   - It calls an edit justified and gives no requirement or `file:line`.
   - The code does not support the reason of a finding.
4. Check each finding before you act on it:
   - **Weakened.** Accept it, unless a requirement that you can quote asks for the edit. "The test was wrong" needs proof from the requirement or the callers, not from the new code.
   - **Cannot fail, weak assertion.** Break the code in the way that the finding names, run that test, then restore the file from the backup. If the test fails, reject the finding.
   - **Repeats another test.** Use the same method. Both tests must fail for the same break.
   - **Unclear.** Settle it from the code or the requirement. If you cannot, ask the user. In an unattended run, report it as open.
5. If you reject the report, spawn the agent one more time and name the failure in the prompt. If you reject the second report, go to step 6 and report the failure as open.

## 4. Plan

Invoke the `code-writing` skill. Follow it and its `references/testing.md` for each change.

1. Order the work: weakened tests and contracts, then failures and flaky tests, then low-signal tests, then missing tests.
2. If the root-cause fix behind a weakened test is larger than the scope, restore the test, and stop and `/grill` the user. Give the cause and the size of the fix. In an unattended run, leave the restored test failing, and report it as open. Do not weaken it again.

## 5. Fix

1. **Weakened test, type, or contract.** Restore the strict form first. Run the test and see it fail. Then fix the product code until it passes. If it passes at once, the weaker form had no purpose. Keep the strict form.
2. **Failed test.** Fix the code. Change the test only if the requirement contradicts it, and quote the requirement in the report.
3. **Flaky test.** Remove the cause: inject the clock, wait on the event, isolate the state. Do not add a retry, a longer sleep, or a skip.
4. **Low-signal test.** Rewrite it if the behavior matters and no other test covers it. Merge it if a table test can hold it as a row. Delete it if another test fails for the same defects, or if no defect can make it fail.
   - You can delete a test that this change added.
   - A test that existed before the change needs the approval of the user. In an unattended run, report it as open.
5. **Missing test.** Add it only for a behavior that this change added or changed.
6. Prove each test that you wrote or rewrote. Break the code, see the test fail, and restore the file from a copy that you made just before. For a bug fix, use `regression-proof.py` as `code-writing` says.
7. Run the commands from the agent's report again, then `test-diff.py`. Each signal that remains must have a justification. Run each fixed flaky test 10 times.

Do not fix tests outside the scope. Report them as open with `file:line`.

## 6. Report

Give the user a report with these items. Write "none" for an empty item.

- The verdict of the agent, and the final result: the commands, the exit codes, and the number of tests that passed, failed, and skipped.
- The number of new tests before and after this skill.
- Each weakened test, type, or contract, with `file:line`, what it let through, and the fix.
- Each defect in the product code that a restored test found.
- Each flaky test, with its cause and fix.
- Each test that you rewrote, merged, or deleted, with the reason.
- Each test that you added, with the break that proved it.
- Each finding that you rejected, with the evidence.
- Each edit that a requirement justifies, with the requirement.
- Each rerun of the agent, with the failure that caused it.
- Each item of open work, with `file:line`.
