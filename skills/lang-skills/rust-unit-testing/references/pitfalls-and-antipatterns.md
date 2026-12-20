# Rust testing pitfalls

These are the Rust forms of the pitfalls. The general list is in the `code-writing` skill's `references/testing.md`.

## 1. Blind `unwrap()` on setup

`unwrap()` on a setup step hides which step failed. The message says only "called `Result::unwrap()` on an `Err` value".

```rust
// Bad: three fallible calls, one message.
#[test]
fn parses_valid_config() {
    let raw = std::fs::read_to_string("fixtures/sample.toml").unwrap();
    let cfg = Config::parse(&raw).unwrap();
    assert_eq!(cfg.name, "prod");
}

// Good: each setup failure reports its own error.
#[test]
fn parses_valid_config() -> Result<(), Box<dyn std::error::Error>> {
    let raw = std::fs::read_to_string("fixtures/sample.toml")?;
    let cfg = Config::parse(&raw)?;
    assert_eq!(cfg.name, "prod");
    Ok(())
}
```

## 2. Exact floating-point equality

```rust
// Bad: fails on some platforms and optimization levels.
assert_eq!(compute_average(&values), 3.3333333);

// Good: a tolerance, or the `approx` crate.
assert!((compute_average(&values) - 10.0 / 3.0).abs() < 1e-6);
// approx::assert_relative_eq!(compute_average(&values), 10.0 / 3.0, epsilon = 1e-6);
```

## 3. `HashMap` and `HashSet` order

The default hasher (`RandomState`) changes the iteration order from process to process.

```rust
// Bad: the order is not guaranteed.
assert_eq!(map.keys().collect::<Vec<_>>(), vec!["a", "b", "c"]);

// Good: sort before you compare, or compare with a BTreeMap or a set.
let mut keys: Vec<_> = map.keys().collect();
keys.sort();
assert_eq!(keys, vec!["a", "b", "c"]);
```

## 4. Parallel tests that share state

`cargo test` runs tests on several threads. Tests that change the same `static`, environment variable, or fixed path race each other. In edition 2024, `std::env::set_var` is `unsafe` for this reason.

```rust
// Bad: races with each other test that sets FOO_CONFIG.
#[test]
fn reads_config_from_env() {
    std::env::set_var("FOO_CONFIG", "/tmp/test-config.toml");
    let cfg = load_config();
    assert_eq!(cfg.mode, "test");
}
```

Give each test its own state: a `tempfile::tempdir()` per test, and configuration passed in instead of read from the environment. Use `#[serial]` from `serial_test` only when you cannot remove the coupling.

## 5. Sleeps in async tests

```rust
// Bad: flaky under load, slow otherwise.
tokio::time::sleep(Duration::from_millis(100)).await;
assert!(job.is_complete());
```

Use `#[tokio::test(start_paused = true)]`, or `tokio::time::pause()` and `advance()`, to control time. Or wait for the event on a channel with a timeout.

## 6. Bare `#[should_panic]`

```rust
// Bad: passes when any line panics.
#[test]
#[should_panic]
fn indexing_out_of_bounds() {
    let v = vec![1, 2, 3];
    let _ = v[10];
}

// Good: names the panic.
#[test]
#[should_panic(expected = "index out of bounds")]
fn indexing_out_of_bounds() {
    let v = vec![1, 2, 3];
    let _ = v[10];
}
```

## 7. A test module that is not wired up

A new file under a split test module runs only after its `mod new_file;` line exists. Without the line, `cargo test` passes with fewer tests and reports no error. After a restructure, compare `cargo test -- --list` before and after.
