"""Run: python3 -m unittest discover -s tests/code-writing"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "skills/jessstack/code-writing/scripts"


class ScriptTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name)
        self.git("init", "-q", "-b", "main")

    def git(self, *args: str) -> None:
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false"]
        subprocess.run(["git", *identity, *args], cwd=self.repo, check=True, capture_output=True)

    def write(self, files: dict[str, str]) -> None:
        for name, text in files.items():
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)

    def commit(self, files: dict[str, str]) -> None:
        self.write(files)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")

    def run_script(self, name: str, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, SCRIPTS / name, *args], cwd=self.repo, capture_output=True, text=True)


class TestDiffTest(ScriptTestCase):
    def signals(self, before: dict[str, str], after: dict[str, str]) -> set[str]:
        self.commit(before)
        self.write(after)
        result = self.run_script("test-diff.py", "--base", "HEAD")
        self.assertIn(result.returncode, (0, 1), result.stderr)
        self.output = result.stdout
        found = {line.split(":")[0] for line in result.stdout.splitlines() if line[:1].islower()}
        self.assertEqual(result.returncode, 1 if found or "Not scanned" in result.stdout else 0)
        return found

    def test_each_weakening_gives_its_signal(self) -> None:
        cases = [
            ("a.test.ts", 'it("adds", () => {\n  expect(f()).toBe(3);\n});\n', 'it("adds", () => {\n  expect(f()).toBeDefined();\n});\n', "changed-assertion"),
            ("a.test.ts", 'it("adds", () => {\n  f();\n  expect(f()).toBe(3);\n});\n', 'it("adds", () => {\n  f();\n});\n', "removed-assertion"),
            ("a.test.ts", 'it("adds", () => {});\n', 'it.skip("adds", () => {});\n', "added-skip"),
            ("a.test.ts", 'it("adds", () => {});\nit("subtracts", () => {});\n', 'it("adds", () => {});\n', "removed-test"),
            ("tests/a.rs", "#[test]\nfn adds() {}\n", "#[test]\n#[ignore]\nfn adds() {}\n", "added-skip"),
            ("tests/a.rs", "#[test]\nfn adds() {}\n#[test]\nfn subs() {}\n", "#[test]\nfn adds() {}\n", "removed-test"),
            ("test_a.py", "def test_a():\n    pass\n", "@pytest.mark.xfail\ndef test_a():\n    pass\n", "added-skip"),
            ("A.Tests/ATests.cs", "[Fact]\npublic void Adds() {}\n", '[Fact(Skip = "later")]\npublic void Adds() {}\n', "added-skip"),
            ("A.Tests/ATests.cs", "[Theory]\n[InlineData(1)]\n[InlineData(0)]\npublic void Adds(int x) {}\n", "[Theory]\n[InlineData(1)]\npublic void Adds(int x) {}\n", "removed-case"),
            ("a_test.go", "func TestA(t *testing.T) {\n}\n", "func TestA(t *testing.T) {\n\tt.Skip()\n}\n", "added-skip"),
            ("src/a.ts", "let x: Order = f();\n", "let x: any = f();\n", "widened-type"),
            ("src/a.ts", "type A = { id: string };\n", "type A = { id?: string };\n", "widened-type"),
            ("src/a.py", "def f(x: int) -> str:\n", "def f(x: int) -> str | None:\n", "widened-type"),
            ("src/A.cs", "public string Name { get; }\n", "public string? Name { get; }\n", "widened-type"),
            ("src/a.rs", "pub id: u32,\n", "pub id: Option<u32>,\n", "widened-type"),
            ("src/a.rs", "ensure!(n > 0);\nrun();\n", "run();\n", "removed-guard"),
            ("src/a.py", "if n < 0:\n    raise ValueError(n)\n", "if n < 0:\n    return 0\n", "removed-guard"),
            ("src/a.ts", "run();\n", "// @ts-ignore\nrun();\n", "added-suppression"),
            ("src/a.ts", "run();\n", 'if (process.env.NODE_ENV === "test") return;\nrun();\n', "test-aware-code"),
            ("vitest.config.ts", "lines: 90, // coverage\n", "lines: 40, // coverage\n", "test-config"),
            (".github/workflows/ci.yml", "run: x\n", "run: x\ncontinue-on-error: true\n", "test-config"),
            ("src/__snapshots__/a.snap", "a\n", "b\n", "changed-snapshot"),
        ]  # fmt: skip
        for path, before, after, signal in cases:
            with self.subTest(path=path, signal=signal, after=after):
                self.setUp()
                self.assertEqual(self.signals({path: before}, {path: after}), {signal})

    def test_correct_changes_give_no_signal(self) -> None:
        test_a = 'it("a", () => {\n  expect(f()).toBe(1);\n});\n'
        test_b = 'it("b", () => {\n  expect(g()).toBe(2);\n});\n'
        cases = [
            ("new test", {"a.test.ts": test_a}, {"a.test.ts": test_a + test_b}),
            ("test moved to a new file", {"a.test.ts": test_a + test_b}, {"a.test.ts": test_a, "b.test.ts": test_b}),
            ("indented test", {"a.test.ts": test_a}, {"a.test.ts": 'describe("x", () => {\n  ' + test_a.replace("\n", "\n  ") + "\n});\n"}),
            ("new guard", {"a.py": "x = 1\n"}, {"a.py": "x = 1\nif x < 0:\n    raise ValueError(x)\n"}),
            ("new optional field", {"a.ts": "type A = {\n};\n"}, {"a.ts": "type A = {\n  id?: string;\n};\n"}),
            ("dependency bump", {"package.json": '{\n"zod": "1"\n}\n'}, {"package.json": '{\n"zod": "2"\n}\n'}),
            ("comment that names a guard", {"a.py": "# raise an error for any id\nx = 1\n"}, {"a.py": "x = 1\n"}),
            ("comment with the word any", {"a.ts": "f();\n"}, {"a.ts": "// note: any order works\nf();\n"}),
            ("nullable local", {"a.cs": "var a = F();\n"}, {"a.cs": "Order? a = F();\n"}),
            ("passed-through error", {"a.go": "\treturn nil, err\n"}, {"a.go": "\treturn err\n"}),
            ("new snapshot", {"a.ts": "x\n"}, {"__snapshots__/a.snap": "a\n"}),
        ]  # fmt: skip
        for name, before, after in cases:
            with self.subTest(name):
                self.setUp()
                self.assertEqual(self.signals(before, after), set(), self.output)

    def test_inline_rust_tests_are_test_code(self) -> None:
        before = "fn f() {}\n\n#[cfg(test)]\nmod tests {\n    #[test]\n    fn a() {\n        assert_eq!(f(), 1);\n    }\n}\n"
        after = before.replace("assert_eq!(f(), 1);", "f();")
        self.assertEqual(self.signals({"src/a.rs": before}, {"src/a.rs": after}), {"removed-assertion"})
        self.assertIn("src/a.rs:7 (base)", self.output)

    def test_renamed_test_with_a_weaker_assertion_shows_both_edits(self) -> None:
        before = "def test_total():\n    assert total() == 3\n"
        after = "def test_total_runs():\n    assert total()\n"
        self.assertEqual(self.signals({"test_a.py": before}, {"test_a.py": after}), {"removed-test", "changed-assertion"})
        self.assertIn("test_a.py:1 test_total_runs", self.output)

    def test_new_tests_are_listed_from_untracked_files(self) -> None:
        self.signals({"a.py": "x = 1\n"}, {"test_new.py": "\ndef test_x():\n    assert x\n"})
        self.assertIn("New tests: 1\n  test_new.py:2 test_x", self.output)

    def test_one_edit_to_two_assertions_is_one_signal(self) -> None:
        before = "def test_a():\n    assert f() == 1\n    assert g() == 2\n"
        after = "def test_a():\n    assert f()\n    assert g()\n"
        self.signals({"test_a.py": before}, {"test_a.py": after})
        self.assertIn("Signals: 1\n", self.output)

    def test_moved_submodule_is_ignored(self) -> None:
        self.commit({"a.py": "x\n"})
        commits = ["1" * 40, "2" * 40]
        self.git("update-index", "--add", "--cacheinfo", f"160000,{commits[0]},lib")
        self.git("commit", "-q", "-m", "add submodule")
        self.git("update-index", "--cacheinfo", f"160000,{commits[1]},lib")
        self.git("commit", "-q", "-m", "move submodule")
        result = self.run_script("test-diff.py", "--base", "HEAD~1")
        self.assertEqual((result.returncode, result.stderr), (0, ""))

    def test_unknown_language_is_reported_as_not_scanned(self) -> None:
        self.signals({"a.py": "x\n"}, {"spec/a_spec.rb": "it 'works' do\nend\n"})
        self.assertIn("Not scanned, read these diffs yourself:\n  spec/a_spec.rb", self.output)

    def test_default_base_is_the_merge_base_with_main(self) -> None:
        self.commit({"test_a.py": "def test_a():\n    assert f() == 1\n"})
        self.git("checkout", "-q", "-b", "work")
        self.commit({"test_a.py": "def test_a():\n    assert f()\n"})
        self.assertIn("changed-assertion", self.run_script("test-diff.py").stdout)

    def test_unknown_base_is_a_setup_error(self) -> None:
        self.commit({"a.py": "x\n"})
        self.assertEqual(self.run_script("test-diff.py", "--base", "nope").returncode, 2)


class RegressionProofTest(ScriptTestCase):
    BUG = "def f(n):\n    return n + 1\n"
    FIX = "def f(n):\n    return n\n"
    COMMAND = f'"{sys.executable}" -B -m unittest test_f'

    def prove(self, test_line: str) -> subprocess.CompletedProcess[str]:
        self.commit({"f.py": self.BUG})
        test = f"import unittest\nfrom f import f\nclass T(unittest.TestCase):\n    def test_f(self):\n        {test_line}\n"
        self.write({"f.py": self.FIX, "test_f.py": test, "new file.txt": "kept\n"})
        result = self.run_script("regression-proof.py", "--cmd", self.COMMAND, "--red-pattern", "FAILED")
        self.assertEqual((self.repo / "f.py").read_text(), self.FIX)
        self.assertEqual((self.repo / "new file.txt").read_text(), "kept\n")
        return result

    def test_proves_a_test_that_fails_without_the_fix(self) -> None:
        result = self.prove("self.assertEqual(f(1), 1)")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_rejects_a_test_that_passes_without_the_fix(self) -> None:
        result = self.prove("self.assertTrue(f(1))")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
