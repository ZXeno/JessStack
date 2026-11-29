---
name: adversarial-pr-review
description: Use when a pull request needs a deeper review than review-pr gives, such as a security-sensitive, data-destructive, large, or agent-written change, or a re-review after the author disputed the last review. Takes a PR URL on any Git hosting service and optional work item IDs. Runs three primed reviewer sub-agents and one meta-reviewer, then writes every high-confidence, high-priority finding to a review report or posts it to the pull request, as the PR review delivery setting says. The JessStack glossary in CLAUDE.md defines the tracker, the work item name, and the PR review delivery.
---

# Adversarial PR review

A multi-agent review. The main agent builds the context. Three reviewer sub-agents critique the code, each through a different lens. A meta-reviewer sub-agent critiques the reviews. Only findings that survive the meta-reviewer reach the review.

The JessStack glossary in CLAUDE.md defines the `tracker`, the `work item name`, the `pr review delivery`, and the `review report directory`. Use the work item name from the JessStack glossary when you talk to the user.

**Core principle:** Fewer, higher-quality review comments build trust. Filter on confidence and priority, then deliver every finding that clears the bar.

Usage: `adversarial-pr-review <pr_url> [work_item_id ...]`

Arguments: `$ARGUMENTS`

The first token is the pull request URL. The remainder is zero or more work item IDs.

## Rules

- Apply the `unslop` skill to all text that you post or send.
- The repository is read-only. `git fetch`, `git diff`, and `git show` are the only git operations. Do not check out, switch, merge, rebase, stash, or commit.
- The sub-agents are read-only. They do not write to the repository, the hosting service, or the tracker. Only the main agent writes the report or posts, and only in stage 4.
- Use the tools in the "Tracker MCP tools" table of the JessStack glossary to read work items.
- Use the tools for the hosting service in this order:
  1. An MCP server for the service, for example Gitea, GitHub, or GitLab.
  2. The CLI for the service, for example `tea`, `gh`, or `glab`.
- If a tool for the hosting service or the tracker returns 401, 403, or any "unauthorized" result, stop all work. Tell the user which call failed and give the error text. Do not try a different tool, account, or route. Only the user can fix access.
- Do not approve, request changes, vote, merge, or edit the pull request. Post comments only.
- The `pr review delivery` line of the glossary sets where the review goes. `report` writes a report file and posts nothing. `post` posts to the pull request. If the line is missing or holds another value, use `report`. Do not post in `report` mode, even if the review looks sound. Post only when the setting is `post`, or when the user tells you in this session to post this review.

## Common mistakes

| Mistake | Why it is wrong |
|---|---|
| Posting every finding to the developer | Noise kills trust. Developers stop reading reviews that cry wolf. Post only high-confidence findings at medium or high priority. |
| Skipping the meta-reviewer | Without a check on the reviewers, false positives and nitpicks reach the developer as critical findings. The meta-reviewer filters the reviewers' output. |
| Running the reviewers without priming | A neutral prompt produces polite, hedging reviews. Tell each reviewer that the code contains defects. |
| Treating all findings as equal priority | Without scores, developers cannot triage. Every finding carries a confidence (high, medium, or low) and a priority (high, medium, or low). |

## The three-agent adversarial pattern

```dot
digraph adversarial {
  "Code Change (PR)" -> "Agent 1: Context Builder";
  "Agent 1: Context Builder" -> "Agent 2: Reviewer" [label="code + context"];
  "Agent 2: Reviewer" -> "Agent 3: Meta-Reviewer" [label="review comments"];
  "Agent 3: Meta-Reviewer" -> "Filtered Output" [label="high-signal comments"];
  "Agent 3: Meta-Reviewer" -> "Agent 2: Reviewer" [label="rejected comments" style=dashed];
}
```

The reviewers assume the change contains defects. The meta-reviewer assumes the reviewers are wrong and makes them prove it. Only findings that survive both stages reach the developer, and every finding that survives gets posted. The filter is the quality bar.

## Instructions

Run the stages in order.

### Stage 1: Build the context (agent 1)

1. Find the repository. Run `git -C <cwd> remote get-url origin` and compare it with the repository in the PR URL. If they do not match, ask the user for the path to a local clone. Store the absolute path as `REPO_PATH`.

