---
name: resolve-pr-comments
description: Read through the review comments on a pull request and resolve them. Validate any claimed faults or errors, plan a solution for the issue, and push the fix with tests validating the fix.
---

# Resolve PR Comments

A pull request with open or unresolved comments has been provided. Read through the comments. Validate each claim specifically. Follow the steps below to resolve each comment and push a tested and validated fix for the claim.

## 1. Read

1. Read the comments on the provided pull request. If MCP server tools exist that work with the git service at the URL, prefer those tools.
2. If the pull request has a work item attached, linked, work item id provided in the pull request description, read the work item's description and acceptance criteria.
3. Check the source branch of the pull request.
4. Load the skills for each language that the change touches.
5. Read the code that the comments refer to. Read `agents.md` for additional context.

## 2. Plan

1. Validate each comment. If a comment is not clear, reply to the original comment with questions requiring answers to the issue and move on. Use the `/grill` skill for question formatting.
2. Invoke the `/design-the-solution` skill. Write a work plan that addresses each valid comment.
3. A review comment is a code correction. For each comment that names an error that can occur again, propose a check as `/code-writing-helper` says for corrections.

## 3. Implement

1. Implement the plan. Follow `/code-writing-helper`, `agents.md`, and the requirements on the card.
2. Reuse an existing component or implementation when one fits the task. Copy only patterns that pass the workaround check in `/code-writing-helper`. Record each workaround that you find with `file:line`.
3. If the root-cause fix is larger than the comment, ensure tests will cover the entire proposed fix and any potential regressions in code that the fix touches.

## 4. Verify

1. Verify the change as `/code-writing-helper` says.
2. Verification is complete when each valid comment and each acceptance criterion has evidence from a run. A clean build is not evidence.
3. If a check fails and you cannot fix the cause, stop and /grill me. Do not push until the check passes or I approve.
4. Run `/rm-comments`.

## 5. Push and Reply

1. Commit the changes and push them.
2. Reply to each open comment. Say what you changed, or why you made no change. Then resolve the comment.
3. Add a comment to the card with these sections:
   - **Verification.** Each acceptance criterion and each valid review comment, with its evidence.
   - **Findings.** Each workaround that you found, with `file:line`.
4. If the invocation of this skill is not in a subagent, notify the user according to their configured notification mechanism with this format:

```
I have resolved the comments left on pull request <pr_url>.
```
