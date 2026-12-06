---
name: full-send
description: Full-send the whole process. Take in a work item, plan out its implementation, begin and delegate work where possible, utilize subagents to review and comment, resolve the comments, do code/repo cleanup, and merge the work. Only use this when you are confident that the work can be completed with a high-confidence of success, and there are virtually no negative consequences.
---

Arguments: $ARGUMENTS

`$ARGUMENTS` contains the following:
- A work item URL or ID. Retrieve this using the user's tracker tools available to you.
- Additional clarifying or expounding instructions.

# Full Send

The user has given you a work item to see through to completion. Begin the work, follow any additional instructions provided, and follow the flow until you've completed the task.

## Gathering Goals, Instruction, and Context

Using your tracker tools, read the work item details for the work item provided by the user. Read the description, the acceptance criteria, any additional comments or files attached to the work item. If there are files attached, ensure there is no PII to be read in the files prior to reading them. Skip any files that are marked to contain sensitive data. Read any linked issues, parent or prior related work items. You want as much context for the work you are about to plan. If the work item contains no acceptance criteria, and no way to identify the work is complete, stop and run `/feature-spec-grill` on the story with the user and notify them you are awaiting further instruction.

## Planning your work

Ground your understanding in the codebase you are working in. Utilize subagents to explore the codebase where applicable for large codebases. Load any relevant skills for the language(s) you are working in. Invoke the `/code-writing-helper` skill. Then, `/design-the-solution` to meet the work's acceptance criteria. Write an implementation plan to a directory in the repo root called `.impl-plans`. Map each acceptance criterion to one or more plan items, and to the evidence that will prove it: a test name, a command and its expected output, or a screenshot where applicable. Ensure this directory is excluded in the repo's `.gitignore` file.

## Branching

If the project, rules, or other guidelines have no declared branching strategy, use the below for creating new branches.

Format: `{iter}/{work_item_id}_{description}`

| Part | Value |
|---|---|
| `{iter}` | The name of the iteration of the card. If the card has no iteration, leave out `{iter}` and the slash after it. |
| `{work_item_id}` | The first 8 characters of the card ID. |
| `{description}` | 1 to 5 lowercase words from the card name, joined by hyphens. |

Examples:

- `0.2.2/6df742c7_project-rule-checks`
- `6df742c7_project-rule-checks`, for a card with no iteration.

## Implement

Create a new branch from the repo default branch. Use the format in "Branching". Implement the plan. Follow `/code-writing-helper`. Record each workaround you find with `file:line` and fix it. If the fix results in another workaround, rework it and `/design-the-solution` to fix the underlying root-cause of the workaround.

At the end of your implementation pass, run the `/rm-comments` skill and wait for it to complete.

## Verify

1. If the project has a Dockerfile or a Docker Compose file, remove the local dev container, rebuild it, and start it. Send a request to it and confirm that it responds.
2. Verify the change as `/code-writing-helper` says. If a dev container exists, run the code against it.
3. Verification is complete when each acceptance criterion has evidence from a run. A clean build is not evidence.
4. For a frontend change, write the steps that I use to test the change by hand.
5. If a check fails and you cannot fix the cause, stop and /grill me. Do not create the pull request until the check passes or I approve.

## Record Facts

Add a fact to `agents.md` only when a future agent needs it and no check can enforce it. Write facts about the codebase only. Do not name cards or stories. 

## Pull Request

Commit the changes made during implementation. Create a pull-request to the default branch (typically `main`, `master`, or `trunk`).

1. In the pull request description, write the following information:
  - The work item title and id
  - A short but detailed description (like a changelist) of what the change does
  - The manual test steps, for a frontend change.
2. If possible, add a comment to the work item with these sections:
   - **Verification.** Each acceptance criterion and its evidence.
   - **Findings.** Each workaround that you found, with `file:line`.
3. If the tracker's work item has a field to track the pull request and it is not set or does not contain the pull request, add it to the work item.
4. If the user has configured their notification mechanism, notify the user via that defined process. If no notification mechanism has been configured, do not utilize a notification mechanism and omit any mention of it.


## Code Review - Fix - Repeat Loop

1. Spin up a subagent to perform a `/review-pr` pass. If the user has asked for a more thorough, adversarial, deep, skeptical, or other higher-powered code review, use the `/adversarial-pr-review` skill.
2. If any findings from the review pass are considered blocking, or of medium priority or higher, run a separate subagent to perform the `/resolve-pr-comments` skill.
3. Repeat the previous 2 steps until no more findings meet those criteria.


## Implementation Report

Create a detailed summary of implementation changes as a markdown document and save it to the same directory as the plan. Use the file name format of `{work_item_id}_implementation_report.md`. List all files changed, what lines were changed, and a summary of tests used to validate acceptance criteria. Facts created and written in the `Record Facts` step should be included in an implementation report here, which will be saved alongside the implementation plan in `.impl-plans` directory.


## Completion

1. Ensure all prior agents have completed their work and are closed out.
2. Ensure the implementation report exists, is accurate to the information, and was successfully written.
3. Invoke `/complete-pr` skill.
4. Monitor any applicable CI for completion, and if any errors are raised, notify the user.
