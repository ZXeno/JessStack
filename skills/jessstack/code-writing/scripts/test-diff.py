#!/usr/bin/env python3
"""List what a change did to the tests, the types, and the contracts.

Usage:
  test-diff.py [--base <ref>] [--test-path <glob> ...] [--test-marker <regex> ...]

Compares the working tree, with new files, to --base. Prints two lists:
  - New tests, with file and line. Check that the test run executed each one.
  - Signals: edits that can make a suite pass without a fix. A signal is a place to look,
    not a verdict. A correct change to a requirement also produces signals.

Signals:
{signals}

The script reads Rust, Python, JavaScript, TypeScript, Svelte, C#, Razor, and Go. It lists
each changed test file in another language as not scanned.

  --base         Default: the merge base of HEAD with main or master.
  --test-path    Glob for test files, relative to the repository root. Repeatable. Replaces
                 the defaults of regression-proof.py.
  --test-marker  Regex for the first line of inline test code. Repeatable. Replaces the
                 default of regression-proof.py.

Exit codes: 0 no signals, 1 signals or files not scanned, 2 usage or setup error.
"""

import argparse
import dataclasses
import re
import sys
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

from gitdiff import (
    DEFAULT_TEST_MARKERS,
    DEFAULT_TEST_PATHS,
    SetupError,
    git,
    glob_to_regex,
    marker_line_in,
    parse_diff,
)

SIGNALS = {
    "removed-test": "a test is gone or has a new name",
    "removed-case": "a row of a table test is gone",
    "removed-assertion": "an assertion is gone",
    "changed-assertion": "an assertion checks something else",
    "added-skip": "a test is skipped, focused, or expected to fail",
    "changed-snapshot": "a stored expected output changed",
    "added-suppression": "a lint, type, or coverage check is off",
    "widened-type": "a type accepts more than before",
    "removed-guard": "a validation, an error, or a constraint is gone or different",
    "test-aware-code": "product code acts differently under test",
    "test-config": "a setting of the tests, the coverage, the linter, or CI changed",
}

SCRIPT = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts", ".svelte"}
DOTNET = {".cs", ".razor"}
LANGUAGES = SCRIPT | DOTNET | {".rs", ".py", ".pyi", ".go"}

SNAPSHOT_PATHS = ["**/__snapshots__/**", "**/*.snap", "**/*.verified.*", "**/*.approved.*"]
CONFIG_PATHS = [
    "**/jest.config.*", "**/vitest.config.*", "**/vite.config.*", "**/playwright.config.*",
    "**/package.json", "**/tsconfig*.json", "**/.eslintrc*", "**/eslint.config.*", "**/biome.json",
    "**/pytest.ini", "**/tox.ini", "**/setup.cfg", "**/pyproject.toml", "**/.coveragerc", "**/ruff.toml",
    "**/Cargo.toml", "**/clippy.toml", "**/nextest.toml",
    "**/*.runsettings", "**/*.csproj", "**/Directory.Build.props", "**/.editorconfig",
    "**/Makefile", "**/justfile", ".github/workflows/**", ".gitea/workflows/**", ".forgejo/workflows/**",
    ".gitlab-ci.yml", "**/azure-pipelines*.yml",
]  # fmt: skip
CONFIG_LINE = re.compile(
    r"test|cover|threshold|exclude|ignore|lint|allow|deny|severity|nowarn|warn|strict|nullable"
    r"|continue-on-error|allow_failure|continueOnError|\|\|\s*true|retr(?:y|ies)|addopts|fail_under",
    re.IGNORECASE,
)

