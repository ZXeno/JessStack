## About

This repo holds the agent skills, commands, agents, and Claude Code tools that I use. I wrote some of them. Other people wrote the others. The list below gives the source of each skill that another person wrote. The repo holds only the items that I use, create, or change.

### Attributions

- `unslop`, `architect`, `why`, `typescript-best-practices`, `principle-boundary-discipline`, `principle-type-system-discipline`, `principle-encode-lessons-in-structure`, `no-prose`, `sharpen` - [poteto](https://github.com/cursor/plugins/tree/main/pstack)
- `blinded-eval` - adapted from the Eval playbook of `poteto-mode` by [poteto](https://github.com/cursor/plugins/tree/main/pstack)
- `svelte-code-writer` - [sveltejs](https://github.com/sveltejs/ai-tools)
- `svelte-core-bestpractices` - [sveltejs](https://github.com/sveltejs/ai-tools)
- `frontend-design` - [Anthropic](https://github.com/anthropics/skills)
- `skill-creator` - [Anthropic](https://github.com/anthropics/skills)
- `grill` - [Matt Pocock](https://github.com/mattpocock/skills)
- `handoff` - [Matt Pocock](https://github.com/mattpocock/skills)
- `extract-taste` - [ibelick](https://github.com/ibelick/skills)
- `vendor/pele/` - [Pele](https://github.com/obsidianmd/pele) by kepano, MIT License. `LICENSE` is beside the bundle and includes the ISC notice for the Lucide icon in Pele.

## Contents

| Path | Contents |
|---|---|
| `.claude-plugin/` | The plugin manifest (`plugin.json`) and the marketplace file (`marketplace.json`). |
| `skills/` | Agent skills. Each skill is a directory with a `SKILL.md` file. A parent directory groups most skills by source. `frontend-design` and `skill-creator` are directly in `skills/`. |
| `commands/` | Slash commands that define workflows and workflow rules. The `effort` field in the frontmatter sets the effort level. |
| `agents/` | Subagent definitions. |
| `agent-rules/` | Rule files that agents read. Each subdirectory has the name of its agent. |
| `hooks/` | The hooks module of the plugin, which Claude Code runs as a mod. `register.tsx` is the entry point. `sessions-pane.tsx` adds the [sessions pane](#sessions-pane). Run `check.sh` after you change a module. It validates the plugin and type-checks the modules. |
| `tests/` | Tests for the scripts of the skills. Run `python3 -m unittest discover -s tests/code-writing` after you change a script in `code-writing`. |
| `types/` | `index.d.ts` declares the types of the hooks module and the values that it keeps in `$.state`. The sessions pane keeps its list of sessions there, so the list stays through `/reload-plugins`. |
| `rules/` | Rule files for `~/.claude/rules/`. The plugin does not install these. |
| `vendor/` | Third-party files that the skills use in place of a CDN or a package manager, with their licenses. `vendor/pele/update.sh <version>` replaces the Pele bundle and its license with a release from npm. |
| `themes/` | The `light` and `dark` diagram themes for Pele, in `light.css` and `dark.css`. `show-me` and `visualize-pr` use the theme that the `preferred theme` line of the glossary sets. `check-contrast.py <theme.css>...` checks that text reaches 7:1 and outlines reach 3:1. Run it after you change a theme. |

## Install

The repo is a Claude Code plugin named `jessstack`. The plugin holds all skills, agents, agent rules, commands, and hooks in the repo. The repo is also a marketplace named `jessstack` that lists the plugin.

Add the marketplace from your clone of the repo, then install the plugin:

```bash
claude plugin marketplace add /path/to/jessstack
claude plugin install jessstack@jessstack
```

Claude Code loads the plugin from your clone and does not copy it. A change to a file in the clone takes effect at the next session start, or when you run `/reload-plugins` in a session.

The plugin adds the prefix `jessstack:` to each name. Run a skill as `/jessstack:<skill>`, for example `/jessstack:review-pr`, and a command as `/jessstack:<command>`. The agents are `jessstack:blind-judge`, `jessstack:comment-terminator`, and `jessstack:test-guy`. The `/sessions` command of the sessions pane has no prefix.

If you copied skills, commands, or agents from this repo to `~/.claude/` before, delete those copies. Claude Code loads the copies and the plugin, so each item shows two times.

After you install the plugin, run `/jessstack:setup-jessstack` once. It writes the JessStack glossary and the Claude rules that you select into `~/.claude/CLAUDE.md`, and it can install the status line.

The status line scripts and some skills run Bash commands. On native Windows, install Git for Windows.

## Skills

### JessStack skills

`skills/jessstack/` holds my skills for Claude Code and other LLM agents.

Some JessStack skills read the JessStack glossary in `~/.claude/CLAUDE.md`. The glossary names the tracker, the source control service, the preferred theme of rendered diagrams (`light` or `dark`), the name of a work item in that tracker, the PR review delivery, and the notification tool. The PR review delivery sets whether the review skills write a report file for you to check (`report`, the default) or post to the pull request (`post`). Run `setup-jessstack` once to write it.

| Skill | Use |
|---|---|
| `assess-merge-risk` | Grade the merge risk of a pull request as low, medium, or high from five categories: alignment, impact, verification, rollback cost, and error detection. `review-pr` and `create-pr` use it. |
| `blinded-eval` | Compare variants of agent-facing text in isolated headless Claude Code runs. Pre-register a prune rule, check that each condition's text reaches the model, blind the outputs, audit the transcripts for leaks, and print a scorecard. The scripts in `scripts/` enforce the isolation and blinding steps. |
| `catch-up` | Rebuild where a project stands from the tracker, open pull requests, local branches and worktrees, the last one or two sessions, and project notes. Match each to its work item, then report the work items in progress, loose ends, the next work items, a suggested order, and one question. Changes nothing. |
| `code-writing` | Write code that is safe for the next agent to copy. Fix root causes, keep comments few, verify each change with a run, and turn each correction into a deterministic check. `references/testing.md` holds the test rules for every language, `scripts/regression-proof.py` proves that a regression test fails without the fix and passes with it, and `scripts/test-diff.py` lists the new tests of a change and each edit that can weaken a test, a type, or a contract. |
| `complete-pr` | Complete the last pull request in the session, then move its work item to the next workflow stage. If the work item has open tasks, acceptance criteria, or child items, list them and stop. |
| `create-pr` | Open a pull request for the current branch on the platform that the glossary names. Write the body from `resources/pull-request-template.md`: the work items, a summary with visuals from `visualize-pr`, before and after evidence, and the verdicts of `assess-merge-risk`. Then add the pull request to each work item. `full-send` uses it. |
| `create-project` | Grill the user to define a new project, then create its project and charter in the tracker. |
| `deep-research` | Research a topic across many sources with subagents, then write a report. |
| `design-the-solution` | Before you write code, design a high-level solution for a set of requirements, a spec, a user story, or an issue. Sketch two designs and pick the one that fits best. Redesign a solution that needs a workaround. |
| `documentation-writing-guidelines` | Write technical documents in ADS-STE100 Simplified Technical English. Gives rules for how-to articles, spec sheets, technical references, and tutorials. |
| `extract-skill` | Extract a reusable skill from the process in the current session. Ask the user for the intent, triggers, and limits. Draft the skill in the `skill-creator` format, refine it with the user, and write it where the user picks. Only the user can start this skill. |
| `feature-spec-grill` | Grill the user on a work item until the work item has a story, settled decisions, and testable acceptance criteria. Then move the work item to To Do. |
| `full-send` | Take a work item from plan to merged pull request in one run. Design the solution, write the plan in `.impl-plans/`, implement, run `review-tests` and `rm-comments`, verify, and open a pull request. Then repeat review and fix passes in subagents until no blocking or medium findings remain. Write an implementation report, then run `complete-pr`. |
| `loop-review` | Repeat review and fix rounds on a pull request until no finding of medium or high severity remains. Each round runs `review-pr` and `resolve-pr-comments` in separate subagents. The loop stops early on a disputed finding, a finding that returns after two fixes, a failed check, or the round limit (5 by default). Then run `review-tests` and `rm-comments`, and write a report of each finding and fix to the review report directory. |
| `plan-work-item` | Create an implementation plan for a work item and move the work item to In Progress. Design the solution, grill the user on the acceptance criteria, and test hidden assumptions with counter-examples. A fresh subagent with no grill context then checks the references of the plan, its hidden assumptions, its unstated changes in behavior, and its contradictions. The skill grills the user on each finding that holds up, saves the plan as a handoff document in `.impl-plans/` or a location that the user gives, and restates the plan with `say-it-back` for the user to approve. It makes no changes to the code. |
| `resolve-pr-comments` | Validate each review comment on a pull request, fix the valid comments, verify the fixes, run `rm-comments`, and push. Then reply to and resolve each comment, and add Verification and Findings comments to the work item. |
| `review-pr` | Review a pull request on any Git hosting service with one review pass and one filter pass. Write the comments to a report file, or post them to the pull request, as the PR review delivery says. |
| `review-tests` | Spawn the `test-guy` agent on a change, audit its report, restore each weakened test, type, or contract, fix the code that it hid, and rewrite or delete tests that give no signal. |
| `rm-comments` | Spawn the `comment-terminator` agent, audit its report, fix the accepted `MUST KILL` flags at the root cause, and offer checks for constraint comments. |
| `say-it-back` | Before any action, restate in your own words the goal, the problem, or the expectation from the input, so the user can confirm or correct it. Runs when the user asks you to confirm your understanding. `plan-work-item` uses it. |
| `setup-jessstack` | Ask the user for the tracker, the source control service, the preferred theme, the PR review delivery and report directory, the work item name, and the notification tool. Write the glossary and the Claude rules that the user selects into `~/.claude/CLAUDE.md`, between the `<!-- jessstack:begin -->` and `<!-- jessstack:end -->` markers. Install the status line if the user wants it. Then offer to keep session transcripts longer (`cleanupPeriodDays`), to bind Shift+Enter to a new line, to bind a key to the sessions pane, and to set whether the pane closes after it opens a session. The skill changes `settings.json` and `keybindings.json` only for the questions that the user approves. Only the user can start this skill. |
| `show-me` | Show a workflow, structure, or data flow as one to three Mermaid diagrams in a temporary HTML page. `scripts/render.mjs` renders the diagrams with the vendored Pele in the `light` or `dark` theme, and writes no scripts into the page. Only the user can start this skill. |
| `technical-debt-detection` | Find and report technical debt in a codebase. |
| `unit-test-writing` | Write, expand, or review unit tests in any language. Points to the test rules in `code-writing` and to the language test skill. |
| `visualize-pr` | Add trees, `diff` blocks, tables, and Mermaid diagrams to a pull request description or comment, in a format the platform renders. Find the platform from the source control line of the glossary, then the tracker, then the git remote. On Azure DevOps, use a rendered image or a plain-text diagram in place of Mermaid. `scripts/render-png.mjs` draws the PNG with the vendored Pele in the `light` or `dark` theme, and an installed Chromium-family browser or Firefox. |

#### Requirements

These skills run scripts. The scripts need no network access or package install. `show-me` and `visualize-pr` use only the files in `vendor/`.

| Skill | Needs |
|---|---|
| `code-writing` | Python 3.10 or later and git, for `scripts/regression-proof.py` and `scripts/test-diff.py`. `review-tests` and the `test-guy` agent use both. |
| `show-me` | Node 20 or later. |
| `visualize-pr` | Node 22 or later, and Chrome, Chromium, Edge, Brave, or Firefox, for the Azure DevOps PNG only. The other platforms need nothing. |

### Matt Pocock skills

| Skill | Use |
|---|---|
| `grill` | Interview the user relentlessly about a plan, decision, or idea until you reach a shared understanding. Ask each round as numbered questions with lettered options, a tradeoff for each option, and a recommendation. |
| `handoff` | Write a handoff document from the current conversation for a different agent. Only the user can start this skill. |

### Pstack skills

| Skill | Use |
|---|---|
| `unslop` | Remove AI writing patterns from text. |
| `architect` | Before you write code, find each system that the change touches. Sketch two designs of the types, signatures, and module boundaries, and pick one. |
| `why` | Find why code works as it does, or why a decision was made. Read the commits and pull request discussions, and cite them. Only the user can start this skill. |
| `typescript-best-practices` | Rules for `.ts` and `.tsx` files: discriminated unions, branded types, no `as` casts, exhaustive checks, and validation at boundaries. `references/patterns.md` holds examples. |
| `principle-boundary-discipline` | Validate and handle errors only where data crosses a system boundary. Trust internal types, and keep business logic in pure functions. |
| `principle-type-system-discipline` | Make illegal states unrepresentable: brand semantic primitives, parse external data at boundaries, and derive types from authoritative schemas. |
| `principle-encode-lessons-in-structure` | Encode a lesson that recurs as a lint, metadata flag, runtime check, or script instead of more text. When a structural fix exists, use only that fix. |
| `no-prose` | Audit agent-facing prose. Delete claims that restate code, turn enforceable claims into checks, and test the prose that remains with the `blinded-eval` skill. Only the user can start this skill. |
| `sharpen` | Make a task deeper, not bigger. Say what a top professional would do, the raw material and methods they would use, and what outside check would show the result is right. Then rewrite the prompt to ask for that. Only the user can start this skill. |

### Anthropic skills

| Skill | Use |
|---|---|
| `frontend-design` | Give direction on the visual design of a new or changed user interface. |
| `skill-creator` | Create skills, change skills, and measure how well a skill works. |

### ibelick skills

| Skill | Use |
|---|---|
| `extract-taste` | Turn a visual reference, such as a website, image, video, or app, into a canvas of its taste in code: palette, fonts, type scale, signature moment, and key elements. The skill writes the canvas to `taste/<source-slug>/` for an agent to build from. `measure.mjs` needs Node 18 or later and a Chromium browser. Without them, the skill reads the values by eye and says so. |

### Language skills

`skills/lang-skills/` holds skills for one programming language.

| Skill | Use |
|---|---|
| `rust-unit-testing` | The Rust idioms for unit tests, on top of the test rules in `code-writing`. |
| `svelte-code-writer` | Look up Svelte 5 documentation and analyze Svelte code from the command line. |
| `svelte-core-bestpractices` | Write and analyze Svelte components and modules. |

## Commands

| Command | Use |
|---|---|
| `impl-work-plan` | Implement a saved plan file, for example a plan from `plan-work-item`. Save and open an implementation report when done. |
| `review-skuld-pr` | Review a pull request against the acceptance criteria of its Skuld card. |

Refer to [`commands/README.md`](commands/README.md) for the arguments and the steps of each command.

## Agents

`agents/` holds subagent definitions. The plugin installs them.

| Agent | Use |
|---|---|
| `blind-judge` | Score blinded outputs against a rubric by random label. It has only read-only file tools, so it cannot run git to identify a run. The `blinded-eval` skill spawns this agent. |
| `comment-terminator` | Find comments and lint suppressions in C#, TypeScript, Rust, Svelte, Razor, and Python code, and flag workaround code. The `rm-comments` skill spawns this agent. |
| `test-guy` | Run the tests for a change and review them. Report failures, flaky tests, tests that did not run, edits that weakened a test, a type, or a contract, and new tests that give no signal. Changes no files. `review-tests` uses it. |

`comment-terminator` reads its language rules from `agent-rules/comment-terminator/` in the plugin, one file for each language. `test-guy` reads `agent-rules/test-guy/test-runners.md`, which lists the commands of each test runner and what each one prints when no test runs.

## Rules

`rules/` holds rule files. Each file is intended to exist in `~/.claude/rules/`.

| File | Use |
|---|---|
| `csharp_coding_style.md` | C# coding style. The `paths` field in the frontmatter limits the rule to `.cs`, `.razor`, and `.csproj` files. |

Copy the files from the repo root:

```bash
mkdir -p ~/.claude/rules
cp rules/*.md ~/.claude/rules/
```

## Sessions pane

`hooks/sessions-pane.tsx` adds the `/sessions` command. The command opens a pane that lists up to 20 sessions of the current project, newest first. In a wide fullscreen terminal, the pane is on the right side, and it opens wide enough to show the longest title on one line. Claude Code limits that width to 45% of the terminal. If you resized the pane before, Claude Code opens it at your width. In a narrow terminal, the pane is above the prompt.

The pane reads sessions from two sources, and lists each session one time:

- The transcript files of the project in `~/.claude/projects/`, including the sessions that ran in a worktree under the project root, such as `.claude/worktrees/`.
- `claude agents --json --all`, which lists the background sessions of agent view and the sessions that are open in other terminals. The pane keeps only the rows whose directory is the project root or a directory below it.

Each row shows the title of a session, then its status, its age, the first 8 characters of its session ID, and the worktree name if the session ran in a worktree. The title is the name that you set, the name in agent view, the title that Claude Code generated, or the last prompt, in that order. Sessions can have the same title, so use the session ID to tell them apart. The pane shows the current session in bold, with the word `current`.

| Status | Meaning | Enter |
|---|---|---|
| `saved` | A saved session with no process. | Opens the session in place. |
| `bg <state>` | A background session whose process has stopped, for example `bg done`. | Opens the session in place. |
| `bg <state> · ← agent view` | A background session whose process runs. `empty` before `←` means that it has no conversation. | Shows a message. To open the session, press ← on an empty prompt and select it in agent view. |
| `bg <state> · empty, nothing to open` | A background session with no saved transcript and no process. A move to the background that stopped before its first turn leaves this row. The conversation that it moved from is still intact, often with the same title. `/resume` cannot show this row. | Shows a message. To remove the row, press `r`, then `x`. |
| `open in another terminal` | A session that is open in another terminal. | Nothing. The row cannot take the focus. |

If the prompt is empty, the pane takes the keyboard when it opens, and the newest session that Enter can act on has the focus. Use these keys in the pane:

| Key | Action |
|---|---|
| Up and Down | Move between the sessions. |
| Enter | Act on the selected session, as the status table says. |
| Escape | Close the pane. |
| Left | Nothing. The pane takes the key. |
| `r`, then `x` | Remove the selected session from the list. After `r`, the row shows `x removes it`. Any other key cancels. |

`/sessions` toggles the pane. If the pane is open, the command closes it.

The pane opens a session in place of the current session. It uses `$.session.load`, which does the same swap as `/resume`. Claude Code keeps the session that you leave. To go back, select it in the pane or run `/resume`. After each swap, the pane reads the list again.

After the pane opens a session, it closes. To keep it open, turn off the `sessions_pane_close_on_open` option: run `/config` and find the row "Close the sessions pane after it opens a session", or run `/plugin configure jessstack@jessstack`. `setup-jessstack` also asks about this option.

Limits:

- The pane lists only the sessions of the current project and its worktrees under the project root. It does not list a worktree outside the project root.
- A session opens from the pane only in the terminal.
- The pane does not open a running background session in place. Use agent view for that session.
- "In place" means that the pane replaces the conversation of the current Claude Code process, as `/resume` does. Claude Code has no command that switches sessions. In an agent view background session, the agent view row tracks the process and keeps its name, so a replace would put another conversation in that row under the old name. When the current session runs in agent view, the pane does not open sessions. Enter on a row shows a message that tells you to switch in agent view.
- When the pane opens a session, Claude Code can keep the old session name on the prompt bar. The pane sets the name of the opened session to the title in its transcript, so the prompt bar shows that title. This writes the title to the transcript as a custom title, as `/rename` does. A session with no title keeps the old name on the prompt bar.
- Claude Code can refuse to open a worktree session in place. Then the pane shows the reason.
- Claude Code deletes transcripts after `cleanupPeriodDays` days, 30 by default. `setup-jessstack` can set a longer period.
- The pane reads the titles from the transcript files in `~/.claude/projects/`. Claude Code does not document the format of these files, so a Claude Code update can change the titles that the pane shows.

### Remove a session

Press `r`, then `x`, on a session to remove it from the list, as Ctrl+X twice does in agent view. The pane cannot remove the current session or a session that is open in another terminal.

- For an agent view row, the pane runs `claude rm <id>` first. That removes the row from agent view and deletes the worktree that Claude Code created for the session, if it is safe. If `claude rm` refuses, for example because the worktree has unpushed commits, the pane shows its message and keeps the session.
- Then the pane hides the session. It keeps the session IDs of hidden sessions in the plugin store, which all sessions share.

The transcript stays on disk, and `/resume` still lists the session. A hidden session comes back to the list when it becomes the current session again, for example after `/resume`.

### Key binding

`setup-jessstack` offers to bind a key to the pane. To bind a key yourself, edit `~/.claude/keybindings.json`:

1. In the `Chat` block, bind the key to `command:sessions`. The key opens the pane, and closes it while the prompt has the keyboard.
2. In the `Pane` block, bind the same key to `pane:close`. The key then closes the pane while the pane has the keyboard. Claude Code sends the keys of a focused pane to the `Pane` context, so the `Chat` binding does not reach it. This binding closes any focused pane, not only the sessions pane.

This example moves the prompt stash from Ctrl+S to Alt+S, and makes Ctrl+S toggle the pane:

```json
{
  "bindings": [
    {
      "context": "Chat",
      "bindings": {
        "ctrl+s": "command:sessions",
        "alt+s": "chat:stash"
      }
    },
    {
      "context": "Pane",
      "bindings": {
        "ctrl+s": "pane:close"
      }
    }
  ]
}
```

If Ctrl+S freezes the terminal, terminal flow control catches the key. Add `stty -ixon` to your shell startup file.

## Claude Code status line

`skills/jessstack/setup-jessstack/scripts/statusline.sh` writes this line:

```
<tokens> | Context: <pct>% | Session window: <pct>% (resets: <HH:MM>) | Weekly limit: <pct>% (resets: <Nd or HH:MM>) | Effort: <level>
```

| Segment | Value |
|---|---|
| `<tokens>` | `context_window.total_input_tokens` |
| `Context` | `context_window.used_percentage` |
| `Session window` | `rate_limits.five_hour.used_percentage`. The script leaves out the segment when Claude Code sends no value, for example when the account has no five-hour limit. |
| Session window `resets` | `rate_limits.five_hour.resets_at` in local 24-hour time. The script omits it when Claude Code sends no value. |
| `Weekly limit` | `rate_limits.seven_day.used_percentage`. The script shows `--` when Claude Code sends no value. |
| Weekly limit `resets` | `rate_limits.seven_day.resets_at`. When the reset is 24 hours or more away, the script shows the whole days left, for example `3d`. Otherwise it shows the local 24-hour time. The script omits it when Claude Code sends no value. |
| `Effort` | `effort.level`. The script omits this segment when the model has no effort setting. |

The percentages change color along a gradient: green at 0%, yellow at 50%, and red at 100%.

Each reset time changes color as its window passes: amber-gold at the start of the window and green at the reset. The session window uses the five-hour window, and the weekly limit uses the seven-day window. If you set `STATUSLINE_SESSION_RESET_COLOR_AT_50` or `STATUSLINE_WEEKLY_RESET_COLOR_AT_50`, that gradient also passes through the color at the halfway point.

The script uses bash, date, grep, sed, and tr.

### Install

Run `/jessstack:setup-jessstack` and accept the status line. The skill asks before it changes `settings.json`.

To install without the skill, run the installer from the repo root:

```bash
./skills/jessstack/setup-jessstack/scripts/install-statusline.sh
```

The installer does these steps:

1. It copies `statusline.sh` to `~/.claude/statusline.sh`.
2. It sets `statusLine` in `~/.claude/settings.json` to run that script.

If you set `CLAUDE_CONFIG_DIR`, the installer uses that directory in place of `~/.claude`.

Before the installer replaces a file, it copies the old file to `<file>.bak-<timestamp>`.

If `statusLine` runs a different command, the installer makes no change to `settings.json` and exits with status 1. To replace that entry, run the installer with `--force`.

If `statusLine` runs this script, the installer keeps the other fields of the entry, for example `padding`.

The installer uses python3 to edit `settings.json`. If python3 is not available, the installer copies the script, prints the `statusLine` entry for you to add, and exits with status 1.

### Colors

Set the colors in the `env` block of `settings.json`. Write each color as a `#RRGGBB` value, for example `"#FCEE54"`. The `#` is optional. If a variable is missing, is empty, or does not hold a `#RRGGBB` value, the script uses the default. A default of "terminal" means the default text color of the terminal.

| Variable | Item | Default |
|---|---|---|
| `STATUSLINE_TOKEN_COUNT_COLOR` | Token count | terminal |
| `STATUSLINE_CONTEXT_LABEL_COLOR` | `Context:` label | terminal |
| `STATUSLINE_SESSION_WINDOW_LABEL_COLOR` | `Session window:` label | terminal |
| `STATUSLINE_SEPARATOR_COLOR` | `\|` separators | terminal |
| `STATUSLINE_SESSION_RESET_LABEL_COLOR` | `(resets:` and `)` around the session window reset time | terminal |
| `STATUSLINE_WEEKLY_LIMIT_LABEL_COLOR` | `Weekly limit:` label | terminal |
| `STATUSLINE_NO_WEEKLY_DATA_COLOR` | `--` when Claude Code sends no weekly limit value | terminal |
| `STATUSLINE_WEEKLY_RESET_LABEL_COLOR` | `(resets:` and `)` around the weekly limit reset time | terminal |
| `STATUSLINE_EFFORT_LABEL_COLOR` | `Effort:` label | terminal |
| `STATUSLINE_EFFORT_LEVEL_COLOR` | Effort level | terminal |
| `STATUSLINE_PERCENT_COLOR_AT_0` | Percentage at 0% | `#08A357` |
| `STATUSLINE_PERCENT_COLOR_AT_50` | Percentage at 50% | `#D8B400` |
| `STATUSLINE_PERCENT_COLOR_AT_100` | Percentage at 100% | `#EA0000` |
| `STATUSLINE_SESSION_RESET_COLOR_AT_0` | Reset time at the start of the five-hour window | `#E8A317` |
| `STATUSLINE_SESSION_RESET_COLOR_AT_50` | Reset time halfway through the five-hour window | none |
| `STATUSLINE_SESSION_RESET_COLOR_AT_100` | Reset time at the reset | `#08A357` |
| `STATUSLINE_WEEKLY_RESET_COLOR_AT_0` | Weekly reset time at the start of the seven-day window | `#E8A317` |
| `STATUSLINE_WEEKLY_RESET_COLOR_AT_50` | Weekly reset time halfway through the seven-day window | none |
| `STATUSLINE_WEEKLY_RESET_COLOR_AT_100` | Weekly reset time at the reset | `#08A357` |

Example:

```json
{
  "env": {
    "STATUSLINE_TOKEN_COUNT_COLOR": "#FF69B4",
    "STATUSLINE_PERCENT_COLOR_AT_0": "#08A357"
  }
}
```

## Tips for writing skills
A few tips I've picked up along the way for writing useful skills:
- The description section of the frontmatter should really be called the "trigger". It's for telling the agent when to use the skill.
- Keep it lean, don't write fluff. Extraneous sentences and comments become commands for the LLM.
- Be clear, explicit, and direct with what the agent needs to do.
- Write instructions, not essays.
- Keep skill files under 400 lines, less than 200 lines is ideal.
- Don't make prose that which you can script or reference.
- Keep scripts and reference files in the `skill-name/resources/` directory.
- Tell the agent what to achieve.
- Provide constraints, not procedures.
- Don't skip negative cases. Think about when a skill should **NOT** fire.
- Always test it before you ship it.
