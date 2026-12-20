# Writing tests

Use this file when you write, expand, or review tests in any language. It holds the rules that apply to every language. For the idioms of a language, follow the project's existing tests and the language's test skill, if one is loaded.

Contents:

- What a test is for
- Workflow
- Test behavior, not implementation
- Scenario checklist
- Writing the tests
- Regression tests
- Tests that prevent bugs
- Organization
- Pitfalls
- Before you finish

## What a test is for

A test suite has two jobs: state what the code must do, and fail when the code stops doing it. A test that restates the current implementation does neither job. It passes while the code stays the same, and it says nothing about whether the code is correct.

Test the contract: what a function promises its callers. Do not test the implementation: how the function does it today. A test that needs a rewrite after a pure refactor (same inputs, same outputs, new internals) tests the wrong thing.

Write tests as part of the design. Before or while you write a function, ask two questions: "What must stay true for any implementation?" and "What is the worst input a caller can give this?" Tests from those questions catch bugs that you have not found yet.

## Workflow

1. Read the code under test. For each function or type, find the contract: the parameters and their valid ranges, each return value and error, the documented invariants, and the undocumented ones (for example, "always returns a sorted list").
2. List the scenarios from the checklist below as short bullets before you write a test. The list costs little and finds gaps that are hard to see once you write assertions.
3. Decide where the tests go. See "Organization".
4. Write the tests in groups: typical input, invalid and missing input, boundaries, error paths, regressions.
5. For each bug that the work fixes, add a regression test and prove it. See "Regression tests".
6. Check the tests against "Pitfalls" and "Before you finish".

## Test behavior, not implementation

Assert on what a caller can observe: return values, errors, changes to arguments passed by reference, and side effects such as a file written or a message sent. Do not assert on private fields, calls to private helpers, or the text of a debug representation.

```
// Brittle: tied to the internal layout. Fails after any refactor of the fields.
assert debugString(cache) == "Cache { entries: [(a, 1)], capacity: 10 }"

// Tests the contract. Survives a refactor of the internals.
assert cache.get("a") == 1
```

To check a test, ask: if you rewrote the internals (a new algorithm, a new data structure) and kept the contract, does this test still pass and still make sense? If not, it tests the implementation.

A private helper with real logic and its own edge cases can have its own tests. Keep them to the helper's contract. Do not reach into a public type's internals to check the helper through it.

## Scenario checklist

For each function under test, decide on each item. Not every item applies. Skip an item by decision, not by omission.

- **Typical input.** More than one representative case.
- **Invalid input.** Wrong shape, malformed data, a value that breaks a documented precondition, bytes that are not valid text where bytes become text.
- **Missing input.** Null or none, an empty string, an empty collection, a default value, an optional field left out.
- **Boundaries.** `0`, `1`, `-1`, the minimum and maximum of the numeric type, one past the end, empty against one element against many, both edges of each range.
- **Hostile input.** Very large input, duplicates, data out of order, deep nesting, Unicode edge cases (multi-byte and combining characters, an empty string against a whitespace-only string, right-to-left text in user-facing strings).
- **Each error path.** Each error type or variant, and each "not found" result, needs a test that reaches it and asserts on it.
- **State transitions.** For a stateful type, test the invalid and out-of-order transitions, such as `finish()` twice, or `finish()` before `start()`.
- **Resource cleanup.** Where it matters, check that files, handles, and locks close or release, also on the early-return and error paths.

## Writing the tests

- **Name the subject, the condition, and the result:** `parse_config_missing_required_field_returns_error`, not `test_parse` or `it_works`. The name of a failing test tells you most of what broke.
- **Test one behavior per test.** A test that asserts several unrelated things is hard to diagnose, and it fails when unrelated code changes.
- **Make setup failures report as setup failures.** A failed setup step must name the step, not show up as a failed assertion on the behavior.
- **Use a table or the framework's parametrized tests** to cover many cases without copies of the test body. Put the input in each failure message, so a failing row names itself.
- **Add property-based tests for pure functions with large input domains.** A property states an invariant for all inputs: a round trip (decode of encode returns the input), monotonicity, idempotence. A property cannot encode "whatever the current code returns", so it is one of the strongest behavior tests.
- **Match the expected error exactly.** An assertion that "something throws" or "something panics" passes when an unrelated bug throws. Match the error type and its message.

## Regression tests

When you fix a bug, add a test so that the bug cannot come back unnoticed.