ASSERTION = re.compile(
    r"\b(?:debug_|prop_)?assert\w*\b|\bAssert\.|\bexpect\w*\s*[(.]|\.[Ss]hould\w*\b"
    r"|\bt\.(?:Error|Fatal)f?\(|\bpytest\.raises\b|\bshould_panic\b|\.(?:Verify|Received|DidNotReceive)\("
)
CASE = re.compile(r"\[(?:InlineData|TestCase|DataRow)\b|#\[(?:case|test_case)\b|\bpytest\.param\(")
SKIP = re.compile(
    r"\b(?:it|test|describe|suite|context)\.(?:\w+\.)*(?:skip|skipIf|runIf|only|todo|fails|failing|fixme)\b"
    r"|\b(?:xit|xtest|xdescribe|fit|fdescribe)\s*\("
    r"|#\[(?:ignore\b|cfg_attr\([^\]]*\bignore\b)"
    r"|\bmark\.(?:skip|skipif|xfail)\b|\bpytest\.(?:skip|xfail|importorskip)\(|\bunittest\.(?:skip|expectedFailure)|\bskipTest\("
    r"|\bSkip\s*=|\[(?:Ignore|Explicit)\b|\bAssert\.(?:Skip|Ignore|Inconclusive)|\bSkip\.If"
    r"|\bt\.Skip(?:f|Now)?\("
)
SUPPRESSION = re.compile(
    r"@ts-(?:ignore|expect-error|nocheck)|\b(?:eslint|biome|oxlint)-(?:disable|ignore)|\bsvelte-ignore\b"
    r"|#\s*(?:type:\s*ignore|noqa|pyright:|mypy:|pylint:\s*disable)"
    r"|#!?\[(?:allow|expect)\(|\bcfg_attr\([^\]]*\ballow\("
    r"|#pragma\s+warning\s+disable|\bSuppressMessage\b|#nullable\s+disable|//\s*nolint"
    r"|pragma:\s*no cover|\b(?:istanbul|c8|v8)\s+ignore|\bExcludeFromCodeCoverage\b|\bcoverage\(off\)"
)
UNCHECKED_TYPE = {
    "script": re.compile(r"(?::|\bas|<|\|)\s*any\b|\bas\s+unknown\s+as\b"),
    "python": re.compile(r"(?::|->|\[|,)\s*(?:typing\.)?Any\b|\bcast\("),
    "dotnet": re.compile(r"\bdynamic\b|\bnull!|\bdefault!"),
    "rust": re.compile(r"\bdyn\s+(?:std::any::)?Any\b|\btransmute\b"),
}
OPTIONAL_TYPE = {
    "script": re.compile(r"\w\?\s*:\s*[\w{\[(\"']|\|\s*(?:null|undefined|string)\b|\bPartial<|:\s*unknown\b"),
    "python": re.compile(r"\bOptional\[|\|\s*None\b|:\s*object\b"),
    "dotnet": re.compile(r"\b\w[\w<>\[\]]*\?\s+\w+\s*(?:[{;,)]|=\s*null\s*[,)])|\bobject\s+\w+\s*[{;,)]"),
    "go": re.compile(r"\binterface\{\}|\bany\b"),
    "rust": re.compile(r"\bOption<"),
}
GUARD = re.compile(
    r"\bthrow\b|\braise\b|\bErr\(|\b(?:bail|ensure|panic|unreachable|assert\w*|debug_assert\w*)!|\bassert\b"
    r"|\bThrowIf\w*\(|\bDebug\.Assert|\breturn\b.*\b(?:errors\.New|fmt\.Errorf)\b|\bpanic\("
    r"|\brequired\b|\[(?:Required|Range|StringLength|MinLength|MaxLength|RegularExpression)\b"
    r"|\.(?:refine|superRefine|strict|nonempty|NotEmpty|NotNull|GreaterThan\w*|LessThan\w*|IsRequired|HasMaxLength)\("
    r"|\bNOT NULL\b|\bCHECK\s*\(|\bUNIQUE\b"
)
SCRIPT_GUARD = re.compile(r"(?<!Math)\.(?:min|max|length|regex)\(")
TEST_AWARE = re.compile(
    r"NODE_ENV\W+(?:test|vitest)\b|\bVITEST\b|\bJEST_WORKER_ID\b|\bPYTEST_CURRENT_TEST\b"
    r"|[\"'](?:pytest|unittest)[\"']\s+in\s+sys\.modules|\bcfg!\(test\)|\bcfg\(not\(test\)\)"
    r"|\btesting\.Testing\(\)"
)

PY_TEST = re.compile(r"^\s*(?:async\s+)?def\s+(?P<name>test\w*)\s*\(", re.MULTILINE)
GO_TEST = re.compile(r"^func\s+(?P<name>(?:Test|Fuzz|Example)\w*)\s*\(", re.MULTILINE)
SCRIPT_TEST = re.compile(
    r"(?:^[ \t]*(?:it|test|specify|xit|xtest|fit)(?:\.\w+)*\s*\(|\)\s*\()\s*(?P<q>[\"'`])(?P<name>.+?)(?P=q)\s*,",
    re.MULTILINE,
)
RUST_ATTRIBUTE = re.compile(r"#\[(?:\w+::)*(?:test|rstest|test_case|quickcheck|wasm_bindgen_test)\b")
RUST_NAME = re.compile(r"\bfn\s+(\w+)")
DOTNET_ATTRIBUTE = re.compile(r"^\s*\[(?:\w+\(.*?\),\s*)*(?:Fact|Theory|Test|TestCase|TestMethod|DataTestMethod)\b")
DOTNET_NAME = re.compile(r"\b(?:void|Task|ValueTask)\s+(\w+)\s*(?:<[^>]*>)?\(")

