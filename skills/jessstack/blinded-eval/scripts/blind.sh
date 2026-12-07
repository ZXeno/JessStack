#!/usr/bin/env bash
# Export each run's change as a sanitized diff under a random label, for a blinded judge.
# Writes <out>/<label>/change.diff and copies the requested artifacts to <out>/<label>/artifacts/.
# Writes the label key to <lab>/blind-key.tsv, which the judge must never see, and each run's
# edits to the text under test to <lab>/text-edits.tsv.
# Dependencies: git, shuf, sed, grep, cp, mktemp.

set -euo pipefail

usage() {
  cat <<'EOF'
Usage: blind.sh --lab <dir> --out <dir> [--exclude <pathspec> ...] [--artifact <path> ...]

  --lab       Lab directory from make-conditions.sh.
  --out       New or empty directory for the blinded items. Must be outside the lab
              and the work root. Give the judge only this path.
  --exclude   Git pathspec (glob magic) to leave out of the diff, for example agent
              notes such as "NOTES.md". Repeatable.
  --artifact  Path inside each run directory to copy as is, for example a build
              output. Repeatable.
  -h, --help  Show this help.

The diff covers tracked and untracked files that .gitignore does not ignore, compared
with the run's first commit. It leaves out the condition text: each --text-path file of
make-conditions.sh that a condition commit changes from the base. It records each run's
edits to those files in <lab>/text-edits.tsv. The script removes blob hashes, the run directory path, the work
root path, run ids, and the first commit's hash. It writes <lab>/blind-key.tsv only when
every run is blinded, and exits with code 1 when an identifying string remains in any
blinded file. Temporary files go under <lab>, not $TMPDIR.
EOF
}

die() { printf 'blind.sh: %s\n' "$1" >&2; exit "${2:-1}"; }

lab='' out=''
excludes=() artifacts=()
while [ $# -gt 0 ]; do
  case "$1" in
    --lab) lab=${2:?}; shift 2 ;;
    --out) out=${2:?}; shift 2 ;;
    --exclude) excludes+=(":(exclude,glob)${2:?}"); shift 2 ;;
    --artifact) artifacts+=("${2:?}"); shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
  esac
done
[ -n "$lab" ] && [ -n "$out" ] || { usage >&2; exit 2; }
[ -f "$lab/key.tsv" ] || die "$lab/key.tsv does not exist"
[ ! -e "$lab/blind-key.tsv" ] || die "$lab/blind-key.tsv exists. Blind each lab once."
if [ -e "$out" ] && [ -n "$(ls -A "$out")" ]; then die "$out is not empty"; fi
mkdir -p "$out"
lab=$(cd "$lab" && pwd -P)
out=$(cd "$out" && pwd -P)
work_root=$(awk -F'\t' '$1 == "work_root" { print $2 }' "$lab/meta.tsv")
repo=$(awk -F'\t' '$1 == "repo" { print $2 }' "$lab/meta.tsv")
base=$(awk -F'\t' '$1 == "base" { print $2 }' "$lab/meta.tsv")
glob_specs=()
while IFS= read -r p; do glob_specs+=(":(glob)$p"); done < <(awk -F'\t' '$1 == "text_path" { print $2 }' "$lab/meta.tsv")
# The condition text: files under --text-path that some condition commit changes. Text that
# every condition shares stays in the judge's diff, because it names no condition.
mapfile -t condition_files < <(
  tail -n +2 "$lab/conditions.tsv" | cut -f3 | while IFS= read -r commit; do
    git -C "$repo" diff --name-only "$base" "$commit" -- ${glob_specs[@]+"${glob_specs[@]}"}
  done | sort -u
)
text_specs=()
for f in ${condition_files[@]+"${condition_files[@]}"}; do
  text_specs+=(":(literal)$f")
  excludes+=(":(exclude,literal)$f")
done
for root in "$lab" "$work_root"; do
  case "$out/" in "$root/"*) die "--out must be outside $root" ;; esac
  case "$root/" in "$out/"*) die "$root must be outside --out" ;; esac
