#!/usr/bin/env bash
# Replace the vendored Pele bundle and its license with a release from npm.
# Usage: vendor/pele/update.sh <version>
set -euo pipefail

version="${1:?usage: update.sh <version>}"
dest="$(cd "$(dirname "$0")" && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

cd "$work"
npm pack --silent "pele@$version" >/dev/null
tar xzf "pele-$version.tgz"

installed="$(node -p "require('./package/package.json').version")"
if [[ "$installed" != "$version" ]]; then
  echo "error: npm returned pele $installed, not $version" >&2
  exit 1
fi
deps="$(node -p "Object.keys(require('./package/package.json').dependencies ?? {}).join(' ')")"
if [[ -n "$deps" ]]; then
  echo "error: pele $version has runtime dependencies ($deps). Vendor their licenses before you update." >&2
  exit 1
fi
if grep -Eq '^import |from ?"\.' package/dist/pele.js; then
  echo "error: pele $version dist/pele.js imports other files. Vendor them before you update." >&2
  exit 1
fi

cp package/dist/pele.js package/LICENSE "$dest/"
printf '%s\n' "$version" > "$dest/VERSION"
echo "vendored pele $version in $dest"
