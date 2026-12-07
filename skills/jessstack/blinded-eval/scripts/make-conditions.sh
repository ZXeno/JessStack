#!/usr/bin/env bash
# Create one fresh single-commit repository per condition and replicate.
# Each run directory holds one commit with a fixed author, date, and message, so a
# candidate cannot see sibling conditions, branch names, or the source history.
# Dependencies: git 2.28+, tar, od, awk, sed.

set -euo pipefail

usage() {
  cat <<'EOF'
Usage: make-conditions.sh --repo <path> --base <ref> --lab <dir> --work-root <dir>
                          --condition <NAME>=<ref> [--condition <NAME>=<ref> ...]
                          [--text-path <pathspec> ...] [--replicates <n>] [--name <dir name>]

Creates <work-root>/<run id>/<name>/ for each condition and replicate. Each one is a
new git repository with one commit that holds the tree of the condition's ref.
Writes the run key and the condition table to <lab>.

  --repo        Source repository.
  --base        Commit that all condition refs start from.
  --lab         Directory for the run key, transcripts, and results. Must be new or empty.
  --work-root   Directory for the run directories. Must be new or empty. Do not put
                words such as eval, test, judge, or score in this path.
  --condition   Condition name and the ref that holds its text. Names use A-Z, a-z,
                0-9, "_", and "-". Repeat for each condition.
  --text-path   Git pathspec (glob magic) for the text under test. Each condition ref
                may differ from --base only inside these paths. Repeatable.
                Default: "**/*.md" and "**/*.mdc". Use "dir/**" for a directory.
  --replicates  Runs per condition. Default: 3.
  --name        Directory name the candidate sees. Default: the source repo's name.
  -h, --help    Show this help.
EOF
}

die() { printf 'make-conditions.sh: %s\n' "$1" >&2; exit "${2:-1}"; }

repo='' base='' lab='' work_root='' name='' replicates=3
conditions=() text_paths=()
while [ $# -gt 0 ]; do
  case "$1" in
    --repo) repo=${2:?}; shift 2 ;;
    --base) base=${2:?}; shift 2 ;;
    --lab) lab=${2:?}; shift 2 ;;
    --work-root) work_root=${2:?}; shift 2 ;;
    --condition) conditions+=("${2:?}"); shift 2 ;;
    --text-path) text_paths+=("${2:?}"); shift 2 ;;
    --replicates) replicates=${2:?}; shift 2 ;;
    --name) name=${2:?}; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
  esac
done

