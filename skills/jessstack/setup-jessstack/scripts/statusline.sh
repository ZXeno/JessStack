#!/usr/bin/env bash
# Claude Code status line:
# "<tokens> | Context: <pct>% | Session window: <pct>% (resets: <HH:MM>) | Weekly limit: <pct>% (resets: <Nd or HH:MM>) | Effort: <level>"
# The session window segment is left out when Claude Code sends no five-hour limit.
# Percentages use a three-point color gradient (0% -> 50% -> 100%).
# Shows reported values: context_window.total_input_tokens,
# context_window.used_percentage, rate_limits.five_hour.used_percentage,
# rate_limits.five_hour.resets_at, rate_limits.seven_day.used_percentage,
# rate_limits.seven_day.resets_at, effort.level.
# Dependencies: date, grep, sed, tr (no jq). Linux, macOS bash 3.2+, Git Bash on Windows.

# Set <name> to the color in STATUSLINE_<name>, or to the default when that variable is empty
# or does not hold a "#RRGGBB" color: set_color <name> <default>
set_color() {
  local setting="STATUSLINE_$1" value hex_pattern='^#?[0-9A-Fa-f]{6}$'
  value=${!setting}
  value=${value// /}
  if [[ $value =~ $hex_pattern ]]; then
    printf -v "$1" '%s' "$value"
  else
    printf -v "$1" '%s' "$2"
  fi
}

# Set the <name>_AT_0, <name>_AT_50, and <name>_AT_100 gradient targets:
# set_gradient <name> <default at 0> <default at 50> <default at 100>
set_gradient() {
  set_color "${1}_AT_0" "$2"
  set_color "${1}_AT_50" "$3"
  set_color "${1}_AT_100" "$4"
}

# ---- Color settings --------------------------------------------------------
# Set these in the "env" block of Claude Code's settings.json. See the README.
# Write each color as a "#RRGGBB" hex value, for example "#FCEE54". The "#" is optional.
# Each name below reads the STATUSLINE_<name> variable, for example STATUSLINE_TOKEN_COUNT_COLOR.
# The values on each line are the defaults, used when the variable is not set, is empty,
# or does not hold a "#RRGGBB" color.
# A text color of "" uses the terminal's default text color.

# Text colors
set_color TOKEN_COUNT_COLOR ""
set_color CONTEXT_LABEL_COLOR ""
set_color SESSION_WINDOW_LABEL_COLOR ""
set_color SEPARATOR_COLOR ""
set_color SESSION_RESET_LABEL_COLOR ""
set_color WEEKLY_LIMIT_LABEL_COLOR ""
set_color NO_WEEKLY_DATA_COLOR ""
set_color WEEKLY_RESET_LABEL_COLOR ""
set_color EFFORT_LABEL_COLOR ""
set_color EFFORT_LEVEL_COLOR ""

# Gradient targets at 0, 50, and 100. The script blends between them for other positions.
# With no 50 target, the gradient blends the 0 and 100 targets.
# Percentages: green, yellow, red.
set_gradient PERCENT_COLOR "#08A357" "#D8B400" "#EA0000"
# Session reset time, from the start of the five-hour window (0) to the reset (100): amber-gold, none, green.
set_gradient SESSION_RESET_COLOR "#E8A317" "" "#08A357"
# Weekly reset time, from the start of the seven-day window (0) to the reset (100): amber-gold, none, green.
set_gradient WEEKLY_RESET_COLOR "#E8A317" "" "#08A357"
# ----------------------------------------------------------------------------

input=$(printf '%s' "$(cat)" | tr -d '\r\n')
ESC=$(printf '\033')
RESET="${ESC}[0m"

# Print the integer part of the first <field> value found after <key>, or nothing:
# number_after <key> <field>
number_after() {
  case "$input" in
    *"\"$1\""*) ;;
    *) return ;;
  esac
  printf '%s' "$input" \
    | sed "s/.*\"$1\"//" \
    | grep -o "\"$2\"[[:space:]]*:[[:space:]]*[^,}]*" \
    | head -n 1 \
    | sed 's/.*:[[:space:]]*//; s/\..*//'
}

# Print Unix epoch seconds as local HH:MM. GNU date takes -d @<seconds>; BSD and macOS date take -r.
clock_time() {
  date -d "@$1" +%H:%M 2>/dev/null || date -r "$1" +%H:%M 2>/dev/null
}