2. Load the pull request with the tool for its hosting service. Store the title, description, author, linked issues, source branch, target branch, and changed files. Strip any `refs/heads/` prefix from the branch names.

   If no tool for the service is available, ask the user for the source and target branch names, and continue. Stage 4 then writes the report and does not post.

3. Resolve intent.
   - Use the work item IDs from the arguments. With none, look for work item IDs in the PR title, description, source branch name, and linked issues.
   - Read each work item and its comments with the tracker tools. Store the title, type, description, and acceptance criteria.
   - If the JessStack glossary names no tracker, tell the user to run /setup-jessstack, and continue with the PR description as the statement of intent.
   - With no work items, the PR description is the statement of intent. With neither, the reviewers have nothing to check the code against. Say so in the summary, and review for defects only.

4. Fetch and diff, with the branch names from step 2:

   ```bash
   git -C <REPO_PATH> fetch origin
   git -C <REPO_PATH> diff --name-status origin/<TARGET>...origin/<SOURCE>
   git -C <REPO_PATH> diff origin/<TARGET>...origin/<SOURCE>
   ```

   If the source branch is on a fork, `origin/<SOURCE>` does not exist. Fetch the PR head ref of the service into a remote-tracking ref, for example `git fetch origin pull/<id>/head:refs/remotes/origin/pr-<id>`, and use `pr-<id>` as `<SOURCE>`.

5. Read the previous review, if any. Look in two places:
   - The PR comments. Find the summary comments that start with `<!-- adversarial-pr-review summary`. Read their inline comments and every reply to them.
   - The review report directory. Find the files named `<repo>-pr-<number>-adversarial-<iteration>.md` for this PR.

   The summary with the highest iteration number in either place is the previous review. Store:
   - `ITERATION`: the highest iteration number found, plus one. With no previous review, `ITERATION` is 1.
   - The previous findings, and the status of each in the diff from step 4.
   - The findings the developer disputed in a reply, and the reason they gave.
   - The previous Filtered out table.

   These feed the "Changes since last review" section, and tell the meta-reviewer which claims the developer already rejected.

6. Offer the cheaper review on a trivial diff. This process spawns four sub-agents across two models. If the diff holds only whitespace, a typo fix, a version bump, or a one-line configuration change, state in one line what it holds. Then ask with the `AskUserQuestion` tool:
   - **Run `review-pr` instead.** One pass, one model, cheaper. Recommended at this size.
   - **Continue the adversarial review.** Primed critics and a meta-reviewer.

   If the user picks `review-pr`, run none of the remaining steps in this file. Invoke the `review-pr` skill with the `Skill` tool, with the PR URL and any work item IDs as the args, and follow it from its step 1.

   Any other answer continues at step 7. Ask only on a trivial diff.

7. Settle the conventions once, before you spawn a sub-agent. The `code-writing-helper` skill applies to every review. If it is not available, say so in the summary. Look in `REPO_PATH` for `.claude/rules/`, `CLAUDE.md`, `AGENTS.md`, and a style guide. Check for a skill for each language and framework in the diff. If you find no style guidelines, ask the user for a file path or a link, and read the file or URL that they give. Every reviewer gets the same answer, so all three apply the same standard.

8. Assemble the context brief. Every sub-agent receives this text:
   - `REPO_PATH`, the source branch, and the target branch
   - The PR title, author, and description
   - The work item titles and acceptance criteria
   - The changed file list from step 4
   - The style guidelines from step 7
   - The skills that each sub-agent loads: `code-writing-helper` and the language and framework skills from step 7
   - The outstanding and disputed findings from the previous review, if any

   Keep it short, and do not paste the diff into it. Each reviewer runs its own `git diff` and reads the files in full. The full file shows the surrounding logic, the imports, and the patterns that the diff alone hides.

### Stage 2: Run the adversarial reviewers (agent 2-4)

