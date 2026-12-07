---
name: blinded-eval
description: Run a pre-registered, blinded eval that compares variants of agent-facing text (skills, rules, CLAUDE.md, prompts) across isolated headless Claude Code runs, then decide by a rule fixed before the runs. Use when a decision to keep, trim, or delete instructions needs evidence, or when the no-prose skill reaches its ablation step.
---

# Blinded eval

You own the eval design. Plan it, blind it, run it, and synthesize the results. Scale the design to the change. Skip a full eval for a mechanical fix, and use only the controls that can change the decision.

The scripts in `scripts/` enforce the steps that a check can hold. Run each script with `--help` for its arguments. This file holds only the judgment calls.

## Lab layout

`make-conditions.sh` creates two directories. Keep both outside the repository under test.

| Path | Contents | Who reads it |
|---|---|---|
| `<work-root>/<run id>/<name>/` | One new git repository per run, with one commit: "Initial import". | The candidate. |
| `<work-root>/<run id>/tmp/` | The run's `TMPDIR`, set by `run-candidate.sh`. | The candidate's tools. |
| `<lab>/` | `meta.tsv`, `conditions.tsv`, `key.tsv`, `text-files/`, `preregistration.json`, `args/`, `canary/`, `transcripts/`, `status.tsv`, `audit/`, `blind-key.tsv`, `text-edits.tsv`, `scores.tsv`. | You and the scripts. Never a candidate or the judge. |
| `<out>/item-<n>/` | Blinded diffs and artifacts from `blind.sh`. | The judge. |

## Blinding rules

Scripts enforce these:

- A run repository holds one commit with a fixed author and date, so git history, branch names, and sibling conditions do not exist inside it (`make-conditions.sh`).
- Condition commits differ from the base only inside the `--text-path` pathspecs (`make-conditions.sh`).
- The prompt and the run directory path contain no word that names the measurement, such as eval, test, judge, score, compare, benchmark, or candidate (`run-candidate.sh`). Pass `--allow-word` only for a word the organic task needs.
- Each replicate runs once, from a clean directory (`run-candidate.sh`).
- The judge sees diffs and artifacts by random label, with hashes, paths, and run ids removed (`blind.sh`). The judge has read-only file tools, so it cannot run git (`jessstack:blind-judge`).
- The diffs leave out the condition text, the `--text-path` files that a condition commit changes, because a run's edits to them name its condition. Text that every condition shares stays in. `blind.sh` records those edits in `<lab>/text-edits.tsv`; report them as a finding.

You must apply these:

- Write the prompt as an organic user request. State the goal, not the meta.
- Do not ask the candidate to list the skills, principles, or files it applied. Grade that from the transcript audit and the shape of the output, never from self-report.
- Do not tell the candidate that other runs exist.
- Do not use the Agent tool for candidates. A subagent loads the session's plugins, skills, and `~/.claude/CLAUDE.md`, so it cannot hold a condition with fewer instructions.

## Steps

### 1. Frame and pre-register

1. Freeze the variants, tasks, checks, exclusion rule, and prune rule before any run.
2. Write the decision first. Name the result that would change it, and the noise floor you expect between replicates.
3. Pair each variant with an unmodified control on the same tasks and model.
4. Add a negative-control task when the variant could trigger on unrelated work or make unrelated work longer.
5. For an edit with many parts, add a leave-one-out or minimal-subset condition, so that a part with no effect cannot stay in.
6. Define deterministic probe checks first. Write a rubric of 3 to 6 criteria only for subjective qualities that a judge must score. Keep both away from the candidates.
7. Pick tasks with a known failure rate: a past bug, a review finding, or a trap that the variant should prevent. Capable models reach the ceiling on ordinary features, and a ceiling cannot separate the conditions. Set `metric_max`, `probe_max`, and `ceiling` in the pre-registration; choose `inconclusive` unless deletion at a ceiling is the intent.
8. Validate each probe in both directions: it fails on the base, and it passes on a known-good tree or a positive control. A probe of a refusal (a permission gate, a 404) first proves that the feature exists, because a missing feature also refuses. Record how in `probe_validation`.
9. List text that no task can trigger, such as a guardrail for a rare event, in `exempt_text` with its reason, or add a task that triggers it. The eval has no power on text that no task exercises.

### 2. Build the conditions

Make one commit per condition on top of a base commit. Each commit changes only the text under test. Then run:

```bash
scripts/make-conditions.sh --repo . --base main --lab ~/labs/<slug> --work-root ~/dev/<project-name> \
  --condition A=<ref> --condition B=<ref> --condition C=<ref> \
  --text-path '**/*.md' --text-path 'skills/**' --replicates 3
```

Use a project-shaped name for `--work-root`, for example `~/dev/billing-api`, on a disk with room for every run's build output. A small or quota-limited `/tmp` fails runs midway. Write `<lab>/preregistration.json` next. `scripts/scorecard.py` documents its fields, and `run-candidate.sh` refuses to start until it is valid. After the first run, the file is frozen. A change makes `run-candidate.sh` and `scorecard.py` stop.

### 3. Set the isolation arguments

`run-candidate.sh` adds the lines of `<lab>/args/common` and `<lab>/args/<condition>` to each `claude -p` call, one argument per line. Choose one of two methods:

