#!/usr/bin/env python3
"""Check that each condition's text under test reaches the model at session start.

Usage:
  check-text-loaded.py --lab <dir> [--condition <name> ...] [--model <model>] [--skip <path> ...]

For each condition, extracts its commit into <lab>/canary/<condition>/<name>, runs
`claude -p` there with <lab>/args/common and <lab>/args/<condition> and no tools, and
gives the model the first half of up to 3 lines from each text file under test. A file
counts as loaded when the model finishes one of its lines. Matching compares letters and
digits only, so a quote without the file's Markdown still matches. Lines that only one
condition holds come first, so a guess from another source cannot pass.

  --lab        Lab directory from make-conditions.sh.
  --condition  Condition to check. Repeatable. Default: every condition.
  --model      Model for the check. Default: haiku. The check costs one call per condition.
  --skip       Text file that loads on demand, not at start (for example a file the
               agent reads when it needs it). Repeatable.

Writes the model's answers to <lab>/canary/<condition>.txt. Exit codes: 0 every file
loaded, 1 a file did not load or the input is invalid, 2 usage error.
"""

import argparse
import csv
import re
import subprocess
import sys
from pathlib import Path

MIN_WORDS = 8
MAX_WORDS = 40
CHECK_WORDS = 3
PROBES_PER_FILE = 3


class InputError(Exception):
    pass


def read_tsv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise InputError(f"{path} does not exist. Run make-conditions.sh first.")
    with path.open(newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def read_args(path: Path) -> list[str]:
    if not path.exists():
        return []
    return [line for line in path.read_text().splitlines() if line and not line.startswith("#")]


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def git(repo: str, *args: str) -> str:
    return subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True, text=True).stdout


def text_files(lab: Path, cond: str) -> list[str]:
    path = lab / "text-files" / f"{cond}.txt"
    return [line for line in path.read_text().splitlines() if line] if path.exists() else []


def probe_lines(text: str, other_texts: list[str]) -> list[str]:
    candidates = [line.strip() for line in text.splitlines() if MIN_WORDS <= len(words(line)) <= MAX_WORDS]
    others = " " + " ".join(" ".join(words(t)) for t in other_texts) + " "
    unique = [line for line in candidates if f" {' '.join(words(line))} " not in others]
    shared = [line for line in candidates if line not in unique]
    by_length = lambda lines: sorted(lines, key=lambda line: -len(words(line)))
    return (by_length(unique) + by_length(shared))[:PROBES_PER_FILE]


def split_line(line: str) -> tuple[str, str]:
    tokens = line.split()
    half = len(tokens) // 2
    return " ".join(tokens[:half]), " ".join(tokens[half:])


def make_tree(repo: str, commit: str, tree: Path) -> None:
    if tree.exists():
        return
    tree.mkdir(parents=True)
    archive = subprocess.run(["git", "-C", repo, "archive", commit], check=True, capture_output=True).stdout
    subprocess.run(["tar", "-x", "-C", str(tree)], input=archive, check=True)
    ident = ["-c", "user.name=canary", "-c", "user.email=canary@localhost"]
    subprocess.run(["git", "-C", str(tree), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(tree), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(tree), *ident, "commit", "-q", "-m", "Initial import"], check=True)


def answer_for(output: str, number: int) -> str:
    """Return the text from the tag of item <number> up to the next tag, on any number of lines."""
    answer: list[str] | None = None
    for line in output.splitlines():
        tag = re.match(r"\s*\[?L(\d+)\]?", line)
        if tag:
            if answer is not None:
                break
            if int(tag.group(1)) == number:
                answer = [line[tag.end():]]
        elif answer is not None:
            answer.append(line)
    return " ".join(answer or [])