9. Spawn three reviewer sub-agents with the `Agent` tool, in one message, with `subagent_type: general-purpose`. Give each the same prompt and one lens:

   | Reviewer | Model | Effort | Lens |
   |---|---|---|---|
   | A | opus | high | Correctness and logic |
   | B | opus | xhigh | Security and data integrity |
   | C | sonnet | high | Failure modes, contracts, and test coverage |

   **Do not use `subagent_type: fork`.** A fork inherits this conversation and its conclusions. Each reviewer must come to the code with no context other than the brief, and form its own opinion.

   **Use at least two models across the three reviewers.** A model favors its own idioms and does not see its own habits. Use a model preference from the user, unless it puts all three reviewers on one model.

   Each reviewer follows [agents/reviewer.md](agents/reviewer.md). Do not paste that file into the prompt. Give each reviewer this prompt, with the reviewer's lens from the table:

   ```
   Read ${CLAUDE_SKILL_DIR}/agents/reviewer.md and follow it.

   Lens: <LENS>

   ## Context brief

   <CONTEXT BRIEF FROM STEP 8>
   ```

10. Merge the three answers. Deduplicate on file, line range, and claim. Where two lenses found the same defect, keep the better evidence, merge the fixes, and tell the meta-reviewer that two independent reviewers found it. That is a strong signal. If a reviewer fails or returns nothing usable, say so in the summary. Do not present a two-lens review as three.

### Stage 3: Meta-review (agent 5)

11. Spawn one meta-reviewer sub-agent with the `Agent` tool, `subagent_type: general-purpose`, and `model: opus`. This stage is not optional. Without it, false positives reach the developer and every finding loses its weight.

    The meta-reviewer follows [agents/meta-reviewer.md](agents/meta-reviewer.md). Do not paste that file into the prompt. Give it this prompt:

    ```
    Read ${CLAUDE_SKILL_DIR}/agents/meta-reviewer.md and follow it.

    ## Context brief

    <CONTEXT BRIEF FROM STEP 8>

    ## Findings

    <DEDUPLICATED FINDINGS FROM STEP 10>
    ```

12. Check the answer before you deliver it. For each kept finding that you cannot place in the diff from step 4, read the file with `git show origin/<SOURCE>:<path>` and confirm the line numbers. If the meta-reviewer rejected a finding that two reviewers raised with strong evidence, read that code again and make the decision yourself. You are accountable for what reaches the developer.

13. Classify what survives:
    - **Blocking.** High priority, high confidence. Bugs, security holes, data loss, broken contracts, unmet acceptance criteria.
    - **Suggestion.** Confirmed and actionable, but the merge can continue without it.

### Stage 4: Deliver the review

14. Print the summary comment and every finding comment to the terminal, in the formats in the "Comment formats" section.

15. Write the report file. Do this in both modes. In `post` mode it is the record of what was posted.
    - Name the file `<repo>-pr-<number>-adversarial-<ITERATION>.md`, in the review report directory. If the glossary names no directory, use `~/jessstack/reviews`. Create the directory if it does not exist.
    - Start the file with the PR URL, the PR title, and the line `Status: not posted`.
    - Add the summary comment. Then add a `## Findings` section with one `### <path>:<line>` heading for each finding, each followed by its finding comment.

16. Deliver the review, as the `pr review delivery` line says.

    **`report` mode.** Post nothing. Tell the user the path of the report file and the counts. Tell the user that nothing was posted, and that you post the review only when the user tells you to. When the user tells you to post it, do the `post` mode steps with the findings in the report file, as the user edited them.

    **`post` mode.** Post the review to the pull request with the tool from step 2:
    - Post each finding as an inline comment on the source-branch side of the diff, at the last line of its range.
    - Post the summary comment as a general PR comment.
    - If the service supports a review that holds inline comments and a body, submit one review with the finding comments inline and the summary comment as the body. Submit it as a comment only, with no approval and no request for changes.
    - If the service rejects an inline comment because its line is not in the diff, add that finding to the summary comment under its classification instead.
    - If no tool can post to the service, or a post fails, stop posting. Tell the user what did not post and give the path of the report file.
    - After the review posts, change the `Status:` line of the report file to `Status: posted <date>`.

17. If the JessStack glossary names a notification mechanism, send the user this message with it. Replace each `<...>` placeholder.

    In `report` mode, or when no comment posted:

    ```
    Adversarial review <ITERATION> of <PR URL> is saved to <report path>. Nothing is posted: <n> blocking, <n> suggestions, <n> filtered out.
    ```

    After the review posts:

    ```
    Adversarial review <ITERATION> of <PR URL> is posted: <n> blocking, <n> suggestions, <n> filtered out.
    ```