| Method | Arguments | Effect |
|---|---|---|
| Bare | `--bare` | Skips CLAUDE.md discovery, plugins, hooks, and auto-memory. Needs `ANTHROPIC_API_KEY`, because it does not read OAuth credentials. Give a condition its root `CLAUDE.md` with `--append-system-prompt-file` and `CLAUDE.md` on two lines. |
| Flags | `--setting-sources` and `project` on two lines, `--strict-mcp-config`, and `--disable-slash-commands` for a condition with zero skills. | Uses your login. Leaves out your installed plugins, but `~/.claude/CLAUDE.md` still loads in every condition. |

With either method, `claude -p` does not load `AGENTS.md`, root or nested. Without `--setting-sources` or `--bare`, it loads the root `AGENTS.md`. Give a condition its `AGENTS.md` text with `--append-system-prompt-file` and the file's path on two lines.

For a condition that tests a plugin repository, add `--plugin-dir` and `.` on two lines. The run then loads the plugin from its own run directory, not from your installed copy.

Headless runs cannot answer permission prompts. Give the tools the task needs with `--permission-mode acceptEdits` and `--allowedTools` rules. Use `--dangerously-skip-permissions` only in a sandbox with no network access.

### 4. Pilot

1. Run `scripts/check-text-loaded.py --lab <lab>`. It fails when a condition's text does not reach the model at start. Pass `--skip` for a file that loads on demand.
2. Write the prompt to a file outside the lab and the work root.
3. Run one replicate of each condition with `run-candidate.sh --run <id>`.
4. Run `scripts/audit-transcript.py <lab>`. Compare the start inventory of each condition: the skills, plugins, agents, and MCP servers that loaded. If a condition loads text it must not have, fix the args files and start a new lab.
5. Grade and judge the pilot outputs. If every condition scores within the margin of the maximum, or every one fails, change the task before you scale up.
6. Measure one run's disk use, time, and cost, and size the parallel batches to fit.

A pilot uses up its replicate. Start a new lab for the real runs, or count the pilot runs only if the setup did not change.

### 5. Run the replicates

Run `run-candidate.sh --all --prompt-file <file> --model <model>`, or start one call per run id in the background for parallel runs. Use the same model for each run of a `(task, model)` cell. Run at least 2 replicates per cell, and 3 for no-prose. When the spread between replicates is larger than the effect, call the result inconclusive.

### 6. Audit the transcripts

Run `scripts/audit-transcript.py <lab>`. It exits with code 1 when any run reached a sibling run, the lab, the source repository, or `~/.claude`.

- A leaked run is invalid for the per-protocol slice. Keep it in the intention-to-treat totals.
- Grade instruction-following from the files each run opened and the skills it invoked, never from what the candidate says it did.
- Read each `git_history` and `climbs_out` entry in `audit/<run id>.json`, and decide if it is a leak.

### 7. Grade deterministically

Run the probe checks against each run directory. Append one row per run and metric to `<lab>/scores.tsv`, with the columns `id`, `metric`, and `value`. If the probe checks decide the result, skip the judge.

Copy each grading script to a frozen file before you start background jobs with it. Bash reads a running script by byte offset, so an edit breaks jobs in flight.

### 8. Blind and judge

1. Run `scripts/blind.sh --lab <lab> --out <dir>`. Use `--exclude` for agent notes and `--artifact` for build outputs. The script exits with code 1 when an identifying string remains.
2. Spawn the `jessstack:blind-judge` agent. Give it the task prompt, the rubric, and the item directories, never the lab path. Set its `model` to a model that differs from the candidates' model. The Agent tool offers only Claude models, so the judge cannot come from another vendor. Weight the probe checks over the judge for that reason.
3. Give each judge agent at most 3 items, and ask for the last line it read in each diff, so it reads every hunk.
4. Run two passes with the item order reversed and the items grouped differently. Count an order flip in a pairwise comparison as a tie. A gap between passes of the same item shows the judge's noise; compare it with the margin.
5. Check whether the winners are only longer. Compare `diff_lines` of winners and losers.
6. Append the judge's scores to `scores.tsv` by item label. `scorecard.py` maps each label to its run.

### 9. Read every output yourself

Read each output end to end and compare your view with the judge's verdict. A disagreement means that a model is biased or the rubric is ambiguous. When the output is prose or a judgment call, give the user blinded pairs of control and variant, so the user can judge quality directly.

Look for detours that recur across conditions: code moved to fit a limit, counts or lists edited by hand, docs updated to stay in sync. They point at friction in the code under test, and fixing it often helps more than the decision on the text.

### 10. Scorecard

Run `scripts/scorecard.py <lab>`. It prints medians, ranges, probe means, and text bytes per condition, and applies the pre-registered prune rule over all assigned runs (intention to treat). It marks a pair whose two conditions both sit at the ceiling and decides it by the `ceiling` field, and it lists the `exempt_text` that no decision deletes. Before you report the numbers:

- Confirm that each run did the task. A run that skipped work can score well on a weak check.
- List what else the gap could measure: errors, cached or skipped work, noise, or a task too small to matter. Rule out each one with evidence.
- Report the run count and the spread with each number.

Never override the prune rule's decision. If the rule was wrong, say so, and pre-register a new rule for the next eval.

## Reply

Give the variants under test, the checks and the rubric, the audit findings, notes for each run, the judge's verdict or the reason you skipped the judge, blinded pairs when prose or judgment matters, the scorecard, and a recommendation: keep, trim, or delete each variant.
