# Test runners

Use the project's own command first. Use this table to scope a run, to run one test, and to see that no test ran.

An exit code of 0 does not prove that a test ran. Read the count.

| Runner | Changed code only | One test, alone | List or verbose output | When no test matches |
| --- | --- | --- | --- | --- |
| cargo | `cargo test -p <crate>` | `cargo test -p <crate> <path::name> -- --exact` | `cargo test -- --list` | **Exit 0.** `running 0 tests` for each test binary. Add the counts of all binaries. |
| go | `go test ./<pkg>/...` | `go test -count=1 -run '^<Name>$' ./<pkg>` | `go test -v` | **Exit 0.** `[no tests to run]` or `[no test files]`. |
| dotnet (VSTest) | `dotnet test <test project>` | `dotnet test <test project> --filter "FullyQualifiedName=<name>"` | `dotnet test --list-tests` | **Exit 0.** `No test matches the given testcase filter`. Append `-- RunConfiguration.TreatNoTestsAsError=true` to get exit 1. |
| vitest | `vitest run --changed <base>` | `vitest run <file> -t "<name>"` | `--reporter=verbose` | **Exit 0** with `-t`: all tests are `skipped`. **Exit 0** with `related`: `No affected test files found`. Exit 1 with an unknown file. |
| jest | `jest --changedSince=<base>` | `jest <file> -t "<name>"` | `--verbose` | **Exit 0** with `-t`: all tests are `skipped`. **Exit 0** with `--passWithNoTests`. Exit 1 with an unknown file. |
| node --test | `node --test <files>` | `node --test --test-name-pattern "<name>" <file>` | `--test-reporter=spec` | **Exit 0.** With a name pattern, it can print `pass 1` because it counts the file as a test. Look for the test name in the output. |
| bun | `bun test <files>` | `bun test <file> -t "<name>"` | The default output | Exit 1. `matched 0 tests`. |
| pytest | `pytest <files or directories>` | `pytest "<file>::<name>"` | `-v`, or `--collect-only -q` | Exit 5, or exit 4 for an unknown file. |
| unittest | `python3 -m unittest <module>` | `python3 -m unittest <module>.<Class>.<name>` | `-v` | Exit 5. `NO TESTS RAN`. |

Notes:

- `go test` caches a pass. Use `-count=1` for one real run, or `-count=3` for three.
- `cargo test` stops at the first test binary that fails. Add `--no-fail-fast` for the full list of failures.
- `vitest` without `run` watches the files and does not exit. Some `npm test` scripts do the same. Set `CI=1`.
- A pipe hides the exit code of the runner. Use `set -o pipefail`, or write the output to a file and read the file.
- In a workspace or a monorepo, a command at the root can skip packages. Check that the output names the changed package.
- Ignored and skipped tests are not passes. Report their number.
