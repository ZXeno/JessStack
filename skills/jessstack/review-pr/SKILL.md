---
name: review-pr
description: Use when reviewing a pull request given its URL. Runs one reviewer pass and one follow-up filter pass, then writes a review report or posts comments to the pull request, as defined in the PR review delivery setting of the JessStack glossary.
---

## Overview

Two-pass review for a pull request. Pass 1 reviews the diff and finds issues. Pass 2 filters those issues down to only the ones worth posting. Built for small session/token budgets. Additional information may be provided such as a reference to a story.

**Core principle:** Report every verified defect that the author would want to fix before the merge, whatever its severity. severity sets the order of the comments. It does not decide whether a verified bug is reported.

## Delivery

The JessStack glossary in CLAUDE.md sets the delivery on the `pr review delivery` line:
- `report`: write the review to a report file and post nothing to the pull request. The user reads the report and decides what to post.
- `post`: post the review comments to the pull request.

If the line is missing or holds another value, use `report`. Do not post to the pull request in `report` mode, even if the review looks sound. Post only when the setting is `post`, or when the user tells you in this session to post this review.

## When to Use

- Reviewing a PR given its URL, or its base and head branches
- Specifically requested to

## When NOT to Use

- Trivial PRs (typo fixes, dependency bumps, package-version bumps, one-line config changes)

## Workflow
### Step 1: Load the PR

Find the hosting service from the PR URL. Use the tools for that service in this order:
1. An MCP server for the service (for example Gitea, GitHub, GitLab, or Azure DevOps).
2. The CLI for the service (for example `tea`, `gh`, or `glab`).

With those tools:
- Fetch the PR from the given URL (title, description, linked issues)
- Fetch the diff / changed files
- Note the repo and file languages involved

If no tool for the service is available and the repository is in the current directory, ask the user for the base and head branch names. Then get the diff with git:

```bash
git fetch origin <base> <head>
git diff origin/<base>...origin/<head>
```

If the git service returns a 401, a 403, or another "unauthorized" error, stop. Tell the user. Do not try a different tool.

### Step 2: Load skills

Load the `code-writing-helper` skill with the `Skill` tool. It applies to every review.

Then check for a skill for each language and framework that the diff touches, for example C#, Rust, Svelte, or TypeScript. Load each one that applies. Use it to learn what good code looks like there: idioms, common pitfalls, conventions, and best practices.

### Step 3: Reviewer pass (single sub-agent)

If a sub-agent does this pass, tell it to load the skills from step 2 with the `Skill` tool.

Review the diff directly. The submitted code likely has bugs, find them. Code reviews are a technical process, don't hedge, don't be polite, don't spare people's feelings. For each issue found, record:
- **Category**: bug | security | performance | logic | style | convention | acceptance criteria
- **Confidence**: high | medium | low
- **Severity**: high | medium | low
- **Location**: file + line range
- **Issue**: description
- **Fix**: concrete suggestion
- **Rule**: the rule or skill section it breaks, for a convention issue

Only keep issues at medium+ confidence. Cover every category. Don't skip a category just because nothing obvious jumped out; check each deliberately.
Include dead-code comments only when they are high confidence. Advise the author to validate the code is dead before removing it.
If additional context is provided for acceptance criteria, consider these to be high-severity items.

Check the diff against `code-writing-helper`. Apply its "Before you write" and "While you write" sections to the changed code. From its "After you write: verify" section, check only that the PR adds a test for new behavior and a regression test for a bug fix. Record a violation as category `convention`, and name the section it breaks. It is medium severity, or high when the workaround hides a bug. A workaround that the PR copies from existing code counts, because the PR spreads it.

For each issue about an error that can occur again, put a check in the Fix. Follow the trust order of `code-writing-helper`: a design or type change first, then a lint rule, a banned-API entry, an import-boundary rule, or a test. Propose a prose rule only when no check can express the constraint.

### Step 4: Follow-up pass (filter agent)

Re-read findings from Step 3 as if you were a second, skeptical reviewer. Validate the claims made yourself. Drop anything that is:
- Speculative or low-confidence
- A nitpick, not a real bug/security/perf/logic/convention/acceptance-criteria issue
- Not clearly actionable
- Not verifiable

A `code-writing-helper` violation is not a nitpick. Keep it when the code shows the violation and the PR adds or changes that code. If a Fix for an error that can occur again proposes prose where a check can hold the constraint, correct the Fix.

Keep only high-confidence issues. If nothing survives, say the PR looks fine. Don't invent filler comments, do not leave compliments.

### Step 5: Assess Merge Risk

Before writing the report, invoke `assess-merge-risk`. Follow the skill's guidance on determining if a pull request is worth merging.

### Step 6: Deliver the review

Read the `pr review delivery` line and the `review report directory` line of the JessStack glossary. Comment format:

```
**[category] priority: X, confidence: Y**
**`path/to/file.ext` line N**
Issue: <description>
Fix: <concrete suggestion>
Rule: <the rule or skill section it breaks. Omit this line when no rule applies.>
```

If no issues survived, the review is one summary comment stating the PR looks good, no blocking issues found. Do not include extraneous information for a "PR looks good." comment.

**`report` mode.** Write the report file:
1. Name the file `<repo>-pr-<number>-review-pr-<YYYYMMDD-HHMM>.md` in the review report directory. If the glossary names no directory, use `~/jessstack/reviews`. Create the directory if it does not exist.
2. Start the file with the PR URL, the PR title, and the line `Status: not posted`. Then add each comment in the comment format, or the summary comment.
3. Tell the user the path of the file and the count of comments. Tell the user that nothing was posted, and that you post the comments only when the user tells you to.

**`post` mode.** For each surviving issue, use the tool from Step 1 to leave a PR comment at the relevant file/line, or post the summary comment. If no tool can post to the service, or a post fails, write the report file as in `report` mode for the comments that did not post, and tell the user.

## Quick Reference

| Item | Details |
|---|---|
| Categories | bug, security, performance, logic, style, convention, acceptance criteria |
| Reviewer pass | Single agent, primed to assume bugs exist |
| Follow-up pass | Same/second agent, filters to high-confidence |
| Target output | medium and up confidence comments |
| Skills | Load `code-writing-helper`, and a skill matching the code's language/framework, before reviewing |
| Merge Assessment | Load `assess-merge-risk`, after reviewing the pull request and before writing the report |
| Delivery | The `pr review delivery` line of the glossary. `report` (the default) writes a file and posts nothing. `post` posts to the PR, and writes a file for each comment that does not post |
