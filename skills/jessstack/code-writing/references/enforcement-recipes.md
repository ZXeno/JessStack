# Enforcement recipes

Use this file when you turn a correction into a check. Each recipe gives the tool, the configuration, and an error message that states the fix. Before you add a tool, look for the tool that the project already uses. Before you write a configuration, confirm the syntax for the installed tool version (`--help`, the tool's docs, or the existing configuration file).

Contents:

- Message rules
- TypeScript, JavaScript, Svelte
- Rust
- C# and .NET
- Python
- Test checks
- Fallback: a test that reads the source tree

## Message rules

Each message tells the agent what to do, not only what is wrong. Name the replacement and its location. If an exception exists, name where it is permitted.

- Weak: "useEffect is not allowed."
- Strong: "Raw useEffect is banned in product code. Use useSubscription from @app/hooks. Raw useEffect is permitted only in src/framework/."

## TypeScript, JavaScript, Svelte

ESLint flat configuration (`eslint.config.js`). `eslint-plugin-svelte` applies the same rules to `.svelte` files.

Ban a named import, a global, and a property:

```js
export default [
  {
    files: ["src/**/*.{ts,tsx,svelte}"],
    ignores: ["src/framework/**"],
    rules: {
      "no-restricted-imports": ["error", {
        paths: [{
          name: "react",
          importNames: ["useEffect"],
          message: "Raw useEffect is banned in product code. Use useSubscription from @app/hooks.",
        }],
      }],
      "no-restricted-globals": ["error", {
        name: "setTimeout",
        message: "Do not wait for a different part of the app with a timer. Fix the order of the update at its source.",
      }],
      "no-restricted-properties": ["error", {
        object: "window",
        property: "setTimeout",
        message: "Do not wait for a different part of the app with a timer. Fix the order of the update at its source.",
      }],
      "no-restricted-syntax": ["error", {
        selector: "MemberExpression[object.name='React'][property.name='useEffect']",
        message: "Raw useEffect is banned in product code. Use useSubscription from @app/hooks.",
      }],
    },
  },
];
```

`no-restricted-imports` does not catch `React.useEffect` through a namespace import. The `no-restricted-syntax` entry catches it.

Import boundary between directories, with `eslint-plugin-import`:

```js
"import/no-restricted-paths": ["error", {
  zones: [{
    target: "./src/electron-renderer",
    from: "./src/electron-main",
    message: "Renderer code must not import main-process code. Move shared code to src/shared/ or call the main process through IPC.",
  }],
}],
```

Import boundary with `dependency-cruiser` (`.dependency-cruiser.js`). The `comment` field appears in the output:

```js
module.exports = {
  forbidden: [{
    name: "renderer-not-to-main",
    comment: "Renderer code must not import main-process code. Move shared code to src/shared/.",
    severity: "error",
    from: { path: "^src/electron-renderer" },
    to: { path: "^src/electron-main" },
  }],
};
```

## Rust

Ban a method, a type, or a macro in `clippy.toml`. The `reason` appears in the diagnostic:

```toml
disallowed-methods = [
  { path = "std::thread::sleep", reason = "Wait on a channel or a Condvar for the event. Do not poll with sleep." },
]
disallowed-types = [
  { path = "std::sync::Mutex", reason = "Use parking_lot::Mutex." },
]
disallowed-macros = [
  { path = "std::dbg", reason = "Use tracing::debug!." },
]
```

Make the lints fail the build in `Cargo.toml`:

```toml
[lints.clippy]
disallowed_methods = "deny"
disallowed_types = "deny"
disallowed_macros = "deny"
```

Boundaries: put each layer in its own crate. Cargo then rejects an import from a crate that is not in `[dependencies]`. Use `pub(crate)` to keep items inside a crate.

## C# and .NET

Ban an API with `Microsoft.CodeAnalysis.BannedApiAnalyzers` (diagnostic `RS0030`):

```xml
<ItemGroup>
  <PackageReference Include="Microsoft.CodeAnalysis.BannedApiAnalyzers" Version="3.3.4" PrivateAssets="all" />
  <AdditionalFiles Include="BannedSymbols.txt" />
</ItemGroup>
```

`BannedSymbols.txt`. The text after `;` is the message:

```
M:System.Threading.Thread.Sleep(System.Int32);Await the event. In a background loop, use Task.Delay with a CancellationToken.
T:System.Net.WebClient;Use IHttpClientFactory.
```

Make the diagnostic an error in `.editorconfig`:

```ini
[*.cs]
dotnet_diagnostic.RS0030.severity = error
```

Boundaries: put each layer in its own project. A missing `ProjectReference` blocks the import at compile time. For namespace rules inside one assembly, add an architecture test with `NetArchTest.Rules`:

```csharp
[Fact]
public void Domain_does_not_depend_on_infrastructure()
{
    var result = Types.InAssembly(typeof(Order).Assembly)
        .That().ResideInNamespace("App.Domain")
        .ShouldNot().HaveDependencyOn("App.Infrastructure")
        .GetResult();

    Assert.True(result.IsSuccessful, "App.Domain must not reference App.Infrastructure. Put an interface in App.Domain and implement it in App.Infrastructure.");
}
```

## Python

Ban an import with Ruff rule `TID251` in `pyproject.toml`:

```toml
[tool.ruff.lint]
extend-select = ["TID251"]

[tool.ruff.lint.flake8-tidy-imports.banned-api]
"requests".msg = "Use httpx through app.http.client."
```

Import boundary with `import-linter` (run `lint-imports`):

```toml
[tool.importlinter]
root_package = "app"

[[tool.importlinter.contracts]]
name = "Domain does not import infrastructure. Put an interface in app.domain."
type = "forbidden"
source_modules = ["app.domain"]
forbidden_modules = ["app.infrastructure"]
```

## Test checks

These checks catch a weak test: one that cannot fail, skips silently, waits on a timer, or accepts any error. Most test lint rules have a fixed message. When the message does not name the fix, prefer a rule that takes a message: `no-restricted-syntax`, `disallowed-methods`, `BannedSymbols.txt`, or `banned-api`.

### Rust

`Cargo.toml`. A bare `#[should_panic]` passes when any line panics; a bare `#[ignore]` hides why the test is off:

```toml
[lints.clippy]
should_panic_without_expect = "deny"
ignore_without_reason = "deny"
```

When product code denies `unwrap_used`, `expect_used`, `panic`, or `indexing_slicing`, allow them in tests in `clippy.toml`. Do not put `#[allow]` on each test:

```toml
allow-unwrap-in-tests = true
allow-expect-in-tests = true
allow-panic-in-tests = true
allow-indexing-slicing-in-tests = true
```

Clippy rejects an unknown key in `clippy.toml`, so a misspelled key fails the run.

### TypeScript and JavaScript (Vitest or Jest)

`@vitest/eslint-plugin`. For Jest, use `eslint-plugin-jest` and the `jest/` prefix; the rule names are the same.

```js
import vitest from "@vitest/eslint-plugin";

export default [
  {
    files: ["**/*.test.{ts,tsx,js}", "**/*.spec.{ts,tsx,js}"],
    plugins: { vitest },
    rules: {
      "vitest/expect-expect": "error",
      "vitest/no-focused-tests": "error",
      "vitest/no-disabled-tests": "error",
      "vitest/no-identical-title": "error",
      "vitest/no-conditional-expect": "error",
      "vitest/valid-expect": "error",
      "vitest/require-to-throw-message": "error",
      "no-restricted-syntax": ["error",
        {
          selector: "CallExpression[callee.property.name='only']",
          message: "Remove .only before you commit. It skips every other test in the file.",
        },
        {
          selector: "CallExpression[callee.name='setTimeout']",
          message: "Do not wait with a timer in a test. Use vi.useFakeTimers() and vi.advanceTimersByTime(), or await the event.",
        },
      ],
    },
  },
];
```

A later configuration object replaces the whole `no-restricted-syntax` rule for the files that it matches. Repeat the product-code selectors in this object.

### C# and .NET (xUnit)

The `xunit` and `xunit.v3` packages include `xunit.analyzers`. Make the test rules errors in the test project's `.editorconfig`:

```ini
[*.cs]
# Skipped test method
dotnet_diagnostic.xUnit1004.severity = error
# Blocking task operation (.Result, .Wait()) in a test
dotnet_diagnostic.xUnit1031.severity = error
dotnet_diagnostic.RS0030.severity = error
```

Ban timers in the test project with `BannedApiAnalyzers` and a `BannedSymbols.txt` in the test project:

```
M:System.Threading.Thread.Sleep(System.Int32);Do not wait with a sleep in a test. Use FakeTimeProvider from Microsoft.Extensions.TimeProvider.Testing, or await the event.
M:System.Threading.Tasks.Task.Delay(System.Int32);Do not wait with a delay in a test. Use FakeTimeProvider from Microsoft.Extensions.TimeProvider.Testing, or await the event.
```

### Python (pytest)

Ruff rules `PT` (flake8-pytest-style) and `B011`, in `pyproject.toml`. `raises-require-match-for` makes each `pytest.raises` give `match=`, so the test checks which error occurred:

```toml
[tool.ruff.lint]
extend-select = ["PT", "B011"]

[tool.ruff.lint.flake8-pytest-style]
raises-require-match-for = ["*"]
```

`PT011` flags `pytest.raises` without `match=`, `PT012` a `raises` block with more than one statement, `PT015` and `B011` an `assert False`, `PT017` an assertion on an exception inside `except`, and `PT018` a composite assertion that hides which part failed.

### Mutation testing

A mutation tool changes the code (for example `<` to `<=`) and runs the tests. A change that the tests do not catch is a surviving mutant: a behavior with no test. Run the tool on the changed code only, because a full run is slow. Confirm the flags with the tool's `--help`.

| Stack | Tool | Changed code only |
|---|---|---|
| Rust | `cargo-mutants` | `git diff main... > changes.diff && cargo mutants --in-diff changes.diff` |
| TypeScript, JavaScript | StrykerJS | `npx stryker run --mutate "src/changed-file.ts"` |
| C#, .NET | Stryker.NET | `dotnet stryker --since:main` |
| Python | `mutmut` | Set `paths_to_mutate` under `[tool.mutmut]`, then `mutmut run` |

For each surviving mutant, add a test that fails on it, or write down why the mutant does not change behavior.

### Regression proof

`scripts/regression-proof.py` in this skill proves that a regression test fails without the fix and passes with it. Run it with `--help` for its arguments.