TEXT_LIMIT = 160


@dataclasses.dataclass(frozen=True)
class Line:
    number: int
    text: str
    is_test: bool
    is_comment: bool


@dataclasses.dataclass
class Edit:
    removed: list[Line]
    added: list[Line]


@dataclasses.dataclass
class Change:
    path: str
    old_path: str
    old_text: str | None
    new_text: str | None
    edits: list[Edit]
    test_path: bool


@dataclasses.dataclass(frozen=True)
class NamedTest:
    name: str
    path: str
    line: int


def squash(text: str) -> str:
    return " ".join(text.split())


def shorten(text: str) -> str:
    text = squash(text)
    return text if len(text) <= TEXT_LIMIT else text[: TEXT_LIMIT - 3] + "..."


def language(path: str) -> str | None:
    suffix = Path(path).suffix
    if suffix in SCRIPT:
        return "script"
    if suffix in DOTNET:
        return "dotnet"
    return {".rs": "rust", ".py": "python", ".pyi": "python", ".go": "go"}.get(suffix)


def is_comment(text: str, kind: str | None) -> bool:
    return text.lstrip().startswith("#" if kind == "python" else ("//", "/*", "* ", "*/", "<!--"))


def is_guard(line: Line, kind: str) -> bool:
    return bool(GUARD.search(line.text) or (kind == "script" and SCRIPT_GUARD.search(line.text)))


def tests_after_attribute(text: str, attribute: re.Pattern[str], name: re.Pattern[str]) -> Iterator[tuple[str, int]]:
    pending = False
    for number, line in enumerate(text.splitlines(), start=1):
        pending = pending or bool(attribute.search(line))
        found = name.search(line) if pending else None
        if found:
            yield found.group(1), number
            pending = False


def find_tests(text: str | None, path: str) -> list[NamedTest]:
    if text is None:
        return []
    kind = language(path)
    if kind == "rust":
        pairs = tests_after_attribute(text, RUST_ATTRIBUTE, RUST_NAME)
    elif kind == "dotnet":
        pairs = tests_after_attribute(text, DOTNET_ATTRIBUTE, DOTNET_NAME)
    elif kind in ("python", "go", "script"):
        pattern = {"python": PY_TEST, "go": GO_TEST, "script": SCRIPT_TEST}[kind]
        pairs = ((m["name"], text.count("\n", 0, m.start("name")) + 1) for m in pattern.finditer(text))
    else:
        return []
    return [NamedTest(name, path, line) for name, line in pairs]


def read_changes(root: Path, base: str, test_paths: list[re.Pattern[str]], markers: list[re.Pattern[str]]) -> list[Change]:
    def is_test_path(path: str) -> bool:
        return any(p.match(path) for p in test_paths)

    def read_new(path: str) -> str | None:
        file = root / path
        return file.read_text(errors="replace") if file.is_file() else None

    def to_line(number: int, text: str, kind: str | None, is_test_file: bool, marker: int | None) -> Line:
        text = text.rstrip("\n")
        return Line(number, text, is_test_file or (marker is not None and number >= marker), is_comment(text, kind))

    changes = []
    diff = ["diff", "--no-color", "--no-ext-diff", "--ignore-submodules=all", "-M", "-U0", base, "--"]
    raw = git(root, "-c", "core.quotepath=off", *diff)
    for f in parse_diff(raw.stdout.decode(errors="replace")):
        old_path = f.old_path or f.path
        is_new = any(line.startswith("new file mode") for line in f.header)
        old_text = None if is_new else git(root, "show", f"{base}:{old_path}").stdout.decode(errors="replace")
        new_text = None if f.deleted else read_new(f.path)
        old_is_test, new_is_test = is_test_path(old_path), is_test_path(f.path)
        old_marker = marker_line_in(old_text or "", markers)
        new_marker = marker_line_in(new_text or "", markers)
        edits = [
            Edit(
                removed=[
                    to_line(n, text, language(old_path), old_is_test, old_marker)
                    for n, text in enumerate(
                        (line[1:] for line in hunk.lines[1:] if line.startswith("-")), start=hunk.old_start
                    )
                ],
                added=[
                    to_line(n, text, language(f.path), new_is_test, new_marker)
                    for n, text in enumerate(hunk.added(), start=hunk.new_start)
                ],
            )
            for hunk in f.hunks
        ]
        changes.append(Change(f.path, old_path, old_text, new_text, edits, new_is_test or old_is_test))

    untracked = git(root, "ls-files", "--others", "--exclude-standard", "-z").stdout.decode(errors="replace")
    for path in filter(None, untracked.split("\0")):
        text = read_new(path)
        if text is None:
            continue
        marker = marker_line_in(text, markers)
        is_test = is_test_path(path)
        added = [
            to_line(n, line, language(path), is_test, marker) for n, line in enumerate(text.splitlines(), start=1)
        ]
        changes.append(Change(path, path, None, text, [Edit([], added)], is_test))
    return changes