1. **Prove it.** The test must fail on the code before the fix and pass with the fix. Run the `code-writing` skill's `scripts/regression-proof.py`. It reverses the fix in the working tree, runs the tests, restores the fix, and runs them again. Pass `--red-pattern` with the test runner's failure text, so a build error does not count as proof. A regression test that never failed on the bug proves nothing.
2. **Put the issue ID in the test name.** Write no comment on the test. Examples:
   - Rust or Python: `regression_gh412_empty_batch_panics_on_flush`
   - TypeScript: `it("regression GH-412: empty batch panics on flush", ...)`
   - C#: `Regression_GH412_EmptyBatchPanicsOnFlush`

   Without an issue ID, name the symptom: `regression_empty_batch_panics_on_flush`. The commit message links the issue.
3. **Cover the class of the bug, not only the input from the report.** If a batch of 3 items failed on an off-by-one, also test 0, 1, and 2 items. Also test the error paths of the code that the fix changed. A test of one input protects one input.
4. **Keep regression tests easy to find:** a `regression` group, module, or file, so a later refactor does not merge them away.

## Tests that prevent bugs

- Before or after you implement, ask "What can break this?" Write one test per invariant, not one per line of code.
- Prefer a test that fails for a whole class of wrong implementations over a test that catches only the bug that you just fixed. Property-based tests do this well.
- Look hard at off-by-one and overflow territory: loop bounds, indexes, numeric conversions that truncate or wrap, and arithmetic that can overflow. Add explicit minimum and maximum cases.
- Test a generic function, or code behind an interface, with more than one concrete type. A test with one implementation can pass while the code depends on that implementation's quirks.
- To check that the tests can catch a bug, break the implementation on purpose. A mutation tool does this for you; see "Mutation testing" in `enforcement-recipes.md`.

## Organization

- Follow the project's layout for tests. The language test skill gives the idioms.
- Keep a small suite next to the code, if the language allows it.
- Split a large suite by concern (typical input, invalid input, error paths, regressions) when you must scroll past unrelated tests to find one.
- After you move tests between files, compare the test count before and after. A test file that the runner does not find makes the suite report success with fewer tests, not an error.

## Pitfalls

1. **Testing the implementation.** Assertions on private fields or debug text. See "Test behavior, not implementation".
2. **Exact equality on floating-point values.** Rounding differs across platforms and optimization levels. Compare within a tolerance.
3. **Depending on the order of an unordered collection.** Hash maps and sets do not keep an order. Sort, or compare as sets.
4. **Shared mutable state across tests.** Tests that change the same global, environment variable, or fixed file path race each other when the runner runs them in parallel. Give each test its own state: a new temporary directory, configuration passed in instead of read from the environment. Run tests one at a time only when you cannot remove the coupling, because that hides the coupling and slows the suite.
5. **Sleeps and the wall clock.** A fixed sleep is too short under load and too long otherwise. Wait for the event with a timeout, inject a fake clock, or use the framework's controlled time.
6. **Mocking too much.** A test that mocks most collaborators checks that the mocks got called, not that the code works. Mock only true external boundaries: the network, the disk, the system clock, third-party services. Let the real code run.
7. **Testing only the success path.** Each error type needs a test. Untested error branches are where regressions hide.
8. **An unconstrained expected-error assertion.** See "Match the expected error exactly".
9. **Giant tests with many assertions.** Split them. One behavior per test.
10. **Vague names.** `test1`, `it_works`, `test_parse`. Name the subject, condition, and result.
11. **Copied setup that drifts.** Many tests that each build the same object by hand need an update in each one for each new required field, and copy mistakes make tests check the wrong thing. Build test objects in one helper, builder, or fixture.
12. **Tests that cannot fail.** A leftover `assert true`, or a test that checks a return value while the real effect happens somewhere else (a buffer, a file) and goes unchecked. Break the implementation and confirm that the test fails.
13. **One concrete type for generic code.** See "Tests that prevent bugs".
14. **A test file that the runner does not find.** See "Organization".

## Before you finish

- Each public function with an error or "not found" result has a test on that path.
- Boundaries, empty and zero values, and missing input have tests, not only the typical case.
- The tests assert observable behavior. A pure refactor does not break them.
- No test depends on the order of tests or leaks state (environment variables, globals, fixed paths) into another test.
- For a bug fix: a regression test with the issue ID in its name exists, and `regression-proof.py` proved that it fails without the fix.
- You checked the tests against "Pitfalls".
