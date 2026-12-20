---
name: unit-test-writing
description: Write, expand, or review unit tests in any language. Covers testing the contract over the implementation, a scenario checklist (valid, invalid, missing, boundary, and hostile input, each error path), regression tests proven to fail without the fix, table-driven and property-based tests, and common pitfalls (flaky, over-mocked, brittle, or unfailable tests). Use when you write tests for new or changed code, add a regression test for a bug fix, review or extend a test suite, or when the user asks for good, thorough, or more tests, or mentions flaky or brittle tests.
---

# Unit test writing

1. Read `../code-writing/references/testing.md`, relative to this skill's directory. Follow it.
2. Load the test skill for the language, if one exists. It adds the idioms of the language.
3. For a bug fix, prove the regression test with `../code-writing/scripts/regression-proof.py`, as `testing.md` says.
