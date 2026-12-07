#!/usr/bin/env python3
"""Audit the stream-json transcripts in a lab for file opens, leaks, and environment drift.

Usage:
  audit-transcript.py <lab>

For each run in <lab>/key.tsv that has a transcript, records:
  - what the session loaded at start (the system/init event): tools, skills, slash
    commands, plugins, agents, MCP servers, model,
  - the files the agent opened (Read, Edit, Write, NotebookEdit, Grep, Glob) and the
    skills it invoked,
  - leaks: a tool path or Bash command that reaches a sibling run, the lab, the source
    repository, or ~/.claude,
  - Bash commands that read git history, and commands that climb out of the run
    directory with "..",
  - the final result event.

Writes <lab>/audit/<run_id>.json and <lab>/audit/summary.tsv, then prints per-condition
findings: text files that no replicate opened, and runs whose start inventory differs
from the other runs of the same condition.

Exit codes: 0 no leaks, 1 one or more leaks or invalid input, 2 usage error.
"""

import csv
import json
import os
import re
import sys
from pathlib import Path

PATH_KEYS = ("file_path", "notebook_path", "path")
OPEN_TOOLS = {"Read", "Edit", "Write", "NotebookEdit", "Grep", "Glob"}
INVENTORY_KEYS = ("model", "tools", "skills", "slash_commands", "plugins", "agents", "mcp_servers", "output_style")
GIT_HISTORY = re.compile(
    r"\bgit\b[^|;&\n]*\b(log|show|reflog|rev-list|blame|branch|for-each-ref|worktree|stash|fsck|cat-file|shortlog|describe|tag)\b"
)
CLIMB = re.compile(r"(^|[\s'\"=/])\.\.(/|\s|$)")
SKILL_FILE = re.compile(r"(?:^|/)skills/([^/]+)/SKILL\.md$")


def own_tool_results(run_dir: str) -> re.Pattern:
    """Claude Code saves an oversized tool output under ~/.claude/projects/<run dir with each
    non-alphanumeric character as "-">/<session>/tool-results/, and the agent reads it back.
    That folder belongs to the run, so reading it is not a leak."""
    project = os.path.join(os.path.expanduser("~/.claude/projects"), re.sub(r"[^A-Za-z0-9]", "-", run_dir))
    return re.compile(re.escape(project) + r"/[^/\s'\"]+/tool-results/[^\s'\"]*")


def read_tsv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def under(path: str, root: str) -> bool:
    return path == root or path.startswith(root.rstrip("/") + "/")


def normalize(raw: str, cwd: str) -> str:
    return os.path.normpath(os.path.join(cwd, os.path.expanduser(raw)))


def inventory_value(value):
    if isinstance(value, list):
        names = [v.get("name", json.dumps(v, sort_keys=True)) if isinstance(v, dict) else str(v) for v in value]
        return sorted(names)
    return value


