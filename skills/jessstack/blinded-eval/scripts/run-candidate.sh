#!/usr/bin/env bash
# Run one headless Claude Code session per run directory, with the arguments of its condition.
# Writes the stream-json transcript and stderr to <lab>/transcripts/, and appends to <lab>/status.tsv.
# Dependencies: bash 4.3+, claude, git, python3, sha256sum, awk, grep, tr, sort, date.

set -euo pipefail

usage() {
  cat <<'EOF'
Usage: run-candidate.sh --lab <dir> --prompt-file <file> (--run <id> ... | --all)
                        [--model <model>] [--allow-word <word> ...]

Runs `claude -p` in each run directory, with the prompt on stdin. The arguments come from
<lab>/args/common and <lab>/args/<condition>, one argument per line. The script skips
blank lines and lines that start with "#". Each run gets its own TMPDIR,
<work-root>/<run id>/tmp, next to the run directory and outside its git tree, so runs
do not share a temp directory or fill a small /tmp.

  --lab          Lab directory from make-conditions.sh.
  --prompt-file  Prompt for the candidate. Use the same file for each run of a task.
  --run          Run id from <lab>/key.tsv. Repeatable. Runs execute one after another.
                 For parallel runs, start one script per run id.
  --all          Run each run id in <lab>/key.tsv that has no transcript.
  --model        Model for every run in this call. Use one model per (task, model) cell.
  --allow-word   Let the prompt contain this word although the blinding check flags it,
                 for example "test" in "fix the failing test". Repeatable.
  -h, --help     Show this help.

The script refuses to run when:
  - <lab>/preregistration.json is missing or invalid, or changed after the first run,
  - the prompt or the run directory path contains a word that names the measurement,
  - the run already has a transcript, or the run directory has changes.
EOF
}

die() { printf 'run-candidate.sh: %s\n' "$1" >&2; exit "${2:-1}"; }

script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
blind_words='\b(eval[a-z]*|test[a-z]*|judg[a-z]*|experiment[a-z]*|rubric[a-z]*|scor[a-z]*|compar[a-z]*|benchmark[a-z]*|candidate[a-z]*|arena[a-z]*|ablat[a-z]*|blind[a-z]*)\b'

lab='' prompt_file='' model='' all=0
runs=() allowed=()
while [ $# -gt 0 ]; do
  case "$1" in
    --lab) lab=${2:?}; shift 2 ;;
    --prompt-file) prompt_file=${2:?}; shift 2 ;;
    --run) runs+=("${2:?}"); shift 2 ;;
    --all) all=1; shift ;;
    --model) model=${2:?}; shift 2 ;;
    --allow-word) allowed+=("$(printf '%s' "${2:?}" | tr '[:upper:]' '[:lower:]')"); shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
  esac
done
[ -n "$lab" ] && [ -n "$prompt_file" ] || { usage >&2; exit 2; }
[ "$all" -eq 1 ] || [ ${#runs[@]} -gt 0 ] || { usage >&2; exit 2; }
[ -f "$lab/key.tsv" ] || die "$lab/key.tsv does not exist. Run make-conditions.sh first."
[ -s "$prompt_file" ] || die "$prompt_file is missing or empty"
command -v claude >/dev/null || die "claude is not on PATH"

python3 "$script_dir/scorecard.py" --check-prereg "$lab" || die "fix the pre-registration before any run"
prereg_hash=$(sha256sum "$lab/preregistration.json" | cut -d' ' -f1)
[ -f "$lab/preregistration.sha256" ] || printf '%s\n' "$prereg_hash" > "$lab/preregistration.sha256"

# Print each flagged word in the text that --allow-word does not allow.
flagged_words() {
  local word ok a
  while IFS= read -r word; do
    ok=0
    for a in ${allowed[@]+"${allowed[@]}"}; do [ "$word" = "$a" ] && ok=1; done
    [ "$ok" -eq 1 ] || printf '%s\n' "$word"
  done < <(printf '%s' "$1" | tr '_' ' ' | grep -oiE "$blind_words" | tr '[:upper:]' '[:lower:]' | sort -u)
}

found=$(flagged_words "$(cat "$prompt_file")")
[ -z "$found" ] || die "the prompt names the measurement: $(printf '%s' "$found" | tr '\n' ' ')
Rewrite it as an organic user request, or pass --allow-word for a word the task needs."
prompt_hash=$(sha256sum "$prompt_file" | cut -d' ' -f1)

# Read one argument per line from a file into the array named by $2.
read_args() {
  local file=$1 line
  local -n out=$2
  out=()
  [ -f "$file" ] || return 0
  while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in ''|'#'*) continue ;; esac
    out+=("$line")
  done < "$file"
}

mkdir -p "$lab/transcripts"
[ -f "$lab/status.tsv" ] || printf 'run_id\tcondition\tmodel\texit_code\tstarted\tfinished\tprompt_sha256\n' > "$lab/status.tsv"

if [ "$all" -eq 1 ]; then
  while IFS=$'\t' read -r id _; do
    [ -e "$lab/transcripts/$id.jsonl" ] || runs+=("$id")
  done < <(tail -n +2 "$lab/key.tsv")
fi

common_args=()
read_args "$lab/args/common" common_args

for id in "${runs[@]}"; do
  row=$(awk -F'\t' -v id="$id" 'NR > 1 && $1 == id' "$lab/key.tsv")
  [ -n "$row" ] || die "run id $id is not in $lab/key.tsv"
  IFS=$'\t' read -r _ cond _ dir <<< "$row"
  [ ! -e "$lab/transcripts/$id.jsonl" ] || die "run $id already has a transcript. Each replicate runs once."
  [ -z "$(git -C "$dir" status --porcelain)" ] || die "run directory for $id has changes. Each replicate starts clean."
  found=$(flagged_words "$dir")
  [ -z "$found" ] || die "the run directory path names the measurement: $(printf '%s' "$found" | tr '\n' ' ')"

  cond_args=()
  read_args "$lab/args/$cond" cond_args

  run_tmp="$(dirname "$dir")/tmp"
  mkdir -p "$run_tmp"

  started=$(date -u +%FT%TZ)
  rc=0
  (
    cd "$dir"
    export TMPDIR="$run_tmp"
    claude -p --output-format stream-json --verbose --no-session-persistence \
      ${model:+--model "$model"} \
      ${common_args[@]+"${common_args[@]}"} ${cond_args[@]+"${cond_args[@]}"} \
      < "$prompt_file"
  ) > "$lab/transcripts/$id.jsonl" 2> "$lab/transcripts/$id.stderr" || rc=$?
  finished=$(date -u +%FT%TZ)
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$id" "$cond" "${model:-default}" "$rc" "$started" "$finished" "$prompt_hash" >> "$lab/status.tsv"
  printf 'Run %s finished with exit code %s.\n' "$id" "$rc"
done
