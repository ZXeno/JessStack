# Commands

Slash commands for work on Skuld cards. Each command is one markdown file. The file name is the command name.

## Install

The `jessstack` plugin installs the commands. Refer to the install section of the [root README](../README.md#install).

The plugin adds the prefix `jessstack:` to each command name. For example, run `impl-work-plan` as `/jessstack:impl-work-plan`.

The manifest `.claude-plugin/plugin.json` lists each command file. Add a new command file to that list, or the plugin does not load it. The list leaves out this `README.md`.

## Requirements

The commands call these MCP servers and skills. A command fails when one that it uses is missing.

| Requirement | Type | Used by |
|---|---|---|
| Skuld | MCP server | All commands except `impl-work-plan` |
| Tools for the hosting service of the repository, for example Gitea, GitHub, or GitLab | MCP server or CLI | `review-skuld-pr` |
| Rune | MCP server | `review-skuld-pr` |
| `unslop` | Skill | All commands |
| `grill` | Skill | `impl-work-plan` |
| `code-writing` | Skill | All commands |
| `review-pr` | Skill | `review-skuld-pr` |
| `rune-send-message` | Skill | `review-skuld-pr` |

This repo does not hold the Rune MCP server or the `rune-send-message` skill. Install them before you run a command that sends a notification.

The commands also load the skills for the language of the repository, for example `rust-skills`.

## Workflow

The commands and the JessStack skills follow a card across the columns of a Skuld board. Each step names the skill that it uses. The [root README](../README.md#jessstack-skills) describes each skill.

1. Write the story and the acceptance criteria on the card. The `feature-spec-grill` skill does this step.
2. Implement the card. Run the `plan-work-item` skill, examine the plan, then run `impl-work-plan` with the saved plan.
3. Run the `review-tests` skill to check the tests of the change and correct the weak ones.
4. Open a pull request with the `create-pr` skill.
5. Run `review-skuld-pr` on the pull request.
6. Run the `resolve-pr-comments` skill to correct the review comments.
7. Run the `complete-pr` skill to complete the pull request and move the card to its next column.

The `full-send` skill does steps 2 to 7 in one run, and merges the pull request.

| Command or skill | Card movement |
|---|---|
| `feature-spec-grill` skill | To To Do |
| `plan-work-item` skill | To In Progress |
| `impl-work-plan` | None |
| `review-tests` skill | None |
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

1. It reads the plan and the work item ID in the plan, invokes `code-writing`, and loads the skills for each language that the plan touches. If you give no plan path, it stops.
2. It implements the plan with no deviation. If a deviation is necessary, or if the root-cause fix is larger than the plan, it stops and grills you.
3. It writes unit tests and verifies each acceptance criterion with evidence from a run.
4. It saves a report as `<work_item_id>_implementation_report.md` in the directory of the plan, then opens the report.

The report lists the changed files, the changed lines, the evidence for each acceptance criterion, and the workarounds that the command found.

The command has these limits:

- It makes changes only in the repositories that the plan names.
- It makes no remote requests outside the MCP tools unless you confirm the request.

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
2. It reviews the pull request with the `review-pr` skill. The criteria include the acceptance criteria, the `code-writing` rules, and the Verification and Findings comments on the card. If the description names more than one card, it does one review for each card.
3. It sends you a notification when the review is complete.

## Frontmatter

| Field | Value |
|---|---|
| `name` | The command name. It is the same as the file name. |
| `description` | One line that tells you what the command does. |
| `effort` | The reasoning effort level for the command. |
| `disable-model-invocation` | When `true`, only the user can start the command. All commands set this field to `true`. |