## Comment formats

Start every comment with its marker line, in the report file too. Step 5 finds the previous review by these markers. Most hosting services do not render HTML comments.

### Finding comment

```markdown
<!-- adversarial-pr-review finding -->
**<Blocking|Suggestion>.** <one-sentence issue>

- Trigger: <the input, state, or sequence that makes it fail>
- Impact: <what happens if it ships>
- Fix: <the concrete change>
- Rule: <the rule or skill section it breaks. Omit this line when no rule applies.>
- Confidence: <high|medium>. Priority: <high|medium>. Category: <category>. Found by: <lens, "two lenses", or "meta-review">.
```

Every finding carries a location, an impact, a fix, and its scores. A finding without all four did not clear the bar. Do not deliver it.

### Summary comment

```markdown
<!-- adversarial-pr-review summary iteration: <ITERATION> -->
## Adversarial review, iteration <ITERATION>

Reviewers: <models and lenses, for example opus (logic), opus (security), sonnet (contracts)>. Meta-review: <model>.

Statement of intent: <work item ID and title, "PR description only", or "none, reviewed for defects only">

### Summary

<Two to four sentences: what this PR does, whether it holds up, and the one thing that most deserves attention. Take this from the meta-reviewer's Assessment, corrected where your check in step 12 disagreed with it.>

Blocking: <n>. Suggestions: <n>. The inline comments hold the findings. In a report file, the Findings section holds them.

### Changes since last review

<Omit this section on iteration 1.>

| Prior finding | Status |
|---|---|
| <short reference to the finding> | Resolved, Partly addressed, Outstanding, Disputed, or No longer applicable |

New in this iteration: <count of findings not in the previous review>

### Filtered out

<What the reviewers raised and the meta-reviewer rejected, one row each. Write "Nothing was rejected." if that is the case. If a reviewer sub-agent failed, name the lens that the review lacks.>

<details>
<summary>Rejected claims</summary>

| Claim | Raised by | Rejected because |
|---|---|---|
| <short claim> | <lens> | <the test it failed and what the meta-reviewer found instead> |

</details>
```

If no finding survived, write "None. The change is sound." after the counts, and keep the Filtered out section. An empty result is itself a result.

## Key principles

1. **Quality builds trust. Count does not.** A review that posts real defects gets read. A review that posts nitpicks gets ignored. Filter on confidence and priority, then post every item that clears the bar, however many that is. A defect held back to keep the list short is a defect shipped.
2. **Cross-model review catches what self-review misses.** A model favors its own idioms and does not see its own habits. Run the reviewers on more than one model, and run the meta-reviewer on a model that did not write the code under review.
3. **Prime the critic.** Tell the reviewer that the change contains defects and to find them. A neutral prompt produces a polite, hedging review.
4. **The meta-reviewer is not optional.** Without a third stage that checks the reviewers, false positives reach the developer and erode trust in every finding, including the true ones.
5. **Every finding must be actionable.** If the developer cannot see what to change and why, the finding has failed. Give the file, the line range, the trigger, the impact, and the concrete fix.

## When to use

Use this skill on a PR where review quality matters more than turnaround:
- Security-sensitive, financial, or data-destructive paths
- Large or unfamiliar changes whose interactions a single pass misses
- Code that an agent wrote in whole or in part
- A re-review after the author disputed the last review

Use something else for:
- Trivial changes. Use `review-pr`. Step 6 offers the handoff.
- Live pairing. Four sub-agents are too slow.

This skill informs a human review. It does not replace a compliance-gated human review.

## Notes

- The summary comment of each iteration stays on the pull request, and its report file stays in the review report directory. Together they keep the critique history: which findings the author fixed, which the author disputed, and which the meta-reviewer rejected and why.
- The Filtered out section is part of the method. It shows the developer that a short list is short by judgment and not by omission. It also stops a rejected claim from coming back unexamined in the next iteration.
- This skill does not change the repository. It fetches remote refs and diffs them, and does not change the checked-out state.
- Adapted from the adversarial code review pattern shown at the Coding Agents: AI Driven Dev Conference: the three-agent chain, the priming technique, and the cross-model review strategy. The CI integration from that source is left out. Developers run this skill directly.
