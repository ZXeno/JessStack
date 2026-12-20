---
name: rust-unit-testing
description: Rust idioms for unit tests. Covers Result-returning tests, `#[should_panic(expected = ...)]`, table-driven, `rstest`, and `proptest` tests, overflow and cast boundaries, regression tests named with the issue ID, splitting a large `#[cfg(test)] mod tests` across files, integration tests under `tests/`, and Rust testing pitfalls (blind `unwrap()`, `HashMap` order, parallel tests that share env vars, sleep-based async tests, unwired test modules). Use whenever you write, review, or expand unit tests in Rust, refactor a large test module, add a regression test for a fixed Rust bug, or when the user mentions flaky or brittle Rust tests.
---

# Rust unit testing

This skill adds the Rust idioms to the general test rules. First read the `code-writing` skill's `references/testing.md` (`../../jessstack/code-writing/references/testing.md` from this skill's directory) and follow it. It holds the contract-over-implementation rule, the scenario checklist, the regression procedure, and the pitfalls for every language.

## Writing the tests

- **Return `Result` from a test with fallible setup.** Use `?` for setup steps, so a failed step reports its own error. Keep `assert_*!` for the behavior under test:

  ```rust
  #[test]
  fn parses_valid_config() -> Result<(), Box<dyn std::error::Error>> {
      let cfg = Config::parse(SAMPLE)?;
      assert_eq!(cfg.name, "prod");
      Ok(())
  }
  ```

  Where a project denies `clippy::unwrap_used` or `clippy::expect_used`, allow them in tests in `clippy.toml`, not with `#[allow]` on each test. See the Rust section of the `code-writing` skill's `references/enforcement-recipes.md`.
- **Match a panic by its message:** `#[should_panic(expected = "index out of bounds")]`. A bare `#[should_panic]` passes when an unrelated bug panics. The `clippy::should_panic_without_expect` lint enforces this.
- **Give `#[ignore]` a reason:** `#[ignore = "needs a running Postgres"]`. The `clippy::ignore_without_reason` lint enforces this.
- **Cover many cases with a table or `rstest`.** See `references/organization-and-structure.md` for both patterns.
- **Add `proptest` or `quickcheck` tests for pure functions with large input domains.** `proptest` shrinks a failing case to a minimal input. Hard-code that input as a regression test.
- **Test overflow and casts.** `as` conversions truncate or wrap without a warning, and arithmetic overflows in release builds without a panic. Add explicit `MIN` and `MAX` cases, and test the `checked_`, `wrapping_`, or `saturating_` path that the function uses.

## Regression tests

- Name the test with the issue ID and the symptom: `fn regression_gh412_empty_batch_panics_on_flush()`. Without an issue ID, name the symptom only. Write no comment on the test; the commit message links the issue.
- Put regression tests in a `mod regression` inside the test module, or in a `regression.rs` file once there are several.
- Prove each one with the `code-writing` skill's `scripts/regression-proof.py` (`../../jessstack/code-writing/scripts/` from this skill's directory). Run it from the crate. `#[cfg(test)]` is its default inline test marker, so inline tests stay in place while it reverses the fix:

  ```bash
  python3 <code-writing skill dir>/scripts/regression-proof.py \
    --cmd "cargo test regression" --red-pattern "test result: FAILED"
  ```

## Organization

Keep a small test module inline: `#[cfg(test)] mod tests { ... }` at the end of the file. Split it into files by concern when it mixes concerns that are hard to scan. Put tests that use only the public API under the crate-root `tests/` directory. `references/organization-and-structure.md` has the layouts, the `#[path]` and directory patterns, shared fixtures, and worked examples. Read it before you restructure a test module.

## Before you finish

- Check the general list in `references/testing.md` of the `code-writing` skill.
- Check `references/pitfalls-and-antipatterns.md` for the Rust pitfalls.
- After a restructure, compare `cargo test -- --list | wc -l` before and after.
