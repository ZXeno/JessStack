---
name: plan-work-item
description: Create an implementation plan for the provided work item. Do not use for small changes.
---

# Plan Work Item

Create a plan for the work item provided by the user. Do not use this skill if no work item was provided. This skill does not permit any changes unless the user explicitly says so.


## 1. Read the Work Item

If no work item was provided, stop and instruct the user to provide a work item with the following message: `You did not provide a work item to plan. Please provide a work item for us to review.` and stop.

1. Retrieve and read the work item using your related tracker tools.
2. If the work item is not assigned to you, ask the user if they would like the work item assigned to them.
3. If it is not already, move the work item to "In Progress", or equivalent.


## 2. Read the code

1. If the user did not provide a repository, and the PWD is not a repository, ask the user for the relevant repository path. If none is provided after request, stop.
2. Ground yourself in the codebase of the repositories. Load any relevant code language skills for the languages used in the codebase. If there are no acceptance criteria, stop and advise the user to run the `/feature-spec-grill`.
3. If the work item already contains acceptance criteria:
  - Invoke the `/design-the-solution` skill.
  - Identify where in the repository changes need to be made to meet the acceptance criteria defined in the work item.


## 3. Align With Expectations

1. Identify the goal of the work item through its description and acceptance criteria.
2. Identify gaps, contradictions, assumptions, and vagueness between the description and acceptance criteria where applicable.
3. `/grill` the user on the acceptance criteria and expected changes until you are both aligned and agree on the changes. If something comes from step 2 or is not clear, continue the grill until no questions remain. **DO NOT make any assumptions.**
4. After all of the grilling session, hunt down every hidden assumption in the proposed changes and test it with counter-examples.
5. For every finding that holds up, bring it forward and continue the grill with the user.


## 4. Write the plan

1. Show and explain each suggested change, citing file names and line numbers and the impact of the changes.
2. Incorporate any feedback provided into the plan. Repeat sections 2 and 3 if necessary.


## 5. Validate the plan

1. Spawn a fresh subagent. Give it the plan text, the work item ID, the acceptance criteria, and the repository paths. Give it nothing from the grill.
2. Tell the subagent to check the plan against the work item and the code, to make no changes, and to report each finding with the part of the plan it applies to and the evidence:
   - **References:** each file, line, type, method, project, and feature that the plan names exists and does what the plan says.
   - **Hidden assumptions:** each assumption that the plan depends on and does not state. Test each one with a counter-example from the code or the work item.
   - **Unstated behavior:** each change in behavior that the plan causes and that neither the plan nor the acceptance criteria state. Check callers, defaults, error paths, stored data, and public interfaces.
   - **Contradictions:** conflicts in the plan, or between the plan and the acceptance criteria.
3. Verify each finding against the code. Drop the findings that the code disproves.
4. `/grill` the user on each finding that remains, then update the plan.
5. If the update changes a reference, an assumption, or a behavior, run this section again with a new subagent. Continue until no finding remains.


## 6. Save the plan

1. Ask if the user would like to save the plan and where. If the user says yes and does not provide a location, save it to the repository root in a directory titled `.impl-plans`. Ensure the directory is included in the repo's `.gitignore` file.
2. If the user does want to save the plan, generate a `/handoff` document and save it to the location specified in step 1. Afterwards, open the file in the default program for markdown files.


## Finish

1. Run `/say-it-back` on the plan. Wait for the user to agree or propose changes.
2. If the user proposes changes, return to section 4.
3. When the user agrees, stop and await further instruction.
