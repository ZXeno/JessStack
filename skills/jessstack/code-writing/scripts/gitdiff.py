"""Parse git diffs and tell test code from product code. Shared by the scripts in this directory."""

import dataclasses
import re
import subprocess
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


class SetupError(Exception):
    pass


@dataclasses.dataclass
class Hunk:
    lines: list[str]
    old_start: int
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
    old_path: str | None = None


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
            current.hunks.append(
                Hunk(lines=[line], old_start=int(header.group(1)), new_start=int(header.group(3)), new_count=new_count)
            )
        elif current.hunks:
            current.hunks[-1].lines.append(line)
        else:
            current.header.append(line)
            if line.startswith("+++ b/"):
                current.path = line[6:].rstrip("\t\n")
            elif line.startswith("--- a/"):
                current.old_path = line[6:].rstrip("\t\n")
                current.path = current.path or current.old_path
            elif line.startswith("+++ /dev/null"):
                current.deleted = True
            elif line.startswith("rename from "):
                current.old_path = line[12:].rstrip("\t\n")
            elif line.startswith("rename to "):
                current.path = line[10:].rstrip("\t\n")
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
    return marker_line_in(text, markers)


def marker_line_in(text: str, markers: list[re.Pattern[str]]) -> int | None:
    for number, line in enumerate(text.splitlines(), start=1):
        if any(m.search(line) for m in markers):
            return number
    return None
