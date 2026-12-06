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


## 4. Finalize the Plan

1. Show and explain each suggested change, citing file names and line numbers and the impact of the changes.
2. Incorporate any feedback provided into the plan. Repeat steps 2 and 3 if necessary.
3. Ask if the user would like to save the plan and where. If the user says yes and does not provide a location, save it to the repository root in a directory titled `.impl-plans`. Ensure the directory is included in the repo's `.gitignore` file.
4. If the user does want to save the plan, generate a `/handoff` document and save it to the location specified in step 3. Afterwards, open the file in the default program for markdown files.
5. Stop and await further instructions.