class Report:
    def __init__(self) -> None:
        self.signals: dict[str, list[str]] = {kind: [] for kind in SIGNALS}

    def add(self, kind: str, where: str, *details: str) -> None:
        self.signals[kind].append("\n".join([f"  {where}", *(f"    {d}" for d in details)]))


def scan_lines(change: Change, report: Report, lost_tests: set[NamedTest], added_anywhere: Counter[str]) -> None:
    kind = language(change.path)
    if kind is None:
        return
    base_tests = find_tests(change.old_text, change.old_path)

    def in_lost_test(line: Line) -> bool:
        before = [t for t in base_tests if t.line <= line.number]
        return bool(before) and before[-1] in lost_tests

    def is_gone(line: Line) -> bool:
        key = squash(line.text)
        if added_anywhere[key] > 0:
            added_anywhere[key] -= 1
            return False
        return True

    def show(sign: str, path: str, lines: list[Line]) -> list[str]:
        return [f"{sign} {path}:{line.number} {shorten(line.text)}" for line in lines]

    for edit in change.edits:
        removed = [line for line in edit.removed if not line.is_comment]
        added = [line for line in edit.added if not line.is_comment]

        def report_edit(signal: str, before: list[Line], after: list[Line]) -> None:
            first = f"{change.path}:{after[0].number}" if after else f"{change.old_path}:{before[0].number} (base)"
            report.add(signal, first, *show("-", change.old_path, before), *show("+", change.path, after))

        lost_checks = [r for r in removed if r.is_test and ASSERTION.search(r.text) and is_gone(r)]
        new_checks = [a for a in added if a.is_test and ASSERTION.search(a.text)]
        if lost_checks and new_checks:
            report_edit("changed-assertion", lost_checks, new_checks)
        elif unexplained := [r for r in lost_checks if not in_lost_test(r)]:
            report_edit("removed-assertion", unexplained, [])
        if lost_cases := [r for r in removed if r.is_test and CASE.search(r.text) and is_gone(r)]:
            report_edit("removed-case", lost_cases, [])
        if lost_guards := [r for r in removed if not r.is_test and is_guard(r, kind) and is_gone(r)]:
            report_edit("removed-guard", lost_guards, [a for a in added if not a.is_test and is_guard(a, kind)])

        old_product = [r for r in removed if not r.is_test]
        new_product = [a for a in added if not a.is_test]
        unchecked, optional = UNCHECKED_TYPE.get(kind), OPTIONAL_TYPE[kind]
        now_optional = [a for a in new_product if optional.search(a.text)]
        was_optional = sum(len(optional.findall(r.text)) for r in old_product)
        is_wider = old_product and sum(len(optional.findall(a.text)) for a in now_optional) > was_optional
        wider = [a for a in new_product if (unchecked and unchecked.search(a.text)) or (is_wider and a in now_optional)]
        if wider:
            report_edit("widened-type", old_product, wider)

        if skips := [a for a in added if a.is_test and SKIP.search(a.text)]:
            report_edit("added-skip", [], skips)
        if suppressions := [a for a in edit.added if SUPPRESSION.search(a.text)]:
            report_edit("added-suppression", [], suppressions)
        if test_aware := [a for a in new_product if TEST_AWARE.search(a.text)]:
            report_edit("test-aware-code", [], test_aware)


