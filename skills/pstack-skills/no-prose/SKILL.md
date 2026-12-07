---
name: no-prose
description: "Audit unstructured agent-facing prose, replace enforceable rules with code, types, lints, and tests, and prune remaining text by blinded ablation. Use for /no-prose."
disable-model-invocation: true
---

# No prose

Audit unstructured agent-facing text in scope, replace enforceable rules with executable code, types, lints, or tests, and keep only prose that proves its value under blinded ablation.

Scope defaults to the repository root, or to the directories and files the caller names.

## 1. Inventory and classify

List every unstructured agent-facing file in scope, including `CLAUDE.md`, `AGENTS.md`, `.claude/rules/**`, `.claude/skills/**`, `.claude/agents/**`, `.claude/commands/**`, and architecture or spec docs. In a Claude Code plugin repository, also include `skills/**`, `agents/**`, `commands/**`, `agent-rules/**`, and `rules/**`. For multi-file audits, record each file's byte size and total bytes before and after edits. Classify each individual claim, not just whole files, into restates code or types, mechanically enforceable, or irreducible judgment call.

## 2. Enforce first and delete dead prose

Apply the "When the user corrects you" section of the **jessstack:code-writing-helper** skill to each claim before ablating any prose. Treat each mechanically enforceable claim as a correction to encode.

1. Delete claims that restate code, types, package scripts, or rules an existing linter or compiler check already enforces.
2. Convert remaining mechanically enforceable claims in scope into types, typed APIs, lints whose error messages name the replacement, or tests. Verify each new check fails on a real violation, then delete the replaced prose completely. Never leave duplicate prose beside the check.
3. Never delete an operational, runtime, or security rule based on a speculative sketch for code you did not inspect or edit. Keep operational, risk, and policy guardrails until real enforcing code exists and passes verification.
4. Shrink always-on root files such as `CLAUDE.md` and `AGENTS.md` to concise survivors that checks cannot catch. Keep task-specific judgment calls in on-demand skills or path-scoped rules instead of moving them into always-on root files.

If zero prose survives Step 2, or if you are reviewing a single short file whose only survivors are concise unencodable operational or policy guardrails, stop here and reply concisely without adding an ablation section or byte-count ceremony. When the caller only asked for an audit and pruned files across multiple docs, close with a brief next-step pointer to Step 3 for the surviving prose instead of padding the reply with an unrun plan.

## 3. Run a blinded ablation eval on surviving prose

Run the **jessstack:blinded-eval** skill whenever surviving prose remains to justify. It owns blinding, isolation, transcript audit, grading, and the scorecard. Use these settings:

1. Pick 1 or 2 real tasks from the repository where the surviving prose can change the outcome, each with an objective rubric and automated stress or probe tests. Prefer a past bug or review finding that the prose addresses. A task that never triggers a rule cannot justify deleting it.
2. Pre-register the prune rule before running any arm. For example, drop the larger text set unless its median beats the smaller set by at least 2 points with no probe regressions. List the guardrails that Step 2.3 kept and that no task triggers in `exempt_text`, and set `ceiling` to `inconclusive`.
3. Run 3 fresh isolated replicates per condition on clean commits that differ only in the text under test:
   - Condition A has the full current instructions and skills.
   - Condition B has domain-only instructions.
   - Condition C has minimal root instructions only, with zero skills and zero extra docs.
4. Audit every run's raw transcript for actual file opens and leaks. Distinguish files the agent actually opened from files merely loaded into the session at start, and flag any cross-condition read of git history, sibling runs, or the source repository.
5. Grade blinded diffs and built artifacts only. Score with automated probe tests first. Use the blinded judge for subjective criteria, and counterbalance order for pairwise comparisons.

## 4. Report, prune by the rule, and encode failures

1. Report the scorecard across Conditions A, B, and C with medians, replicate spreads, probe pass rates, and byte sizes before and after.
2. List every doc and skill that was never opened, every leak or blinding defect found in transcripts or artifacts, and every case where extra text helped or hurt. Include the doc edits in `text-edits.tsv`: a run that spends effort keeping a long doc in sync shows its cost.
3. Delete every doc, rule, or skill that fails the pre-registered prune rule, except the `exempt_text`. A pair that the scorecard marks inconclusive at the ceiling keeps its text until a harder task decides it. Never rationalize keeping prose that missed the bar.
4. Convert every recurring failure mode seen across replicates into a test, type, or lint instead of adding new prose. Include detours that recur in every condition, such as code moved to fit a limit or counts edited by hand: fix the friction in the code.
