---
name: create-pr
description: Open a pull request for the current branch, with a body that names the work items and holds a visual summary, evidence, and the merge-risk verdicts. Use whenever asked to create or open a pull request (PR). The JessStack glossary in CLAUDE.md defines the source control, the tracker, and the work item name.
---

# Create PR

Open the pull request with a body built from `<skill-dir>/resources/pull-request-template.md`. Keep prose brief.

## 1. Gather

- **Platform.** Find it as `visualize-pr` Step 1 does: the `source control` line of the JessStack glossary first.
- **Tools.** Use an MCP server for the platform first, then its CLI, for example `tea`, `gh`, `glab`, or `az repos`. If a call returns 401, 403, or another "unauthorized" result, stop and tell the user. Do not try a different tool.
- **Target branch.** The branch the user names, or the default branch of the repository.
- **Work items.** Take the ID of each work item from the user, the branch name, or the commit messages. Read each one with the tracker tools to get its title and full ID. If you find none, ask the user. If the user says the change has no work item, write "None" in the Work items section.

## 2. Write the body

Copy the template and replace each `< ... >` placeholder.

- **Summary.** Load the `visualize-pr` skill with the `Skill` tool. It selects the visuals and their format for the platform.
- **Evidence.** Show a before and an after. Use the best evidence that the change allows:
  1. Screenshots or a recording, for a visual change, when the environment can capture them.
  2. Execution output: name the exact test, sketch what it checks in a few lines of pseudocode, and show that it fails before the change and passes after it. Use console output when no test applies.
  3. Profiling output, before and after, for a change that can affect performance.

  For new behavior, write "None: new behavior." for the before. A change with no executable behavior, such as a documentation change, has no evidence. Write "None" in both fields, and say so in the Verification gaps.
- **Merge risk.** Load the `assess-merge-risk` skill with the `Skill` tool. Write the overall level in the `Merge risk` heading. Write the verdict of each category in its section, and its gaps as bullets. Keep the numerical score out of the body.
- **Rollback cost.** Name the target branch in the revert step. List each step that a revert does not undo.

Before you open the pull request, write the body to a file and run `grep -n '< .* >' <file>`. If it prints a line, a placeholder is left. Replace it or delete it, then run the check again.

## 3. Open the pull request

1. Push the branch if the remote does not have it.
2. Create the pull request to the target branch. Make the title the change in the imperative mood, at most 72 characters, such as "Add retry to the payment webhook".
3. If the work item has a pull request field, add the pull request to it with the tracker tools.
4. Tell the user the pull request URL and the merge risk level.
