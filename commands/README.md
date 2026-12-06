# Commands

Slash commands for work on Skuld cards. Each command is one markdown file. The file name is the command name.

## Install

The `jessstack` plugin installs the commands. Refer to the install section of the [root README](../README.md#install).

The plugin adds the prefix `jessstack:` to each command name. For example, run `impl-skuld-card` as `/jessstack:impl-skuld-card`.

The manifest `.claude-plugin/plugin.json` lists each command file. Add a new command file to that list, or the plugin does not load it. The list leaves out this `README.md`.

## Requirements

The commands call these MCP servers and skills. A command fails when one that it uses is missing.

| Requirement | Type | Used by |
|---|---|---|
| Skuld | MCP server | All commands except `impl-work-plan` |
| Tools for the hosting service of the repository, for example Gitea, GitHub, or GitLab | MCP server or CLI | `review-skuld-pr` |
| Rune | MCP server | `impl-skuld-card`, `multi-card-implement`, `review-skuld-pr` |
| `unslop` | Skill | All commands |
| `grill` | Skill | `impl-work-plan`, `impl-skuld-card`, `multi-card-implement` |
| `code-writing-helper` | Skill | All commands |
| `review-pr` | Skill | `review-skuld-pr` |
| `rune-send-message` | Skill | `impl-skuld-card`, `multi-card-implement`, `review-skuld-pr` |

This repo does not hold the Rune MCP server or the `rune-send-message` skill. Install them before you run a command that sends a notification.

`impl-skuld-card` and `multi-card-implement` create a pull request. The command files do not name the tool for this step.

The commands also load the skills for the language of the repository, for example `rust-skills`.

## Workflow

The commands and the JessStack skills follow a card across the columns of a Skuld board. Each step names the skill that it uses. The [root README](../README.md#jessstack-skills) describes each skill.

1. Write the story and the acceptance criteria on the card. The `feature-spec-grill` skill does this step.
2. Implement the card. Use one of these paths:
   - Run the `plan-work-item` skill, examine the plan, then run `impl-work-plan` with the saved plan.
   - Run `impl-skuld-card` to plan and implement in one step.
   - Run `multi-card-implement` to implement more than one card in one pull request.
3. Run `review-skuld-pr` on the pull request.
4. Run the `resolve-pr-comments` skill to correct the review comments.
5. Run the `complete-pr` skill to complete the pull request and move the card to its next column.

The `full-send` skill does steps 2 to 5 in one run, and merges the pull request.

| Command or skill | Card movement |
|---|---|
| `feature-spec-grill` skill | To To Do |
| `plan-work-item` skill | To In Progress |
| `impl-work-plan` | None |
| `impl-skuld-card` | To In Progress at the start, then to Code Review after the pull request |
| `multi-card-implement` | To In Progress at the start, then to Code Review after the pull request |
| `review-skuld-pr` | None |
| `resolve-pr-comments` skill | None |
| `complete-pr` skill | To the next workflow column after the pull request is complete |

## Commands

### `impl-work-plan`

```
/jessstack:impl-work-plan <plan_path>
```

| Argument | Required | Value |
|---|---|---|
| `plan_path` | Yes | The path of a plan file. The `plan-work-item` skill saves this file. |

The command does these steps:

1. It reads the plan and the work item ID in the plan, invokes `code-writing-helper`, and loads the skills for each language that the plan touches. If you give no plan path, it stops.
2. It implements the plan with no deviation. If a deviation is necessary, or if the root-cause fix is larger than the plan, it stops and grills you.
3. It writes unit tests and verifies each acceptance criterion with evidence from a run.
4. It saves a report as `<work_item_id>_implementation_report.md` in the directory of the plan, then opens the report.

The report lists the changed files, the changed lines, the evidence for each acceptance criterion, and the workarounds that the command found.

The command has these limits:

- It makes changes only in the repositories that the plan names.
- It makes no remote requests outside the MCP tools unless you confirm the request.

### `impl-skuld-card`

```
/jessstack:impl-skuld-card <card_id>
```

| Argument | Required | Value |
|---|---|---|
| `card_id` | Yes | A Skuld card ID. |

The command does these steps:

1. It reads the card. If the card has no acceptance criteria, it stops and tells you to run `/feature-spec-grill`.
2. It moves the card to In Progress.
3. It invokes `code-writing-helper` and makes an implementation plan from the acceptance criteria. If something is not clear, it stops and grills you.
4. It adds each item of the plan as a task on the card, and updates each task when the item is complete.
5. It creates a branch. The branch name has the format `{dev}/{iter}_{card_id}_{description}`. It leaves out `{iter}` when the card has no iteration.
6. It implements the plan and writes tests. If the root-cause fix is larger than the card, it stops and grills you.
7. If the project has a Docker image or a Docker Compose file, it rebuilds and starts the local dev container.
8. It verifies each acceptance criterion with evidence from a run. If a check fails, it stops and grills you.
9. It updates `agents.md` with facts about the codebase that no check can enforce.
10. It commits the changes and creates a pull request.
11. It adds a comment to the card with the verification evidence and the workarounds that it found.
12. It adds the pull request to the pull request field of the card, then moves the card to Code Review.
13. It sends you a notification with the card name, the card ID, and the pull request URL.

### `multi-card-implement`

```
/jessstack:multi-card-implement <board_name> [instructions]
```

| Argument | Required | Value |
|---|---|---|
| `board_name` | Yes | The name of a Skuld board. |
| `instructions` | No | A column name, a list of card IDs, or other instructions. Without a column or card IDs, the command uses the cards in To Do. |

The command does the same steps as `impl-skuld-card` for each card, with these differences:

- It creates one branch and one pull request for all the cards. The branch name has the format `{dev}/{iter}_{description}`, with no card ID. The description lists the title and the ID of each card.
- It adds a verification comment to each card.
- It sends one notification that lists each card and the pull request URL.

### `review-skuld-pr`

```
/jessstack:review-skuld-pr <pr_url> [card_id ...]
```

| Argument | Required | Value |
|---|---|---|
| `pr_url` | Yes | The URL of a pull request on any Git hosting service. |
| `card_id` | No | One or more Skuld card IDs. Without this argument, the command reads the card IDs from the pull request description. |

The command does these steps:

1. It reads the pull request, each card, and the comments on each card. If the hosting service returns an unauthorized error, it stops and tells you. If it finds no card ID, it stops and tells you to give one.
2. It reviews the pull request with the `review-pr` skill. The criteria include the acceptance criteria, the `code-writing-helper` rules, and the Verification and Findings comments on the card. If the description names more than one card, it does one review for each card.
3. It sends you a notification when the review is complete.

## Frontmatter

| Field | Value |
|---|---|
| `name` | The command name. It is the same as the file name. |
| `description` | One line that tells you what the command does. |
| `effort` | The reasoning effort level for the command. |
| `disable-model-invocation` | When `true`, only the user can start the command. All commands set this field to `true`. |