# Print text wrapped in a "#RRGGBB" color: colorize <text> <color>.
# Text in the default color ("") gets no escape codes.
colorize() {
  local digits=${2#\#}
  if [ -z "$digits" ]; then
    printf '%s' "$1"
    return
  fi
  printf '%s[38;2;%d;%d;%dm%s%s' "$ESC" \
    $(( 16#${digits:0:2} )) $(( 16#${digits:2:2} )) $(( 16#${digits:4:2} )) "$1" "$RESET"
}

# Blend two "#RRGGBB" colors. Prints a "#RRGGBB" color:
# blend_colors <start color> <end color> <distance from start> <distance from start to end>
blend_colors() {
  local start=${1#\#} end=${2#\#} distance=$3 length=$4 offset blended='#'
  for offset in 0 2 4; do
    printf -v blended '%s%02X' "$blended" \
      $(( (16#${start:offset:2} * (length - distance) + 16#${end:offset:2} * distance) / length ))
  done
  printf '%s' "$blended"
}

# Blend the two nearest targets of a gradient from set_gradient. Prints a "#RRGGBB" color.
# gradient_color <gradient name> <position> <gradient length>
gradient_color() {
  local start_name="${1}_AT_0" middle_name="${1}_AT_50" end_name="${1}_AT_100"
  local position=$2 length=$3 half
  local from=${!start_name} middle=${!middle_name} to=${!end_name}
  [ "$position" -lt 0 ] && position=0
  [ "$position" -gt "$length" ] && position=$length

  if [ -n "$middle" ]; then
    half=$(( length / 2 ))
    if [ "$position" -le "$half" ]; then
      to=$middle
      length=$half
    else
      from=$middle
      position=$(( position - half ))
      length=$(( length - half ))
    fi
  fi
  blend_colors "$from" "$to" "$position" "$length"
}

# Print a percentage in its gradient color, or "--" in the no-data color when the value is missing:
# percent_text <percentage> <no-data color>
percent_text() {
  case "$1" in
    ''|null) colorize "--" "$2" ;;
    *) colorize "${1}%" "$(gradient_color PERCENT_COLOR "$1" 100)" ;;
  esac
}

SESSION_WINDOW_SECONDS=18000
WEEKLY_WINDOW_SECONDS=604800
DAY_SECONDS=86400

# Print " (resets: <time>)" with the time in its gradient color for the share of the window that has
# passed, or nothing when the reset time is missing or the time text is empty:
# reset_tag <reset time in Unix epoch seconds> <time text> <window seconds> <gradient name> <label color>
reset_tag() {
  case "$1" in ''|null) return ;; esac
  [ -n "$2" ] || return
  local color
  color=$(gradient_color "$4" $(( $3 - ($1 - $(date +%s)) )) "$3")
  printf ' %s %s%s' "$(colorize "(resets:" "$5")" "$(colorize "$2" "$color")" "$(colorize ")" "$5")"
}

# Print the time until a reset: whole days when it is a day or more away, else the local HH:MM:
# days_or_clock <reset time in Unix epoch seconds>
days_or_clock() {
  case "$1" in ''|null) return ;; esac
  local remaining=$(( $1 - $(date +%s) ))
  if [ "$remaining" -ge "$DAY_SECONDS" ]; then
    printf '%sd' $(( remaining / DAY_SECONDS ))
  else
    clock_time "$1"
  fi
}

# Thousands separators without relying on locale support.
with_commas() {
  local number=$1 output="" leading_digits
  while [ ${#number} -gt 3 ]; do
    leading_digits=${number%???}
    output=",${number#"$leading_digits"}$output"
    number=$leading_digits
  done
  printf '%s%s' "$number" "$output"
}

token_count=$(printf '%s' "$input" \
  | grep -o '"total_input_tokens"[[:space:]]*:[[:space:]]*[0-9]*' \
  | head -n 1 \
  | sed 's/.*:[[:space:]]*//')
context_percent=$(number_after context_window used_percentage)
session_percent=$(number_after five_hour used_percentage)
session_resets_at=$(number_after five_hour resets_at)
weekly_percent=$(number_after seven_day used_percentage)
weekly_resets_at=$(number_after seven_day resets_at)
# effort is absent when the model does not support the effort setting. Empty in that case.
effort_level=$(printf '%s' "$input" \
  | sed -n 's/.*"effort"[[:space:]]*:[[:space:]]*{[^}]*"level"[[:space:]]*:[[:space:]]*"\([a-z]*\)".*/\1/p')

case "$token_count" in ''|null) token_count=0 ;; esac
case "$context_percent" in ''|null) context_percent=0 ;; esac

separator=$(colorize " | " "$SEPARATOR_COLOR")
token_text=$(colorize "$(with_commas "$token_count")" "$TOKEN_COUNT_COLOR")
context_label=$(colorize "Context:" "$CONTEXT_LABEL_COLOR")
context_text=$(percent_text "$context_percent")
session_segment=""
case "$session_percent" in
  ''|null) ;;
  *)
    session_reset_time=""
    case "$session_resets_at" in ''|null) ;; *) session_reset_time=$(clock_time "$session_resets_at") ;; esac
    session_segment="$(colorize "Session window:" "$SESSION_WINDOW_LABEL_COLOR") $(percent_text "$session_percent")"
    session_segment="$session_segment$(reset_tag "$session_resets_at" "$session_reset_time" \
      "$SESSION_WINDOW_SECONDS" SESSION_RESET_COLOR "$SESSION_RESET_LABEL_COLOR")$separator"
    ;;
esac
weekly_label=$(colorize "Weekly limit:" "$WEEKLY_LIMIT_LABEL_COLOR")
weekly_text=$(percent_text "$weekly_percent" "$NO_WEEKLY_DATA_COLOR")
weekly_text="$weekly_text$(reset_tag "$weekly_resets_at" "$(days_or_clock "$weekly_resets_at")" \
  "$WEEKLY_WINDOW_SECONDS" WEEKLY_RESET_COLOR "$WEEKLY_RESET_LABEL_COLOR")"

printf '%s%s%s %s%s%s%s %s' \
  "$token_text" "$separator" \
  "$context_label" "$context_text" "$separator" \
  "$session_segment" \
  "$weekly_label" "$weekly_text"

if [ -n "$effort_level" ]; then
  printf '%s%s %s' \
    "$separator" \
    "$(colorize "Effort:" "$EFFORT_LABEL_COLOR")" \
    "$(colorize "$effort_level" "$EFFORT_LEVEL_COLOR")"
fi

printf '\n'