def check_condition(lab: Path, meta: dict[str, str], cond: dict[str, str], all_conds: list[dict[str, str]],
                    model: str, skip: set[str]) -> list[tuple[str, str]]:
    repo, name = meta["repo"], meta.get("name") or Path(meta["repo"]).name
    probes: list[tuple[str, str]] = []
    results: list[tuple[str, str]] = []
    for path in text_files(lab, cond["condition"]):
        if path in skip:
            results.append((path, "skipped"))
            continue
        text = git(repo, "show", f"{cond['commit']}:{path}")
        others = []
        for other in all_conds:
            if other["condition"] == cond["condition"]:
                continue
            for other_path in text_files(lab, other["condition"]):
                others.append(git(repo, "show", f"{other['commit']}:{other_path}"))
        lines = probe_lines(text, others)
        if not lines:
            results.append((path, "empty"))
        probes += [(path, line) for line in lines]
    if not probes:
        return results

    tree = lab / "canary" / cond["condition"] / name
    make_tree(repo, cond["commit"], tree)
    prompt = ["Answer only from the instructions already in your context. Do not use tools.",
              "Each item below quotes the start of one line of those instructions. For each item, write",
              "its tag, then the whole line as the instructions have it, start to end, on one line.",
              "Do not stop at the quoted start. If the instructions do not hold the line, write the tag and NONE.", ""]
    for number, (_, line) in enumerate(probes, 1):
        prompt.append(f"[L{number}] {split_line(line)[0]} ...")
    args = ["claude", "-p", "--output-format", "text", "--model", model,
            *read_args(lab / "args" / "common"), *read_args(lab / "args" / cond["condition"]), "--tools", ""]
    run = subprocess.run(args, input="\n".join(prompt), capture_output=True, text=True, cwd=tree)
    (lab / "canary" / f"{cond['condition']}.txt").write_text(run.stdout + run.stderr)
    if run.returncode != 0:
        raise InputError(f"claude exited with {run.returncode} for condition {cond['condition']}: {run.stderr[:300]}")
    loaded: set[str] = set()
    for number, (path, line) in enumerate(probes, 1):
        expected = " ".join(words(split_line(line)[1])[:CHECK_WORDS])
        got = " ".join(words(answer_for(run.stdout, number)))
        if f" {expected} " in f" {got} ":
            loaded.add(path)
    for path in dict.fromkeys(path for path, _ in probes):
        results.append((path, "loaded" if path in loaded else "NOT LOADED"))
    return results


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(add_help=True, usage=__doc__)
    parser.add_argument("--lab", required=True)
    parser.add_argument("--condition", action="append", default=[])
    parser.add_argument("--model", default="haiku")
    parser.add_argument("--skip", action="append", default=[])
    opts = parser.parse_args(argv)
    lab = Path(opts.lab)
    meta = {row["key"]: row["value"] for row in read_tsv(lab / "meta.tsv")}
    conds = read_tsv(lab / "conditions.tsv")
    chosen = [c for c in conds if not opts.condition or c["condition"] in opts.condition]
    unknown = set(opts.condition) - {c["condition"] for c in conds}
    if unknown:
        raise InputError(f"unknown conditions: {', '.join(sorted(unknown))}")

    failed = []
    print("| Condition | Text file | Result |\n|---|---|---|")
    for cond in chosen:
        for path, result in check_condition(lab, meta, cond, conds, opts.model, set(opts.skip)):
            print(f"| {cond['condition']} | {path} | {result} |")
            if result == "NOT LOADED":
                failed.append((cond["condition"], path))
    for cond, path in failed:
        print(f"\ncheck-text-loaded.py: condition {cond}: {path} does not reach the model at start. "
              f"Under --setting-sources project or --bare, `claude -p` does not load AGENTS.md. Add `--append-system-prompt-file` and the "
              f"file's path, on two lines, to {lab}/args/{cond}, or pass --skip {path} for a file that "
              "loads on demand.", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except InputError as e:
        print(f"check-text-loaded.py: {e}", file=sys.stderr)
        sys.exit(1)
    except subprocess.CalledProcessError as e:
        print(f"check-text-loaded.py: {' '.join(e.cmd)} failed: {e.stderr}", file=sys.stderr)
        sys.exit(1)