[ -n "$repo" ] && [ -n "$base" ] && [ -n "$lab" ] && [ -n "$work_root" ] || { usage >&2; exit 2; }
[ ${#conditions[@]} -ge 2 ] || die "give at least two --condition values" 2
[[ $replicates =~ ^[1-9][0-9]*$ ]] || die "--replicates must be a positive integer" 2
[ ${#text_paths[@]} -gt 0 ] || text_paths=('**/*.md' '**/*.mdc')

repo=$(git -C "$repo" rev-parse --show-toplevel) || die "$repo is not a git repository"
[ -n "$name" ] || name=$(basename "$repo")
[[ $name =~ ^[A-Za-z0-9._-]+$ ]] || die "--name may use only A-Z, a-z, 0-9, '.', '_', and '-'" 2
base_commit=$(git -C "$repo" rev-parse --verify --quiet "$base^{commit}") || die "--base $base is not a commit"

for dir in "$lab" "$work_root"; do
  if [ -e "$dir" ] && [ -n "$(ls -A "$dir")" ]; then die "$dir is not empty"; fi
  mkdir -p "$dir"
done
lab=$(cd "$lab" && pwd -P)
work_root=$(cd "$work_root" && pwd -P)
case "$lab/" in "$work_root/"*) die "--lab must not be inside --work-root" ;; esac
case "$work_root/" in "$lab/"*) die "--work-root must not be inside --lab" ;; esac
case "$work_root/" in "$repo/"*) die "--work-root must not be inside --repo" ;; esac

include_specs=() exclude_specs=()
for p in "${text_paths[@]}"; do
  include_specs+=(":(glob)$p")
  exclude_specs+=(":(exclude,glob)$p")
done
empty_tree=$(git -C "$repo" hash-object -t tree /dev/null)

mkdir -p "$lab/text-files"
printf 'condition\tref\tcommit\ttext_bytes\ttext_files\n' > "$lab/conditions.tsv"
declare -A seen=()
cond_names=() cond_commits=()
for spec in "${conditions[@]}"; do
  cond=${spec%%=*} ref=${spec#*=}
  [ "$cond" != "$spec" ] && [ -n "$ref" ] || die "--condition must be NAME=ref, got '$spec'" 2
  [[ $cond =~ ^[A-Za-z0-9_-]+$ ]] || die "condition name '$cond' may use only A-Z, a-z, 0-9, '_', and '-'" 2
  [ -z "${seen[$cond]:-}" ] || die "condition '$cond' given twice" 2
  seen[$cond]=1
  commit=$(git -C "$repo" rev-parse --verify --quiet "$ref^{commit}") || die "ref $ref for condition $cond is not a commit"

  outside=$(git -C "$repo" diff --name-only "$base_commit" "$commit" -- . "${exclude_specs[@]}")
  if [ -n "$outside" ]; then
    printf 'Condition %s (%s) changes files outside the text paths:\n%s\n' "$cond" "$ref" "$outside" >&2
    die "make each condition differ from --base only in the text under test, or add a --text-path"
  fi

  git -C "$repo" diff --name-only "$empty_tree" "$commit" -- "${include_specs[@]}" > "$lab/text-files/$cond.txt"
  files=$(wc -l < "$lab/text-files/$cond.txt")
  bytes=0
  if [ "$files" -gt 0 ]; then
    bytes=$(sed "s|^|$commit:|" "$lab/text-files/$cond.txt" \
      | git -C "$repo" cat-file --batch-check='%(objectsize)' \
      | awk '{ s += $1 } END { print s + 0 }')
  fi
  printf '%s\t%s\t%s\t%s\t%s\n' "$cond" "$ref" "$commit" "$bytes" "$files" >> "$lab/conditions.tsv"
  cond_names+=("$cond") cond_commits+=("$commit")
done

{
  printf 'key\tvalue\n'
  printf 'repo\t%s\n' "$repo"
  printf 'base\t%s\n' "$base_commit"
  printf 'work_root\t%s\n' "$work_root"
  printf 'name\t%s\n' "$name"
  for p in "${text_paths[@]}"; do printf 'text_path\t%s\n' "$p"; done
} > "$lab/meta.tsv"

new_id() { od -An -N4 -tx1 /dev/urandom | tr -d ' \n'; }

printf 'run_id\tcondition\treplicate\tdir\n' > "$lab/key.tsv"
for i in "${!cond_names[@]}"; do
  cond=${cond_names[$i]} commit=${cond_commits[$i]}
  for ((r = 1; r <= replicates; r++)); do
    id=$(new_id)
    while [ -e "$work_root/$id" ]; do id=$(new_id); done
    dir="$work_root/$id/$name"
    mkdir -p "$dir"
    git -C "$repo" archive "$commit" | tar -x -C "$dir"
    git -C "$dir" init -q -b main
    git -C "$dir" add -A
    GIT_AUTHOR_NAME=dev GIT_AUTHOR_EMAIL=dev@localhost GIT_AUTHOR_DATE='2000-01-01T00:00:00Z' \
    GIT_COMMITTER_NAME=dev GIT_COMMITTER_EMAIL=dev@localhost GIT_COMMITTER_DATE='2000-01-01T00:00:00Z' \
      git -C "$dir" -c core.hooksPath=/dev/null -c commit.gpgsign=false commit -q -m 'Initial import'
    printf '%s\t%s\t%s\t%s\n' "$id" "$cond" "$r" "$dir" >> "$lab/key.tsv"
  done
done

runs=$(( ${#cond_names[@]} * replicates ))
printf 'Created %s runs in %s.\n' "$runs" "$work_root"
printf 'Lab: %s\n' "$lab"
printf 'Next: write %s/preregistration.json, then the args files, then run run-candidate.sh.\n' "$lab"
