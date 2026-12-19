---
name: catch-up
description: Rebuild where a project stands from the tracker, open pull requests, local branches and worktrees, and recent sessions, then report what is done, what is left, and the next step. Use when the user says "catch me up", asks where a project stands, or returns to a project after a break. Read-only. The JessStack glossary in CLAUDE.md defines the tracker, the source control, and the work item name.
---

# Catch up

Pull the state of the project together and report it. Change nothing.

## 1. Gather

Run the reads in parallel. Skip a source that does not exist.

- **Tracker.** The work items in progress, and the next few to-do items in board order. For each item in progress: open tasks, acceptance criteria, latest comments, linked pull requests.
- **Source control.** Open pull requests: draft state, conflicts with the target branch, CI status, unresolved review comments.
- **Git.** Run `git fetch`. For each branch and worktree: uncommitted changes, unpushed commits, commits behind the base. Uncommitted changes in the main checkout.
- **Sessions.** Other agent sessions running in this project: their work is not loose. The last one or two session transcripts: the last request, questions the user never answered, and runs or jobs that started with no reported result. Read the end of each transcript, not the whole file. Claude Code keeps them in `~/.claude/projects/<project path with each / as ->/*.jsonl`.
- **Project notes.** Plan files such as `.impl-plans/`, output of the last run, and planning docs that the sessions name.

Match each branch, pull request, and session to its work item. Keep a list of what matches none.

If a service returns a 401, a 403, or another "unauthorized" error, stop and tell the user.

## 2. Report

Use plain words. Leave out commit logs and diff play-by-play. Name each work item by ID and title.

1. **Short version.** One to three sentences.
2. **Each work item in progress.** What it is, what is done (with the decisions the user made), what is not done, and the state of its pull request.
3. **Loose ends.** Uncommitted work, unanswered questions, runs with no result, and items that match no work item.
4. **Up next.** The next to-do work items and their dependencies.
5. **Suggested order.** A numbered list.
6. **One question.** A single decision, recommendation first.

Stop after the question. Act only on the user's answer.
