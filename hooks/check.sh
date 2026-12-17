#!/usr/bin/env bash
# Validate the plugin and type-check its hooks module.
# Usage: hooks/check.sh
# Types: the claude-code.d.ts file that CLAUDE_CODE_TYPES names, else
# .claude-plugin/types/claude-code/index.d.ts, which Claude Code writes when it loads the
# plugin with --plugin-dir.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
types="${CLAUDE_CODE_TYPES:-$root/.claude-plugin/types/claude-code/index.d.ts}"

claude plugin validate "$root"

if [[ ! -f "$types" ]]; then
  echo "check.sh: no types at $types." >&2
  echo "Set CLAUDE_CODE_TYPES to a claude-code.d.ts file, or start Claude Code once with --plugin-dir $root to write the types there." >&2
  exit 1
fi

cd "$root"
npx -y -p typescript@5 tsc --noEmit --strict --noUncheckedIndexedAccess --skipLibCheck \
  --target es2023 --lib es2023 --module esnext --moduleResolution bundler \
  --jsx react --jsxFactory h --jsxFragmentFactory Fragment \
  "$types" types/index.d.ts hooks/*.tsx
echo "check.sh: validate and type-check passed"