def scan(changes: list[Change]) -> tuple[Report, list[NamedTest], list[str]]:
    report = Report()
    old_tests = [t for c in changes for t in find_tests(c.old_text, c.old_path)]
    new_tests = [t for c in changes for t in find_tests(c.new_text, c.path)]
    surplus = Counter(t.name for t in old_tests) - Counter(t.name for t in new_tests)
    lost = []
    for test in reversed(old_tests):
        if surplus[test.name] > 0:
            surplus[test.name] -= 1
            lost.append(test)
    for test in reversed(lost):
        report.add("removed-test", f"{test.path}:{test.line} (base)", test.name)
    growth = Counter(t.name for t in new_tests) - Counter(t.name for t in old_tests)
    fresh = []
    for test in new_tests:
        if growth[test.name] > 0:
            growth[test.name] -= 1
            fresh.append(test)

    snapshots = [glob_to_regex(g) for g in SNAPSHOT_PATHS]
    configs = [glob_to_regex(g) for g in CONFIG_PATHS]
    added_anywhere = Counter(squash(a.text) for c in changes for e in c.edits for a in e.added)
    unscanned = []
    for change in changes:
        if any(p.match(change.path) for p in snapshots):
            if change.old_text is not None:
                removed = sum(len(e.removed) for e in change.edits)
                added = sum(len(e.added) for e in change.edits)
                report.add("changed-snapshot", change.path, f"{removed} lines removed, {added} lines added")
            continue
        if any(p.match(change.path) for p in configs):
            for edit in change.edits:
                hits = [f"- {shorten(r.text)}" for r in edit.removed if CONFIG_LINE.search(r.text)]
                hits += [f"+ {shorten(a.text)}" for a in edit.added if CONFIG_LINE.search(a.text)]
                if hits:
                    first = edit.added[0].number if edit.added else edit.removed[0].number
                    report.add("test-config", f"{change.path}:{first}", *hits)
        if change.test_path and Path(change.path).suffix not in LANGUAGES:
            unscanned.append(change.path)
        scan_lines(change, report, set(lost), added_anywhere)
    return report, fresh, unscanned


def default_base(root: Path) -> str:
    for branch in ("main", "master"):
        try:
            return git(root, "merge-base", "HEAD", branch).stdout.decode().strip()
        except SetupError:
            continue
    raise SetupError("the repository has no main or master branch. Pass --base with the commit before the change.")


def parse_args() -> argparse.Namespace:
    width = max(map(len, SIGNALS))
    doc = (__doc__ or "").format(signals="\n".join(f"  {k:<{width}}  {v}" for k, v in SIGNALS.items()))
    parser = argparse.ArgumentParser(description=doc, formatter_class=argparse.RawDescriptionHelpFormatter, usage=argparse.SUPPRESS)
    parser.add_argument("--base")
    parser.add_argument("--test-path", action="append")
    parser.add_argument("--test-marker", action="append")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        root = Path(git(Path.cwd(), "rev-parse", "--show-toplevel").stdout.decode().strip())
        base = args.base or default_base(root)
        git(root, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}")
        test_paths = [glob_to_regex(g) for g in (args.test_path or DEFAULT_TEST_PATHS)]
        markers = [re.compile(m) for m in (args.test_marker or DEFAULT_TEST_MARKERS)]
        report, fresh, unscanned = scan(read_changes(root, base, test_paths, markers))
    except SetupError as e:
        print(f"test-diff: {e}", file=sys.stderr)
        return 2
    except re.error as e:
        print(f"test-diff: invalid --test-marker regex: {e}", file=sys.stderr)
        return 2

    print(f"Base: {base}")
    print(f"\nNew tests: {len(fresh)}")
    for test in fresh:
        print(f"  {test.path}:{test.line} {test.name}")
    total = sum(map(len, report.signals.values()))
    print(f"\nSignals: {total}")
    for kind, entries in report.signals.items():
        if entries:
            print(f"\n{kind}: {SIGNALS[kind]} ({len(entries)})")
            print("\n".join(entries))
    if unscanned:
        print("\nNot scanned, read these diffs yourself:")
        print("\n".join(f"  {path}" for path in unscanned))
    return 1 if total or unscanned else 0


if __name__ == "__main__":
    sys.exit(main())