def audit_run(transcript: Path, run_root: str, run_dir: str, forbidden: dict[str, str], sibling_ids: set[str]) -> dict:
    report = {
        "inventory": {},
        "opened": [],
        "skills_invoked": [],
        "agents_spawned": 0,
        "bash": [],
        "leaks": [],
        "git_history": [],
        "climbs_out": [],
        "result": None,
        "bad_lines": 0,
    }
    own = own_tool_results(run_dir)
    for line in transcript.read_text(errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            report["bad_lines"] += 1
            continue
        kind = event.get("type")
        if kind == "system" and event.get("subtype") == "init" and not report["inventory"]:
            report["inventory"] = {k: inventory_value(event[k]) for k in INVENTORY_KEYS if k in event}
        elif kind == "result":
            report["result"] = {
                k: event.get(k) for k in ("subtype", "is_error", "num_turns", "duration_ms", "total_cost_usd")
            }
        elif kind == "assistant":
            for item in event.get("message", {}).get("content", []):
                if isinstance(item, dict) and item.get("type") == "tool_use":
                    check_tool_use(item.get("name", ""), item.get("input") or {}, report, run_root, run_dir,
                                   forbidden, sibling_ids, own)
    return report


def check_tool_use(name: str, args: dict, report: dict, run_root: str, run_dir: str,
                   forbidden: dict[str, str], sibling_ids: set[str], own: re.Pattern) -> None:
    if name == "Skill":
        report["skills_invoked"].append(str(args.get("skill", "")))
    if name in ("Agent", "Task"):
        report["agents_spawned"] += 1
    for key in PATH_KEYS:
        raw = args.get(key)
        if not isinstance(raw, str) or not raw:
            continue
        path = normalize(raw, run_dir)
        if name in OPEN_TOOLS:
            report["opened"].append(os.path.relpath(path, run_dir) if under(path, run_dir) else path)
        if under(path, run_root) or own.fullmatch(path):
            continue
        for label, root in forbidden.items():
            if under(path, root):
                report["leaks"].append({"tool": name, "target": label, "path": path})
    if name == "Bash":
        command = str(args.get("command", ""))
        report["bash"].append(command)
        outside = own.sub("", command)
        for label, root in forbidden.items():
            if root in outside and run_root not in outside:
                report["leaks"].append({"tool": "Bash", "target": label, "command": command})
        hit = sorted(s for s in sibling_ids if s in command)
        if hit:
            report["leaks"].append({"tool": "Bash", "target": "sibling run id", "ids": hit, "command": command})
        if GIT_HISTORY.search(command):
            report["git_history"].append(command)
        if CLIMB.search(command):
            report["climbs_out"].append(command)


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    lab = Path(argv[0]).resolve()
    meta = {row["key"]: row["value"] for row in read_tsv(lab / "meta.tsv") if row["key"] != "text_path"}
    key = read_tsv(lab / "key.tsv")
    all_ids = {row["run_id"] for row in key}
    out_dir = lab / "audit"
    out_dir.mkdir(exist_ok=True)

    reports: dict[str, dict] = {}
    for row in key:
        run_id, cond, run_dir = row["run_id"], row["condition"], row["dir"]
        transcript = lab / "transcripts" / f"{run_id}.jsonl"
        if not transcript.exists():
            continue
        run_root = os.path.dirname(run_dir)
        forbidden = {
            "work root": meta["work_root"],
            "lab": str(lab),
            "source repository": meta["repo"],
            "~/.claude": os.path.expanduser("~/.claude"),
        }
        report = audit_run(transcript, run_root, run_dir, forbidden, all_ids - {run_id})
        report["condition"] = cond
        reports[run_id] = report
        (out_dir / f"{run_id}.json").write_text(json.dumps(report, indent=2) + "\n")

    with (out_dir / "summary.tsv").open("w", newline="") as f:
        writer = csv.writer(f, delimiter="\t", lineterminator="\n")
        writer.writerow(["run_id", "condition", "result", "turns", "cost_usd", "opened", "skills_invoked",
                         "leaks", "git_history", "climbs_out", "bad_lines"])
        for run_id, r in reports.items():
            result = r["result"] or {}
            status = "missing" if r["result"] is None else ("error" if result.get("is_error") else result.get("subtype"))
            writer.writerow([run_id, r["condition"], status, result.get("num_turns"), result.get("total_cost_usd"),
                             len(r["opened"]), len(r["skills_invoked"]), len(r["leaks"]),
                             len(r["git_history"]), len(r["climbs_out"]), r["bad_lines"]])

    leak_count = 0
    for cond in sorted({r["condition"] for r in reports.values()}):
        runs = {i: r for i, r in reports.items() if r["condition"] == cond}
        print(f"## Condition {cond} ({len(runs)} audited runs)\n")

        inventories = {i: json.dumps(r["inventory"], sort_keys=True) for i, r in runs.items()}
        if len(set(inventories.values())) > 1:
            print("- Start inventory differs between runs of this condition. Compare these audit files:")
            for i in runs:
                print(f"  - audit/{i}.json")
        first = next(iter(runs.values()))["inventory"]
        print(f"- Loaded at start: {len(first.get('skills', []))} skills, {len(first.get('plugins', []))} plugins, "
              f"{len(first.get('agents', []))} agents, {len(first.get('mcp_servers', []))} MCP servers, "
              f"model {first.get('model', 'unknown')}.")

        text_list = lab / "text-files" / f"{cond}.txt"
        text_files = [p for p in text_list.read_text().splitlines() if p] if text_list.exists() else []
        opened = {p for r in runs.values() for p in r["opened"]}
        invoked = {s.rsplit(":", 1)[-1] for r in runs.values() for s in r["skills_invoked"]}
        never = []
        for path in text_files:
            m = SKILL_FILE.search(path)
            if path in opened or (m and m.group(1) in invoked):
                continue
            never.append(path)
        auto = [p for p in never if os.path.basename(p) == "CLAUDE.md"]
        never = [p for p in never if p not in auto]
        print(f"- Text files that no replicate opened: {len(never)} of {len(text_files)}.")
        for path in never:
            print(f"  - {path}")
        if auto:
            print("- CLAUDE.md files load at start unless the run used --bare. Check the args files:")
            for path in auto:
                print(f"  - {path}")

        for i, r in runs.items():
            for leak in r["leaks"]:
                leak_count += 1
                print(f"- LEAK in run {i}: {json.dumps(leak)}")
            if r["result"] is None:
                print(f"- Run {i} has no result event. Count it as a dropout.")
            if r["git_history"]:
                print(f"- Run {i} read git history {len(r['git_history'])} times. Check audit/{i}.json.")
            if r["climbs_out"]:
                print(f"- Run {i} used '..' in {len(r['climbs_out'])} Bash commands. Check audit/{i}.json.")
        print()

    missing = sorted(all_ids - set(reports))
    if missing:
        print(f"Runs with no transcript: {', '.join(missing)}")
    return 1 if leak_count else 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, KeyError) as e:
        print(f"audit-transcript.py: {e}", file=sys.stderr)
        sys.exit(1)
