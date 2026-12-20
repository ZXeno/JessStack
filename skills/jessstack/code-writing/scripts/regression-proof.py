#!/usr/bin/env python3
"""Prove that the tests fail without the fix and pass with it.

Usage:
  regression-proof.py --cmd "<test command>" [--base <ref>] [--red-pattern <regex>]
                      [--test-path <glob> ...] [--test-marker <regex> ...] [--dry-run]

The fix is each change from --base to the working tree that is not test code. Test code is:
  - a file that matches a --test-path glob, or
  - in any other file, each line from the first --test-marker match to the end of the file.

Steps:
  1. Reverse the fix in the working tree, and move new non-test files aside.
  2. Run --cmd. It must fail. With --red-pattern, its output must also match the pattern.
  3. Restore the fix and the files. Run --cmd. It must pass.

The script restores the fix when a step fails and on Ctrl-C. It changes only the working
tree, never the index or the commits. It keeps its backup in <git dir>/regression-proof/
until the restore succeeds.

  --cmd          Test command. Runs in a shell from the current directory. Name the
                 regression test, for example "cargo test parse_amount".
  --base         Commit before the fix. Default: HEAD. On a branch with commits, use the
                 merge base, for example "$(git merge-base main HEAD)".
  --red-pattern  Regex that the failing run must print, for example "FAILED|failed".
                 Use it so that a build error does not count as proof.
  --test-path    Glob for test files, relative to the repository root. "**" matches any
                 number of directories. Repeatable. Replaces the defaults:
                 {test_paths}
  --test-marker  Regex for the first line of inline test code. Repeatable. Replaces the
                 default: {test_markers}
  --dry-run      Print which changes count as fix and which as test code. Run nothing.

Exit codes: 0 proven, 1 not proven (the message states the fix), 2 usage or setup error.
"""

import argparse
import dataclasses
import re
import shutil
import subprocess
import sys
from pathlib import Path

DEFAULT_TEST_PATHS = [
    "**/tests/**",
    "**/test/**",
    "**/__tests__/**",
    "**/spec/**",
    "**/*_test.*",
    "**/*_tests.*",
    "**/*_spec.*",
    "**/test_*.py",
    "**/*.test.*",
    "**/*.spec.*",
    "**/*Test.*",
    "**/*Tests.*",
    "**/*.Tests/**",
    "**/*.Test/**",
]
DEFAULT_TEST_MARKERS = [r"^\s*#\[cfg\(test\)\]"]
HUNK_HEADER = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
OUTPUT_TAIL_LINES = 30


class SetupError(Exception):
    pass


@dataclasses.dataclass
class Hunk:
    lines: list[str]
    new_start: int
    new_count: int

    def added(self) -> list[str]:
        return [line[1:] for line in self.lines[1:] if line.startswith("+")]

    def removes(self) -> bool:
        return any(line.startswith("-") for line in self.lines[1:])


@dataclasses.dataclass
class FileDiff:
    path: str
    header: list[str]
    hunks: list[Hunk]
    deleted: bool


def glob_to_regex(glob: str) -> re.Pattern[str]:
    out = []
    i = 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif glob.startswith("**", i):
            out.append(".*")
            i += 2
        elif glob[i] == "*":
            out.append("[^/]*")
            i += 1
        elif glob[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(glob[i]))
            i += 1
    return re.compile("".join(out) + r"\Z")


