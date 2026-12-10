# Added by JessStack

Collection of skills, commands, agents, rules, and agent-rules for agents.

## Terminology

**Tracker**:
The tool or service that hosts or tracks work items, issues, cards, files, or such planning, issue tracking, or project management.
_tracker_: <replaced by `setup-jessstack`>

**Source Control**:
The service that hosts the repositories and pull requests, such as Azure DevOps, GitHub, GitLab, Gitea, or Forgejo.
_source control_: <replaced by `setup-jessstack`>

**Preferred Theme**:
The color theme of the diagrams that JessStack skills render: `light` or `dark`. If the line is missing or holds another value, use `dark`.
_preferred theme_: <replaced by `setup-jessstack`>

PR review delivery sets where a pull request review goes. `report` writes the review to a file in the review report directory for the user to check, and posts nothing to the pull request. `post` posts the review comments to the pull request. If the line is missing or holds another value, use `report`. Change the value only when the user tells you to.
_pr review delivery_: <replaced by `setup-jessstack`>
_review report directory_: <replaced by `setup-jessstack`>

**Work Item**:
The definition for a unit of work. Such as a story, issue, bug, work item, card, or other such unit.
_work item name_: <replaced by `setup-jessstack`>

**Notification Mechanism**:
How the agent should notify you. This is optional and may not carry any specified mechanism.
_notify me with_: <service or tool>

### Tracker MCP tools
| tool | description |
|---|---|
| `example_get_item` | gets a `work item` |