done

# Escape a literal string for use in a sed pattern with "|" as the delimiter.
sed_literal() { printf '%s' "$1" | sed 's/[][\.|$*^/]/\\&/g'; }

mapfile -t ids < <(tail -n +2 "$lab/key.tsv" | cut -f1 | shuf)
width=${#ids[@]}; width=${#width}
tmp=$(mktemp -d "$lab/.blind-tmp.XXXXXX")
trap 'rm -rf "$tmp"' EXIT

printf 'label\trun_id\n' > "$tmp/blind-key.tsv"
printf 'run_id\tfiles_changed\tlines_added\tlines_removed\n' > "$tmp/text-edits.tsv"

n=0
for id in "${ids[@]}"; do
  n=$((n + 1))
  label=$(printf 'item-%0*d' "$width" "$n")
  dir=$(awk -F'\t' -v id="$id" 'NR > 1 && $1 == id { print $4 }' "$lab/key.tsv")
  root_commit=$(git -C "$dir" rev-list --max-parents=0 HEAD | tail -n 1)
  mkdir -p "$out/$label"

  index="$tmp/index-$id"
  GIT_INDEX_FILE=$index git -C "$dir" read-tree "$root_commit"
  GIT_INDEX_FILE=$index git -C "$dir" add -A -- . ${excludes[@]+"${excludes[@]}"}
  GIT_INDEX_FILE=$index git -C "$dir" diff --cached --no-color --no-ext-diff "$root_commit" \
      -- . ${excludes[@]+"${excludes[@]}"} \
    | sed -E '/^index [0-9a-f]+\.\.[0-9a-f]+/d' \
    | sed -e "s|$(sed_literal "$dir")|.|g" \
          -e "s|$(sed_literal "$work_root")|<work>|g" \
          -e "s|$(sed_literal "$id")|<run>|g" \
          -e "s|${root_commit:0:7}[0-9a-f]*|<commit>|g" \
    > "$out/$label/change.diff"

  for path in ${artifacts[@]+"${artifacts[@]}"}; do
    if [ -e "$dir/$path" ]; then
      mkdir -p "$out/$label/artifacts/$(dirname "$path")"
      cp -R "$dir/$path" "$out/$label/artifacts/$path"
    else
      printf '%s\n' "$path" >> "$out/$label/missing-artifacts.txt"
    fi
  done
  if [ ${#text_specs[@]} -gt 0 ]; then
    GIT_INDEX_FILE=$index git -C "$dir" add -A -- "${text_specs[@]}"
    GIT_INDEX_FILE=$index git -C "$dir" diff --cached --numstat "$root_commit" -- "${text_specs[@]}" \
      | awk -F'\t' -v id="$id" '{ f++; a += $1; r += $2 } END { printf "%s\t%d\t%d\t%d\n", id, f, a, r }' \
      >> "$tmp/text-edits.tsv"
  fi
  printf '%s\t%s\n' "$label" "$id" >> "$tmp/blind-key.tsv"
done

# Fail when any blinded file still holds a run id, a lab or work root path, or a condition commit.
patterns="$tmp/patterns"
{
  tail -n +2 "$lab/key.tsv" | cut -f1
  printf '%s\n' "$lab" "$work_root"
  tail -n +2 "$lab/conditions.tsv" | cut -f3
} > "$patterns"
if leaks=$(grep -rlF -f "$patterns" "$out"); then
  printf 'blind.sh: these blinded files still hold a run id, a lab or work root path, or a condition commit:\n%s\n' "$leaks" >&2
  exit 1
fi
mv "$tmp/blind-key.tsv" "$lab/blind-key.tsv"
mv "$tmp/text-edits.tsv" "$lab/text-edits.tsv"
printf 'Blinded %s runs into %s. The key is in %s/blind-key.tsv; text edits are in %s/text-edits.tsv.\n' "$n" "$out" "$lab" "$lab"