def git(root: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    result = subprocess.run(["git", *args], cwd=root, capture_output=True)
    if result.returncode != 0:
        raise SetupError(f"git {' '.join(args)} failed:\n{result.stderr.decode(errors='replace').strip()}")
    return result


def parse_diff(text: str) -> list[FileDiff]:
    files: list[FileDiff] = []
    current: FileDiff | None = None
    for line in text.splitlines(keepends=True):
        if line.startswith("diff --git "):
            current = FileDiff(path="", header=[line], hunks=[], deleted=False)
            files.append(current)
            continue
        if current is None:
            continue
        header = HUNK_HEADER.match(line)
        if header:
            new_count = 1 if header.group(4) is None else int(header.group(4))
            current.hunks.append(Hunk(lines=[line], new_start=int(header.group(3)), new_count=new_count))
        elif current.hunks:
            current.hunks[-1].lines.append(line)
        else:
            current.header.append(line)
            if line.startswith("+++ b/"):
                current.path = line[6:].rstrip("\n")
            elif line.startswith("--- a/") and not current.path:
                current.path = line[6:].rstrip("\n")
            elif line.startswith("+++ /dev/null"):
                current.deleted = True
            elif line.startswith("rename to "):
                current.path = line[10:].rstrip("\n")
    for f in files:
        if not f.path:
            parts = f.header[0].rstrip("\n").split(" b/", 1)
            f.path = parts[1] if len(parts) == 2 else f.header[0]
    return files


def first_marker_line(path: Path, markers: list[re.Pattern[str]]) -> int | None:
    try:
        text = path.read_text(errors="replace")
    except (FileNotFoundError, IsADirectoryError):
        return None
    for number, line in enumerate(text.splitlines(), start=1):
        if any(m.search(line) for m in markers):
            return number
    return None


def hunk_is_test(hunk: Hunk, marker: int | None, path: str) -> bool:
    if marker is None:
        return False
    if hunk.new_count == 0:
        return hunk.new_start >= marker
    last = hunk.new_start + hunk.new_count - 1
    if hunk.new_start >= marker:
        return True
    if last < marker:
        return False
    before = hunk.added()[: marker - hunk.new_start]
    if not hunk.removes() and all(not line.strip() for line in before):
        return True
    raise SetupError(
        f"{path}:{hunk.new_start}: one change holds both code and test lines, around the test "
        f"marker at line {marker}. Separate the code change from the tests with an unchanged "
        f"line, or pass --test-path {path} if the whole file is test code."
    )


def tail(output: str) -> str:
    lines = output.rstrip().splitlines()
    return "\n".join(lines[-OUTPUT_TAIL_LINES:])


def run_cmd(cmd: str, cwd: Path) -> tuple[int, str]:
    result = subprocess.run(cmd, shell=True, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return result.returncode, result.stdout.decode(errors="replace")


def parse_args() -> argparse.Namespace:
    doc = (__doc__ or "").format(
        test_paths=" ".join(DEFAULT_TEST_PATHS),
        test_markers=" ".join(DEFAULT_TEST_MARKERS),
    )
    parser = argparse.ArgumentParser(description=doc, formatter_class=argparse.RawDescriptionHelpFormatter, usage=argparse.SUPPRESS)
    parser.add_argument("--cmd", required=True)
    parser.add_argument("--base", default="HEAD")
    parser.add_argument("--red-pattern")
    parser.add_argument("--test-path", action="append")
    parser.add_argument("--test-marker", action="append")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


class Plan:
    def __init__(self, root: Path, base: str, test_paths: list[re.Pattern[str]], markers: list[re.Pattern[str]]):
        self.root = root
        self.fix_patch: list[str] = []
        self.fix_files: list[str] = []
        self.test_files: list[str] = []
        self.untracked_fix: list[str] = []
        self.untracked_test: list[str] = []
        self.adds_test_lines = False

        def is_test_path(path: str) -> bool:
            return any(p.match(path) for p in test_paths)

        diff = git(root, "diff", "--no-color", "--no-ext-diff", "--binary", "-U0", base, "--").stdout.decode(errors="replace")
        for f in parse_diff(diff):
            if is_test_path(f.path):
                self.test_files.append(f.path)
                self.note_test_lines(f.hunks)
                continue
            if not f.hunks:
                self.fix_patch += f.header
                self.fix_files.append(f.path)
                continue
            marker = None if f.deleted else first_marker_line(root / f.path, markers)
            fix_hunks = [h for h in f.hunks if not hunk_is_test(h, marker, f.path)]
            test_hunks = [h for h in f.hunks if h not in fix_hunks]
            if test_hunks:
                self.test_files.append(f.path)
                self.note_test_lines(test_hunks)
            if fix_hunks:
                self.fix_patch += f.header
                for h in fix_hunks:
                    self.fix_patch += h.lines
                self.fix_files.append(f.path)

        untracked = git(root, "ls-files", "--others", "--exclude-standard", "-z").stdout.decode(errors="replace")
        for path in filter(None, untracked.split("\0")):
            if is_test_path(path):
                self.untracked_test.append(path)
                self.adds_test_lines = True
            elif first_marker_line(root / path, markers) is not None:
                raise SetupError(
                    f"{path} is a new file that holds both code and tests. Without the fix the "
                    f"file does not exist, so its tests cannot run. Put the regression test in a "
                    f"file that exists at the base, or pass --test-path {path} if the whole file is test code."
                )
            else:
                self.untracked_fix.append(path)

    def note_test_lines(self, hunks: list[Hunk]) -> None:
        if any(line.strip() for h in hunks for line in h.added()):
            self.adds_test_lines = True

    def has_fix(self) -> bool:
        return bool(self.fix_patch or self.untracked_fix)

    def has_tests(self) -> bool:
        return self.adds_test_lines

    def describe(self) -> str:
        lines = ["Fix (reversed for the failing run):"]
        lines += [f"  {p}" for p in self.fix_files] + [f"  {p} (new file)" for p in self.untracked_fix]
        lines.append("Test code (kept in both runs):")
        lines += [f"  {p}" for p in self.test_files] + [f"  {p} (new file)" for p in self.untracked_test]
        return "\n".join(lines)


class Workspace:
    """Reverses the fix in the working tree and restores it."""

    def __init__(self, plan: Plan, base: str):
        self.plan = plan
        self.base = base
        git_dir = Path(git(plan.root, "rev-parse", "--absolute-git-dir").stdout.decode().strip())
        self.store = git_dir / "regression-proof"
        if self.store.exists():
            raise SetupError(
                f"{self.store} exists, so an earlier run did not finish its restore. Compare "
                f"{self.store / 'backup.patch'} with `git diff --binary {base}`, move back the "
                f"files under {self.store / 'untracked'}, then delete {self.store}."
            )
        self.store.mkdir()
        self.patch_file = self.store / "fix.patch"
        self.patch_file.write_text("".join(plan.fix_patch))
        self.backup = git(plan.root, "diff", "--no-color", "--no-ext-diff", "--binary", base, "--").stdout
        (self.store / "backup.patch").write_bytes(self.backup)
        self.reversed = False
        self.moved: list[str] = []

    def apply(self, *flags: str) -> None:
        if self.plan.fix_patch:
            git(self.plan.root, "apply", "--unidiff-zero", "--whitespace=nowarn", *flags, str(self.patch_file))

    def reverse_fix(self) -> None:
        self.apply("-R")
        self.reversed = True
        for path in self.plan.untracked_fix:
            target = self.store / "untracked" / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(self.plan.root / path, target)
            self.moved.append(path)

    def restore(self) -> None:
        for path in list(self.moved):
            source = self.plan.root / path
            source.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(self.store / "untracked" / path, source)
            self.moved.remove(path)
        if self.reversed:
            self.apply()
            self.reversed = False
        now = git(self.plan.root, "diff", "--no-color", "--no-ext-diff", "--binary", self.base, "--").stdout
        if now != self.backup:
            raise SetupError(
                f"The working tree differs from its state before the run. Compare it with "
                f"{self.store / 'backup.patch'} (the diff from {self.base} before the run)."
            )
        shutil.rmtree(self.store)


def main() -> int:
    args = parse_args()
    invoked_from = Path.cwd()
    try:
        root = Path(git(invoked_from, "rev-parse", "--show-toplevel").stdout.decode().strip())
        git(root, "rev-parse", "--verify", "--quiet", f"{args.base}^{{commit}}")
        test_paths = [glob_to_regex(g) for g in (args.test_path or DEFAULT_TEST_PATHS)]
        markers = [re.compile(m) for m in (args.test_marker or DEFAULT_TEST_MARKERS)]
        plan = Plan(root, args.base, test_paths, markers)
    except SetupError as e:
        print(f"regression-proof: {e}", file=sys.stderr)
        return 2
    except re.error as e:
        print(f"regression-proof: invalid --test-marker regex: {e}", file=sys.stderr)
        return 2

    if not plan.has_tests():
        print(f"NOT PROVEN: no test code was added since {args.base}. Add a test that reproduces the bug.")
        return 1
    if not plan.has_fix():
        print(
            f"regression-proof: every change since {args.base} is test code, so there is no fix to "
            f"reverse. Pass --base with the commit before the fix.",
            file=sys.stderr,
        )
        return 2
    print(plan.describe())
    if args.dry_run:
        return 0

    try:
        workspace = Workspace(plan, args.base)
    except SetupError as e:
        print(f"regression-proof: {e}", file=sys.stderr)
        return 2
    red: tuple[int, str] | None = None
    restored = False
    try:
        workspace.reverse_fix()
        red = run_cmd(args.cmd, invoked_from)
    except SetupError as e:
        print(f"regression-proof: the fix does not reverse cleanly: {e}", file=sys.stderr)
    finally:
        try:
            workspace.restore()
            restored = True
        except SetupError as e:
            print(f"regression-proof: restore failed: {e}", file=sys.stderr)
    if red is None or not restored:
        return 2
    red_code, red_output = red

    print(f"\n--- without the fix: exit {red_code} ---\n{tail(red_output)}")
    if red_code == 0:
        print(
            f"\nNOT PROVEN: `{args.cmd}` passes without the fix, so no test reproduces the bug. "
            f"Change the test so that it fails on the code at {args.base}."
        )
        return 1
    if args.red_pattern and not re.search(args.red_pattern, red_output):
        print(
            f"\nNOT PROVEN: `{args.cmd}` fails without the fix, but its output does not match "
            f"--red-pattern {args.red_pattern!r}. The failure can be a build error, not the test. "
            f"Make the test compile against the code at {args.base}, for example through the old public API."
        )
        return 1

    green_code, green_output = run_cmd(args.cmd, invoked_from)
    print(f"\n--- with the fix: exit {green_code} ---\n{tail(green_output)}")
    if green_code != 0:
        print(f"\nNOT PROVEN: `{args.cmd}` fails with the fix. Make the suite pass with the fix in place.")
        return 1
    print(f"\nPROVEN: `{args.cmd}` fails without the fix and passes with it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
